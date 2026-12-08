## 1. Tests first

- [x] 1.1 Tests for choosing a check with no Makefile `check:` target (detected default, declared on the default branch, explicit)
- [x] 1.2 Tests for regenerating before the check and committing what the check wrote
- [x] 1.3 Change the plan-size tests to expect a warning and exit 0

## 2. Code

- [x] 2.1 `src/lockstep/ship_paperwork.py`: `resolve_check`, `regenerate_before_check`, `commit_check_output`
- [x] 2.2 Wire them into `ship.main` and `_check_and_verify_fresh`
- [x] 2.3 `checks/changed.py` and `checks/cli.py`: `no-plan-size` is a warning

## 3. Close

- [x] 3.1 `uv run lockstep check project`, layout exports, archive the change
