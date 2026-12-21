"""Remove finished git worktrees (lanes), rescue abandoned uncommitted work, and report the rest.

Implements: worktree-cleanup/remove-finished-lanes-and-report-the-rest, worktree-cleanup/keep-lanes-git-will-not-remove-without-force,
    worktree-cleanup/keep-lanes-that-a-systemd-user-unit-runs-from, worktree-cleanup/keep-locked-worktrees
Implements: worktree-cleanup/archive-then-remove-idle-unmerged-lanes, worktree-cleanup/count-kept-lanes-per-repository,
    worktree-cleanup/switch-and-tune-the-add-on-from-the-aes-settings-file, worktree-cleanup/sweep-a-repository-reached-through-a-symlink-once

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
    worktree-cleanup/keep-lanes-git-will-not-remove-without-force: The sweep SHALL keep a lane whose
        worktree contains a `.gitmodules` file and report it with the reason that git moves and
        removes such a worktree only with --force, instead of attempting the removal and counting a
        failure.
    worktree-cleanup/keep-lanes-that-a-systemd-user-unit-runs-from: `aes-worktree-cleanup` SHALL
        keep a lane, and report it with the unit's name, when any systemd user unit names a path
        inside it in a unit file or a drop-in (`<unit>.service.d/*.conf`), on any line (for example
        `WorkingDirectory`, `ExecStart` or `Environment`), whether or not a process is running from
        it. It SHALL read every folder systemd loads user units from: `~/.config/systemd/user`, the
        transient folder `$XDG_RUNTIME_DIR/systemd/transient` (`/run/user/<uid>` when the variable
        is unset), the runtime `$XDG_RUNTIME_DIR/systemd/user`, `~/.local/share/systemd/user` and
        `/etc/systemd/user`. A timer's job is no process until the timer fires, and `systemd-run
        --user --on-calendar` writes its unit only to the transient folder, so reading
        `~/.config/systemd/user` alone lets the sweep remove a lane that a scheduled run will start
        from.
    worktree-cleanup/keep-locked-worktrees: `aes-worktree-cleanup` SHALL keep a worktree that git
        reports as locked (`git worktree lock`), whatever else is true of it (the exceptions are in
        "Remove leftovers the sweep can verify as safe"), and SHALL report it as locked, with the
        lock's reason when one was given. A lock is how a tool marks a worktree that is not a lane,
        such as a pinned checkout another project's Python environment imports from: with no process
        running, such a worktree passes every other check and looks like a finished lane.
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
    worktree-cleanup/count-kept-lanes-per-repository: After the kept lanes, `aes-worktree-cleanup`
        SHALL print, and append to the day's log and `last-report.txt`, one line `lanes kept per
        repository:` naming each repository that keeps at least one lane with its count, largest
        first, and marking each count over 8 `(more than 8)`, so a repository where lanes pile up is
        visible in every run.
    worktree-cleanup/switch-and-tune-the-add-on-from-the-aes-settings-file: `aes-worktree-cleanup`
        SHALL read its settings from the `addons.worktree-cleanup` mapping of the YAML file named by
        the `settings:` key of the AES machine config (`$AES_CONFIG`, default
        `~/.config/aes/config.yaml`; `~` expanded). The keys are `on` (default true; a YAML 1.1
        reader turns a bare `on:` key into the boolean true, and that key SHALL be read as `on`),
        `idle_minutes` (default 30), `rescue_after_hours` (default 72), `cache_folders` (extra
        folder names counted as regenerable caches, default none) and `review_issue_repo`
        (`<owner>/<name>` of the repository that gets the review issue, default none), and the
        leftover switches of "Remove leftovers the sweep can verify as safe". A missing machine
        config, a config with no `settings:` key, a missing settings file, or a settings file with
        no `addons.worktree-cleanup` mapping SHALL give the defaults, so a machine with no AES
        configuration sweeps as described here. A settings file that is not valid YAML, or a key
        with a value of the wrong type, SHALL make the command print the file and key and exit 2
        without changing anything. With `on: false` the command SHALL print one line saying the
        add-on is off and exit 0, reading no repository and changing nothing. Command-line flags and
        the `LANE_SWEEP_*` environment variables SHALL override the file. The settings SHALL be read
        when the command runs, never at import.
    worktree-cleanup/sweep-a-repository-reached-through-a-symlink-once: Before sweeping,
        `aes-worktree-cleanup` SHALL resolve each repository it finds under `--root` to its git
        common folder and keep only the first, by sorted path, of those that share one, so a
        repository with a second name made by a symlink is swept once, counted once and never swept
        by two workers at the same time.
"""

