## REMOVED Requirements

### Requirement: The old pcw names keep working

**Reason**: Legacy `src/pcw/` alias package and `pcw`/`pcw-hook` entrypoints are retired from `main` in Trim Slice 3 under Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05); all 5 legacy consumers are already pinned to older SHAs/wheels and PEP-440 tag `v0.1.0` (`df14b9e04`) preserves the legacy engine on `origin`.
**Migration**: Pin legacy consumers to tag `v0.1.0` or use `lockstep` / `lockstep-hook`.

### Requirement: Old-route checks stay while a repository runs them

**Reason**: Legacy `.aes/target.yaml` / `cog` / `agentic_engineering_system` engine and its 16 bridge modules are retired from `main` in Trim Slice 3 under Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05); all legacy consumers are pinned and tag `v0.1.0` (`df14b9e04`) preserves the legacy engine on `origin`.
**Migration**: Pin legacy consumers to tag `v0.1.0`; active repositories use OpenSpec + `lockstep.yaml` (`layout_wiki`, `wiki_reach`, `doc_projection`).

## MODIFIED Requirements

### Requirement: The plan is OpenSpec plus layout rows

In a repository whose `lockstep.yaml` has a `layout:` list, Lockstep SHALL take the
planned files from the `layout:` rows (path, purpose, the OpenSpec requirements it implements, its tests, optionally
its typed exports), the governed folders from `governed:`, and the requirement text from OpenSpec. `lockstep layout`
SHALL create missing planned Python files with a concise module docstring holding the row's purpose and its
`Implements:` pointer line (without `[[[cog` blocks or copied requirement prose), plus stubs for any declared exports,
leaving existing files untouched. A `governed:` entry ending in `/` covers every path under it, `.` covers the whole
repository, and any other entry covers that one file or a folder of that name.

Source: Brian, 2026-11-11 ("i approve single tool desing re d4"); pointer-only layout docstrings approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); legacy `.aes/target.yaml` engine retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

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
- **THEN** the edit is allowed and the agent is handed the OpenSpec requirement text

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

In a layout repository, a planned file carries `Implements:` pointers rather than committed requirement prose; the edit hook and whole-tree check SHALL treat it as current even when a requirement is reworded, and SHALL still hand over the live OpenSpec requirement text at edit time.

Source: Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A: pointer-only docstrings in layout repos); legacy `.aes/target.yaml` and `cog` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: An existing file with a current Implements block can be edited

- **GIVEN** a planned file in a layout repository holding an `Implements:` pointer and no cog block
- **WHEN** an agent edits it under `PCW_MODE=block`
- **THEN** the edit is allowed and the agent is handed the live requirement text

#### Scenario: A stale Implements block names the command that fixes it

- **GIVEN** that pointer-only file and an active change that rewords its requirement
- **WHEN** an agent edits it under `PCW_MODE=block`
- **THEN** the edit is allowed without requiring regenerated prose in the `.py` file, and the agent is handed the updated requirement text

### Requirement: Every refusal in a layout repository names a layout command

In a layout repository, the whole-tree commit check SHALL judge a planned file's docstring the same way the edit hook does (allowing pointer-only files). A refusal for an undeclared, removed or retyped public symbol SHALL name the file's layout row `exports:` in lockstep.yaml as where to declare it. Every edit-hook refusal SHALL end by pointing to the layout rows in `lockstep.yaml` and to `uv run lockstep show <file>`, and SHALL NOT point to `python -m lockstep.wiki`.

Source: Brian, 2026-11-20; updated 2026-12-02 ("ok i approve all your reocmmendations", D2-A); legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: The commit check judges an Implements block the same way

- **GIVEN** a committed pointer-only file edited in the working tree after an active change rewords its requirement
- **WHEN** `lockstep check` runs
- **THEN** it allows the pointer-only file without blocking as stale

#### Scenario: An undeclared public symbol names the layout exports

- **GIVEN** a planned layout file
- **WHEN** an agent's edit adds a public function its layout row does not export, under `PCW_MODE=block`
- **THEN** the edit is refused naming the row's `exports:` in lockstep.yaml and not `aes plan`

#### Scenario: A refusal points to lockstep show, not the wiki

- **GIVEN** a layout repository with no `.aes/` folder
- **WHEN** the edit hook refuses a write to an unplanned file
- **THEN** the refusal names `uv run lockstep show` and does not name `python -m lockstep.wiki`

### Requirement: A layout repository generates one wiki page per capability

