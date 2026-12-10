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
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch
from lockstep.checks.gate_records import record_gate_verdict


def parse_check_settings(data: Any) -> tuple[str | None, str]:
    """`(ship.check, ship.check_override)` from parsed lockstep.yaml, default `(None, "warn")`; raises ConfigError when malformed."""
    ship = data.get("ship") if isinstance(data, dict) else None
    if ship is not None and not isinstance(ship, dict):
        raise ConfigError(f"{SIDE_FILE}: ship must be a mapping")
    cmd, mode = (ship or {}).get("check"), (ship or {}).get("check_override", "warn")
    if cmd is not None and (not isinstance(cmd, str) or not cmd.strip()):
        raise ConfigError(f"{SIDE_FILE}: ship.check must be a non-empty command text such as \"make check\", not {cmd!r}")
    mode = "off" if mode is False else mode  # YAML 1.1 reads an unquoted `off` as False
    if mode not in ("off", "warn", "block"):
        raise ConfigError(f"{SIDE_FILE}: ship.check_override must be one of off, warn, block, not {mode!r}")
    return (cmd.strip() if cmd else None), mode


def has_make_check_target(repo: Path) -> bool:
    """True when the top-level Makefile defines a `check:` target."""
    makefile = repo / "Makefile"
    return makefile.is_file() and bool(re.search(r"^check\s*:", makefile.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))


def choose_check(run: Any, repo: Path, args: Any) -> str | None:
    """Set `args.check` (and `args.check_committed`) to the check ship runs, print and record it; return a refusal or None."""
    flag = args.check
    try:  # lockstep.yaml on the default branch at origin, never the branch being shipped
        committed, mode = parse_check_settings(yaml.safe_load(_on_default_branch(repo, SIDE_FILE)))
    except (ConfigError, yaml.YAMLError) as exc:
        return f"{exc} (on the default branch); nothing was pushed"
    source = "committed" if committed else "makefile" if has_make_check_target(repo) else None
    own = committed or ("make check" if source else None)
    overrode = flag is not None and own is not None and flag != own
    check, check_source = (flag, "flag") if flag else (own, source or "none")
    outcome = "refuse" if (not flag and not own) or (overrode and mode == "block") else mode if overrode else "pass"
    record_gate_verdict(run.log, repo, "check-choice", mode, outcome, None, on_error=run.write, extra={
        "check": check, "check_source": check_source, "committed_check": own, "flag_overrode_check": overrode})
    if not flag and not own:
        return ("this repository has no check to run: no ship.check on its default branch and no Makefile `check` target; add "
                "`ship: {check: \"<command>\"}` to lockstep.yaml on the default branch (merge that first) or a Makefile "
                "`check` target; nothing was pushed")
    if outcome == "refuse":
        return (f"--check `{flag}` differs from this repository's check `{own}` ({source}) and ship.check_override is block in "
                "lockstep.yaml on the default branch; run ship without --check, or change ship.check / ship.check_override "
                "there; nothing was pushed")
    if overrode and mode == "warn":
        run.say(f"ship: warning: --check `{flag}` differs from this repository's check `{own}` ({source}); running the flag")
    run.say(f"ship: check `{check}` (from {check_source}" + (f"; overrides `{own}`" if overrode else "") + ")")
    args.check, args.check_committed = check, check_source == "committed"
    return None
