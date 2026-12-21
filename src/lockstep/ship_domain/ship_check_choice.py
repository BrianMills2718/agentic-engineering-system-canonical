"""Which check `ship` runs: the repository's own, from its default branch, not whatever the merging agent types.

Status: Active; enforces default-branch `ship.check` and `ship.check_override` with replayable JSONL verdicts.

Implements: ship-check-choice/a-check-flag-that-differs-from-the-repository-s-check-follows-ship-check-override
Implements: ship-check-choice/every-ship-run-records-which-check-it-used
Implements: ship-check-choice/ship-chooses-the-repository-s-own-check

Requirement text (generated):
    ship-check-choice/a-check-flag-that-differs-from-the-repository-s-check-follows-ship-check-override:
        When `--check` names a command that differs from the one chosen in "ship chooses the
        repository's own check" (the committed setting, else `make check`), `ship` SHALL follow
        `ship.check_override` from the default branch: `off` runs the flag silently, `warn` prints
        and logs one warning line and runs the flag, `block` (the default when absent) refuses the
        merge with nothing pushed and names the repository's check and the committed settings to
        change. A `--check` equal to the chosen command is not an override; a `--check` where no
        repository check exists follows "ship chooses the repository's own check". There SHALL be no
        environment-variable switch.
    ship-check-choice/every-ship-run-records-which-check-it-used: For every run that reaches the
        check choice, `ship` SHALL print and log which check it used and where it came from
        (`committed`, `makefile`, `flag`, or `branch` for the bootstrap path), and SHALL append one
        line to `planning-verdicts/<date>.jsonl` (gate `check-choice`) holding `check`,
        `check_source`, `committed_check` (the repository's own check, or null) and
        `flag_overrode_check` (true when a flag differed from it), with the override mode and
        outcome (`pass`, `warn`, `refuse` or `off`). `scripts/replay_check_choice.py` SHALL replay
        those lines through the same decision code `ship` uses, under a given override mode, and
        print each run that would now be refused.
    ship-check-choice/ship-chooses-the-repository-s-own-check: When `--check` is not given, `ship`
        SHALL run, in this order: `ship.check` (a non-empty text command) from `lockstep.yaml` on
        the default branch at `origin`, never the branch being shipped; else `make check` when the
        repository's Makefile has a `check` target; else it SHALL refuse the merge, with nothing
        pushed, saying how to add the committed setting (`ship: {check: "<command>"}` in
        `lockstep.yaml`, merged to the default branch). When `--check` is given and the repository
        has no check (neither of those two) and `ship.check_override` is `block`, `ship` SHALL
        refuse the merge with nothing pushed, telling the agent to add `ship.check` to
        `lockstep.yaml` (or a Makefile `check` target) in this change, except when the branch being
        shipped itself sets `ship.check` in its own `lockstep.yaml` and the flag equals that command
        (the bootstrap path; a branch that adds a Makefile `check` target already counts as having
        the Makefile check, so `--check "make check"` or no flag runs it). Under `warn` or `off`, a
        `--check` where the repository has no check SHALL run the flag. A `ship.check` that is not a
        non-empty text, or an unknown `ship.check_override`, SHALL refuse the merge naming the
        setting; other keys under `ship:` SHALL be tolerated. The doc-only fast lane SHALL apply on
        top of whichever command was chosen.
"""
from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.ship_domain import ship_status
from lockstep.contracts import ConfigError, SIDE_FILE
from lockstep.checks.config import _on_default_branch
from lockstep.checks.gate_records import record_gate_verdict

DEFAULT_OVERRIDE = "block"  # ship.check_override when lockstep.yaml on the default branch omits it (Brian, 2026-12-10)
NO_CHECK = ("this repository has no check to run: no ship.check on its default branch and no Makefile `check` target; add "
            "`ship: {check: \"<command>\"}` to lockstep.yaml (or a Makefile `check` target) in this change and ship again "
            "(without --check, or with --check equal to the added command); nothing was pushed")
ACCEPT_RERUN = "uv run lockstep accept check {change} --run-dir {run_dir}"  # when lockstep.yaml sets no ship.accept_rerun


