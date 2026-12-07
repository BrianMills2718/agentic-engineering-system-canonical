# Proposal: Enforce criteria delivery evidence in ship and surface red rows in SessionStart

Plan size: small

## Why

Across multi-turn agent sessions, user-stated requirements sit in prose or opt-in files that nothing enforces at merge time. `criteria-list.json` already exists in `code2-workspace`, but `ship` ignores it, `lockstep session-start` does not surface unmet rows, and fresh template copies omit a starter `criteria-list.json`.

## What Changes

- Add `src/lockstep/delivery_gate.py` and wire it into `src/lockstep/ship.py` (`--record-delivery-check`, `--delivery-override`, sharing `--by` with `privacy_gate`). When a repository has `criteria-list.json`, `ship` prints live `built / partly / not built` counts, refuses `built` rows lacking `surface_link` or independent `judged_by`, and requires a content-hashed cold-delivery audit receipt for newly-`built` rows.
- Extend `src/lockstep/session_start.py` to append red (`not built`, `unproven`, `partly`, excluding `cut`) rows from `criteria-list.json` for `claude`, `codex`, and `antigravity`.
- Add portable starter `template/criteria-list.json` (`{"lists": []}`) excluded on `copier update`.

## Prior art

- `src/lockstep/privacy_gate.py` (in this repository): provides the content-hashed state-ledger receipt pattern (`$SHIP_STATE_DIR/*.jsonl`, `--record-*-check`, `--*-override`) that survives rebases without Stop-hook loops. Reused directly for delivery receipts.
- `code2-workspace/scripts/criteria_coverage.py` and `scripts/session_log.py`: define the `criteria-list.json` format (`files`, `lists`, `entries`/`rows`, `status`, `cut`). Reused verbatim so there is one criteria format across the ecosystem instead of a parallel tracker.
- Decision: modify — integrate directly into `src/lockstep/` (`ship` and `session_start`) rather than creating a separate governance tool.

## Source

Brian, 2026-12-06: `"is this integratd into aes canonical. i dont udnrstand hwo we didnt alreayd hav ehtis? how do we enforce it?"` -> `"proceed"` approving mechanical `delivery_gate` in `ship`, `SessionStart` red-row injection, and `template/criteria-list.json`.
