"""Read OpenSpec requirements for `lockstep.layout_plan`.

OpenSpec is the approved single store of requirement text. A requirement is a heading
`### Requirement: <name>` in `openspec/specs/<capability>/spec.md` (or an active change under
`openspec/changes/<name>/specs/`, which wins over the spec).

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

from pathlib import Path
import re

_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
_REQUIREMENT = re.compile(r"^#{3,4}[ \t]+Requirement:[ \t]*(.+?)[ \t]*$")
_SCENARIO = re.compile(r"^#{3,4}[ \t]+Scenario:")
_FENCE = re.compile(r"^[ \t]*(?:```|~~~)")


def requirement_slug(name: str) -> str:
    """The ID part of a requirement heading: lowercase words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _spec_files(root: Path) -> list[tuple[Path, bool]]:
    """Each spec file to read, with whether it is an active change's delta: the specs, then the active changes."""
    specs = sorted((root / "openspec" / "specs").glob("*/spec.md"))
    changes = sorted(f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive")
    return [(f, False) for f in specs] + [(f, True) for f in changes]


def _parse(spec: Path, root: Path, delta: bool) -> dict[str, tuple[str, str]]:
    """Requirement ID -> (spec path relative to root, the requirement's block word for word) for one spec file."""
    capability = spec.parent.name
    rel = spec.relative_to(root).as_posix()
    found: dict[str, tuple[str, str]] = {}
    ident = ""
    block: list[str] | None = None
    fenced = False
    removed = False

    def close() -> None:
        if block is not None:
            found[ident] = (rel, "\n".join(block).rstrip())

    for line in spec.read_text(encoding="utf-8", errors="replace").splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (heading := _HEADING.match(line)):
            requirement = _REQUIREMENT.match(line)
            if requirement or not (_SCENARIO.match(line) and block is not None):
                close()
                block = None
                if heading.group(1) == "##":
                    removed = delta and heading.group(2).upper().startswith("REMOVED")
                if requirement and not removed:
                    ident = f"{capability}/{requirement_slug(requirement.group(1))}"
                    block = []
        if block is not None:
            block.append(line)
    close()
    return found


def read_requirements(root: Path) -> dict[str, str]:
    """Every requirement ID the specs and active changes under `root` define, with its block word for word."""
    found: dict[str, tuple[str, str]] = {}
    for spec, delta in _spec_files(root):
        found.update(_parse(spec, root, delta))
    return {ident: text for ident, (_, text) in found.items()}
