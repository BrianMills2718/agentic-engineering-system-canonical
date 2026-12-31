"""Read and check Lockstep's side file, `lockstep.yaml` at the repository root."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from lockstep.contracts import ConfigError, SIDE_FILE, parse_check_settings
from lockstep.plumbing.checks_config import parse_docs_settings, validate_generated_dir
from lockstep.plumbing.config_io import load_lockstep_yaml

SCHEMA = "lockstep.side.v1"
_TOP = {"schema", "profile", "fixed",
        "checks", "sources", "owner", "likec4", "mutation", "maintainability", "docmeta", "docs", "trace", "project",
        "planning", "guard", "rules", "feedback", "session_start",
        "layout", "file_exceptions", "governed", "document_homes", "seams", "projections", "source_base_url",
        "generated_dir", "generated_wiki", "file_index", "prototype_exempt", "ship", "addons"}


class SideFile(NamedTuple):
    fixed: list[str]  # path globs the edit hook refuses rather than warns about (behavior 5.1)
    guard_mode: str | None = None  # `guard.mode`: block, warn, off, or None when absent (behavior 5.1)
    guard_features: tuple[tuple[str, str], ...] = ()  # explicit per-feature `guard.<feature>` overrides
    file_brief: bool = False  # `guard.file_brief`: opt-in once-per-session per-file handover (default off)


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _read(root: Path, base: str | None = None) -> dict | None:
    return load_lockstep_yaml(root, ref=base, error_cls=ValueError)


GUARD_MODES = ("block", "warn", "off")
GUARD_FEATURES = ("derived_targets", "unplanned_files", "document_homes", "symbols", "spec_first")
GUARD_KEYS = ("mode", *GUARD_FEATURES)
_GUARD_BOOL_KEYS = ("file_brief",)
_RETIRED_GUARD_KEYS = frozenset({"context_handover", "reads"})


def _normalize_guard_mode(mode: object) -> str | None:
    if mode is None:
        return None
    normalized = "block" if mode is True else "off" if mode is False else mode
    return normalized if isinstance(normalized, str) and normalized in GUARD_MODES else "block"


def guard_mode(data: dict) -> str | None:
    """`guard.mode` from a parsed side file: `block`, `warn` or `off`, None when absent (invalid reads as `block`)."""
    section = data.get("guard")
    return None if section is None else (_normalize_guard_mode(section.get("mode")) if isinstance(section, dict) else "block")


def guard_modes(data: dict) -> dict[str, str]:
    """Explicit per-feature `guard.<feature>` modes from a parsed side file (invalid values read as `block`)."""
    section = data.get("guard")
    if not isinstance(section, dict):
        return {}
    out: dict[str, str] = {}
    for key in GUARD_FEATURES:
        if key in section and section[key] is not None:
            out[key] = _normalize_guard_mode(section[key]) or "block"
    return out


def guard_feature_mode(side: SideFile | None, feature: str) -> str:
    """Effective `block`, `warn`, or `off` mode for one edit-guard feature, from `lockstep.yaml` alone."""
    explicit = dict(side.guard_features).get(feature) if side is not None else None
    if explicit is not None:
        return explicit
    if feature == "spec_first":
        return "off"
    base = side.guard_mode if side is not None else None
    if base == "off":
        return "off"
    if feature == "derived_targets":
        return "block"
    return base or "warn"


def guard_file_brief(data: dict) -> bool:
    """`guard.file_brief` from a parsed side file: True for on/true, False when absent or off/false."""
    section = data.get("guard")
    if not isinstance(section, dict) or "file_brief" not in section or section["file_brief"] is None:
        return False
    val = section["file_brief"]
    return val is True or (isinstance(val, str) and val.strip().lower() == "on")


def load_side_file(root: Path, base: str | None = None) -> SideFile | None:
    """The side file at `root`, or None when the project has none.

    With `base`, reads the side file as committed at that revision rather than the working tree's.
    Raises ValueError when the file is not a YAML mapping.
    """
    data = _read(root, base)
    if data is None:
        return None
    raw_fixed = data.get("fixed")
    fixed = [_text(g) for g in raw_fixed if _text(g)] if isinstance(raw_fixed, list) else []
    return SideFile(fixed, guard_mode(data), tuple(sorted(guard_modes(data).items())), guard_file_brief(data))


def _guard_setting_problems(data: dict) -> list[str]:
    """Diagnose invalid guard settings and keys."""
    problems: list[str] = []
    guard = data.get("guard")
    if guard is not None and not isinstance(guard, dict):
        problems.append(f"{SIDE_FILE}: guard must be a mapping such as {{mode: block}}.")
    elif guard:
        for key in GUARD_KEYS:
            mode = guard.get(key)
            if mode is not None and not isinstance(mode, bool) and mode not in GUARD_MODES:
                problems.append(f"{SIDE_FILE}: guard.{key} is {mode!r}; it must be block, warn or off (the edit hook treats it as block).")
        for key in _GUARD_BOOL_KEYS:
            val = guard.get(key)
            if val is not None and not isinstance(val, bool) and val not in ("on", "off"):
                problems.append(f"{SIDE_FILE}: guard.{key} is {val!r}; it must be on, off, true, or false.")
        allowed = set(GUARD_KEYS) | set(_GUARD_BOOL_KEYS)
        for k in sorted(set(guard) - allowed, key=str):
            if k in _RETIRED_GUARD_KEYS:
                if guard.get(k) in ("off", False):
                    continue
                problems.append(f"{SIDE_FILE}: guard.{k} was retired; remove it from guard:.")
            else:
                problems.append(f"{SIDE_FILE}: guard has an unknown key '{k}'; it holds only {', '.join((*GUARD_KEYS, *_GUARD_BOOL_KEYS))}.")
    return problems


def _seams_problems(data: dict) -> list[str]:
    """Diagnose an invalid `seams:` declaration in lockstep.yaml."""
    seams = data.get("seams")
    if seams is None or seams == "arch":
        return []
    if not isinstance(seams, list) or not all(isinstance(s, str) and s.strip() for s in seams):
        return [f"{SIDE_FILE}: seams must be `arch` or a list of Python module names such as [\"mypkg.billing\"]."]
    return []


_SS_KEYS = frozenset({"mode", "specs", "wiki_index", "stale_checkout", "baseline_docs", "max_index_bytes"})


def _session_and_addons_problems(data: dict) -> list[str]:
    problems: list[str] = []
    if (ss := data.get("session_start")) is not None:
        if not isinstance(ss, dict):
            problems.append(f"{SIDE_FILE}: session_start must be a mapping.")
        else:
            problems.extend(f"{SIDE_FILE}: session_start has unknown key '{k}'." for k in sorted(set(ss) - _SS_KEYS, key=str))
            cap = ss.get("max_index_bytes")
            if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap < 0):
                problems.append(f"{SIDE_FILE}: session_start.max_index_bytes must be a non-negative integer.")
            for k in ("specs", "wiki_index", "stale_checkout"):
                if k in ss and not isinstance(ss[k], bool):
                    problems.append(f"{SIDE_FILE}: session_start.{k} must be true or false, not {ss[k]!r}.")
    if (addons := data.get("addons")) is not None:
        if not isinstance(addons, dict):
            problems.append(f"{SIDE_FILE}: addons must be a mapping.")
        else:
            if "plan_fidelity" in addons:
                problems.append(f"{SIDE_FILE}: use `addons.plan-fidelity` (hyphen), not `addons.plan_fidelity`.")
            regen = (addons.get("worktree-cleanup") or {}).get("regenerable") if isinstance(addons.get("worktree-cleanup"), dict) else None
            if regen is not None and (not isinstance(regen, list) or not all(_text(g) for g in regen)):
                problems.append(f"{SIDE_FILE}: addons.worktree-cleanup.regenerable must be a list of path globs, such as [\"docs/links.json\"].")
    return problems


def side_file_problems(root: Path, plan: dict) -> list[str]:
    """Everything wrong with the side file, one plain line each; empty when it is sound or absent."""
    try:
        data = _read(root)
    except ValueError as exc:
        return [str(exc)]
    if data is None:
        return []
    problems = [f"{SIDE_FILE} has an unknown key '{k}'; it holds only {', '.join(sorted(_TOP))}."
                for k in sorted(set(data) - _TOP, key=str)]
    if data.get("schema") != SCHEMA:
        problems.append(f"{SIDE_FILE} must say `schema: {SCHEMA}`; it says {data.get('schema')!r}.")
    problems.extend(_guard_setting_problems(data))
    problems.extend(_seams_problems(data))
    fixed = data.get("fixed")
    if fixed is not None and (not isinstance(fixed, list) or not all(_text(g) for g in fixed)):
        problems.append(f"{SIDE_FILE}: fixed must be a list of path globs, such as [\"src/core/*\"].")
    proto = data.get("prototype_exempt")
    if proto is not None and not isinstance(proto, bool):
        problems.append(f"{SIDE_FILE}: prototype_exempt must be true or false, not {proto!r}.")
    problems.extend(_session_and_addons_problems(data))
    try:
        parse_check_settings(data)
        parse_docs_settings(data)
        validate_generated_dir(data)
    except ConfigError as exc:
        problems.append(f"{exc}.")
    return problems