In a repository with `lockstep.yaml` whose `lockstep.yaml` says `generated_wiki: true` (with or without a `layout:` section), `lockstep check project` SHALL write `generated/wiki/index.md`, with one line per OpenSpec capability (its summary and a link to its page), and `generated/wiki/<capability>.md` for each capability; when `file_index: true` is set, it SHALL also write `generated/files.md` from file-local metadata without requiring `layout:`. Each capability page SHALL be purely navigational: it SHALL link to `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list a one-line summary (first sentence of the requirement text, without copying subsequent paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose docstrings implement it with their `file:line`, each scenario with the tests tagged with its ID, and the requirement's coverage state (unimplemented, untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the same in every checkout; `lockstep status` gives pass or fail. A page for a capability that no longer exists SHALL be removed.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1; purely navigational one-line summaries approved 2026-12-02 (D4); decoupling `generated_wiki` and `file_index` from `layout:` approved by Brian, 2026-12-02 (`/grill-me` and `/goal`); legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a repository with `lockstep.yaml` setting `generated_wiki: true` (with or without `layout:`), a multi-sentence requirement implemented by a function and a scenario with a tagged test
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/index.md` has one line for the capability and its page links to the owning spec, shows only a one-line requirement summary (not later sentences or paragraphs), lists deduplicated implementing `file:line` links, the test, and coverage state

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `generated/wiki/` folder is written

### Requirement: Python m lockstep wiki prints the layout wiki

`python -m lockstep.wiki` in a layout or `generated_wiki` repository SHALL print the generated wiki pages as plain text and exit 0, and `python -m lockstep.wiki_reach` there SHALL check them.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1 (restore the dropped wiki generator); told the agent to proceed without waiting; legacy `.aes/` fallback retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: The wiki command works in a layout repository

- **GIVEN** a layout repository with no `.aes/` folder
- **WHEN** `python -m lockstep.wiki` runs
- **THEN** it prints the index and each capability page and exits 0

### Requirement: Requirement text is written into the implementing docstring

In a repository without a `layout:` plan, `lockstep check project` SHALL write the text of each requirement a docstring implements, word for word, in a marked block under its `Implements:` line, and `lockstep check project --check` SHALL fail when a block differs from the spec, writing nothing. In a repository with a `layout:` plan, `lockstep check project` SHALL keep docstrings pointer-only (not writing `Requirement text (generated):` blocks and removing any legacy `Requirement text (generated):` block). It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-11-11 ("i approve single tool desing re d4"); pointer-only layout docstrings approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); legacy `cog` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: Opening quote line declarations receive canonical text

- **GIVEN** a non-layout repository with a docstring whose `Implements:` content starts on the opening quote line
- **WHEN** `project` runs
- **THEN** the text is written under it, other source is unchanged, and a second run changes nothing

#### Scenario: Projection rewrites the block

- **GIVEN** a non-layout repository where a spec requirement is reworded after its block was written
- **WHEN** `project` runs
- **THEN** the block holds the new wording once

#### Scenario: Stale requirement text fails the check

- **GIVEN** a non-layout repository where a block differs from the spec
- **WHEN** `project --check` runs
- **THEN** it exits 1, names the file and writes nothing

#### Scenario: A planned file's plan copy follows a reworded requirement

- **GIVEN** a layout repository whose planned file carries a pointer-only `Implements:` docstring (and no cog block), and a legacy `Requirement text (generated):` block
- **WHEN** `project` runs, then runs again
- **THEN** `project` removes the legacy generated block, writes no new `Requirement text (generated):` block, keeps the `Implements:` pointer, and the second run changes nothing

### Requirement: Prior-art and layout checks obey lockstep.yaml modes

`lockstep check prior-art` and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:` in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the repository has a `layout:`/`governed:`/`document_homes:` plan and `off` otherwise), and `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.

Source: Brian, 2026-12-04: "i approve all of these" (fixing Opus review defects on uniform defaults and YAML exit 2); legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: Prior-art check honors warn and off in lockstep.yaml

- **WHEN** `checks.prior-art` is set to `off` or `warn` in `lockstep.yaml` and a change lacks a prior-art record
- **THEN** `lockstep check prior-art` skips with exit 0 under `off`, prints a warning and exits 0 under `warn`, and exits 1 under `block`

#### Scenario: Layout check defaults to off and honors block warn and off

- **WHEN** `lockstep check layout` runs on a repository without a layout plan, or with `checks.layout` set to `off`, `warn`, or `block`
- **THEN** it defaults to `off` without a layout plan and `block` with one, skips with exit 0 under `off`, warns with exit 0 under `warn`, and fails with exit 1 under `block`

#### Scenario: Whole-tree check honors explicit checks.layout mode

- **WHEN** `lockstep check --repo` runs on a repository with a layout problem and `checks.layout` is `off` or `warn`, or when `lockstep.yaml` is malformed YAML
- **THEN** it exits 0 under `off` (skipping), exits 0 with a warning under `warn` while printing an `OUTCOME` line, and exits 2 on malformed YAML
