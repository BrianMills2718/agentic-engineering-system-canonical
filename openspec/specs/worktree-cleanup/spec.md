# worktree-cleanup Specification

## Purpose

The worktree-cleanup add-on (`aes-worktree-cleanup`, `src/aes_addons/worktree_cleanup/`) removes finished git worktrees, saves abandoned uncommitted work to pushed `rescue/` branches before removing it, and reports every lane it keeps with the reason, so worktrees do not pile up on the machine. It is switched on and tuned under `addons.worktree-cleanup` in the AES settings file and runs from `ship` after each merge and from a timer.

## Requirements

### Requirement: Remove finished lanes and report the rest

`aes-worktree-cleanup` (`src/aes_addons/worktree_cleanup/`) SHALL, for every linked worktree of each repository it is given (default: every
repository directly under `--root`, default `~/code2`), remove the worktree and delete its local branch only when all hold: the tree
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

### Requirement: Fast-forward primary checkouts that are clean and idle

After judging a repository's lanes, `aes-worktree-cleanup` SHALL fast-forward the repository's primary
checkout (the main worktree, the parent of `--git-common-dir`) to the remote default branch with
`git merge --ff-only`, and only when all hold: the checkout is on the branch that the remote default
branch tracks; `git status --porcelain` is empty (ignored files do not count); the local branch is a
strict ancestor of the remote default branch after the sweep's fetch; no git command holds the checkout's
`index.lock`; and no running process outside the
sweep's own ancestors and session has its working directory inside the checkout, not counting
processes inside a linked worktree nested in it. It SHALL never reset or rebase the checkout. Each
fast-forward SHALL append the checkout, branch, old commit and new commit to the day's log. A checkout
that is behind but not moved SHALL be listed with the reason. Without `--apply` it SHALL only list the
checkout as fast-forwardable. Repositories with no lanes SHALL be fetched and judged too. A checkout
whose root folder is read-only (`canonical_lock.py` locked it while a lane claim is live) SHALL be
moved with `canonical_lock.py --sync` (unlock, `git pull --ff-only`, re-lock) instead of `git merge`.

Source: inferred by agent from BrianMills2718/company-planning#211, option (a), which the issue assigns to `aes-worktree-cleanup`: callers run the adoption gate from `~/code2/company-planning`, which moved only when someone pulled, so the Plan 69 fix on origin/main did not reach them.

#### Scenario: A clean idle primary checkout is fast-forwarded

- **GIVEN** a primary checkout on main with no changes, behind origin/main, in a repository with no lanes
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout's main points at origin/main and the day's log names the old and new commit

#### Scenario: A primary checkout with uncommitted changes is not moved

- **GIVEN** a primary checkout behind origin/main with an uncommitted edit
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for uncommitted changes

#### Scenario: A primary checkout on another branch is not moved

- **GIVEN** a primary checkout on a branch other than main while origin/main has moved
- **WHEN** the sweep runs with `--apply`
- **THEN** neither branch moves and the checkout is listed as skipped for being on another branch

#### Scenario: A primary checkout with its own commits is not moved

- **GIVEN** a primary checkout whose main has a commit that origin/main does not
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for having diverged

#### Scenario: A primary checkout a process is working in is not moved

- **GIVEN** a clean primary checkout behind origin/main that a process in another session has as its working directory
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for being in use

#### Scenario: A process in a lane nested in the checkout does not hold it

- **GIVEN** a clean primary checkout behind origin/main and a process working only inside a linked worktree folder nested in it
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout's main points at origin/main

#### Scenario: Without apply the checkout is only reported

- **GIVEN** a clean, idle primary checkout behind origin/main
- **WHEN** the sweep runs without `--apply`
- **THEN** the checkout stays at its commit and is listed as fast-forwardable

#### Scenario: A primary checkout with a git lock is not moved

- **GIVEN** a clean primary checkout behind origin/main whose `.git/index.lock` exists
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 0, the checkout stays at its commit, and it is listed as skipped with the lock's age

#### Scenario: A locked primary checkout moves through canonical lock sync

- **GIVEN** a clean, idle primary checkout behind origin/main whose root folder is read-only
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 0, the checkout's main points at origin/main, and the move went through `canonical_lock.py --sync`

