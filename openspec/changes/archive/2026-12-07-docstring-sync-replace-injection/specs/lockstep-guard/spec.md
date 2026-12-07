## MODIFIED Requirements

### Requirement: Handing over text never approves an edit

When the edit hook lets a call through with only a warning (`warn`-mode guard warning for unplanned files, misplaced documents, symbols, or derived targets), its answer to Claude Code and to Codex SHALL carry that warning without a `permissionDecision`, so the agent's own permission settings still decide whether the edit runs; a refusal SHALL keep `permissionDecision: deny` and its reason.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: edit-time requirement prose handover retired in favor of synced docstrings; warning-only guard messages still omit `permissionDecision`); earlier inferred by agent (2026-11-23).

#### Scenario: A context-only answer carries no decision

- **GIVEN** an edit the hook lets through with a `warn`-mode guard warning
- **WHEN** the hook answers for Claude Code
- **THEN** the answer has `additionalContext` and no `permissionDecision`

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec prose at edit time (requirement statements live in synced docstrings). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` for the wiki index.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: remove edit-time requirement prose injection in favor of synced docstrings); earlier Brian, 2026-12-04.

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow"}` without injecting requirement prose, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes `generated/wiki/` and implementing docstrings, and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing the wiki index

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). Edit-time `context_handover` prose injection is retired because concise requirement statements are synced directly into implementing `.py` docstrings. A set `PCW_MODE` environment variable (`block`, `warn`, or `off`) MUST override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: delete redundant PreToolUse `context_handover` prose injection); earlier Brian, 2026-12-04.

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `derived_targets: block` and an agent edits an implementing source file or a `generated/` file
- **THEN** editing the implementing source file injects no requirement text while editing `generated/` is refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and `PCW_MODE=block` overrides a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key or an invalid mode value for a guard sub-key
- **THEN** `side_file_problems` reports the invalid key or value and the hook treats an invalid sub-key mode as `block`

## REMOVED Requirements

### Requirement: Agents get requirement text from the shell too

**Reason**: Superseded by downward docstring requirement syncing (`2B`, Brian, 2026-12-06) so requirement statements are always visible directly inside `.py` files rather than injected by `PreToolUse` hooks.
**Migration**: Run `uv run lockstep check project` (or let `PostToolUse` `lockstep refresh` sync docstrings) and use `uv run lockstep show <file>` for full scenarios on demand.

### Requirement: Agents get the decisions that govern a file

**Reason**: Superseded by retiring `PreToolUse` `context_handover` prose injection (`2B`, Brian, 2026-12-06); `decisions.read()` and `docs/links.json` decision indexing remain supported.
**Migration**: Read governing decisions via `docs/decisions/` and `docs/links.json`.
