"""Shared git subprocess helpers: one function per return shape, and the default-branch lookup ship and the checks use."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

_HOOK_GIT_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")


def git_env() -> dict[str, str]:
    """Return the environment without the GIT_ variables a hook exports, so `git -C` reads the repository it is given."""
    return {k: v for k, v in os.environ.items() if k not in _HOOK_GIT_VARS}


def git(repo: Path, *args: str) -> str:
    """Return git's unstripped stdout in `repo`; raise CalledProcessError when git fails."""
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def git_read(repo: Path, *args: str) -> str | None:
    """Return git's unstripped stdout in `repo` with hook GIT_ variables removed, or None when git fails."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=git_env(), check=False)
    return done.stdout if done.returncode == 0 else None


def git_or_empty(repo: Path, *args: str) -> str:
    """Return git's stripped stdout in `repo`, or '' when git fails."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def git_bytes_or_none(repo: Path, *args: str) -> bytes | None:
    """Return git's raw stdout bytes in `repo`, or None when git fails."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    return done.stdout if done.returncode == 0 else None


def default_branch(repo: Path) -> str:
    """Return origin's default branch as a short ref (e.g. `origin/main`), or `origin/main` when origin/HEAD is unset."""
    done = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return (done.stdout.strip() if done.returncode == 0 else "") or "origin/main"


def default_merge_base(repo: Path, head: str) -> str | None:
    """Return the merge base of `head` with the first existing of origin/HEAD, origin/main, origin/master, or None."""
    for ref in dict.fromkeys((default_branch(repo), "origin/main", "origin/master")):
        if git_bytes_or_none(repo, "rev-parse", "-q", "--verify", ref) is not None:
            if base := git_bytes_or_none(repo, "merge-base", ref, head):
                return base.decode().strip()
    return None
