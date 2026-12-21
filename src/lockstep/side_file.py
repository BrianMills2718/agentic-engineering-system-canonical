"""Read and check Lockstep's side file, `lockstep.yaml` at the repository root.

`lockstep.yaml` holds commit-check modes, `fixed:` globs the edit hook refuses rather than warns
about, `guard:` settings (`mode` and per-feature overrides), `layout:` rows, `document_homes:`,
`seams:`, `projections:`, and `session_start:` settings.

Implements: lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off

Requirement text (generated):
    lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off:
        `guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for
        `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to
        `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and
        invalid values failing closed as `block` and reported by `side_file_problems`). Retired
        guard keys (`context_handover`, `reads`) set to `off` SHALL be tolerated without error for
        backward compatibility, while setting a retired guard key to `warn`, `block`, or another
        active value SHALL be reported by `side_file_problems` naming its retirement. No environment
        variable (including the retired `PCW_MODE`) SHALL override `lockstep.yaml` `guard:`
        settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn`
        (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*`
        settings.

`guard.mode` sets the edit hook's mode for the whole project; only this file decides it, never an
environment variable (`guard_mode`; a value other than block, warn or off reads as block). The file is data
read with `yaml.safe_load`; nothing in it is executed.
"""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import yaml

from lockstep.aes_bridge import committed_text

SIDE_FILE = "lockstep.yaml"
SCHEMA = "lockstep.side.v1"
_TOP = {"schema", "fixed",
        "checks", "sources", "owner", "likec4", "mutation", "maintainability", "docmeta", "trace", "project",
        "planning", "guard", "rules", "feedback", "session_start",
        "layout", "governed", "document_homes", "seams", "projections", "source_base_url",
        "generated_wiki", "file_index", "prototype_exempt", "ship", "addons"}


class SideFile(NamedTuple):
    fixed: list[str]  # path globs the edit hook refuses rather than warns about (behavior 5.1)
    guard_mode: str | None = None  # `guard.mode`: block, warn, off, or None when absent (behavior 5.1)
    guard_features: tuple[tuple[str, str], ...] = ()  # explicit per-feature `guard.<feature>` overrides


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


@lru_cache(maxsize=8)
def _parse_yaml_cached(text: str, loader_fn: object) -> object:
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def _parse_yaml(text: str, loader_fn: object) -> object:
    return copy.deepcopy(_parse_yaml_cached(text, loader_fn))


def _read(root: Path, base: str | None = None) -> dict | None:
    if base is not None:
        text = committed_text(root, base, SIDE_FILE)
        if text is None:
            return None
    else:
        path = root / SIDE_FILE
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8")
    try:
        data = _parse_yaml(text, yaml.load)
    except yaml.YAMLError as exc:
        raise ValueError(f"{SIDE_FILE} is not valid YAML: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{SIDE_FILE} must hold a mapping, not {type(data).__name__}")
    return data


GUARD_MODES = ("block", "warn", "off")
GUARD_FEATURES = ("derived_targets", "unplanned_files", "document_homes", "symbols")
GUARD_KEYS = ("mode", *GUARD_FEATURES)
_RETIRED_GUARD_KEYS = frozenset({"context_handover", "reads"})


def _normalize_guard_mode(mode: object) -> str | None:
    if mode is None:
        return None
    normalized = "block" if mode is True else "off" if mode is False else mode
    return normalized if isinstance(normalized, str) and normalized in GUARD_MODES else "block"


def guard_mode(data: dict) -> str | None:
    """`guard.mode` from a parsed side file: `block`, `warn` or `off`, None when absent.

    Any other value reads as `block`, so a mistyped setting cannot turn refusals into warnings.
    """
    section = data.get("guard")
    if section is None:
        return None
    if not isinstance(section, dict):
        return "block"
    return _normalize_guard_mode(section.get("mode"))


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
    base = side.guard_mode if side is not None else None
    if base == "off":
        return "off"
    if feature == "derived_targets":
        return "block"
    return base or "warn"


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
    return SideFile(fixed, guard_mode(data), tuple(sorted(guard_modes(data).items())))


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
        for k in sorted(set(guard) - set(GUARD_KEYS), key=str):
            if k in _RETIRED_GUARD_KEYS:
                if guard.get(k) in ("off", False):
                    continue
                problems.append(f"{SIDE_FILE}: guard.{k} was retired; remove it from guard:.")
            else:
                problems.append(f"{SIDE_FILE}: guard has an unknown key '{k}'; it holds only {', '.join(GUARD_KEYS)}.")
    return problems


def _seams_problems(data: dict) -> list[str]:
    """Diagnose an invalid `seams:` declaration in lockstep.yaml."""
    seams = data.get("seams")
    if seams is None or seams == "arch":
        return []
    if not isinstance(seams, list) or not all(isinstance(s, str) and s.strip() for s in seams):
        return [f"{SIDE_FILE}: seams must be `arch` or a list of Python module names such as [\"mypkg.billing\"]."]
    return []


def _planning_setting_problems(data: dict) -> list[str]:
    """Report invalid project graph settings with their source keys."""
    planning = data.get("planning")
    if isinstance(planning, dict) and planning.get("project_graph") is not None:
        from lockstep.checks.project_graph import project_graph_problem
        problem = project_graph_problem(planning["project_graph"])
        if problem:
            return [f"{SIDE_FILE}: planning.project_graph {problem}."]
    return []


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
    # Read by the worktree-cleanup add-on (worktree-cleanup/count-ignored-files-a-repository-declares-regenerable-as-caches).
    cleanup = (data.get("addons") or {}).get("worktree-cleanup") if isinstance(data.get("addons"), dict) else None
    regen = cleanup.get("regenerable") if isinstance(cleanup, dict) else None
    if regen is not None and (not isinstance(regen, list) or not all(_text(g) for g in regen)):
        problems.append(f"{SIDE_FILE}: addons.worktree-cleanup.regenerable must be a list of path globs, such as [\"docs/links.json\"].")
    problems.extend(_planning_setting_problems(data))
    from lockstep.contracts import ConfigError
    from lockstep.ship_domain.ship_check_choice import parse_check_settings  # ship.check / ship.check_override
    try:
        parse_check_settings(data)
    except ConfigError as exc:
        problems.append(f"{exc}.")
    return problems
