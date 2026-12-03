# machine-ops Specification

## Purpose

Workstation client/machine manifests, systemd timer generation, failed-unit watch, and hub page.

## Requirements

### Requirement: every-setting-has-an-owner

`scripts/client_manifest.py build` SHALL write one entry per top-level key of `~/.claude/settings.json`, per dotted leaf key of `~/.codex/config.toml`, per MCP server name in `~/.claude.json` and in Codex `mcp_servers`, per plugin in `~/.claude/plugins/installed_plugins.json` and per marketplace in `known_marketplaces.json`. Each entry SHALL carry an owner read at build time from the agent-skills checkout (default `~/code2/agent-skills`): `agent-skills client-settings` for a key its `settings` names, `runtime (agent-skills client-settings seeds it)` for a key its `defaults_only` names, `agent-skills rulesync` for hooks and for MCP servers `mcp.jsonc` lists, `runtime` for Codex `projects` and `tui.model_availability_nux`, `none` for an MCP server nobody lists, and otherwise `client-layer`. It changes nothing on the machine.

Source: inferred by agent (AES consolidation plan item 9; basis in Purpose above)

#### Scenario: every-setting-has-an-owner

- **WHEN** the settings hold a key client-settings owns, a seeded `model`, hooks, an unowned key, a listed and an unlisted MCP server, plugins and marketplaces inside and outside client-settings, and Codex trust records
- **THEN** each entry carries the matching owner

### Requirement: owned-settings-hold-no-value

A setting or marketplace owned by `client-layer` SHALL carry its value; every other entry SHALL carry only its owner. A plugin entry SHALL carry its version and commit, never a value.

Source: inferred by agent (AES consolidation plan item 9; basis in Purpose above)

#### Scenario: owned-settings-hold-no-value

- **WHEN** the manifest is built
- **THEN** only `client-layer` settings and marketplaces have a `value`

### Requirement: no-secret-values-are-written

The manifest SHALL never hold a value whose key name looks like a credential (token, secret, password, API key, bearer, auth, credential, cookie, header) or whose text looks like one (a known token prefix, or a long run of letters and digits that is not a path); it SHALL write `<withheld: name only>` instead. MCP servers SHALL be recorded by name only. The home folder SHALL be written as `{{HOME}}`.

Source: inferred by agent (AES consolidation plan item 9; basis in Purpose above)

#### Scenario: no-secret-values-are-written

- **WHEN** a setting, a Codex table or an MCP server's environment or headers hold a token-shaped value, and a setting holds a path under the home folder
- **THEN** the token does not appear in the manifest, and neither does the home folder's path

### Requirement: disk-is-compared-with-the-manifest

`check` SHALL rebuild the manifest in memory and compare it with the saved one (default `~/code2/aes-config/client-layer.yaml`), printing counts of same, differ (owner or recorded value changed), missing (in the manifest, not on disk), unrecorded (on disk, not in the manifest) and plugins whose version or commit moved, and naming each one that is not the same. It SHALL exit 1 when any entry differs or is unrecorded, or when there is no saved manifest; missing entries and moved plugin versions do not fail it (a clean machine lacks settings until they are applied, and plugins update themselves). The value of a setting another owner holds is that owner's check to compare.

Source: inferred by agent (AES consolidation plan item 9; basis in Purpose above)

#### Scenario: disk-is-compared-with-the-manifest

- **WHEN** an unowned setting changes, one is removed and a new key appears; separately, an owned setting changes and a plugin version moves
- **THEN** the first case prints differ 1, missing 1, unrecorded 1 and exits 1; the second exits 0 and reports the moved version; with only a removed key it exits 0

### Requirement: client-manifest-output-is-stable

The manifest SHALL carry no timestamp and SHALL list entries in sorted order, so an unchanged machine produces the same bytes.

Source: inferred by agent (AES consolidation plan item 9; basis in Purpose above)

#### Scenario: client-manifest-output-is-stable

- **WHEN** `build` runs twice on unchanged settings
- **THEN** the two outputs are identical and keys are sorted

