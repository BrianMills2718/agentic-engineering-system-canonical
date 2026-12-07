"""Report the public functions and classes, and the declared signatures, that a change to a planned file adds against the plan (behavior 5.5).

The edit hook (`lockstep.hook`) and the before-commit check (`lockstep.check`) both ask this module one
question about one planned Python source file: given its text before and after the change, which
problems does the change add? A problem is a public top-level function or class (its name does not
start with `_`) that the file's `exports` in the plan do not name, or a declared function whose
signature in the code differs from the declared one. The text is parsed the way AES reads it
(`characterize_python.analyze`), never imported or run, so a hostile file cannot act here.

Only added problems count: one already in the text before the change is behavior 1.2's and 5.3's
report (`make check`), so an agent is never refused for drift it did not cause.

Implements: lockstep-checks/every-refusal-in-a-layout-repository-names-a-layout-command,
    lockstep-checks/symbol-gate-honors-all-when-present

Requirement text (generated):
    lockstep-checks/every-refusal-in-a-layout-repository-names-a-layout-command: In a layout
        repository, the whole-tree commit check SHALL judge a planned file's docstring the same way
        the edit hook does (allowing pointer-only files). A refusal for an undeclared, removed or
        retyped public symbol SHALL name the file's layout row `exports:` in lockstep.yaml as where
        to declare it. Every edit-hook refusal SHALL end by pointing to the layout rows in
        `lockstep.yaml` and to `uv run lockstep show <file>`, and SHALL NOT point to `python -m
        lockstep.wiki`.
    lockstep-checks/symbol-gate-honors-all-when-present: When a planned Python source file declares
        a static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat
        `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__`
        are not flagged as undeclared public exports.
"""

from __future__ import annotations

import ast
from pathlib import Path

from lockstep.python_ast import analyze, parse_export

from lockstep.aes_bridge import target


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
            # Q38: the plan names it and the text lacks it; counted only when the text before had it.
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
            # A new file is judged whole for what it adds; an export it does not define yet is unwritten, not removed.
            return [text for key, text in now.items() if key not in was and (before is not None or not key.startswith("missing:"))]
    return []


def text_after(call: dict, path: Path) -> str | None:
    """The file's text once an Edit, MultiEdit or Write call (or OpenHands' create or str_replace) is applied; None when unknown."""
    tin = call.get("tool_input") or {}
    name = call.get("tool_name")
    if name == "Write" and isinstance(tin.get("content"), str):
        return tin["content"]
    if name in ("file_editor", "str_replace_editor"):  # OpenHands' editor (the Project Brain runner's agent)
        if tin.get("command") == "create" and isinstance(tin.get("file_text"), str):
            return tin["file_text"]
        if tin.get("command") == "str_replace":
            name, tin = "Edit", {"old_string": tin.get("old_str"), "new_string": tin.get("new_str") or ""}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    edits = tin.get("edits") if name == "MultiEdit" else [tin] if name == "Edit" else None
    if not isinstance(edits, list):
        return None
    for e in edits:
        old, new = e.get("old_string"), e.get("new_string")
        if not isinstance(old, str) or not isinstance(new, str) or old not in text:
            return None
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


_GEN_REQ_HEADER = "Requirement text (generated):"


def _extract_gen_block(doc: str) -> str | None:
    lines = doc.split("\n")
    for i, line in enumerate(lines):
        if line.strip() == _GEN_REQ_HEADER:
            indent = len(line) - len(line.lstrip(" "))
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or (len(lines[j]) - len(lines[j].lstrip(" "))) > indent):
                j += 1
            return "\n".join(lines[i:j]).rstrip()
    return None


def _generated_docstring_blocks(source: str) -> tuple[set[str], dict[str, str]] | None:
    """Return `(symbol_names, {symbol_name: generated_block})` for Python docstrings, or None on SyntaxError."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    names: set[str] = set()
    blocks: dict[str, str] = {}

    def walk(node: ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, prefix: str) -> None:
        key = "<module>" if isinstance(node, ast.Module) else f"{prefix}.{node.name}" if prefix else node.name
        names.add(key)
        doc = ast.get_docstring(node, clean=False)
        if doc and (block := _extract_gen_block(doc)) is not None:
            blocks[key] = block
        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                walk(child, "" if key == "<module>" else key)

    walk(tree, "")
    return names, blocks


def derived_docstring_reason(rel: str, call: dict, path: Path | None) -> str | None:
    """Refusal reason when an edit call modifies lines inside an existing `Requirement text (generated):` docstring block."""
    if not rel.endswith(".py") or path is None or not path.is_file():
        return None
    before = path.read_text(encoding="utf-8", errors="replace")
    if _GEN_REQ_HEADER not in before:
        return None
    after = text_after(call, path)
    if after is None:
        return None
    before_parsed = _generated_docstring_blocks(before)
    if before_parsed is None or not before_parsed[1]:
        return None
    after_parsed = _generated_docstring_blocks(after)
    edited = (any(block not in after for block in before_parsed[1].values()) if after_parsed is None
              else any(name in after_parsed[0] and after_parsed[1].get(name) != block for name, block in before_parsed[1].items()))
    if not edited:
        return None
    return (f"The `{_GEN_REQ_HEADER}` docstring block in {rel} is generated from `openspec/specs/`. "
            "Edit the owning spec in `openspec/specs/` instead, then run `uv run lockstep check project`.")
