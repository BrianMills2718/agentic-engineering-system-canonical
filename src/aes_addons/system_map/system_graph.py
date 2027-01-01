"""Build a read-only map of typed facts, their owners and their direct consumers.

Status: Offline map lookups include imports in Python files with a UTF-8 byte-order mark. Static links describe declarations and references only.

Implements: system-graph/each-tracked-path-and-typed-fact-has-one-address
"""

from __future__ import annotations

import ast
from importlib.util import resolve_name
import json
from pathlib import Path
import posixpath
import re
import shlex
import tomllib
from typing import NamedTuple
from urllib.parse import quote, unquote

from lockstep.checks_domain.project_facts import declarations
from lockstep.checks_domain.project_wiki import _first_sentence, _md_summary, _other_summary, declared_purposes
from lockstep.checks_domain.status_report import Report, _place
from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.layout_io import is_generated_doc_path
from lockstep.plumbing.markdown_io import outside_fences
from lockstep.plumbing.openspec_io import source_dirs

_HOOKS = {".codex/hooks.json", ".agents/hooks.json", ".claude/settings.json"}
_TEXT = {".py", ".md", ".json", ".toml", ".yaml", ".yml", ".jinja", ".c4", ".sh", ".rst", ".txt"}


def _inventory(root: Path) -> tuple[str, set[str]]:
    """Use index paths including staged files. Do not turn a failed Git read into an empty tree."""
    if (root / ".git").exists():
        paths = git_read(root, "ls-files", "--cached", "-z")
        if paths is None:
            raise ValueError("Cannot enumerate the Git index. Repair the checkout before building the map.")
        return "git", set(paths.split("\0")) - {""}
    excluded = {".git", ".venv", ".code2check", ".lockstep", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache"}
    return "export", {p.relative_to(root).as_posix() for p in root.rglob("*")
                      if p.is_file() and not excluded.intersection(p.relative_to(root).parts)
                      and p.relative_to(root).as_posix() not in {"docs/links.json", "docs/status.md"}}


def _read(root: Path, path: str) -> str:
    """Avoid following symlinks, indexing binary payloads or loading large artifacts."""
    target = root / path
    if target.suffix not in _TEXT and target.name not in {"Makefile", ".gitattributes", ".importlinter", ".gitignore"}:
        return ""
    if target.is_symlink() or not target.is_file() or not target.resolve().is_relative_to(root):
        return ""
    if target.stat().st_size > 2_000_000:
        return ""
    return target.read_text(encoding="utf-8", errors="replace")


def module_paths(root: Path, known: set[str]) -> dict[str, str]:
    """Resolve local module names against source roots, including package initializers."""
    modules: dict[str, str] = {}
    for folder in source_dirs(root):
        for path in sorted(known):
            target = root / path
            if path.endswith(".py") and target.is_relative_to(folder):
                rel = target.relative_to(folder).with_suffix("")
                name = ".".join(rel.parts).removesuffix(".__init__")
                modules.setdefault(name, path)
    return modules


def _imports(tree: ast.Module, path: str, modules: dict[str, str]) -> set[str]:
    names: set[str] = set()
    # Imports are statements. Visit nested suites, skipping expression trees and constants.
    pending: list[ast.AST] = [tree]
    while pending:
        item = pending.pop()
        pending.extend(n for n in ast.iter_child_nodes(item) if isinstance(n, (ast.stmt, ast.ExceptHandler, ast.match_case)))
        if isinstance(item, ast.Import):
            names.update(a.name for a in item.names)
        elif isinstance(item, ast.ImportFrom):
            base = item.module or ""
            if item.level:
                module = next((m for m, p in modules.items() if p == path), "")
                package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]
                try:
                    base = resolve_name("." * item.level + base, package)
                except ImportError:
                    continue
            names.add(base)
            names.update(f"{base}.{a.name}" for a in item.names)
    return {modules[name] for name in names if name in modules}


class _TestDiscovery(NamedTuple):
    roots: tuple[str, ...] = ()
    standard_classes: bool = False


