"""Leftovers a sweep can verify as safe: launcher and stale-unit locks, generated-file changes, and loose folders.

Status: Active; verifies and cleans configured safe leftover worktrees, stale locks, and empty/orphaned folders.

Implements: worktree-leftovers/remove-leftovers-the-sweep-can-verify-as-safe

Requirement text (generated):
    worktree-leftovers/remove-leftovers-the-sweep-can-verify-as-safe: `aes-worktree-cleanup` SHALL
        also clear five kinds of leftover, each switched by a key of `addons.worktree-cleanup` (all
        on by default; a switch must be `true` or `false`, a list a list of non-empty text; anything
        else exits 2): 1. A lock whose reason is listed in `launcher_lock_reasons` (default `ui-open
        launcher`) is a launcher lock: the tool that made it recreates the lane on demand. With
        `launcher_locks` on, the sweep SHALL treat it as unlocked only when the lane has no
        uncommitted changes (generated-file changes aside), its commit is on a remote-tracking
        branch and no process uses it; otherwise it keeps the lane and says which of these failed.
        2. A lock whose reason is `systemd unit <name> runs from here` is stale when no
        `<name>.service` or `<name>.timer` (or bare `<name>`) file exists in the systemd user unit
        folders. With `stale_unit_locks` on the sweep SHALL treat a stale lock as unlocked; a lock
        naming an existing unit keeps the lane. 3. With `empty_folders` on, an entry of a
        `worktrees` or `.worktrees` folder (directly under a swept repository or under `--root`;
        hidden entries and symlinks excluded) whose tree holds no file and no folder changed within
        the idle wait SHALL be removed with `rmdir`, folder by folder; a tree with any file stays.
        4. With `standalone_clones` on, such an entry holding a `.git` folder (a full clone, not a
        worktree) SHALL be removed when its status is clean, no process uses it, it has
        remote-tracking branches, no stash, no non-cache ignored files of 1 MiB or more and no
        unwritable folder. Before deciding which commits are on a remote it SHALL run `git fetch
        --prune origin` in the clone, so a remote-tracking ref whose branch was deleted on the
        remote does not count its commits as pushed; a failed fetch keeps the clone. When commits on
        no remote exist, a git bundle of them SHALL first be written to the log folder and verified;
        a failed bundle keeps the clone. The log names the restore command. 5. With
        `generated_files` non-empty (default `uv.lock`, `node_modules`, `__pycache__` and `.vite`
        paths), a lane whose only uncommitted changes are modified or deleted tracked files matching
        those patterns SHALL be judged as clean, and `--apply` SHALL restore those files from `HEAD`
        before removal. Any other change, an untracked file or an added file keeps the lane as
        uncommitted changes. With `broken_registrations` on, an entry of those folders whose `.git`
        file names a git folder that does not exist SHALL be moved to the hidden sibling
        `.<name>.broken-registration`, with the restore command logged; nothing in it is deleted. A
        stale or launcher lock is cleared only at removal (`git worktree unlock`), and locked again
        when the removal fails. Without `--apply` the sweep SHALL list each removable empty folder
        tree, removable clone (saying when a bundle would be written first) and movable broken
        registration by path, and SHALL write no bundle. The final summary line counts each kind.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import shutil
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from aes_addons.worktree_cleanup.worktree_gitlane import Lane, git
from aes_addons.worktree_cleanup.worktree_removal import ASIDE_SUFFIX, _unwritable_folder, ignored_keep_reason
from aes_addons.worktree_cleanup.worktree_settings import AddonSettings
from aes_addons.worktree_cleanup.worktree_usage import busy, unit_dirs

UNIT_LOCK = re.compile(r"systemd unit (\S+) runs from here")
BROKEN_SUFFIX = ".broken-registration"


def _changes(path: Path) -> list[tuple[str, str]] | None:
    """(two-letter status, path) for each change in a worktree, or None when git status fails."""
    out = git(path, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    if out.returncode != 0:
        return None
    return [(e[:2], e[3:]) for e in out.stdout.split("\0") if e]


def junk_only(lane: Lane, patterns: tuple[str, ...]) -> list[str]:
    """The changed paths when every change is a modified or deleted tracked file matching a generated-file pattern, else []."""
    found = _changes(lane.path)
    if not found or not patterns:
        return []
    ok = all(set(code) <= set(" MD") and any(fnmatch.fnmatch(name, p) for p in patterns) for code, name in found)
    return [name for _code, name in found] if ok else []


def discard_junk(lane: Lane, patterns: tuple[str, ...], log: Callable[[str], None]) -> None:
    """Restore generated files that are the lane's only changes to their committed state (git has the content)."""
    names = junk_only(lane, patterns)
    if names:
        restored = git(lane.path, "checkout", "HEAD", "--", *names)
        log(f"discard generated-file changes in {lane.path}: {', '.join(names[:10])}" + ("" if restored.returncode == 0 else f" failed: {restored.stderr.strip()[:200]}"))


