"""Read the Lockstep layout plan (`lockstep.yaml` + OpenSpec) and committed git blobs.

Implements: lockstep-checks/the-plan-is-openspec-plus-layout-rows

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
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from lockstep.layout_plan import SIDE_FILE, SOURCE, governed, has_layout, layout_context, target_from_layout


def find_root(start: Path) -> Path | None:
    """Nearest directory at or above `start` holding a `lockstep.yaml` whose `layout:` is the plan."""
    start = start.resolve()
    for candidate in [start, *start.parents]:
        if has_layout(candidate):
            return candidate
    return None


def plan_name(root: Path) -> str:
    """Where this repository's plan is written, for messages."""
    return SOURCE


def context(root: Path, subject: str) -> dict:
    """The layout row's context; fails loudly on an unknown ID."""
    return layout_context(root, subject)


def target(root: Path) -> dict:
    """The layout plan in `planned_artifacts` dict shape."""
    return target_from_layout(root)


def governed_roots(root: Path) -> list[str]:
    """Folders under which every file must be planned."""
    return governed(root)


def under_governed(relpath: str, entry: str) -> bool:
    """Whether one `governed:` entry covers `relpath`: an entry ending in `/` covers every path under it, `.` covers
    the whole repository, and any other entry covers that file or a folder of that name (so `Makefile` does not
    cover `Makefile.bak`)."""
    if entry in (".", "./"):
        return True
    if entry.endswith("/"):
        return relpath.startswith(entry)
    return relpath == entry or relpath.startswith(entry + "/")


def artifact_for_path(root: Path, relpath: str) -> str | None:
    """Artifact ID for a planned path, or None."""
    for art in target(root).get("planned_artifacts") or []:
        if (art.get("locator") or {}).get("exact_path") == relpath:
            return art["id"]
    return None


def committed_text(root: Path, ref: str, relpath: str) -> str | None:
    """The text of `relpath` as committed at `ref`, or None when no file is there.

    Read from the object store, never the working tree, so a change cannot rewrite what is read (issue #67).
    """
    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
                              capture_output=True, text=True)
    if git("cat-file", "-t", f"{ref}:{relpath}").stdout.strip() != "blob":
        return None
    shown = git("show", f"{ref}:{relpath}")
    if shown.returncode != 0:
        raise RuntimeError(f"git show {ref}:{relpath} failed: {shown.stderr.strip()[:300]}")
    return shown.stdout


def _cli_root(prog: str, doc: str | None, argv: list[str] | None = None) -> Path | None:
    """Parse `--root DIR` for a Lockstep CLI and return its project root, printing to stderr if missing."""
    ap = argparse.ArgumentParser(prog=prog, description=(doc or "").splitlines()[0] if doc else "")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)
    root = find_root(args.root)
    if root is None:
        print(f"no lockstep.yaml layout at or above {args.root}", file=sys.stderr)
    return root


def _governed_at(root: Path, base: str | None = None) -> list[str]:
    """`governed:` folders at `base` (when committed there), else from the working tree."""
    if base is not None and (text := committed_text(root, base, SIDE_FILE)) is not None:
        import yaml
        data = yaml.safe_load(text) or {}
        if isinstance(data, dict) and isinstance(data.get("governed"), list):
            return [g.strip() for g in data["governed"] if isinstance(g, str) and g.strip()]
    return governed_roots(root)


def is_governed(root: Path, relpath: str, base: str | None = None) -> bool:
    """True when `relpath` sits under any configured `governed:` folder (read at `base` when given)."""
    return any(under_governed(relpath, g) for g in _governed_at(root, base))
