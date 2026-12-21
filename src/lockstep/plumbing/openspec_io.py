"""Read OpenSpec specifications, active change deltas, `Implements:` pointers, and `@pytest.mark.req` markers."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re

_HEADING = re.compile(r"^(#{3,4})\s+(Requirement|Scenario):\s*(.+?)\s*$")


def slug(name: str) -> str:
    """Turn a requirement or scenario name into its ID part.

    Args:
        name: The heading text after "Requirement:" or "Scenario:".

    Returns:
        Lowercase words joined by hyphens.
    """
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@dataclass
class Plan:
    """Every requirement and scenario ID the specs define, each mapped to its spec file.

    `parent` maps each scenario ID to the requirement it sits under; `text` maps each requirement ID
    to its statement: the lines under its heading before its `Source:` line, or, when there are none,
    the lines after the `Source:` paragraph (which runs to a blank line) up to its first scenario;
    `scenario_text` maps each scenario ID to the lines under its heading up to the next heading.
    `removed` lists the requirement IDs a delta puts under `## REMOVED Requirements` (they are also in
    `requirements`, as the delta's headings are).
    """

    requirements: dict[str, str] = field(default_factory=dict)
    scenarios: dict[str, str] = field(default_factory=dict)
    parent: dict[str, str] = field(default_factory=dict)
    text: dict[str, str] = field(default_factory=dict)
    scenario_text: dict[str, str] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)


def read_plan(root: Path, changes: bool = False) -> Plan:
    """Collect IDs from `openspec/specs/<capability>/spec.md` under root.

    Args:
        root: Repository root.
        changes: Read active change deltas (`openspec/changes/<name>/specs/`) instead of the specs.

    Returns:
        The plan; empty when the repository has no specs.
    """
    if changes:
        files = [f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive"]
    else:
        files = list((root / "openspec" / "specs").glob("*/spec.md"))
    plan = Plan()
    for spec in sorted(files):
        _read_file(root, spec, plan)
    return plan


def _append_body_line(line: str, plan: Plan, requirement: str, scenario: str,
                      collecting: bool, in_source: bool, removing: bool) -> tuple[str, bool, bool, bool]:
    if line.startswith("## "):
        removing = line.strip().lower().startswith("## removed")
    if line.startswith("#"):
        return "", False, in_source, removing
    if line.startswith("Source:"):
        in_source, collecting = True, collecting and not plan.text.get(requirement)
    elif not line.strip():
        in_source = False
    elif collecting and not in_source:
        plan.text[requirement] = f"{plan.text.get(requirement, '')} {line.strip()}".strip()
    if scenario and line.strip():
        plan.scenario_text[scenario] = f"{plan.scenario_text.get(scenario, '')} {line.strip()}".strip()
    return scenario, collecting, in_source, removing


def _read_file(root: Path, spec: Path, plan: Plan) -> None:
    """Add the requirements and scenarios of one spec or delta file to plan."""
    capability, requirement, scenario = spec.parent.name, "", ""
    collecting = in_source = removing = False
    for line in spec.read_text(encoding="utf-8").splitlines():
        m = _HEADING.match(line)
        if not m:
            scenario, collecting, in_source, removing = _append_body_line(
                line, plan, requirement, scenario, collecting, in_source, removing
            )
            continue
        collecting = m.group(2) == "Requirement"
        in_source = False
        ident = f"{capability}/{slug(m.group(3))}"
        if collecting:
            plan.requirements[ident] = spec.relative_to(root).as_posix()
            requirement, scenario = ident, ""
            if removing:
                plan.removed.append(ident)
        else:
            plan.scenarios[ident] = spec.relative_to(root).as_posix()
            plan.parent[ident] = requirement
            plan.scenario_text.setdefault(ident, "")
            scenario = ident


def normal(text: str) -> str:
    """Return text with every run of whitespace made one space, so re-wrapping is not a change."""
    return " ".join(text.split())


def effective_plan(root: Path) -> Plan:
    """Return the plan at a revision: `openspec/specs/` with each active change's spec delta applied over it.


    A requirement in a delta replaces the spec's requirement entirely, scenarios included (an OpenSpec
    delta carries the whole requirement); one under `## REMOVED Requirements` is removed. Deltas apply
    in the order of their change folders' names.

    Args:
        root: Repository root (or a folder holding a revision's `openspec/`).

    Returns:
        The plan; `removed` is empty.
    """
    plan = read_plan(root)
    files = [f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive"]
    for spec in sorted(files):
        delta = Plan()
        _read_file(root, spec, delta)
        for req in delta.requirements:
            for sid in [s for s, p in plan.parent.items() if p == req]:
                for table in (plan.scenarios, plan.parent, plan.scenario_text):
                    table.pop(sid, None)
            for table in (plan.requirements, plan.text):
                table.pop(req, None)
            if req in delta.removed:
                continue
            plan.requirements[req] = delta.requirements[req]
            if req in delta.text:
                plan.text[req] = delta.text[req]
            for sid, parent in delta.parent.items():
                if parent == req:
                    plan.scenarios[sid] = delta.scenarios[sid]
                    plan.parent[sid] = req
                    plan.scenario_text[sid] = delta.scenario_text.get(sid, "")
    return plan


# --- Marker & implementer scanning (formerly checks/markers.py) ---

import ast
from pathlib import Path
import re
import tomllib

# A wrapped list continues on indented lines; an indented line that starts a new `Implements:` is its own entry.
_IMPLEMENTS = re.compile(r"^[ \t]*Implements:[ \t]*(.+(?:\n[ \t]+(?!Implements:)\S.*)*)", re.MULTILINE)
# One comment line in a configured non-Python file: a comment opener (required, so a docstring line in a
# `.py.jinja` starter file is not read), then `Implements:`, then IDs to a closer or line end.
_COMMENT_IMPLEMENTS = re.compile(r"^[ \t]*(?:\{#|#|//|<!--)[ \t]*Implements:[ \t]*(.+?)[ \t]*(?:#\}|-->)?[ \t]*$", re.MULTILINE)


def _tool_table(root: Path) -> dict:
    """Return `[tool.lockstep]` from pyproject.toml, else `[tool.code2check]` (its old name), else {}."""
    pyproject = root / "pyproject.toml"
    if not pyproject.exists():
        return {}
    tool = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {})
    return tool.get("lockstep") or tool.get("code2check") or {}


def source_dirs(root: Path) -> list[Path]:
    """Return the folders searched for `Implements:` lines.

    Args:
        root: Repository root.

    Returns:
        The folders named by `[tool.lockstep] source` in pyproject.toml, or `src` when none are.
    """
    names = _tool_table(root).get("source", ["src"])
    return [root / name for name in names]


def test_dirs(root: Path) -> list[Path]:
    """Return configured test folders, defaulting to the repository's tests folder.

    Args:
        root: Repository root.

    Returns:
        The folders named by `[tool.lockstep] tests`, or `tests` when omitted.
    """
    names = _tool_table(root).get("tests", ["tests"])
    return [root / name for name in names]


def implementers(root: Path, only: Path | None = None) -> list[tuple[str, str, str]]:
    """List (requirement ID, file:line, symbol) for each `Implements:` line in source docstrings.

    Args:
        root: Repository root.
        only: Read just this file (absolute) instead of every file in the source folders.

    Returns:
        One entry per ID; a line may name several IDs separated by commas. The symbol is the dotted
        module path, plus the class and function names for a docstring inside one.
    """
    found = []
    for folder in source_dirs(root):
        if only is not None and not only.is_relative_to(folder):
            continue
        for path in [only] if only is not None else sorted(folder.rglob("*.py")):
            tree = ast.parse(path.read_bytes(), filename=str(path))  # bytes: honours a BOM or coding line
            parts = list(path.relative_to(folder).with_suffix("").parts)
            module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
            for node, symbol in _documented(tree, module):
                doc = ast.get_docstring(node, clean=False)  # type: ignore[arg-type]  # _documented yields AST nodes with docstrings
                if not doc:
                    continue
                line = getattr(node, "lineno", 1)
                for m in _IMPLEMENTS.finditer(doc):
                    for ident in m.group(1).replace("\n", " ").split(","):
                        if ident.strip():
                            found.append((ident.strip(), f"{path.relative_to(root).as_posix()}:{line}", symbol))
    if only is None:
        found += _comment_implementers(root)
    return found


def _comment_implementers(root: Path) -> list[tuple[str, str, str]]:
    """List (requirement ID, file:line, file) for each `Implements:` comment line in `[tool.lockstep] comment_sources`."""
    found = []
    for name in _tool_table(root).get("comment_sources", []):
        base = root / name
        paths = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = path.relative_to(root).as_posix()
            for m in _COMMENT_IMPLEMENTS.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                found += [(i.strip(), f"{rel}:{line}", rel) for i in m.group(1).split(",") if i.strip()]
    return found


def _documented(node: ast.AST, name: str) -> list[tuple[ast.AST, str]]:
    """Return node and every class or function inside it, at any depth, each with its dotted name."""
    found = [(node, name)]
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found += _documented(child, f"{name}.{child.name}")
        else:
            found += [(n, s) for n, s in _documented(child, name)[1:]]
    return found


def implements(root: Path) -> list[tuple[str, str]]:
    """List (requirement ID, file:line) for each `Implements:` line in source docstrings.

    Args:
        root: Repository root.

    Returns:
        One entry per ID; a line may name several IDs separated by commas.
    """
    return [(ident, where) for ident, where, _ in implementers(root)]


def req_markers(root: Path, existing: bool | None = None) -> list[tuple[str, str, str]]:
    """List (scenario ID, file:line, test node ID) for each `@pytest.mark.req("...")` in tests.

    Args:
        root: Repository root.
        existing: When set, keep only markers whose `existing=True` flag equals it.

    Returns:
        One entry per marker on a test function.
    """
    found = []
    for path in sorted({path for folder in test_dirs(root) for path in folder.rglob("test_*.py")}):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel = path.relative_to(root).as_posix()
        def _visit(body: list[ast.stmt], prefix: str = "") -> None:
            for node in body:
                if isinstance(node, ast.ClassDef):
                    _visit(node.body, f"{prefix}{node.name}::")
                    continue
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for dec in node.decorator_list:
                    if (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "req"
                        and dec.args
                        and isinstance(dec.args[0], ast.Constant)
                    ):
                        flag = any(
                            k.arg == "existing" and isinstance(k.value, ast.Constant) and k.value.value is True
                            for k in dec.keywords
                        )
                        if existing is None or flag == existing:
                            found.append((str(dec.args[0].value), f"{rel}:{dec.lineno}", f"{rel}::{prefix}{node.name}"))

        _visit(tree.body)
    return found


def _req_calls(node: ast.AST) -> list[tuple[str, int]]:
    """Return `(scenario_id, lineno)` for any `*.req("...")` calls inside an AST expression."""
    out: list[tuple[str, int]] = []
    for child in ast.walk(node):
        if (isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) and child.func.attr == "req"
                and child.args and isinstance(child.args[0], ast.Constant) and isinstance(child.args[0].value, str)):
            out.append((child.args[0].value, child.lineno))
    return out


def _param_req_markers(root: Path) -> list[tuple[str, str]]:
    """Return `(scenario_id, file:line)` for `pytest.param(..., marks=...req(...))` calls that `req_markers` skips."""
    found: list[tuple[str, str]] = []
    for path in sorted({path for folder in test_dirs(root) for path in folder.rglob("test_*.py")}):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        rel = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (
                (isinstance(node.func, ast.Attribute) and node.func.attr == "param")
                or (isinstance(node.func, ast.Name) and node.func.id == "param")
            ):
                for kw in node.keywords:
                    if kw.arg == "marks":
                        found += [(ident, f"{rel}:{lineno}") for ident, lineno in _req_calls(kw.value)]
    return found


# --- OpenSpec requirement/scenario lookup (formerly openspec_text.py) ---

from pathlib import Path
import re

_TEXT_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
_REQUIREMENT = re.compile(r"^#{3,4}[ \t]+Requirement:[ \t]*(.+?)[ \t]*$")
_SCENARIO = re.compile(r"^#{3,4}[ \t]+Scenario:")
_FENCE = re.compile(r"^[ \t]*(?:```|~~~)")


def requirement_slug(name: str) -> str:
    """The ID part of a requirement heading: lowercase words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _spec_files(root: Path) -> list[tuple[Path, bool]]:
    """Each spec file to read, with whether it is an active change's delta: the specs, then the active changes."""
    specs = sorted((root / "openspec" / "specs").glob("*/spec.md"))
    changes = sorted(f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive")
    return [(f, False) for f in specs] + [(f, True) for f in changes]


def _parse(spec: Path, root: Path, delta: bool) -> dict[str, tuple[str, str]]:
    """Requirement ID -> (spec path relative to root, the requirement's block word for word) for one spec file."""
    capability = spec.parent.name
    rel = spec.relative_to(root).as_posix()
    found: dict[str, tuple[str, str]] = {}
    ident = ""
    block: list[str] | None = None
    fenced = False
    removed = False

    def close() -> None:
        if block is not None:
            found[ident] = (rel, "\n".join(block).rstrip())

    for line in spec.read_text(encoding="utf-8", errors="replace").splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (heading := _TEXT_HEADING.match(line)):
            requirement = _REQUIREMENT.match(line)
            if requirement or not (_SCENARIO.match(line) and block is not None):
                close()
                block = None
                if heading.group(1) == "##":
                    removed = delta and heading.group(2).upper().startswith("REMOVED")
                if requirement and not removed:
                    ident = f"{capability}/{requirement_slug(requirement.group(1))}"
                    block = []
        if block is not None:
            block.append(line)
    close()
    return found


def read_requirements(root: Path) -> dict[str, str]:
    """Every requirement ID the specs and active changes under `root` define, with its block word for word."""
    found: dict[str, tuple[str, str]] = {}
    for spec, delta in _spec_files(root):
        found.update(_parse(spec, root, delta))
    return {ident: text for ident, (_, text) in found.items()}
