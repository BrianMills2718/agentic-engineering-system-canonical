## MODIFIED Requirements

### Requirement: A fresh copy ships its planned file layout

A repository made with `copier copy` SHALL include a lean `lockstep.yaml` setting `generated_wiki: true`, `file_index: true`, and `document_homes:`, without requiring `layout:` rows, `governed:`, or `fixed:` by default (`layout:` and `planning:` are opt-in). Each starter file (`__init__.py`, `core.py`, `cli.py`) SHALL hold a concise docstring and `Implements:` pointer for its requirements (with no cog block). Its edit hook SHALL refuse direct edits to `generated/` while allowing new or edited `.py` files without blocking mid-turn, its `PostToolUse` hook SHALL run `lockstep refresh`, and its `make check` SHALL enforce OpenSpec `trace`, `sources`, `project --check`, LikeC4 `arch` (`lint-imports` and `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, and `zensical build --strict`.

Source: Brian, 2026-12-02 (lean ~10-line template `lockstep.yaml`, opt-in `layout:`, narrow PreToolUse guard, and PostToolUse refresh approved in `/grill-me` and `/goal`).

#### Scenario: A fresh copy refuses an unplanned source file

- **GIVEN** the template rendered with its defaults
- **WHEN** its `lockstep.yaml` is read and the edit hook is asked about writing `generated/wiki/core.md` and `src/demo/extra.py`
- **THEN** `lockstep.yaml` sets `generated_wiki: true` and `file_index: true` with no `layout:` section, starter files carry no cog block and `src/demo/core.py` carries `Implements: core/reports-its-version`, the edit hook denies direct writes to `generated/wiki/core.md`, and allows writing `src/demo/extra.py` without blocking

#### Scenario: A default copy with no remote passes make check

- **GIVEN** a copy made with its defaults and tasks, with one commit and no remote
- **WHEN** `make check` runs
- **THEN** it exits 0 and its output shows the checks allowing the tree
