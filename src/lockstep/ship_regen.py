"""Regenerate stale generated pages before the check, so stale output never costs a refused run.

Implements: ship/ship-regenerates-stale-generated-pages-before-the-check

Requirement text (generated):
    ship/ship-regenerates-stale-generated-pages-before-the-check: Before the check, when
        `lockstep.yaml` exists on the default branch at `origin` and `ship.regenerate` is not `off`
        (`on` is the default), `ship` SHALL run the regenerate command (`SHIP_REGENERATE`, default
        `uv run lockstep check project`) on the clean tree and, when it exits 0 and changed files,
        SHALL commit exactly those files in one commit before the privacy read, the gates and the
        check see the head. A regenerate command that exits non-zero SHALL be refused with the tail
        of its output and nothing pushed. The setting SHALL be read from the default branch, never
        the branch being shipped; a value other than `on` or `off` SHALL refuse the merge naming
        `ship.regenerate`. The check SHALL still run unchanged, so a failure that regeneration does
        not fix still stops the merge.
"""
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch


def parse_regenerate_setting(data: Any) -> bool:
    """True when `ship.regenerate` is `on` (the default); raises ConfigError when it is neither on nor off."""
    ship = data.get("ship") if isinstance(data, dict) else None
    value = ship.get("regenerate", "on") if isinstance(ship, dict) else "on"
    value = "on" if value is True else "off" if value is False else value  # YAML 1.1 reads unquoted on/off as booleans
    if value not in ("on", "off"):
        raise ConfigError(f"{SIDE_FILE}: ship.regenerate must be on or off, not {value!r}")
    return value == "on"


def commit_regenerated(run: Any, repo: Path, command: str, allowed: tuple[str, ...] | None = None) -> str | None:
    """Run `command` on the clean tree and commit what it wrote (only `allowed` paths when given); return a refusal, or None."""
    result = run.step("regenerate the generated pages", command, shell=True)
    if result.returncode != 0:
        return f"`{command}` failed (exit {result.returncode}); run it, commit, then ship again\n" + "\n".join((result.stdout + result.stderr).rstrip().splitlines()[-10:])
    paths = [e[3:] for e in subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "-z", "--untracked-files=all"],
                                           capture_output=True, text=True).stdout.split("\0") if len(e) > 3]
    if others := [p for p in paths if allowed is not None and p not in allowed]:
        return f"`{command}` also changed {', '.join(others)}; review and commit them, then ship again"
    if paths and (run.step("stage the generated pages", ["git", "-C", str(repo), "add", "--", *paths]).returncode or run.step(
            "commit the generated pages", ["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m", "Regenerate stale generated pages (ship)"]).returncode):
        return f"regenerated {', '.join(paths)} but could not commit it; commit it, then ship again"
    if paths:
        run.say(f"ship: regenerated {', '.join(paths)} and committed it")
    return None


def regenerate_stale(run: Any, repo: Path, command: str) -> str | None:
    """Before the check: regenerate and commit stale pages unless `ship.regenerate` is off on the default branch."""
    try:
        enabled = bool(text := _on_default_branch(repo, SIDE_FILE)) and parse_regenerate_setting(yaml.safe_load(text))
    except (ConfigError, yaml.YAMLError) as exc:
        return f"{exc} (on the default branch)"
    return commit_regenerated(run, repo, command) if enabled else None
