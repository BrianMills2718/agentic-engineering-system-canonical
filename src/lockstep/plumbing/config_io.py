"""Single-owner cached YAML loader for `lockstep.yaml` (working tree, git refs, and origin default branch)."""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path, PureWindowsPath
import subprocess
from typing import Any

import yaml

from lockstep.contracts import ConfigError, SIDE_FILE
from lockstep.plumbing.git_io import default_branch

PROFILES = ("lean", "full")
DEFAULT_TASK_PLAN = "docs/planning/task-plan.md"


def parse_profile(data: object) -> str:
    """Return `lean` or `full` from `lockstep.yaml`'s optional `profile:` key (defaults to `full` when absent)."""
    if not isinstance(data, dict):
        return "full"
    raw = data.get("profile")
    if raw is None:
        return "full"
    if not isinstance(raw, str) or raw not in PROFILES:
        raise ConfigError(f"{SIDE_FILE}: profile must be one of {', '.join(PROFILES)}, got {raw!r}")
    return raw


def _bool_option(root: Path, key: str) -> bool:
    data = load_lockstep_yaml(root, error_cls=ValueError)
    if not data:
        return False
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(f"{SIDE_FILE}: {key} must be true or false, not {value!r}")
    return value


def wiki_enabled(root: Path) -> bool:
    """True when `generated_wiki: true` is set in `lockstep.yaml` (enables `docs/INDEX.md` projection)."""
    return _bool_option(root, "generated_wiki")


def file_index_enabled(root: Path) -> bool:
    """True when `file_index: true` is set in `lockstep.yaml` (enables `docs/generated/files.md`)."""
    return _bool_option(root, "file_index")


def docstring_text_enabled(root: Path | None) -> bool:
    """True when downward `Requirement text (generated):` docstring syncing is enabled (`False` default in `lean`, `True` in `full`)."""
    if root is None:
        return True
    data = load_lockstep_yaml(root, error_cls=ValueError)
    if data is None:
        return True
    default = parse_profile(data) != "lean"
    section = data.get("project")
    if section is None:
        return default
    if not isinstance(section, dict):
        raise ValueError(f"{SIDE_FILE}: project must be a mapping, not {type(section).__name__}")
    val = section.get("docstring_text", default)
    if not isinstance(val, bool):
        raise ValueError(f"{SIDE_FILE}: project.docstring_text must be true or false, not {val!r}")
    return val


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


def task_plan_file(section: object, error_cls: type[Exception] = ConfigError) -> str:
    """Resolve the same repository-relative plan location for planning and status."""
    if not isinstance(section, dict):
        raise error_cls("addons.plan-fidelity must be a mapping")
    raw = section.get("plan_file", DEFAULT_TASK_PLAN)
    if not isinstance(raw, str) or not raw.strip():
        raise error_cls("addons.plan-fidelity.plan_file must be a non-empty relative path")
    rel = raw.strip().replace("\\", "/")
    if PureWindowsPath(rel).anchor or ".." in Path(rel).parts:
        raise error_cls("addons.plan-fidelity.plan_file must stay inside the repository")
    return Path(rel).as_posix()
