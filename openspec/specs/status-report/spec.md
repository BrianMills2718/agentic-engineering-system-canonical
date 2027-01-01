# Revision-Bound Status & Coverage Report

## Purpose

Reports which requirements are implemented, tested, and passing at the current commit, and writes `docs/status.md`.

## Requirements

### Requirement: The docs site shows coverage at its commit

`lockstep check project` SHALL write `docs/status.md` in a repository with a `docs/` folder and recognized OpenSpec requirements, listing every requirement and scenario with the state `lockstep status` gives when no test run is recorded, and `--check` SHALL fail when the page is stale, except that when git ignores `docs/status.md` the page is build output and `--check` SHALL not report it.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). Inferred by agent, 2026-11-21 (code2-template#37, clean-home milestone run): an ignored page is build output, so parallel plans do not conflict on it. Brian, 2026-11-23, "i approve" to the page staying at `docs/status.md` rather than the wiki (DESIGN.md:47), listed in back-on-design slice 3

#### Scenario: Status page lists every requirement with its coverage state

- **GIVEN** a repository with `docs/`
- **WHEN** `project` runs
- **THEN** `docs/status.md` lists every requirement and scenario with its state

#### Scenario: Stale status page fails the check

- **GIVEN** a test is added after the page was written
- **WHEN** `project --check` runs
- **THEN** it names `docs/status.md`

#### Scenario: An ignored status page is not reported stale

- **GIVEN** a repository whose `.gitignore` lists `docs/status.md`, and a test added after the page was written
- **WHEN** `project --check` runs
- **THEN** it does not name `docs/status.md`, and `project` still rewrites the page

### Requirement: Status links each requirement to its code and tests

`lockstep status` SHALL list, for each requirement, the symbols whose docstrings implement it with each symbol's `file:line`, and for each scenario, the tests marked with its ID, recomputed from the repository on every run, as a table, as JSON (`--json`) or as the Markdown page (`--md`). `lockstep check project` SHALL write `docs/links.json` in a repository with a `docs/` folder and recognized OpenSpec requirements: a `version` and a list of `nodes`, each with `id`, `type` (`capability`, `requirement`, `scenario`, `test`, `file`, `symbol`, `plan`, `quote` or `decision`), `title`, `file`, `line` and `links` (the IDs of the nodes it points to: capability to its requirements, requirement to its scenarios and implementing symbols, scenario to its tests, symbol and test to their file, plan to the IDs on its `Closes:` line, quote to the ID in its `lockstep quote` marker, decision to the files, folders, requirements and capabilities its `Governs:` line names), and `--check` SHALL not report the file when git ignores it. A `plan` node SHALL be written for the active task plan, each other plan in `docs/plans/` and each active or archived OpenSpec change proposal with a `Closes:` line, with `state` `active` or `archived`; a `quote` node, with ID `<file>:<line>`, for each quote marker, with `state` from the trace check; an ID either names that no node has SHALL be listed in its `unknown` field, not in `links`. Each requirement node SHALL carry `source`, the text of its `Source:` line, and `source_kind`, as the sources check classifies it. A `decision` node, with ID `decision/<file stem>`, SHALL be written for each record in `docs/decisions/`, with `status`, `superseded_by`, `source`, `source_kind` and `governs` (every `Governs:` target as written); a path target SHALL also be a `file` node.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

Source: Brian, 2026-11-23: "isnt there like a file that has how everythign is linked to everythign else like how capabilities link to fils link to successc riteria"; plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/linked-chain-core-2026-11-23.md

Source: Brian, 2026-11-23: "i approve" (decision -> requirement or code links that the hook hands over, read from lines that already exist); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: Status lists implementers and tests

- **GIVEN** a requirement with an implementer and a marked test
- **WHEN** `lockstep status` runs
- **THEN** both appear, and a RESULT line ends the output

#### Scenario: The link file lists the whole chain

- **GIVEN** a requirement with an implementing function and a scenario with a marked test
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` holds the capability, requirement, scenario, test, symbol and both files as nodes, linked capability to requirement to scenario to test, and requirement to symbol to file with its line

Source: Brian, 2026-11-23: "i approve" (reading the existing `Closes:`, `Source:` and quote lines into `links.json`); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: The link file reads plans, sources and quotes

- **GIVEN** a plan and an archived change proposal with `Closes:` lines, a document with a quote marker, and a requirement with a `Source:` line
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` has an active and an archived `plan` node and a `quote` node linking to the IDs they name, and the requirement node carries its source and its source kind

#### Scenario: The link file lists decisions and what they govern

- **GIVEN** decision records with `Governs:` lines naming a file, a folder, a capability and a rule ID, one of them superseded
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` has a `decision` node for each, linking to the file, folder and capability nodes, with its status, successor, source and every target as written

### Requirement: Status reads test results from this revision

`lockstep status` SHALL mark a scenario passing, failing or skipped only from a test-result file recorded at the current commit with a clean tree, or recorded on working files whose git tree equals the current commit's tree when nothing is uncommitted now, and SHALL mark it `not run at this revision` otherwise. `make check` SHALL record that git tree in `.code2check/run.json` as `tree`, through `lockstep record-tree`, after its last step that rewrites files and also when a test fails: the tree of the tracked files and the untracked files git does not ignore, as they are on disk, built in a temporary index so that the repository's own index is not changed. `lockstep record-tree` SHALL record nothing and exit 1 when there is no run record from `make check`, or its test-result file is older than that record.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). Brian, 2026-11-27 18:50: "Pass or fail only appears after make check on that exact commit, and it isn't written back into this page". The tree rule is inferred by agent from the 2026-11-28 isolated Haiku run on a fresh copy (commit 1fcf203), which ran `make check`, committed exactly what it tested, and was told its results were recorded with uncommitted changes.

#### Scenario: Results from this revision set pass and fail

- **GIVEN** results recorded at HEAD on a clean tree
- **WHEN** `lockstep status` runs
- **THEN** scenarios are passing or failing as recorded

#### Scenario: Results from another revision are not used

- **GIVEN** results recorded at an older commit
- **WHEN** `lockstep status` runs
- **THEN** scenarios are `not run at this revision`

#### Scenario: Results tested on the files that were then committed are used

- **GIVEN** results recorded with uncommitted changes, with the tree of those working files, and those files then committed unchanged
- **WHEN** `lockstep status` runs
- **THEN** scenarios are passing or failing as recorded, and the note says the tested tree matches the commit
- **AND** after one more edit to a tracked file, scenarios are `not run at this revision`

#### Scenario: Recording the tested tree leaves the index alone

- **GIVEN** a repository with a staged change, an unstaged change and a new untracked file
- **WHEN** `lockstep record-tree` runs
- **THEN** `.code2check/run.json` keeps its `commit` and `clean` and gains `tree`, which equals the tree of a commit of all three files, and `git diff --cached` is the same as before

### Requirement: A plan closes requirement ids only when they pass

`lockstep status` SHALL read the `Closes:` line of each plan and OpenSpec change and report each listed ID that is unimplemented, untested or not passing as open for that plan. It SHALL give a requirement or scenario the state `changed, not archived` when an active change's spec delta holds text for it that differs from the spec's (runs of whitespace counting as one space), whatever its tests' results, and SHALL report it as open for a plan that lists it.

A linked requirement without scenarios SHALL stay `unverified`. A scenario with an example table and passing tests SHALL stay `unverified` until every example has matching current execution evidence. A failed example SHALL prevent passing. Status and links SHALL recognize the configured task plan (default `docs/planning/task-plan.md`) with an explicit `Closes:` line when it changed on this branch and no changed active OpenSpec proposal takes precedence.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). The `changed, not archived` state: Brian, 2026-11-17: "if there is a change in the nromative docuemtnation then ... the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842); its name and rule are inferred by agent.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (AES dialogue and delivery audit).

#### Scenario: Missing scenarios or example evidence keep plans open

- **GIVEN** a requirement linked to code but lacking scenarios, or passing tests with a partially exercised example table
- **WHEN** the report computes open work
- **THEN** it keeps the requirement open until tests pass and all required outputs match

#### Scenario: Status follows the current branch task plan

- **GIVEN** a retained task plan on main and a changed plan on a feature branch
- **WHEN** status and links discover plans
- **THEN** only the changed task plan contributes explicit links, giving priority to a changed OpenSpec proposal

#### Scenario: Open ids of a plan are listed

- **GIVEN** a plan closing an ID that fails and an ID that does not exist
- **WHEN** `lockstep status` runs
- **THEN** both are listed as open with their state

#### Scenario: A requirement reworded in an active change is open, not passing

- **GIVEN** a requirement with an implementer and a passing test, and an active change whose spec delta gives it a different statement and whose proposal lists it on its `Closes:` line
- **WHEN** `lockstep status` runs
- **THEN** the requirement's state is `changed, not archived` and the plan lists it as open

### Requirement: Links show planned files and exports

In a repository whose `lockstep.yaml` has `layout:` rows, `docs/links.json` SHALL hold a `file` node for each row's path and a `symbol` node for each declared export, each with `state` `planned` when the file (or, for an export, the top-level function or class of that name in the file) does not exist yet and `exists` when it does. A row's `file` node SHALL link to the requirements the row implements and to its test files; an export's `symbol` node, with ID the file's module path and the export name, SHALL link to the file. An implementer found in a comment line (no Python symbol) SHALL link its requirement to the `file` node directly.

Source: Brian, 2026-11-23: "i approve", item (c) of `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`; `docs/architecture/LOCKSTEP.md:23-26` (requirement, file and symbol are one chain); plan `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md`, step 4.

#### Scenario: A planned file that does not exist yet is shown as planned

- **GIVEN** a layout row for `src/pkg/new.py` implementing `core/do-the-thing`, with tests `tests/test_new.py` and export `make() -> int`, and no such file
- **WHEN** the links are built
- **THEN** node `src/pkg/new.py` has type `file`, state `planned` and links to `core/do-the-thing` and `tests/test_new.py`, and node `pkg.new.make` has type `symbol`, state `planned` and links to `src/pkg/new.py`

#### Scenario: A laid-out file with its export is shown as existing

- **GIVEN** the same row and `src/pkg/new.py` defining `def make() -> int`
- **WHEN** the links are built
- **THEN** both nodes have state `exists`
