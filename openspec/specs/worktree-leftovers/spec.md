# Safe Leftover Worktree Cleanup

## Purpose

Verifies and removes five safe leftover worktree/folder classes (empty folders, missing gitdirs, junk-only dirty lanes, bundle clones, stale locks) under per-class switches.

## Requirements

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
