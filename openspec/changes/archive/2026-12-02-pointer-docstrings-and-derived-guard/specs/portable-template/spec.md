## MODIFIED Requirements

### Requirement: A fresh copy ships its planned file layout

A repository made with `copier copy` SHALL include `lockstep.yaml` with `governed:` and `fixed:` covering
`src/<package>/` and a `layout:` row for each starter source file (`__init__.py`, `core.py`, `cli.py`), each with a
purpose, the requirements it implements, its tests and its typed exports. Each starter file SHALL hold a concise
docstring and `Implements:` pointer for its requirements (with no `[[[cog` block), while the edit hook refuses a
file under `src/<package>/` that has no row. Its `AGENTS.md` SHALL say that a plan adds a row for every new or
changed file with the OpenSpec change and that `uv run lockstep layout` then creates the files, and its `make check`
SHALL run the whole-tree check (`lockstep check --repo . --base <ref>`) against the merge base with `origin/main`,
else the first commit, saying it skipped when there is no commit yet.

Source: Brian, 2026-11-23 ("i approve"); pointer-only starter docstrings approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A).

#### Scenario: A fresh copy refuses an unplanned source file

- **GIVEN** the template rendered with its defaults
- **WHEN** its `lockstep.yaml` is read and the edit hook is asked about writing `src/demo/extra.py`
- **THEN** the three starter files are rows whose exports pass the symbol gate, carry no `[[[cog` block, `src/demo/core.py` carries `Implements: core/reports-its-version`, and the write is refused naming `lockstep.yaml`

#### Scenario: A default copy with no remote passes make check

- **GIVEN** a copy made with its defaults and tasks, with one commit and no remote
- **WHEN** `make check` runs
- **THEN** it exits 0 and its output shows the whole-tree check allowing the tree
