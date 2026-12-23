# ui-critic-gate Specification

## Purpose

Requires an independent visual UX review receipt before merging structural frontend UI changes.

## Requirements

### Requirement: Enforce SHA-bound Cold-Start UX Critic receipt for structural UI changes

Before running the repository check, `ship` SHALL inspect files added or modified since the merge base with the default branch (`origin/main..HEAD`, or all tracked files at `HEAD` when no merge base exists) for structural frontend UI source files: `*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `ui/src/**/*.js`, `ui/src/**/*.ts`, `workbench/frontend/src/**/*.ts`, or `workbench/frontend/src/**/*.js`, excluding test files (`*.test.*`, `*.spec.*`, `*.stories.*`, `__tests__/`), style-only files (`*.css`, `*.scss`), and generated type or schema files (`types/api.ts`, `openapi.json`, `*.d.ts`). When no structural UI files changed, `ship` SHALL print `ship: ui-critic check: skipped (no structural UI files changed)` and proceed. When at least one structural UI file changed, `ship` SHALL require a recorded Cold-Start UX Critic `PASS` receipt in `$SHIP_STATE_DIR/ui_critic.jsonl` (default `~/.local/state/ship/ui_critic.jsonl`) scoped to the repository origin and bound to the exact `HEAD` commit SHA, recorded via `ship --record-ui-critic <sha> --by <reviewer>` (refusing empty or self-reviewer names `self`, `builder`, `author`, `implementer`). When a receipt matches `HEAD`, `ship` SHALL print `ship: ui-critic check: recorded for <short_sha> (by <reviewer>)` and proceed; when no receipt matches `HEAD` (including after a new commit advances `HEAD` past an earlier receipt), `ship` SHALL block the merge with exit code 1, push nothing, and print an actionable message naming the changed UI file count, sample paths, `ship --record-ui-critic <head_sha> --by cold-start-ux-critic`, and `--ui-critic-override "<reason>"`. Passing `--ui-critic-override "<reason>"` SHALL record the override in `ui_critic.jsonl`, log the override, and allow `ship` to proceed.

Source: inferred by agent from coordinator task brief (Lane A: `ship` SHA-Bound UI Critic Gate Builder, 2026-12-08).

#### Scenario: Non-UI, test-only, CSS-only, and generated-type diffs skip the UI critic gate

- **GIVEN** branches modifying only Python/Markdown files, frontend test/story files (`*.test.tsx`, `*.spec.tsx`, `*.stories.tsx`, `__tests__/*.tsx`), stylesheets (`*.css`, `*.scss`), or generated schema/type files (`types/api.ts`, `openapi.json`, `*.d.ts`)
- **WHEN** `ship` runs on each branch without a UI critic receipt
- **THEN** `ship` prints `ship: ui-critic check: skipped (no structural UI files changed)` and merges with exit code 0

#### Scenario: Structural UI diff without a receipt blocks ship with an actionable message

- **GIVEN** a branch adding or modifying a structural frontend UI source file (such as `ui/src/App.tsx`) with no recorded UI critic receipt for `HEAD`
- **WHEN** `ship` runs
- **THEN** `ship` exits with code 1, pushes nothing, and prints `ship: blocked: structural UI files changed` along with the exact `ship --record-ui-critic <head_sha> --by cold-start-ux-critic` command and `--ui-critic-override` escape hatch

#### Scenario: Recording a UI critic receipt passes ship for that exact commit SHA

- **GIVEN** a branch with a structural UI change and an independent reviewer receipt recorded via `ship --record-ui-critic <head_sha> --by cold-start-ux-critic`
- **WHEN** `ship` runs on that exact `HEAD` commit (and when `--record-ui-critic` is attempted with `--by self` or without `--by`)
- **THEN** self-reviewer and missing-`--by` attempts fail without writing a receipt, while the independent receipt lets `ship` print `ship: ui-critic check: recorded for <short_sha> (by cold-start-ux-critic)` and merge with exit code 0

#### Scenario: A new commit after recording invalidates the earlier UI critic receipt

- **GIVEN** a branch with a structural UI change whose previous commit has a recorded UI critic receipt, followed by a new commit advancing `HEAD`
- **WHEN** `ship` runs on the new `HEAD`
- **THEN** the earlier SHA receipt does not match the new `HEAD`, `ship` blocks with exit code 1 naming the new `HEAD` SHA, and re-recording for the new `HEAD` allows `ship` to proceed

#### Scenario: Explicit UI critic override logs the reason and allows ship to proceed

- **GIVEN** a branch with a structural UI change and no recorded UI critic receipt
- **WHEN** `ship` runs with `--ui-critic-override "emergency hotfix"`
- **THEN** `ship` appends an override record to `ui_critic.jsonl`, logs the override, and merges with exit code 0
