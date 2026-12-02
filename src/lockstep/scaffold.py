"""`python -m lockstep.scaffold`: create every file the plan declares that does not exist yet.

Each new source or test file gets a module docstring holding a cog block for
its planned artifact, so `make project` can write the plan's words into it.
Existing files are never touched. Prints what it created.

Implements: lockstep-plan-format/the-plan-is-openspec-plus-layout-rows
"""

from __future__ import annotations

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


def layout() -> int:
    """`lockstep layout`: create every planned file that does not exist yet (pointer-only in layout repos; cog in legacy `.aes`)."""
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