### Requirement: every-unit-has-a-source

`scripts/machine_manifest.py build` SHALL write one entry per unit name, sorted by name, covering every `*.timer`, `*.service`, `*.path`, `*.socket` and `*.slice` file and every `*.d/*.conf` drop-in in the unit folder. Each file SHALL carry a source: for a symlink, the target's repository (`owner/name` from its origin remote, or `no-remote`), its path inside the repository and whether it is tracked and committed; for a file `scripts/timers.py` generated, `job-list` with the job name; otherwise `local-only`. Enabled state SHALL be read with `systemctl --user is-enabled`; the script changes nothing on the machine.

Source: inferred by agent (AES consolidation plan item 6, Decision 25 A; commit 8a625661d, 2026-11-16; spec Purpose)

#### Scenario: every-unit-has-a-source

- **WHEN** the unit folder holds a symlink into a git repository, a generated job, a regular file and drop-ins
- **THEN** every file in the manifest has a source of the matching kind, and a timer drop-in's schedule override is reflected

### Requirement: local-only-units-are-reported

`check` SHALL rebuild the manifest in memory, list every `local-only` file, print the count, and exit 1 when there is any. A `local-only` file whose copy in the units repository (`--units-repo`, default as `check-units`) is byte-identical, and a link to `/dev/null` (a mask) whose recorded `NAME.symlink` target is also `/dev/null`, SHALL instead be listed and counted under "(e) local-only files and links with an identical copy in the units repository", which does not fail the check. A file with no copy or a differing copy, a link whose recorded target differs, a link to any other file outside git (its record restores the link, not the file), and every file when the units repository folder does not exist, SHALL be reported and fail as before.

Source: inferred by agent, from the AES consolidation plan row 11 ("Before item 11", step 7: `check` and `check-units` exit 0) and item 6 slice 2 (the units repository restores these files).

#### Scenario: local-only-units-are-reported

- **WHEN** a unit or drop-in file is a regular file not generated from the job list
- **THEN** `check` names it under "local-only files, lost on a clean machine" and exits 1

#### Scenario: identical-copies-do-not-fail

- **WHEN** every local-only file has a byte-identical copy in the units repository and a `/dev/null` link has a matching `.symlink` record
- **THEN** `check` lists them under (e), reports (a) and (b) as 0 and exits 0; removing or changing one copy, changing the recorded link target, or pointing at a missing units repository makes it exit 1

### Requirement: missing-or-untracked-target-is-reported

`check` SHALL list each symlink whose target is missing, outside any git repository, not tracked, or changed and not committed; each file in the saved manifest that is no longer on disk; and each file on disk that the saved manifest lacks. It SHALL exit 1 when any list is non-empty and 0 when all are empty.

Source: inferred by agent (AES consolidation plan item 6, Decision 25 A; commit 8a625661d, 2026-11-16; spec Purpose)

#### Scenario: missing-or-untracked-target-is-reported

- **WHEN** a symlink points at a missing file or a file git does not track, or the disk and the manifest differ
- **THEN** `check` names each one and exits 1; a folder with none of these exits 0

### Requirement: machine-manifest-output-is-stable

The manifest SHALL carry no timestamp and SHALL list units and drop-ins in sorted order, so an unchanged machine produces the same bytes and a change shows as a small diff.

Source: inferred by agent (AES consolidation plan item 6, Decision 25 A; commit 8a625661d, 2026-11-16)

#### Scenario: machine-manifest-output-is-stable

- **WHEN** `build` runs twice on an unchanged folder
- **THEN** the two outputs are identical and units are in name order

### Requirement: no-environment-values-are-written

The manifest SHALL record only how many `Environment=` and `EnvironmentFile=` lines a service and its drop-ins have, never their values or paths, and from `ExecStart` only the program and the script path, never other arguments.

Source: inferred by agent (commit 8a625661d, 2026-11-16: "environment values are never written"; the manifest lives in a private repository; spec Purpose)

#### Scenario: no-environment-values-are-written

