"""Removing a lane without losing work: ignored-file checks, the move-aside removal, and archiving unmerged tips.

Implements: worktree-cleanup/remove-finished-lanes-and-report-the-rest, worktree-cleanup/archive-then-remove-idle-unmerged-lanes

Requirement text (generated):
    worktree-cleanup/remove-finished-lanes-and-report-the-rest: `aes-worktree-cleanup`
        (`src/aes_addons/worktree_cleanup/`) SHALL, for every linked worktree of each repository it
        is given (default: every repository directly under `--root`, default `~/code2`), remove the
        worktree and delete its local branch only when all hold: the tree has no uncommitted changes
        (ignored files do not count); its content is on the remote default branch, meaning the
        branch tip is an ancestor of it, or every file the branch changed has the same content
        there, or a merged pull request's head on GitHub is exactly the branch tip; no running
        process outside the sweep's own ancestors and session (the command that launched it) uses
        the worktree, meaning its working directory, a command-line argument, an open or mapped
        file, a code search path in its environment (`PYTHONPATH`, `VIRTUAL_ENV` and similar) or an
        absolute path in a `.pth` file of the Python environment it runs from is inside the
        worktree; and the worktree has been idle for at least the `idle_minutes` setting (default 30
        minutes), or 24 hours when the branch has no commits of its own; and its ignored files that
        are not regenerable caches total under 1 MiB (1048576 bytes), where a cache is anything
        under a folder named `.venv`, `venv`, `node_modules`, `__pycache__`, `.pytest_cache`,
        `.mypy_cache`, `.ruff_cache`, `.tox`, `dist`, `build`, `.cache`, `.next`, `target`,
        `.lockstep`, `.code2check`, `.work`, `mutants` (mutmut's output) or `.hypothesis`
        (Hypothesis's example database), or a name in the `cache_folders` setting, or an `.egg-info`
        folder, a `.tsbuildinfo` file (TypeScript's incremental build cache) or a file named
        `uv.lock`, at any depth, or a path the repository declares in
        `addons.worktree-cleanup.regenerable` (requirement "Count ignored files a repository
        declares regenerable as caches"); a size that cannot be read SHALL count as reaching the
        limit. A lane failing only this check SHALL be kept with the reason `holds ignored non-cache
        files: <up to 5 paths>`, because `git worktree remove` deletes ignored files even without
        `--force`; a removed lane's smaller ignored non-cache files SHALL be listed in the day's
        log. Every other lane SHALL be kept and listed with the reason, except an idle lane whose
        content is not on the remote default branch, which the requirement "Archive then remove idle
        unmerged lanes" governs, and a lane with uncommitted changes idle past the rescue limit,
        which the requirement "Rescue idle uncommitted work to a pushed branch" governs. Only one
        sweep SHALL run at a time on a machine: a run that finds another holding the lock file
        `.worktree-cleanup.lock` in the log folder SHALL print that another sweep is running and
        exit 0, changing nothing. Each removal SHALL append the branch name, its tip and the command
        that restores the branch to one log file per day. Removal SHALL first move the worktree
        aside with `git worktree move` to the hidden sibling `.<name>.lane-sweep-removing`, so the
        lane's own path disappears in one step, and SHALL then run `git worktree remove` without
        `--force`. When the move fails nothing is changed. When a process uses the moved tree, a
        folder in it cannot be written, or the removal fails while the moved tree's tracked files
        are intact, it SHALL be moved back. When the removal fails after deleting files, the remains
        SHALL stay at the hidden path, the branch SHALL be kept, and the log SHALL name the command
        that recreates the lane; a later sweep SHALL keep and list such a hidden path. A git command
        that times out SHALL count as a failed step and SHALL NOT stop the sweep. Without `--apply`
        it SHALL only report. Worktree records whose folder is gone SHALL be pruned. `ship` SHALL
        run the sweep for its repository right after the pull request reads back MERGED, passing its
        own lane as `--merged-lane` so that lane skips only the idle wait; a failed sweep SHALL NOT
        fail the ship.
    worktree-cleanup/archive-then-remove-idle-unmerged-lanes: `aes-worktree-cleanup` SHALL remove
        the worktree of a lane whose content is not on the remote default branch when it passes
        every other check of "Remove finished lanes and report the rest" (clean, ignored non-cache
        files under 1 MiB, not in use by a process or a systemd user unit, not locked, not passed as
        `--keep-lane`, no submodules) and has been idle for at least the archive limit: the
        `rescue_after_hours` add-on setting (default 72 hours), overridden by
        `$LANE_SWEEP_ARCHIVE_AFTER_HOURS` and then `--archive-after-hours`; 0 or less SHALL turn
        this off. `--merged-lane` SHALL NOT shorten this wait. Before any move it SHALL preserve the
        tip: when no remote-tracking branch holds the tip, it SHALL create the local ref
        `refs/archive/<YYYYMMDD>/<lane folder name>` at the tip with `git update-ref` refusing to
        overwrite (a name already taken by another commit gets `-<tip>` appended), write a `git
        bundle` of that ref and the lane's branch holding only the commits not on the remote default
        branch into the log folder, and run `git bundle verify` on it. A detached lane SHALL get the
        local ref even when a remote-tracking branch holds its tip. When creating the ref, the
        bundle or its verification fails, the lane SHALL be kept whole and the sweep SHALL exit 1.
        The ref SHALL be pushed to origin only when origin's GitHub owner is the `owner:` setting
        and GitHub, asked through that owner's gh wrapper, reports the repository private; a failed
        push SHALL be logged and SHALL NOT stop the removal. The removal SHALL then run as in
        "Remove finished lanes and report the rest", except that the local branch SHALL be kept. The
        day's log SHALL name the branch, the tip, the bundle and the command `git -C <repo> worktree
        add <path> <branch, or the archive ref when detached>` that restores the lane, and SHALL
        list the ignored files the removal deletes, other than rebuildable caches such as `.venv`.
        Without `--apply` the lane SHALL only be listed as archivable, with no ref and no bundle
        written.
"""

