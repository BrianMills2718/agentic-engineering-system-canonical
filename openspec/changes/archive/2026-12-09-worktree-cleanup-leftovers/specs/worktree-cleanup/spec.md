## MODIFIED Requirements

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

## ADDED Requirements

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
   of 1 MiB or more and no unwritable folder. When commits on no remote exist, a git bundle of them SHALL first be
   written to the log folder and verified; a failed bundle keeps the clone. The log names the restore command.
5. With `generated_files` non-empty (default `uv.lock`, `node_modules`, `__pycache__` and `.vite` paths), a lane whose
   only uncommitted changes are modified or deleted tracked files matching those patterns SHALL be judged as clean, and
   `--apply` SHALL restore those files from `HEAD` before removal. Any other change, an untracked file or an added file
   keeps the lane as uncommitted changes.

With `broken_registrations` on, an entry of those folders whose `.git` file names a git folder that does not exist
SHALL be moved to the hidden sibling `.<name>.broken-registration`, with the restore command logged; nothing in it is
deleted. A stale or launcher lock is cleared only at removal (`git worktree unlock`), and locked again when the
removal fails. The final summary line counts each kind.

Source: Brian, 2026-12-09, issue 1253 (after a manual cleanup: "having a clean environment", "it's in git anyway,
blocking deletes seems dumb"; approved building a verified delete). "Enabled" in the issue's unit check is read as "the
unit file exists": a unit file that exists keeps the lane, which errs toward keeping.

#### Scenario: A clean launcher-locked lane on a remote is removed

- **GIVEN** a clean idle worktree locked with reason `ui-open launcher` whose commit is on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is unlocked and removed

#### Scenario: A launcher-locked lane with changes or unpushed work is kept

- **GIVEN** launcher-locked worktrees, one with an edited tracked file and one with a commit on no remote
- **WHEN** the sweep runs with `--apply`
- **THEN** both stay locked and the report says the first has uncommitted changes and the second's commit is on no remote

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
