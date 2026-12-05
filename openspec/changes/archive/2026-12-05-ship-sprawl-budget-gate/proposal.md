# Proposal: Enforce max_prod_lines and no-eval-in-src gates in ship

Plan size: small

## Why

Repos across `~/code2` accumulate dead v1 engines alongside v2 replacements and benchmark/evaluation runners inside `src/` because `lockstep check maintainability` only runs when each repository manually wires it into its `Makefile`. Enforcing `maintainability.max_prod_lines` and refusing newly added evaluation/benchmark/experiment modules under `src/` directly inside `ship` applies the budget mechanically across every repository that merges through `ship`.

## Prior art

Decision: modify

- `src/lockstep/checks/maintainability.py` already parses `maintainability.max_prod_lines` from `lockstep.yaml` and checks `head_lines > max_prod_lines and head_lines >= base_lines`.
- `src/lockstep/ship.py` already runs pre-check stdlib-only gates (`_check_planning_gates`, `privacy_gate`) before invoking `make check`.
- Reusing `lockstep.yaml`'s existing `maintainability.max_prod_lines` and `checks.maintainability` settings inside a new stdlib-only helper `src/lockstep/ship_sprawl.py` avoids creating a second config format or requiring `lockstep` to be installed in every repository's `.venv`.

## What changes

1. Add `src/lockstep/ship_sprawl.py` with stdlib-only checks for:
   - `maintainability.max_prod_lines` budget enforcement (comparing `src/` + `scripts/` Python line totals on `HEAD` vs merge base with `origin/<default>`, allowing any branch that shrinks an over-budget repo).
   - Refusing newly added `*_evaluation*.py`, `*_benchmark*.py`, or `*_experiment*.py` modules under `src/` (ignoring pre-existing files on base).
2. Wire `sprawl_refusal(run, repo)` into `src/lockstep/ship.py` before `_run_tree_check`, honoring `checks.maintainability` (`block` / `warn` / `off`).
3. Add unit tests in `tests/test_ship_sprawl.py` covering all five scenarios.
