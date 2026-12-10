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
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.config import SIDE_FILE, ConfigError, _on_default_branch
from lockstep.checks.project import _strip_generated_blocks


def parse_regenerate_setting(data: Any) -> bool:
    """True when `ship.regenerate` is `on` (the default); raises ConfigError when it is neither on nor off."""
    ship = data.get("ship") if isinstance(data, dict) else None
    value = ship.get("regenerate", "on") if isinstance(ship, dict) else "on"
    value = "on" if value is True else "off" if value is False else value  # YAML 1.1 reads unquoted on/off as booleans
    if value not in ("on", "off"):
        raise ConfigError(f"{SIDE_FILE}: ship.regenerate must be on or off, not {value!r}")
    return value == "on"


WHOLE = ("generated/", "docs/status.md", "docs/links.json")  # files that are generated output from top to bottom
MARKED = re.compile(r"<!-- (lockstep facts: [^>]*|(?:lockstep|code2check) status:[^>]*|lockstep:specs:start) -->.*?"
                    r"<!-- (/lockstep facts: [^>]*|/(?:lockstep|code2check) status|lockstep:specs:end) -->", re.DOTALL)


def _hand_text(text: str) -> list[str]:
    """The non-blank lines outside every marked generated block (docstring, plan status, facts and specs-index blocks)."""
    lines = MARKED.sub("", text).splitlines()
    end, _ = _strip_generated_blocks(lines, 0, len(lines), len(lines))
    return [line for line in lines[:end] if line.strip()]


def _outside_generated(repo: Path, paths: list[str]) -> list[str]:
    """The changed paths whose text outside generated blocks differs from HEAD (a new or deleted file always does)."""
    def old(p: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{p}"], capture_output=True, text=True)
    return [p for p in paths if not (p.startswith(WHOLE[0]) or p in WHOLE) and (
        not (repo / p).is_file() or (o := old(p)).returncode or _hand_text(o.stdout) != _hand_text((repo / p).read_text(errors="replace")))]


def _put_back(repo: Path, entries: list[str]) -> None:
    """Restore every tracked file the run changed and remove every untracked file it added (and folders left empty)."""
    if tracked := [e[3:] for e in entries if not e.startswith("??")]:
        subprocess.run(["git", "-C", str(repo), "restore", "--source=HEAD", "--staged", "--worktree", "--", *tracked], capture_output=True)
    for new in (repo / e[3:] for e in entries if e.startswith("??")):
        new.unlink(missing_ok=True)
        while (new := new.parent) != repo and not any(new.iterdir()):
            new.rmdir()


def commit_regenerated(run: Any, repo: Path, command: str) -> str | None:
    """Run `command` on the clean tree; commit what it wrote when that is only generated text, else put the tree back and refuse."""
    result = run.step("regenerate the generated pages", command, shell=True)
    entries = [e for e in subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "-z", "--untracked-files=all"],
                                         capture_output=True, text=True).stdout.split("\0") if len(e) > 3]
    paths = [e[3:] for e in entries]
    others = [] if result.returncode else _outside_generated(repo, paths)
    if result.returncode or others:
        _put_back(repo, entries)
        return (f"`{command}` failed (exit {result.returncode}); run it, commit, then ship again\n" + "\n".join((result.stdout + result.stderr).rstrip().splitlines()[-10:])
                if result.returncode else f"`{command}` changed {', '.join(others)} outside generated text; the tree is put back. Review that change, commit it, then ship again")
    if paths and (run.step("stage the generated pages", ["git", "-C", str(repo), "add", "--", *paths]).returncode or run.step(
            "commit the generated pages", ["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m", "Regenerate stale generated pages (ship)"]).returncode):
        return f"regenerated {', '.join(paths)} but could not commit it; commit it, then ship again"
    if paths:
        short = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        run.say(f"ship: regenerated {', '.join(paths)} and committed it as {short}")
    return None


def regenerate_stale(run: Any, repo: Path, command: str) -> str | None:
    """Before the check: regenerate and commit stale pages unless `ship.regenerate` is off on the default branch."""
    try:
        enabled = bool(text := _on_default_branch(repo, SIDE_FILE)) and parse_regenerate_setting(yaml.safe_load(text))
    except (ConfigError, yaml.YAMLError) as exc:
        return f"{exc} (on the default branch)"
    return commit_regenerated(run, repo, command) if enabled else None
