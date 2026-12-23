# Generated Capability Wiki & File Catalog

## Purpose

Builds the generated capability detail pages and file catalog (`docs/generated/wiki/` and `docs/generated/files.md`, or legacy `generated/`): renders per-capability pages, pre-code contract indexes, reachability checks, and file-local summaries.

## Requirements

### Requirement: A layout repository generates one wiki page per capability

In a repository with `lockstep.yaml` whose `lockstep.yaml` says `generated_wiki: true` (with or without a `layout:` section), `lockstep check project` SHALL write `<generated_dir>/wiki/index.md` (`docs/generated/wiki/index.md` by default, or `generated/wiki/index.md` when `generated_dir: generated` is set or an existing legacy `generated/` directory is present without `docs/generated/` or `docs/INDEX.md`), with one line per OpenSpec capability (its summary and a link to its page), a `## Pre-code contracts` section listing discovered pre-code contract files (architecture/UML diagrams such as `*.c4`/`*.puml`/`*.mmd`, `docs/GOAL.md`, `docs/architecture/GOAL.md`, `docs/architecture/arc42.md`, `docs/UI_MODEL.md`, `docs/REVIEW_BRIEF.md`, files under `docs/model/`, `schemas/`, `docs/schemas/`, `human-facing/`, semantic-spectrum/domain-model files under `docs/`, and non-normative `research/` synthesis pages excluding `research/raw/` and `README.md`, with one-line file-local summaries and relative links and zero duplicated prose), and `<generated_dir>/wiki/<capability>.md` for each capability; when `file_index: true` is set, it SHALL also write `<generated_dir>/files.md` (`docs/generated/files.md` by default) from file-local metadata without requiring `layout:`. Each capability page SHALL be purely navigational: it SHALL link to `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list a one-line summary (first sentence of the requirement text, without copying subsequent paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose docstrings implement it with their `file:line`, each scenario with the tests tagged with its ID, and the requirement's coverage state (unimplemented, untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the same in every checkout; `lockstep status` gives pass or fail. A page for a capability that no longer exists SHALL be removed.

Source: Brian, 2026-12-23: "ok do that" (default generated wiki and file catalog under `docs/generated/` with backward-compatible `generated/` fallback); earlier Brian, 2026-12-06, 2026-12-02, and 2026-11-27.

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a repository with `lockstep.yaml` setting `generated_wiki: true` (with or without `layout:`), a multi-sentence requirement implemented by a function and a scenario with a tagged test
- **WHEN** `lockstep check project` runs (with default `docs/generated/` and separately with `generated_dir: generated`)
- **THEN** `docs/generated/wiki/index.md` (or `generated/wiki/index.md` when configured) has one line for the capability and its page links to the owning spec, shows only a one-line requirement summary (not later sentences or paragraphs), lists deduplicated implementing `file:line` links, the test, and coverage state

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `generated/wiki/` folder is written

#### Scenario: Generated wiki index links pre-code contracts without duplicating prose

- **GIVEN** a repository with `generated_wiki: true` containing a LikeC4 diagram (`docs/architecture/model.c4`), a schema (`schemas/item.json`), a `human-facing/ui-model.md` contract, and a `research/landscape.md` synthesis page
- **WHEN** `lockstep check project` runs
- **THEN** `docs/generated/wiki/index.md` contains a `## Pre-code contracts` section linking each file relative to `docs/generated/wiki/` with a one-line file-local summary and passes `wiki_reach`

### Requirement: Project check fails on stale or unreachable wiki pages

`lockstep check project --check` SHALL name each `<generated_dir>/wiki/` page (`docs/generated/wiki/` by default, or `generated/wiki/` when configured/legacy) that differs from what would be written, and SHALL exit 1. It SHALL also report each generated page that is more than two links from the index or whose link has no summary beside it, and exit 1.

Source: Brian, 2026-12-23: "ok do that" (default generated wiki under `docs/generated/wiki/` with legacy `generated/wiki/` fallback); earlier Brian, 2026-11-27.

#### Scenario: A stale page fails the check

- **GIVEN** committed generated pages under `docs/generated/wiki/` and a test added after
- **WHEN** `lockstep check project --check` runs
- **THEN** it names the capability page and exits 1, and it writes nothing

### Requirement: A generated wiki shows test results at this checkout

In a layout repository whose `lockstep.yaml` says `generated_wiki: true` and whose git ignores `<generated_dir>/wiki/results.md` (`docs/generated/wiki/results.md` by default, or `generated/wiki/results.md` when configured/legacy), `lockstep check project` SHALL write that page with every requirement and scenario and the state `lockstep status` gives them (passing, failing, skipped, not run at this revision, untested, unimplemented), a line naming the commit the test results are from or why no results were used, and each plan or change whose `Closes:` IDs are not all passing with those IDs. `--check` SHALL NOT report the page and a run SHALL NOT remove it. When git does not ignore the path the page SHALL NOT be written. The committed index SHALL name the page on one line without linking to it.

Source: Brian, 2026-12-23: "ok do that" (place git-ignored results page under `<generated_dir>/wiki/results.md`); earlier Brian, 2026-11-27.

#### Scenario: Results at this commit show on the page

- **GIVEN** a layout repository with `generated_wiki: true`, the results page (`docs/generated/wiki/results.md`) ignored by git, and test results recorded at HEAD on a clean tree
- **WHEN** `lockstep check project` runs
- **THEN** `docs/generated/wiki/results.md` names that commit and shows a passing scenario as passing and a failing one as failing, and lists the plan that closes the failing ID

#### Scenario: Results from another commit are not used

- **GIVEN** the same repository with results recorded at an older commit
- **WHEN** `lockstep check project` runs
- **THEN** the page says the results are from the older commit and shows the tested scenarios as not run at this revision

#### Scenario: The page is build output

- **GIVEN** the same repository after `lockstep check project` wrote the page
- **WHEN** the results change and `lockstep check project --check` runs
- **THEN** it does not name `docs/generated/wiki/results.md`, and a run of `lockstep check project` keeps the page; without the ignore entry no page is written
