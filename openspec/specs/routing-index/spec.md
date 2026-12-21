# Generated Routing Index Front Door

## Purpose

Generated routing front door (`generated/INDEX.md`): projects repository goal, active open questions, and 1-to-1 authored docstring `Status:` lines with spec-change staleness flags.

## Requirements

### Requirement: Generated routing index surfaces goal, open questions, and 1-to-1 upward docstring status

In a repository with `lockstep.yaml` setting `generated_wiki: true`, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL write `generated/INDEX.md` as the deterministic, committed routing front door (holding no commit hash and no live test pass or fail result, directing readers to `lockstep status` for commit-bound pass/fail). `generated/INDEX.md` SHALL contain: a current goal summary extracted from `docs/GOAL.md` (or `docs/architecture/GOAL.md`) with a relative link; active (`status: "open"`) questions from `docs/planning/open-questions.json` (highlighting human-owned open items); a capabilities/behaviors table with one row per OpenSpec capability showing coverage state (`unimplemented`, `untested`, `implemented and tested`, or `changed, not archived`), direct links to the owning spec, code/capability page, and test files, and an upward `Status:` column populated from the module docstring's `Status:` line when the capability is implemented by exactly one source file (1-behavior-per-file mode) — appending `(spec changed — review Status:)` when an active unarchived spec delta modifies that capability — and degrading gracefully to a multi-file pointer (`— (N files; see capability page)`) when multiple source files implement the capability; and navigation links to `docs/decisions/DECISIONS.md` (when present, else `docs/decisions/`), `generated/files.md`, `generated/wiki/index.md`, and discovered pre-code contracts (`contracts.py`, diagrams, schemas). `lockstep check project --check` SHALL report `generated/INDEX.md` when stale and exit 1 without writing, and `generated/INDEX.md` and `generated/files.md` SHALL NOT be reported as unplanned in a layout repository.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (reconciled 3-part core loop with greenfield 1-behavior-per-file upward docstring Status: and graceful brownfield degradation).

#### Scenario: Routing index projects goal, open questions, and 1-to-1 upward docstring status

- **GIVEN** a repository with `generated_wiki: true`, `docs/GOAL.md`, `docs/planning/open-questions.json` holding one open human question and one closed question, `docs/decisions/DECISIONS.md`, and a capability implemented by a single `.py` file whose module docstring carries a `Status:` line
- **WHEN** `lockstep check project` runs
- **THEN** `generated/INDEX.md` contains the goal summary, lists only the open question, displays the 1-to-1 docstring `Status:` in the capability's row with direct links to its spec, code file, and test file, links `DECISIONS.md` and `generated/files.md`, and `unplanned_reason` allows `generated/INDEX.md` and `generated/files.md`

#### Scenario: Routing index flags stale 1-to-1 status when an active spec delta changes the behavior

- **GIVEN** a 1-to-1 capability whose single `.py` file carries a `Status:` line and an active unarchived change under `openspec/changes/` modifying that capability's spec
- **WHEN** `lockstep check project` runs
- **THEN** `generated/INDEX.md` marks the capability's projected status with `(spec changed — review Status:)` and coverage state `changed, not archived`

#### Scenario: Routing index degrades gracefully when a capability spans multiple files

- **GIVEN** a capability implemented across two or more `.py` files that each carry `Status:` lines
- **WHEN** `lockstep check project` runs
- **THEN** `generated/INDEX.md` does not concatenate per-file prose into the row and instead links the per-capability page with a multi-file count pointer

#### Scenario: Routing index stays deterministic without live pass or fail results

- **GIVEN** a committed repository with recorded test pass/fail results in `.code2check/junit.xml` and `.code2check/run.json`
- **WHEN** `lockstep check project` runs
- **THEN** `generated/INDEX.md` holds no commit hash and no `passing`/`failing` live test verdict, directs readers to `lockstep status`, and passes `lockstep check project --check` cleanly
