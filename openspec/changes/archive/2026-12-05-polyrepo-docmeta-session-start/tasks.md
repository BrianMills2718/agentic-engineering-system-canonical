# Tasks

- [x] Add `src/lockstep/external_repo.py` for generic, shareable sibling-repo resolution and committed-ref reading, and wire optional `repo:`/`ref:` support into `src/lockstep/doc_projection.py` and `src/lockstep/checks/cli.py` without growing `doc_projection.py`.
- [x] Add `docmeta:` (`folders`, `exclude`) and `trace:` (`untraced_modules`, `exclude_modules`) config parsing to `src/lockstep/checks/config.py`, extend `src/lockstep/checks/docmeta.py` and `src/lockstep/checks/trace.py`, and wire them in `src/lockstep/checks/cli.py`.
- [x] Add `src/lockstep/session_start.py`, register `session-start` in `src/lockstep/cli.py`, install `SessionStart` hooks in `src/lockstep/init_repo.py`, and update `template/` hooks and `template/lockstep.yaml.jinja`.
- [x] Add `layout:` entries for new `src/lockstep/` modules in `lockstep.yaml` and write `@pytest.mark.req` tests covering all scenarios.
- [x] Archive the OpenSpec change, refresh `generated/` and `layout sync`, and run full verification (`make check`, `publish-checker`, `ship`).