from __future__ import annotations

import fnmatch
import os
import re
import time
from collections.abc import Callable
from pathlib import Path

from aes_addons.worktree_cleanup.gitlane import Lane, default_branch, git, github_slug, repo_is_private
from aes_addons.worktree_cleanup.settings import extra_cache_folders, owner, regenerable_globs
from aes_addons.worktree_cleanup.usage import busy

REMOVE_TIMEOUT = 600
ASIDE_SUFFIX = ".lane-sweep-removing"


# Ignored folders and files that are regenerable caches: anything under one of these names (at any depth), or under
# a name ending in one of CACHE_SUFFIXES, neither keeps a lane nor is listed in the log.
# uv.lock reaches this check only when ignored: tracked files never appear as `!!` in `git status --ignored`. Everything else ignored (.claude/hook_log.jsonl, *.db, *-wal, *-shm, var/,
# results/, data/, openspec/changes/archive/, site/, all found in real lanes by the 2026-11-19 manual cleanup)
# is work a removal would destroy.
REBUILDABLE = frozenset({".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                         ".import_linter_cache", ".tox", "dist", "build", ".cache", ".next", "target", ".lockstep",
                         ".code2check", ".work", "mutants", ".hypothesis", "uv.lock"})
CACHE_SUFFIXES = (".egg-info", ".tsbuildinfo")
# A lane whose ignored non-cache files reach this many bytes in total is kept; below it they are logged and removed.
IGNORED_KEEP_BYTES = 1024 * 1024


def _declared(rel: str, globs: tuple[str, ...]) -> bool:
    """True when a lane-relative path, or a folder above it, matches a glob the repository declares regenerable."""
    parts = Path(rel.rstrip("/")).parts
    return any(fnmatch.fnmatch("/".join(parts[:i]), g) for i in range(1, len(parts) + 1) for g in globs)


def _cache_name(name: str, caches: frozenset[str]) -> bool:
    """True when one path component names a regenerable cache: a listed name or a CACHE_SUFFIXES ending."""
    return name in caches or name.endswith(CACHE_SUFFIXES)


def _is_cache(rel: str, names: frozenset[str] | None = None, globs: tuple[str, ...] = ()) -> bool:
    """True when a lane-relative path lies under a regenerable cache name (any component) or a cache suffix,
    or matches the repository's declared regenerable globs."""
    caches = REBUILDABLE if names is None else names
    return any(_cache_name(part, caches) for part in Path(rel.rstrip("/")).parts) or _declared(rel, globs)


