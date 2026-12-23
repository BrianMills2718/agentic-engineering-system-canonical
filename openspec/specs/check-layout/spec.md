# Whole-Tree Plan & Layout Governance Check

## Purpose

Whole-tree plan check (`lockstep check --repo`): enforces `lockstep.yaml` side-file validity, `governed:` folders (via either legacy `layout:` rows or 1-behavior OpenSpec capability convention), `document_homes:`, and check-mode configuration.

## Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta`, `docs` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams`, `mutation`, and `docs` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise), `core-model` SHALL be `warn` when absent,
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored for backward compatibility, while setting a retired check name to `warn`, `block`, or any other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-23: "ok do that" (add opt-in `docs` check defaulting to `off` when absent); earlier Brian, 2026-12-07, 2026-12-06, 2026-12-05, 2026-11-25, and 2026-11-11.

#### Scenario: A missing lockstep.yaml means every check blocks

- **GIVEN** a repository with no `lockstep.yaml` and a spec requirement with no implementer
- **WHEN** `lockstep check trace` runs
- **THEN** it exits 1 and prints `RESULT trace findings=2 exit=1`

#### Scenario: Warn prints a warning and exits zero

- **GIVEN** `checks: {trace: warn}` and a failing trace check
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `warning: trace failed` and exits 0

#### Scenario: Off skips the check and exits zero

- **GIVEN** `checks: {trace: off}`
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `skipped (off)`, runs nothing and exits 0

#### Scenario: Block set explicitly exits one and other checks keep their own mode

- **GIVEN** `checks: {trace: block, docmeta: off}`
- **WHEN** `lockstep check trace` and `lockstep check docmeta` run
- **THEN** trace exits 1 and docmeta is skipped with exit 0

#### Scenario: A bad mode or unknown check is an error

- **GIVEN** `checks: {trace: sometimes}`, or `checks: {nonsense: warn}`
- **WHEN** the settings are read
- **THEN** reading fails naming the value, and `lockstep check trace` exits 2

#### Scenario: Defaults when keys are absent

- **GIVEN** a `lockstep.yaml` with none of `checks`, `sources`, `owner`, `likec4`
- **WHEN** the settings are read
- **THEN** the human pattern is `brian`, the owner is unset and LikeC4 is `likec4@1.60.0`

#### Scenario: LikeC4 pin and owner are read

- **GIVEN** `likec4: 1.70.0` and `owner: Acme`
- **WHEN** the settings are read
- **THEN** LikeC4 is `likec4@1.70.0` and the owner is `Acme`

#### Scenario: Lockstep check without a name still runs the tree check

- **GIVEN** `lockstep check --repo PATH`
- **WHEN** the command runs
- **THEN** the whole-tree plan check runs, as before

#### Scenario: The lockstep command runs a named check

- **GIVEN** an installed Lockstep and a repository failing the trace check
- **WHEN** `lockstep check trace --repo PATH` runs as a process
- **THEN** it prints the trace RESULT line and exits 1

#### Scenario: The three switched-on checks are off when absent

