# Change: Enforce SHA-bound Cold-Start UX Critic gate in `ship` for structural UI changes

Plan size: small

## Verbatim request

> Implement a mechanical, SHA-bound Cold-Start UX Critic gate in `src/lockstep/ship.py` mirroring the exact pattern already used by `--record-privacy-check` / `--privacy-override` and `--record-intent-check` / `--intent-override`. Trigger only when at least one changed file in `origin/main..HEAD` is a structural frontend UI source file (`*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `ui/src/**/*.js`, `ui/src/**/*.ts`, `workbench/frontend/src/**/*.ts`, `workbench/frontend/src/**/*.js`), excluding tests (`*.test.*`, `*.spec.*`, `*.stories.*`, `__tests__/`), style-only files (`*.css`, `*.scss`), and generated type/schema files (`types/api.ts`, `openapi.json`, `*.d.ts`). Support `--record-ui-critic SHA --by <reviewer>` and `--ui-critic-override REASON`, blocking `ship` with exit code 1 whenever `HEAD` has no exact-SHA receipt.

## Why

Structural frontend UI changes can pass unit tests and type checks while still introducing broken layouts, dead controls, or confusing hierarchy visible only in a rendered screenshot. A SHA-bound receipt gate in `ship` ensures a read-only Cold-Start UX Critic reviews the exact commit being shipped (invalidating earlier receipts if follow-up commits are added) while leaving non-UI, test-only, CSS-only, and generated-type diffs unaffected.

Source: inferred by agent from coordinator task brief (Lane A: `ship` SHA-Bound UI Critic Gate Builder, 2026-12-08).

## Prior art

Decision: modify — extends `ship`'s existing gate architecture (`src/lockstep/privacy_gate.py`, `src/lockstep/delivery_gate.py`, `src/lockstep/intent_gate.py`) with a dedicated stdlib-only module `src/lockstep/ui_critic_gate.py` wired into `src/lockstep/ship.py`, reusing `$SHIP_STATE_DIR` JSONL receipt storage and `--by` argument conventions rather than introducing an external CLI or separate state store.

## What Changes

- Add `src/lockstep/ui_critic_gate.py` implementing structural frontend UI file classification, `origin/main..HEAD` diff inspection, `$SHIP_STATE_DIR/ui_critic.jsonl` SHA-bound receipt recording (`--record-ui-critic SHA --by REVIEWER`), and override logging (`--ui-critic-override REASON`).
- Wire `ui_critic_gate` into `src/lockstep/ship.py` (`add_arguments`, `_dispatch_record`, `_pre_check_refusal`, and `_check_and_verify_fresh`) without growing `src/lockstep/ship.py` beyond its baseline line count.
- Add unit and end-to-end tests in `tests/test_ui_critic_gate.py`.

## Shortcuts / Left Out

- Running the Cold-Start UX Critic subagent or capturing screenshots automatically inside `ship` is intentionally left out; `ship` executes zero LLM/browser calls and strictly verifies the recorded SHA-bound receipt.
- Rebasing-tolerant content hashing for UI critic receipts is intentionally left out; receipts are strictly bound to the exact `HEAD` commit SHA so any new commit requires re-verification.