- **WHEN** a service or drop-in sets a value through `Environment=`, `EnvironmentFile=` or a command argument
- **THEN** that value does not appear in the manifest, and the counts do

### Requirement: repository-copies-can-be-compared

`check-units` SHALL compare each file under the units repository folder (default `~/code2/aes-config/machine-units`, laid out as the unit folder is) with the same path in the unit folder, print counts of same, differ, missing and under-a-symlink files and of recorded symlinks (a `NAME.symlink` file holds the link target text), list the differing ones, and exit 1 when any file or recorded symlink differs. Missing files do not fail it: a clean machine is expected to lack them. It changes nothing.

Source: inferred by agent (AES consolidation plan item 6, Decision 25 A; spec Purpose)

#### Scenario: repository-copies-can-be-compared

- **WHEN** the disk has one identical, one differing and one absent copy of repository files
- **THEN** `check-units` prints one of each in its counts and exits 1; once the differing file matches it exits 0

### Requirement: install-never-deletes-or-writes-through-links

`install-units` SHALL be a dry run unless `--apply` is given, printing what it would install or replace. With `--apply` it SHALL copy only files that are missing or differ, first copying each differing disk file to `~/archive/systemd-units-replaced/<path>-<date>/`; it SHALL never delete a file and SHALL skip, and report, any destination that is a symlink or sits under one. It SHALL run `systemctl --user daemon-reload` only when `--daemon-reload` is also given.

Source: inferred by agent (AES consolidation plan item 6 slice 2 safe-install rules; workspace rule against deleting without asking)

#### Scenario: install-never-deletes-or-writes-through-links

- **WHEN** `install-units` runs without `--apply`, then with it, on a folder holding a differing file, a missing file, a file only on disk and a drop-in folder that is a symlink
- **THEN** the first run writes nothing; the second backs up and replaces the differing file, installs the missing one, leaves the disk-only file and the symlinked folder untouched

### Requirement: every-script-outside-git-has-a-record

The manifest SHALL carry a hand-written `scripts` list, one record per script a unit (or a Windows scheduled task) runs that is in no git repository, each with its original `path` and a `kind`: `copied` (a verbatim copy at `copy`, relative to the configuration repository), `repo-file` (byte-identical to `repo_path` in the recorded `checkout`, optionally `refresh: each-run` when the unit re-extracts it before running), `installed-tool` (the package and version that provide it) or `missing` (gone from disk, with the reason). `build --out FILE` SHALL keep the `scripts`, `windows_layer` and `other_machines` sections of the FILE it replaces unchanged. `check` SHALL list under "(f) scripts the units run that are in no git repository and have no `scripts` record" every unit script outside git whose path is not under `/usr/`, `/bin/`, `/sbin/` or `/lib/` and has no record, and exit 1 when there is any.

Source: inferred by agent, from the AES consolidation plan item 6 ("Still open: 15 scripts the units run are in no git repository"). Inferred by agent: exempting operating-system programs, which their package manager restores.

#### Scenario: every-script-outside-git-has-a-record

- **WHEN** a unit runs a script outside git that has a `scripts` record, and `build --out` rewrites the manifest
- **THEN** `check` reports (f) as 0, the rebuilt file still holds `scripts` and `windows_layer`; removing the record makes `check` name the script under (f) and exit 1; a program under `/usr/` is never listed

### Requirement: script-copies-can-be-compared-and-installed

`check-scripts` SHALL compare each `scripts` record with its source without changing anything: a `copied` script with its copy, a `repo-file` with `git show <ref>:<repo_path>` (ref default `origin/main`) in its checkout, and report presence for `installed-tool` and `missing` records. It SHALL exit 1 when a copy differs or is missing from the configuration repository, or a repository file differs or cannot be read; a difference for a `refresh: each-run` record is reported as stale and does not fail; a script absent from disk does not fail. `install-scripts` SHALL be a dry run unless `--apply` is given; with it, it SHALL copy each `copied` script that is missing or differs to its path, keeping the file's mode, first copying a differing disk file to `~/archive/machine-scripts-replaced/<path>-<date>/`; it SHALL never delete a file, never install another kind, and skip, and report, any path that is a symlink or sits under one.