def _unit_exists(name: str) -> bool:
    bare = name.removesuffix(".service").removesuffix(".timer")
    return any((folder / f"{bare}{ext}").exists() for folder in unit_dirs() for ext in (".service", ".timer", ""))


def lock_verdict(repo: Path, lane: Lane, ignore: set[int], policy: AddonSettings) -> str | None:
    """Why a locked lane stays locked, or None when its lock is stale or its owner can recreate the lane."""
    reason = lane.lock_reason
    kept = f"locked: {reason}" if reason else "locked"
    unit = UNIT_LOCK.fullmatch(reason)
    if unit and policy.stale_unit_locks:
        return None if not _unit_exists(unit.group(1)) else kept
    if policy.launcher_locks and reason in policy.launcher_lock_reasons:
        status = _changes(lane.path)
        on_remote = [r for r in git(repo, "for-each-ref", "--contains", lane.head, "--format=%(refname)", "refs/remotes/").stdout.split()
                     if not r.endswith("/HEAD")]
        if status is None or (status and not junk_only(lane, policy.generated_files)):
            return f"{kept} (launcher lock, but the lane has uncommitted changes)"
        if not on_remote:
            return f"{kept} (launcher lock, but its commit is on no remote)"
        pid = busy(lane.path, ignore)
        return f"{kept} (launcher lock, but process {pid} uses it)" if pid else None
    return kept


def _empty_tree(entry: Path, newer_than: float) -> list[Path] | None:
    """Every folder of entry, deepest first, when the tree holds no file and no folder changed after newer_than; else None."""
    folders: list[Path] = []
    for here, dirs, files in os.walk(entry):
        if files or any((Path(here) / d).is_symlink() for d in dirs) or Path(here).stat().st_mtime > newer_than:
            return None
        folders.append(Path(here))
    return folders[::-1]


def _clone_verdict(path: Path, ignore: set[int]) -> tuple[str | None, list[str]]:
    """(why a standalone clone must stay or None, the commits it holds that are on no remote).

    It first runs `git fetch --prune origin`: a remote-tracking ref left behind after its branch was deleted on the
    remote would otherwise count that branch's commits as pushed, and the clone would go without a bundle.
    """
    lane = Lane(path, "", None, False, False)
    changes = _changes(path)
    if changes is None or changes:
        return "uncommitted changes or unreadable status", []
    pid = busy(path, ignore)
    if pid:
        return f"process {pid} uses it", []
    if not git(path, "for-each-ref", "refs/remotes").stdout.strip():
        return "no remote branches", []
    if git(path, "stash", "list").stdout.strip():
        return "has stashes", []
    held = ignored_keep_reason(lane)
    stuck = _unwritable_folder(path)
    if held or stuck:
        return held or f"{stuck} cannot be written", []
    fetched = git(path, "fetch", "-q", "--prune", "origin", timeout=120, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if fetched.returncode != 0:
        return f"git fetch --prune origin failed, so its remote branches cannot be checked: {fetched.stderr.strip()[:120]}", []
    unpushed = git(path, "rev-list", "--branches", "--tags", "HEAD", "--not", "--remotes")
    if unpushed.returncode != 0:
        return "git rev-list failed", []
    return None, unpushed.stdout.split()


def _bundle_clone(path: Path, log_dir: Path, log: Callable[[str], None]) -> Path | None:
    """Write and verify a bundle of a clone's commits that are on no remote; None when either step fails."""
    stamp = time.strftime("%Y%m%d")
    bundle = log_dir / f"clone--{path.name}--{stamp}.bundle"
    if bundle.exists():
        digest = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:8]
        bundle = log_dir / f"clone--{path.name}--{stamp}--{digest}.bundle"
    made = git(path, "bundle", "create", "-q", str(bundle), "--branches", "--tags", "HEAD", "--not", "--remotes", timeout=600)
    if made.returncode != 0 or git(path, "bundle", "verify", "-q", str(bundle)).returncode != 0:
        return None
    log(f"  {path}: commits on no remote saved in {bundle}")
    return bundle


