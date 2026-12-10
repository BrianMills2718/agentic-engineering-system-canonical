"""Time budget for the merge check `ship` runs: stream the check with timestamps, report an overrun, name the slow steps.

Implements: ship/report-a-merge-check-that-overruns-its-time-budget-and-name-its-slow-steps,
    ship/refuse-a-malformed-check-budget-at-the-merge-that-adds-it,
    ship/a-lockstep-yaml-only-change-may-repair-a-malformed-default-branch-check-budget

Requirement text (generated):
    ship/report-a-merge-check-that-overruns-its-time-budget-and-name-its-slow-steps: `ship` SHALL
        time the repository check (the check command only, after any check-slot wait and environment
        setup) against `ship.check_budget` in `lockstep.yaml` on the remote default branch:
        `seconds` (a positive number, default `120`) and `mode` (`off`, `report` or `block`, default
        `report`). A feature branch SHALL NOT change its own budget. While the check runs, `ship`
        SHALL stamp each output line with its arrival time. When the check takes longer than
        `seconds`, `ship` SHALL print and log `ship: check budget exceeded: <N> s against <budget>
        s` followed by the three longest silent gaps over 5 s, each as the seconds and the output
        line that preceded the gap (the step that was running). In `report` mode the merge goes on.
        In `block` mode a check that passed but overran SHALL be refused with nothing pushed and its
        pass SHALL NOT be recorded, so the next `ship` runs the check again. `off` SHALL skip the
        report. A `ship.check_budget` that is not a mapping, has an unknown key, a non-positive
        `seconds` or an unknown `mode` SHALL refuse the merge, naming the setting.
    ship/refuse-a-malformed-check-budget-at-the-merge-that-adds-it: `ship` SHALL validate the
        `ship.check_budget` in the branch's own `lockstep.yaml` with the same rules as the default
        branch's value, and SHALL refuse the merge, with nothing pushed, when the branch's value is
        malformed; it SHALL NOT fall back to report mode. The refusal SHALL name
        `ship.check_budget`, the offending key or value, and the expected shape (`seconds` a
        positive number, `mode` one of `off`, `report`, `block`).
    ship/a-lockstep-yaml-only-change-may-repair-a-malformed-default-branch-check-budget: When the
        default branch's `ship.check_budget` is malformed, `ship` SHALL accept a change that touches
        only `lockstep.yaml` and whose own `ship.check_budget` is valid, SHALL enforce that valid
        value for that one merge, and SHALL print that the merge is a repair. Any other change SHALL
        stay refused, and there SHALL be no bypass switch.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any, NamedTuple

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch

DEFAULT_SECONDS = 120.0
DEFAULT_MODE = "report"
MODES = ("off", "report", "block")
TOP_GAPS = 3
MIN_GAP = 5.0  # seconds of silence below which a gap is not worth naming


class TimedCheck(NamedTuple):
    """One streamed check: its result, how long it took, and when each output line arrived."""

    result: subprocess.CompletedProcess[str]
    elapsed: float
    stamps: list[tuple[float, str]]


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
    """`ship.check_budget` from `lockstep.yaml` on the default branch at origin, never the branch being shipped.

    Raises:
        ConfigError: That file is not YAML, or its `ship.check_budget` is wrong (parse_budget).
    """
    try:
        return parse_budget(yaml.safe_load(_on_default_branch(repo, SIDE_FILE)))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc


def run_timed(cmd: list[str] | str, cwd: Path, env: dict[str, str]) -> TimedCheck:
    """Run `cmd` with stderr merged into stdout, stamping each output line with its seconds since the start."""
    started = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=cwd, env={**env, "PYTHONUNBUFFERED": "1"}, text=True, bufsize=1,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert proc.stdout is not None  # PIPE above
    stamps = [(time.monotonic() - started, line.rstrip("\n")) for line in proc.stdout]
    code = proc.wait()
    output = "".join(f"{line}\n" for _, line in stamps)
    return TimedCheck(subprocess.CompletedProcess(cmd, code, output, ""), time.monotonic() - started, stamps)


def timed_step(run: Any, name: str, cmd: list[str] | str, env: dict[str, str] | None) -> subprocess.CompletedProcess[str]:
    """`Run.step` for the repository check: stream and stamp it, say its exit status and time, keep it as `run.last_timed`."""
    run.last_timed = timed = run_timed(cmd, run.repo, {**os.environ, "NO_COLOR": "1", **(env or {})})
    run.say(f"ship: {name}: exit status {timed.result.returncode} ({timed.elapsed:.1f} s)")
    run.write(timed.result.stdout)
    return timed.result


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
    ref = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
                         capture_output=True, text=True).stdout.strip() or "origin/main"
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", f"{ref}...HEAD"], capture_output=True, text=True)
    return diff.returncode == 0 and diff.stdout.split() == [SIDE_FILE]


def report_budget(run: Any, repo: Path) -> str | None:
    """Report an overrun of the check's budget; return the refusal when the mode is `block` and the check passed.

    A failed check is reported the same way but refused for failing, not for its time. A bad setting refuses.
    """
    try:  # the branch's own value must be well formed too, so a malformed one is refused at the merge that adds it
        parse_budget(yaml.safe_load((repo / SIDE_FILE).read_text(encoding="utf-8")))
    except (ConfigError, yaml.YAMLError) as exc:
        return f"this branch's {exc}; nothing was pushed"
    except OSError:
        pass  # a repository with no lockstep.yaml has no budget to validate
    timed: TimedCheck | None = getattr(run, "last_timed", None)
    if timed is None:  # no timed check this run (a cached pass, or a fake run)
        return None
    try:
        seconds, mode = budget_setting(repo)
    except ConfigError as exc:
        if not _only_lockstep_yaml_changed(repo):
            return f"{exc}; nothing was pushed"
        run.say(f"ship: repair: the default branch's ship.check_budget is malformed ({exc}); this change touches only {SIDE_FILE} "
                "and its own value is valid, so that value is enforced for this merge")
        seconds, mode = parse_budget(yaml.safe_load((repo / SIDE_FILE).read_text(encoding="utf-8")))
    if mode == "off" or timed.elapsed <= seconds:
        return None
    steps = "; ".join(f'{gap:.0f} s after "{line[:100]}"' for gap, line in slow_steps(timed.stamps, timed.elapsed))
    run.say(f"ship: check budget exceeded: {timed.elapsed:.0f} s against {seconds:.0f} s (lockstep.yaml ship.check_budget, "
            f"mode {mode}); slowest steps: {steps or 'none over ' + str(int(MIN_GAP)) + ' s apart'}")
    if mode == "block" and timed.result.returncode == 0:
        return f"the check took {timed.elapsed:.0f} s, over its {seconds:.0f} s budget (mode block); nothing was pushed"
    return None
