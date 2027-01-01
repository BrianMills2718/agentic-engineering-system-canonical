# Docstring & Plan Projection

## Purpose

Copies short requirement summaries from specs into code docstrings and updates plan progress blocks.

## Requirements

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from accepted specifications in `openspec/specs/` (`read_plan(root)`) only — never from unaccepted draft deltas in `openspec/changes/` — in one marked `Requirement text (generated):` block whenever `project.docstring_text` is enabled (default `true` under `profile: full`, default `false` under `profile: lean`, and explicitly configurable via `project: {docstring_text: true|false}` in `lockstep.yaml`; when disabled, existing `Requirement text (generated):` blocks SHALL be stripped). When both a module docstring and one or more inner class or function docstrings in the same `.py` file declare the same requirement ID in `Implements:`, `lockstep check project` SHALL project that requirement's generated statement once per file (at the more specific inner symbol docstring, omitting already-projected IDs from the module docstring's `Requirement text (generated):` block while leaving `Implements:` intact). Removal and line-budget counting of generated blocks SHALL stay strictly bounded to lines indented deeper than the `Requirement text (generated):` header, and a trailing blank line SHALL separate the block from any docstring content immediately following `Implements:` so authored sections (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project --check` SHALL fail when a block differs from the accepted spec, writing nothing, distinguishing stale `.py` requirement docstrings from other generated targets and naming both `lockstep check project` and the `project: {docstring_text: false}` opt-out when `.py` docstrings are stale. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when `openspec/specs/`, `lockstep.yaml`, or implementing Python files are edited (ignoring unaccepted `openspec/changes/` drafts). It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

An explicit `project.docstring_examples` list SHALL select accepted scenarios by ID, even with general requirement text disabled. Each selected scenario brings its parent rule, example text and test references into that same protected region. An unknown ID SHALL fail with its name. Run results stay outside code.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (selected example projection). Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (deduplicate generated docstring requirement blocks within a file); earlier Brian, 2026-12-07 and 2026-12-06.

#### Scenario: A selected example follows its source

- **GIVEN** a lean project selecting an example with a linked test
- **WHEN** the example changes
- **THEN** the generated block becomes stale, regeneration includes the new text and the test reference, and a repeat changes nothing

#### Scenario: Opening quote line declarations receive canonical text

- **GIVEN** a repository with a docstring whose `Implements:` content starts on the opening quote line
- **WHEN** `project` runs
- **THEN** the text is written under it, other source is unchanged, and a second run changes nothing

#### Scenario: Projection rewrites the block

- **GIVEN** a repository where an accepted spec requirement in `openspec/specs/` is reworded after its block was written
- **WHEN** `project` runs
- **THEN** the block holds the new wording once

#### Scenario: Stale requirement text fails the check

- **GIVEN** a repository where a block differs from the accepted spec
- **WHEN** `project --check` runs
- **THEN** it exits 1, names the `.py` file, mentions both `lockstep check project` and `project.docstring_text: false`, and writes nothing

#### Scenario: Unaccepted OpenSpec change deltas do not rewrite source docstrings

- **GIVEN** a repository with an accepted spec in `openspec/specs/` synced into a Python file and a draft modification under `openspec/changes/<name>/specs/`
- **WHEN** `lockstep check project`, `lockstep check project --check`, and `lockstep refresh` (for the edited draft file) run
- **THEN** the Python file's `Requirement text (generated):` block keeps the accepted `openspec/specs/` wording unchanged and `--check` exits 0

#### Scenario: A planned file's plan copy follows a reworded requirement

- **GIVEN** a layout repository whose planned file carries consecutive or multiple `Implements:` lines
- **WHEN** `project` runs, the accepted spec requirement is reworded, `project` runs again, and then `project: {docstring_text: false}` is set
- **THEN** `project` writes the requirement statement for every declared ID into one `Requirement text (generated):` block, updates it after rewording, keeps a second run idempotent, and strips the block only when `project.docstring_text: false` is set

#### Scenario: PostToolUse refresh updates implementing docstrings on spec or code edits

- **GIVEN** a repository with OpenSpec specs and an implementing Python file
- **WHEN** `lockstep refresh` runs after editing `openspec/specs/` or the implementing Python file
- **THEN** the file's `Requirement text (generated):` block is written and kept in sync automatically

#### Scenario: Docstring text immediately after Implements is preserved across repeated runs

- **GIVEN** a Python function whose docstring has an `Args:` section immediately after `Implements:` with no blank line between them
- **WHEN** `lockstep check project` runs twice, `lockstep check project --check` runs, and `count_prod_lines` counts the file
- **THEN** the `Args:` section is preserved intact after both runs, `--check` reports 0 stale files, and `count_prod_lines` still counts the `Args:` lines as authored production lines

#### Scenario: Duplicate Implements IDs across module and function docstrings project once per file

- **GIVEN** a Python file whose module docstring declares `Implements: core/do-the-thing` and whose function docstring in the same file also declares `Implements: core/do-the-thing`
- **WHEN** `lockstep check project` runs twice
- **THEN** the function docstring holds `core/do-the-thing:` inside `Requirement text (generated):`, the module docstring keeps its `Implements:` line without repeating `core/do-the-thing:` in a second generated block, and `lockstep check project --check` exits 0

### Requirement: Status flows back into the plan

`lockstep check project` SHALL write a generated status block into each plan that has a `Closes:` line, listing each ID with its implementers and tests, and `--check` SHALL fail when the block is stale. A block written by code2check SHALL be replaced, not left beside the new one.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: Plan block lists coverage

- **GIVEN** a plan with a `Closes:` line
- **WHEN** `project` runs
- **THEN** a block after the `Closes:` paragraph lists each ID's implementers and tests

#### Scenario: A plan block written by code2check is replaced not duplicated

- **GIVEN** a plan holds a code2check status block
- **WHEN** `project` runs
- **THEN** one lockstep block remains and no code2check marker

### Requirement: A fixed planned file without a plan copy is reported

In a layout repository, `fixed:` planned Python files hold `Implements:` pointers rather than committed `[[[cog` plan copies, so `lockstep check project` SHALL NOT report `no-copy` for pointer-only files under `fixed:` globs.

Source: Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); supersedes Q53's cog-copy requirement for layout repositories.

#### Scenario: A fixed file with no plan copy fails the check

- **GIVEN** `fixed: ["src/greeter/*"]` and a layout row for `src/greeter/__init__.py` whose file has a clean pointer docstring with no cog block
- **WHEN** `lockstep check project --check` runs
- **THEN** it reports no `no-copy` error and exits 0

### Requirement: Project syncs OpenSpec capability index into AGENTS.md markers

When a repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL write the sorted list of capabilities as `- [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `## Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Project syncs OpenSpec capability index into AGENTS.md markers and detects staleness

- **GIVEN** a repository with `openspec/specs/alpha/spec.md` and `openspec/specs/beta/spec.md` and an `AGENTS.md` containing `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers with outdated content
- **WHEN** `lockstep check project --check`, then `lockstep check project`, then `lockstep check project --check` run
- **THEN** the first exits 1 reporting `stale` for `AGENTS.md` without writing it, the second atomically writes the sorted capability links and 1-line purposes between the markers preserving unrelated prose, and the third exits 0

#### Scenario: Project skips placeholder TBD purpose and warns when AGENTS.md omits openspec specs

- **GIVEN** a repository with `openspec/specs/draft/spec.md` whose `## Purpose` starts with `TBD`, and separately a repository whose `AGENTS.md` has neither `lockstep:specs` markers nor any `openspec/specs` reference
- **WHEN** `lockstep check project` runs on each repository
- **THEN** the first renders `- [draft](openspec/specs/draft/spec.md)` without copying `TBD` placeholder text, malformed markers exit 2 without writing, and the second emits a non-breaking `warning:` guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/` while exiting 0
