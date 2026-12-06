# Tasks

- [x] Move `characterize_python.py` AST helpers into `src/lockstep/python_ast.py` and rewire `symbol_gate.py` and `scaffold.py`
- [x] Strip `.aes/` and `cog` imports/code paths from `check.py`, `hook.py`, `checks/project.py`, `aes_bridge.py`, `scaffold.py`, `wiki.py`, `wiki_reach.py`, `layout_plan.py`, `layout_wiki.py`, `unplanned_files.py`, and `checks/config.py`
- [x] `git rm` `src/agentic_engineering_system/`, `src/pcw/`, 16 legacy `.aes/`/`cog` bridge modules, `tests/greenfield/`, and legacy-only tests/fixtures
- [x] Update `pyproject.toml`, `docs/architecture/lockstep.c4`, `.importlinter`, `lockstep.yaml`, OpenSpec specs, and kept Lockstep tests
- [x] Archive OpenSpec change, regenerate `generated/wiki/` and `generated/files.md`, verify `make check` and `publish-checker`
