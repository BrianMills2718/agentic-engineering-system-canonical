"""Git facts about a repository and its linked worktrees (lanes), and pruning of merged local branches.

Status: Active; checks merged branch status and safely prunes finished local branches.

Implements: worktree-gitlane/prune-merged-orphan-local-branches

Requirement text (generated):
    worktree-gitlane/prune-merged-orphan-local-branches: `aes-worktree-cleanup` SHALL, for every
        local branch in each swept repository that is not the remote default branch, not checked out
        in any worktree (including the primary checkout), and not named under `keep/`, delete the
        branch when `--apply` is set if and only if its content is on the remote default branch
        (`content_on`) or GitHub reports a merged pull request for that branch whose head commit is
        exactly the branch tip (checked in one batched `gh pr list --state merged` call per
        repository when needed). Before deleting each branch, the sweep SHALL log the branch name,
        its tip, and the `git -C <repo> branch <name> <tip>` restore command to the day's log, and
        SHALL delete the ref atomically with `git update-ref -d refs/heads/<branch> <tip>`. Without
        `--apply` it SHALL report each matching branch as removable without deleting it. Branches
        with unmerged commits, `keep/*` branches, and checked-out branches SHALL be left untouched.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from aes_addons.worktree_cleanup.worktree_settings import gh_for


@dataclass
class Lane:
    """One linked worktree as `git worktree list --porcelain` reports it."""

    path: Path
    head: str
    branch: str | None
    locked: bool
    prunable: bool
    lock_reason: str = ""


def git(repo: Path, *args: str, timeout: int = 60, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Run git in repo and return the completed process without raising."""
    # --no-optional-locks keeps `git status` from rewriting the index, whose age is the idle signal.
    cmd = ["git", "--no-optional-locks", "-C", str(repo), *args]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, check=False)
    except subprocess.TimeoutExpired:
        # A timeout is a failed step for the caller to report, never a crash that skips the summary.
        return subprocess.CompletedProcess(cmd, 124, "", f"timed out after {timeout} seconds")


def lanes(repo: Path) -> list[Lane]:
    """List the linked worktrees of repo, skipping the main checkout."""
    out = git(repo, "worktree", "list", "--porcelain").stdout
    found: list[Lane] = []
    for block in out.strip().split("\n\n")[1:]:
        fields = dict((line.split(" ", 1) + [""])[:2] for line in block.splitlines())
        branch = fields.get("branch", "").removeprefix("refs/heads/") or None
        found.append(Lane(Path(fields["worktree"]), fields.get("HEAD", ""), branch, "locked" in fields, "prunable" in fields,
                          fields.get("locked", "").strip()))
    return found


def default_branch(repo: Path) -> str | None:
    """Return the remote default branch as origin/<name>, or None when there is none."""
    ref = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if ref.returncode == 0 and ref.stdout.strip():
        return ref.stdout.strip()
    for name in ("origin/main", "origin/master"):
        if git(repo, "rev-parse", "--verify", "-q", name).returncode == 0:
            return name
    return None


def content_on(repo: Path, tip: str, base: str) -> bool:
    """True when tip is an ancestor of base, or every file tip changed has the same content on base."""
    if git(repo, "merge-base", "--is-ancestor", tip, base).returncode == 0:
        return True
    fork = git(repo, "merge-base", tip, base)
    if fork.returncode != 0:
        return False
    changed = git(repo, "diff", "--name-only", "--no-renames", "-z", fork.stdout.strip(), tip)
    if changed.returncode != 0:
        return False
    paths = [p for p in changed.stdout.split("\0") if p]
    # One call compares every changed file between tip and base; exit 0 means identical content.
    return not paths or git(repo, "diff", "--quiet", "--no-renames", tip, base, "--", *paths).returncode == 0


