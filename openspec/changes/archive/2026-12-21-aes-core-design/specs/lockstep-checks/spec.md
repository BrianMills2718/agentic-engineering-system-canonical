# Delta for lockstep-checks

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from accepted specifications in `openspec/specs/` (`read_plan(root)`) only — never from unaccepted draft deltas in `openspec/changes/` — in one marked `Requirement text (generated):` block in every repository by default (including `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing `Requirement text (generated):` blocks SHALL be stripped). When both a module docstring and one or more inner class or function docstrings in the same `.py` file declare the same requirement ID in `Implements:`, `lockstep check project` SHALL project that requirement's generated statement once per file (at the more specific inner symbol docstring, omitting already-projected IDs from the module docstring's `Requirement text (generated):` block while leaving `Implements:` intact). Removal and line-budget counting of generated blocks SHALL stay strictly bounded to lines indented deeper than the `Requirement text (generated):` header, and a trailing blank line SHALL separate the block from any docstring content immediately following `Implements:` so authored sections (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project --check` SHALL fail when a block differs from the accepted spec, writing nothing, distinguishing stale `.py` requirement docstrings from other generated targets and naming both `lockstep check project` and the `project: {docstring_text: false}` opt-out when `.py` docstrings are stale. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when `openspec/specs/`, `lockstep.yaml`, or implementing Python files are edited (ignoring unaccepted `openspec/changes/` drafts). It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (deduplicate generated docstring requirement blocks within a file); earlier Brian, 2026-12-07 and 2026-12-06.

#### Scenario: Duplicate Implements IDs across module and function docstrings project once per file

- **GIVEN** a Python file whose module docstring declares `Implements: core/do-the-thing` and whose function docstring in the same file also declares `Implements: core/do-the-thing`
- **WHEN** `lockstep check project` runs twice
- **THEN** the function docstring holds `core/do-the-thing:` inside `Requirement text (generated):`, the module docstring keeps its `Implements:` line without repeating `core/do-the-thing:` in a second generated block, and `lockstep check project --check` exits 0

### Requirement: Sources: Every normative item names its source

The sources check SHALL fail when an OpenSpec requirement (in `openspec/specs` or an active change delta)
or a decision record in `docs/decisions/` (numbered `docs/decisions/[0-9]*.md` ADRs and entries in `docs/decisions/DECISIONS.md`, whether authored as `### <Title>` subsections with `Source:`/`Decider:` lines or rows in the `## Accepted Decisions` table with a `Source / Evidence` column) has no source attribution, so nobody mistakes an agent's guess for the owner's rule. A decision record may give a `Decider:` line instead, and `lockstep.decisions.read` SHALL also read `docs/decisions/DECISIONS.md` entries (including `Governs:` targets when present) alongside numbered ADRs.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (parse `docs/decisions/DECISIONS.md` in `sources` and `decisions.read` alongside numbered ADRs); earlier Brian, 2026-10-15 and 2026-11-11.

#### Scenario: Sources: Living DECISIONS.md entries are checked for source attribution and governs links

- **GIVEN** a repository with `docs/decisions/DECISIONS.md` containing one `###` decision entry with `Source: Brian, 2026-12-21: "ok"` and `Governs: docs/architecture/model.c4`, one `## Accepted Decisions` row with an empty `Source / Evidence` cell, and no numbered ADR files
- **WHEN** `lockstep check sources` and `lockstep.decisions.read` run
- **THEN** `decisions.read` returns the `DECISIONS.md` entries with `docs/architecture/model.c4` in `paths` for the governed entry, and `sources` reports the unattributed row as `missing` and exits 1
