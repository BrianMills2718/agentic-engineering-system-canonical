"""Single-owner cached YAML loader for `lockstep.yaml` (working tree, git refs, and origin default branch)."""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path
import subprocess
from typing import Any

import yaml

from lockstep.contracts import ConfigError, SIDE_FILE
from lockstep.plumbing.git_io import default_branch


@lru_cache(maxsize=16)
def _parse_yaml_cached(text: str) -> object:
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def parse_yaml_mapping(text: str, label: str = SIDE_FILE, *, error_cls: type[Exception] = ConfigError) -> dict[str, Any]:
    """Parse YAML text into a fresh dict copy; empty YAML returns `{}`; invalid YAML or non-mapping raises `error_cls`."""
    try:
        raw = _parse_yaml_cached(text)
    except yaml.YAMLError as exc:
        raise error_cls(f"{label} is not valid YAML ({exc})") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise error_cls(f"{label} must hold a mapping, not {type(raw).__name__}")
    return copy.deepcopy(raw)


def read_lockstep_text(root: Path, ref: str | None = None) -> str | None:
    """Return `lockstep.yaml` text from the working tree (`ref=None`) or committed at `ref`, or None when absent."""
    if ref is None:
        path = root / SIDE_FILE
        return path.read_text(encoding="utf-8") if path.is_file() else None
    done = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), "show", f"{ref}:{SIDE_FILE}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return done.stdout if done.returncode == 0 else None


def load_lockstep_yaml(root: Path, *, ref: str | None = None, error_cls: type[Exception] = ConfigError) -> dict[str, Any] | None:
    """Read and parse `lockstep.yaml` from the working tree or git `ref`; return None when absent."""
    text = read_lockstep_text(root, ref)
    if text is None:
        return None
    label = f"{SIDE_FILE} at {ref}" if ref else SIDE_FILE
    return parse_yaml_mapping(text, label, error_cls=error_cls)


def default_branch_lockstep_text(root: Path) -> str:
    """Return `lockstep.yaml` text from origin's default branch, or empty string when absent."""
    return read_lockstep_text(root, default_branch(root)) or ""


def load_default_branch_yaml(root: Path, *, error_cls: type[Exception] = ConfigError) -> dict[str, Any]:
    """Read and parse `lockstep.yaml` from origin's default branch (anti-tamper); empty dict when absent."""
    text = default_branch_lockstep_text(root)
    if not text:
        return {}
    return parse_yaml_mapping(text, f"{SIDE_FILE} on the default branch", error_cls=error_cls)