def declared_regenerable(lane: Lane) -> tuple[str, ...]:
    """The repository's `addons.worktree-cleanup.regenerable` globs from lockstep.yaml on the remote default branch.

    Never the lane's own branch or working tree, so a branch cannot mark its own outputs as deletable.

    Implements: worktree-cleanup/count-ignored-files-a-repository-declares-regenerable-as-caches

    Requirement text (generated):
        worktree-cleanup/count-ignored-files-a-repository-declares-regenerable-as-caches:
            `aes-worktree-cleanup` SHALL read `addons.worktree-cleanup.regenerable`, a list of path
            globs relative to the repository root, from `lockstep.yaml` on the repository's remote
            default branch, and SHALL count an ignored path as a regenerable cache when the path, or
            any folder above it, matches one of the globs (Python `fnmatch`, where `*` also matches
            `/`). This applies to every check of ignored non-cache files ("Remove finished lanes and
            report the rest", archive, rescue and leftover clones) and to files inside an ignored
            folder that git reports as one entry; a folder holding only declared files is not
            listed. A declaration that exists only on a lane's own branch or working tree SHALL NOT
            count. A repository with no `lockstep.yaml` on that branch, no such key, a file that is
            not valid YAML, or a value that is not a list of non-empty text SHALL count nothing
            extra, so its lanes are kept as before, and the sweep SHALL go on. `lockstep.yaml` SHALL
            accept a top-level `addons:` mapping, and `lockstep check` SHALL report an
            `addons.worktree-cleanup.regenerable` that is not a list of non-empty text. A repository
            made from the template SHALL declare `docs/links.json`, `docs/status.md` and
            `generated/wiki/results.md`, which `lockstep check project` writes and the template's
            `.gitignore` ignores.
    """
    base = default_branch(lane.path)
    if base is None:
        return ()
    shown = git(lane.path, "show", f"{base}:lockstep.yaml")
    return regenerable_globs(shown.stdout if shown.returncode == 0 else None)


def _non_cache_bytes(path: Path, limit: int, names: frozenset[str] | None = None,
                     globs: tuple[str, ...] = (), root: Path | None = None) -> int:
    """Bytes of the non-cache files at path (a file or folder), stopping once limit is reached.

    Cache folders nested inside are skipped; symbolic links are not followed. A file whose size cannot be read
    counts as limit, so an unreadable tree keeps the lane rather than letting it go unmeasured.
    """
    caches = REBUILDABLE if names is None else names
    try:
        if not path.is_dir() or path.is_symlink():
            return path.lstat().st_size
    except OSError:
        return limit
    total = 0
    errors: list[OSError] = []  # a folder os.walk cannot list (another user's database volume) is not 0 bytes
    for folder, dirs, files in os.walk(path, followlinks=False, onerror=errors.append):
        if errors:
            return limit
        rel = os.path.relpath(folder, root) if globs and root is not None else ""
        dirs[:] = [d for d in dirs if not _cache_name(d, caches)
                   and not (rel and _declared(os.path.join(rel, d), globs))]
        for name in files:
            if _cache_name(name, caches) or (rel and _declared(os.path.join(rel, name), globs)):
                continue
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                return limit
            if total >= limit:
                return total
    return limit if errors else total


def ignored_entries(lane: Lane, limit: int = IGNORED_KEEP_BYTES) -> tuple[list[str], int]:
    """(ignored non-cache paths a removal deletes, their total bytes, counted only up to limit).

    -z keeps paths with spaces or non-ASCII characters unquoted, so each one can be measured. A folder holding
    only caches is not listed. A failed `git status` returns ["(git status --ignored failed)"] at limit bytes.
    """
    caches = REBUILDABLE | extra_cache_folders()
    globs = declared_regenerable(lane)
    out = git(lane.path, "status", "--porcelain", "-z", "--ignored")
    if out.returncode != 0:
        return ["(git status --ignored failed)"], limit
    # git leaves out a folder it cannot open and only warns (exit 0); what it holds cannot be measured, so it counts
    # as reaching the limit (another user's database volume would make the removal stop partway).
    found = [p for p in re.findall(r"could not open directory '([^']+)'", out.stderr) if not _is_cache(p, caches, globs)]
    total = limit if found else 0
    for entry in out.stdout.split("\0"):
        if not entry.startswith("!! ") or _is_cache(entry[3:], caches, globs):
            continue
        size = _non_cache_bytes(lane.path / entry[3:], max(limit - total, 1), caches, globs, lane.path)
        if size or not entry.endswith("/"):
            found.append(entry[3:])
            total = min(total + size, limit)
    return found, total