def _test_paths(manifest: dict) -> _TestDiscovery:
    """Recognize explicit pytest roots with standard discovery. Leave overrides to declared references."""
    options = manifest.get("tool", {}).get("pytest", {}).get("ini_options", {})
    paths = options.get("testpaths")
    if not isinstance(paths, list) or {"python_files", "python_functions", "norecursedirs"} & options.keys():
        return _TestDiscovery()
    roots = tuple(Path(p).as_posix().rstrip("/") + "/" for p in paths if isinstance(p, str) and p)
    return _TestDiscovery(roots, "python_classes" not in options)


def _has_tests(scope: ast.Module | ast.ClassDef, classes: bool) -> bool:
    """Inspect direct definitions only, without importing project code."""
    for node in scope.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__test__" for t in node.targets):
            if not (isinstance(node.value, ast.Constant) and node.value.value is True):
                return False  # A dynamic override needs direct evidence.
        if isinstance(scope, ast.ClassDef) and isinstance(node, ast.FunctionDef) and node.name in {"__init__", "__new__"}:
            return False
    for node in scope.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            return True
        if classes and isinstance(node, ast.ClassDef) and node.name.startswith("Test") and _has_tests(node, classes):
            return True
    return False


def _pytest_target(path: str, tree: ast.Module, tests: _TestDiscovery) -> bool:
    """Static selection is purpose evidence only. Collection and pass/fail still require a run."""
    name = Path(path).name
    if not path.startswith(tests.roots) or not (name.startswith("test_") or name.endswith("_test.py")):
        return False
    return _has_tests(tree, tests.standard_classes)


def _read_argument(call: ast.Call) -> ast.expr | None:
    """Resolve direct read syntax only. A string constant alone is never a reader."""
    match call.func:
        case ast.Name(id="open"):
            keywords = {arg.arg: arg.value for arg in call.keywords}
            mode = call.args[1] if len(call.args) > 1 else keywords.get("mode")
            if mode is not None and not (isinstance(mode, ast.Constant) and mode.value in ("r", "rt", "rb")):
                return None
            return call.args[0] if call.args else keywords.get("file")
        case ast.Attribute(attr="read_text" | "read_bytes", value=ast.Call(func=constructor, args=[path])):
            match constructor:
                case ast.Name(id="Path") | ast.Attribute(value=ast.Name(id="pathlib"), attr="Path"):
                    return path
    return None


def _reads(tree: ast.Module, known: set[str]) -> set[str]:
    """Assume execution from the project root and leave computed paths unresolved."""
    paths = {posixpath.normpath(arg.value) for call in ast.walk(tree) if isinstance(call, ast.Call)
             and isinstance(arg := _read_argument(call), ast.Constant) and isinstance(arg.value, str)}
    return paths & known


def _facts(path: str, text: str, known: set[str], modules: dict[str, str],
           tests: _TestDiscovery = _TestDiscovery()) -> tuple[str, dict[str, set[str]], bool]:
    """Read local responsibility and direct dependencies from the same parse."""
    if path.endswith(".py"):
        try:
            tree = ast.parse(text.removeprefix("\ufeff"))
        except SyntaxError:
            return "", {}, False
        doc = ast.get_docstring(tree)
        links = {"imports": _imports(tree, path, modules) - {path}, "reads": _reads(tree, known) - {path}}
        return _first_sentence(doc.splitlines()[0]) if doc else "", links, _pytest_target(path, tree, tests)
    if not path.endswith(".md"):
        return _other_summary(Path(path), text[:65536]), {}, False
    purpose = _md_summary(text[:65536])
    if is_generated_doc_path(path) or path == "docs/status.md":
        return purpose, {}, False
    refs = re.findall(r"\]\(([^()\s]+)\)", outside_fences(text))
    targets = (unquote(ref.partition("#")[0]) for ref in refs)
    paths = {posixpath.normpath(posixpath.join(posixpath.dirname(path), t)) for t in targets
             if t and not t.startswith("/") and ":" not in t}
    return purpose, {"references": (paths & known) - {path}}, False


def references(path: str, text: str, known: set[str], modules: dict[str, str]) -> set[str]:
    """Resolve the same local dependencies for historical text as for a new map."""
    return set().union(*_facts(path, text, known, modules)[1].values())


