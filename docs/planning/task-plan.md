# Task Plan

## Verbatim request

Source: Brian, 2027-01-01: "is there any other truncation in any of my projects? truncation is almost never on purpose. it would actually be cool if we could make warnings happen any time something is truncated" / "i approve" (approving adding an opt-in static silent-truncation check in `lockstep`).

## Agent call

Agent call: confidence: high, reversible: true, reason: Add opt-in `check-truncations` (`full_default="off"`) following the exact branch-added-lines pattern of `check-suppressions`; zero legacy churn on existing repos and covered by 4 unit tests including negative controls.

- **Decision:** Add `openspec/specs/check-truncations/spec.md`, `src/aes_addons/full_checks/check_truncations.py`, `tests/test_check_truncations.py`, and wire `"truncations"` into `CHECK_SPECS` and `checks_cli.py` (default `off`, opt-in via `checks.truncations: warn | block`).

## Deliverables

1. Spec `openspec/specs/check-truncations/spec.md`.
2. Implementation `src/aes_addons/full_checks/check_truncations.py` + registration in `checks_config.py` and `checks_cli.py`.
3. Regression tests in `tests/test_check_truncations.py` (4 `@pytest.mark.req` scenarios).
4. Ship via `ship --keep-lane`.

## Shortcuts / Left Out

- Default `off` across all profiles so existing repos opt in deliberately without sudden breakage.

## Failure modes & controls

1. **False positives on short ID prefixes (`[:16]`):** Threshold is `N >= 80`, tested explicitly.
2. **False positives on legacy code or tests:** Checks only branch-added lines in non-test `.py` files, tested explicitly.

## Output & Scale Check

- `lockstep planning check --render`, `lockstep check project`, `pytest`, and `ship --keep-lane` green.
