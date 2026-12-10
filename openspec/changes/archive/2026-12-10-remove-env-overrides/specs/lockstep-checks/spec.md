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
- **WHEN** an agent writes that file under `guard: {mode: block}`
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

### Requirement: A planned file without a cog plan copy is judged by its Implements block

In a layout repository, a planned file carries `Implements:` pointers (with `Requirement text (generated):` synced from accepted `openspec/specs/` by `lockstep check project` and `PostToolUse` `lockstep refresh` unless `project.docstring_text: false`); the edit hook and whole-tree check SHALL allow editing planned files without injecting OpenSpec prose at edit time and without blocking on stale docstring copies during `PreToolUse` edits.

Source: Brian, 2026-12-07 ("yeah do it", syncing generated docstring text from accepted `openspec/specs/` only); earlier 2026-12-06, 2026-12-05, and 2026-12-02.

#### Scenario: An existing file with a current Implements block can be edited

- **GIVEN** a planned file in a layout repository holding an `Implements:` pointer and no cog block
- **WHEN** an agent edits it under `guard: {mode: block}`
- **THEN** the edit is allowed cleanly without injecting edit-time requirement prose

#### Scenario: A stale Implements block names the command that fixes it

- **GIVEN** that planned file and an accepted spec update in `openspec/specs/` that rewords its requirement
- **WHEN** an agent edits it under `guard: {mode: block}` and `lockstep check project` runs
- **THEN** the edit is allowed cleanly and `lockstep check project` updates the file's synced `Requirement text (generated):` block

### Requirement: Every refusal in a layout repository names a layout command

In a layout repository, the whole-tree commit check SHALL judge a planned file's docstring the same way the edit hook does (allowing pointer-only files). A refusal for an undeclared, removed or retyped public symbol SHALL name the file's layout row `exports:` in lockstep.yaml as where to declare it. Every edit-hook refusal SHALL end by pointing to the layout rows in `lockstep.yaml` and to `uv run lockstep show <file>`, and SHALL NOT point to `python -m lockstep.wiki`.

Source: Brian, 2026-11-20; updated 2026-12-02 ("ok i approve all your reocmmendations", D2-A); legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: The commit check judges an Implements block the same way

- **GIVEN** a committed pointer-only file edited in the working tree after an active change rewords its requirement
- **WHEN** `lockstep check` runs
- **THEN** it allows the pointer-only file without blocking as stale

#### Scenario: An undeclared public symbol names the layout exports

- **GIVEN** a planned layout file
- **WHEN** an agent's edit adds a public function its layout row does not export, under `guard: {mode: block}`
- **THEN** the edit is refused naming the row's `exports:` in lockstep.yaml and not `aes plan`

#### Scenario: A refusal points to lockstep show, not the wiki

- **GIVEN** a layout repository with no `.aes/` folder
- **WHEN** the edit hook refuses a write to an unplanned file
- **THEN** the refusal names `uv run lockstep show` and does not name `python -m lockstep.wiki`
