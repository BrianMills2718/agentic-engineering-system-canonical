"""Which check `ship` runs: the repository's own, from its default branch, not whatever the merging agent types.

Status: Active in ship; blocks branch-local check overrides by reading `ship.check` from `origin/main`.

Implements: ship-check-choice/a-check-flag-that-differs-from-the-repository-s-check-follows-ship-check-override
Implements: ship-check-choice/every-ship-run-records-which-check-it-used
Implements: ship-check-choice/ship-chooses-the-repository-s-own-check
"""
from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.ship_domain import ship_status
from lockstep.contracts import ConfigError, SIDE_FILE, parse_check_settings as _parse_check_settings
from lockstep.plumbing.checks_config import _on_default_branch
from lockstep.plumbing.gate_records import record_gate_verdict

DEFAULT_OVERRIDE = "block"  # ship.check_override when lockstep.yaml on the default branch omits it (Brian, 2026-12-10)
NO_CHECK = ("this repository has no check to run: no ship.check on its default branch and no Makefile `check` target; add "
            "`ship: {check: \"<command>\"}` to lockstep.yaml (or a Makefile `check` target) in this change and ship again "
            "(without --check, or with --check equal to the added command); nothing was pushed")


def parse_check_settings(data: Any) -> tuple[str | None, str]:
    """`(ship.check, ship.check_override)` from parsed lockstep.yaml, default `(None, DEFAULT_OVERRIDE)`; raises ConfigError when malformed."""
    return _parse_check_settings(data, default_override=DEFAULT_OVERRIDE)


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
    shown = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{SIDE_FILE}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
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
