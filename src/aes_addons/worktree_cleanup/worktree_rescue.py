"""Rescue an idle lane's uncommitted work to a pushed `rescue/` branch, then remove the lane.

Nothing here skips a check: the secret scan, the commit hooks and the push hooks all run, and a refusal puts the
lane back exactly as it was (every change uncommitted, the original branch checked out).

Status: Active; backs up idle uncommitted work onto secret-scanned rescue branches.

Implements: worktree-rescue/rescue-idle-uncommitted-work-to-a-pushed-branch

Requirement text (generated):
    worktree-rescue/rescue-idle-uncommitted-work-to-a-pushed-branch: `aes-worktree-cleanup` SHALL
        rescue a lane that has uncommitted changes (tracked edits or untracked files that are not
        ignored) when all hold: it passes every other keep check of "Remove finished lanes and
        report the rest" and "Archive then remove idle unmerged lanes" (ignored non-cache files
        under 1 MiB, not in use by a process or a systemd user unit, not locked, not passed as
        `--keep-lane`, no submodules, not at the hidden removal path); no merge, rebase,
        cherry-pick, revert or bisect is in progress and no path is unmerged; it has been idle for
        at least the `rescue_after_hours` setting (the archive limit, with the same overrides; 0 or
        less turns rescue off), where idle counts from the newest of the lane's git metadata times
        and the modification times of its changed files; `--merged-lane` SHALL NOT shorten this
        wait; and origin's GitHub owner is the `owner:` setting and GitHub, asked through that
        owner's gh wrapper, reports the repository private. A dirty idle lane that fails only the
        last check SHALL be kept with the reason `uncommitted changes; not rescued: origin is not a
        private repository of the owner`, because a rescue push publishes the work, and SHALL be
        listed in the next review-issue comment. Every keep check SHALL run before anything is
        committed. A dirty lane idle less than the limit SHALL be kept with the reason `uncommitted
        changes`. The rescue SHALL: create the branch `rescue/<lane folder name>-<YYYYMMDD>` at the
        lane's HEAD (a name that exists locally or on origin gets `-2`, `-3` and so on appended);
        stage everything with `git add -A`, so ignored files stay out; scan the staged changes with
        `gitleaks git --staged` (gitleaks missing from `PATH` counts as a refusal, so an unscanned
        rescue is never pushed); commit with the repository's commit hooks running; push that branch
        to origin with the push hooks running; and read the branch back with `git ls-remote origin
        refs/heads/<branch>`. Only when the remote holds exactly the local commit SHALL the lane,
        now clean and with its tip on a remote branch, be removed as in "Archive then remove idle
        unmerged lanes" (no second idle wait, but the in-use and move-aside steps still apply), with
        the rescue branch kept; a removal that then fails SHALL leave the lane on its pushed rescue
        branch, reported as rescued but kept. Nothing SHALL pass `--no-verify`, `--force` or any
        other flag that skips a check. When the scan, the commit or the push is refused, or the
        read-back differs, the lane SHALL be put back (the rescue branch reset to the original
        commit keeping every file, so all changes are uncommitted and none is staged; the original
        branch or detached commit checked out again; the local rescue branch then deleted with `git
        branch -d`), kept with the reason `rescue refused: <step>: <first line of the tool's
        output>`, and the refusal SHALL be written to the day's log and the review issue. A branch
        the push or read-back left on origin SHALL be left there and named in the refusal. The
        put-back rewrites the lane's HEAD and index, so the idle clock starts again and the rescue
        is next tried after another full limit. A rescue SHALL NOT fail the run. Each rescue SHALL
        append to the day's log the repository, the branch, the commit, the files it holds and the
        command `git -C <repo> worktree add <path> <branch>` that brings the lane back. Without
        `--apply` the lane SHALL only be listed as rescuable, with nothing committed or pushed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from aes_addons.worktree_cleanup.worktree_gitlane import (
    Lane,
    git,
    github_slug,
    idle_minutes,
    repo_is_private,
)
from aes_addons.worktree_cleanup.worktree_removal import REMOVE_TIMEOUT, archive_and_remove
from aes_addons.worktree_cleanup.worktree_settings import owner

# Files git leaves in the git folder while an operation that `git add -A` would wrongly finish is under way.
IN_PROGRESS = {"MERGE_HEAD": "merge", "rebase-merge": "rebase", "rebase-apply": "rebase",
               "CHERRY_PICK_HEAD": "cherry-pick", "REVERT_HEAD": "revert", "BISECT_LOG": "bisect"}
NOT_PRIVATE = "uncommitted changes; not rescued: origin is not a private repository of the owner"


@dataclass
class Rescue:
    """What one rescue did: `status` is rescued, rescued-kept (pushed, removal failed) or refused."""

    repo: Path
    lane: Path
    status: str
    branch: str = ""
    commit: str = ""
    reason: str = ""
    subjects: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    @property
    def restore(self) -> str:
        return f"git -C {self.repo} worktree add {self.lane} {self.branch}"


def operation_in_progress(lane: Lane) -> str | None:
    """The git operation under way in the lane (merge, rebase, ...) or `unmerged paths`, else None."""
    gitdir = Path(git(lane.path, "rev-parse", "--absolute-git-dir").stdout.strip() or lane.path / ".git")
    for name, what in IN_PROGRESS.items():
        if (gitdir / name).exists():
            return what
    if git(lane.path, "diff", "--name-only", "--diff-filter=U").stdout.strip():
        return "unmerged paths"
    return None


def dirty_idle_minutes(repo: Path, lane: Lane) -> float:
    """Minutes since the lane last changed: git's own times, or a changed file's modification time if newer.

    Editing a file changes none of git's times, so a lane being edited without a commit would look idle.
    """
    newest = 0.0
    out = git(lane.path, "status", "--porcelain", "-z", "--untracked-files=all")
    for entry in out.stdout.split("\0"):
        if len(entry) > 3:
            try:
                newest = max(newest, (lane.path / entry[3:]).lstat().st_mtime)
            except OSError:
                continue  # deleted, or the second name of a rename
    files = (time.time() - newest) / 60 if newest else float("inf")
    return min(idle_minutes(repo, lane), files)


def may_rescue_to(repo: Path) -> bool:
    """True when origin is a GitHub repository of the `owner:` setting that GitHub reports private."""
    slug = github_slug(repo)
    person = owner()
    return bool(slug and person and slug.split("/", 1)[0] == person and repo_is_private(repo, slug))


def _remote_sha(repo: Path, branch: str) -> str:
    out = git(repo, "ls-remote", "origin", f"refs/heads/{branch}", timeout=60)
    return out.stdout.split()[0] if out.returncode == 0 and out.stdout.strip() else ""


def rescue_name(repo: Path, lane: Lane) -> str:
    """`rescue/<lane folder>-<YYYYMMDD>`, with -2, -3 ... when that name exists locally or on origin."""
    stem = f"rescue/{lane.path.name}-{time.strftime('%Y%m%d')}"
    name, n = stem, 1
    while git(repo, "rev-parse", "-q", "--verify", f"refs/heads/{name}").returncode == 0 or _remote_sha(repo, name):
        n += 1
        name = f"{stem}-{n}"
    return name


def _first_line(done: subprocess.CompletedProcess) -> str:
    text = (done.stderr or "").strip() or (done.stdout or "").strip()
    return text.splitlines()[0][:200] if text else f"exit {done.returncode}"


def _scan(lane: Lane) -> subprocess.CompletedProcess:
    tool = shutil.which("gitleaks")
    if tool is None:
        return subprocess.CompletedProcess(["gitleaks"], 127, "", "gitleaks is not installed, so the rescue cannot be scanned")
    cmd = [tool, "git", "--pre-commit", "--staged", "--no-banner", "--no-color", "--redact", str(lane.path)]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=REMOVE_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", "gitleaks timed out")
    if done.returncode == 1:  # gitleaks' exit code for a finding; its log lines name no file
        done.stderr = f"gitleaks found a possible secret in the staged changes (see: gitleaks git --pre-commit --staged -v {lane.path})"
    return done


def _put_back(lane: Lane, branch: str, log: Callable[[str], None]) -> str:
    """Undo a refused rescue: reset to the original commit keeping files, switch back, delete the branch."""
    steps = [("reset", "-q", "--mixed", lane.head),
             ("switch", "-q", lane.branch) if lane.branch else ("switch", "-q", "--detach", lane.head),
             ("branch", "-q", "-d", branch)]
    for step in steps:
        done = git(lane.path, *step)
        if done.returncode != 0:
            note = f"put back stopped at git {step[0]}: {_first_line(done)}"
            log(f"  {note}; the lane is at {lane.path} on {branch}")
            return f"; {note}"
    return ""


def rescue_lane(repo: Path, lane: Lane, base: str, log: Callable[[str], None], log_dir: Path,
                ignore: set[int] | None = None) -> Rescue:
    """Commit everything in the lane to a new rescue branch, push it, read it back, then remove the lane."""
    branch = rescue_name(repo, lane)
    quiet = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    made = git(lane.path, "switch", "-q", "-c", branch)
    if made.returncode != 0:
        return Rescue(repo, lane.path, "refused", reason=f"rescue refused: branch: {_first_line(made)}")
    steps: list[tuple[str, Callable[[], subprocess.CompletedProcess]]] = [
        ("stage", lambda: git(lane.path, "add", "-A")),
        ("scan", lambda: _scan(lane)),
        ("commit", lambda: git(lane.path, "commit", "-q", "-m", f"rescue: uncommitted work left in {lane.path.name}",
                               timeout=REMOVE_TIMEOUT, env=quiet)),
        ("push", lambda: git(lane.path, "push", "-q", "origin", f"{branch}:refs/heads/{branch}",
                             timeout=REMOVE_TIMEOUT, env=quiet)),
    ]
    for step, run in steps:
        done = run()
        if done.returncode != 0:
            left = f" (origin keeps {branch})" if step == "push" and _remote_sha(repo, branch) else ""
            reason = f"rescue refused: {step}: {_first_line(done)}{left}"
            log(f"rescue {lane.path}: {reason}")
            return Rescue(repo, lane.path, "refused", reason=reason + _put_back(lane, branch, log))
    sha = git(lane.path, "rev-parse", "HEAD").stdout.strip()
    remote = _remote_sha(repo, branch)
    if remote != sha:
        reason = f"rescue refused: read-back: origin has {remote[:12] or 'nothing'} for {branch}, not {sha[:12]} (origin branch left as is)"
        log(f"rescue {lane.path}: {reason}")
        return Rescue(repo, lane.path, "refused", reason=reason + _put_back(lane, branch, log))
    found = Rescue(repo, lane.path, "rescued", branch=branch, commit=sha,
                   subjects=git(repo, "log", "--format=%s", f"{base}..{sha}").stdout.splitlines(),
                   files=git(repo, "diff", "--name-only", f"{base}...{sha}").stdout.splitlines())
    log(f"rescue {lane.path} repo={repo} branch={branch} commit={sha} files={','.join(found.files[:20])}"
        f"{' ...' if len(found.files) > 20 else ''}; restore: {found.restore}")
    moved = Lane(lane.path, sha, branch, locked=False, prunable=False)
    if not archive_and_remove(repo, moved, base, log, log_dir, ignore):
        found.status, found.reason = "rescued-kept", f"rescued to {branch} but kept: removal failed (see the day's log)"
    return found
