"""Time budget for the merge check `ship` runs: stream the check with timestamps, report an overrun, name the slow steps.

Status: Active in ship (`report` mode in canonical); validates branch and default-branch budgets even on cached passes and flags slow steps over the 120 s target.

Implements: ship-budget/a-lockstep-yaml-only-change-may-repair-a-malformed-default-branch-check-budget
Implements: ship-budget/refuse-a-malformed-check-budget-at-the-merge-that-adds-it
Implements: ship-budget/report-a-merge-check-that-overruns-its-time-budget-and-name-its-slow-steps
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from lockstep.contracts import ConfigError, SIDE_FILE, TimedCheck as TimedCheck
from lockstep.plumbing.config_io import load_default_branch_yaml, load_lockstep_yaml
from lockstep.plumbing.git_io import default_branch
from lockstep.plumbing.ship_io import run_timed as run_timed, timed_step as timed_step

DEFAULT_SECONDS = 120.0
DEFAULT_MODE = "report"
MODES = ("off", "report", "block")
TOP_GAPS = 3
MIN_GAP = 5.0  # seconds of silence below which a gap is not worth naming


def parse_budget(data: Any) -> tuple[float, str]:
    """Return `(seconds, mode)` from a parsed `lockstep.yaml`; the defaults when `ship.check_budget` is absent.

    Raises:
        ConfigError: `ship.check_budget` is not a mapping, has an unknown key, a non-positive `seconds` or an unknown `mode`.
    """
    ship = data.get("ship") if isinstance(data, dict) else None
    section = ship.get("check_budget") if isinstance(ship, dict) else None
    if section is None:
        return DEFAULT_SECONDS, DEFAULT_MODE
    if not isinstance(section, dict) or set(section) - {"seconds", "mode"}:
        raise ConfigError(f"{SIDE_FILE} ship.check_budget must be a mapping with only `seconds` (a positive number) and `mode` (off, report or block), not {section!r}")
    seconds, mode = section.get("seconds", DEFAULT_SECONDS), section.get("mode", DEFAULT_MODE)
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        raise ConfigError(f"{SIDE_FILE} ship.check_budget.seconds must be a positive number, not {seconds!r}")
    mode = "off" if mode is False else mode  # YAML 1.1 reads an unquoted `off` as False
    if mode not in MODES:
        raise ConfigError(f"{SIDE_FILE} ship.check_budget.mode must be one of {', '.join(MODES)}, not {mode!r}")
    return float(seconds), mode


def budget_setting(repo: Path) -> tuple[float, str]:
    """`ship.check_budget` from `lockstep.yaml` on origin's default branch, never the branch being shipped."""
    return parse_budget(load_default_branch_yaml(repo))


def slow_steps(stamps: list[tuple[float, str]], elapsed: float, top: int = TOP_GAPS) -> list[tuple[float, str]]:
    """The `top` longest silent gaps over MIN_GAP seconds as `(seconds, the line before the gap)`, longest first.

    A step prints its header and then runs quietly, so the gap after a line belongs to what that line started;
    the gap before the first line belongs to the check's start-up, and the last gap runs to the check's exit.
    """
    marks = [(0.0, "(before any output)")] + stamps
    gaps = [(nxt - at, line) for (at, line), (nxt, _) in zip(marks, marks[1:] + [(elapsed, "")])]
    return sorted((g for g in gaps if g[0] > MIN_GAP), key=lambda g: -g[0])[:top]


def _only_lockstep_yaml_changed(repo: Path) -> bool:
    """True when this branch differs from the default branch at origin in `lockstep.yaml` and nothing else."""
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", f"{default_branch(repo)}...HEAD"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return diff.returncode == 0 and diff.stdout.split() == [SIDE_FILE]


def resolve_budget(run: Any, repo: Path) -> tuple[float, str, str | None]:
    """Validate branch + default-branch `ship.check_budget`; return `(seconds, mode, refusal_or_none)`."""
    try:  # the branch's own value must be well formed too, so a malformed one is refused at the merge that adds it
        branch_data = load_lockstep_yaml(repo)
        if branch_data is not None: parse_budget(branch_data)
    except ConfigError as exc:
        return DEFAULT_SECONDS, DEFAULT_MODE, f"this branch's {exc}; nothing was pushed"
    except OSError:
        branch_data = None  # a repository with no lockstep.yaml has no budget to validate
    try:
        seconds, mode = budget_setting(repo)
    except ConfigError as exc:
        if not _only_lockstep_yaml_changed(repo):
            return DEFAULT_SECONDS, DEFAULT_MODE, f"{exc}; nothing was pushed"
        run.say(f"ship: repair: the default branch's ship.check_budget is malformed ({exc}); this change touches only {SIDE_FILE} "
                "and its own value is valid, so that value is enforced for this merge")
        seconds, mode = parse_budget(branch_data or {})
    return seconds, mode, None


def validate_cached_pass(run: Any, repo: Path, passed: dict[str, Any] | None) -> tuple[dict[str, Any] | None, str | None]:
    """Validate budget for a cached pass; return `(usable_pass_or_none, refusal_or_none)`."""
    if not passed:
        return None, None
    seconds, mode, err = resolve_budget(run, repo)
    if err:
        return None, err
    elapsed = passed.get("elapsed")
    ok = mode != "block" or (isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) and float(elapsed) <= seconds)
    return (passed if ok else None), None


def report_budget(run: Any, repo: Path) -> str | None:
    """Report an overrun of the check's budget; return the refusal when the mode is `block` and the check passed."""
    seconds, mode, err = resolve_budget(run, repo)
    if err:
        return err
    timed: TimedCheck | None = getattr(run, "last_timed", None)
    if timed is None or mode == "off" or timed.elapsed <= seconds:
        return None
    steps = "; ".join(f'{gap:.0f} s after "{line[:100]}"' for gap, line in slow_steps(timed.stamps, timed.elapsed))
    run.say(f"ship: check budget exceeded: {timed.elapsed:.0f} s against {seconds:.0f} s (lockstep.yaml ship.check_budget, "
            f"mode {mode}); slowest steps: {steps or 'none over ' + str(int(MIN_GAP)) + ' s apart'}")
    if mode == "block" and timed.result.returncode == 0:
        return f"the check took {timed.elapsed:.0f} s, over its {seconds:.0f} s budget (mode block); nothing was pushed"
    return None