class _Graph:
    """One identity per repository, type and local ID. Edges always refer to existing keys."""

    def __init__(self, repository: str) -> None:
        self.repository = repository
        self.nodes: dict[str, dict] = {}
        self.edges: set[tuple[str, str, str]] = set()

    def node(self, kind: str, ident: str, file: str = "", **fields: object) -> str:
        key = f"{quote(self.repository, safe='')}:{kind}:{quote(ident)}"
        item = self.nodes.setdefault(key, {"key": key, "id": ident, "type": kind, "file": file,
                                            "title": ident.split("/")[-1].replace("-", " "), "line": None})
        item.update(fields)
        return key

    def file(self, path: str) -> str:
        return self.node("file", path, path)

    def link(self, start: str, relation: str, end: str) -> None:
        if start != end:
            self.edges.add((start, relation, end))

    def export(self, inventory: str) -> dict:
        return {"version": 1, "repository": self.repository, "inventory": inventory,
                "nodes": sorted(self.nodes.values(), key=lambda n: n["key"]),
                "edges": [{"source": s, "relation": r, "target": t} for s, r, t in sorted(self.edges)]}


def _behavior(g: _Graph, result: Report) -> None:
    for ident, row in result.requirements.items():
        requirement = g.node("requirement", ident, row.where)
        capability = g.node("capability", ident.partition("/")[0], row.where)
        g.link(capability, "requires", requirement)
        g.link(requirement, "located-in", g.file(row.where))
        for symbol, where in zip(row.links, row.files, strict=True):
            path, line = _place(where)
            g.link(g.file(path), "implements", requirement)
            if symbol != path:
                key = g.node("symbol", symbol, path, line=line)
                g.link(key, "implements", requirement)
                g.link(key, "located-in", g.file(path))
    for ident, row in result.scenarios.items():
        scenario = g.node("scenario", ident, row.where)
        g.link(scenario, "located-in", g.file(row.where))
        if row.requirement:
            g.link(g.node("requirement", row.requirement), "example", scenario)
        for test, where in zip(row.links, row.files, strict=True):
            path, line = _place(where)
            key = g.node("test", test, path, line=line)
            g.link(key, "tests", scenario)
            g.link(key, "located-in", g.file(path))


def _records(g: _Graph, legacy: list[dict]) -> None:
    """Reuse source resolution from status links without copying private quotes or run results."""
    index = {}
    for row in legacy:
        kind, ident, path = row["type"], row["id"], row["file"]
        if kind == "file" and ident.endswith("/"):
            kind = "directory"
        if kind == "scenario":
            ident = ident.removeprefix("scenario:")
        key = g.node(kind, ident, path)
        index[row["id"]] = key
        if kind in {"decision", "plan", "quote"}:
            g.nodes[key].update({k: row[k] for k in ("title", "line", "status", "state", "unknown") if k in row})
            g.link(key, "located-in", g.file(path))
    for row in legacy:
        relation = {"plan": "closes", "decision": "governs", "quote": "quotes"}.get(row["type"])
        if relation:
            for target in row["links"]:
                if target in index:
                    g.link(index[row["id"]], relation, index[target])
        successor = row.get("superseded_by")
        if successor in index:
            g.link(index[successor], "supersedes", index[row["id"]])

def _entrypoints(project: dict, modules: dict[str, str]) -> dict[str, str]:
    groups = [project.get("scripts"), project.get("gui-scripts"), *project.get("entry-points", {}).values()]
    return {name: modules[target.partition(":")[0]] for group in groups if isinstance(group, dict)
            for name, target in group.items() if isinstance(target, str) and target.partition(":")[0] in modules}


def _invocations(text: str, commands: dict[str, str], modules: dict[str, str]) -> set[str]:
    """Read simple command forms only. Hook text is data and is never executed."""
    try:
        data = json.loads(text)
    except ValueError:
        return set()
    pending = [data]
    found = set()
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            pending.extend(item.values())
            command = item.get("command")
            if isinstance(command, str):
                target = _hook_target(command, commands, modules)
                if target:
                    found.add(target)
        elif isinstance(item, list):
            pending.extend(item)
    return found


def _hook_target(command: str, commands: dict[str, str], modules: dict[str, str]) -> str | None:
    try:
        args = shlex.split(command)
    except ValueError:
        return None
    if args[:2] == ["uv", "run"]:
        args = args[2:]
        while args and args[0] in {"--quiet", "--no-sync", "--frozen", "--offline"}:
            args.pop(0)
    if len(args) >= 3 and args[0] in {"python", "python3"} and args[1] == "-m":
        return modules.get(args[2])
    return commands.get(args[0]) if args else None