def github_slug(repo: Path) -> str | None:
    """owner/name of origin when it is a GitHub URL (raw config value, before insteadOf rewriting)."""
    url = git(repo, "config", "--get", "remote.origin.url").stdout.strip()
    m = re.search(r"github[^:/]*[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def merged_pr_at(repo: Path, branch: str | None, tip: str) -> int | None:
    """Number of a merged pull request whose head commit is tip, or None.

    This is the core.md merged-PR rule: GitHub keeps the head of a merged pull request, so a lane at
    that exact commit holds nothing the merge did not take, even after main later changed its files.
    """
    slug = github_slug(repo)
    if not slug or not branch:
        return None
    gh = gh_for(slug)
    try:
        out = subprocess.run([gh, "pr", "list", "-R", slug, "--head", branch, "--state", "merged",
                              "--json", "number,headRefOid"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        prs = json.loads(out.stdout or "[]") if out.returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    return next((p["number"] for p in prs if p.get("headRefOid") == tip), None)


def merged_pr_heads(repo: Path) -> set[tuple[str, str]]:
    """All (headRefName, headRefOid) pairs for recent merged pull requests on GitHub, in one call."""
    slug = github_slug(repo)
    if not slug:
        return set()
    try:
        out = subprocess.run([gh_for(slug), "pr", "list", "-R", slug, "--state", "merged", "--limit", "500",
                              "--json", "headRefName,headRefOid"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        prs = json.loads(out.stdout or "[]") if out.returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return set()
    return {(p["headRefName"], p["headRefOid"]) for p in prs if p.get("headRefName") and p.get("headRefOid")}


def repo_is_private(repo: Path, slug: str) -> bool:
    """True only when GitHub, asked through the owner's gh wrapper, says the repository is private."""
    try:
        out = subprocess.run([gh_for(slug), "repo", "view", slug, "--json", "isPrivate"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        return out.returncode == 0 and json.loads(out.stdout or "{}").get("isPrivate") is True
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return False


def primary_checkout(repo: Path) -> Path:
    """The main worktree of repo: the parent of its common git directory."""
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    return Path(common).parent if common else repo


def _orphan_branches(repo: Path, base: str, found: list[Lane]) -> list[tuple[str, str]]:
    in_use = {l.branch for l in found if l.branch} | {base.split("/", 1)[1]}
    primary_branch = git(primary_checkout(repo), "symbolic-ref", "-q", "--short", "HEAD").stdout.strip()
    if primary_branch:
        in_use.add(primary_branch)
    refs = git(repo, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/")
    if refs.returncode != 0:
        return []
    pairs = [row.split() for row in refs.stdout.splitlines() if len(row.split()) == 2]
    return [(b, tip) for b, tip in pairs if b not in in_use and not b.startswith("keep/")]


def sweep_merged_branches(repo: Path, base: str | None, found: list[Lane], apply: bool, log: Callable[[str], None]) -> tuple[list[str], Counter]:
    """Delete (or report) local branches not checked out in any worktree whose work is already merged."""
    lines: list[str] = []
    tally: Counter = Counter()
    if base is None:
        return lines, tally
    pr_heads: set[tuple[str, str]] | None = None
    for branch, tip in _orphan_branches(repo, base, found):
        if not content_on(repo, tip, base):
            pr_heads = merged_pr_heads(repo) if pr_heads is None else pr_heads
            if (branch, tip) not in pr_heads:
                continue
        if not apply:
            tally["branches_removable"] += 1
            lines.append(f"removable-branch {repo} [{branch}] tip={tip[:12]}")
            continue
        log(f"remove-branch {repo} branch={branch} tip={tip} restore: git -C {repo} branch {branch} {tip}")
        deleted = git(repo, "update-ref", "-d", f"refs/heads/{branch}", tip)
        if deleted.returncode == 0:
            tally["branches_removed"] += 1
        else:
            log(f"  branch delete failed ({branch}): {deleted.stderr.strip()[:200]}")
            tally["failed"] += 1
    return lines, tally


def idle_minutes(repo: Path, lane: Lane) -> float:
    """Minutes since the lane's HEAD, index or reflog last changed."""
    res = git(lane.path, "rev-parse", "--absolute-git-dir")
    if res.returncode != 0 or not res.stdout.strip():
        return 0.0
    gitdir = Path(res.stdout.strip())
    times = [p.stat().st_mtime for p in (gitdir / "HEAD", gitdir / "index", gitdir / "logs" / "HEAD") if p.exists()]
    return (time.time() - max(times)) / 60 if times else float("inf")