def accept_rerun(repo: Path, change: str, run_dir: Path) -> tuple[str | None, str | None]:
    """`(command, None)`: the hidden-test rerun command after ship's own rebase, or `(None, refusal)` when malformed.

    The command is `ship.accept_rerun` from lockstep.yaml on the default branch at origin (never the branch being
    shipped; no environment variable sets it), else ACCEPT_RERUN, with `{change}` and `{run_dir}` filled in, quoted.
    """
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
    except yaml.YAMLError as exc:
        return None, f"{SIDE_FILE} on the default branch is not YAML ({exc}); nothing was pushed"
    section = data.get("ship") if isinstance(data, dict) else None
    cmd = section.get("accept_rerun") if isinstance(section, dict) else None
    if cmd is not None and (not isinstance(cmd, str) or not cmd.strip()):
        return None, f"{SIDE_FILE}: ship.accept_rerun must be a non-empty command text, not {cmd!r}; nothing was pushed"
    command = (cmd or ACCEPT_RERUN).strip()
    return command.replace("{change}", shlex.quote(change)).replace("{run_dir}", shlex.quote(str(run_dir))), None


def parse_check_settings(data: Any) -> tuple[str | None, str]:
    """`(ship.check, ship.check_override)` from parsed lockstep.yaml, default `(None, DEFAULT_OVERRIDE)`; raises ConfigError when malformed."""
    ship = data.get("ship") if isinstance(data, dict) else None
    if ship is not None and not isinstance(ship, dict):
        raise ConfigError(f"{SIDE_FILE}: ship must be a mapping")
    cmd, mode = (ship or {}).get("check"), (ship or {}).get("check_override", DEFAULT_OVERRIDE)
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


def decide(flag: str | None, own: str | None, source: str | None, mode: str, added: str | None = None) -> dict[str, Any]:
    """The check-choice decision, pure (shared with scripts/replay_check_choice.py): check, check_source, overrode, outcome, refusal.

    `own` is the repository's check (`source` committed or makefile); `added` is a `ship.check` the shipped branch itself adds.
    """
    overrode = flag is not None and own is not None and flag != own
    bootstrap = flag is not None and own is None and added is not None and flag == added
    check, check_source = (flag, "branch" if bootstrap else "flag") if flag else (own, source or "none")
    refusal = None
    if not own and (not flag or (mode == "block" and not bootstrap)):
        refusal = NO_CHECK
    elif overrode and mode == "block":
        refusal = (f"--check `{flag}` differs from this repository's check `{own}` ({source}) and ship.check_override is block "
                   "(the default) in lockstep.yaml on the default branch; run ship without --check, or change ship.check / "
                   "ship.check_override there; nothing was pushed")
    outcome = "refuse" if refusal else mode if overrode else "pass"
    return {"check": check, "check_source": check_source, "overrode": overrode, "outcome": outcome, "refusal": refusal}


def _added_on_branch(repo: Path) -> str | None:
    """`ship.check` in lockstep.yaml on the shipped commit (HEAD), or None when absent or unreadable."""
    shown = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{SIDE_FILE}"], capture_output=True, text=True)
    try:
        return parse_check_settings(yaml.safe_load(shown.stdout))[0] if shown.returncode == 0 else None
    except (ConfigError, yaml.YAMLError):
        return None


def choose_check(run: Any, repo: Path, args: Any) -> str | None:
    """Set `args.check`, `args.check_committed` and `args.post_status`, print and record the choice; return a refusal or None."""
    flag = args.check
    try:  # lockstep.yaml on the default branch at origin, never the branch being shipped
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
        (committed, mode), post = parse_check_settings(data), ship_status.parse_post_status(data)
    except (ConfigError, yaml.YAMLError) as exc:
        return f"{exc} (on the default branch); nothing was pushed"
    source = "committed" if committed else "makefile" if has_make_check_target(repo) else None
    own = committed or ("make check" if source else None)
    got = decide(flag, own, source, mode, _added_on_branch(repo) if flag and not own else None)
    record_gate_verdict(run.log, repo, "check-choice", mode, got["outcome"], None, on_error=run.write, extra={
        "check": got["check"], "check_source": got["check_source"], "committed_check": own, "flag_overrode_check": got["overrode"]})
    if got["refusal"]:
        return str(got["refusal"])
    if got["overrode"] and mode == "warn":
        run.say(f"ship: warning: --check `{flag}` differs from this repository's check `{own}` ({source}); running the flag")
    run.say(f"ship: check `{got['check']}` (from {got['check_source']}" + (f"; overrides `{own}`" if got["overrode"] else "") + ")")
    args.check, args.check_committed, args.post_status = got["check"], got["check_source"] == "committed", post
    return None
