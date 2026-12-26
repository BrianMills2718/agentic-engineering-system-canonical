# Generated File Catalog & Results Page

## Purpose

Generates the tracked file catalog (`docs/generated/files.md`), optional git-ignored `results.md`, and the Projection Flow Map in `docs/INDEX.md`.

## Requirements

### Requirement: A layout repository generates docs/INDEX.md without per-capability wiki pages

In a repository with `lockstep.yaml` setting `generated_wiki: true` (with or without a `layout:` section), `lockstep check project` SHALL write `docs/INDEX.md` (or `generated/INDEX.md` when `generated_dir: generated` is configured) as the single auto-generated routing front door (without generating redundant per-capability `<generated_dir>/wiki/*.md` pages, and automatically pruning any stale legacy generated wiki pages carrying the generator marker); when `file_index: true` is set, it SHALL also write `<generated_dir>/files.md` (`docs/generated/files.md` by default) grouped into ordered areas (`Source Code`, `Tests`, `Documentation`, `Scripts & Data`, `Configuration & Tooling`) with one-line summaries and compact top-level Python `Exports:` for `src/`/`lib/` modules directly from file-local metadata without requiring `layout:`; and the Projection Flow Map SHALL describe brownfield `src/` package docstring flows accurately without claiming `Status:` or `@pytest.mark.req` flows when no `openspec/specs/` exist.

Source: Brian, 2026-12-23: "i approve your recomemndations" (cut the 55 redundant per-capability wiki pages in favor of `docs/INDEX.md` + `docs/generated/files.md` + live Projection Flow Map); earlier Brian, 2026-12-23, 2026-12-06, 2026-12-02, and 2026-11-27.

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a repository with `lockstep.yaml` setting `generated_wiki: true` and `file_index: true`, a requirement implemented by a function, and a scenario with a tagged test
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` links directly to the owning spec, code file, and test file and renders `## Projection Flow Map (Source → Target)`, `docs/generated/files.md` lists tracked files with one-line summaries, no per-capability `docs/generated/wiki/*.md` pages are written, and any stale generated wiki page carrying the generator marker is removed

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `docs/INDEX.md` or `generated/wiki/` folder is written

#### Scenario: Generated wiki index links pre-code contracts without duplicating prose

- **GIVEN** a repository with `generated_wiki: true` containing a LikeC4 diagram (`docs/architecture/model.c4`), a schema (`schemas/item.json`), a `human-facing/ui-model.md` contract, and a `research/landscape.md` synthesis page
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` links each discovered pre-code contract with a one-line file-local summary without duplicating prose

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
