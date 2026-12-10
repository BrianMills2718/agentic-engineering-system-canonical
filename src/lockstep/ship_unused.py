"""Unused-function gate helpers for ship: read a tree's files at once and find definitions nothing names.

Implements: ship/refuse-functions-nothing-uses

Requirement text (generated):
    ship/refuse-functions-nothing-uses: When `maintainability.unused_mode` (read from the same
        `lockstep.yaml` as `max_prod_lines`; values `block`, `report`, `off`, default `report`) is
        not `off` and `checks.maintainability` on the default branch is not `off`, `ship` SHALL list
        every top-level function or class defined in a tracked production `.py` file (the line
        counter's file set) whose name appears as a word nowhere in the tracked files under `src/`,
        `scripts/` and `template/` or in `pyproject.toml` outside the lines of its own definition
        (so a recursive call is not a use). Tests SHALL NOT count as a use. Dunder names and names
        starting with `pytest_` SHALL be exempt; an entry point named in `pyproject.toml` counts as
        used because its name appears there. Names are compared by bare name between `HEAD` and the
        merge base: a name unused on `HEAD` that was unused on the base too SHALL be reported only;
        a name unused on `HEAD` that the branch added, or that was used on the base (the branch
        removed its last use), SHALL refuse the merge under `block`, naming the file and the name,
        and be reported under `report`; `checks.maintainability: warn` turns a refusal into a
        warning. A name that appears only in a comment, a docstring or as another file's same-named
        definition counts as used: the check errs toward letting a merge through. AES's own
        `lockstep.yaml` sets `unused_mode: block`.
"""
from __future__ import annotations

import ast
import re
import subprocess
from collections import Counter
from pathlib import Path

_WORD = re.compile(r"[A-Za-z_]\w*")


def tree_blobs(repo: Path, rev: str, roots: tuple[str, ...]) -> dict[str, bytes]:
    """Tracked files under `roots` at `rev`, by path, read in one `git cat-file --batch` call (submodules skipped)."""
    if not roots:
        return {}
    git = ["git", "-C", str(repo)]
    listed = [p for p in subprocess.run([*git, "ls-tree", "-r", "--name-only", "-z", rev, "--", *roots], check=True,
                                        capture_output=True).stdout.decode("utf-8", "replace").split("\0") if p]
    out = subprocess.run([*git, "cat-file", "--batch"], input="".join(f"{rev}:{p}\n" for p in listed).encode(),
                         check=True, capture_output=True).stdout
    blobs: dict[str, bytes] = {}
    pos = 0
    for path in listed:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        if header[-1] == b"missing" or header[1] != b"blob":
            pos = end + 1 + (0 if header[-1] == b"missing" else int(header[2]) + 1)
            continue
        size = int(header[2])
        blobs[path] = out[end + 1:end + 1 + size]
        pos = end + 2 + size
    return blobs


def unused_definitions(blobs: dict[str, bytes], prod: set[str]) -> set[tuple[str, str]]:
    """`(path, name)` of each top-level function or class in a `prod` file whose name no word in `blobs` holds outside
    its own definition's lines (so recursion is not a use); dunder and `pytest_` names are exempt."""
    words: Counter[str] = Counter()
    texts = {path: blob.decode("utf-8", "replace") for path, blob in blobs.items()}
    for text in texts.values():
        words.update(_WORD.findall(text))
    found: set[tuple[str, str]] = set()
    for path in sorted(prod & texts.keys()):
        try:
            tree = ast.parse(texts[path])
        except SyntaxError:
            continue
        lines = texts[path].splitlines()
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            name = node.name
            if (name.startswith("__") and name.endswith("__")) or name.startswith("pytest_"):
                continue
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
            inside = sum(_WORD.findall(line).count(name) for line in lines[start:node.end_lineno or node.lineno])
            if words[name] <= inside:
                found.add((path, name))
    return found
