## 1. Specification and Tests

- [x] 1.1 Write failing tests in `tests/lockstep/test_lockstep_telemetry.py` covering all telemetry scenarios.

## 2. Implementation and Hygiene

- [x] 2.1 Add `src/lockstep/telemetry.py`, declare it in `lockstep.yaml`, and wire `lockstep telemetry` lazily in `src/lockstep/cli.py`.
- [x] 2.2 Emit `event`, `client`, and `elapsed_ms` from `hook.py`, `doc_projection.py`, and `session_start.py` without growing `>500`-line files.
- [x] 2.3 Isolate pytest state via `XDG_STATE_HOME` in `tests/conftest.py`, fix the 14 `ruff` findings, and refresh `.project-brain/now.md`.
