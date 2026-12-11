## ADDED Requirements

### Requirement: Count ignored files a repository declares regenerable as caches

`aes-worktree-cleanup` SHALL read `addons.worktree-cleanup.regenerable`, a list of path globs relative to the
repository root, from `lockstep.yaml` on the repository's remote default branch, and SHALL count an ignored path as a
regenerable cache when the path, or any folder above it, matches one of the globs (Python `fnmatch`, where `*` also
matches `/`). This applies to every check of ignored non-cache files ("Remove finished lanes and report the rest",
archive, rescue and leftover clones) and to files inside an ignored folder that git reports as one entry; a folder
holding only declared files is not listed. A declaration that exists only on a lane's own branch or working tree
SHALL NOT count. A repository with no `lockstep.yaml` on that branch, no such key, a file that is not valid YAML, or a
value that is not a list of non-empty text SHALL count nothing extra, so its lanes are kept as before, and the sweep
SHALL go on. `lockstep.yaml` SHALL accept a top-level `addons:` mapping, and `lockstep check` SHALL report an
`addons.worktree-cleanup.regenerable` that is not a list of non-empty text. A repository made from the template SHALL
declare `docs/links.json`, `docs/status.md` and `generated/wiki/results.md`, which `lockstep check project` writes
and the template's `.gitignore` ignores.

Source: Brian, 2026-12-11, asking why automatic cleanup is not working: finished lanes of this repository were kept
for days because its own `make check` writes 1,058,796 bytes of ignored files, over the 1 MiB keep limit. The
per-repository declaration in committed settings is the coordinating session's brief of 2026-12-11; reading it from
the remote default branch is inferred by agent (same reason as `ship.check_budget`: a branch does not change its own
limits).

#### Scenario: A lane holding only declared regenerable files is removed

- **GIVEN** `lockstep.yaml` on `origin/main` declaring `regenerable: [docs/links.json, generated/wiki/results.md]`, and a finished, idle worktree holding those ignored files at 2 MiB each
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed

#### Scenario: An undeclared ignored file still keeps the lane

- **GIVEN** the same declaration and a finished, idle worktree holding 2 MiB in declared `docs/links.json` and 2 MiB in undeclared `data/x.db`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, reported as `holds ignored non-cache files: data/` without naming `docs/links.json`

#### Scenario: A declaration only on the lane's branch does not count

- **GIVEN** no declaration on `origin/main`, and a lane whose own committed `lockstep.yaml` declares `data/*`
- **WHEN** the sweep runs with `--apply` over the lane holding 2 MiB in ignored `data/x.db`
- **THEN** the worktree stays, reported as holding `data/`

## MODIFIED Requirements

### Requirement: Remove finished lanes and report the rest

`aes-worktree-cleanup` (`src/aes_addons/worktree_cleanup/`) SHALL, for every linked worktree of each repository it is given (default: every
repository directly under `--root`, default `~/code2`), remove the worktree and delete its local branch only when all hold: the tree
has no uncommitted changes (ignored files do not count); its content is on the remote default branch,
meaning the branch tip is an ancestor of it, or every file the branch changed has the same content there, or a merged pull request's head on GitHub is exactly the branch tip;
no running process outside the sweep's own ancestors and session (the command that launched it) uses the worktree, meaning its working directory, a command-line argument, an open or mapped file, a code search path in its environment (`PYTHONPATH`, `VIRTUAL_ENV` and similar) or an absolute path in a `.pth` file of the Python environment it runs from is inside the worktree;
and the worktree has been idle for at least the `idle_minutes` setting (default 30 minutes), or 24 hours when the branch has no commits of
its own; and its ignored files that are not regenerable caches total under 1 MiB (1048576 bytes), where a cache
is anything under a folder named `.venv`, `venv`, `node_modules`, `__pycache__`, `.pytest_cache`, `.mypy_cache`,
`.ruff_cache`, `.tox`, `dist`, `build`, `.cache`, `.next`, `target`, `.lockstep`, `.code2check`, `.work` or `mutants`
(mutmut's output), or a name in the `cache_folders` setting, or an `.egg-info` folder, at any depth, or a path the repository declares in `addons.worktree-cleanup.regenerable` (requirement "Count ignored files a repository declares regenerable as caches"); a size that cannot be read SHALL count as reaching the limit. A lane failing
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

#### Scenario: mutmut output and configured cache folders do not keep a lane

- **GIVEN** a finished, idle worktree holding 2 MiB each under `mutants/` and `runs/`, with `cache_folders: [runs]` in the add-on settings
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed; without the setting it stays, reported as holding `runs/`
