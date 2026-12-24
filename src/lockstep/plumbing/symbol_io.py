"""Pure AST symbol-export helpers shared by layout checks, scaffolding, and the edit-time symbol gate."""

from __future__ import annotations

import ast
from pathlib import Path

from lockstep.plumbing.layout_io import target
from lockstep.plumbing.python_ast import analyze, parse_export


def _all_node_value(node: ast.stmt) -> tuple[ast.expr | None, str | None]:
    """Extract `(value_expr, 'set'|'add')` for a top-level `__all__` statement, or `(None, None)`."""
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
        return node.value, "set"
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
        return node.value, "set"
    if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__" and isinstance(node.op, ast.Add):
        return node.value, "add"
    if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
            and isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == "__all__"
            and node.value.func.attr == "extend" and len(node.value.args) == 1):
        return node.value.args[0], "add"
    return None, None


def declared_all(text: str) -> set[str] | None:
    """Return names listed in a top-level static `__all__` (`=`, `+=`, or `.extend`), or None when absent/non-static."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    found: list[str] | None = None
    for node in tree.body:
        val, mode = _all_node_value(node)
        if mode is None:
            continue
        if not isinstance(val, (ast.List, ast.Tuple)) or not all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in val.elts):
            return None
        items = [e.value for e in val.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        found = items if mode == "set" else [*(found or []), *items]
    return set(found) if found is not None else None


def _is_public_symbol(sym, public_all: set[str] | None) -> bool:
    return sym.kind in ("function", "class") and (public_all is None or sym.name in public_all)


def _problems(path: str, art: str, exports: list[str], text: str,
              route: str = "its layout row's `exports:` in lockstep.yaml") -> dict[str, str]:
    """Problem key -> plain-words problem, for one file's text against its declared exports."""
    declared: dict[str, str | None] = {}
    for entry in exports:
        try:
            name, signature = parse_export(entry)
        except ValueError:
            continue  # a malformed export is behavior 1.2's report, not a change's
        declared[name] = signature
    try:
        symbols = analyze(path, text, {}).symbols
    except SyntaxError:
        return {}  # a file that does not parse is not judged here
    public_all = declared_all(text)
    out: dict[str, str] = {}
    present = {sym.name for sym in symbols}
    for name in declared:
        if name not in present:
            out[f"missing:{name}"] = (
                f"{path} would no longer define {name}, which the plan declares in {art}'s exports. "
                f"Keep it, or remove it from the plan through {route} first.")
    for sym in symbols:
        if not _is_public_symbol(sym, public_all):
            continue
        shown = f"{sym.name}{sym.signature}" if sym.signature else sym.name
        if sym.name not in declared:
            out[f"undeclared:{sym.name}"] = (
                f"{path} would define the {sym.kind} {shown}, which the plan does not declare in {art}'s exports. "
                f"Add it with its types through {route} first, or make it private "
                "(a name starting with _).")
        elif sym.kind == "function" and declared[sym.name] is not None and sym.signature != declared[sym.name]:
            out[f"signature:{sym.name}:{sym.signature}"] = (
                f"{path} would give {sym.name} the signature {sym.signature}, but the plan ({art}) declares "
                f"{sym.name}{declared[sym.name]}. Change the declared types through {route} "
                "first, or keep the declared signature.")
    return out


def added_symbol_problems(root: Path, rel: str, after: str, before: str | None) -> list[str]:
    """The problems `after` has that `before` (None: a new file) does not, for a planned Python source file; [] otherwise."""
    if not rel.endswith(".py"):
        return []
    for art in target(root).get("planned_artifacts") or []:
        if art.get("kind") == "source" and (art.get("locator") or {}).get("exact_path") == rel:
            exports = [str(e) for e in art.get("exports") or []]
            route = "its layout row's `exports:` in lockstep.yaml"
            now = _problems(rel, art.get("id") or rel, exports, after, route)
            was = _problems(rel, art.get("id") or rel, exports, before, route) if before is not None else {}
            return [msg for key, msg in now.items() if key not in was and (before is not None or not key.startswith("missing:"))]
    return []
