# hook-telemetry Specification

## Purpose

Logs every agent hook decision and timing outside the repo so you can review how often rules fire.

## Requirements

### Requirement: Hook lifecycle telemetry records client, latency, refresh, session-start, and aggregates cross-repo summaries

`lockstep-hook`, `lockstep refresh --client`, `lockstep session-start --client`, and `lockstep check <name>` SHALL append one JSON line per invocation to the repository's daily `hook-<YYYY-MM-DD>.jsonl` log (`$LOCKSTEP_LOG_DIR`, else `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repo>/`) through shared helper `src/lockstep/plumbing/hook_io.py`, recording `event` (`pre_tool`, `post_refresh`, `session_start`, or `check_run`), `client`, and non-negative integer `elapsed_ms` alongside `pre_tool` decision fields, `post_refresh` `outcome` (`rewrote`, `noop`, `error`) plus `rewrote`/`rewrote_count`, `session_start` `outcome` (`emitted`, `empty`, `error`) plus `context_bytes`, and `check_run` `check`, `mode`, `outcome` (`pass`, `block`, `warn`, `error`), `exit_code`, `effective_exit`, and a compact `detail` summary on non-pass outcomes (surfaced under `check_details` and recent samples in `lockstep telemetry`). Write failures SHALL never fail or block a hook or check. `lockstep telemetry [--days 7] [--state-dir DIR] [--ship-log-dir DIR] [--json]` (dispatched lazily by `lockstep.cli:cli` without importing legacy `agentic_engineering_system`) SHALL aggregate hook events and per-check `check_run` outcomes across repositories (treating older rows lacking `event` or `client` as `pre_tool` and `unknown`) alongside existing `ship` `planning-verdicts/<YYYY-MM-DD>.jsonl` records, printing a summary table (or JSON) ending with `RESULT telemetry repos=<n> hook_events=<m> gate_verdicts=<k> exit=0`.

Source: Brian, 2026-12-23: "Yes proceed" (wire check-level pass/block/warn telemetry in `checks_cli.py` and `lockstep telemetry` for deterministic dogfood measurement); earlier Brian, 2026-12-07 ("yes observability and hygiene").

#### Scenario: PreToolUse, PostToolUse refresh, and SessionStart log client, event, and latency

- **GIVEN** a repository with `lockstep.yaml`, `generated_wiki: true`, and `LOCKSTEP_LOG_DIR` pointing to a temporary folder
- **WHEN** `lockstep-hook --client codex`, `lockstep refresh --client codex`, and `lockstep session-start --client codex` run against it
- **THEN** `hook-<today>.jsonl` contains one `pre_tool` row, one `post_refresh` row with `outcome` and `rewrote_count`, and one `session_start` row with `outcome` and `context_bytes`, each carrying `client: "codex"` and integer `elapsed_ms >= 0`

#### Scenario: Lockstep telemetry summarizes hook events and ship gate verdicts across repositories

- **GIVEN** two repository hook logs under `--state-dir` and one `planning-verdicts/<today>.jsonl` file under `--ship-log-dir` holding `intent check` pass and warn rows
- **WHEN** `lockstep telemetry --days 7` runs in plain mode and with `--json`
- **THEN** both outputs report per-repository `pre_tool`, `post_refresh`, and `session_start` counts, client counts, latency stats, and `ship` gate verdict counts, and plain mode ends with `RESULT telemetry repos=2 hook_events=<m> gate_verdicts=<k> exit=0`

#### Scenario: Legacy hook logs without event or client fields are summarized cleanly

- **GIVEN** a legacy `hook-<today>.jsonl` row containing only `at`, `decision`, and `why` (no `event`, `client`, or `elapsed_ms`)
- **WHEN** `lockstep telemetry --days 7 --json` reads it
- **THEN** the row is counted under `pre_tool` and client `unknown` without raising an error

#### Scenario: Telemetry write errors never fail a hook and lockstep.cli dispatches lazily

- **GIVEN** `LOCKSTEP_LOG_DIR` pointing at a regular file path where appending fails with `OSError`, and a fresh Python process importing `lockstep.cli`
- **WHEN** `lockstep session-start --client claude` and `lockstep refresh --client claude` run, and `lockstep.cli` is inspected
- **THEN** both hooks still exit 0 with valid output and `lockstep.cli` exposes `telemetry` without importing `agentic_engineering_system`

#### Scenario: Commit checks record pass, warn, and block firings summarized by telemetry

- **GIVEN** a repository with `lockstep.yaml` and `LOCKSTEP_LOG_DIR` pointing to a temporary folder
- **WHEN** `lockstep check` runs checks that pass, warn (`mode: warn`), and block (`mode: block`), and `lockstep telemetry --days 7` runs in plain and `--json` modes
- **THEN** `hook-<today>.jsonl` holds `event: "check_run"` rows recording `check`, `mode`, `outcome`, `exit_code`, `effective_exit`, and `elapsed_ms >= 0`, and `lockstep telemetry` reports per-check outcome counts under `checks` and `check firings:`
