"""Ship does the paperwork a refusal used to hand back: it picks a check when there is no Makefile check, regenerates
generated text before the check, and commits what a passing check rewrote.

Implements: ship/choose-a-check-when-the-repository-has-no-makefile-check
Implements: ship/regenerate-generated-text-before-the-check
Implements: ship/commit-what-the-check-regenerated-and-check-again

Requirement text (generated):
    ship/choose-a-check-when-the-repository-has-no-makefile-check: When `--check` is not given,
        `ship` SHALL use, in this order: the string `ship.check` in `lockstep.yaml` on the default
        branch at `origin` (never the branch being shipped); `make check` when the top-level
        `Makefile`, `makefile` or `GNUmakefile` defines a `check:` target; otherwise a default it
        builds from what the repository holds: `git diff --check <merge base>` (whitespace errors
        and conflict markers in the merge's changes), then `npm test` when `package.json` has a
        `scripts.test` entry, then the Python tests when a `tests/` folder or a top-level
        `test_*.py` file exists (`uv run pytest -q` when `pyproject.toml` exists, else `uv run
        --no-project --with pytest python -m pytest -q`). It SHALL print and log which check it
        chose and why (for the detected default, also how to declare one in `lockstep.yaml`).
        Whether a `check` target exists SHALL be asked of `make` (`make -q check`, exit 2 meaning no
        such target) when no plain `check:` line is found. A `--check` given on the command line
        SHALL be used as given.
    ship/regenerate-generated-text-before-the-check: In a repository whose top-level Makefile runs
        `lockstep check project`, after the rebase and before the gates `ship` SHALL run the
        regenerate command (`SHIP_REGENERATE`, default `uv run lockstep check project`). When it
        changes tracked files or writes new files under `generated/`, `ship` SHALL commit exactly
        those as one commit through the repository's commit hooks and check and merge that commit.
        When it writes any other new file, `ship` SHALL refuse naming the files, with nothing
        pushed. When the command itself exits non-zero, `ship` SHALL print and log one line saying
        so and go on, so the check decides.
    ship/commit-what-the-check-regenerated-and-check-again: When the check passes and leaves the
        tree changed (HEAD unchanged), and every change is a generated file (a file under
        `generated/`, new or modified, or a modified `docs/status.md` or `docs/links.json`), `ship`
        SHALL commit those files as one commit through the repository's commit hooks, run the gates
        that judge a new head again, and run the check once more on the new commit, merging it only
        when that check passes and leaves the tree clean. When any change is something else (a
        modified source, lock or fixture file, a new file outside `generated/`, a deleted file), or
        the check moved HEAD, `ship` SHALL refuse as before, naming the paths, with nothing pushed.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.config import SIDE_FILE, _on_default_branch
from lockstep.ship_planning import DEFAULT_CHECK, merge_base

MAKEFILES = ("GNUmakefile", "makefile", "Makefile")
_CHECK_TARGET = re.compile(r"^check\s*:(?!=)", re.MULTILINE)
GENERATED_ROOT = "generated/"
# Generated files a check may rewrite and ship may commit after it: Lockstep's generator output and status pages.
# Anything else a check rewrites (source, lock files, fixtures) is still refused.
GENERATED_FILES = ("docs/status.md", "docs/links.json")
REGENERATE = "uv run lockstep check project"  # override: SHIP_REGENERATE (shared with the rebase-conflict regenerate)
TREE_CHANGED = "the check changed the tree; commit what it wrote and ship again"


def _makefile_text(repo: Path) -> str | None:
    """The text of the top-level Makefile make would read, or None when there is none."""
    for name in MAKEFILES:
        path = repo / name
        if path.is_file():
            try:
                return path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
    return None


def _has_check_target(repo: Path, text: str) -> bool:
    """True when make knows a `check` target: a plain `check:` line, else `make -q check` not exiting 2 (no such target).

    `make -q` runs no recipe; it covers `all check:` lines and targets from included files that the plain match misses.
    """
    if _CHECK_TARGET.search(text):
        return True
    try:
        asked = subprocess.run(["make", "-q", "check"], cwd=repo, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return True  # cannot ask make: keep `make check`, which fails loudly when the target is missing
    # Exit 2 is any make error; only "no rule to make target" means there is no check target. A broken Makefile keeps
    # `make check`, which then fails loudly instead of dropping to the detected floor.
    return not (asked.returncode == 2 and "No rule to make target" in asked.stderr)


def _declared_check(repo: Path) -> str | None:
    """`ship.check` from lockstep.yaml on the default branch at origin, never the branch being shipped."""
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE)) or {}
    except yaml.YAMLError:
        return None
    section = data.get("ship") if isinstance(data, dict) else None
    check = section.get("check") if isinstance(section, dict) else None
    return check.strip() if isinstance(check, str) and check.strip() else None


def _detected_check(repo: Path) -> str:
    """A default built from what the repository holds; never a no-op, since `git diff --check` always runs."""
    base = merge_base(repo) or "HEAD~1"
    parts = [f"git diff --check {shlex.quote(base)}"]
    package = repo / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(package.read_text(encoding="utf-8")).get("scripts") or {}
        except (OSError, ValueError, AttributeError):
            scripts = {}
        if isinstance(scripts, dict) and scripts.get("test"):
            parts.append("npm test")
    if (repo / "tests").is_dir() or any(repo.glob("test_*.py")):
        parts.append("uv run pytest -q" if (repo / "pyproject.toml").is_file()
                     else "uv run --no-project --with pytest python -m pytest -q")
    return " && ".join(parts)


def resolve_check(run: Any, repo: Path, explicit: str | None) -> str:
    """Return the check to run: `--check`, else `ship.check` on the default branch, else `make check`, else a detected default.

    Implements: ship/choose-a-check-when-the-repository-has-no-makefile-check

    Requirement text (generated):
        ship/choose-a-check-when-the-repository-has-no-makefile-check: When `--check` is not given,
            `ship` SHALL use, in this order: the string `ship.check` in `lockstep.yaml` on the
            default branch at `origin` (never the branch being shipped); `make check` when the
            top-level `Makefile`, `makefile` or `GNUmakefile` defines a `check:` target; otherwise a
            default it builds from what the repository holds: `git diff --check <merge base>`
            (whitespace errors and conflict markers in the merge's changes), then `npm test` when
            `package.json` has a `scripts.test` entry, then the Python tests when a `tests/` folder
            or a top-level `test_*.py` file exists (`uv run pytest -q` when `pyproject.toml` exists,
            else `uv run --no-project --with pytest python -m pytest -q`). It SHALL print and log
            which check it chose and why (for the detected default, also how to declare one in
            `lockstep.yaml`). Whether a `check` target exists SHALL be asked of `make` (`make -q
            check`, exit 2 meaning no such target) when no plain `check:` line is found. A `--check`
            given on the command line SHALL be used as given.
    """
    if explicit:
        return explicit
    if declared := _declared_check(repo):
        run.say(f"ship: check `{declared}` (lockstep.yaml ship.check on the default branch)")
        return declared
    text = _makefile_text(repo)
    if text is not None and _has_check_target(repo, text):
        run.say(f"ship: check `{DEFAULT_CHECK}` (the Makefile's check target)")
        return DEFAULT_CHECK
    detected = _detected_check(repo)
    why = "no Makefile" if text is None else "the Makefile has no `check:` target"
    run.say(f"ship: check `{detected}` ({why}; declare one as ship.check in lockstep.yaml, `ship: {{check: ...}}`, or pass --check)")
    return detected


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _changes(repo: Path, tracked_ok: bool) -> tuple[list[str], list[str]]:
    """(paths ship may commit, paths it may not) from `git status -z`.

    New files ship may commit only under generated/. Modified tracked files: any when `tracked_ok` (the regenerate
    command, Lockstep itself, wrote them), else only generated ones (under generated/ or in GENERATED_FILES).
    """
    ok: list[str] = []
    other: list[str] = []
    entries = iter(_git(repo, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0"))
    for entry in entries:
        if not entry:
            continue
        code, path = entry[:2], entry[3:]
        if "R" in code or "C" in code:
            next(entries, None)  # -z writes a rename's or copy's original path as its own entry
        generated = path.startswith(GENERATED_ROOT) or path in GENERATED_FILES
        if code == "??":
            (ok if path.startswith(GENERATED_ROOT) else other).append(path)
        elif "D" in code or "R" in code or "C" in code or "U" in code or "A" in code:
            other.append(path)
        else:
            (ok if tracked_ok or generated else other).append(path)
    return ok, other


def _commit(run: Any, repo: Path, paths: list[str], message: str) -> str | None:
    """Stage paths and commit them through the repository's own commit hooks; return why it failed, or None."""
    if run.step("stage the regenerated files", ["git", "-C", str(repo), "add", "--", *paths]).returncode != 0:
        return "could not stage the regenerated files"
    if run.step("commit the regenerated files", ["git", "-C", str(repo), "commit", "-q", "-m", message]).returncode != 0:
        return "could not commit the regenerated files (a commit hook may have refused them; see above)"
    return None


def regenerate_before_check(run: Any, repo: Path) -> str | None:
    """Where the Makefile runs `lockstep check project`, regenerate and commit what changed; return a refusal or None.

    Implements: ship/regenerate-generated-text-before-the-check

    Requirement text (generated):
        ship/regenerate-generated-text-before-the-check: In a repository whose top-level Makefile
            runs `lockstep check project`, after the rebase and before the gates `ship` SHALL run
            the regenerate command (`SHIP_REGENERATE`, default `uv run lockstep check project`).
            When it changes tracked files or writes new files under `generated/`, `ship` SHALL
            commit exactly those as one commit through the repository's commit hooks and check and
            merge that commit. When it writes any other new file, `ship` SHALL refuse naming the
            files, with nothing pushed. When the command itself exits non-zero, `ship` SHALL print
            and log one line saying so and go on, so the check decides.
    """
    text = _makefile_text(repo)
    if text is None or "lockstep check project" not in text:
        return None
    command = os.environ.get("SHIP_REGENERATE") or REGENERATE
    if run.step("regenerate generated text", command, shell=True).returncode != 0:
        run.say(f"ship: `{command}` failed, so nothing was regenerated; the check decides")
        # The tree was clean before (ship refuses a dirty one), so whatever is changed or new now the failed command
        # wrote: put it all back, so a later step cannot commit a half-written file.
        _git(repo, "checkout", "--", ".")
        _git(repo, "clean", "-fdq")
        return None
    ok, other = _changes(repo, tracked_ok=True)
    if other:
        return f"`{command}` wrote files ship does not commit for you: {', '.join(other)}; review and commit them, then ship again"
    if not ok:
        return None
    if failed := _commit(run, repo, ok, "Regenerate generated text (ship)"):
        return f"{failed}; nothing was pushed"
    run.say(f"ship: regenerated and committed {', '.join(ok)}")
    return None


def commit_check_output(run: Any, repo: Path) -> str | None:
    """After a passing check that changed the tree, commit what it wrote when ship may; return a refusal or None.

    Implements: ship/commit-what-the-check-regenerated-and-check-again

    Requirement text (generated):
        ship/commit-what-the-check-regenerated-and-check-again: When the check passes and leaves the
            tree changed (HEAD unchanged), and every change is a generated file (a file under
            `generated/`, new or modified, or a modified `docs/status.md` or `docs/links.json`),
            `ship` SHALL commit those files as one commit through the repository's commit hooks, run
            the gates that judge a new head again, and run the check once more on the new commit,
            merging it only when that check passes and leaves the tree clean. When any change is
            something else (a modified source, lock or fixture file, a new file outside
            `generated/`, a deleted file), or the check moved HEAD, `ship` SHALL refuse as before,
            naming the paths, with nothing pushed.
    """
    ok, other = _changes(repo, tracked_ok=False)
    if other or not ok:
        return f"the check changed the tree ({', '.join(other or ok) or 'unknown paths'}); commit what it wrote and ship again"
    if failed := _commit(run, repo, ok, "Commit files the check regenerated (ship)"):
        return f"{failed}; nothing was pushed"
    run.say(f"ship: the check rewrote {', '.join(ok)}; committed them and checking again")
    return None
