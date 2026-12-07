## MODIFIED Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise),
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored for backward compatibility, while setting a retired check name to `warn`, `block`, or any other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-07: "yeah do it" (approving retired-key compatibility: accept `off`, fail loudly on active `warn`/`block` with spec aligned to code); earlier Brian, 2026-12-06, 2026-12-05, 2026-11-25, and 2026-11-11.

#### Scenario: A missing lockstep.yaml means every check blocks

- **GIVEN** a repository with no `lockstep.yaml` and a spec requirement with no implementer
- **WHEN** `lockstep check trace` runs
- **THEN** it exits 1 and prints `RESULT trace findings=2 exit=1`

#### Scenario: Warn prints a warning and exits zero

- **GIVEN** `checks: {trace: warn}` and a failing trace check
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `warning: trace failed` and exits 0

#### Scenario: Off skips the check and exits zero

- **GIVEN** `checks: {trace: off}`
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `skipped (off)`, runs nothing and exits 0

#### Scenario: Block set explicitly exits one and other checks keep their own mode

- **GIVEN** `checks: {trace: block, docmeta: off}`
- **WHEN** `lockstep check trace` and `lockstep check docmeta` run
- **THEN** trace exits 1 and docmeta is skipped with exit 0

#### Scenario: A bad mode or unknown check is an error

- **GIVEN** `checks: {trace: sometimes}`, or `checks: {nonsense: warn}`
- **WHEN** the settings are read
- **THEN** reading fails naming the value, and `lockstep check trace` exits 2

#### Scenario: Defaults when keys are absent

- **GIVEN** a `lockstep.yaml` with none of `checks`, `sources`, `owner`, `likec4`
- **WHEN** the settings are read
- **THEN** the human pattern is `brian`, the owner is unset and LikeC4 is `likec4@1.60.0`

#### Scenario: LikeC4 pin and owner are read

- **GIVEN** `likec4: 1.70.0` and `owner: Acme`
- **WHEN** the settings are read
- **THEN** LikeC4 is `likec4@1.70.0` and the owner is `Acme`

#### Scenario: Lockstep check without a name still runs the tree check

- **GIVEN** `lockstep check --repo PATH`
- **WHEN** the command runs
- **THEN** the whole-tree plan check runs, as before

#### Scenario: The lockstep command runs a named check

- **GIVEN** an installed Lockstep and a repository failing the trace check
- **WHEN** `lockstep check trace --repo PATH` runs as a process
- **THEN** it prints the trace RESULT line and exits 1

#### Scenario: The three switched-on checks are off when absent

