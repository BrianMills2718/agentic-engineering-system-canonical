"""Report a file under a governed folder that `lockstep.yaml` `layout:` does not declare.

Used by both the edit hook (`lockstep.hook`) and the whole-tree check (`lockstep.check`).

Implements: lockstep-guard/a-refusal-lists-the-files-the-plan-allows, lockstep-checks/the-plan-is-openspec-plus-layout-rows

Requirement text (generated):
    lockstep-guard/a-refusal-lists-the-files-the-plan-allows: When the edit hook refuses (or warns
        about) a write to a file the plan does not name, its message SHALL also list the files the
        plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's
        folder first, at most 15, then "and N more".
    lockstep-checks/the-plan-is-openspec-plus-layout-rows: In a repository whose `lockstep.yaml` has
        a `layout:` list, Lockstep SHALL take the planned files from the `layout:` rows (path,
        purpose, the OpenSpec requirements it implements, its tests, optionally its typed exports),
        the governed folders from `governed:`, and the requirement text from OpenSpec. `lockstep
        layout` SHALL create missing planned Python files with a concise module docstring holding
        the row's purpose and its `Implements:` pointer line (without `[[[cog` blocks or copied
        requirement prose), plus stubs for any declared exports, leaving existing files untouched. A
        `governed:` entry ending in `/` covers every path under it, `.` covers the whole repository,
        and any other entry covers that one file or a folder of that name.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from lockstep.aes_bridge import _governed_at, artifact_for_path, is_governed, target, under_governed
from lockstep.layout_plan import has_layout
from lockstep.side_file import SIDE_FILE, load_side_file


def governing_folder(root: Path, rel: str, base: str | None = None) -> str:
    """The governed root `rel` sits under, or an empty string."""
    return next((g for g in _governed_at(root, base) if under_governed(rel, g)), "")


def unplanned_reason(root: Path, rel: str, base: str | None = None) -> str | None:
    """Why `rel` is a file the plan does not declare, with how to declare it; or None.

    Implements: lockstep-checks/generated-wiki-pages-need-no-layout-row

    Requirement text (generated):
        lockstep-checks/generated-wiki-pages-need-no-layout-row: A file under `generated/wiki/`
            SHALL NOT be reported as unplanned in a layout repository, and the Markdown file cap
            SHALL NOT count it.

    None when the layout plan declares the file, when it is a generated wiki page, or when it is
    outside every governed folder. While the side file cannot be read, every path except
    `lockstep.yaml` itself is refused so a broken side file cannot let an edit through.
    """
    try:
        load_side_file(root, base)
    except ValueError as exc:
        if rel == SIDE_FILE:
            return None
        return f"{rel} cannot be checked against the side file: {exc}. Fix {SIDE_FILE} first."
    if artifact_for_path(root, rel) is not None:
        return None
    if has_layout(root) and ((PurePosixPath(rel).parent == PurePosixPath("generated/wiki") and rel.endswith(".md"))
                             or rel in ("generated/INDEX.md", "generated/files.md")):
        return None  # generator output of `lockstep check project` (lockstep.layout_wiki), not a planned file
    if is_governed(root, rel, base):
        return (f"{rel} is not in the plan: it is under the governed folder {governing_folder(root, rel, base)}, "
                f"and no `layout:` row in {SIDE_FILE} names it. Add a row for it (path, purpose, the OpenSpec "
                "requirements it implements, its tests) and have the plan approved first.")
    return None


def allowed_listing(root: Path, rel: str, cap: int = 15) -> str:
    """Plain text listing the files the plan does allow, for a refusal of `rel`; the same governed folder first.

    Reads the planned artifacts from `lockstep.yaml` `layout:` rows. At most `cap` paths are shown,
    then "and N more". An empty string when the plan names no file.
    """
    paths = sorted({(a.get("locator") or {}).get("exact_path") or "" for a in target(root).get("planned_artifacts") or []} - {""})
    folder = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
    paths.sort(key=lambda p: (not p.startswith(folder), p))  # stable: same folder first, each group alphabetical
    if not paths:
        return ""
    lines = ["The plan does allow these files:", *[f"  {p}" for p in paths[:cap]]]
    if len(paths) > cap:
        lines.append(f"  and {len(paths) - cap} more")
    return "\n".join(lines)