from __future__ import annotations

import argparse
import os
import re
import threading
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from lockstep.plumbing.os_lock import try_lock_exclusive

from aes_addons.worktree_cleanup.gitlane import (
    Lane,
    content_on,
    default_branch,
    git,
    idle_minutes,
    lanes,
    merged_pr_at,
    sweep_merged_branches,
)
from aes_addons.worktree_cleanup.leftovers import discard_junk, junk_only, lock_verdict, tidy_folders
from aes_addons.worktree_cleanup.primary import fast_forward_primary
from aes_addons.worktree_cleanup.removal import (
    ASIDE_SUFFIX,
    archive_and_remove,
    ignored_keep_reason,
    remove,
)
from aes_addons.worktree_cleanup.rescue import (
    NOT_PRIVATE,
    Rescue,
    dirty_idle_minutes,
    may_rescue_to,
    operation_in_progress,
    rescue_lane,
)
from aes_addons.worktree_cleanup.review import post_review
from aes_addons.worktree_cleanup.settings import (
    AddonSettings,
    SettingsError,
    addon_settings,
    default_log_dir,
)
from aes_addons.worktree_cleanup.usage import busy, own_ancestors, unit_uses

IDLE_MINUTES_NO_COMMITS = 24 * 60
MANY_LANES = 8
SUBMODULES = "contains submodules: git moves or removes it only with --force, which the sweep never uses; remove it by hand after checking"


@dataclass
class Handoff:
    """What the run gives the review issue: rescues (done or refused) and dirty lanes kept for a public origin."""

    rescues: list[Rescue] = field(default_factory=list)
    not_private: list[str] = field(default_factory=list)


def _stale_suffix(repo: Path, lane: Lane, limits: tuple[float, ...]) -> str:
    """Return ' (stale: Nh idle)' when a kept lane has sat idle past the archive limit, else ''."""
    archive_limit = limits[2] if len(limits) > 2 else 0
    if archive_limit <= 0:
        return ""
    idle = idle_minutes(repo, lane)
    return f" (stale: {idle / 60:.0f}h idle)" if idle >= archive_limit else ""


def _stale_summary(kept_lines: list[str]) -> str | None:
    """One summary line naming kept lanes that have been idle past the archive limit."""
    items: list[str] = []
    for line in kept_lines:
        m = re.search(r"^keep (\S+) \[[^\]]+\]: .*\(stale: (\d+h idle)\)", line)
        if m:
            p = Path(m.group(1))
            items.append(f"{p.parent.name}/{p.name} ({m.group(2)})")
    if not items:
        return None
    return f"stale kept lanes: {len(items)} (" + ", ".join(items[:5]) + (" ..." if len(items) > 5 else "") + ")"


def _judge_dirty(repo: Path, lane: Lane, ignore: set[int], limits: tuple[float, ...]) -> tuple[str | None, str]:
    """Keep reason and action for a lane with uncommitted changes; action "rescue" when it may be rescued."""
    if (lane.path / ".gitmodules").is_file():
        return SUBMODULES, ""
    doing = operation_in_progress(lane)
    if doing:
        return f"uncommitted changes; git operation in progress: {doing}", ""
    limit = limits[2] if len(limits) > 2 else 0
    if limit <= 0 or dirty_idle_minutes(repo, lane) < limit:
        return "uncommitted changes", ""
    pid = busy(lane.path, ignore)
    if pid:
        return f"uncommitted changes; in use by process {pid}", ""
    held = ignored_keep_reason(lane)
    if held:
        return f"uncommitted changes; {held}{_stale_suffix(repo, lane, limits)}", ""
    if lane.branch and git(repo, "rev-parse", f"refs/heads/{lane.branch}").stdout.strip() != lane.head:
        return "branch moved during the sweep", ""
    if not may_rescue_to(repo):
        return NOT_PRIVATE, "not-private"
    return None, "rescue"


