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
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Callable

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch


def parse_regenerate_setting(data: Any) -> bool:
    """True when `ship.regenerate` is `on` (the default); raises ConfigError when it is neither on nor off."""
    ship = data.get("ship") if isinstance(data, dict) else None
    if ship is not None and not isinstance(ship, dict):
        raise ConfigError(f"{SIDE_FILE}: ship must be a mapping")
    value = (ship or {}).get("regenerate", "on")
    value = "off" if value is False else "on" if value is True else value  # YAML 1.1 reads unquoted on/off as booleans
    if value not in ("on", "off"):
        raise ConfigError(f"{SIDE_FILE}: ship.regenerate must be on or off, not {value!r}")
    return value == "on"


def regenerate_stale(run: Any, repo: Path, command: str, say: Callable[[str], None]) -> str | None:
    """Run `command` on the clean tree and commit what it wrote; return a refusal, or None."""
    try:
        text = _on_default_branch(repo, SIDE_FILE)
        enabled = parse_regenerate_setting(yaml.safe_load(text)) if text else False
    except (ConfigError, yaml.YAMLError) as exc:
        return f"{exc} (on the default branch); nothing was pushed"
    if not enabled:
        return None
    result = run.step("regenerate stale generated pages", command, shell=True)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).rstrip().splitlines()[-10:])
        return f"`{command}` failed (exit {result.returncode}); nothing was pushed\n{tail}"
    listing = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "-z", "--untracked-files=all"],
                             capture_output=True, text=True).stdout.split("\0")
    paths = [entry[3:] for entry in listing if len(entry) > 3]
    if not paths:
        return None
    if run.step("stage the regenerated pages", ["git", "-C", str(repo), "add", "--", *paths]).returncode != 0 or run.step(
            "commit the regenerated pages", ["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m",
                                             "Regenerate stale generated pages (ship)"]).returncode != 0:
        return "the regenerated pages could not be committed; run the regenerate command, commit, then ship again"
    say(f"ship: regenerated {len(paths)} stale generated file(s) and committed them: {', '.join(paths)}")
    return None
