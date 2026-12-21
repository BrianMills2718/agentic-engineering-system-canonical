"""Detect live processes and systemd user units referencing a git worktree (lane).

Implements: worktree-cleanup/keep-lanes-that-a-systemd-user-unit-runs-from, worktree-cleanup/remove-finished-lanes-and-report-the-rest

Requirement text (generated):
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
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# Environment variables whose folders a process loads code from; a lane named in one is in use even when
# the process holds none of its files open (Python reads a .py file and closes it).
CODE_PATH_VARS = ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE", "UV_PROJECT",
                  "UV_PROJECT_ENVIRONMENT", "NODE_PATH", "PERL5LIB", "RUBYLIB", "CLASSPATH", "LD_LIBRARY_PATH")


def own_ancestors() -> set[int]:
    """Process ids of this process and every parent up to init."""
    pids, pid = set(), os.getpid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        try:
            stat = Path(f"/proc/{pid}/stat").read_text()
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return pids


def _pth_paths(venv: Path, cache: dict[Path, list[str]]) -> list[str]:
    """Absolute paths named in the .pth files of a virtual environment (editable installs), cached per sweep step."""
    if venv not in cache:
        found: list[str] = []
        for pth in venv.glob("lib/python*/site-packages/*.pth"):
            try:
                found += [line.strip() for line in pth.read_text(errors="replace").splitlines() if line.startswith("/")]
            except OSError:
                continue
        cache[venv] = found
    return cache[venv]


def _proc_args_and_env(entry: Path) -> tuple[list[str], list[str]]:
    """Return (cmdline args, absolute paths from argv and CODE_PATH_VARS) for a `/proc/<pid>` entry."""
    args: list[str] = []
    paths: list[str] = []
    try:
        args = (entry / "cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        pass
    for a in args:
        if a.startswith("/"):
            paths.append(a)
        elif a.startswith("-") and "=/" in a:  # --project=/path
            paths.append(a.split("=", 1)[1])
    try:
        for item in (entry / "environ").read_bytes().split(b"\0"):
            name, _, value = item.decode(errors="replace").partition("=")
            if name in CODE_PATH_VARS:
                paths += [v for v in value.split(os.pathsep) if v.startswith("/")]
    except OSError:
        pass
    return args, paths


def _proc_fds_and_maps(entry: Path) -> list[str]:
    """Return open file descriptor targets and memory-mapped file paths for a `/proc/<pid>` entry."""
    paths: list[str] = []
    try:
        for fd in (entry / "fd").iterdir():
            try:
                paths.append(os.readlink(fd))
            except OSError:
                continue
    except OSError:
        pass
    try:
        paths += [line.split(None, 5)[5] for line in (entry / "maps").read_text(errors="replace").splitlines()
                  if len(line.split(None, 5)) == 6]
    except OSError:
        pass
    return paths


def _proc_venv_pths(args: list[str], paths: list[str], pth_cache: dict[Path, list[str]]) -> list[str]:
    """Return editable-install `.pth` paths from any virtual environment referenced by `args` or `paths`."""
    venvs: set[Path] = set()
    if args and args[0].startswith("/"):
        venvs.add(Path(args[0]).parent.parent)
    for p in paths:
        if "/lib/python" in p:
            venvs.add(Path(p.split("/lib/python", 1)[0]))
        elif (Path(p) / "pyvenv.cfg").is_file():
            venvs.add(Path(p))
    found: list[str] = []
    for venv in venvs:
        if (venv / "pyvenv.cfg").is_file():
            found += _pth_paths(venv, pth_cache)
    return found


def _uses(entry: Path, pth_cache: dict[Path, list[str]] | None = None) -> list[str]:
    """Paths a process uses: working directory, arguments, open and mapped files, code search paths.

    The working directory alone misses a run started elsewhere that executes code from the lane, such as
    `<lane>/.venv/bin/python <lane>/script.py` (code2-workspace#65). Open and mapped files miss Python
    imports, which read a file and close it: the 2026-10-27 greer runs reached their lanes only through
    PYTHONPATH, or an editable install's .pth file, so those count too.
    """
    pth_cache = {} if pth_cache is None else pth_cache
    paths: list[str] = []
    try:
        paths.append(os.readlink(entry / "cwd"))
    except OSError:
        pass
    args, arg_env_paths = _proc_args_and_env(entry)
    paths += arg_env_paths + _proc_fds_and_maps(entry)
    paths += _proc_venv_pths(args, paths, pth_cache)
    return paths


def busy(path: Path, ignore: set[int], exclude: tuple[Path, ...] = ()) -> int | None:
    """Return the id of a process using a path inside path: working directory, argument, open or mapped file.

    Skips this sweep's ancestors and its own session: the command that launched the sweep, such as
    the other end of `ship | tail`. Another agent or terminal is another session and still counts.
    Paths inside one of the exclude folders (lanes nested in path) do not count.
    """
    if sys.platform == "win32" or not Path("/proc").is_dir():
        return None
    root = str(path.resolve())
    skip = [str(e.resolve()) for e in exclude]
    own_session = os.getsid(0)
    pth_cache: dict[Path, list[str]] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) in ignore:
            continue
        try:
            if os.getsid(int(entry.name)) == own_session:
                continue
            used = _uses(entry, pth_cache)
        except OSError:
            continue
        for used_path in used:
            if any(used_path == e or used_path.startswith(e + os.sep) for e in skip):
                continue
            if used_path == root or used_path.startswith(root + os.sep):
                return int(entry.name)
    return None


def unit_dirs() -> list[Path]:
    """Folders systemd reads user units from, the transient ones included.

    `systemd-run --user --on-calendar ... --working-directory=<lane>` writes its timer and service to
    $XDG_RUNTIME_DIR/systemd/transient, not to ~/.config/systemd/user, so a scan of the second folder alone
    removed the lanes of the 2026-10-28 personal-wiki second-pass runs before their 22:00 start (#76).
    LANE_SWEEP_UNITS_DIR (folders separated like PATH) replaces the list, for tests.
    """
    override = os.environ.get("LANE_SWEEP_UNITS_DIR")
    if override:
        return [Path(d) for d in override.split(os.pathsep) if d]
    if sys.platform == "win32":
        return []
    home = Path.home()
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    return [home / ".config" / "systemd" / "user", runtime / "systemd" / "transient", runtime / "systemd" / "user",
            home / ".local" / "share" / "systemd" / "user", Path("/etc/systemd/user")]


def unit_uses(path: Path) -> str | None:
    """Return the systemd user unit whose file names a path inside path, or None.

    A timer's job is not a running process between runs, so `busy` cannot see it. Removing its folder
    breaks the job at its next start (2026-10-25: label-speakers failed from then on). The unit's file and
    its drop-ins (`<unit>.service.d/*.conf`) count, in every folder in `unit_dirs`.
    """
    root = path.resolve()
    home = str(Path.home())
    for folder in unit_dirs():
        try:
            names = sorted({p.name for p in folder.glob("*.service")} | {p.name[: -len(".d")] for p in folder.glob("*.service.d")})
        except OSError:
            continue
        for name in names:
            for unit in [folder / name, *sorted((folder / f"{name}.d").glob("*.conf"))]:
                try:
                    text = unit.read_text(encoding="utf-8").replace("%h", home)
                except OSError:
                    continue
                for token in re.findall(r"/[^\s\"'=:;]+", text):
                    try:
                        target = Path(token).resolve()
                    except (OSError, RuntimeError):
                        continue
                    if target == root or root in target.parents:
                        return name
    return None
