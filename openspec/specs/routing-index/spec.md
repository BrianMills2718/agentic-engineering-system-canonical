# Generated Routing Index Front Door

## Purpose

Generates `docs/INDEX.md` as the plain-English front door showing goal, architecture links, open questions, and grouped behaviors.

## Requirements

### Requirement: Generated routing index surfaces goal, open questions, and 1-to-1 upward docstring status

In a repository with `lockstep.yaml` setting `generated_wiki: true`, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL write the routing index to `docs/INDEX.md` by default (or `generated/INDEX.md` when `generated_dir: generated` is configured or a legacy `generated/` directory already exists without `docs/INDEX.md`/`docs/generated/`; any `generated_dir` value other than `"docs/generated"` or `"generated"` SHALL exit 2, and writing `docs/INDEX.md` when a hand-written lowercase `docs/index.md` without the Lockstep generated marker exists on disk SHALL fail closed with exit 2 rather than clobbering it) as the deterministic, committed routing front door (holding no commit hash and no live test pass or fail result, directing readers to `lockstep status` for commit-bound pass/fail). Every projected section and capability table column SHALL explicitly state which source owns its text (`What it does (from spec)`, `Status (from code)`, `Coverage (computed)`, section-level source lines, and folder `__init__.py` links under grouped headings). The routing index SHALL contain: a current goal summary extracted from `docs/GOAL.md` (or `docs/architecture/GOAL.md`) with a relative link; a top `## Start Reading (Architecture & Decisions)` list linking present normative documents (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`) before the behavior tables; active (`status: "open"`) questions from `docs/planning/open-questions.json` (highlighting human-owned open items); capabilities/behaviors grouped by parent code folder (using each folder's `__init__.py` docstring first line or folder name when multiple groups exist, linking `__init__.py` when present) with one row per OpenSpec capability showing a plain-English `What it does (from spec)` summary extracted from the spec's `## Purpose`, coverage state (`unimplemented`, `untested`, `implemented and tested`, or `changed, not archived`, appending the configured `lockstep.yaml` check mode `(<mode>)` for `check-*`, `prior-art`, and `project-*` capabilities when present), direct links to the owning spec, code files, and test files, and an upward `Status (from code)` column populated from the module docstring's `Status:` line when the capability is implemented by exactly one source file (1-behavior-per-file mode) — appending `(spec changed — review Status:)` when an active unarchived spec delta modifies that capability — and degrading gracefully to a multi-file pointer (`— (N files; see spec)`) when multiple source files implement the capability; a `## Projection Flow Map (Source → Target)` section rendering both a Mermaid `flowchart LR` and a table of every active built-in and declared `lockstep.yaml` `projections:` flow (mapping each editable source to its auto-updated target, what flows, and trigger); when a brownfield repository has no OpenSpec capabilities under `openspec/specs/` yet, an auto-projected `## Code Map (Packages & Modules)` table from `src/` package docstrings and module lists; and navigation links to the generated file catalog (`docs/generated/files.md` or `generated/files.md`) and discovered pre-code contracts (`contracts.py`, diagrams, schemas) without duplicating normative documents already listed under `## Start Reading (Architecture & Decisions)`. `lockstep check project --check` SHALL report the routing index when stale and exit 1 without writing, and `docs/INDEX.md`, `docs/generated/files.md`, `generated/INDEX.md`, and `generated/files.md` SHALL NOT be reported as unplanned in a layout repository.

Source: Brian, 2026-12-23: "Yes proceed" (surface configured `lockstep.yaml` check mode on `check-*` rows in `docs/INDEX.md`); earlier Brian, 2026-12-23 ("yes make the visibility imrpovements", "ok do that") and 2026-12-21.

#### Scenario: Routing index projects goal, open questions, and 1-to-1 upward docstring status

- **GIVEN** a repository with `generated_wiki: true`, `docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/planning/open-questions.json` holding one open human question and one closed question, `docs/decisions/DECISIONS.md`, a declared `projections:` entry in `lockstep.yaml`, and two capabilities in separate code folders whose specs have `## Purpose` summaries and whose single `.py` files carry `Status:` lines
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` contains the goal summary with its source label, lists the normative docs under `## Start Reading (Architecture & Decisions)` before `## Capabilities & Behaviors` without duplicating them under `## Key Links & Pre-code Contracts`, lists only the open question with its source label, groups behaviors by parent folder linking each folder's `__init__.py`, labels every capability table column (`What it does (from spec)`, `Status (from code)`, `Coverage (computed)`), lists declared `projections:` under `## Fact Projections`, links `DECISIONS.md` and `docs/generated/files.md`, and `unplanned_reason` allows `docs/INDEX.md` and `docs/generated/files.md` (while `generated_dir: generated` keeps legacy `generated/INDEX.md` working)

#### Scenario: Routing index flags stale 1-to-1 status when an active spec delta changes the behavior

- **GIVEN** a 1-to-1 capability whose single `.py` file carries a `Status:` line and an active unarchived change under `openspec/changes/` modifying that capability's spec
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` marks the capability's projected status with `(spec changed — review Status:)` and coverage state `changed, not archived`

#### Scenario: Routing index degrades gracefully when a capability spans multiple files

- **GIVEN** a capability implemented across two or more `.py` files that each carry `Status:` lines
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` does not concatenate per-file prose into the row and instead links the owning spec with a multi-file count pointer

#### Scenario: Routing index stays deterministic without live pass or fail results

- **GIVEN** a committed repository with recorded test pass/fail results in `.code2check/junit.xml` and `.code2check/run.json`
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` holds no commit hash and no `passing`/`failing` live test verdict, directs readers to `lockstep status`, and passes `lockstep check project --check` cleanly

#### Scenario: Routing index displays configured check modes from lockstep.yaml

- **GIVEN** a repository with `generated_wiki: true`, `lockstep.yaml` setting `checks: {docs: block, seams: off}`, and `check-docs` and `check-seams` capabilities
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` displays `(block)` on the `check-docs` coverage cell and `(off)` on the `check-seams` coverage cell

### Requirement: Routing index surfaces shared plumbing modules and exports

When a repository contains tracked Python modules under `src/*/plumbing/*.py` (excluding `__init__.py`), `lockstep check project` SHALL render a `## Shared Plumbing` section in `docs/INDEX.md` (before `## Projection Flow Map (Source → Target)`) listing each plumbing module with a relative link, its plain-English one-line summary from its module docstring, and its public exports so agents discover and reuse single-owner plumbing before writing local IO or parsing code. When no `src/*/plumbing/*.py` modules exist, `docs/INDEX.md` SHALL omit `## Shared Plumbing`.

Source: Brian, 2026-12-26: "what is the root solution to this 'Shared plumbing wasn't centralized, so every behavior duplicated it'?" -> approved surfacing Shared Plumbing in `docs/INDEX.md` (`DECISIONS.md` 2026-12-26, Refactor PR 2).

#### Scenario: Routing index lists shared plumbing modules and their exports

- **GIVEN** a repository with `generated_wiki: true` and `src/app/plumbing/config_io.py` defining a module docstring and `def load_config():`
- **WHEN** `lockstep check project` runs
- **THEN** `docs/INDEX.md` contains a `## Shared Plumbing` section before `## Projection Flow Map` linking `config_io.py` with its docstring summary and `load_config` export
