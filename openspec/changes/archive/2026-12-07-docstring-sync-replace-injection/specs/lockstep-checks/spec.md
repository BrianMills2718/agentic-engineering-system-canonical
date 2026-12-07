## MODIFIED Requirements

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from `openspec/specs/` (or active changes), in one marked `Requirement text (generated):` block in every repository by default (including `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing `Requirement text (generated):` blocks SHALL be stripped). `lockstep check project --check` SHALL fail when a block differs from the spec, writing nothing. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when specs or implementing Python files are edited. It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: sync concise requirement statements into `.py` docstrings across all repos by default and retire PreToolUse context injection); earlier Brian, 2026-11-11 ("i approve single tool desing re d4").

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

### Requirement: Maintainability enforces an opt-in max_prod_lines repository budget

When `lockstep.yaml` sets `maintainability: {max_prod_lines: <positive int>}` and `checks.maintainability` is enabled (`block` or `warn`), `lockstep check maintainability` SHALL sum the non-generated line counts of all Python files under its checked production folders (`src`, `scripts` by default) — excluding `Requirement text (generated):` docstring blocks from both `max_prod_lines` and the 500-line per-file growth cap — and report a `budget-exceeded` finding whenever the working tree exceeds `max_prod_lines` without reducing the total line count below the merge base. Invalid (non-integer or non-positive) `maintainability.max_prod_lines` values SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from line budgets); earlier Brian, 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: Max prod lines blocks growth over budget and allows trimming

- **WHEN** `lockstep.yaml` sets `checks: {maintainability: block}` and `maintainability: {max_prod_lines: 4}` on a repository whose base Python total is 6 lines
- **THEN** a branch that grows to 7 lines fails with a `budget-exceeded` finding and exit 1, while a branch that trims to 5 lines exits 0

#### Scenario: Generated docstring requirement blocks do not consume line budgets

- **WHEN** `lockstep check project` inserts a `Requirement text (generated):` block into a Python module near or above `--max-lines` or `max_prod_lines`
- **THEN** `lockstep check maintainability` reports zero `file-growth` and zero `budget-exceeded` findings from the generated block