Source of the locked-checkout rule: inferred by agent from lane-sweep's 2026-11-05 17:20 failure (process_tracing fast-forward, "unable to unlink old 'docs/CONCERNS.md': Permission denied"); Brian, 2026-11-05: "i still need your help on the 7" (the failing timers).

### Requirement: Keep lanes that a systemd user unit runs from

`aes-worktree-cleanup` SHALL keep a lane, and report it with the unit's name, when any systemd user unit
names a path inside it in a unit file or a drop-in (`<unit>.service.d/*.conf`), on any line (for example
`WorkingDirectory`, `ExecStart` or `Environment`), whether or not a process is running from it. It SHALL read
every folder systemd loads user units from: `~/.config/systemd/user`, the transient folder
`$XDG_RUNTIME_DIR/systemd/transient` (`/run/user/<uid>` when the variable is unset), the runtime
`$XDG_RUNTIME_DIR/systemd/user`, `~/.local/share/systemd/user` and `/etc/systemd/user`. A timer's job is no
process until the timer fires, and `systemd-run --user --on-calendar` writes its unit only to the transient
folder, so reading `~/.config/systemd/user` alone lets the sweep remove a lane that a scheduled run will start
from.

Source: inferred by agent from BrianMills2718/code2-workspace#76 (the issue Brian's session filed on 2026-10-30, with its stated rule: treat as in use "any lane path appearing in a loaded user unit or pending timer's WorkingDirectory, ExecStart or Environment"); the folder list is the user-unit search path of `systemd.unit(5)`.

#### Scenario: A lane a pending transient timer runs from is kept

- **GIVEN** a finished worktree named in the `WorkingDirectory`, `Environment` and `ExecStart` of a service that `systemd-run --user --on-calendar` wrote to the transient folder, and no running process using it
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its branch stay and the lane is reported with the unit's name (code2-workspace#76)

#### Scenario: A lane named only in a unit's drop-in is kept

- **GIVEN** a finished worktree named only in `<unit>.service.d/*.conf`, not in the unit's own file
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its branch stay and the lane is reported with the unit's name

#### Scenario: A unit that names another folder does not keep a lane

- **GIVEN** a finished worktree and a unit that names only a sibling folder whose name starts with the lane's name, and the lane's parent folder
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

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

### Requirement: settings-come-from-config

The gh command that asks GitHub for a merged pull request SHALL be `$LANE_SWEEP_GH` when set, else the
wrapper `github_accounts:` in `graph-config.yaml` (beside `$PROJECT_GRAPH`, default
`~/code2/aes-config/PROJECT_GRAPH.json`) names for the repository's owner, else the one it names for the
top-level `owner:`, else `gh`. The canonical-lock tool SHALL be `$LANE_SWEEP_CANONICAL_LOCK`, else the
`canonical_lock:` key; when neither names one, a primary checkout moves with `git merge --ff-only`.
Settings SHALL be read when needed, never at import, so a machine without the file still sweeps.

Source: inferred by agent from the AES consolidation plan item 7 task: AES is public, so account names, wrapper names and private tool paths are the person's configuration, reusing the `github_accounts:` and `owner:` keys the project-graph machinery already reads.

#### Scenario: The gh wrapper comes from graph-config

- **GIVEN** `graph-config.yaml` with `owner:`, `github_accounts:` and `canonical_lock:`
- **WHEN** the sweep picks a gh command and the lock tool
- **THEN** a listed owner gets its wrapper, an unlisted owner gets the wrapper of `owner:`, `$LANE_SWEEP_GH` wins, and the lock tool is the named path

#### Scenario: No config uses plain gh and no canonical lock

- **GIVEN** no `graph-config.yaml`
- **WHEN** the sweep picks a gh command and the lock tool
- **THEN** it uses `gh`, and no lock tool

### Requirement: Archive then remove idle unmerged lanes