def ignored_keep_reason(lane: Lane) -> str | None:
    """Why a lane must stay because removing it deletes ignored files that are not caches, or None.

    Implements: worktree-cleanup/remove-finished-lanes-and-report-the-rest

    Requirement text (generated):
        worktree-cleanup/remove-finished-lanes-and-report-the-rest: `aes-worktree-cleanup`
            (`src/aes_addons/worktree_cleanup/`) SHALL, for every linked worktree of each repository
            it is given (default: every repository directly under `--root`, default `~/code2`),
            remove the worktree and delete its local branch only when all hold: the tree has no
            uncommitted changes (ignored files do not count); its content is on the remote default
            branch, meaning the branch tip is an ancestor of it, or every file the branch changed
            has the same content there, or a merged pull request's head on GitHub is exactly the
            branch tip; no running process outside the sweep's own ancestors and session (the
            command that launched it) uses the worktree, meaning its working directory, a
            command-line argument, an open or mapped file, a code search path in its environment
            (`PYTHONPATH`, `VIRTUAL_ENV` and similar) or an absolute path in a `.pth` file of the
            Python environment it runs from is inside the worktree; and the worktree has been idle
            for at least the `idle_minutes` setting (default 30 minutes), or 24 hours when the
            branch has no commits of its own; and its ignored files that are not regenerable caches
            total under 1 MiB (1048576 bytes), where a cache is anything under a folder named
            `.venv`, `venv`, `node_modules`, `__pycache__`, `.pytest_cache`, `.mypy_cache`,
            `.ruff_cache`, `.tox`, `dist`, `build`, `.cache`, `.next`, `target`, `.lockstep`,
            `.code2check`, `.work`, `mutants` (mutmut's output) or `.hypothesis` (Hypothesis's
            example database), or a name in the `cache_folders` setting, or an `.egg-info` folder, a
            `.tsbuildinfo` file (TypeScript's incremental build cache) or a file named `uv.lock`, at
            any depth, or a path the repository declares in `addons.worktree-cleanup.regenerable`
            (requirement "Count ignored files a repository declares regenerable as caches"); a size
            that cannot be read SHALL count as reaching the limit. A lane failing only this check
            SHALL be kept with the reason `holds ignored non-cache files: <up to 5 paths>`, because
            `git worktree remove` deletes ignored files even without `--force`; a removed lane's
            smaller ignored non-cache files SHALL be listed in the day's log. Every other lane SHALL
            be kept and listed with the reason, except an idle lane whose content is not on the
            remote default branch, which the requirement "Archive then remove idle unmerged lanes"
            governs, and a lane with uncommitted changes idle past the rescue limit, which the
            requirement "Rescue idle uncommitted work to a pushed branch" governs. Only one sweep
            SHALL run at a time on a machine: a run that finds another holding the lock file
            `.worktree-cleanup.lock` in the log folder SHALL print that another sweep is running and
            exit 0, changing nothing. Each removal SHALL append the branch name, its tip and the
            command that restores the branch to one log file per day. Removal SHALL first move the
            worktree aside with `git worktree move` to the hidden sibling
            `.<name>.lane-sweep-removing`, so the lane's own path disappears in one step, and SHALL
            then run `git worktree remove` without `--force`. When the move fails nothing is
            changed. When a process uses the moved tree, a folder in it cannot be written, or the
            removal fails while the moved tree's tracked files are intact, it SHALL be moved back.
            When the removal fails after deleting files, the remains SHALL stay at the hidden path,
            the branch SHALL be kept, and the log SHALL name the command that recreates the lane; a
            later sweep SHALL keep and list such a hidden path. A git command that times out SHALL
            count as a failed step and SHALL NOT stop the sweep. Without `--apply` it SHALL only
            report. Worktree records whose folder is gone SHALL be pruned. `ship` SHALL run the
            sweep for its repository right after the pull request reads back MERGED, passing its own
            lane as `--merged-lane` so that lane skips only the idle wait; a failed sweep SHALL NOT
            fail the ship.
    """
    found, total = ignored_entries(lane)
    if total < IGNORED_KEEP_BYTES:
        return None
    return "holds ignored non-cache files: " + ", ".join(found[:5]) + (" ..." if len(found) > 5 else "")


def _unwritable_folder(path: Path) -> Path | None:
    """A folder inside path whose entries this user cannot delete, or None."""
    for folder, _dirs, _files in os.walk(path):
        if not os.access(folder, os.W_OK | os.X_OK):
            return Path(folder)
    return None


