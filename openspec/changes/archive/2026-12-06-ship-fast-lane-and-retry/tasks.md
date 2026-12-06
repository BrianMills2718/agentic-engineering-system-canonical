# Tasks

- [x] Create OpenSpec change `ship-fast-lane-and-retry` for the `ship` capability.
- [x] Implement `src/lockstep/ship_fast.py` and register its layout row in `lockstep.yaml`.
- [x] Wire `ship_fast` into `src/lockstep/ship.py` (doc-only fast lane, merge retry, push `LEFTHOOK_EXCLUDE`, lane sweep `PYTHONPATH`) without growing `ship.py` past its line baseline.
- [x] Add unit and integration tests in `tests/test_ship_fast.py` tagged with `@pytest.mark.req`.
- [x] Archive the OpenSpec change, refresh Lockstep generated views, update `.project-brain/now.md`, run `make check`, and merge via `ship`.