`aes-worktree-cleanup` SHALL remove the worktree of a lane whose content is not on the remote default branch
when it passes every other check of "Remove finished lanes and report the rest" (clean, ignored non-cache files under 1 MiB, not in use by a process
or a systemd user unit, not locked, not passed as `--keep-lane`, no submodules) and has been idle for at least
the archive limit: the `rescue_after_hours` add-on setting (default 72 hours), overridden by
`$LANE_SWEEP_ARCHIVE_AFTER_HOURS` and then `--archive-after-hours`; 0 or less SHALL turn this off. `--merged-lane`
SHALL NOT shorten this wait. Before any move it SHALL preserve the tip: when no remote-tracking branch holds the
tip, it SHALL create the local ref `refs/archive/<YYYYMMDD>/<lane folder name>` at the tip with `git update-ref`
refusing to overwrite (a name already taken by another commit gets `-<tip>` appended), write a `git bundle` of
that ref and the lane's branch holding only the commits not on the remote default branch into the log folder,
and run `git bundle verify` on it. A detached lane SHALL get the local ref even when a remote-tracking branch
holds its tip. When creating the ref, the bundle or its verification fails, the lane SHALL be kept whole and
the sweep SHALL exit 1. The ref SHALL be pushed to origin only when origin's GitHub owner is the `owner:` setting
and GitHub, asked through that owner's gh wrapper, reports the repository private; a failed push SHALL be logged
and SHALL NOT stop the removal. The removal SHALL then run as in "Remove finished lanes and report the rest",
except that the local branch SHALL be kept. The day's log SHALL name the branch, the tip, the bundle and the
command `git -C <repo> worktree add <path> <branch, or the archive ref when detached>` that restores the lane, and
SHALL list the ignored files the removal deletes, other than rebuildable caches such as `.venv`. Without
`--apply` the lane SHALL only be listed as archivable, with no ref and no bundle written.

Source: inferred by agent (the coordinating session's brief of 2026-11-19 for this change, with what it measured on Brian's machine that day: `~/code2`
had 136 worktrees using about 23 GB (mostly a `.venv` per lane), the 21:00 sweep kept 188 lanes and removed 0
because each was "work not on origin/main", and 47 lanes had their last commit on 2026-11-13 (one fan-out day,
29 of them in one repository) and were never merged; 86 were removed by hand with this procedure, which this
requirement automates). Also inferred by agent: that a ref is pushed only to a private repository (a tip no remote
branch holds was never published; the 2026-11-09 world-substrate archive, `~/code2/.lane-sweep-logs/
world-substrate-old-lanes-2026-11-09.remove.sh`, pushed its refs only because every tip was already public), that
the owner is the `owner:` setting rather than a name in code (requirement "settings-come-from-config"), that the
bundle holds only the commits not on the default branch (a full-history bundle per lane would spend the disk this
change frees), and that a detached lane always gets its local ref (the sweep fetches without `--prune`, so a
remote-tracking ref may name a branch GitHub no longer has).

#### Scenario: An unmerged lane holding ignored non-cache files is kept and not archived

- **GIVEN** a clean worktree with a commit not on origin/main, idle past the archive limit, holding ignored `site/index.html` (2 MiB)
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, reported as `work not on origin/main; holds ignored non-cache files: site/`, and no archive ref or bundle is written

#### Scenario: A clean idle unmerged lane is archived and removed with its branch kept

- **GIVEN** a clean worktree with a commit not on origin/main, on no remote branch, idle past the archive limit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, the branch stays at its tip, `refs/archive/<YYYYMMDD>/<name>` points at the tip, a verified bundle is in the log folder, and the logged `git worktree add` command brings the lane back

#### Scenario: A detached unmerged lane gets an archive ref

- **GIVEN** a clean, idle, detached worktree with a commit not on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, `refs/archive/<YYYYMMDD>/<name>` points at its tip, and the logged command restores it from that ref

#### Scenario: An unmerged lane whose tip is on a remote branch needs no bundle

- **GIVEN** a clean, idle worktree whose branch tip is pushed to origin but not on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, the branch stays, no archive ref or bundle is written, and the log names the remote branch

#### Scenario: A dirty unmerged lane is kept

- **GIVEN** a worktree idle less than the archive limit, with a commit not on origin/main and an uncommitted edit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its edit stay, it is listed as having uncommitted changes, and no archive ref is written

#### Scenario: A locked unmerged lane is kept

- **GIVEN** an idle worktree with a commit not on origin/main, locked with `git worktree lock`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, it is listed as locked, and no archive ref is written

#### Scenario: An unmerged lane idle less than the limit is kept

- **GIVEN** a clean worktree with a commit not on origin/main, idle 71 hours, passed as `--merged-lane`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is listed as not on main, to be archived after 72 hours idle

#### Scenario: Without apply an unmerged lane is only reported

- **GIVEN** a clean worktree with a commit not on origin/main, idle past the archive limit
- **WHEN** the sweep runs without `--apply`
- **THEN** the worktree stays, it is listed as archivable and counted in the summary, and no ref or bundle is written

