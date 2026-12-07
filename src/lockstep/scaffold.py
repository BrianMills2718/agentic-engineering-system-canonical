"""`python -m lockstep.scaffold`: create every file the plan declares that does not exist yet and sync exports from AST.

Each new planned Python file gets a concise module docstring holding its purpose and
`Implements:` pointer line, plus stubs for declared exports. Existing files are never touched.

Implements: lockstep-checks/the-plan-is-openspec-plus-layout-rows,
    lockstep-checks/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml

Requirement text (generated):
    lockstep-checks/the-plan-is-openspec-plus-layout-rows: In a repository whose `lockstep.yaml` has
        a `layout:` list, Lockstep SHALL take the planned files from the `layout:` rows (path,
        purpose, the OpenSpec requirements it implements, its tests, optionally its typed exports),
        the governed folders from `governed:`, and the requirement text from OpenSpec. `lockstep
        layout` SHALL create missing planned Python files with a concise module docstring holding
        the row's purpose and its `Implements:` pointer line (without `[[[cog` blocks or copied
        requirement prose), plus stubs for any declared exports, leaving existing files untouched. A
        `governed:` entry ending in `/` covers every path under it, `.` covers the whole repository,
        and any other entry covers that one file or a folder of that name.
    lockstep-checks/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml: `lockstep
        layout sync` MUST read typed public signatures from Python source files via AST (without
        executing code), default to propose/check mode (reporting drift without modifying
        `lockstep.yaml`), apply updates atomically with wide YAML formatting (`width=4096`,
        preserving comments and avoiding trailing-space re-wrapping) only when `--write` is passed,
        refuse untyped public functions instead of mirroring them, compare normalized signatures via
        `parse_export`, exit 2 on Python syntax errors, and strip only a leading `./` prefix from
        `--file` paths.
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
import tempfile
from pathlib import Path

from lockstep.aes_bridge import find_root, target
from lockstep.symbol_gate import declared_all


def _layout_stub(art: dict) -> str:
    """Pointer-only Python stub for a layout row: purpose, Implements: line, and declared export stubs."""
    purpose = (art.get("purpose") or "").strip().rstrip(".")
    head = (purpose[0].upper() + purpose[1:] + ".") if purpose else "Planned module."
    reqs = [str(r).strip() for r in (art.get("semantic_justification_refs") or art.get("requirements") or []) if str(r).strip()]
    doc = f'"""{head}\n\nImplements: {", ".join(reqs)}\n"""\n' if reqs else f'"""{head}"""\n'
    stubs = []
    for sig in art.get("exports") or []:
        sig = str(sig).strip()
        if not sig:
            continue
        if sig.startswith(("class ", "def ", "async def ")):
            stubs.append(f"{sig.rstrip(':')}:\n    \"\"\"Planned export.\"\"\"\n    pass\n")
        elif "(" in sig:
            stubs.append(f"def {sig.rstrip(':')}:\n    \"\"\"Planned export.\"\"\"\n    pass\n")
        else:
            stubs.append(f"{sig}\n")
    return doc + ("\n\n" + "\n\n".join(stubs) if stubs else "")


def main() -> int:
    root = find_root(Path.cwd())
    if root is None:
        print("scaffold: no lockstep.yaml layout here or above", file=sys.stderr)
        return 1
    made = []
    for art in target(root).get("planned_artifacts") or []:
        rel = (art.get("locator") or {}).get("exact_path")
        if not rel or not rel.endswith(".py"):
            continue
        path = root / rel
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_layout_stub(art))
        made.append(f"{rel}  ({art['id']})")
    print("scaffold: created\n  " + "\n  ".join(made) if made else "scaffold: every planned file already exists")
    return 0


def _untyped_export(entry: str) -> list[str]:
    """Parameter names (and 'return') lacking type annotations on a function export string."""
    if "(" not in entry:
        return []
    fn = ast.parse(f"def {entry}:\n    pass\n").body[0]
    if not isinstance(fn, ast.FunctionDef):
        return []
    a = fn.args
    params = [*a.posonlyargs, *a.args, *a.kwonlyargs]
    if a.vararg:
        params.append(a.vararg)
    if a.kwarg:
        params.append(a.kwarg)
    missing = [p.arg for p in params if p.annotation is None]
    return [*missing, *(["return"] if fn.returns is None else [])]


def _python_exports(path: Path, rel: str) -> tuple[list[str], list[str]]:
    """Return (public export strings matching python_ast, untyped descriptions); raises SyntaxError."""
    from lockstep.python_ast import analyze

    text = path.read_text(encoding="utf-8")
    ast.parse(text, filename=str(path))  # fail explicitly on SyntaxError
    public_all = declared_all(text)
    exports: list[str] = []
    untyped: list[str] = []
    for sym in analyze(rel, text, {}).symbols:
        if sym.kind not in ("function", "class"):
            continue
        if public_all is not None and sym.name not in public_all:
            continue
        entry = f"{sym.name}{sym.signature}" if (sym.kind == "function" and sym.signature) else sym.name
        if sym.kind == "function" and (missing := _untyped_export(entry)):
            untyped.append(f"{rel}: {sym.name} missing types for {', '.join(missing)}")
        exports.append(entry)
    return exports, untyped


def _normalized_exports(entries: list[str]) -> list[tuple[str, str | None]] | None:
    from lockstep.python_ast import parse_export
    try:
        return [parse_export(e) for e in entries]
    except ValueError:
        return None


def _sync_rows(root: Path, rows: list, requested: set[str], write_changes: bool) -> tuple[list[str], list[str]]:
    """Compare or update `exports:` for selected Python layout rows; return (drifted paths, untyped errors)."""
    from ruamel.yaml.scalarstring import SingleQuotedScalarString

    drifted: list[str] = []
    untyped: list[str] = []
    for row in rows:
        rel = str(row.get("path") or "").strip() if isinstance(row, dict) else ""
        if not rel.endswith(".py"):
            continue
        if (requested and rel not in requested) or (not requested and not row.get("exports")):
            continue
        src = root / rel
        if not src.is_file():
            continue
        wanted, bad = _python_exports(src, rel)
        untyped.extend(bad)
        current = [str(e) for e in (row.get("exports") or [])]
        if _normalized_exports(current) == _normalized_exports(wanted):
            continue
        drifted.append(rel)
        if write_changes and not bad:
            row["exports"] = [SingleQuotedScalarString(e) if (":" in e or "(" in e) else e for e in wanted]
    return drifted, untyped


def _atomic_dump(yml, data: object, path: Path) -> None:
    """Write YAML to a sibling temporary file and atomically replace `path`."""
    fd, tmp_name = tempfile.mkstemp(prefix=".lockstep-sync-", suffix=".yaml", dir=str(path.parent))
    tmp = Path(tmp_name)
    replaced = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            yml.dump(data, fh)
        os.replace(tmp, path)
        replaced = True
    finally:
        if not replaced:
            tmp.unlink(missing_ok=True)


def _finish_sync(yml, data: object, side_path: Path, drifted: list[str], untyped: list[str], write_changes: bool) -> int:
    if untyped:
        for line in untyped:
            print(f"untyped-export {line}")
        print(f"RESULT layout-sync untyped={len(untyped)} exit=1")
        return 1
    if not drifted:
        print("RESULT layout-sync changed=0 exit=0")
        return 0
    if not write_changes:
        for rel in drifted:
            print(f"stale-exports {rel}")
        print(f"RESULT layout-sync stale={len(drifted)} exit=1")
        return 1
    _atomic_dump(yml, data, side_path)
    for rel in drifted:
        print(f"synced        {rel}")
    print(f"RESULT layout-sync changed={len(drifted)} exit=0")
    return 0


def sync_exports(argv: list[str] | None = None) -> int:
    """`lockstep layout sync [--repo PATH] [--file PATH ...] [--write|--check]`: propose or write `exports:` from AST."""
    from ruamel.yaml import YAML

    ap = argparse.ArgumentParser(prog="lockstep layout sync", description="propose or write layout exports from Python AST")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--file", dest="files", action="append", default=[], help="sync these planned .py paths (repeatable)")
    ap.add_argument("--write", action="store_true", help="atomically write synced exports into lockstep.yaml")
    ap.add_argument("--check", action="store_true", help="report drift and exit 1 without editing lockstep.yaml (default)")
    args = ap.parse_args(argv or [])
    write_changes = bool(args.write and not args.check)
    root = args.repo.resolve()
    side_path = root / "lockstep.yaml"
    if not side_path.is_file():
        print(f"layout sync: {side_path} not found", file=sys.stderr)
        return 2
    yml = YAML()
    yml.preserve_quotes = True
    yml.width = 4096
    data = yml.load(side_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("layout"), list):
        print("layout sync: lockstep.yaml has no `layout:` list", file=sys.stderr)
        return 2
    requested = {f.strip().removeprefix("./") for f in args.files if f.strip()}
    try:
        drifted, untyped = _sync_rows(root, data["layout"], requested, write_changes)
    except SyntaxError as exc:
        print(f"layout sync: syntax error in {exc.filename}: line {exc.lineno}: {exc.msg}", file=sys.stderr)
        return 2
    return _finish_sync(yml, data, side_path, drifted, untyped, write_changes)


def layout(argv: list[str] | None = None) -> int:
    """`lockstep layout [sync ...]`: create missing planned files, or sync `exports:` from Python AST."""
    if argv and argv[0] == "sync":
        return sync_exports(argv[1:])
    return main()


if __name__ == "__main__":
    raise SystemExit(main())