- **GIVEN** a `lockstep.yaml` that does not name `layout`, `seams`, or `mutation` (and has no `layout:`/`governed:`/`document_homes:`)
- **WHEN** the settings are read
- **THEN** `layout`, `seams`, and `mutation` are `off`, `trace` and `maintainability` are `block`, retired `helper-reuse: off` is ignored while `helper-reuse: warn` or `block` exits 2 naming retirement, `mutation: on` reads as `block`, and `mutation.issue_repo` and `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from accepted specifications in `openspec/specs/` (`read_plan(root)`) only — never from unaccepted draft deltas in `openspec/changes/` — in one marked `Requirement text (generated):` block in every repository by default (including `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing `Requirement text (generated):` blocks SHALL be stripped). Removal and line-budget counting of generated blocks SHALL stay strictly bounded to lines indented deeper than the `Requirement text (generated):` header, and a trailing blank line SHALL separate the block from any docstring content immediately following `Implements:` so authored sections (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project --check` SHALL fail when a block differs from the accepted spec, writing nothing, distinguishing stale `.py` requirement docstrings from other generated targets and naming both `lockstep check project` and the `project: {docstring_text: false}` opt-out when `.py` docstrings are stale. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when `openspec/specs/`, `lockstep.yaml`, or implementing Python files are edited (ignoring unaccepted `openspec/changes/` drafts). It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-12-07 ("yeah do it", adopting accepted-spec-only docstring sync and clearer upgrade stale diagnostics); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B).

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

### Requirement: A planned file without a cog plan copy is judged by its Implements block

In a layout repository, a planned file carries `Implements:` pointers (with `Requirement text (generated):` synced from accepted `openspec/specs/` by `lockstep check project` and `PostToolUse` `lockstep refresh` unless `project.docstring_text: false`); the edit hook and whole-tree check SHALL allow editing planned files without injecting OpenSpec prose at edit time and without blocking on stale docstring copies during `PreToolUse` edits.

Source: Brian, 2026-12-07 ("yeah do it", syncing generated docstring text from accepted `openspec/specs/` only); earlier 2026-12-06, 2026-12-05, and 2026-12-02.

#### Scenario: An existing file with a current Implements block can be edited

- **GIVEN** a planned file in a layout repository holding an `Implements:` pointer and no cog block
- **WHEN** an agent edits it under `PCW_MODE=block`
- **THEN** the edit is allowed cleanly without injecting edit-time requirement prose

#### Scenario: A stale Implements block names the command that fixes it

- **GIVEN** that planned file and an accepted spec update in `openspec/specs/` that rewords its requirement
- **WHEN** an agent edits it under `PCW_MODE=block` and `lockstep check project` runs
- **THEN** the edit is allowed cleanly and `lockstep check project` updates the file's synced `Requirement text (generated):` block

### Requirement: Status lists each part with its mode and last gate result

`lockstep status --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`' check list
with its mode (`block`, `warn` or `off`, defaults as the commit checks apply them), `planning.gate`,
`planning.one_page_plans`, and `planning.intent_check` (default `warn`), `planning.validator` only when `lockstep.yaml` sets
it, `guard.mode` (`warn (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and `feedback` as `per-repository control unavailable`. Modes SHALL be read from
`lockstep.yaml` in the working tree with the same mode normalization as the hook, and the output SHALL say that ship reads the planning and `prior-art` settings from the default
branch at origin. For `planning.gate`, `planning.one_page_plans`, `planning.intent_check`, and `prior-art` the last result SHALL be the outcome, time and short
head of the newest record (by its `time`) among `planning-verdicts/*.jsonl` in ship's log folder (`$SHIP_LOG_DIR`, else
`~/code2/.ship-logs` where `~/code2` exists, else the XDG state folder) whose `repo` is this repository's owner/name from
origin, gate `planning gate`, `one-page plans`, `intent check`, or `prior-art`; every other row, and a gate with no matching record, SHALL say
`no record`. A record line that is not JSON SHALL be skipped. `--json` SHALL print the rows as a JSON list. The command
SHALL exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value the commit checks reject.

Source: Brian, 2026-12-07 ("why nto jsut turn it on everythwere?" and "yeah do it", defaulting `planning.intent_check` to `warn`); earlier Brian, 2026-12-06 and 2026-11-25.

#### Scenario: Each part's mode comes from the working tree's settings

- **GIVEN** a `lockstep.yaml` setting `checks: {trace: warn}` and `planning: {gate: block}`
- **WHEN** `lockstep status --parts` runs
- **THEN** trace is `warn`, mutation is `off`, arch is `block`, `planning.gate` is `block`, `planning.one_page_plans` is `off`, `planning.intent_check` is `warn`, `guard.mode` is `warn (default)`, rules and feedback are `per-repository control unavailable`, and no `helper-reuse`, `planning.skills`, or validator row is listed

#### Scenario: The newest planning-gate record for this repository is shown

- **GIVEN** ship's log folder holding records for this repository's planning gate on two days and a newer record for another repository
- **WHEN** `lockstep status --parts` runs
- **THEN** the planning gate row shows the outcome and head of this repository's newer record, and `planning.one_page_plans` says `no record`

#### Scenario: Unreadable settings exit 2

- **GIVEN** a `lockstep.yaml` whose check mode is not block, warn or off
- **WHEN** `lockstep status --parts` runs
- **THEN** it exits 2 naming the problem
