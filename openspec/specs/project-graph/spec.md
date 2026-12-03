# project-graph Specification

## Purpose

Workspace project-graph configuration, dependency scanning, refresh, sync, taxonomy, activity snapshots, and map checks.

## Requirements

### Requirement: The checks read the graph and owner from the person's own files

`md_file_cap.py` SHALL read the project graph from the `PROJECT_GRAPH` environment variable, else from `~/code2/aes-config/PROJECT_GRAPH.json`, and the GitHub owner to check from `PROJECT_GRAPH_OWNER`, else from `owner:` in `graph-config.yaml` beside the graph. It SHALL exit with a message naming both when no owner is set, and SHALL NOT assume a default owner.

Source: Brian, 2026-11-16: "the project graph is somethign that is cofnigruable for aes. so that is basically my specific configuration" (this spec's Purpose; commit 45c2e3a0c)

#### Scenario: owner-from-config

- **WHEN** a graph folder holds `graph-config.yaml` with `owner: someone` and no environment override
- **THEN** only graph entries whose GitHub owner is `someone` are checked

#### Scenario: no-owner-fails-loudly

- **WHEN** neither the environment variable nor the settings file names an owner
- **THEN** the run exits with a message naming `PROJECT_GRAPH_OWNER` and the settings file path

### Requirement: graph-from-config

The scan SHALL read the graph named by `--project-graph`, else `PROJECT_GRAPH`, else `~/code2/aes-config/PROJECT_GRAPH.json`, resolved when the scan runs; a missing graph SHALL stop the run (exit 2) naming where to put it. The capability registry SHALL be optional (`--capability-registry` or `CAPABILITY_REGISTRY`); without one the known_consumers check is skipped and the report says so.

Source: inferred by agent (port of Project Meta scripts/check_capability_consumption.py under the D20 decision, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: graph-from-config

- **WHEN** `PROJECT_GRAPH` names a graph and no registry is named
- **THEN** only `undeclared_project_dependency` findings come back and the text report says the known_consumers check was skipped

### Requirement: undeclared-use-is-found

The scan SHALL report each use of another active record's package, folder or command that the consumer's `depends_on` does not list, with the evidence.

Source: inferred by agent (port of Project Meta scripts/check_capability_consumption.py, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: undeclared-use-is-found

- **WHEN** a record's code imports a package only another record provides
- **THEN** one `undeclared_project_dependency` finding names consumer, provider and the import

### Requirement: write-only-adds

With `--write` the scan SHALL add each undeclared provider to its consumer's `depends_on` and SHALL never remove a hand-written entry.

Source: inferred by agent (port of Project Meta scripts/check_capability_consumption.py, commit d000eb8c8, 2026-11-16; spec Purpose: "--write only adds")

#### Scenario: write-only-adds

- **WHEN** `--write` runs on a record with a hand-written link the scan cannot see
- **THEN** the hand-written link stays and the detected one is appended

### Requirement: step-log

Each step SHALL be timed and appended to one log per day (`project-graph-refresh-YYYY-MM-DD.log`) with its name, command, exit status, seconds and output, in this order: register new repositories, fill `depends_on`, taxonomy check, land the graph, activity snapshot, page, publish. A failed `depends_on` scan SHALL be reported and the run SHALL carry on; any other failed step SHALL stop the run.

Source: inferred by agent (rewrite of Project Meta scripts/project_graph_refresh.py, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: step-log

- **WHEN** a step exits 3
- **THEN** the day's log holds `step=<name> exit=3` and its output, and the run stops with that step named

### Requirement: graph-lands-in-settings-repo

The steps SHALL work on a staging copy of the graph. Only when the copy differs from the live graph after the taxonomy check passes SHALL the job copy it over the live file, commit that one file with the configured `git_identity` and `git push origin HEAD:main` in the settings repository, never through a pull request and never forced. The settings repository SHALL be on main and clean before the run (then `pull --ff-only`) and clean after the commit; otherwise nothing is committed or pushed and the problem is reported, and the page still goes out.

Source: inferred by agent (rewrite of Project Meta scripts/project_graph_refresh.py under the D20 decision that records live in the private aes-config repository, commit d000eb8c8, 2026-11-16)

#### Scenario: graph-lands-in-settings-repo

- **WHEN** a new record was registered and the settings repository is clean
- **THEN** its main gains one commit changing only `PROJECT_GRAPH.json`, authored by the configured identity

### Requirement: page-goes-to-data-branch

The activity snapshot and the page SHALL be rebuilt from the staged graph and pushed to the configured data branch of the page repository (`docs/plans/project_activity.json`, `docs/plans/project-graph.review.html`), never to its main; the data branch starts with no history the first time.

Source: inferred by agent (rewrite of Project Meta scripts/project_graph_refresh.py, commit d000eb8c8, 2026-11-16: page and activity to code2-workspace's data branch)

#### Scenario: page-goes-to-data-branch

- **WHEN** two daily runs publish
- **THEN** the data branch holds exactly those two files in two commits and main is unchanged

### Requirement: failure-opens-one-concern

A run with problems SHALL open (or comment on) the keyed concern `project-graph-refresh` in the configured concern repository through `scripts/concern_issue.py`; a clean run SHALL close it.

Source: inferred by agent (rewrite of Project Meta scripts/project_graph_refresh.py, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: failure-opens-one-concern

- **WHEN** a run ends with a problem
- **THEN** `concern_issue.py open` is called with the configured repository, key `project-graph-refresh` and every required argument

### Requirement: no-push-changes-nothing

With `--no-push` every step SHALL run but nothing SHALL be committed or pushed, the live graph SHALL stay unchanged, and no concern SHALL be opened or closed.

Source: inferred by agent (rewrite of Project Meta scripts/project_graph_refresh.py, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: no-push-changes-nothing

- **WHEN** `--no-push` runs and a new record is registered
- **THEN** the settings repository and the page repository are unchanged and no concern call is made

### Requirement: concern-body-carries-first-lines-and-log-path

The concern body SHALL carry the first line of each problem and the path of the day's log, each passed through
`public_text.redact`, and SHALL NOT carry a step's output beyond that first line.

Source: Brian, 2026-11-17: "make AES's own public issue bodies carry only the first error line and a pointer to the private log path ... and redact home paths/addresses."

#### Scenario: concern-body-carries-first-lines-and-log-path

- **WHEN** a step fails with three lines of output, the second naming a path under the home folder
- **THEN** the body holds the first line and the log path written from `~`, and not the second line

### Requirement: sync-settings-come-from-config

The GitHub owner and accounts, `default_home`, `record_source` (`owner`, `other`) and the per-account `organizations` settings (`home`, `id_prefix`, `tags`, `utility_tags`) SHALL come from `graph-config.yaml` beside the project graph, and a missing value SHALL stop the run (exit 2) with a message naming where to set it, writing nothing.

Source: inferred by agent (port of Project Meta scripts/project_graph_sync.py under the D20 decision that settings are configuration, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: sync-settings-come-from-config

- **WHEN** `graph-config.yaml` has no `default_home`
- **THEN** the script exits 2 naming `default_home`, and the graph file is unchanged

### Requirement: missing-repositories-get-a-record

A non-archived GitHub repository with neither a graph record nor a reason in `workspace_map_extras.yaml` SHALL be reported, and with `--write` SHALL be added as a record built from the settings. When GitHub cannot be read, or a would-be id collides, nothing SHALL be written (exit 1).

Source: inferred by agent (port of Project Meta scripts/project_graph_sync.py, commit d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: missing-repositories-get-a-record

- **WHEN** an Inside-Success repository has no record and no checkout here
- **THEN** its record has id `repo-<name>`, the Inside-Success home path, status `unreviewed`, `source` `local-brian` and the organization's tags

### Requirement: graph-path-is-configured

With no `--project-graph` argument the checker SHALL read the graph named by the `PROJECT_GRAPH` environment variable, else `~/code2/aes-config/PROJECT_GRAPH.json`.

Source: inferred by agent (port of Project Meta scripts/check_project_graph_taxonomy.py under the D20 decision that the graph path is configuration, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: graph-path-is-configured

- **WHEN** `PROJECT_GRAPH` names a graph file and the checker is run with no path argument
- **THEN** it validates that file

### Requirement: records-are-validated

Each record SHALL be checked against the taxonomy (ids, paths, one-liner length, portfolio area, utility tags, cross-references, origin remote) and every violation SHALL be listed.

Source: inferred by agent (port of Project Meta scripts/check_project_graph_taxonomy.py, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: records-are-validated

- **WHEN** a record has a dangling reference, a bad vocabulary value or a mismatched remote
- **THEN** the run reports it and exits 1

### Requirement: hard-errors-block

With `--fail-on hard` only deterministic structural errors SHALL make the run fail; other findings SHALL be counted as measured and not block.

Source: inferred by agent (port of Project Meta scripts/check_project_graph_taxonomy.py, commit d01400338, 2026-11-16; spec Purpose: --fail-on hard)

#### Scenario: hard-errors-block

- **WHEN** a record has a dangling `depends_on` id
- **THEN** `--fail-on hard` exits 1 and lists it under hard errors

### Requirement: never-discards-local-work

The refresh SHALL NOT reset, stash, discard or advance a checkout that is dirty, off its default branch, ahead of or diverged from upstream, or holding a lock receipt, and SHALL report each as non-canonical.

Source: inferred by agent (port of Project Meta scripts/refresh_canonical_checkouts.py, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: never-discards-local-work

- **WHEN** a clone has an uncommitted edit and is behind upstream
- **THEN** it is not advanced and the edit is untouched

### Requirement: graph-sweep-covers-registered-checkouts

`--all-graph` SHALL refresh every shared checkout registered in the graph under $HOME, except checkouts (and repositories nested in them) that a baseline file marks as operated on in place.

Source: inferred by agent (port of Project Meta scripts/refresh_canonical_checkouts.py, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: graph-sweep-covers-registered-checkouts

- **WHEN** the graph registers a plain checkout and an in-place mirror with a nested checkout
- **THEN** only the plain checkout is refreshed

### Requirement: stuck-checkouts-raise-a-concern

Checkouts left alone while at least the threshold behind SHALL open one keyed concern naming each; when none remain the concern SHALL be closed; a failure to route it SHALL fail the run.

Source: inferred by agent (port of Project Meta scripts/refresh_canonical_checkouts.py, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: stuck-checkouts-raise-a-concern

- **WHEN** a dirty checkout is 25 commits behind
- **THEN** one concern is opened in the configured concern repository naming it

### Requirement: checkout-refresh-settings-come-from-config

The concern repository SHALL come from `CONCERN_REPO` or `concern_repo` in `graph-config.yaml` beside the graph, and a missing value SHALL stop the run naming where to set it.

Source: inferred by agent (port of Project Meta scripts/refresh_canonical_checkouts.py under the D20 decision that settings are configuration, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: checkout-refresh-settings-come-from-config

- **WHEN** neither names a concern repository
- **THEN** the run exits naming `CONCERN_REPO` and the file

### Requirement: last-commit-per-checkout

Each project whose checkout exists SHALL show its last commit, branch and uncommitted-file count read from git; a missing checkout SHALL be reported as not on this machine; a failed GitHub lookup SHALL be recorded in the output.

Source: inferred by agent (port of Project Meta scripts/build_project_activity.py, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: last-commit-per-checkout

- **WHEN** the graph holds one real checkout and one path that does not exist
- **THEN** the first row carries its last commit and the second row says it is not on this machine

### Requirement: activity-snapshot-settings-come-from-config

The owner and the map of GitHub accounts to `gh` wrappers SHALL come from `graph-config.yaml` beside the graph (the owner may also come from `PROJECT_GRAPH_OWNER`), and a missing value SHALL stop the run naming where to set it.

Source: inferred by agent (port of Project Meta scripts/build_project_activity.py under the D20 decision that settings are configuration, commit d01400338, 2026-11-16; spec Purpose)

#### Scenario: activity-snapshot-settings-come-from-config

- **WHEN** `graph-config.yaml` names no `github_accounts`
- **THEN** the run exits naming `github_accounts` and the file to put it in

### Requirement: workspace-map-settings-come-from-config

The project graph SHALL be read from `PROJECT_GRAPH` or `~/code2/aes-config/PROJECT_GRAPH.json`; `workspace_map_extras.yaml` and `archive_map_registry.yaml` SHALL be read from beside the graph (`WORKSPACE_MAP_EXTRAS` and `ARCHIVE_MAP_REGISTRY` override); the owner, the GitHub accounts and the concern repository SHALL come from the environment or `graph-config.yaml` beside the graph. A missing file or value SHALL stop the run with a message naming where to put it, and the run SHALL exit 2, not the findings code 1.

Source: inferred by agent (port of Project Meta scripts/workspace_map*.py, commit e529a599a, 2026-11-16: graph, lists and settings from aes-config; spec Purpose)

#### Scenario: workspace-map-settings-come-from-config

- **WHEN** the extras file is not beside the graph and `WORKSPACE_MAP_EXTRAS` is not set
- **THEN** loading stops with a message naming the expected path and `WORKSPACE_MAP_EXTRAS`

### Requirement: undeclared-dependency-is-a-finding

The check SHALL run the dependency scanner (`scripts/check_capability_consumption.py`) over the configured project graph and SHALL report, as an actionable finding, every repository that uses another repository (import, path or command) not listed in its `depends_on`. It replaced the INFO line "dependency scan not ported yet" on 2026-11-16, when the scanner was ported (retirement plan step 4).

Source: inferred by agent (port of Project Meta scripts/workspace_map*.py, commits e529a599a and d000eb8c8, 2026-11-16; spec Purpose)

#### Scenario: undeclared-dependency-is-a-finding

- **WHEN** a graph record's code imports another record's package and its `depends_on` does not list that record
- **THEN** the findings hold "consumer -> provider (evidence)" under the depends_on title, and nothing once the link is declared

### Requirement: alert-once-per-state-change

The alert SHALL open (or comment on) the keyed concern and send one phone message only when the hash of the actionable findings differs from the stored one, stay silent while it is unchanged, and close the concern only when the stored state says it is open. The state files keep the same keys and hash format as Project Meta's.

Source: inferred by agent (port of Project Meta scripts/workspace_map_alert.py, commit e529a599a, 2026-11-16; spec Purpose)

#### Scenario: alert-once-per-state-change

- **WHEN** a run finds a new set of problems and the next run finds the same set
- **THEN** the first run files one concern and sends one message, and the second run files and sends nothing

#### Scenario: clean-run-closes-only-an-open-concern

- **WHEN** a run is clean and the stored state is not open
- **THEN** no close is filed and no message is sent

### Requirement: crash-is-not-a-finding

A crash of the check SHALL exit 2 and print CRASH, so it never looks like an ordinary day with findings (exit 1).

Source: inferred by agent (port of Project Meta scripts/workspace_map*.py, commit e529a599a, 2026-11-16; spec Purpose)

#### Scenario: crash-is-not-a-finding

- **WHEN** the check raises an exception
- **THEN** the wrapper exits 2 and prints "CRASH: workspace check did not finish"

### Requirement: offloaded-archive-entry-is-not-gone

An `archive_map_registry.yaml` entry whose folder is absent from `~/archive` SHALL be reported as gone unless the
entry names, in `offloaded:`, the exact Google Drive tar (a path ending in `.tar.gz`) that holds the folder.
Source: inferred by agent from Brian's 2026-11-17 request to correct the archive registry's missing bare mirrors.

#### Scenario: offloaded-archive-entry-is-not-gone

- **WHEN** a registry entry's folder is absent from `~/archive` and the entry names `offloaded: google_brian:Data/90_Archive/offloaded/archive/202610/x-20261008T000000Z.tar.gz`
- **THEN** the check reports no "gone" finding for it, while an absent entry with no `offloaded:` is still reported as gone
