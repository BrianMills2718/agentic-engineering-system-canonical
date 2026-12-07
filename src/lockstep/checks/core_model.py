"""AGENTS.md OpenSpec capability index sync and adopt-when-changed `## Core Model` check.

Implements: lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers,
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md

Requirement text (generated):
    lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers: When a
        repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone
        pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside
        fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL
        write the sorted list of capabilities as `-
        [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `##
        Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers
        while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale
        AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or
        duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with
        `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no
        `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and
        `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!--
        lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md: `lockstep check
        core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:`
        so existing consumer repositories receive a non-breaking adopt-when-changed warning until
        they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any
        `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>`
        (including untracked spec files). When no `AGENTS.md` exists at the repository root, or
        `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no
        `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0`
        and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt
        repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current
        Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with
        `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with
        `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or
        failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean
        `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess

from lockstep.checks.changed import compare_with, outside_fences

SPECS_START = "<!-- lockstep:specs:start -->"
SPECS_END = "<!-- lockstep:specs:end -->"
_CORE_MODEL_HEADING = re.compile(
    r"^##[ \t]+(?:Core Model|Current Working Baseline)(?:\b|$)", re.IGNORECASE | re.MULTILINE
)
_TBD_PREFIX = re.compile(r"^TBD(?:\b|$)", re.IGNORECASE)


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


def _first_sentence(prose: str, limit: int = 160) -> str:
    """Return a clean one-line first-sentence summary trimmed to `limit` characters."""
    flat = " ".join(prose.split())
    if not flat:
        return ""
    first = re.split(r"(?<=[.!?])\s", flat)[0]
    return first if len(first) <= limit else first[: limit - 3].rstrip() + "..."


def _spec_purpose(text: str) -> str:
    """Extract a 1-line `## Purpose` first sentence from a spec, skipping empty or `TBD` placeholders."""
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() == "## Purpose":
            collected: list[str] = []
            for body_line in lines[idx + 1 :]:
                stripped = body_line.strip()
                if not stripped:
                    if collected:
                        break
                    continue
                if stripped.startswith("#"):
                    break
                collected.append(stripped)
            purpose = " ".join(collected)
            if not purpose or _TBD_PREFIX.match(purpose):
                return ""
            return _first_sentence(purpose)
    return ""


def spec_summaries(root: Path) -> list[tuple[str, str]]:
    """Return sorted `(capability, one_line_purpose)` pairs for every `openspec/specs/*/spec.md`."""
    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return []
    entries: list[tuple[str, str]] = []
    for spec in sorted(specs_dir.glob("*/spec.md")):
        if spec.is_file():
            entries.append((spec.parent.name, _spec_purpose(spec.read_text(encoding="utf-8", errors="replace"))))
    return entries


def render_specs_index(entries: list[tuple[str, str]]) -> str:
    """Render sorted Markdown bullets linking each OpenSpec capability and its 1-line purpose."""
    lines: list[str] = []
    for capability, purpose in entries:
        link = f"- [{capability}](openspec/specs/{capability}/spec.md)"
        lines.append(f"{link} — {purpose}" if purpose else link)
    return "\n".join(lines)


def _find_marker_lines(text: str) -> tuple[int, int] | None:
    """Locate one ordered standalone `lockstep:specs` marker pair outside fenced code blocks."""
    plain_lines = outside_fences(text).splitlines()
    starts = [i for i, line in enumerate(plain_lines) if line.strip() == SPECS_START]
    ends = [i for i, line in enumerate(plain_lines) if line.strip() == SPECS_END]
    if not starts and not ends:
        return None
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError(
            f"AGENTS.md: lockstep:specs markers must appear as one ordered {SPECS_START} ... {SPECS_END} pair"
        )
    return starts[0], ends[0]


def sync_agents_specs(root: Path, text: str | None = None) -> str | None:
    """Return updated `AGENTS.md` text with synced OpenSpec capability links, or None if not applicable.

    Implements: lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers

    Requirement text (generated):
        lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers: When a
            repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered
            standalone pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->`
            markers outside fenced code blocks, `lockstep check project` (and `PostToolUse`
            `lockstep refresh`) SHALL write the sorted list of capabilities as `-
            [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line
            `## Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those
            markers while preserving all surrounding prose; `lockstep check project --check` SHALL
            report `stale AGENTS.md` and exit 1 without writing when out of date, and malformed,
            unmatched, or duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists
            with `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains
            no `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and
            `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!--
            lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.
    """
    entries = spec_summaries(root)
    if not entries:
        return None
    agents = root / "AGENTS.md"
    if text is None:
        if not agents.is_file():
            return None
        original = agents.read_text(encoding="utf-8")
    else:
        original = text
    span = _find_marker_lines(original)
    if span is None:
        return None
    start_idx, end_idx = span
    orig_lines = original.splitlines()
    rendered = render_specs_index(entries).splitlines()
    new_lines = [*orig_lines[: start_idx + 1], *rendered, *orig_lines[end_idx:]]
    suffix = "\n" if original.endswith("\n") else ""
    return "\n".join(new_lines) + suffix


def agents_specs_warnings(root: Path) -> list[str]:
    """Return non-breaking warning(s) when `openspec/specs/` exists and `AGENTS.md` never references it.

    Implements: lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers

    Requirement text (generated):
        lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers: When a
            repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered
            standalone pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->`
            markers outside fenced code blocks, `lockstep check project` (and `PostToolUse`
            `lockstep refresh`) SHALL write the sorted list of capabilities as `-
            [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line
            `## Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those
            markers while preserving all surrounding prose; `lockstep check project --check` SHALL
            report `stale AGENTS.md` and exit 1 without writing when out of date, and malformed,
            unmatched, or duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists
            with `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains
            no `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and
            `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!--
            lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.
    """
    entries = spec_summaries(root)
    agents = root / "AGENTS.md"
    if not entries or not agents.is_file():
        return []
    text = agents.read_text(encoding="utf-8", errors="replace")
    if _find_marker_lines(text) is not None or "openspec/specs" in text:
        return []
    return [
        f"AGENTS.md has no openspec/specs reference ({len(entries)} OpenSpec spec(s) found); "
        f"add {SPECS_START}...{SPECS_END} (auto-synced by `lockstep check project`) or link `openspec/specs/`."
    ]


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
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    untracked = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "--", "openspec/specs"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    return sorted({p for p in (*diff, *untracked) if p and _is_capability_spec(p) and (root / p).is_file()})


def check(root: Path, base: str = "origin/main", *, prototype_exempt: bool = False) -> Result:
    """Adopt-when-changed check verifying `AGENTS.md` has `## Core Model` when OpenSpec specs change.

    Implements: lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md

    Requirement text (generated):
        lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md: `lockstep check
            core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in
            `checks:` so existing consumer repositories receive a non-breaking adopt-when-changed
            warning until they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether
            any `openspec/specs/*/spec.md` file was added or modified since the merge base with
            `<rev>` (including untracked spec files). When no `AGENTS.md` exists at the repository
            root, or `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or
            no `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ...
            exit=0` and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a
            non-exempt repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or
            `## Current Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing
            with `has_core_model=1 exit=0` when present, and reporting `missing-core-model
            AGENTS.md` with `has_core_model=0 exit=1` (converted to a non-blocking warning under
            default `warn` mode, or failing with exit 1 under `checks.core-model: block`) when
            absent. A non-boolean `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a
            configuration error.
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
