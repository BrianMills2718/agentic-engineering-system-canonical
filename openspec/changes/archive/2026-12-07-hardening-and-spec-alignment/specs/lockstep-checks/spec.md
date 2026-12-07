## MODIFIED Requirements

### Requirement: Trace: Every scenario has a test

The trace check SHALL fail when an OpenSpec scenario has no test decorated with
`@pytest.mark.req("<capability>/<scenario-slug>")`, and SHALL also report a `param-req-marker` finding when a test passes `pytest.mark.req(...)` inside `pytest.param(..., marks=...)` rather than as a test function decorator (so requirement markers are never silently ignored).

Source: Brian, 2026-10-15; `Q61` (`pytest.param(marks=...)` refusal inferred by agent, 2026-12-07).

#### Scenario: Trace: Scenario without test fails

- **GIVEN** a spec with scenario "It works" in capability "core"
- **WHEN** no test carries `req("core/it-works")`
- **THEN** the check reports `core/it-works` as untested and exits 1

#### Scenario: Trace: A req marker inside pytest.param is reported instead of silently ignored

- **GIVEN** a test file calling `pytest.param(1, marks=pytest.mark.req("core/it-works"))`
- **WHEN** `lockstep check trace` runs
- **THEN** it reports a `param-req-marker` finding naming `core/it-works` and the file:line, and exits 1

### Requirement: Installed edit and merge paths maintain facts

`lockstep refresh` SHALL refresh declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated Markdown files are edited, as well as keeping implementing `.py` `Requirement text (generated):` docstring blocks current unless `project.docstring_text` is `false`. `lockstep init` and the starter template SHALL install it as a PostToolUse hook for Claude Code, Codex, and Antigravity CLI while preserving existing hooks. It SHALL include `lockstep check project --check` in the pre-commit command so edits bypassing hooks are still checked. Refresh SHALL append one trace per run to a daily projection log with source/target hashes and rewritten paths. When neither `projections:` nor `generated_wiki` nor `file_index` nor OpenSpec specs apply, refresh SHALL be a fast no-op.

Source: Brian, 2026-11-12; reconciled with Slice 2 (`2B`, 2026-12-06) synced requirement docstrings.

#### Scenario: Refresh only updates declared facts

- **GIVEN** a consumer with declared fact blocks and a docs directory (and neither `generated_wiki` nor `file_index` enabled)
- **WHEN** refresh runs
- **THEN** only those blocks change and no empty coverage page is created

#### Scenario: Installed post edit hook refreshes and precommit rejects stale

- **GIVEN** fresh initialization or a repository with `generated_wiki: true` and `file_index: true`
- **WHEN** the installed refresh command receives a source edit event
- **THEN** it updates declared fact targets as well as `generated/wiki/` and `generated/files.md` and records the rewrite in the trace; a source edit bypassing the hook fails the read-only freshness check

### Requirement: A planned file without a cog plan copy is judged by its Implements block

In a layout repository, a planned file carries `Implements:` pointers (with `Requirement text (generated):` synced by `lockstep check project` and `PostToolUse` `lockstep refresh` unless `project.docstring_text: false`); the edit hook and whole-tree check SHALL allow editing planned files without injecting OpenSpec prose at edit time and without blocking on stale docstring copies during `PreToolUse` edits.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: synced docstrings replace PreToolUse prose handover); earlier 2026-12-02 & 2026-12-05.

#### Scenario: An existing file with a current Implements block can be edited

- **GIVEN** a planned file in a layout repository holding an `Implements:` pointer and no cog block
- **WHEN** an agent edits it under `PCW_MODE=block`
- **THEN** the edit is allowed cleanly without injecting edit-time requirement prose

#### Scenario: A stale Implements block names the command that fixes it

- **GIVEN** that planned file and an active change that rewords its requirement
- **WHEN** an agent edits it under `PCW_MODE=block` and `lockstep check project` runs
- **THEN** the edit is allowed cleanly and `lockstep check project` updates the file's synced `Requirement text (generated):` block

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from `effective_plan(root)` (`openspec/specs/` merged with active changes, respecting removals), in one marked `Requirement text (generated):` block in every repository by default (including `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing `Requirement text (generated):` blocks SHALL be stripped). Removal and line-budget counting of generated blocks SHALL stay strictly bounded to lines indented deeper than the `Requirement text (generated):` header, and a trailing blank line SHALL separate the block from any docstring content immediately following `Implements:` so authored sections (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project --check` SHALL fail when a block differs from the spec, writing nothing. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when specs or implementing Python files are edited. It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B); indent-bounded removal and trailing blank-line preservation fixed after cold-start review, 2026-12-07.

#### Scenario: Opening quote line declarations receive canonical text

- **GIVEN** a repository with a docstring whose `Implements:` content starts on the opening quote line
- **WHEN** `project` runs
- **THEN** the text is written under it, other source is unchanged, and a second run changes nothing

#### Scenario: Projection rewrites the block

- **GIVEN** a repository where a spec requirement is reworded after its block was written
- **WHEN** `project` runs
- **THEN** the block holds the new wording once

#### Scenario: Stale requirement text fails the check

- **GIVEN** a repository where a block differs from the spec
- **WHEN** `project --check` runs
- **THEN** it exits 1, names the file and writes nothing

#### Scenario: A planned file's plan copy follows a reworded requirement

- **GIVEN** a layout repository whose planned file carries consecutive or multiple `Implements:` lines
- **WHEN** `project` runs, the spec requirement is reworded, `project` runs again, and then `project: {docstring_text: false}` is set
- **THEN** `project` writes the requirement statement for every declared ID into one `Requirement text (generated):` block, updates it after rewording, keeps a second run idempotent, and strips the block only when `project.docstring_text: false` is set

#### Scenario: PostToolUse refresh updates implementing docstrings on spec or code edits

- **GIVEN** a repository with OpenSpec specs and an implementing Python file
- **WHEN** `lockstep refresh` runs after editing the spec or the implementing Python file
- **THEN** the file's `Requirement text (generated):` block is written and kept in sync automatically

#### Scenario: Docstring text immediately after Implements is preserved across repeated runs

- **GIVEN** a Python function whose docstring has an `Args:` section immediately after `Implements:` with no blank line between them
- **WHEN** `lockstep check project` runs twice, `lockstep check project --check` runs, and `count_prod_lines` counts the file
- **THEN** the `Args:` section is preserved intact after both runs, `--check` reports 0 stale files, and `count_prod_lines` still counts the `Args:` lines as authored production lines

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `plan`, `accept`, `run-plan`, `record-tree`, and `session-start` lazily without top-level importing `agentic_engineering_system`.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" retiring `reads`/`record`/`replay` in 6A); earlier 2026-12-05.

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`
