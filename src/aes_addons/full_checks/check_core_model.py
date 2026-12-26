"""AGENTS.md OpenSpec capability index sync and adopt-when-changed `## Core Model` check.

Status: Available (opt-in; off under `profile: lean`); enforces `AGENTS.md` core-model section and skips prototype-exempt repos.

Implements: check-core-model/core-model-spec-changes-check-for-core-model-in-agents-md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess

from lockstep.contracts import outside_fences
from lockstep.plumbing.git_io import compare_with
from lockstep.plumbing.markdown_io import (
    SPECS_END as SPECS_END,
    SPECS_START as SPECS_START,
    agents_specs_warnings as agents_specs_warnings,
    render_specs_index as render_specs_index,
    spec_summaries as spec_summaries,
    sync_agents_specs as sync_agents_specs,
)

_CORE_MODEL_HEADING = re.compile(
    r"^##[ \t]+(?:Core Model|Current Working Baseline)(?:\b|$)", re.IGNORECASE | re.MULTILINE
)


@dataclass
class Result:
    """Outcome of `lockstep check core-model` against a base revision."""

    base: str
    specs_changed: list[str] = field(default_factory=list)
    has_core_model: bool = False
    skipped: str = ""

    @property
    def ok(self) -> bool:
        """True when skipped, no specs changed, or `AGENTS.md` carries a Core Model section."""
        return bool(self.skipped) or not self.specs_changed or self.has_core_model


def has_core_model_section(text: str) -> bool:
    """True when `text` has a level-2 `## Core Model` or `## Current Working Baseline` heading outside code fences."""
    return bool(_CORE_MODEL_HEADING.search(outside_fences(text)))


def _is_capability_spec(rel: str) -> bool:
    parts = Path(rel).parts
    return len(parts) == 4 and parts[0] == "openspec" and parts[1] == "specs" and parts[3] == "spec.md"


def changed_spec_files(root: Path, start: str) -> list[str]:
    """Return sorted `openspec/specs/*/spec.md` paths added or modified since `start` (including untracked files)."""
    diff = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", "--diff-filter=AM", start, "--", "openspec/specs"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout.splitlines()
    untracked = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "--", "openspec/specs"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout.splitlines()
    return sorted({p for p in (*diff, *untracked) if p and _is_capability_spec(p) and (root / p).is_file()})


def check(root: Path, base: str = "origin/main", *, prototype_exempt: bool = False) -> Result:
    """Adopt-when-changed check verifying `AGENTS.md` has `## Core Model` when OpenSpec specs change.


    """
    root = Path(root)
    if prototype_exempt:
        return Result(base, skipped="prototype_exempt")
    agents = root / "AGENTS.md"
    if not agents.is_file():
        return Result(base, skipped="no AGENTS.md")
    start = compare_with(root, base)
    if start is None:
        return Result(base, skipped=f"base {base} not found")
    specs = changed_spec_files(root, start)
    has_section = has_core_model_section(agents.read_text(encoding="utf-8", errors="replace"))
    return Result(base, specs_changed=specs, has_core_model=has_section)