def _judge_prechecks(repo: Path, lane: Lane, ignore: set[int], limits: tuple[float, ...], keep: frozenset[Path],
                     policy: AddonSettings) -> tuple[str | None, str]:
    if lane.path.resolve() in keep:
        return "kept by --keep-lane", ""
    if lane.locked:
        # Not a lane: a tool locked it so that nothing removes it (2026-11-13: process_tracing's pinned
        # llm_client checkout was removed while unlocked, and its tests could not import for three days).
        # A stale lock (its systemd unit is gone) or a launcher lock (the launcher recreates the lane) does not hold.
        held = lock_verdict(repo, lane, ignore, policy)
        if held:
            return held, ""
    unit = unit_uses(lane.path)
    if unit:
        return f"the systemd unit {unit} runs from it", ""
    if lane.path.name.endswith(ASIDE_SUFFIX):
        return "left by a lane-sweep removal that stopped partway; restore with the command in the day's log", ""
    status = git(lane.path, "status", "--porcelain", "--untracked-files=all")
    if status.returncode != 0:
        return f"git status failed: {status.stderr.strip()[:120]}", ""
    if status.stdout.strip() and not junk_only(lane, policy.generated_files):
        return _judge_dirty(repo, lane, ignore, limits)
    if (lane.path / ".gitmodules").is_file():
        return SUBMODULES, ""
    if lane.branch and git(repo, "rev-parse", f"refs/heads/{lane.branch}").stdout.strip() != lane.head:
        return "branch moved during the sweep", ""
    return None, ""


def _judge_unmerged(repo: Path, lane: Lane, base: str, ignore: set[int], limits: tuple[float, ...]) -> tuple[str | None, str]:
    archive_limit = limits[2] if len(limits) > 2 else 0
    if archive_limit <= 0:
        return f"work not on {base}", ""
    # The idle wait comes first here (it is cheap and keeps most unmerged lanes); --merged-lane never
    # shortens it, since nothing was merged.
    idle = idle_minutes(repo, lane)
    if idle < archive_limit:
        return f"work not on {base}; archived and removed after {archive_limit / 60:.0f} h idle ({idle / 60:.1f} h so far)", ""
    pid = busy(lane.path, ignore)
    if pid:
        return f"work not on {base}; in use by process {pid}", ""
    held = ignored_keep_reason(lane)
    if held:
        return f"work not on {base}; {held}{_stale_suffix(repo, lane, limits)}", ""
    return None, "archive"


def judge(repo: Path, lane: Lane, base: str, ignore: set[int], limits: tuple[float, ...], merged: set[Path],
          keep: frozenset[Path] = frozenset(), policy: AddonSettings = AddonSettings()) -> tuple[str | None, str]:
    """Return (why the lane must stay or None, action): action is "", "archive", "rescue" or "not-private".

    limits are (idle minutes, idle minutes with no commits, idle minutes before an unmerged lane is archived or a
    dirty one rescued; 0 or less never archives or rescues).
    """
    blocked, action = _judge_prechecks(repo, lane, ignore, limits, keep, policy)
    if blocked or action:
        return blocked, action
    if not content_on(repo, lane.head, base) and not merged_pr_at(repo, lane.branch, lane.head):
        return _judge_unmerged(repo, lane, base, ignore, limits)
    pid = busy(lane.path, ignore)
    if pid:
        return f"in use by process {pid}", ""
    # A branch made its own commits if its reflog has more than the "Created from" entry; merged
    # lanes look the same as brand-new ones by ancestry alone.
    reflog = git(repo, "reflog", "show", "--format=%H", f"refs/heads/{lane.branch}").stdout.split() if lane.branch else []
    has_commits = len(reflog) > 1 or git(repo, "merge-base", "--is-ancestor", lane.head, base).returncode != 0
    if lane.path.resolve() not in merged:
        limit = limits[0] if has_commits else limits[1]
        idle = idle_minutes(repo, lane)
        if idle < limit:
            return f"recently active ({idle:.0f} min idle, limit {limit:.0f})", ""
    # git worktree remove deletes ignored files too, without --force; a merged lane's data is lost the same way.
    held = ignored_keep_reason(lane)
    return (f"{held}{_stale_suffix(repo, lane, limits)}" if held else None), ""


def repos_under(root: Path) -> list[Path]:
    """Main checkouts directly under root (a .git directory, not a worktree's .git file), each once.

    A symlink to a repository resolves to the same folder, so the repository is swept by one worker only.
    """
    return sorted({p.resolve() for p in root.iterdir() if (p / ".git").is_dir()})


@dataclass
class Run:
    """One sweep's fixed inputs, shared by every repository's worker."""

    apply: bool
    fetch: bool
    ignore: set[int]
    limits: tuple[float, ...]
    merged: set[Path]
    log: Callable[[str], None]
    keep: frozenset[Path] = frozenset()
    policy: AddonSettings = field(default_factory=AddonSettings)
    log_dir: Path = field(default_factory=lambda: default_log_dir("lane-sweep"))
    handoff: Handoff = field(default_factory=Handoff)
    lock: threading.Lock = field(default_factory=threading.Lock)


