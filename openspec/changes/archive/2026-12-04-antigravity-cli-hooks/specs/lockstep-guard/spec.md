## ADDED Requirements

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` for `generated/wiki/index.md`.

Source: Brian, 2026-12-04: "lets do 1 and investigate 2" (item 1: "Investigate and wire Antigravity CLI hooks in AES (template/ + lockstep init + dodaf/osint-workbench) so real sessions actually log mid-turn hook telemetry").

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow", "reason": ...}` with the requirement text, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes `generated/wiki/`, and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `generated/wiki/index.md`