#### Scenario: A bundle that fails to verify keeps the lane

- **GIVEN** a clean, idle unmerged worktree whose bundle `git bundle verify` rejects
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 1, the worktree, its files and its branch stay, and the log says the verify failed

#### Scenario: An archive ref is pushed only to a private repository of the configured owner

- **GIVEN** a clean, idle unmerged lane, `owner:` set, and origin a GitHub repository
- **WHEN** the sweep runs with `--apply`
- **THEN** the archive ref reaches origin when origin's owner is `owner:` and the repository is private, and not when the owner differs or the repository is not private; the lane is removed in every case

#### Scenario: The archive limit comes from the add-on settings

- **GIVEN** add-on settings with `rescue_after_hours: 0`
- **WHEN** the sweep runs with `--apply` over a clean unmerged lane idle 73 hours
- **THEN** the lane stays and is listed as not on main; with no setting the limit is 72 hours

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

### Requirement: Prune merged orphan local branches

`aes-worktree-cleanup` SHALL, for every local branch in each swept repository that is not the
remote default branch, not checked out in any worktree (including the primary checkout), and not
named under `keep/`, delete the branch when `--apply` is set if and only if its content is on the
remote default branch (`content_on`) or GitHub reports a merged pull request for that branch whose
head commit is exactly the branch tip (checked in one batched `gh pr list --state merged` call per
repository when needed). Before deleting each branch, the sweep SHALL log the branch name, its tip,
and the `git -C <repo> branch <name> <tip>` restore command to the day's log, and SHALL delete the
ref atomically with `git update-ref -d refs/heads/<branch> <tip>`. Without `--apply` it SHALL report
each matching branch as removable without deleting it. Branches with unmerged commits, `keep/*`
branches, and checked-out branches SHALL be left untouched.

Source: Brian, 2026-12-04, "i approve all high confidnce work. then anything else we can discuss later if anythign" (approving the root-cause fix for 1,709 accumulated local branches across `~/code2`).

#### Scenario: An orphan local branch whose commits are on main is pruned

- **GIVEN** a local branch not checked out in any worktree whose tip is an ancestor of origin/main or squash-merged onto origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the local branch is deleted and its restore command is written to the day's log

#### Scenario: An orphan local branch at a merged pull request head is pruned

- **GIVEN** a local branch not checked out in any worktree whose files origin/main later changed
- **AND** GitHub reports a merged pull request for that branch whose head commit equals the branch tip
- **WHEN** the sweep runs with `--apply`
- **THEN** the local branch is deleted and its restore command is written to the day's log

#### Scenario: Unmerged, keep, and checked-out orphan branches are preserved

- **GIVEN** an unmerged local branch, a `keep/saved` branch whose tip is on origin/main, and a merged orphan branch checked in dry-run mode
- **WHEN** the sweep runs
- **THEN** the unmerged branch and `keep/saved` stay even with `--apply`, and dry-run reports removable branches without deleting them

### Requirement: Switch and tune the add-on from the AES settings file

`aes-worktree-cleanup` SHALL read its settings from the `addons.worktree-cleanup` mapping of the YAML file named by
the `settings:` key of the AES machine config (`$AES_CONFIG`, default `~/.config/aes/config.yaml`; `~` expanded). The
keys are `on` (default true; a YAML 1.1 reader turns a bare `on:` key into the boolean true, and that key SHALL be
read as `on`), `idle_minutes` (default 30), `rescue_after_hours` (default 72), `cache_folders` (extra folder names
counted as regenerable caches, default none) and `review_issue_repo` (`<owner>/<name>` of the repository that gets
the review issue, default none), and the leftover switches of "Remove leftovers the sweep can verify as safe". A missing machine config, a config with no `settings:` key, a missing settings
file, or a settings file with no `addons.worktree-cleanup` mapping SHALL give the defaults, so a machine with no AES
configuration sweeps as described here. A settings file that is not valid YAML, or a key with a value of the wrong
type, SHALL make the command print the file and key and exit 2 without changing anything. With `on: false` the
command SHALL print one line saying the add-on is off and exit 0, reading no repository and changing nothing.
Command-line flags and the `LANE_SWEEP_*` environment variables SHALL override the file. The settings SHALL be read
when the command runs, never at import.

