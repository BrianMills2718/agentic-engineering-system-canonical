"""Fast-forward a repository's primary checkout when it is clean, idle and behind the remote default branch.

Status: Active; fast-forwards clean idle main checkouts without rebasing or resetting.

Implements: worktree-primary/fast-forward-primary-checkouts-that-are-clean-and-idle

Requirement text (generated):
    worktree-primary/fast-forward-primary-checkouts-that-are-clean-and-idle: After judging a
        repository's lanes, `aes-worktree-cleanup` SHALL fast-forward the repository's primary
        checkout (the main worktree, the parent of `--git-common-dir`) to the remote default branch
        with `git merge --ff-only`, and only when all hold: the checkout is on the branch that the
        remote default branch tracks; `git status --porcelain` is empty (ignored files do not
        count); the local branch is a strict ancestor of the remote default branch after the sweep's
        fetch; no git command holds the checkout's `index.lock`; and no running process outside the
        sweep's own ancestors and session has its working directory inside the checkout, not
        counting processes inside a linked worktree nested in it. It SHALL never reset or rebase the
        checkout. Each fast-forward SHALL append the checkout, branch, old commit and new commit to
        the day's log. A checkout that is behind but not moved SHALL be listed with the reason.
        Without `--apply` it SHALL only list the checkout as fast-forwardable. Repositories with no
        lanes SHALL be fetched and judged too. A checkout whose root folder is read-only
        (`canonical_lock.py` locked it while a lane claim is live) SHALL be moved with
        `canonical_lock.py --sync` (unlock, `git pull --ff-only`, re-lock) instead of `git merge`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from aes_addons.worktree_cleanup.worktree_gitlane import Lane, git, primary_checkout
from aes_addons.worktree_cleanup.worktree_removal import REMOVE_TIMEOUT
from aes_addons.worktree_cleanup.worktree_settings import canonical_lock
from aes_addons.worktree_cleanup.worktree_usage import busy


def judge_primary(primary: Path, base: str, ignore: set[int], nested: tuple[Path, ...]) -> tuple[str | None, str, str, str]:
    """Return (why the checkout must not move or None, its branch label, old commit, new commit).

    A reason of "" means the checkout is already current: nothing to do and nothing to report.
    """
    head = git(primary, "symbolic-ref", "-q", "--short", "HEAD").stdout.strip()
    label = head or "detached"
    old = git(primary, "rev-parse", "HEAD").stdout.strip()
    new = git(primary, "rev-parse", base).stdout.strip()
    want = base.split("/", 1)[1]
    if head != want:
        return f"not on {want}", label, old, new
    if old == new:
        return "", label, old, new
    status = git(primary, "status", "--porcelain", "--untracked-files=all")
    if status.returncode != 0:
        return f"git status failed: {status.stderr.strip()[:120]}", label, old, new
    if status.stdout.strip():
        return "uncommitted changes", label, old, new
    if git(primary, "merge-base", "--is-ancestor", old, new).returncode != 0:
        return f"diverged from {base}", label, old, new
    lock = Path(git(primary, "rev-parse", "--path-format=absolute", "--git-path", "index.lock").stdout.strip() or primary / ".git" / "index.lock")
    if lock.exists():
        since = time.strftime("%Y-%m-%dT%H:%M", time.localtime(lock.stat().st_mtime))
        return f"index.lock present since {since} (a git command is running, or one stopped and left it)", label, old, new
    pid = busy(primary, ignore, nested)
    if pid:
        return f"in use by process {pid}", label, old, new
    return None, label, old, new


def fast_forward_primary(repo: Path, base: str | None, found: list[Lane], apply: bool, ignore: set[int], log: Callable[[str], None]) -> tuple[list[str], Counter]:
    """Fast-forward the primary checkout of repo to base when judge_primary allows it."""
    tally: Counter = Counter()
    primary = primary_checkout(repo).resolve()
    if base is None:
        tally["ff_skipped"] += 1
        return [f"skip fast-forward {primary}: no remote default branch"], tally
    reason, label, old, new = judge_primary(primary, base, ignore, tuple(l.path for l in found))
    if reason == "":
        return [], tally
    where = f"{primary} [{label}]"
    if reason:
        tally["ff_skipped"] += 1
        return [f"skip fast-forward {where}: {reason}"], tally
    if not apply:
        tally["fast_forwardable"] += 1
        return [f"fast-forwardable {where} {old[:12]} -> {new[:12]}"], tally
    log(f"fast-forward {where} {old} -> {new} (both on {base}; nothing local is lost)")
    tool = canonical_lock()
    if not os.access(primary, os.W_OK) and tool is not None and tool.exists():
        log(f"  {primary} is read-only (canonical lock); moving it with {tool.name} --sync")
        done = subprocess.run([sys.executable, str(tool), "--sync", str(primary), "--quiet"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=REMOVE_TIMEOUT, check=False)
    else:
        done = git(primary, "merge", "--ff-only", "-q", new)
    if done.returncode != 0:
        log(f"  fast-forward failed: {done.stderr.strip()[:200]}")
        tally["failed"] += 1
    else:
        tally["fast_forwarded"] += 1
    return [], tally