Source: inferred by agent, from the AES consolidation plan item 6 and the safe-install rules of `install-units` (slice 2).

#### Scenario: script-copies-can-be-compared-and-installed

- **WHEN** a copied script and an installed repository file match their sources, then each is changed, then the record is marked `refresh: each-run` and the copy removed
- **THEN** `check-scripts` exits 0, then exits 1 naming both, then reports the repository file as stale and the copy as missing; `install-scripts` writes nothing without `--apply`, backs up and replaces the changed script with `--apply`, and skips a path under a symlink

### Requirement: Each job in the list becomes a service and a timer unit

`scripts/timers.py` SHALL turn each job (name, description, reason, command, schedule) into a `<name>.service` and a `<name>.timer` file. It SHALL refuse a list in which a job has no reason or no command, a repeated or malformed name, or a key it does not know.

Source: Brian, 2026-11-16: "does it make snese to again make this a configuration thing that aes handles timers thorugh a configuration?" (this spec's Purpose; Decision 21; commit 0e0698283)

#### Scenario: jobs-become-units

- **WHEN** a list holds a job with a command and a schedule
- **THEN** the rendered service runs that command as a oneshot and the rendered timer carries that schedule

#### Scenario: incomplete-job-is-refused

- **WHEN** a job has no `why`, a duplicate name, or an unknown key
- **THEN** loading the list fails and names the job

### Requirement: Installing never deletes

`install` SHALL copy each installed file it replaces into a timestamped backup folder before writing, SHALL write only files whose content differs, and SHALL run `systemctl --user daemon-reload` after writing.

Source: inferred by agent (timer-config spec Purpose, commit 0e0698283, 2026-11-16; workspace rule against deleting without asking)

#### Scenario: install-backs-up-first

- **WHEN** an installed unit differs from the rendered one
- **THEN** the old file is in the backup folder, the new file is installed, and daemon-reload ran once

#### Scenario: install-never-writes-through-a-link

- **WHEN** an installed unit is a symbolic link to a file in some repository
- **THEN** the link's target text and the file's content are in the backup folder, the link itself is replaced by a regular file, and the file the link pointed at is unchanged

### Requirement: settings-come-from-config

The owner and the fallback concern repository SHALL come from the environment or from `graph-config.yaml` beside the project graph, and a missing value SHALL stop the run with a message naming where to set it.

Source: inferred by agent (port of Project Meta scripts/failed_unit_watch.py, commit 9913ab74e, 2026-11-16, "owner and concern repo from config"; spec Purpose)

#### Scenario: settings-come-from-config

- **WHEN** neither the environment nor `graph-config.yaml` names an owner
- **THEN** the script exits with "no owner named" and files nothing

### Requirement: issue-body-carries-one-line-not-the-log

A concern body for a failed unit or a down Healthchecks.io check SHALL carry one line from the unit's journal, the newest
entry the job itself printed (its `SYSLOG_IDENTIFIER` is not `systemd`), or systemd's own newest entry when the job printed
nothing, with no host name or process id, passed through `public_text.redact`; and the command that shows the full log on
the machine that ran it. It SHALL NOT carry a block of journal lines.

Source: Brian, 2026-11-17: "make AES's own public issue bodies carry only the first error line and a pointer to the private log path ... and redact home paths/addresses."

#### Scenario: issue-body-carries-one-line-not-the-log

- **WHEN** a unit's journal holds systemd's start line, the job's line `could not read the Windows user name` and systemd's failure lines
- **THEN** the body holds `could not read the Windows user name` and `journalctl --user -u <unit>`, and neither systemd's lines nor the host name

### Requirement: ssh-host-alias-remotes-find-their-repository

`repo_from_remote` SHALL read the owner and repository from an SSH remote whose host is `github.com-<alias>` as well as
`github-<alias>` and `github.com`.

Source: inferred by agent: `brent-fdot-feed.service` runs from a checkout whose remote is `git@github.com-personal:BrianMills2718/brent-chatgpt.git` and its concern went to the fallback repository (AES #945, 2026-11-17).

#### Scenario: ssh-host-alias-remotes-find-their-repository

- **WHEN** the remote is `git@github.com-personal:BrianMills2718/brent-chatgpt.git`
- **THEN** the repository is `BrianMills2718/brent-chatgpt`

### Requirement: needs-you-comes-first

`scripts/hub_page.py` SHALL put the "Needs you" section first. It SHALL hold only what the owner must decide or do, each listed once: the open issues labelled `waiting_label` in the configured owners' repositories and the open issues in `concern_repo` labelled `needs_human_label`, less the waiting issues that a quiet label, an FYI rule or Broken services takes. An issue carrying a label under `quiet_issue_labels` SHALL be shown with its reason and not counted. Issues SHALL be sorted by labels, fixed title prefixes and links only, never by reading what the words mean. Every colour SHALL come with a word, using blue, orange and grey only, and the page SHALL be readable at phone width. The page SHALL say how often it is rebuilt (the `refresh` setting), or that it is rebuilt only when someone runs it.

Source: Brian, 2026-11-16 ("i approve 7 tight": only significant items go to him) and 2026-11-17 (the hub-page brief: he does not want to decide high-confidence or low-significance items; AES #926, #927)

#### Scenario: needs-you-comes-first

- **WHEN** the sources hold one waiting decision, a records ask with no FYI rule, records notices, a failing unit's own issue, a shared cause's issue, an issue with a quiet label and one AES concern
- **THEN** Needs you is the first section and counts 3 (the decision, the records ask and the concern), and names the quiet issue with its reason

### Requirement: an-unread-source-is-not-checked

A source that cannot be read, or a label that does not exist in `concern_repo`, SHALL be shown as "Not checked" with the reason, never as none or 0.

Source: inferred by agent (the old front page's rule front-page/a-source-that-cannot-be-read-is-not-checked)

#### Scenario: an-unread-source-is-not-checked

- **WHEN** systemctl or the issue search fails, or the needs-human label is missing
- **THEN** that group shows "Not checked" and the heading says how many sources were not checked

### Requirement: what-changed-since-the-last-run

"What changed" SHALL name the items under Needs you and Broken services that are new and those cleared since the previous run's `hub.json` on the data branch, comparing every section so an item that only moved section is neither, skipping any item whose source was not read on either run, and SHALL list the pull requests merged into `concern_repo` in the last day.

Source: inferred by agent (basis in Purpose above); the cross-section comparison follows Brian, 2026-11-17 (the hub-page brief)

#### Scenario: what-changed-since-the-last-run

- **WHEN** a failed unit appeared and another went away since the last run, or the previous run listed records notices and failed units under Needs you
- **THEN** the first is listed as new and the second as cleared; items that only moved section are neither; an unread source clears nothing

### Requirement: links-to-each-source-page

The page SHALL link every page listed under `links`, each with what it shows.

Source: inferred by agent (basis in Purpose above)

#### Scenario: links-to-each-source-page

- **WHEN** the settings list source pages
- **THEN** each one is linked from the page

### Requirement: page-goes-to-a-private-data-branch

The page and `hub.json` SHALL be committed only to `data_branch` of `repo` (never main, never AES), through the configured SSH alias; a missing setting SHALL stop the run with exit 2. Each run SHALL append every command with its exit status and time to one log per day.

Source: inferred by agent (basis in Purpose above; publish route of project-graph-refresh/page-goes-to-data-branch)

#### Scenario: page-goes-to-a-private-data-branch

- **WHEN** the page changed
- **THEN** the push names only the data branch, and settings without `repo` stop the run

### Requirement: broken-services-grouped-by-cause

Failed systemd user units, except those under `quiet_units`, SHALL be shown in a "Broken services" section after Needs you and not counted in it. Units and issues that a `shared_causes` entry names SHALL be grouped under that cause, shown only when one of them is present; every other unit SHALL be its own cause with the reason and start date from the failing-jobs page (`failures_file`), or a statement that the reason was not checked. A waiting issue that is a failing unit's own issue (the failing-jobs page's `issue_url`) or that a shown cause names SHALL be listed there once and not under Needs you.

Source: Brian, 2026-11-17 (the hub-page brief: "failed services move to their own section 'Broken services' with the root cause grouped ... and NOT counted in Needs you"; "fix the duplicate counting ... by listing once")

#### Scenario: broken-services-grouped-by-cause

- **WHEN** three units fail, two of them named by one shared cause with an issue, the third with its own issue, and a quiet unit fails
- **THEN** Broken services says 3 services, 2 causes; each issue appears once on the page; the quiet unit is shown with its reason

### Requirement: records-updates-are-for-information

A waiting issue that carries the label of an `fyi_rules` entry and whose title starts with that entry's prefix SHALL be shown under "FYI: records updates", grouped by rule, label and repository, with the rule stated on the page, and not counted under Needs you.

Source: Brian, 2026-11-17 (the hub-page brief: exclude records status notices "by a label or explicit title rule in config, not regex on prose meaning")

#### Scenario: records-updates-are-for-information

- **WHEN** three issues carry the records label with the prefix, in two repositories, and a fourth records issue has another label
- **THEN** FYI lists 3 in two groups and the fourth stays under Needs you

### Requirement: approvals-are-a-footer-count

The requirements an agent inferred, read from `approvals_file`, SHALL be shown only as a count in the page footer, with the date of the data, the words "Not shown: no significance field", and a link to the oversight page; none SHALL be listed under Needs you while the data has no field marking which are significant.

Source: Brian, 2026-11-17 (the hub-page brief: approvals "only the significant ones ... if the data has a significance marker; otherwise show 'not shown: no significance field' and the total as a count in a footer")

#### Scenario: approvals-are-a-footer-count

- **WHEN** the oversight data holds an inferred requirement in two checkouts
- **THEN** the footer counts 1, says no significance field, and no approval is listed

### Requirement: moved-issues-are-matched-by-concern-key

The hub SHALL read each waiting issue's concern key from the `<!-- concern-key: K -->` marker in its body, and SHALL treat it as equivalent to a label or issue reference: an issue whose key is under `quiet_concern_keys` is quiet; an `fyi_rules` entry matches an issue whose key starts with its `concern_key_prefix` (with its title prefix); a `shared_causes` entry gathers issues whose key it lists under `concern_keys`; a failing unit's own issue is also the one whose key is `failed-unit:<unit>`.

Source: Brian, 2026-11-17 (the hub-page brief); the key replaces labels and numbers that a move between repositories drops (observed 2026-11-17, project-meta to code2-workspace)

#### Scenario: moved-issues-are-matched-by-concern-key

- **WHEN** the waiting issues have moved to another repository with no labels, each with its concern key
- **THEN** the records notice is FYI, the usage issue is quiet, the unit's issue and the credit issue are under Broken services, and the records ask with no title prefix stays under Needs you

### Requirement: agent-work-is-not-needs-you

A waiting issue carrying a label under the optional `agent_labels` setting (label to reason), and not taken by a quiet label or by Broken services, SHALL be shown in an "Agent work" section after Broken services with that reason, and SHALL NOT be counted under Needs you. The issue SHALL be in the run's seen items, so moving into or out of Agent work is neither new nor cleared. Without the setting, Needs you is unchanged.

Source: Brian, 2026-11-16 ("i approve 7 tight": only significant items go to him), applied by the coordinator's Batch A brief of 2026-11-17 (an issue labelled `owner:agent` is not Brian's; sort by label, not by number)

#### Scenario: agent-work-is-not-needs-you

- **WHEN** a waiting issue carries the `owner:agent` label and `agent_labels` names that label
- **THEN** it is listed under Agent work with the reason, Needs you does not count it, and without the setting it stays under Needs you
