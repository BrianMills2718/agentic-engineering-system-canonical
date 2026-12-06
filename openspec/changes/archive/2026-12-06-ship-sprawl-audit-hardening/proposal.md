# Change: Harden ship_sprawl against branch gate-disable, unprefixed/renamed eval modules, and over-budget doc PRs

Plan size: small

## Why

Audit Round 4 surfaced three defects in `src/lockstep/ship_sprawl.py`:

1. `checks.maintainability` was read from the feature branch's `lockstep.yaml` instead of `origin/<default>`, allowing any PR to set `checks.maintainability: off` to defeat the sprawl gate, and `_parse_yaml_scalar_setting` missed single-line flow mappings (`checks: {maintainability: off}`) and matched deeper nested sub-mappings.
2. `_BANNED_SRC_STEM` missed unprefixed stems (`evaluation.py`, `benchmark_runner.py`, `experiment.py`) and `git diff --diff-filter=A` omitted `--no-renames` so `git mv helper.py helper_evaluation.py` bypassed the check.
3. Comparing `head_lines >= base_lines` blocked unrelated zero-prod-line PRs (docs/tests/config) whenever a repository was already over `max_prod_lines`.

## What Changes

- Read `checks.maintainability` from the remote default branch (`origin/<default>:lockstep.yaml`) and make `_parse_yaml_scalar_setting` handle single-line flow mappings and direct child keys only.
- Update `_BANNED_SRC_STEM` to `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` and pass `--no-renames` to `git diff --diff-filter=A`.
- Change the over-budget refusal condition from `head_lines >= base_lines` to `head_lines > base_lines` so non-growing doc/test/config PRs pass.

## Prior art

Decision: modify

- Modifies existing `src/lockstep/ship_sprawl.py` (PRs `#1190` and `#1193`) directly.

## Impact

- Affected specs: `ship`
- Affected code: `src/lockstep/ship_sprawl.py`, `tests/test_ship_sprawl.py`

Source: Brian, 2026-12-06: `/audit` (audit repair of Findings 1, 2, and 3 on `ship_sprawl.py`).
