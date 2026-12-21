# Tasks

- [x] Split `openspec/specs/lockstep-checks/spec.md` into 22 1-behavior capabilities (+1 req to `starter-template`)
- [x] Move shared pure plumbing into `src/lockstep/plumbing/` (0 `Implements:`, 0 `*_domain` imports)
- [x] Consolidate 22 1-behavior modules in `src/lockstep/checks_domain/` (+ `guard_domain/symbol_gate.py`), all <500 prod lines
- [x] Extend `check_layout` and `edit_guard` for convention-governed `governed:` folders and retire canonical's 975-line `layout:` table
- [x] Update `docs/architecture/lockstep.c4`, `.importlinter`, `pyproject.toml`, tests, docs, and verify full suite natively on Windows