def _log_remove_start(repo: Path, lane: Lane, log) -> None:
    restore = f"git -C {repo} branch {lane.branch} {lane.head}" if lane.branch else f"git -C {repo} worktree add {lane.path} {lane.head}"
    log(f"remove {lane.path} branch={lane.branch} tip={lane.head} restore: {restore}")
    extra, _size = ignored_entries(lane)
    if extra:
        log(f"  ignored files the removal deletes (not in git, not rebuildable caches, under 1 MiB): {', '.join(extra[:20])}"
            + (" ..." if len(extra) > 20 else ""))


def _remove(repo: Path, lane: Lane, log: Callable[[str], None], ignore: set[int] | None = None, keep_branch: bool = False) -> bool:
    """Remove the lane's worktree and branch, never leaving a half-deleted tree at the lane's path.

    Logs the restore command first, moves the lane aside with `git worktree move` (one rename), checks
    again that no process uses it, then runs `git worktree remove` without --force. A failure with the
    tracked files intact moves the lane back; a failure after deleting files leaves the remains at the
    hidden path, keeps the branch and logs the command that recreates the lane. With keep_branch (an
    archived unmerged lane) only the worktree goes; the caller has logged its restore command.
    """
    if not keep_branch:
        _log_remove_start(repo, lane, log)
    aside = lane.path.with_name(f".{lane.path.name}{ASIDE_SUFFIX}")
    moved = git(repo, "worktree", "move", str(lane.path), str(aside))
    if moved.returncode != 0:
        log(f"  worktree move aside failed, nothing changed: {moved.stderr.strip()[:200]}")
        return False

    def put_back(why: str) -> bool:
        """Move the lane back to its own path, log why the removal stopped, and report failure."""
        back = git(repo, "worktree", "move", str(aside), str(lane.path))
        log(f"  {why}; " + ("moved back, nothing changed" if back.returncode == 0 else f"move back failed, the lane is at {aside}: {back.stderr.strip()[:200]}"))
        return False

    pid = busy(aside, ignore or set())
    if pid:
        return put_back(f"process {pid} started using it")
    stuck = _unwritable_folder(aside)
    if stuck:
        return put_back(f"{stuck} cannot be written, so removal would stop partway")
    gone = git(repo, "worktree", "remove", str(aside), timeout=REMOVE_TIMEOUT)
    if gone.returncode != 0:
        why = f"worktree remove failed: {gone.stderr.strip()[:200]}"
        intact = git(aside, "status", "--porcelain", "--untracked-files=no") if aside.exists() else None
        if intact is not None and intact.returncode == 0 and not intact.stdout.strip():
            return put_back(why)
        recreate = f"git -C {repo} worktree add {lane.path} {lane.branch or lane.head}"
        log(f"  {why}; it stopped partway, the remains are at {aside}, the branch is kept; recreate the lane: {recreate}")
        return False
    if lane.branch and not keep_branch:
        # update-ref with the old value deletes only if the branch still points at the checked tip.
        deleted = git(repo, "update-ref", "-d", f"refs/heads/{lane.branch}", lane.head)
        if deleted.returncode != 0:
            log(f"  branch delete failed: {deleted.stderr.strip()[:200]}")
            return False
    return True


def remove(repo: Path, lane: Lane, log: Callable[[str], None], ignore: set[int] | None = None, keep_branch: bool = False) -> bool:
    """Remove a lane as `_remove` does; a lane whose lock the sweep judged stale is unlocked first and locked again on failure."""
    if lane.locked:
        git(repo, "worktree", "unlock", str(lane.path))
    done = _remove(repo, lane, log, ignore, keep_branch)
    if lane.locked and not done and lane.path.exists():
        git(repo, "worktree", "lock", "--reason", lane.lock_reason, str(lane.path))
    return done


