# Tasks

- [x] 1.1 Create `src/lockstep/contracts.py`, `src/lockstep/plumbing/ship_io.py`, and `src/lockstep/plumbing/plan_io.py`.
- [x] 1.2 Split `openspec/specs/ship/spec.md` into 16 1-behavior specs and archive delta.
- [x] 1.3 Move all 15 ship behaviors into `src/lockstep/ship_domain/` with 1-to-1 `Implements:` and `Status:` docstrings, keeping `src/lockstep/ship.py` and `src/lockstep/ship_planning.py` shims.
- [x] 1.4 Update test `@pytest.mark.req` markers (with `existing=True` for relocated scenarios), organize `tests/ship/`, update `lockstep.yaml`, `pyproject.toml`, `docs/architecture/lockstep.c4`, and verify via `lockstep.plumbing.verify`.
