"""`python -m lockstep.scaffold`: create every file the plan declares that does not exist yet.

Each new source or test file gets a module docstring holding a cog block for
its planned artifact, so `make project` can write the plan's words into it.
Existing files are never touched. Prints what it created.

Implements: lockstep-checks/the-plan-is-openspec-plus-layout-rows,
    lockstep-checks/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

from lockstep.aes_bridge import find_root, target
from lockstep.cogtext import CLOSE, END, OPEN

STUB = '''"""{purpose}

{open} import lockstep.cogtext as c; c.docstring("{art}", indent=0){close}
{end}
"""
'''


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
    from lockstep.layout_plan import has_layout

    root = find_root(Path.cwd())
    if root is None:
        print("scaffold: no .aes/project.yaml or lockstep.yaml layout here or above", file=sys.stderr)
        return 1
    is_layout = has_layout(root)
    made = []
    for art in target(root).get("planned_artifacts") or []:
        rel = (art.get("locator") or {}).get("exact_path")
        if not rel or not rel.endswith(".py"):
            continue
        path = root / rel
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        body = _layout_stub(art) if is_layout else STUB.format(
            purpose=art.get("purpose", "").capitalize() + ".", art=art["id"], open=OPEN, close=CLOSE, end=END)
        path.write_text(body)
        made.append(f"{rel}  ({art['id']})")
    print("scaffold: created\n  " + "\n  ".join(made) if made else "scaffold: every planned file already exists")
    return 0


def _python_exports(path: Path) -> list[str]:
    """Read top-level public functions (with AST signatures) and classes from `path`, never executing it."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            sig = f"({ast.unparse(node.args)})"
            if node.returns is not None:
                sig = f"{sig} -> {ast.unparse(node.returns)}"
            found[node.name] = f"{node.name}{sig}"
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            found[node.name] = node.name
    return list(found.values())


def _sync_rows(root: Path, rows: list, requested: set[str], check_only: bool) -> list[str]:
    """Compare or update `exports:` for each selected Python layout row; return drifted paths."""
    from ruamel.yaml.scalarstring import SingleQuotedScalarString

    drifted: list[str] = []
    for row in rows:
        rel = str(row.get("path") or "").strip() if isinstance(row, dict) else ""
        if not rel.endswith(".py"):
            continue
        if (requested and rel not in requested) or (not requested and not row.get("exports")):
            continue
        src = root / rel
        if not src.is_file():
            continue
        wanted = _python_exports(src)
        if [str(e) for e in (row.get("exports") or [])] == wanted:
            continue
        drifted.append(rel)
        if not check_only:
            row["exports"] = [SingleQuotedScalarString(e) if (":" in e or "(" in e) else e for e in wanted]
    return drifted


def sync_exports(argv: list[str] | None = None) -> int:
    """`lockstep layout sync [--repo PATH] [--file PATH ...] [--check]`: sync `exports:` in lockstep.yaml from Python AST."""
    from ruamel.yaml import YAML

    ap = argparse.ArgumentParser(prog="lockstep layout sync", description="sync layout exports from Python AST signatures")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--file", dest="files", action="append", default=[], help="sync these planned .py paths (repeatable)")
    ap.add_argument("--check", action="store_true", help="report drift and exit 1 without editing lockstep.yaml")
    args = ap.parse_args(argv or [])
    root = args.repo.resolve()
    side_path = root / "lockstep.yaml"
    if not side_path.is_file():
        print(f"layout sync: {side_path} not found", file=sys.stderr)
        return 2
    yml = YAML()
    yml.preserve_quotes = True
    data = yml.load(side_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("layout"), list):
        print("layout sync: lockstep.yaml has no `layout:` list", file=sys.stderr)
        return 2
    requested = {f.strip().lstrip("./") for f in args.files if f.strip()}
    drifted = _sync_rows(root, data["layout"], requested, args.check)
    if not drifted:
        print("RESULT layout-sync changed=0 exit=0")
        return 0
    if args.check:
        for rel in drifted:
            print(f"stale-exports {rel}")
        print(f"RESULT layout-sync stale={len(drifted)} exit=1")
        return 1
    with side_path.open("w", encoding="utf-8") as fh:
        yml.dump(data, fh)
    for rel in drifted:
        print(f"synced        {rel}")
    print(f"RESULT layout-sync changed={len(drifted)} exit=0")
    return 0


def layout(argv: list[str] | None = None) -> int:
    """`lockstep layout [sync ...]`: create missing planned files, or sync `exports:` from Python AST."""
    if argv and argv[0] == "sync":
        return sync_exports(argv[1:])
    from lockstep.layout_plan import has_layout

    root = find_root(Path.cwd())
    if root is None:
        return main()  # it says why there is nothing to lay out
    missing = sorted(p for p in _planned_py(root) if not (root / p).exists())
    code = main()
    if code or not missing or has_layout(root):
        return code
    from cogapp import Cog
    return Cog().main(["cog", "-r", "-c", *(str(root / p) for p in missing)])


def _planned_py(root: Path) -> list[str]:
    return [rel for art in target(root).get("planned_artifacts") or []
            if (rel := (art.get("locator") or {}).get("exact_path")) and rel.endswith(".py")]


if __name__ == "__main__":
    raise SystemExit(main())
