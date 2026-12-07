## MODIFIED Requirements

### Requirement: The plan is OpenSpec plus layout rows

In a repository whose `lockstep.yaml` has a `layout:` list, Lockstep SHALL take the
planned files from the `layout:` rows (path, purpose, the OpenSpec requirements it implements, its tests, optionally
its typed exports), the governed folders from `governed:`, and the requirement text from OpenSpec. `lockstep layout`
SHALL create missing planned Python files with a concise module docstring holding the row's purpose and its
`Implements:` pointer line (without `[[[cog` blocks or copied requirement prose), plus stubs for any declared exports,
leaving existing files untouched. A `governed:` entry ending in `/` covers every path under it, `.` covers the whole
repository, and any other entry covers that one file or a folder of that name.

Source: Brian, 2026-11-11 ("i approve single tool desing re d4"); pointer-only layout docstrings approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); legacy `.aes/target.yaml` engine retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`); edit-time prose handover retired in favor of synced docstrings (`2B`, 2026-12-06).

#### Scenario: The layout is laid out with first docstrings

- **GIVEN** a layout row for `src/greeter/__init__.py` implementing `greeting/greet-by-name`, tested by `tests/test_greet.py`
- **WHEN** `lockstep layout` runs
- **THEN** the file is created with a docstring holding its purpose and `Implements: greeting/greet-by-name` (and no `[[[cog` block or copied requirement prose), plus stubs for declared exports, and an existing file is left as it is

#### Scenario: An unplanned file is refused against the layout

- **GIVEN** `governed: [src/]` and no row for `src/greeter/extra.py`
- **WHEN** an agent writes that file under `PCW_MODE=block`
- **THEN** the edit hook refuses it and names `lockstep.yaml` as where the file must be planned

#### Scenario: A planned file's edit hands over its requirement

- **GIVEN** a laid-out planned file
- **WHEN** an agent edits it
- **THEN** the edit is allowed cleanly without injecting OpenSpec prose at edit time (requirement statements are synced into implementing docstrings by `lockstep check project` and `PostToolUse` `lockstep refresh`)

#### Scenario: The whole-tree check reads the layout

- **GIVEN** a laid-out, committed layout repository
- **WHEN** `lockstep check` runs, and again after an unplanned file is added under `src/`
- **THEN** the first allows and the second blocks with that file as `unplanned`

#### Scenario: A layout row must name real requirements

- **GIVEN** a row whose `implements` names a requirement no spec defines, and a row with no purpose
- **WHEN** the layout is checked
- **THEN** both are reported, naming the row's path

#### Scenario: A governed entry covers what it names

- **GIVEN** `governed:` entries `src/`, `.`, `Makefile` and `src/lockstep`
- **WHEN** paths are matched against each
- **THEN** `src/` covers `src/a/b.py` but not `srcx/b.py`, `.` covers every path, `Makefile` covers `Makefile` but not `Makefile.bak`, and `src/lockstep` covers `src/lockstep/x.py` but not `src/lockstep_old.py`
