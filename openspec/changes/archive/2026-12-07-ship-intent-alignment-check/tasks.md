## Tasks

- [ ] Write failing tests first in `tests/test_intent_gate.py`, `tests/lockstep/checks/test_lockstep_check_parts.py`, `tests/lockstep/test_lockstep_init.py`, and `tests/test_template_portable.py`.
- [ ] Implement `src/lockstep/intent_gate.py`, wire `intent_check` into `src/lockstep/checks/config.py`, `src/lockstep/checks/parts.py`, `src/lockstep/ship.py`, `src/lockstep/init_repo.py`, `template/lockstep.yaml.jinja`, `lockstep.yaml`, and `docs/model/trace.yaml`.
- [ ] Update `wiki/audit.md`, `docs/planning/open-questions.json` (`Q68` -> `resolved`), and `.project-brain/now.md`, archive OpenSpec change, run `lockstep check project` + `make check`, run `publish-checker`, and merge via `ship`.
