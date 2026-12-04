# Tasks: Uniform modes and seam planning

- [x] Add `prior-art`, `layout`, and `seams` to `CHECK_NAMES` (with `layout` and `seams` in `DEFAULT_OFF`) and add `check_setting` for default-branch checks in `src/lockstep/checks/config.py`.
- [x] Route `lockstep check prior-art`, `lockstep check layout`, and `lockstep check seams` through `src/lockstep/checks/cli.py`, and honor explicit `checks.layout` in `src/lockstep/check.py`.
- [x] Read `checks.prior-art` from the default branch in `src/lockstep/ship.py` (`block`, `warn`, `off`).
- [x] Add per-feature `guard:` sub-keys (`derived_targets`, `unplanned_files`, `document_homes`, `symbols`, `context_handover`) in `src/lockstep/side_file.py`, enforce them in `src/lockstep/hook.py`, and report them in `src/lockstep/checks/parts.py`.
- [x] Implement `src/lockstep/checks/seams.py` and `lockstep layout sync` in `src/lockstep/scaffold.py`, plus `seams:` validation in `src/lockstep/side_file.py` and `init_repo.py` notes.
- [x] Write scenario tests for all new requirements, archive the OpenSpec change, run `make check`, and ship.
