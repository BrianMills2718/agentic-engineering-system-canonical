# session-start Specification

## Purpose

Hands the agent the project index, stale-branch warnings, and unfinished goals automatically when a session starts.

## Requirements

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning

`lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short, deterministic orientation block formatted for the chosen client (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode: on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`, `baseline_docs: [...]`, `max_index_bytes: <non-negative int>` defaulting to `8000` with `0` unlimited; unknown keys or invalid values SHALL fail closed with exit `2`). When enabled, it SHALL include active `openspec/specs/` capability summaries, any configured `baseline_docs` paths, `docs/INDEX.md` when present (falling back to `generated/INDEX.md`, then `wiki/index.md`, then `docs/generated/wiki/index.md`, then `generated/wiki/index.md`, truncating cleanly on a line boundary when exceeding `max_index_bytes`), and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving existing hooks.

Source: Brian, 2026-12-23: "ok do that" (`SessionStart` prefers `docs/INDEX.md` before legacy `generated/INDEX.md`, `wiki/index.md`, and `docs/generated/wiki/index.md` / `generated/wiki/index.md`); earlier Brian, 2026-12-21, 2026-12-06, and 2026-12-05.

#### Scenario: SessionStart emits active specs, baseline docs, wiki index, and stale-checkout warning per client

- **GIVEN** a git repository behind `origin/main` by 2 commits, with `openspec/specs/core/spec.md`, `generated/wiki/index.md`, and `session_start: {baseline_docs: [docs/index.md]}` in `lockstep.yaml`
- **WHEN** `lockstep session-start --client claude` and `--client antigravity` run, and then again with `session_start: {mode: off}`
- **THEN** Claude receives `hookSpecificOutput.additionalContext` and Antigravity receives `injectSteps` containing the `core` capability, `docs/index.md`, the wiki index, and a 2-commit stale-checkout warning; with `mode: off`, Claude prints empty output and Antigravity prints `{}`

#### Scenario: SessionStart prefers wiki/index.md over generated/wiki/index.md when both exist

- **GIVEN** a repository with `docs/INDEX.md`, `generated/INDEX.md`, `wiki/index.md`, `docs/generated/wiki/index.md`, and `generated/wiki/index.md`
- **WHEN** `lockstep session-start --client claude` runs as each preferred index file is removed in order
- **THEN** it prefers `docs/INDEX.md`, then `generated/INDEX.md`, then `wiki/index.md`, then `docs/generated/wiki/index.md`, and finally `generated/wiki/index.md`

#### Scenario: Lockstep init installs SessionStart hooks across Claude, Codex, and Antigravity

- **GIVEN** a repository with existing hooks in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`
- **WHEN** `lockstep init` runs twice
- **THEN** all three files gain a `SessionStart` hook running `lockstep session-start --client <client>` without removing existing hooks, and the second run makes no changes

### Requirement: SessionStart includes red criteria rows and fresh copies start with criteria-list.json

When a repository contains `criteria-list.json` at its root, `lockstep session-start` (`build_context`) SHALL append a concise summary of declared criteria counts and up to 12 red (`not built`, `unproven`, or `partly`, excluding `cut`) rows for `claude`, `codex`, and `antigravity`, failing open on malformed JSON without breaking orientation output. Fresh copier template copies SHALL include a portable `criteria-list.json` starter (`{"lists": []}`) containing no machine-bound or owner-specific strings and excluded from `copier update` so existing repositories keep their own list.

Source: Brian, 2026-12-06, `"proceed"` (surfacing unmet verbatim asks across all three coding clients at session start and seeding `criteria-list.json` in fresh template copies).

#### Scenario: SessionStart appends red criteria rows for claude, codex, and antigravity

- **GIVEN** a repository with `criteria-list.json` listing one `not built` row, one `partly` row, one `built` row, and one `cut` row
- **WHEN** `lockstep session-start --client <client>` runs for `claude`, `codex`, and `antigravity`
- **THEN** each client receives valid formatted JSON containing the two red rows and counts while omitting the `built` and `cut` rows

#### Scenario: Fresh copier copy includes portable criteria-list.json starter

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `criteria-list.json` is inspected and `delivery_gate.refusal` runs against it
- **THEN** `criteria-list.json` exists with no owner/machine strings, parses as valid JSON, and passes `delivery_gate` cleanly
