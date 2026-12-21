"""Shared Lockstep data contracts, constants, and pure text helpers (stdlib only; zero internal imports)."""

from __future__ import annotations

import re
import subprocess
from typing import NamedTuple

SIDE_FILE = "lockstep.yaml"
LIKEC4 = "likec4@1.60.0"
DEFAULT_HUMAN_PATTERN = r"\bBrian\b"
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


class ConfigError(ValueError):
    """A malformed setting in `lockstep.yaml` (bad YAML, wrong type, or unknown enum value)."""


class TimedCheck(NamedTuple):
    """One streamed repository check: its completed process, elapsed seconds, and per-line timestamps."""

    result: subprocess.CompletedProcess[str]
    elapsed: float
    stamps: list[tuple[float, str]]


def outside_fences(text: str) -> str:
    """Return `text` with fenced code blocks removed so quoted format examples do not match rules."""
    kept: list[str] = []
    fence = ""
    for line in text.splitlines():
        mark = _FENCE.match(line)
        if not fence:
            if mark:
                fence = mark.group(1)
            else:
                kept.append(line)
        elif mark and mark.group(1).startswith(fence) and not line.strip().strip(fence[0]):
            fence = ""
    return "\n".join(kept)
