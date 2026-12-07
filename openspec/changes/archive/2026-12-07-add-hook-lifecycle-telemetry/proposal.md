# Change: Unified hook lifecycle telemetry, cross-repo summary, and test isolation

Plan size: small

## Verbatim request

> ok are we optimally organized, cleanedup, refactored, reducing code smell and clean archtiecture and everythgin else to be ready to close out? do we have optimal observability?
> yes observability and hygiene

## Why

Only `PreToolUse` currently writes to `hook-<date>.jsonl`, omitting `client` and `elapsed_ms`,
while `PostToolUse` (`lockstep refresh`) and `SessionStart` (`lockstep session-start`) emit no
structured telemetry. Pytest runs also fall through to the user's real `~/.local/state/lockstep/`
when `LOCKSTEP_LOG_DIR` is unset, and reviewing dogfood data across repositories plus `ship`
planning verdicts requires ad-hoc scripts.

Source: Brian, 2026-12-07, "yes observability and hygiene".

## Prior Art

Decision: combine — extends Lockstep's existing per-day `hook-<YYYY-MM-DD>.jsonl` log format
(`src/lockstep/hook.py`), reads `ship`'s existing `planning-verdicts/<YYYY-MM-DD>.jsonl` store
(`src/lockstep/checks/gate_records.py`) without duplicating it, and isolates pytest via
`XDG_STATE_HOME` in `tests/conftest.py`.

## What Changes

- Add `src/lockstep/telemetry.py` providing shared append-only hook logging (`append_event`,
  `log_dir`, `main_checkout`) and the lazy `lockstep telemetry [--days N] [--json]` CLI summary.
- Record `event` (`pre_tool`, `post_refresh`, `session_start`), `client`, and `elapsed_ms`
  across `lockstep-hook`, `lockstep refresh --client`, and `lockstep session-start --client`
  (plus `rewrote`/`rewrote_count` on refresh and `context_bytes` on session start).
- Isolate pytest runs in `tests/conftest.py` using a temporary `XDG_STATE_HOME`.
- Clean up the 14 existing `ruff` findings (`F541`, `B905`, `C901`), stale pin reference in
  `.project-brain/now.md`, and the merged OpenSpec archive from PR #1237.

## Shortcuts / Left Out

- Splitting `src/lockstep/ship.py` (`1,084` lines) is intentionally left out to avoid unrelated
  churn before collecting 1-week dogfood telemetry.
- No new daemon, SQLite database, or duplicate ship verdict log file is added; `lockstep telemetry`
  reads existing daily JSONL files directly.
