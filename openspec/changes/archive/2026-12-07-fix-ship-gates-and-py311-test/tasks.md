## 1. Specification and Tests

- [x] 1.1 Write failing regression tests in `tests/test_ship.py` and `tests/test_ship_sprawl.py` for the `delivery_gate` `"accepted"` bypass and `ship_sprawl` `max_prod_lines` `HEAD`-override bypass.

## 2. Implementation

- [x] 2.1 Fix `ascii_locale` in `tests/lockstep/test_lockstep_check.py` for Python 3.11+ and wire `tests/lockstep/test_lockstep_check.py` into `src/lockstep/check.py` `tests:` in `lockstep.yaml`.
- [x] 2.2 Remove the `"accepted"` bypass in `src/lockstep/delivery_gate.py` (and align status prefix matching with `src/lockstep/session_start.py`).
- [x] 2.3 Update `_sprawl_settings` in `src/lockstep/ship_sprawl.py` to prefer `default_ref` for `maintainability.max_prod_lines` with `HEAD` fallback when absent on `default_ref`.
- [x] 2.4 Archive `fix-ship-gates-and-py311-test`, clean up merged archive `2026-12-07-ship-recheck-if-default-moved`, refresh `lockstep check project` and `.project-brain/now.md`, and verify `FORCE_FULL_CHECK=1 make check` passes with 0 failures.
