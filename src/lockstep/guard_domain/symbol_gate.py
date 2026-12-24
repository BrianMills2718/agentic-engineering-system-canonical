"""Report the public functions and classes, and the declared signatures, that a change to a planned file adds against the plan (behavior 5.5).

The edit hook (`lockstep.hook`) and the before-commit check (`lockstep.checks_domain.check_layout`) both ask this module one
question about one planned Python source file: given its text before and after the change, which
problems does the change add? A problem is a public top-level function or class (its name does not
start with `_`) that the file's `exports` in the plan do not name, or a declared function whose
signature in the code differs from the declared one. The text is parsed the way AES reads it
(`characterize_python.analyze`), never imported or run, so a hostile file cannot act here.

Only added problems count: one already in the text before the change is behavior 1.2's and 5.3's
report (`make check`), so an agent is never refused for drift it did not cause.

Status: Active; checks declared public exports and protects auto-synced requirement docstrings from hand-edits.

Implements: symbol-gate/symbol-gate-honors-all-when-present

Requirement text (generated):
    symbol-gate/symbol-gate-honors-all-when-present: When a planned Python source file declares a
        static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat
        `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__`
        are not flagged as undeclared public exports.
"""

from __future__ import annotations

import ast
from pathlib import Path

from lockstep.plumbing.layout_io import target
from lockstep.plumbing.python_ast import analyze, parse_export
from lockstep.plumbing.symbol_io import (
    _all_node_value,
    _is_public_symbol,
    _problems,
    added_symbol_problems,
    declared_all,
)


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
