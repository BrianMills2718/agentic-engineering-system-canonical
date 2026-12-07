## 1. Specification and Tests

- [x] 1.1 Write failing unit tests in `tests/test_ship.py` for all five post-check default-branch freshness scenarios.

## 2. Implementation

- [x] 2.1 Add `MAX_POST_CHECK_REBASE`, `default_branch_ref`, `remote_ref_sha`, and `is_ancestor` in `src/lockstep/ship_fast.py` and update `lockstep.yaml`.
- [x] 2.2 Record initial fetch/default-tip state in `Run` / `catch_up()` and extract `_check_and_verify_fresh()` in `src/lockstep/ship.py` without growing `ship.py` production line count.
- [x] 2.3 Archive `ship-recheck-if-default-moved`, sync docstrings and generated docs (`lockstep check project`), and update `docs/model/trace.yaml` and `.project-brain/now.md` if needed.