- **GIVEN** a `lockstep.yaml` that does not name `layout`, `seams`, `mutation`, or `docs` (and has no `layout:`/`governed:`/`document_homes:`)
- **WHEN** the settings are read
- **THEN** `layout`, `seams`, `mutation`, and `docs` are `off`, `trace` and `maintainability` are `block`, retired `helper-reuse: off` is ignored while `helper-reuse: warn` or `block` exits 2 naming retirement, `mutation: on` reads as `block`, and `mutation.issue_repo` and `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

#### Scenario: Core model defaults to warn when absent

- **GIVEN** a `lockstep.yaml` that does not name `core-model` (and one that sets `checks: {core-model: block}` or `off`)
- **WHEN** the settings are read
- **THEN** `core-model` defaults to `warn` when absent and honors explicit `block` and `off`

### Requirement: Lockstep installs from AES canonical

Installing this repository SHALL provide the Python package `lockstep` and the commands `lockstep` and
`lockstep-hook`, which run Lockstep's whole-tree check and its agent edit hook. Running `lockstep --help`
or `lockstep -h` SHALL print the available subcommands and exit 0; an unknown subcommand or no arguments
SHALL print the same usage to stderr and exit 2.

Source: Brian, 2026-11-11, approving the one-tool design as written ("i approve single tool desing re d4"; `proposals/one-planning-tool/DESIGN.md`, slice 1); `--help` output approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations").

#### Scenario: The check runs from an install

- **GIVEN** this repository installed into a fresh environment
- **WHEN** `lockstep check --help` runs
- **THEN** it exits 0 and prints the check's usage

#### Scenario: Lockstep help lists subcommands

- **GIVEN** this repository installed
- **WHEN** `lockstep --help` runs
- **THEN** it exits 0 and names the `init`, `check`, `layout`, `plan`, `status`, `show` and `refresh` subcommands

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

### Requirement: Lockstep governs its own package

The design this repository ships says: Its opinionated approach starts with planned structure: name the behavioral units, the files that hold them, their public typed seams, the requirements they implement and the tests or other checks that establish success. Then implement inside those boundaries. In the layout route, OpenSpec owns behavior and `lockstep.yaml` owns file purpose, requirement links, test paths and optional exports. This repository SHALL govern its own domain and add-on packages directly by 1-behavior convention: its `lockstep.yaml` SHALL list `src/lockstep/ship_domain/`, `src/lockstep/guard_domain/`, `src/lockstep/checks_domain/`, and `src/aes_addons/worktree_cleanup/` under `governed:`, SHALL mark them `fixed:`, every non-`__init__.py`/`__main__.py` tracked module under those folders SHALL match an OpenSpec capability `openspec/specs/<kebab-name>/spec.md` and declare `Implements: <kebab-name>/...`, and its `.claude/settings.json` and `.codex/hooks.json` SHALL run `lockstep-hook` before edits.

Source: Brian, 2026-11-23, "i approve" to turning the full system on in AES (`https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`); 1-behavior convention governance replacing the hand-maintained `layout:` table approved by Brian, 2026-12-21.

#### Scenario: Every package file is planned and the hook refuses an unplanned one

- **GIVEN** this repository at HEAD
- **WHEN** its `lockstep.yaml` and client settings are read
- **THEN** every tracked behavior module under `src/lockstep/*_domain/` and `src/aes_addons/worktree_cleanup/` matches an OpenSpec capability and declares `Implements:`, all four governed folders are governed and fixed without a hand-maintained `layout:` table, both client settings run `lockstep-hook` on PreToolUse, and the hook refuses a write to an unplanned domain module `src/lockstep/checks_domain/not_planned.py`

### Requirement: AES plans every tracked file

This repository's `lockstep.yaml` SHALL govern its domain and add-on folders (`src/lockstep/ship_domain/`, `src/lockstep/guard_domain/`, `src/lockstep/checks_domain/`, `src/aes_addons/worktree_cleanup/`) directly by OpenSpec 1-behavior convention (without a hand-maintained `layout:` list) and SHALL set `file_index: true` so `lockstep check project` generates `generated/files.md` directly from each Git-tracked file's own file-local metadata (module docstring first sentence, Markdown front-matter `description:` / `## Purpose` / `# Heading`, or comment/type fallback), linked from `wiki/index.md`.

Source: Brian, 2026-11-13, AES #849 ("Every Git-tracked file must be reachable and summarized from `wiki/index.md`"); file-local index approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D4); retiring the hand-maintained `layout:` table in favor of convention-governed domain folders approved by Brian, 2026-12-21.

#### Scenario: Every tracked file has a planned row and the catalog page is current

- **GIVEN** this repository at HEAD
- **WHEN** its tracked files, `lockstep.yaml` and `generated/files.md` are read
- **THEN** `lockstep.yaml` governs the four behavior folders (`src/lockstep/*_domain/` and `src/aes_addons/worktree_cleanup/`) with `file_index: true` and no `layout:` table, `generated/files.md` is current with a file-local summary for every tracked file, and `wiki/index.md` links `generated/files.md`

### Requirement: Generated wiki pages need no layout row

A file under `docs/generated/wiki/` or `generated/wiki/` (as well as `docs/INDEX.md`, `docs/generated/files.md`, `generated/INDEX.md`, and `generated/files.md`) SHALL NOT be reported as unplanned in a layout repository, and the Markdown file cap SHALL NOT count it.

Source: Brian, 2026-12-23: "ok do that" (extend exemption to `docs/INDEX.md` and `docs/generated/`); earlier Brian, 2026-11-17.

#### Scenario: A generated page is not unplanned

- **GIVEN** a layout repository governing `.` and files `docs/generated/wiki/index.md` and `generated/wiki/index.md` with no layout row
- **WHEN** the whole-tree rule judges them
- **THEN** neither is reported as unplanned, and a file `generated/other.md` with no row still is

### Requirement: A layout row lists what its file implements

Lockstep SHALL report, as a layout problem, a layout row whose file names in an `Implements:` line a requirement
that the row's `implements` list leaves out, naming the row's path and each missing requirement ID, so that the plan
always names every requirement its code says it implements.

Source: Brian, 2026-11-27 18:50: "The plan row (5) is empty: implements: [], tests: []. Here the link runs only
through the docstring and the test marker, not through the plan. So the plan file can't tell you which requirements
this file is meant to cover." The check form (report the contradiction, not every empty row) is inferred by agent from
the 2026-11-28 measurement: 0 contradictions in a fresh template copy, 37 files in AES.

#### Scenario: A row that leaves out its file's requirement is reported

- **GIVEN** a laid-out file whose docstring says `Implements: greeting/greet-by-name` and whose row has `implements: []`
- **WHEN** the layout is checked, and `lockstep check` runs on the committed tree
- **THEN** the problem names the row's path and `greeting/greet-by-name`, and the check blocks; with the ID restored, neither reports it

### Requirement: A document outside its home is reported

When `lockstep.yaml` declares `document_homes:` (a mapping from a folder ending in `/`, or a file path, to what belongs there), Lockstep SHALL report, as a layout problem, every tracked Markdown file that sits under no declared home, naming the file and listing the homes. `README.md`, `AGENTS.md` and `CLAUDE.md` anywhere (any letter case), files under a hidden folder or a `tests/` folder, and a file a layout row names are not reported. A home written without its trailing `/` that names a folder holds that folder. A `lockstep.yaml` without `document_homes:` is not checked for misplaced documents. In addition, Lockstep SHALL deterministically report as a layout problem any tracked Markdown file under `research/` (excluding `research/raw/`) that declares a normative `### Requirement:` heading or an `Implements:` marker outside fenced code blocks, directing the author to promote accepted requirements into `openspec/specs/`.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (4A: standard concern roots and hard promotion wall from non-normative research/ into openspec/specs/); earlier Brian, 2026-11-27 19:05.

#### Scenario: A note outside every home is reported

- **GIVEN** `document_homes:` declaring `research/` and `docs/architecture/`, and a committed `docs/notes.md`
- **WHEN** the layout is checked
- **THEN** the problem names `docs/notes.md` and lists `research/` and `docs/architecture/`; moved to `research/notes.md`, it is not reported, and without `document_homes:` nothing is reported

#### Scenario: Normative requirement or Implements markers under research are reported

- **GIVEN** a repository with a tracked `research/findings.md` containing a `### Requirement:` heading or an `Implements:` line outside fenced code blocks (and a `research/raw/source.md` containing the same)
- **WHEN** `research_promotion_problems` and the whole-tree layout check run
- **THEN** `research/findings.md` is reported and blocked with guidance to promote into `openspec/specs/`, while `research/raw/source.md` and fenced code examples are not reported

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

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `accept`, `run-plan`, `record-tree`, `session-start`, `contract-lock`, and `criteria-coverage` lazily without top-level importing `agentic_engineering_system`. Invoking the retired `plan` subcommand SHALL print a retirement notice naming git `786ab0cd6` and exit 2.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" retiring `reads`/`record`/`replay` in 6A); earlier 2026-12-05. `contract-lock` and `criteria-coverage` added 2026-12-08 (Brian: "go", moving the deletion guards into lockstep). `plan` retirement reconciled 2026-12-18 (Brian: "proceed" after Muse Ember docs audit).

#### Scenario: The CLI dispatches the deletion guards

- **WHEN** `lockstep contract-lock --base nope` runs in a git repository
- **THEN** it exits 2 saying it cannot run

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`

#### Scenario: Retired plan subcommand exits 2 naming git 786ab0cd6

- **WHEN** `lockstep plan check` runs via `lockstep.cli:cli`
- **THEN** it exits 2 and prints a retirement message naming git `786ab0cd6`
