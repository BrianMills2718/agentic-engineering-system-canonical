"""Shared Lockstep data contracts, constants, and pure text helpers (stdlib only; zero internal imports)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import NamedTuple

__all__ = [
    "ConfigError",
    "DEFAULT_DOCS_LINK_ROOTS",
    "DEFAULT_DOCS_REQUIRED_FILES",
    "DEFAULT_HUMAN_PATTERN",
    "GENERATED_DIRS",
    "GeneratedPaths",
    "LIKEC4",
    "SIDE_FILE",
    "TimedCheck",
    "outside_fences",
    "parse_check_settings",
    "project_graph_problem",
]

SIDE_FILE = "lockstep.yaml"
LIKEC4 = "likec4@1.60.0"
DEFAULT_HUMAN_PATTERN = "brian"
GENERATED_DIRS = ("docs/generated", "generated")
DEFAULT_DOCS_REQUIRED_FILES = (
    "docs/GOAL.md",
    "docs/architecture/arc42.md",
    "docs/architecture/model.c4",
    "docs/decisions/DECISIONS.md",
    "docs/REVIEW_BRIEF.md",
)
DEFAULT_DOCS_LINK_ROOTS = ("docs", "README.md", "AGENTS.md")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


class GeneratedPaths(NamedTuple):
    """Resolved repo-relative paths for Lockstep's auto-generated routing index, wiki, and file catalog."""

    root_dir: Path
    index_page: Path
    files_page: Path
    wiki_dir: Path
    results_page: Path


class ConfigError(ValueError):
    """A malformed setting in `lockstep.yaml` (bad YAML, wrong type, or unknown enum value)."""


class TimedCheck(NamedTuple):
    """One streamed repository check: its completed process, elapsed seconds, and per-line timestamps."""

    result: subprocess.CompletedProcess[str]
    elapsed: float
    stamps: list[tuple[float, str]]


def outside_fences(text: str) -> str:
    """Return text with the lines inside fenced code blocks (and the fence lines) blanked."""
    kept: list[str] = []
    fence = ""
    for line in text.splitlines():
        m = _FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line[m.end():].strip(" \t"):
                fence = ""
            kept.append("")
        elif m and (m.group(1)[0] == "~" or "`" not in line[m.end():]):
            fence = m.group(1)
            kept.append("")
        else:
            kept.append(line)
    return "\n".join(kept)

def project_graph_problem(value: object) -> str | None:
    """Why a `planning.project_graph` value cannot be used, as a phrase, or None when it is a usable path."""
    if not isinstance(value, str) or not value.strip():
        return f"is {value!r}; it must be a path to the project graph's .json file, such as ~/settings/PROJECT_GRAPH.json"
    if "://" in value or value.startswith("git@"):
        return f"is {value!r}, a git address; it must be a local path, because ship reads graph-config.yaml from disk"
    if not value.startswith(("~", "/")):
        return f"is {value!r}, a relative path; start it with ~ or /, since ship runs in many worktrees"
    if not value.endswith(".json"):
        return f"is {value!r}; it must name the graph's .json file, whose folder holds graph-config.yaml"
    return None


def parse_check_settings(data: object, default_override: str = "block") -> tuple[str | None, str]:
    """`(ship.check, ship.check_override)` from parsed lockstep.yaml; raises ConfigError when malformed."""
    ship = data.get("ship") if isinstance(data, dict) else None
    if ship is not None and not isinstance(ship, dict):
        raise ConfigError(f"{SIDE_FILE}: ship must be a mapping")
    cmd = (ship or {}).get("check")
    mode = (ship or {}).get("check_override", default_override)
    if cmd is not None and (not isinstance(cmd, str) or not cmd.strip()):
        raise ConfigError(f'{SIDE_FILE}: ship.check must be a non-empty command text such as "make check", not {cmd!r}')
    mode = "off" if mode is False else mode  # YAML 1.1 reads an unquoted `off` as False
    if mode not in ("off", "warn", "block"):
        raise ConfigError(f"{SIDE_FILE}: ship.check_override must be one of off, warn, block, not {mode!r}")
    return (cmd.strip() if cmd else None), mode
