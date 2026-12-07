# Change: Harden delivery_gate accepted status, ship_sprawl default-branch budget, and Python 3.11 test compatibility

Plan size: small

## Verbatim request

> Fix three concrete bugs on `agentic-engineering-system-canonical` and merge via `ship`:
>
> 1. Python 3.11 test failure in `tests/lockstep/test_lockstep_check.py:134-137` (`Path.read_text(..., newline=...)`) and wire `tests/lockstep/test_lockstep_check.py` into `lockstep.yaml` for `src/lockstep/check.py`.
> 2. `src/lockstep/delivery_gate.py` `"accepted"` status bypass skipping `surface_link`, `judged_by`, and cold-delivery receipt verification.
> 3. `src/lockstep/ship_sprawl.py` `maintainability.max_prod_lines` read from `HEAD` instead of `default_ref`, letting feature branches raise or remove their own budget.

## Why

1. `tests/lockstep/test_lockstep_check.py::test_added_symbols_reads_the_file_as_utf8_whatever_the_locale` passes `newline=newline` to `Path.read_text`, which raises `TypeError` on Python 3.11 (`requires-python = ">=3.11"`), and `src/lockstep/check.py` in `lockstep.yaml` had `tests: []`.
2. `src/lockstep/delivery_gate.py` normalizes `"accepted"` to `"built"` for counts in `_normalize_status`, but `_inspect_row` returned early when `status == "accepted"`, allowing an agent to bypass `surface_link`, independent `judged_by`, and cold-delivery receipt checks.
3. `src/lockstep/ship_sprawl.py` reads `checks.maintainability` from the remote default branch while reading `maintainability.max_prod_lines` from `HEAD`, allowing a feature branch to bypass the repo budget gate by raising or removing `max_prod_lines` locally.

Source: Brian, 2026-12-07 (approving fixing all three bugs on `agentic-engineering-system-canonical` and merging via `ship`).

## Prior art

Decision: modify — hardens the existing `src/lockstep/delivery_gate.py`, `src/lockstep/ship_sprawl.py`, and `tests/lockstep/test_lockstep_check.py` modules in place without introducing duplicate checks or separate config files.

## What Changes

- Fix `ascii_locale` in `tests/lockstep/test_lockstep_check.py` to forward `*args, **kwargs` so it passes on Python 3.11, 3.12, and 3.13+, and map `tests/lockstep/test_lockstep_check.py` onto `src/lockstep/check.py` in `lockstep.yaml`.
- Remove the `"accepted"` bypass in `src/lockstep/delivery_gate.py` (and align prefix handling with `src/lockstep/session_start.py`) so `"accepted"` rows require `surface_link`, independent `judged_by`, and cold-delivery receipts just like `"built"` rows, with a regression test in `tests/test_ship.py`.
- Update `_sprawl_settings` in `src/lockstep/ship_sprawl.py` to prefer `default_ref` for `maintainability.max_prod_lines` (falling back to `HEAD` when absent on `default_ref`), with a regression test in `tests/test_ship_sprawl.py`.
- Fold cleanup of the previously merged OpenSpec archive `openspec/changes/archive/2026-12-07-ship-recheck-if-default-moved` (parent `a7079476c`).

## Shortcuts / Left Out

- Local `lockstep check maintainability` (`src/lockstep/checks/config.py`) is intentionally left reading working-tree config; merge enforcement lives in `ship_sprawl.py` against `origin/<default>`.
- `delivery_gate.py` keeps the same `surface_link` and non-self `judged_by` rule for `"built"` and `"accepted"` rather than adding repository-specific URL regexes (such as Slack/Monday patterns in `Team-Brains`).
