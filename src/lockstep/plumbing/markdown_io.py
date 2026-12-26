"""Single-owner Markdown front-matter, `## Purpose`, and heading parser (no domain imports)."""

from __future__ import annotations

import re
from typing import Any

from lockstep.plumbing.config_io import parse_yaml_mapping

_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---(?:\s*\n|\Z)", re.DOTALL)
_PURPOSE = re.compile(r"^## Purpose[ \t]*\n+(.+?)(?:\n\s*\n|\Z)", re.MULTILINE | re.DOTALL)
_HEADING = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def parse_front_matter(text: str, *, strict: bool = False, label: str = "Markdown") -> dict[str, Any] | None:
    """Parse leading YAML front matter (`--- ... ---`/`...`) into a dict.

    When `strict=False`, returns None when absent or malformed. When `strict=True`, raises ValueError.
    """
    lines = text.splitlines()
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
    return _FRONTMATTER.sub("", text, count=1)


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