def _rescue(run: Run, repo: Path, lane: Lane, base: str, label: str, lines: list[str], tally: Counter) -> None:
    found = rescue_lane(repo, lane, base, run.log, run.log_dir, run.ignore)
    with run.lock:
        run.handoff.rescues.append(found)
    if found.status == "rescued":
        tally["rescued"] += 1
        return
    tally["rescue_refused" if found.status == "refused" else "rescued_kept"] += 1
    tally["kept"] += 1
    tally[("kept_in", repo.name)] += 1
    lines.append(f"keep {label}: {found.reason}")


def _process_lane(run: Run, repo: Path, lane: Lane, base: str | None, lines: list[str], tally: Counter) -> None:
    reason, action = ("no remote default branch", "") if base is None else judge(repo, lane, base, run.ignore, run.limits, run.merged, run.keep, run.policy)
    label = f"{lane.path} [{lane.branch or 'detached'}]"
    if action == "not-private" and run.apply:
        with run.lock:
            run.handoff.not_private.append(str(lane.path))
    if run.apply and not reason:
        discard_junk(lane, run.policy.generated_files, run.log)  # no-op unless generated files are the lane's only changes
    if reason:
        tally["kept"] += 1
        tally[("kept_in", repo.name)] += 1
        lines.append(f"keep {label}: {reason}")
    elif not run.apply:
        tally[{"archive": "archivable", "rescue": "rescuable"}.get(action, "removable")] += 1
        lines.append({"archive": f"archivable {label}: work not on {base}, idle past the limit",
                      "rescue": f"rescuable {label}: uncommitted changes, idle past the limit"}.get(action, f"removable {label}"))
    elif action == "rescue" and base is not None:
        _rescue(run, repo, lane, base, label, lines, tally)
    elif action == "archive" and base is not None:
        if archive_and_remove(repo, lane, base, run.log, run.log_dir, run.ignore):
            tally["archived"] += 1
        else:
            tally["failed"] += 1
            tally[("kept_in", repo.name)] += 1
    elif remove(repo, lane, run.log, run.ignore):
        tally["removed"] += 1
    else:
        tally["failed"] += 1


def sweep_repo(run: Run, repo: Path) -> tuple[list[str], Counter]:
    """Judge every lane of one repository, removing, archiving or rescuing lanes when run.apply is set.

    The tally's key ("kept_in", repo name) counts the lanes kept in this repository.
    """
    lines: list[str] = []
    tally: Counter = Counter()
    found = lanes(repo)
    if run.apply and any(lane.prunable for lane in found):
        git(repo, "worktree", "prune")
    if run.fetch:
        git(repo, "fetch", "-q", "origin", timeout=60)
    base = default_branch(repo)
    for lane in found:
        if not lane.prunable:
            _process_lane(run, repo, lane, base, lines, tally)
    ff_lines, ff_tally = fast_forward_primary(repo, base, found, run.apply, run.ignore, run.log)
    br_lines, br_tally = sweep_merged_branches(repo, base, found, run.apply, run.log)
    return lines + ff_lines + br_lines, tally + ff_tally + br_tally


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="aes-worktree-cleanup", description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="remove, archive and rescue lanes (default: report only)")
    ap.add_argument("--repo", action="append", type=Path, help="repository to sweep (repeatable)")
    ap.add_argument("--root", type=Path, default=Path.home() / "code2", help="sweep every repository under this folder")
    ap.add_argument("--no-fetch", action="store_true", help="do not fetch the remote default branch first")
    ap.add_argument("--log-dir", type=Path, default=None, help="log folder (default: $LANE_SWEEP_LOG_DIR, else ~/code2/.lane-sweep-logs)")
    ap.add_argument("--idle-minutes", type=float, default=None, help="idle wait for a finished lane (default: idle_minutes setting, 30)")
    ap.add_argument("--idle-minutes-no-commits", type=float, default=IDLE_MINUTES_NO_COMMITS)
    ap.add_argument("--archive-after-hours", type=float, default=None,
                    help="archive an idle unmerged lane, or rescue an idle dirty one, after this many hours; 0 never "
                         "(default: $LANE_SWEEP_ARCHIVE_AFTER_HOURS, else the rescue_after_hours setting, 72)")
    ap.add_argument("--merged-lane", action="append", type=Path,
                    help="a lane whose pull request was just merged at its tip: skip only the idle wait (ship passes this)")
    ap.add_argument("--keep-lane", action="append", type=Path,
                    help="a lane never to remove in this run (ship --keep-lane passes its own lane)")
    return ap


def _archive_hours(flag: float | None, setting: float) -> float:
    if flag is not None:
        return flag
    try:
        return float(os.environ["LANE_SWEEP_ARCHIVE_AFTER_HOURS"])
    except (KeyError, ValueError):
        return setting