def _declaration(g: _Graph, key: str, row: dict, known: set[str]) -> None:
    if row:
        g.nodes[key]["declaration"] = {name: str(row[name]) for name in
            ("lifetime", "used_by", "separate_because", "end_condition") if name in row}
        user = str(row.get("used_by", "")).partition("#")[0]
        if user in known:
            g.link(g.file(user), "declared-consumer", key)


def _runtime_links(g: _Graph, key: str, path: str, text: str, known: set[str],
                   commands: dict[str, str], modules: dict[str, str]) -> None:
    """Read declared commands, architecture modules and template inputs without executing them."""
    if path in _HOOKS:
        for target in _invocations(text, commands, modules):
            g.link(key, "invokes", g.file(target))
    if path.endswith(".c4"):
        for name in re.findall(r"\bpython\s+['\"]([\w.]+)['\"]", text):
            if name in modules:
                g.link(key, "declares", g.file(modules[name]))
    if path.startswith("template/") and "copier.yml" in known:
        g.link(g.file("copier.yml"), "renders", key)


def _files(g: _Graph, root: Path, known: set[str], manifest: dict) -> None:
    modules = module_paths(root, known)
    commands = _entrypoints(manifest.get("project", {}), modules)
    tests = _test_paths(manifest)
    config = load_lockstep_yaml(root) or {}
    purposes = declared_purposes(config)
    rows = config.get("file_exceptions", [])
    declared = {r["path"]: r for r in rows if isinstance(r, dict) and isinstance(r.get("path"), str)} if isinstance(rows, list) else {}
    for path in sorted(known):
        text = _read(root, path)
        summary, refs, selected = _facts(path, text, known, modules, tests)
        row = declared.get(path, {})
        purpose = summary or purposes.get(path, "")
        key = g.node("file", path, path, title=purpose or path, purpose=purpose, tracked=True)
        if selected:
            g.link(g.file("pyproject.toml"), "targets-test", key)
        _declaration(g, key, row, known)
        for relation, targets in refs.items():
            for target in targets:
                g.link(key, relation, g.file(target))
        _runtime_links(g, key, path, text, known, commands, modules)
    for target in commands.values():
        g.link(g.file("pyproject.toml"), "registers", g.file(target))


def _projections(g: _Graph, root: Path, known: set[str]) -> None:
    for row in declarations(root):
        if "repo" in row:
            label = f'{row["repo"]}@{row.get("ref") or "unresolved"}:{row["source"]}'
            source = g.node("external", label, title=label)
        else:
            source = g.file(row["source"])
        g.link(g.file(row["target"]), "generated-from", source)
    if {"pyproject.toml", "uv.lock"} <= known:
        g.link(g.file("uv.lock"), "generated-from", g.file("pyproject.toml"))
    if {"AGENTS.md", "CLAUDE.md"} <= known and _read(root, "CLAUDE.md").strip() == "@AGENTS.md":
        g.link(g.file("CLAUDE.md"), "includes", g.file("AGENTS.md"))


def build(root: Path, result: Report, legacy: list[dict]) -> dict:
    """Join tracked files with report declarations, earlier link records and observed local uses.

    The optional repository descriptor supplies a stable name across worktrees. Without an
    explicit identity a project is scoped to its package name or to this local map alone.
    """
    root = root.resolve()
    inventory, known = _inventory(root)
    descriptor = parse_yaml_mapping(_read(root, ".agentic/repo.yaml"), ".agentic/repo.yaml")
    manifest = tomllib.loads(_read(root, "pyproject.toml"))
    project = manifest.get("project", {})
    repository = descriptor.get("repository") or {}
    name = repository.get("id") if isinstance(repository, dict) else None
    graph = _Graph(str(name or project.get("name") or "local"))
    _files(graph, root, known, manifest)
    _behavior(graph, result)
    _records(graph, legacy)
    _projections(graph, root, known)
    for node in graph.nodes.values():
        if node["type"] == "file":
            if inventory == "export" and node.get("tracked"):
                node["tracked"] = None  # Path exists, but an export contains no Git index.
            node.setdefault("tracked", False)
            node.setdefault("purpose", "")
    return graph.export(inventory)
