"""Rescue an idle lane's uncommitted work to a pushed `rescue/` branch, remove the lane, and post the review issue comment.

Nothing here skips a check: the secret scan, the commit hooks and the push hooks all run, and a refusal puts the
lane back exactly as it was (every change uncommitted, the original branch checked out).

Status: Active; backs up idle uncommitted work onto secret-scanned rescue branches and posts review-issue summaries.

Implements: worktree-rescue/hand-rescued-work-to-an-agent-for-review
Implements: worktree-rescue/rescue-idle-uncommitted-work-to-a-pushed-branch
"""

from __future__ import annotations

import json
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
from aes_addons.worktree_cleanup.worktree_settings import gh_for, owner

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


REVIEW_TITLE = "Review rescued worktrees"
REVIEW_LABEL = "owner:agent"
REVIEW_ASK = (
    "Please review each rescued branch below. Finish work of real value as a normal pull request, or put it to "
    "the person in plain words; otherwise leave the branch. A refused rescue is still in its worktree."
)


def comment_body(rescues: list[Rescue], not_private: list[str]) -> str:
    """The issue comment: each rescued branch, each refusal and each dirty lane kept because origin is public."""
    parts = [REVIEW_ASK]
    for r in rescues:
        if r.status == "refused":
            parts.append(f"### Refused: `{r.lane}`\n\n{r.reason}")
            continue
        subjects = "\n".join(f"  - {s}" for s in r.subjects[:20]) or "  - (none)"
        files = "\n".join(f"  - `{f}`" for f in r.files[:50]) or "  - (none)"
        kept = f"\n- {r.reason}" if r.status == "rescued-kept" else ""
        parts.append(f"### `{r.repo.name}`: `{r.branch}`\n\n- commit `{r.commit}`{kept}\n- restore: `{r.restore}`\n"
                     f"- commits not on the default branch:\n{subjects}\n- files changed:\n{files}")
    if not_private:
        parts.append("### Kept, not rescued (origin is not a private repository of the owner)\n\n"
                     + "\n".join(f"- `{p}`" for p in not_private))
    return "\n\n".join(parts) + "\n"


def _gh_review(repo: str, *args: str, body: str | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([gh_for(repo), *args, "-R", repo], input=body, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def post_review(repo: str, rescues: list[Rescue], not_private: list[str], log: Callable[[str], None]) -> bool:
    """Comment on the open review issue in repo, or create it; False (logged) when GitHub refuses."""
    body = comment_body(rescues, not_private)
    found = _gh_review(repo, "issue", "list", "--state", "open", "--label", REVIEW_LABEL, "--search", f'in:title "{REVIEW_TITLE}"',
                       "--json", "number,title")
    if found.returncode != 0:
        log(f"review issue: listing issues in {repo} failed: {found.stderr.strip()[:200]}")
        return False
    try:
        number = next((i["number"] for i in json.loads(found.stdout or "[]") if i.get("title") == REVIEW_TITLE), None)
    except ValueError:
        log(f"review issue: unreadable issue list from {repo}")
        return False
    if number is None:
        done = _gh_review(repo, "issue", "create", "--title", REVIEW_TITLE, "--label", REVIEW_LABEL, "--body-file", "-", body=body)
    else:
        done = _gh_review(repo, "issue", "comment", str(number), "--body-file", "-", body=body)
    if done.returncode != 0:
        log(f"review issue: {'creating' if number is None else f'commenting on #{number}'} in {repo} failed: {done.stderr.strip()[:200]}")
        return False
    log(f"review issue: {'created' if number is None else f'commented on #{number}'} in {repo}: {done.stdout.strip()[:200]}")
    return True
