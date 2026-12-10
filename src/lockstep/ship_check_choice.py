"""Which check `ship` runs: the repository's own, from its default branch, not whatever the merging agent types.

Implements: ship/ship-chooses-the-repository-s-own-check,
    ship/a-check-flag-that-differs-from-the-repository-s-check-follows-ship-check-override,
    ship/every-ship-run-records-which-check-it-used

Requirement text (generated):
    ship/ship-chooses-the-repository-s-own-check: When `--check` is not given, `ship` SHALL run, in
        this order: `ship.check` (a non-empty text command) from `lockstep.yaml` on the default
        branch at `origin`, never the branch being shipped; else `make check` when the repository's
        Makefile has a `check` target; else it SHALL refuse the merge, with nothing pushed, saying
        how to add the committed setting (`ship: {check: "<command>"}` in `lockstep.yaml`, merged to
        the default branch). A `ship.check` that is not a non-empty text, or an unknown
        `ship.check_override`, SHALL refuse the merge naming the setting; other keys under `ship:`
        SHALL be tolerated. The doc-only fast lane SHALL apply on top of whichever command was
        chosen.
    ship/a-check-flag-that-differs-from-the-repository-s-check-follows-ship-check-override: When
        `--check` names a command that differs from the one chosen in "ship chooses the repository's
        own check" (the committed setting, else `make check`), `ship` SHALL follow
        `ship.check_override` from the default branch: `off` runs the flag silently, `warn` (the
        default when absent) prints and logs one warning line and runs the flag, `block` refuses the
        merge with nothing pushed and names the repository's check and the committed settings to
        change. A `--check` equal to the chosen command, or one given where no repository check
        exists, is not an override. There SHALL be no environment-variable switch.
    ship/every-ship-run-records-which-check-it-used: For every run that reaches the check choice,
        `ship` SHALL print and log which check it used and where it came from (`committed`,
        `makefile` or `flag`), and SHALL append one line to `planning-verdicts/<date>.jsonl` (gate
        `check-choice`) holding `check`, `check_source`, `committed_check` (the repository's own
        check, or null) and `flag_overrode_check` (true when a flag differed from it), with the
        override mode and outcome (`pass`, `warn`, `refuse` or `off`).

Settings (lockstep.yaml on the default branch at origin, under `ship:`): `check` (a command) and `check_override`
(`off`, `warn` default, `block`). Other keys under `ship:` belong to other features and are tolerated.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch
from lockstep.checks.gate_records import record_gate_verdict

MODES = ("off", "warn", "block")
DEFAULT_OVERRIDE = "warn"
MAKE_CHECK = "make check"


class CheckChoice(NamedTuple):
    """The command ship runs and why: `source` is committed, makefile or flag."""

    cmd: str
    source: str
    committed: str | None  # the repository's own check, when it has one
    overrode: bool  # a flag differed from `committed`


def parse_check_settings(data: Any) -> tuple[str | None, str]:
    """`(ship.check, ship.check_override)` from a parsed lockstep.yaml; `(None, "warn")` when absent.

    Raises:
        ConfigError: `ship.check` is not a non-empty text, or `ship.check_override` is not off, warn or block.
    """
    ship = data.get("ship") if isinstance(data, dict) else None
    if ship is None:
        return None, DEFAULT_OVERRIDE
    if not isinstance(ship, dict):
        raise ConfigError(f"{SIDE_FILE}: ship must be a mapping")
    cmd = ship.get("check")
    if cmd is not None and (not isinstance(cmd, str) or not cmd.strip()):
        raise ConfigError(f"{SIDE_FILE}: ship.check must be a non-empty command text such as \"make check\", not {cmd!r}")
    mode = ship.get("check_override", DEFAULT_OVERRIDE)
    mode = "off" if mode is False else mode  # YAML 1.1 reads an unquoted `off` as False
    if mode not in MODES:
        raise ConfigError(f"{SIDE_FILE}: ship.check_override must be one of {', '.join(MODES)}, not {mode!r}")
    return (cmd.strip() if cmd else None), mode


def check_settings(repo: Path) -> tuple[str | None, str]:
    """`parse_check_settings` of lockstep.yaml on the default branch at origin, never the branch being shipped."""
    try:
        return parse_check_settings(yaml.safe_load(_on_default_branch(repo, SIDE_FILE)))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc


def has_make_check_target(repo: Path) -> bool:
    """True when `make check` has a rule here (a dry run, so includes and pattern rules count)."""
    done = subprocess.run(["make", "-C", str(repo), "-n", "check"], capture_output=True, text=True, env={"LC_ALL": "C", "PATH": os.environ.get("PATH", "")})
    if done.returncode == 0:
        return True
    return not ("No rule to make target" in done.stderr or "No targets specified and no makefile found" in done.stderr)


HOW_TO_ADD = ("add to lockstep.yaml on the default branch (a pull request that merges there first):\n"
              "ship:\n  check: \"<the command that checks this repository>\"\n"
              "or give the repository a Makefile `check` target")


def choose_check(run: Any, repo: Path, flag: str | None) -> CheckChoice | str:
    """Pick the check, print and record the choice; a string return is the refusal (nothing is pushed)."""
    try:
        committed, mode = check_settings(repo)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    source = "committed" if committed else "makefile" if has_make_check_target(repo) else None
    own = committed or (MAKE_CHECK if source else None)
    if flag is None:
        if own is None or source is None:
            _record(run, repo, mode, "refuse", None, "none")
            return f"this repository has no check to run: no ship.check on its default branch and no Makefile `check` target; {HOW_TO_ADD}; nothing was pushed"
        choice = CheckChoice(own, source, own, False)
        outcome = "pass"
    else:
        overrode = own is not None and flag != own
        choice = CheckChoice(flag, "flag", own, overrode)
        outcome = "pass" if not overrode else mode if mode != "block" else "refuse"
        if overrode and mode == "warn":
            run.say(f"ship: warning: --check `{flag}` differs from this repository's check `{own}` ({source}); "
                    f"running the flag (lockstep.yaml ship.check_override: warn)")
        if overrode and mode == "block":
            _record(run, repo, mode, outcome, choice, "flag")
            return (f"--check `{flag}` differs from this repository's check `{own}` ({source}) and "
                    f"ship.check_override is block in lockstep.yaml on the default branch; run ship without --check, or change "
                    f"ship.check / ship.check_override there; nothing was pushed")
    run.say(f"ship: check `{choice.cmd}` (from {choice.source}" + (f"; overrides `{own}`" if choice.overrode else "") + ")")
    _record(run, repo, mode, outcome, choice, choice.source)
    return choice


def _record(run: Any, repo: Path, mode: str, outcome: str, choice: CheckChoice | None, source: str) -> None:
    """Append the check-choice line to ship's gate-verdict log."""
    extra = {"check": choice.cmd if choice else None, "check_source": source,
             "committed_check": choice.committed if choice else None, "flag_overrode_check": bool(choice and choice.overrode)}
    record_gate_verdict(run.log, repo, "check-choice", mode, outcome, None, on_error=run.write, extra=extra)
