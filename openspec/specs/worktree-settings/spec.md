# Worktree Cleanup Settings & Config

## Purpose

Loads user preferences and safety switches for the worktree-cleanup add-on with safe built-in defaults.

## Requirements

### Requirement: settings-come-from-config

The gh command that asks GitHub for a merged pull request SHALL be `$LANE_SWEEP_GH` when set, else the
wrapper `github_accounts:` in `graph-config.yaml` (beside `$PROJECT_GRAPH`, default
`aes-config/PROJECT_GRAPH.json` under `~/code2`, or under `C:\code` on native Windows when `~/code2` is absent) names for the repository's owner, else the one it names for the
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
