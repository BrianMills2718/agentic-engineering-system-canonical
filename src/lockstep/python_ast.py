"""Python AST analysis for Lockstep export declarations and symbol gating.

Reads source text with `ast` only. Consumer code is never imported or executed,
so a module that raises at import time analyzes cleanly.

Implements: lockstep-checks/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml,
    lockstep-checks/symbol-gate-honors-all-when-present

Requirement text (generated):
    lockstep-checks/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml: `lockstep
        layout sync` MUST read typed public signatures from Python source files via AST (without
        executing code), default to propose/check mode (reporting drift without modifying
        `lockstep.yaml`), apply updates atomically with wide YAML formatting (`width=4096`,
        preserving comments and avoiding trailing-space re-wrapping) only when `--write` is passed,
        refuse untyped public functions instead of mirroring them, compare normalized signatures via
        `parse_export`, exit 2 on Python syntax errors, and strip only a leading `./` prefix from
        `--file` paths.
    lockstep-checks/symbol-gate-honors-all-when-present: When a planned Python source file declares
        a static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat
        `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__`
        are not flagged as undeclared public exports.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

SymbolKind = Literal["function", "class", "variable"]


@dataclass(frozen=True)
class Symbol:
    name: str
    kind: SymbolKind
    signature: str | None = None  # functions only: "(args) -> return"


@dataclass(frozen=True)
class PythonFacts:
    module: str
    symbols: list[Symbol]
    imports: list[str]  # governed paths, sorted
    parse_error: str | None = None


def module_name(path: str) -> str:
    """Dotted module name for a repository path ending in `.py`."""
    if not path.endswith(".py"):
        raise ValueError(f"not a Python path: {path!r}")
    rel = path.removeprefix("src/")[: -len(".py")]
    parts = rel.split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def render_signature(args: ast.arguments, returns: ast.expr | None) -> str:
    sig = f"({ast.unparse(args)})"
    return f"{sig} -> {ast.unparse(returns)}" if returns is not None else sig


def parse_export(entry: str) -> tuple[str, str | None]:
    """Split a symbol commitment into (name, normalized signature or None).

    `name` commits only that the symbol exists. `name(args) -> ret` also commits
    the signature; it is parsed as a function header and re-rendered, so spacing
    and quoting differences do not count as drift. Raises ValueError if the
    entry is neither form.
    """
    if "(" not in entry:
        if not entry.isidentifier():
            raise ValueError(f"export {entry!r} is not a Python identifier")
        return entry, None
    name = entry.split("(", 1)[0].strip()
    if not name.isidentifier():
        raise ValueError(f"export {entry!r} does not start with a Python identifier")
    try:
        node = ast.parse(f"def {entry.strip()}:\n    pass\n").body[0]
    except SyntaxError as exc:
        raise ValueError(f"export {entry!r} is not a function header: {exc.msg}") from exc
    assert isinstance(node, ast.FunctionDef)
    return name, render_signature(node.args, node.returns)


def _public_symbols(tree: ast.Module) -> list[Symbol]:
    found: dict[str, Symbol] = {}  # later bindings win, as at runtime

    def add(name: str, kind: SymbolKind, signature: str | None = None) -> None:
        if not name.startswith("_"):
            found[name] = Symbol(name=name, kind=kind, signature=signature)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add(node.name, "function", render_signature(node.args, node.returns))
        elif isinstance(node, ast.ClassDef):
            add(node.name, "class")
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for n in ([t] if isinstance(t, ast.Name) else getattr(t, "elts", [])):
                    if isinstance(n, ast.Name):
                        add(n.id, "variable")
    return list(found.values())


def _resolve(dotted: str, modules: dict[str, str]) -> list[str]:
    """Governed paths executed by importing `dotted`: the module and its packages."""
    parts = dotted.split(".")
    return [modules[p] for p in (".".join(parts[: i + 1]) for i in range(len(parts))) if p in modules]


def _import_from_edges(node: ast.ImportFrom, package: str, modules: dict[str, str],
                       absolute: Callable[[str], list[str]]) -> list[str]:
    if node.level:
        base_parts = package.split(".") if package else []
        if node.level - 1 > len(base_parts):
            return []
        base = ".".join(base_parts[: len(base_parts) - (node.level - 1)])
        target = f"{base}.{node.module}" if base and node.module else (node.module or base)
        resolve: Callable[[str], list[str]] = lambda d: _resolve(d, modules)
    else:
        target = node.module or ""
        resolve = absolute
    if not target:
        return []
    found = list(resolve(target))
    for alias in node.names:
        sub = f"{target}.{alias.name}"
        if sub in modules:
            found.extend(resolve(sub))
    return found


def _imports(tree: ast.Module, path: str, module: str, modules: dict[str, str]) -> list[str]:
    package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]
    local_dir = module_name(path).rpartition(".")[0]
    if local_dir in modules:
        local_dir = ""

    def absolute(dotted: str) -> list[str]:
        hit = _resolve(dotted, modules)
        return hit if (dotted in modules or not local_dir) else (hit or _resolve(f"{local_dir}.{dotted}", modules))

    edges: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                edges.update(absolute(alias.name))
        elif isinstance(node, ast.ImportFrom):
            edges.update(_import_from_edges(node, package, modules, absolute))
    edges.discard(path)
    return sorted(edges)


def analyze(path: str, source: str, modules: dict[str, str]) -> PythonFacts:
    """Characterize one file. `modules` maps every governed module name to its path."""
    module = module_name(path)
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        return PythonFacts(
            module=module, symbols=[], imports=[],
            parse_error=f"SyntaxError line {exc.lineno}: {exc.msg}",
        )
    return PythonFacts(
        module=module,
        symbols=_public_symbols(tree),
        imports=_imports(tree, path, module, modules),
    )


def import_closure(start: str, facts: dict[str, PythonFacts]) -> list[str]:
    """Every governed path reachable from `start` through import edges, `start` excluded."""
    if start not in facts:
        raise KeyError(start)
    seen: set[str] = set()
    stack = [start]
    while stack:
        for dep in facts[stack.pop()].imports:
            if dep not in seen and dep != start:
                seen.add(dep)
                stack.append(dep)
    return sorted(seen)
