## Tasks

- [ ] Add `src/lockstep/checks/core_model.py` to `lockstep.yaml` `layout:` and implement `AGENTS.md` OpenSpec index sync, missing-reference warnings, and `lockstep check core-model`.
- [ ] Extend `src/lockstep/checks/config.py` (`core-model` default `warn`, `prototype_exempt`), `src/lockstep/side_file.py` (`prototype_exempt`), `src/lockstep/checks/project.py`, `src/lockstep/checks/cli.py`, and `src/lockstep/init_repo.py`.
- [ ] Update `template/AGENTS.md.jinja` (`## Core Model` above `## UI Object Model` with `lockstep:specs` markers), `template/Makefile.jinja`, `template/lockstep.yaml.jinja`, `Makefile`, and AES's own `AGENTS.md`, `wiki/index.md`, and `.project-brain/now.md`.
- [ ] Add unit tests in `tests/lockstep/checks/test_lockstep_check_core_model.py`, `tests/test_template_portable.py`, `tests/lockstep/checks/test_lockstep_checks_config.py`, and `tests/lockstep/test_lockstep_init.py`.
- [ ] Archive the OpenSpec change, fold removal of `openspec/changes/archive/2026-12-07-ship-recheck-if-default-moved`, sync generated files/exports, and merge via `ship`.