Source: Brian, 2026-12-08, harness plan step 1 (`aes-config` `docs/plans/aes-core-and-add-ons.md`): add-ons are
switched in `aes.yaml`; the settings are `on`, idle minutes, `rescue_after_hours` (default 72) and extra cache folder
names; with no `aes.yaml` a stranger gets built-in defaults; `on: false` exits 0 doing nothing.
Source of `review_issue_repo`: inferred by agent: the review issue's repository is the person's choice, not a name
in public code.

#### Scenario: Settings come from the file the machine config names

- **GIVEN** a machine config whose `settings:` names a file with `addons: {worktree-cleanup: {idle_minutes: 5, rescue_after_hours: 10, cache_folders: [runs]}}`
- **WHEN** the command reads its settings
- **THEN** it uses 5 minutes, 10 hours and the extra cache folder `runs`, and a `--idle-minutes 7` flag wins over the file

#### Scenario: No AES configuration gives the defaults

- **GIVEN** `$AES_CONFIG` naming a file that does not exist
- **WHEN** the command reads its settings
- **THEN** it is on, with 30 idle minutes, 72 rescue hours, no extra cache folders and no review issue repository

#### Scenario: The add-on switched off does nothing

- **GIVEN** settings with `on: false` (written as a bare YAML `on:` key)
- **WHEN** the command runs with `--apply` over a repository holding a finished lane
- **THEN** it prints that the add-on is off, exits 0, and the lane stays

#### Scenario: A malformed settings file stops the run

- **GIVEN** settings whose `rescue_after_hours` is the text `soon`
- **WHEN** the command runs with `--apply`
- **THEN** it names the file and the key, exits 2, and changes nothing

### Requirement: Rescue idle uncommitted work to a pushed branch

`aes-worktree-cleanup` SHALL rescue a lane that has uncommitted changes (tracked edits or untracked files that are
not ignored) when all hold: it passes every other keep check of "Remove finished lanes and report the rest" and
"Archive then remove idle unmerged lanes" (ignored non-cache files under 1 MiB, not in use by a process or a systemd
user unit, not locked, not passed as `--keep-lane`, no submodules, not at the hidden removal path); no merge,
rebase, cherry-pick, revert or bisect is in progress and no path is unmerged; it has been idle for at least the
`rescue_after_hours` setting (the archive limit, with the same overrides; 0 or less turns rescue off), where idle
counts from the newest of the lane's git metadata times and the modification times of its changed files;
`--merged-lane` SHALL NOT shorten this wait; and origin's GitHub owner is the `owner:` setting and GitHub, asked
through that owner's gh wrapper, reports the repository private. A dirty idle lane that fails only the last check
SHALL be kept with the reason `uncommitted changes; not rescued: origin is not a private repository of the owner`,
because a rescue push publishes the work, and SHALL be listed in the next review-issue comment. Every keep check
SHALL run before anything is committed. A dirty lane idle less than the limit SHALL be kept with the reason
`uncommitted changes`.

The rescue SHALL: create the branch `rescue/<lane folder name>-<YYYYMMDD>` at the lane's HEAD (a name that exists
locally or on origin gets `-2`, `-3` and so on appended); stage everything with `git add -A`, so ignored files stay
out; scan the staged changes with `gitleaks git --staged` (gitleaks missing from `PATH` counts as a refusal, so
an unscanned rescue is never pushed); commit with the repository's commit hooks running; push that branch to origin with the push hooks running;
and read the branch back with `git ls-remote origin refs/heads/<branch>`. Only when the remote holds exactly the
local commit SHALL the lane, now clean and with its tip on a remote branch, be removed as in "Archive then remove
idle unmerged lanes" (no second idle wait, but the in-use and move-aside steps still apply), with the rescue branch
kept; a removal that then fails SHALL leave the lane on its pushed rescue branch, reported as rescued but kept. Nothing SHALL pass `--no-verify`, `--force` or any other flag
that skips a check. When the scan, the commit or the push is refused, or the read-back differs, the lane SHALL be
put back (the rescue branch reset to the original commit keeping every file, so all changes are uncommitted and
none is staged; the original branch or detached commit checked out again; the local rescue branch then deleted
with `git branch -d`), kept with the reason `rescue refused: <step>: <first line of the tool's output>`, and the
refusal SHALL be written to the day's log and the review issue. A branch the push or read-back left on origin SHALL
be left there and named in the refusal. The put-back rewrites the lane's HEAD and index, so the idle clock starts
again and the rescue is next tried after another full limit. A rescue SHALL NOT fail the run. Each rescue SHALL append to the day's log the repository, the branch, the commit, the files it holds and the
command `git -C <repo> worktree add <path> <branch>` that brings the lane back. Without `--apply` the lane SHALL
only be listed as rescuable, with nothing committed or pushed.