def _gitdir_missing(entry: Path) -> bool:
    """True when entry's .git file names a git folder that does not exist (the parent repository forgot the worktree)."""
    try:
        text = (entry / ".git").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    found = re.match(r"gitdir:\s*(.+)", text)
    if found is None:
        return False
    raw = Path(found.group(1).strip())
    return not (raw if raw.is_absolute() else (entry / raw)).exists()


def _tidy_clone(entry: Path, apply: bool, ignore: set[int], log_dir: Path, log: Callable[[str], None]) -> str:
    """Remove a verified standalone clone (or report it); return the tally key."""
    why, unpushed = _clone_verdict(entry, ignore)
    if why:
        log(f"keep standalone clone {entry}: {why}")
        return "clones_kept"
    if not apply:
        log(f"removable standalone clone {entry}" + (f" ({len(unpushed)} commits on no remote: bundle first)" if unpushed else ""))
        return "clones_removable"
    bundle = _bundle_clone(entry, log_dir, log) if unpushed else None
    if unpushed and bundle is None:
        log(f"keep standalone clone {entry}: has commits on no remote and the bundle could not be verified")
        return "clones_kept"
    aside = entry.with_name(f".{entry.name}{ASIDE_SUFFIX}")
    origin = git(entry, "remote", "get-url", "origin").stdout.strip()
    log(f"remove standalone clone {entry}; restore: git clone {origin or '<no origin>'} {entry}" + (f" and git fetch {bundle} for the unpushed commits" if bundle else ""))
    try:
        entry.rename(aside)
        if pid := busy(aside, ignore):
            aside.rename(entry)
            log(f"keep standalone clone {entry}: process {pid} started using it during removal")
            return "clones_kept"
        shutil.rmtree(aside)
    except OSError as exc:
        log(f"  removal stopped: {exc}; remains at {aside}")
        return "failed"
    return "clones_removed"


def _move_orphan(entry: Path, apply: bool, log: Callable[[str], None]) -> str:
    """Move a folder with a dead worktree record aside (nothing deleted); return the tally key."""
    if not apply:
        log(f"movable broken registration {entry}: its worktree record is gone")
        return "orphans_movable"
    aside = entry.with_name(f".{entry.name}{BROKEN_SUFFIX}")
    log(f"move aside {entry}: its worktree record is gone; restore: mv {aside} {entry}")
    try:
        entry.rename(aside)
    except OSError as exc:
        log(f"  move failed: {exc}")
        return "failed"
    return "orphans_moved"


def _tidy_entry(entry: Path, apply: bool, ignore: set[int], idle_min: float, policy: AddonSettings, log_dir: Path,
                log: Callable[[str], None]) -> str | None:
    """Handle one entry of a worktrees folder; return the tally key it earned, or None."""
    git_entry = entry / ".git"
    if git_entry.is_dir():
        return _tidy_clone(entry, apply, ignore, log_dir, log) if policy.standalone_clones else None
    if git_entry.is_file():
        return _move_orphan(entry, apply, log) if policy.broken_registrations and _gitdir_missing(entry) else None
    folders = _empty_tree(entry, time.time() - idle_min * 60) if policy.empty_folders else None
    if folders is None:
        return None
    if apply:
        for folder in folders:
            folder.rmdir()
        log(f"remove empty folder tree {entry} ({len(folders)} folders)")
    else:
        log(f"removable empty folder tree {entry} ({len(folders)} folders)")
    return "empty_removed" if apply else "empty_removable"


def tidy_folders(roots: list[Path], apply: bool, ignore: set[int], idle_min: float, policy: AddonSettings, log_dir: Path,
                 log: Callable[[str], None]) -> Counter:
    """Tidy every `worktrees` and `.worktrees` folder directly under roots: empty trees, standalone clones, broken registrations."""
    tally: Counter = Counter()
    for root in roots:
        for name in ("worktrees", ".worktrees"):
            folder = root / name
            if not folder.is_dir() or folder.is_symlink():
                continue
            for entry in sorted(folder.iterdir()):
                if entry.name.startswith(".") or entry.is_symlink() or not entry.is_dir():
                    continue
                try:
                    key = _tidy_entry(entry, apply, ignore, idle_min, policy, log_dir, log)
                except OSError as exc:
                    log(f"keep {entry}: {exc}")
                    key = "failed"
                if key:
                    tally[key] += 1
    return tally
