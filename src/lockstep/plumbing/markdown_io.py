"""Single-owner Markdown front-matter, `## Purpose`, and heading parser (no domain imports)."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from lockstep.contracts import first_sentence as _first_sentence, outside_fences
from lockstep.plumbing.config_io import parse_yaml_mapping

SPECS_START = "<!-- lockstep:specs:start -->"
SPECS_END = "<!-- lockstep:specs:end -->"
_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---(?:\s*\n|\Z)", re.DOTALL)
_PURPOSE = re.compile(r"^## Purpose[ \t]*\n+(.+?)(?:\n\s*\n|\Z)", re.MULTILINE | re.DOTALL)
_HEADING = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def parse_front_matter(text: str, *, strict: bool = False, label: str = "Markdown") -> dict[str, Any] | None:
    """Parse leading YAML front matter (`--- ... ---`/`...`) into a dict.

    When `strict=False`, returns None when absent or malformed. When `strict=True`, raises ValueError.
    """
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        if strict:
            raise ValueError(f"Markdown source needs YAML front matter: {label}")
        return None
    end = next((i for i, ln in enumerate(lines[1:], 1) if ln.strip() in ("---", "...")), None)
    if end is None:
        if strict:
            raise ValueError(f"unclosed YAML front matter: {label}")
        return None
    body = "\n".join(lines[1:end])
    try:
        return parse_yaml_mapping(body, label, error_cls=ValueError)
    except ValueError:
        if strict:
            raise
        return None


def strip_front_matter(text: str) -> str:
    """Remove leading `--- ... ---` front matter from Markdown text if present."""
    return _FRONTMATTER.sub("", text.lstrip("\ufeff"), count=1)


def extract_purpose(text: str) -> str:
    """Return normalized body text under `## Purpose` (empty string when absent or starting with `TBD`)."""
    if found := _PURPOSE.search(text):
        body = " ".join(found.group(1).split())
        if body and not body.upper().startswith("TBD"):
            return body
    return ""


def first_heading(text: str) -> str:
    """Return the first level-1 `# Heading` text, or empty string when absent."""
    found = _HEADING.search(text)
    return found.group(1).strip() if found else ""


def spec_summaries(root: Path) -> list[tuple[str, str]]:
    """Return sorted `(capability, one_line_purpose)` pairs for every `openspec/specs/*/spec.md`."""
    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return []
    out: list[tuple[str, str]] = []
    for spec in sorted(specs_dir.glob("*/spec.md")):
        if spec.is_file():
            purpose = extract_purpose(spec.read_text(encoding="utf-8", errors="replace"))
            out.append((spec.parent.name, _first_sentence(purpose) if purpose else ""))
    return out


def render_specs_index(entries: list[tuple[str, str]]) -> str:
    """Render sorted Markdown bullets linking each OpenSpec capability and its 1-line purpose."""
    lines = []
    for capability, purpose in entries:
        link = f"- [{capability}](openspec/specs/{capability}/spec.md)"
        lines.append(f"{link} — {purpose}" if purpose else link)
    return "\n".join(lines)


def _find_specs_markers(text: str) -> tuple[int, int] | None:
    plain_lines = outside_fences(text).splitlines()
    starts = [i for i, line in enumerate(plain_lines) if line.strip() == SPECS_START]
    ends = [i for i, line in enumerate(plain_lines) if line.strip() == SPECS_END]
    if not starts and not ends:
        return None
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError(f"AGENTS.md: lockstep:specs markers must appear as one ordered {SPECS_START} ... {SPECS_END} pair")
    return starts[0], ends[0]


def sync_agents_specs(root: Path, text: str | None = None) -> str | None:
    """Return updated `AGENTS.md` text with synced OpenSpec capability links, or None if not applicable."""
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
    span = _find_specs_markers(original)
    if span is None:
        return None
    start_idx, end_idx = span
    orig_lines = original.splitlines()
    new_lines = [*orig_lines[: start_idx + 1], *render_specs_index(entries).splitlines(), *orig_lines[end_idx:]]
    return "\n".join(new_lines) + ("\n" if original.endswith("\n") else "")


def agents_specs_warnings(root: Path) -> list[str]:
    """Return non-breaking warning(s) when `openspec/specs/` exists and `AGENTS.md` never references it."""
    entries = spec_summaries(root)
    agents = root / "AGENTS.md"
    if not entries or not agents.is_file():
        return []
    text = agents.read_text(encoding="utf-8", errors="replace")
    if _find_specs_markers(text) is not None or "openspec/specs" in text:
        return []
    return [
        f"AGENTS.md has no openspec/specs reference ({len(entries)} OpenSpec spec(s) found); "
        f"add {SPECS_START}...{SPECS_END} (auto-synced by `lockstep check project`) or link `openspec/specs/`."
    ]
