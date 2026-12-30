# Worktree Sweep Orchestrator

## Purpose

Coordinates full worktree cleanup sweeps across repositories while keeping active or locked worktrees untouched.

## Requirements

### Requirement: Remove finished lanes and report the rest

`aes-worktree-cleanup` (`src/aes_addons/worktree_cleanup/`) SHALL, for every linked worktree of each repository it is given (default: every
repository directly under `--root`, default `~/code2` or `C:\code` on native Windows when `~/code2` does not exist and `C:\code` does), remove the worktree and delete its local branch only when all hold: the tree
has no uncommitted changes (ignored files do not count); its content is on the remote default branch,
meaning the branch tip is an ancestor of it, or every file the branch changed has the same content there, or a merged pull request's head on GitHub is exactly the branch tip;
no running process outside the sweep's own ancestors and session (the command that launched it) uses the worktree, meaning its working directory, a command-line argument, an open or mapped file, a code search path in its environment (`PYTHONPATH`, `VIRTUAL_ENV` and similar) or an absolute path in a `.pth` file of the Python environment it runs from is inside the worktree;
and the worktree has been idle for at least the `idle_minutes` setting (default 30 minutes), or 24 hours when the branch has no commits of
its own; and its ignored files that are not regenerable caches total under 1 MiB (1048576 bytes), where a cache
is anything under a folder named `.venv`, `venv`, `node_modules`, `__pycache__`, `.pytest_cache`, `.mypy_cache`,
`.ruff_cache`, `.tox`, `dist`, `build`, `.cache`, `.next`, `target`, `.lockstep`, `.code2check`, `.work`, `mutants`
(mutmut's output) or `.hypothesis` (Hypothesis's example database), or a name in the `cache_folders` setting, or an
`.egg-info` folder, a `.tsbuildinfo` file (TypeScript's incremental build cache) or a file named `uv.lock`, at any depth, or a path the repository declares in `addons.worktree-cleanup.regenerable` (requirement "Count ignored files a repository declares regenerable as caches"); a size that cannot be read SHALL count as reaching the limit. A lane failing
only this check SHALL be kept with the reason `holds ignored non-cache files: <up to 5 paths>`, because
`git worktree remove` deletes ignored files even without `--force`; a removed lane's smaller ignored non-cache
files SHALL be listed in the day's log. Every other lane SHALL be kept and listed with the reason, except an idle lane whose content is not on the
remote default branch, which the requirement "Archive then remove idle unmerged lanes" governs, and a lane with
uncommitted changes idle past the rescue limit, which the requirement "Rescue idle uncommitted work to a pushed branch"
governs. Only one sweep SHALL run at a time on a machine: a run that finds another holding the lock file
`.worktree-cleanup.lock` in the log folder SHALL print that another sweep is running and exit 0, changing nothing. Each removal SHALL append the branch
name, its tip and the command that restores the branch to one log file per day. Removal SHALL first
move the worktree aside with `git worktree move` to the hidden sibling `.<name>.lane-sweep-removing`, so
the lane's own path disappears in one step, and SHALL then run `git worktree remove` without `--force`.
When the move fails nothing is changed. When a process uses the moved tree, a folder in it cannot be
written, or the removal fails while the moved tree's tracked files are intact, it SHALL be moved back. When the removal fails after deleting
files, the remains SHALL stay at the hidden path, the branch SHALL be kept, and the log SHALL name the
command that recreates the lane; a later sweep SHALL keep and list such a hidden path. A git command that
times out SHALL count as a failed step and SHALL NOT stop the sweep. Without `--apply` it
SHALL only report. Worktree records whose folder is gone SHALL be pruned. `ship` SHALL run
the sweep for its repository right after the pull request reads back MERGED, passing its own lane as
`--merged-lane` so that lane skips only the idle wait; a failed sweep SHALL NOT fail the ship.

Source: Brian, 2026-10-25, "i guess if thats th ebest way to do it but i feel like there should be a way to do it more immeidately" (approving automatic removal of clean worktrees whose content is on main, after "i dont udnerstand why we always ahve these old branches that arent celanedup and handled automatically")

Source: inferred by agent from the coordinating session's brief of 2026-11-20 for this change: the 2026-11-19 manual removal of 86 lanes found ignored work that a removal would have deleted in real lanes (`.claude/hook_log.jsonl`, `*.db`, `*-wal`, `*-shm`, `var/`, `results/`, `data/`, `openspec/changes/archive/`, `site/`); the 1 MiB allowance and the cache list are from that brief.

Source: inferred by agent from the 2026-10-27 lane-sweep log: the sweep removed two lanes while live runs imported from them through `PYTHONPATH`, and the second removal stopped partway, leaving a registered worktree with its tracked files deleted.

Source: inferred by agent from the worktree-cleanup log of 2026-12-11: finished lanes in other repositories were kept for `.hypothesis/`, `tsconfig.tsbuildinfo` and an ignored `uv.lock`, all rebuilt by their tools (Hypothesis, `tsc --incremental`, `uv lock`); the coordinating session's brief of 2026-12-11 names these three.

#### Scenario: A clean lane whose commits are on main is removed

- **GIVEN** a clean worktree whose branch tip is an ancestor of origin/main and idle past the limit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

#### Scenario: A squash-merged lane is removed

- **GIVEN** a clean worktree whose commits are not ancestors of origin/main but every file it changed has the same content on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

#### Scenario: A lane with uncommitted changes is kept

- **GIVEN** a worktree with an uncommitted edit, idle less than the rescue limit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as having uncommitted changes

#### Scenario: A lane with work not on main is kept

- **GIVEN** a clean worktree with a commit whose change is not on origin/main, idle for less than the archive limit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and branch stay and the lane is reported as not on main

#### Scenario: A lane a process is working in is kept

- **GIVEN** a finished worktree that a running process has as its working directory
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as in use

#### Scenario: A lane a systemd unit runs from is kept

- **GIVEN** a finished worktree that a systemd user unit's file names, and no running process using it
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported with the unit's name

#### Scenario: A lane a process runs code from is kept

- **GIVEN** a finished worktree and a process started outside it whose arguments, open files or mapped files are inside it (for example `<lane>/.venv/bin/python <lane>/script.py`)
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as in use (code2-workspace#65)

#### Scenario: The command that launched the sweep does not hold the lane

- **GIVEN** a finished worktree whose only process is in the sweep's own session, such as the other end of `ship | tail`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

#### Scenario: A new lane with no commits is kept

- **GIVEN** a clean worktree created minutes ago whose branch has no commits of its own
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as recently active

#### Scenario: A removal can be undone

- **WHEN** the sweep removes a lane
- **THEN** the day's log names the branch, its tip and a `git branch <name> <tip>` command that restores it

#### Scenario: Without apply nothing changes

- **GIVEN** a finished worktree
- **WHEN** the sweep runs without `--apply`
- **THEN** the worktree stays and is reported as removable

#### Scenario: A shipped lane is removed right after merge

- **GIVEN** a clean worktree whose pull request `ship` has just merged
- **WHEN** the merge reads back MERGED
- **THEN** ship runs the sweep and the worktree folder and its local branch are gone

#### Scenario: A lane at a merged pull request head is removed

- **GIVEN** a clean, idle worktree whose files main has changed since its pull request merged
- **AND** GitHub reports a merged pull request for its branch whose head is the lane's tip
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

#### Scenario: A lane a process imports from is kept

- **GIVEN** a finished worktree and a process started outside it, holding no file in it open, whose `PYTHONPATH` names a folder inside it
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as in use

#### Scenario: A lane an editable install points into is kept

- **GIVEN** a finished worktree and a Python process started outside it from a virtual environment whose `.pth` file names a folder inside the worktree
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as in use

#### Scenario: A removal that fails partway leaves no half tree at the lane's path

- **GIVEN** a finished worktree whose deletion stops partway for a reason the sweep cannot check first
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 1, the lane's path no longer exists, the remains sit at `.<name>.lane-sweep-removing`, the branch is kept, and the logged command recreates the lane

#### Scenario: A lane with a folder that cannot be written is kept whole

- **GIVEN** a finished worktree containing a folder this user cannot write, so deletion would stop partway
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 1, logs that the folder cannot be written, and the worktree is back at its path with its files and branch

#### Scenario: A removal that times out leaves the lane whole

- **GIVEN** a finished worktree whose `git worktree remove` times out before deleting anything
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 1 after logging its summary line, and the worktree is back at its path with its files and branch

#### Scenario: A lane holding ignored non-cache files is kept

- **GIVEN** a finished, idle worktree holding ignored `data/x.db` (2 MiB) and `var/state.db-wal`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and branch stay and it is reported as `holds ignored non-cache files:` naming `data/` and `var/`

#### Scenario: Ignored non-cache files under 1 MiB do not keep a lane

- **GIVEN** a finished, idle worktree whose only ignored non-cache file is a small `.claude/hook_log.jsonl`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed and the day's log lists `.claude/` among the ignored files the removal deletes

#### Scenario: Regenerable caches do not keep a lane

- **GIVEN** a finished, idle worktree holding 2 MiB each under `.venv/`, `pkg/__pycache__/` and `build/`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed

#### Scenario: Hypothesis, TypeScript build info and an ignored uv.lock do not keep a lane

- **GIVEN** a finished, idle worktree holding ignored files of 2 MiB each at `.hypothesis/examples/x`, `tsconfig.tsbuildinfo`, `web/tsconfig.app.tsbuildinfo` and `uv.lock`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed

#### Scenario: mutmut output and configured cache folders do not keep a lane

- **GIVEN** a finished, idle worktree holding 2 MiB each under `mutants/` and `runs/`, with `cache_folders: [runs]` in the add-on settings
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed; without the setting it stays, reported as holding `runs/`

### Requirement: Keep lanes git will not remove without force

The sweep SHALL keep a lane whose worktree contains a `.gitmodules` file and report it with the reason that git
moves and removes such a worktree only with --force, instead of attempting the removal and counting a failure.

Source: inferred by agent from the 2026-11-11 lane-sweep journal (every run failed on
`worktrees/sbm-planning-package`: "working trees containing submodules cannot be moved or removed").

#### Scenario: A lane with submodules is kept, not failed

- **GIVEN** a clean, idle worktree whose commits are on origin/main and whose tree has a `.gitmodules` file
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its branch stay, it is reported as containing submodules, and the sweep exits 0

### Requirement: Keep locked worktrees

`aes-worktree-cleanup` SHALL keep a worktree that git reports as locked (`git worktree lock`), whatever else
is true of it (the exceptions are in "Remove leftovers the sweep can verify as safe"), and SHALL report it as locked, with the lock's reason when one was given. A lock is how a tool
marks a worktree that is not a lane, such as a pinned checkout another project's Python environment imports
from: with no process running, such a worktree passes every other check and looks like a finished lane.

Source: inferred by agent from the lane-sweep logs of 2026-11-05 to 2026-11-13: the sweep removed
process_tracing's pinned llm_client checkout (`~/.local/share/process_tracing/llm_client/<revision>`) six
times, last at `~/code2/.lane-sweep-logs/2026-11-13.log:337`, after which every process_tracing test run
failed at `import llm_client` for three days. The sweep already kept locked worktrees; nothing stated or
tested it.

#### Scenario: A locked worktree is kept

- **GIVEN** a clean, idle, detached worktree whose commit is on origin/main, locked with a reason
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is reported as locked with that reason

### Requirement: Count kept lanes per repository

After the kept lanes, `aes-worktree-cleanup` SHALL print, and append to the day's log and `last-report.txt`, one
line `lanes kept per repository:` naming each repository that keeps at least one lane with its count, largest
first, and marking each count over 8 `(more than 8)`, so a repository where lanes pile up is visible in every run.

Source: inferred by agent (the coordinating session's brief of 2026-11-19: 29 of the 47 lanes left unmerged
since 2026-11-13 were in one repository, and nothing in the sweep's output showed it).

#### Scenario: The sweep counts kept lanes per repository

- **GIVEN** a repository with nine kept lanes
- **WHEN** the sweep runs
- **THEN** its output and the day's log have the line `lanes kept per repository: <repository> 9 (more than 8)`

### Requirement: Sweep a repository reached through a symlink once

Before sweeping, `aes-worktree-cleanup` SHALL resolve each repository it finds under `--root` to its git common
folder and keep only the first, by sorted path, of those that share one, so a repository with a second name made by
a symlink is swept once, counted once and never swept by two workers at the same time.

Source: Brian, 2026-12-08, harness plan step 1 ("a repository reached through a symlink, for example
`~/code2/Digimon_for_KG_application` -> `digimon`, is swept and counted once").

#### Scenario: A symlinked repository is swept once

- **GIVEN** a root holding repository `a` and a symlink `b` pointing at `a`
- **WHEN** the sweep runs
- **THEN** the report counts one repository and lists each of its lanes once