Source: Brian, 2026-12-08 (`code2-workspace` `agents/topics/git-and-repositories.md`, "Deletion exceptions": "i will
turst your jdugemnt on juice to suqueeze"): an abandoned worktree with uncommitted work is committed to a
`rescue/<name>-<date>` branch, the remote is confirmed to hold that exact commit, and only then is the folder
removed; a commit or push check that refuses the rescue is fixed, never bypassed.
Source of the private-repository limit, the secret scan, the in-progress-operation check, the file-time idle
signal and the one-run-at-a-time lock: inferred by agent and by the 2026-12-08 pre-build contract audit (a push to a
public repository publishes work nobody reviewed; `git add -A` stages any untracked file, and many repositories run
no commit hooks; `git add -A` during a conflict commits conflict markers; editing files changes none of git's own
times; `ship`'s post-merge sweep and the 10-minute timer can overlap, and a rescue with hooks can outlast 10 minutes).

#### Scenario: An idle dirty lane is rescued and removed

- **GIVEN** a lane of a private repository of the owner with an uncommitted edit and an untracked file, idle past the rescue limit, holding an ignored small `.claude/hook_log.jsonl`
- **WHEN** the sweep runs with `--apply`
- **THEN** origin holds `rescue/<name>-<YYYYMMDD>` at a commit with the edit and the untracked file but not the ignored file, the lane folder is gone, the local rescue branch stays, and the day's log names the branch, the commit and the restore command

#### Scenario: A refused commit leaves the lane as it was

- **GIVEN** an idle dirty lane whose repository's pre-commit hook exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays on its original branch with its changes uncommitted, no rescue branch exists locally or on origin, and the lane is listed as `rescue refused: commit`

#### Scenario: A refused push leaves the lane as it was

- **GIVEN** an idle dirty lane whose repository's pre-push hook exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays on its original branch with its changes uncommitted, no local rescue branch remains, origin has no rescue branch, and the lane is listed as `rescue refused: push`

#### Scenario: A staged secret stops the rescue

- **GIVEN** an idle dirty lane whose untracked file holds a string gitleaks reports as a secret
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed or pushed, the lane stays on its original branch with the file untracked, and it is listed as `rescue refused: scan`

#### Scenario: A dirty lane of a public repository is kept

- **GIVEN** an idle dirty lane whose origin GitHub reports public
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed or pushed and the lane stays with the reason `uncommitted changes; not rescued: origin is not a private repository of the owner`

#### Scenario: A lane in the middle of a rebase is kept

- **GIVEN** an idle dirty lane with a rebase in progress
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed and the lane stays, listed as having a git operation in progress

#### Scenario: A lane edited recently is not rescued

- **GIVEN** a dirty lane whose git metadata is older than the rescue limit but whose edited file changed an hour ago
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays, listed as having uncommitted changes

#### Scenario: A taken rescue name gets a suffix

- **GIVEN** an idle dirty lane and an existing `rescue/<name>-<YYYYMMDD>` branch on origin at another commit
- **WHEN** the sweep runs with `--apply`
- **THEN** the rescue goes to `rescue/<name>-<YYYYMMDD>-2` and the existing branch is unchanged

#### Scenario: Without apply a dirty lane is only listed as rescuable

- **GIVEN** an idle dirty lane that would be rescued
- **WHEN** the sweep runs without `--apply`
- **THEN** it is listed as rescuable, nothing is committed or pushed, and the lane stays

### Requirement: Hand rescued work to an agent for review

After an `--apply` run that rescued at least one lane or had a rescue refused, and when the
`review_issue_repo` setting names a repository, `aes-worktree-cleanup` SHALL add one comment to the open issue in
that repository titled `Review rescued worktrees` and labelled `owner:agent`, creating that issue with that label
when none is open. The comment SHALL list, for each rescued lane, the repository, the branch, the commit, the commit
subjects on the branch that are not on the remote default branch, the files the branch changes against that branch,
and the restore command, for each refused rescue the lane path and the refusal, and the idle dirty lanes kept
because their origin is not a private repository of the owner; it SHALL ask the agent that takes
the issue to review each branch and either finish work of real value as a normal pull request, or put it to the
person in plain words, or else leave the branch. GitHub SHALL be called through the gh command of
"settings-come-from-config" for that repository's owner. When the issue cannot be found, created or commented on, the
run SHALL log the failure and exit 1, and SHALL NOT undo any rescue. With no `review_issue_repo` the run SHALL say
in its report that no review issue is configured.

Source: Brian, 2026-12-08, harness plan step 1: after a run that rescued anything, open or update one `owner:agent`
issue in `code2-workspace` listing the rescued branches for an agent to review (finish work of real value as a PR or
raise it to Brian in plain words, else leave the branch); the nightly `work-taker` picks up `owner:agent` issues.

#### Scenario: A run that rescued a lane comments on the open review issue

- **GIVEN** `review_issue_repo` set, an open `owner:agent` issue titled `Review rescued worktrees` there, and an idle dirty lane that is rescued
- **WHEN** the sweep runs with `--apply`
- **THEN** that issue gets one comment naming the repository, the rescue branch, its commit subjects, its files and the restore command, and no new issue is created

#### Scenario: The first rescue opens the review issue

- **GIVEN** `review_issue_repo` set with no open issue of that title, and an idle dirty lane that is rescued
- **WHEN** the sweep runs with `--apply`
- **THEN** an issue titled `Review rescued worktrees` with the label `owner:agent` is created listing the branch

#### Scenario: A failed issue call keeps the rescue and fails the run

- **GIVEN** an idle dirty lane that is rescued and a gh command that exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the rescue branch stays on origin, the lane is removed, the log names the failed issue call, and the run exits 1

#### Scenario: A run with nothing rescued leaves the issue alone

- **GIVEN** `review_issue_repo` set and no lane to rescue
- **WHEN** the sweep runs with `--apply`
- **THEN** gh is not asked about the review issue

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

### Requirement: Remove leftovers the sweep can verify as safe

`aes-worktree-cleanup` SHALL also clear five kinds of leftover, each switched by a key of `addons.worktree-cleanup`
(all on by default; a switch must be `true` or `false`, a list a list of non-empty text; anything else exits 2):

1. A lock whose reason is listed in `launcher_lock_reasons` (default `ui-open launcher`) is a launcher lock: the tool
   that made it recreates the lane on demand. With `launcher_locks` on, the sweep SHALL treat it as unlocked only when
   the lane has no uncommitted changes (generated-file changes aside), its commit is on a remote-tracking branch and no
   process uses it; otherwise it keeps the lane and says which of these failed.
2. A lock whose reason is `systemd unit <name> runs from here` is stale when no `<name>.service` or `<name>.timer`
   (or bare `<name>`) file exists in the systemd user unit folders. With `stale_unit_locks` on the sweep SHALL treat a
   stale lock as unlocked; a lock naming an existing unit keeps the lane.
3. With `empty_folders` on, an entry of a `worktrees` or `.worktrees` folder (directly under a swept repository or
   under `--root`; hidden entries and symlinks excluded) whose tree holds no file and no folder changed within the idle
   wait SHALL be removed with `rmdir`, folder by folder; a tree with any file stays.
4. With `standalone_clones` on, such an entry holding a `.git` folder (a full clone, not a worktree) SHALL be removed
   when its status is clean, no process uses it, it has remote-tracking branches, no stash, no non-cache ignored files
   of 1 MiB or more and no unwritable folder. Before deciding which commits are on a remote it SHALL run
   `git fetch --prune origin` in the clone, so a remote-tracking ref whose branch was deleted on the remote does not
   count its commits as pushed; a failed fetch keeps the clone. When commits on no remote exist, a git bundle of them
   SHALL first be written to the log folder and verified; a failed bundle keeps the clone. The log names the restore
   command.
5. With `generated_files` non-empty (default `uv.lock`, `node_modules`, `__pycache__` and `.vite` paths), a lane whose
   only uncommitted changes are modified or deleted tracked files matching those patterns SHALL be judged as clean, and
   `--apply` SHALL restore those files from `HEAD` before removal. Any other change, an untracked file or an added file
   keeps the lane as uncommitted changes.

With `broken_registrations` on, an entry of those folders whose `.git` file names a git folder that does not exist
SHALL be moved to the hidden sibling `.<name>.broken-registration`, with the restore command logged; nothing in it is
deleted. A stale or launcher lock is cleared only at removal (`git worktree unlock`), and locked again when the
removal fails. Without `--apply` the sweep SHALL list each removable empty folder tree, removable clone (saying when
a bundle would be written first) and movable broken registration by path, and SHALL write no bundle. The final
summary line counts each kind.

Source: Brian, 2026-12-09, issue 1253 (after a manual cleanup: "having a clean environment", "it's in git anyway,
blocking deletes seems dumb"; approved building a verified delete). "Enabled" in the issue's unit check is read as "the
unit file exists": a unit file that exists keeps the lane, which errs toward keeping. Source of the fetch before
the clone check, the report-only listing and the no-bundle report: inferred by agent from a review of the first
build on 2026-12-09: a test showed a clone whose pushed branch was deleted on the remote was removed with no bundle,
and a report-only run wrote bundles and named no leftover by path.

#### Scenario: A clean launcher-locked lane on a remote is removed

- **GIVEN** a clean idle worktree locked with reason `ui-open launcher` whose commit is on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is unlocked and removed

#### Scenario: A launcher-locked lane with changes or unpushed work is kept

- **GIVEN** launcher-locked worktrees, one with an edited tracked file and one with a commit on no remote
- **WHEN** the sweep runs with `--apply`
- **THEN** both stay locked and the report says the first has uncommitted changes and the second's commit is on no remote

#### Scenario: A launcher-locked lane a process uses is kept

- **GIVEN** a clean idle launcher-locked worktree on a remote that a process in another session uses as its working folder
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and the report names the process

#### Scenario: A lock naming a missing unit is stale

- **GIVEN** two worktrees locked `systemd unit <name> runs from here`, one naming a unit file that exists and one naming none
- **WHEN** the sweep runs with `--apply`
- **THEN** the second is removed and the first is kept as locked

#### Scenario: Each leftover removal can be switched off

- **GIVEN** settings that turn off every switch and empty `generated_files`, with a launcher lock, a stale-unit lock and an empty folder tree present
- **WHEN** the sweep runs with `--apply`
- **THEN** all three stay

#### Scenario: Empty folder trees are removed with rmdir semantics

- **GIVEN** a `worktrees` folder with an empty nested tree, a tree holding one file, and a just-created empty folder
- **WHEN** the sweep runs with `--apply`
- **THEN** only the old empty tree goes; the file, the fresh folder and the `worktrees` folder stay

#### Scenario: A standalone clone with every commit on a remote is removed

- **GIVEN** a clean full clone in a `worktrees` folder with every commit on a remote
- **WHEN** the sweep runs with `--apply`
- **THEN** the clone is removed

#### Scenario: A standalone clone with unpushed commits is bundled first

- **GIVEN** one full clone with a commit on no remote and one with an uncommitted edit
- **WHEN** the sweep runs with `--apply`
- **THEN** the first is removed after a verified bundle of its commit is written to the log folder, and the second stays

#### Scenario: Changes to generated files alone do not keep a lane

- **GIVEN** one idle lane whose only change is a regenerated `uv.lock`, and one whose `uv.lock` change sits beside an edit to another file
- **WHEN** the sweep runs with `--apply`
- **THEN** the first is removed and the second stays with both edits intact

#### Scenario: A folder whose worktree record is gone is moved aside

- **GIVEN** a folder in `worktrees` whose `.git` file names a git folder that does not exist
- **WHEN** the sweep runs with `--apply`
- **THEN** the folder is renamed to `.<name>.broken-registration` with its files intact

#### Scenario: A clone whose remote branch was deleted is bundled first

- **GIVEN** a clean full clone whose branch was pushed and then deleted on the remote, so only a stale remote-tracking ref holds its commit
- **WHEN** the sweep runs with `--apply`
- **THEN** the clone is removed only after a verified bundle of that commit is written to the log folder

#### Scenario: A report-only run lists leftovers and writes no bundle

- **GIVEN** a clone with a commit on no remote, an old empty folder tree and a folder whose worktree record is gone
- **WHEN** the sweep runs without `--apply`
- **THEN** all three stay, each is listed by path, the clone's line says a bundle would be written first, and no bundle exists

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