def _summary(counts: Counter, kept_lines: list[str]) -> list[str]:
    per_repo = sorted(((n, k[1]) for k, n in counts.items() if isinstance(k, tuple) and k[0] == "kept_in" and n), key=lambda p: (-p[0], p[1]))
    per_repo_line = "lanes kept per repository: " + (", ".join(
        f"{name} {n}" + (f" (more than {MANY_LANES})" if n > MANY_LANES else "") for n, name in per_repo) or "none")
    stale_line = _stale_summary(kept_lines)
    return [per_repo_line, *([stale_line] if stale_line else [])]


def main(argv: list[str] | None = None) -> int:
    """Sweep the given repositories; print counts and return 0 unless a removal, fast-forward or issue call failed."""
    args = _parser().parse_args(argv)
    try:
        settings = addon_settings()
    except SettingsError as exc:
        print(f"worktree-cleanup: {exc}; nothing changed")
        return 2
    if not settings.on:
        print("worktree-cleanup: switched off (addons.worktree-cleanup.on is false); nothing done")
        return 0
    log_dir = args.log_dir or Path(os.environ.get("LANE_SWEEP_LOG_DIR") or default_log_dir("lane-sweep"))
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / ".worktree-cleanup.lock").open("w") as held:
        try:
            try_lock_exclusive(held)
        except BlockingIOError:
            print("worktree-cleanup: another sweep is running; nothing done")
            return 0
        return _sweep(args, settings, _archive_hours(args.archive_after_hours, settings.rescue_after_hours), log_dir)


def _sweep(args: argparse.Namespace, policy: AddonSettings, archive_hours: float, log_dir: Path) -> int:
    idle, review_repo = policy.idle_minutes, policy.review_issue_repo
    log_file = log_dir / f"{time.strftime('%Y-%m-%d')}.log"
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    lock = threading.Lock()

    def log(line: str) -> None:
        """Print a line and append it, timestamped, to the day's log."""
        with lock:
            print(line)
            with log_file.open("a") as fh:
                fh.write(f"{stamp} {line}\n")

    repos = sorted({r.resolve() for r in args.repo}) if args.repo else repos_under(args.root)
    run = Run(args.apply, not args.no_fetch, own_ancestors(),
              (args.idle_minutes if args.idle_minutes is not None else idle, args.idle_minutes_no_commits, archive_hours * 60),
              {m.resolve() for m in args.merged_lane or []}, log, frozenset(k.resolve() for k in args.keep_lane or []), policy, log_dir)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda r: sweep_repo(run, r), repos))
    counts: Counter = Counter()
    kept_lines: list[str] = []
    folder_roots = repos if args.repo else [args.root.resolve(), *repos]
    counts.update(tidy_folders(folder_roots, run.apply, run.ignore, run.limits[0], policy, log_dir, log))
    for lines, tally in results:
        kept_lines += lines
        counts.update(tally)
    report_tail = _summary(counts, kept_lines)
    failed = counts["failed"]
    if run.handoff.rescues:
        if review_repo is None:
            report_tail.append("review issue: none configured (set addons.worktree-cleanup.review_issue_repo)")
        elif not post_review(review_repo, run.handoff.rescues, run.handoff.not_private, log):
            failed += 1
    for line in kept_lines:
        print(line)
    (log_dir / "last-report.txt").write_text("\n".join(kept_lines + report_tail) + "\n")
    code = 1 if failed else 0
    for line in report_tail:
        log(line)
    ff = ", ".join(f"{name} {counts[k]}" for k, name in (("fast_forwarded", "fast-forwarded"), ("fast_forwardable", "fast-forwardable"), ("ff_skipped", "skipped")))
    log(f"worktree-cleanup: repos {len(repos)}, removed {counts['removed']}, removable {counts['removable']}, "
        f"archived {counts['archived']}, archivable {counts['archivable']}, rescued {counts['rescued']}, "
        f"rescuable {counts['rescuable']}, rescue refused {counts['rescue_refused']}, rescued but kept {counts['rescued_kept']}, "
        f"kept {counts['kept']}, failed {failed}; primary checkouts: {ff}; "
        f"branches: removed {counts['branches_removed']}, removable {counts['branches_removable']}; "
        f"leftovers: empty folders removed {counts['empty_removed']}, removable {counts['empty_removable']}, "
        f"clones removed {counts['clones_removed']}, removable {counts['clones_removable']}, kept {counts['clones_kept']}, "
        f"broken registrations moved aside {counts['orphans_moved']}, movable {counts['orphans_movable']}; exit status {code}")
    return code