def push_archive_ref(repo: Path, ref: str, log: Callable[[str], None]) -> None:
    """Push ref to origin when origin's owner is the `owner:` setting and the repository is private.

    The tip was never pushed (no remote branch holds it), so pushing it to a public repository would publish
    work nobody chose to publish; another owner's remote is not this person's to write to. A failed push is
    logged and does not stop the removal: the verified bundle and the kept local refs preserve the tip.
    """
    slug = github_slug(repo)
    person = owner()
    if not slug or not person or slug.split("/", 1)[0] != person:
        log(f"  not pushed: origin {slug or 'is not on GitHub'} is not owned by the configured owner")
        return
    if not repo_is_private(repo, slug):
        log(f"  not pushed: {slug} is not reported private, and this tip was never pushed")
        return
    pushed = git(repo, "push", "-q", "origin", f"{ref}:{ref}", timeout=120,
                 env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    log(f"  pushed {ref} to {slug}" if pushed.returncode == 0 else f"  push of {ref} failed (bundle and local refs keep the tip): {pushed.stderr.strip()[:200]}")


def _ensure_archive_ref(repo: Path, lane: Lane, ref: str, log) -> str | None:
    """Create a local archive ref pointing at `lane.head` if needed; return ref name or None on failure."""
    have = git(repo, "rev-parse", "-q", "--verify", ref).stdout.strip()
    if have and have != lane.head:  # two lanes with one folder name on one day
        ref = f"{ref}-{lane.head[:12]}"
        have = git(repo, "rev-parse", "-q", "--verify", ref).stdout.strip()
    if have != lane.head:
        # The zero old value makes update-ref refuse to overwrite a ref that appeared meanwhile.
        made = git(repo, "update-ref", ref, lane.head, "0" * 40)
        if made.returncode != 0:
            log(f"archive {lane.path}: could not create {ref}, lane kept: {made.stderr.strip()[:200]}")
            return None
    return ref


def _write_archive_bundle(repo: Path, lane: Lane, base: str, ref: str, day: str, log_dir: Path, log) -> Path | None:
    """Create and verify an offline git bundle for an unpushed archive ref, and push when allowed."""
    refs = [ref] + ([f"refs/heads/{lane.branch}"] if lane.branch else [])
    bundle = log_dir / f"{repo.name}--{lane.path.name}--{day}-{lane.head[:12]}.bundle"
    made = git(repo, "bundle", "create", "-q", str(bundle), *refs, f"^{base}", timeout=REMOVE_TIMEOUT)
    if made.returncode != 0:
        log(f"archive {lane.path}: bundle create failed, lane kept (ref {ref} stays): {made.stderr.strip()[:200]}")
        return None
    checked = git(repo, "bundle", "verify", "-q", str(bundle), timeout=REMOVE_TIMEOUT)
    if checked.returncode != 0:
        log(f"archive {lane.path}: bundle verify failed, lane kept (ref {ref} and {bundle} stay): {checked.stderr.strip()[:200]}")
        return None
    log(f"archive {lane.path}: created {ref} at {lane.head}, bundle {bundle} verified; offline restore: "
        f"git -C {repo} fetch {bundle} {ref}:{ref}")
    push_archive_ref(repo, ref, log)
    return bundle


def archive_and_remove(repo: Path, lane: Lane, base: str, log: Callable[[str], None], log_dir: Path, ignore: set[int] | None = None) -> bool:
    """Preserve an idle unmerged lane's tip, then remove only its worktree; the local branch stays.

    Unless a remote branch already holds the tip: create refs/archive/<YYYYMMDD>/<lane> at it, write a bundle of
    that ref (and the branch) holding only the commits not on base, verify it, and push the ref when allowed.
    Any failure before the removal leaves the lane as it was and reports failure.
    """
    day = time.strftime("%Y%m%d")
    held = [r for r in git(repo, "for-each-ref", "--contains", lane.head, "--format=%(refname)", "refs/remotes/").stdout.split()
            if not r.endswith("/HEAD")]
    target = lane.branch or lane.head
    bundle: Path | None = None
    ref = f"refs/archive/{day}/{lane.path.name}"
    if held and lane.branch:
        log(f"archive {lane.path}: tip {lane.head} is already on {held[0].removeprefix('refs/remotes/')}; no archive ref needed")
    else:
        # A detached lane always gets the local ref: a remote-tracking ref can be stale (the sweep fetches
        # without --prune), and without a ref the tip would be reachable only from the reflog.
        created = _ensure_archive_ref(repo, lane, ref, log)
        if created is None:
            return False
        ref = created
        target = lane.branch or ref
    if held:
        if not lane.branch:
            log(f"archive {lane.path}: tip {lane.head} is already on {held[0].removeprefix('refs/remotes/')}; local ref {ref} created")
    else:
        bundle = _write_archive_bundle(repo, lane, base, ref, day, log_dir, log)
        if bundle is None:
            return False
    extra, _size = ignored_entries(lane)
    if extra:
        log(f"  ignored files the removal deletes (not in git, not rebuildable caches): {', '.join(extra[:20])}" + (" ..." if len(extra) > 20 else ""))
    log(f"archive-remove {lane.path} branch={lane.branch} tip={lane.head} bundle={bundle or 'none (tip on a remote branch)'} "
        f"branch kept; restore: git -C {repo} worktree add {lane.path} {target}")
    return remove(repo, lane, log, ignore, keep_branch=True)
