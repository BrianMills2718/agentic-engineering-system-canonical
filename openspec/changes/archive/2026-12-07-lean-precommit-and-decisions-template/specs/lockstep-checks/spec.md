## MODIFIED Requirements

### Requirement: Installed edit and merge paths maintain facts

`lockstep refresh` SHALL refresh declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated Markdown files are edited, without regenerating requirement docstrings. `lockstep init` and the starter template SHALL install it as a PostToolUse hook for Claude Code and Codex while preserving existing hooks. It SHALL include `lockstep check project --check` in the `pre-push` command (migrating any exact earlier generated `pre-commit` `lockstep` command to `pre-push` so commit hooks stay fast) so edits bypassing hooks are still checked. Refresh SHALL append one trace per run to a daily projection log with source/target hashes and rewritten paths. When neither `projections:` nor `generated_wiki` nor `file_index` is enabled, refresh SHALL be a fast no-op.

Source: Brian, 2026-11-12, "ther should be hooks and stuff that automatically keep this all up to date"; extending PostToolUse refresh to `generated/wiki/` and `generated/files.md` approved by Brian, 2026-12-02 (`/grill-me` and `/goal`); moving the lefthook command from `pre-commit` to `pre-push` per Brian, 2026-12-06 ("i apprve your recommendation", Policy `lean-commit-hooks-and-docs-fast-lane`).

#### Scenario: Refresh only updates declared facts

- **GIVEN** a consumer with declared fact blocks and a docs directory (and neither `generated_wiki` nor `file_index` enabled)
- **WHEN** refresh runs
- **THEN** only those blocks change and no empty coverage page is created

#### Scenario: Installed post edit hook refreshes and precommit rejects stale

- **GIVEN** fresh initialization or a repository with `generated_wiki: true` and `file_index: true`
- **WHEN** the installed refresh command receives a source edit event
- **THEN** it updates declared fact targets as well as `generated/wiki/` and `generated/files.md` and records the rewrite in the trace; `lefthook.yml` places `lockstep check project --check` under `pre-push` (not `pre-commit`) and a source edit bypassing the hook fails the read-only freshness check
