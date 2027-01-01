"""Shared git subprocess helpers: one function per return shape, and the default-branch lookup ship and the checks use."""

from __future__ import annotations

import hashlib, io, os, shutil, subprocess, tarfile, tempfile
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


def _common_git_dir(repo: Path) -> Path | None:
    if (gdir := _git_dir(repo)) is None: return None
    if (cd := gdir / "commondir").is_file() and (rel := cd.read_text(encoding="utf-8", errors="replace").strip()):
        return (gdir / rel).resolve()
    return gdir


def default_branch(repo: Path) -> str:
    """Return origin's verified default branch (`origin/HEAD`, `origin/main`, or `origin/master`), defaulting to `origin/main`."""
    if cdir := _common_git_dir(repo):
        remotes = cdir / "refs" / "remotes"
        head_f = remotes / "origin" / "HEAD"
        raw = head_f.read_text(encoding="utf-8", errors="replace").strip() if head_f.is_file() else ""
        named = raw.removeprefix("ref: refs/remotes/") if raw.startswith("ref: refs/remotes/") else ""
        for ref in dict.fromkeys(r for r in (named, "origin/main", "origin/master") if r):
            if (remotes / ref).is_file(): return ref
    named = git_or_empty(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    for ref in dict.fromkeys(r for r in (named, "origin/main", "origin/master") if r):
        if git_bytes_or_none(repo, "rev-parse", "-q", "--verify", ref) is not None: return ref
    return named or "origin/main"


def default_merge_base(repo: Path, head: str) -> str | None:
    """Return the merge base of `head` with the first existing of origin/HEAD, origin/main, origin/master, or None."""
    for ref in dict.fromkeys((default_branch(repo), "origin/main", "origin/master")):
        if git_bytes_or_none(repo, "rev-parse", "-q", "--verify", ref) is not None and (base := git_bytes_or_none(repo, "merge-base", ref, head)):
            return base.decode().strip()
    return None


def base_exists(root: Path, base: str) -> bool:
    """True when `base` names a commit in the repository at `root`."""
    return subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"], capture_output=True).returncode == 0


def compare_with(root: Path, base: str) -> str | None:
    """Return merge-base of `base` and HEAD (`base` if disjoint history, None if `base` is missing)."""
    if not base_exists(root, base): return None
    return git_or_empty(root, "merge-base", base, "HEAD") or base


def extract(root: Path, base: str, dest: Path, paths: list[str]) -> None:
    """Unpack `paths` at revision `base` into `dest`, skipping any paths absent at `base`."""
    if not paths: return
    listed = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "-z", "--name-only", "--full-tree", base, "--", *paths], check=True, capture_output=True).stdout.decode().split("\0")
    present = [p for p in paths if any(f == p or f.startswith(p.rstrip("/") + "/") for f in listed)]
    if not present: return
    archive = subprocess.run(["git", "-C", str(root), "archive", base, "--", *present], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")


def _git_dir(repo: Path) -> Path | None:
    dot_git = repo / ".git"
    if dot_git.is_dir(): return dot_git
    if dot_git.is_file() and (line := dot_git.read_text(encoding="utf-8", errors="replace").strip()).startswith("gitdir:"):
        p = Path(line.removeprefix("gitdir:").strip())
        return p if p.is_absolute() else (repo / p).resolve()
    return None


_V2_FIELD = {"1 ": 8, "2 ": 9, "u ": 10}


def tested_tree(root: Path) -> str:
    """Compute the git tree hash for `root`'s working tree using a scratch index, or '' on failure."""
    index = git_or_empty(root, "rev-parse", "--path-format=absolute", "--git-path", "index")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "index"
        if index and Path(index).exists(): shutil.copyfile(index, scratch)
        env = {**os.environ, "GIT_INDEX_FILE": str(scratch)}
        for args in (["add", "-A"], ["write-tree"]):
            done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            if done.returncode: return ""
        return done.stdout.strip()


def worktree_stamp(repo: Path) -> tuple[Path, str] | None:
    """Return `(stamp_file, digest)` for `repo`'s HEAD + dirty/untracked file stats, or None outside git."""
    gdir = _git_dir(repo)
    status = git_read(repo, "status", "--porcelain=v2", "--branch", "-uall", "-z") if gdir else None
    if gdir is None or status is None:
        return None
    h, it = hashlib.sha256(), iter(status.split("\0"))
    for rec in it:
        if not rec:
            continue
        h.update(rec.encode("utf-8", errors="replace") + b"\0")
        if rec.startswith("2 "):
            h.update(next(it, "").encode("utf-8", errors="replace") + b"\0")
        rel = rec[2:] if rec.startswith("? ") else (rec.split(" ", n)[n] if (n := _V2_FIELD.get(rec[:2])) and len(rec.split(" ", n)) > n else None)
        if rel:
            try:
                st = (repo / rel).lstat()
                h.update(f"{st.st_mtime_ns}:{st.st_size}\n".encode())
            except OSError:
                h.update(b"missing\n")
    return gdir / "lockstep-refresh.stamp", h.hexdigest()


def review_base_ref(root: Path) -> str | None:
    """Return merge base against origin default branch, or local `main`/`master` when on a feature branch."""
    if base := default_merge_base(root, "HEAD"):
        return base
    branch = (git_read(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    for ref in ("main", "master"):
        if branch and branch != ref and (mb := git_read(root, "merge-base", ref, "HEAD")):
            return mb.strip()
    return None


def branch_changed_files(root: Path, merge_base: str | None) -> list[str]:
    """Return sorted repository-relative paths changed since `merge_base` plus non-ignored untracked files."""
    if not merge_base:
        return []
    tracked = (git_read(root, "diff", "--name-only", merge_base) or "").splitlines()
    untracked = (git_read(root, "ls-files", "--others", "--exclude-standard") or "").splitlines()
    return sorted({p.strip().replace("\\", "/") for p in (*tracked, *untracked) if p.strip()})


def active_plan_paths(root: Path, changed: list[str], plan_file: str) -> list[str]:
    """Return active changed OpenSpec proposal(s), else the branch-modified task plan file."""
    proposals = [
        p for p in changed
        if p.startswith("openspec/changes/") and not p.startswith("openspec/changes/archive/")
        and p.endswith("/proposal.md") and (root / p).is_file()
    ]
    if proposals:
        return proposals
    if plan_file in changed and (root / plan_file).is_file():
        return [plan_file]
    return []
