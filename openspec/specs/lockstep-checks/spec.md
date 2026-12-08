# lockstep-checks Specification

## Purpose

Lockstep validation, traceability, plan format, doc-fact projection, and packaging checks.

## Requirements

### Requirement: Trace: Every requirement has an implementer

The trace check SHALL fail when an OpenSpec requirement has no source module, class or function whose
docstring contains a line `Implements: <capability>/<requirement-slug>`.

Source: Brian, 2026-10-15: "we plan out with models and diagrams and then those are linked to tests presumablhy in a tdd way" Ported from code2-template `openspec/specs/trace/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Trace: Requirement without implementer fails

- **GIVEN** a spec with requirement "Do the thing" in capability "core"
- **WHEN** no source docstring says `Implements: core/do-the-thing`
- **THEN** the check reports `core/do-the-thing` as unimplemented and exits 1

#### Scenario: Trace: Implemented requirement passes

- **GIVEN** the same spec
- **WHEN** a source docstring says `Implements: core/do-the-thing`
- **THEN** the check reports no finding for that requirement

### Requirement: Trace: Every scenario has a test

The trace check SHALL fail when an OpenSpec scenario has no test decorated with
`@pytest.mark.req("<capability>/<scenario-slug>")`, and SHALL also report a `param-req-marker` finding when a test passes `pytest.mark.req(...)` inside `pytest.param(..., marks=...)` rather than as a test function decorator (so requirement markers are never silently ignored).

Source: Brian, 2026-10-15; `Q61` (`pytest.param(marks=...)` refusal inferred by agent, 2026-12-07).

#### Scenario: Trace: Scenario without test fails

- **GIVEN** a spec with scenario "It works" in capability "core"
- **WHEN** no test carries `req("core/it-works")`
- **THEN** the check reports `core/it-works` as untested and exits 1

#### Scenario: Trace: A req marker inside pytest.param is reported instead of silently ignored

- **GIVEN** a test file calling `pytest.param(1, marks=pytest.mark.req("core/it-works"))`
- **WHEN** `lockstep check trace` runs
- **THEN** it reports a `param-req-marker` finding naming `core/it-works` and the file:line, and exits 1

### Requirement: Trace: Unknown IDs fail

The trace check SHALL fail when a docstring or test marker names an ID that no spec defines.

Source: inferred by agent (a marker naming no planned ID means the plan and code disagree) Ported from code2-template `openspec/specs/trace/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Trace: Stale marker fails

- **GIVEN** a test marked `req("core/renamed-away")`
- **WHEN** no spec defines that scenario
- **THEN** the check reports the unknown ID with its file and exits 1

### Requirement: Trace: IDs from changes in progress are known

The trace check SHALL treat requirement and scenario IDs defined in an active change's spec delta
(`openspec/changes/<name>/specs/<capability>/spec.md`, archive excluded) as known, and SHALL not
require them to be implemented or tested until the change is archived.

Source: inferred by agent (needed so failing tests can be committed before the spec is archived) Ported from code2-template `openspec/specs/trace/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Trace: Test written for an active change passes trace

- **GIVEN** an active change whose delta adds scenario "It also works" to capability "core"
- **WHEN** a test carries `req("core/it-also-works")` and no code implements the new requirement yet
- **THEN** the check reports no finding for either ID

### Requirement: Trace: Source folders are configurable

The trace check SHALL search for `Implements:` lines in the folders listed under `[tool.lockstep] (or`[tool.code2check]`, its old name)
source` in `pyproject.toml`, and in `src` when none are listed.

Source: inferred by agent (existing repositories keep code outside src) Ported from code2-template `openspec/specs/trace/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Trace: Implementer outside src is found

- **GIVEN** `source = ["scripts"]` and a docstring in `scripts/tool.py` saying `Implements: core/do-the-thing`
- **WHEN** the trace check runs
- **THEN** it reports no unimplemented finding for `core/do-the-thing`

### Requirement: Trace: Test folders are configurable

The marker reader SHALL discover `@pytest.mark.req` in `test_*.py` files under the folders listed
in `[tool.lockstep] (or`[tool.code2check]`, its old name) tests` in `pyproject.toml`, defaulting to `tests` when omitted. Trace, status,
generated plan coverage and test-first SHALL use those same roots. Overlapping roots SHALL not
duplicate a discovered test marker.

Source: inferred by agent (existing source roots are configurable, but actual consumer repositories also keep tests outside the root tests directory; the same canonical marker reader must serve every linked view) Ported from code2-template `openspec/specs/trace/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Trace: Configured test folders feed trace

- **GIVEN** configured source and test folders outside `src` and root `tests`
- **WHEN** the trace check inspects the repository
- **THEN** it finds the implementer and the test there and reports no finding (code2check's status, show and projection views are not part of this slice)

#### Scenario: Trace: Overlapping test folders do not duplicate markers

- **GIVEN** configured test folders that overlap
- **WHEN** the marker reader finds a test
- **THEN** it reports that test marker once

### Requirement: Arch: Diagram becomes import contracts

`lockstep check arch gen` SHALL write one import-linter forbidden contract per diagram element that has
`python` metadata, forbidding direct imports of every other mapped element it has no relation to. When
LikeC4 reports the diagram invalid, it SHALL stop with LikeC4's errors and write no contracts.

Source: Brian, 2026-10-15: "we plan out with models and diagrams and then those are linked to tests presumablhy in a tdd way" Ported from code2-template `openspec/specs/arch/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Arch: Missing arrow forbids the import

- **GIVEN** elements cli, detect and apply mapped to Python modules, and only cli -> detect and cli -> apply
- **WHEN** contracts are generated
- **THEN** detect is forbidden to import cli and apply, apply is forbidden to import cli and detect, and cli is forbidden nothing

#### Scenario: Arch: Invalid diagram stops generation

- **GIVEN** a diagram that names a component `views`, which LikeC4 cannot parse
- **WHEN** the model is exported for contract generation
- **THEN** export raises an error carrying LikeC4's "Invalid" report, and no partial model is returned

### Requirement: Arch: Committed contracts match the diagram

`lockstep check arch check` SHALL exit 1 when the committed contracts file differs from what the current
diagram generates.

Source: inferred by agent (a stale contracts file would let the diagram drift) Ported from code2-template `openspec/specs/arch/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Arch: Diagram changed without regenerating

- **GIVEN** a committed contracts file generated from an older diagram
- **WHEN** the diagram gains a relation and the check runs
- **THEN** the check reports the file as out of date and exits 1

### Requirement: Test-first: New scenario tests fail before the change

`lockstep check test-first --base <rev>` SHALL run, against the base revision's source, every test marked
for a scenario that the current revision's specs or active changes define and the base revision's specs
and active changes do not, and exit 1 if any of them passes there.

Source: Brian, 2026-10-15: "we plan out with models and diagrams and then those are linked to tests presumablhy in a tdd way" Ported from code2-template `openspec/specs/test-first/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Test-first: Test that already passed is reported

- **GIVEN** a scenario added since the base and a test for it that passes on the base source
- **WHEN** the check runs
- **THEN** it reports the test as not proving the new behavior and exits 1

#### Scenario: Test-first: Test that failed before passes the check

- **GIVEN** a scenario added since the base and a test for it that fails on the base source
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: Test-first: A scenario in an active change is checked

- **GIVEN** a scenario written in an active change since the base and a test for it that passes on the base source
- **WHEN** the check runs
- **THEN** it reports the test as not proving the new behavior and exits 1

#### Scenario: Test-first: Archiving a change makes no scenario new

- **GIVEN** a change, present at the base, archived since so that its scenarios moved into the specs
- **WHEN** the check runs
- **THEN** it checks none of those scenarios' tests and exits 0

#### Scenario: Test-first: Configured test folders run against the base source

- **GIVEN** `[tool.lockstep] tests` names a folder outside `tests`, and a scenario added since the base with a test there that passes on the base source
- **WHEN** the check runs
- **THEN** it runs that test against the base source, reports it as passed before and exits 1

### Requirement: Test-first: A missing base revision is reported, not crashed

`lockstep check test-first --base <rev>` SHALL, when `<rev>` does not name a commit, check nothing,
report that the base was missing, and exit 0.

Source: inferred by agent (a new repository has no origin/main yet) Ported from code2-template `openspec/specs/test-first/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Test-first: New repository without a base passes with a skip notice

- **GIVEN** a repository whose base revision `origin/main` does not exist yet
- **WHEN** the check runs
- **THEN** it reports the check as skipped because the base is missing and exits 0

### Requirement: Test-first: Tests for existing behavior are exempt and counted

The test-first check SHALL not run a test marked `req(..., existing=True)` for a scenario that is new since the base, and SHALL report how many such tests it skipped. For a scenario whose text changed since the base, `existing=True` SHALL NOT exempt a test: it is run on the base source like any other test marked for that scenario.

Source: inferred by agent (working default awaiting Brian: tests marked existing=True for behavior that already worked are not run on the base revision, so existing repositories can adopt the format) Ported from code2-template `openspec/specs/test-first/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4). The changed-scenario sentence is inferred by agent, 2026-11-17 (once the text changes, the behavior it describes is not the existing one).

#### Scenario: Test-first: Existing-behavior test is skipped and counted

- **GIVEN** a scenario added since the base and its test, marked `existing=True`, that passes on the base
- **WHEN** the check runs
- **THEN** it exits 0 and lists the test as existing

#### Scenario: Test-first: An existing-behavior mark does not exempt a changed scenario

- **GIVEN** a scenario whose text differs from the base and whose only test, marked `existing=True`, passes on the base source
- **WHEN** the check runs
- **THEN** it reports `no-failing-test` for the scenario and exits 1

### Requirement: Sources: Every normative item names its source

The sources check SHALL fail when an OpenSpec requirement (in `openspec/specs` or an active change delta)
or a decision record in `docs/decisions/` has no `Source:` line, so nobody mistakes an agent's guess for
Brian's rule. A decision record may give a `Decider:` line instead.

Source: Brian, 2026-10-15: "this applies much more to normative docuemntation. i dont ingeneral care as much abotu the implemetnation"; "i approve" Ported from code2-template `openspec/specs/sources/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Sources: Requirement without source fails

- **GIVEN** a spec whose requirement "Do the thing" has no `Source:` line
- **WHEN** the sources check runs
- **THEN** it reports `core/do-the-thing` as missing a source and exits 1

#### Scenario: Sources: Decision without source fails

- **GIVEN** a decision record `docs/decisions/0001-x.md` with neither `Source:` nor `Decider:`
- **WHEN** the sources check runs
- **THEN** it reports `decision/0001-x` as missing a source and exits 1

#### Scenario: Sources: Labeled items pass and are classified

- **GIVEN** one requirement with `Source: Brian, 2026-10-15: "..."` and one with `Source: inferred by agent (...)`
- **WHEN** the sources check runs with `--json`
- **THEN** it exits 0 and lists the first as `brian` and the second as `inferred`

### Requirement: Docmeta: Every wiki page declares its type

The docmeta check SHALL report every Markdown page under `wiki/` whose OKF front matter is missing,
unparseable or has no non-empty `type`. `wiki/index.md` and `wiki/log.md` are exempt, because the OKF
conventions give the catalog and the chronicle no front matter.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9; earlier the same day: "maybe all docuemtnation should have like a lintable cleanup sstructured metadata?") Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Page without type fails

- **GIVEN** a wiki page whose front matter has a title but no `type`
- **WHEN** the docmeta check runs
- **THEN** it reports the page as `missing_type` and exits 1

#### Scenario: Docmeta: Index and log need no front matter

- **GIVEN** a wiki whose `index.md` and `log.md` have no front matter and whose other pages are clean
- **WHEN** the docmeta check runs
- **THEN** it exits 0

### Requirement: Docmeta: Current pages are checked within 60 days

The docmeta check SHALL report a page whose `status` is `current` (or absent, which means current)
when its `last_checked` date (YYYY-MM-DD) is more than 60 days old or missing.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Stale current page fails

- **GIVEN** a current page whose `last_checked` is 61 days before today
- **WHEN** the docmeta check runs
- **THEN** it reports the page as `stale` and exits 1

### Requirement: Docmeta: Superseded pages name a successor

The docmeta check SHALL report a page whose `status` is `superseded` and which has no `successor`.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Superseded page without successor fails

- **GIVEN** a page with `status: superseded` and no `successor`
- **WHEN** the docmeta check runs
- **THEN** it reports the page as `superseded_without_successor` and exits 1

### Requirement: Docmeta: One page owns each topic

The docmeta check SHALL report every topic listed in the `source_of_truth_for` of two or more pages,
naming the topic and each page.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Two owners of one topic fail

- **GIVEN** two pages that both list `system-model` in `source_of_truth_for`
- **WHEN** the docmeta check runs
- **THEN** it reports the topic `system-model` with both pages and exits 1

### Requirement: Docmeta: Every current page is within two links of the index

The docmeta check SHALL report every current page under `wiki/` that cannot be reached from
`wiki/index.md` by following at most two relative Markdown links.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D10) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Page three links away fails

- **GIVEN** a chain index → a → b → c of current pages
- **WHEN** the docmeta check runs
- **THEN** it reports `c` as `beyond_two_links` and not `a` or `b`, and exits 1

### Requirement: Docmeta: Field values have their allowed form

The docmeta check SHALL report a `status` other than `current`, `history` or `superseded`, a
`last_checked` that is not a YYYY-MM-DD date, and a `source_of_truth_for` that is not a list. Other
keys are allowed, as OKF permits.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9 field list) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Unknown status fails

- **GIVEN** a page with `status: draft`
- **WHEN** the docmeta check runs
- **THEN** it reports the page as `invalid_field` and exits 1

### Requirement: Docmeta: Count line and exit status

The docmeta check SHALL print one count line
`docmeta: pages=N missing_type=N stale=N superseded_without_successor=N topics_with_two_owners=N beyond_two_links=N invalid_field=N`
then one line per finding (path and reason), and exit 0 when there is no finding and 1 otherwise. A
repository with no `wiki/` folder prints the count line with `pages=0` and exits 0.

Source: Brian, 2026-11-05: "ok i approve all this" (doc-consolidation plan D9: runs in seconds in each repository's merge check) Ported from code2-template `openspec/specs/docmeta/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Docmeta: Clean wiki passes

- **GIVEN** a wiki whose pages all have valid fields and sit within two links of the index
- **WHEN** the docmeta check runs on its path
- **THEN** it prints the count line with every finding count 0 and exits 0

#### Scenario: Docmeta: Repository without wiki passes

- **GIVEN** a folder with no `wiki/`
- **WHEN** the docmeta check runs
- **THEN** it prints `pages=0` and exits 0

#### Scenario: Sources: A configured human pattern replaces the default

- **GIVEN** `lockstep.yaml` with `sources: {human_pattern: dana}` and a requirement whose `Source:` line starts with "Dana"
- **WHEN** the sources check runs with `--json`
- **THEN** it lists that requirement as `brian` (the human class), where without the setting it is `other`

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise), `core-model` SHALL be `warn` when absent,
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored for backward compatibility, while setting a retired check name to `warn`, `block`, or any other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-07 (Option A Phase 3: `core-model` defaults to `warn` for adopt-when-changed compatibility); earlier Brian, 2026-12-07, 2026-12-06, 2026-12-05, 2026-11-25, and 2026-11-11.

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

- **GIVEN** a `lockstep.yaml` that does not name `layout`, `seams`, or `mutation` (and has no `layout:`/`governed:`/`document_homes:`)
- **WHEN** the settings are read
- **THEN** `layout`, `seams`, and `mutation` are `off`, `trace` and `maintainability` are `block`, retired `helper-reuse: off` is ignored while `helper-reuse: warn` or `block` exits 2 naming retirement, `mutation: on` reads as `block`, and `mutation.issue_repo` and `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

#### Scenario: Core model defaults to warn when absent

- **GIVEN** a `lockstep.yaml` that does not name `core-model` (and one that sets `checks: {core-model: block}` or `off`)
- **WHEN** the settings are read
- **THEN** `core-model` defaults to `warn` when absent and honors explicit `block` and `off`

### Requirement: Arch: Code imports match the diagram

`lockstep check arch check`, when the committed contracts file matches the diagram, SHALL run the contracts against the code with import-linter and exit 1 when any contract is broken, printing the broken contract and the importing module. When import-linter is not installed it SHALL print that and exit 1; it SHALL NOT pass. When the diagram maps no Python packages there is nothing to check, and it SHALL pass without running import-linter.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json

#### Scenario: Arch: An import the diagram forbids is refused

- **GIVEN** a current contracts file forbidding `app.detect` to import `app.cli`
- **WHEN** `app.detect` imports `app.cli` and the check runs
- **THEN** the check exits 1 and its output names the broken contract and `app.detect`

#### Scenario: Arch: Missing import-linter fails loudly

- **GIVEN** a current contracts file and no `lint-imports` command
- **WHEN** the check runs
- **THEN** it prints that import-linter is not installed and exits 1

#### Scenario: Arch: A diagram that maps no packages passes

- **GIVEN** a diagram whose elements map no Python packages
- **WHEN** the check runs
- **THEN** it passes without running import-linter

### Requirement: Arch: A diagram check that cannot run fails as a tool failure

`lockstep check arch` SHALL report that LikeC4 could not be run, and SHALL NOT report the diagram
invalid, when `npx` is absent or cannot be started, when `npx likec4 validate` exits non-zero without
LikeC4 having run, or when the JSON export of an already-validated diagram fails. Whether LikeC4 ran
SHALL be decided by running it against no diagram, not by matching words in its output. Each of these
SHALL print `RESULT arch-<action> tool_unavailable=1 exit=1` and exit 1: a check that did not run must
fail, not pass. A diagram LikeC4 read and rejected SHALL still be reported `invalid_diagram=1`.

Source: inferred by agent from the 2026-11-18 nightly failure in `BrianMills2718/enforced-planning`: a valid diagram was reported `invalid_diagram=1` because npm could not write a shared cache containing root-owned directories, which made the run look like a repository defect. Same distinction the module already makes with `ImportLinterMissing`.

#### Scenario: Arch: A missing npx is a tool failure

- **GIVEN** no `npx` on PATH
- **WHEN** `lockstep check arch check` runs
- **THEN** it says npx is not installed, prints `tool_unavailable=1`, does not print `invalid_diagram`, exits 1, and runs no npx

#### Scenario: Arch: A LikeC4 that cannot start is a tool failure

- **GIVEN** an npx whose `validate` and `--version` both exit non-zero, reporting an unwritable npm cache
- **WHEN** `lockstep check arch check` runs
- **THEN** it carries npm's own report, prints `tool_unavailable=1`, does not print `invalid_diagram`, and exits 1

#### Scenario: Arch: A failing diagram export is a tool failure

- **GIVEN** a diagram LikeC4 validates and a JSON export that exits non-zero
- **WHEN** `lockstep check arch check` runs
- **THEN** it prints `tool_unavailable=1`, does not print `invalid_diagram`, and exits 1

### Requirement: Test-first: A test run that cannot start fails the check

`lockstep check test-first` SHALL exit 1 with a message saying pytest could not run when running the new tests on the base source produces no test report (pytest missing from Lockstep's environment, or a usage error); it SHALL NOT report the tests as not passing before.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json

#### Scenario: Test-first: Pytest that cannot run fails loudly

- **GIVEN** a new scenario with a marked test and a Python that cannot run pytest
- **WHEN** the check runs
- **THEN** it prints "pytest could not run" and exits 1

### Requirement: Instructions: The agent chain fits its budget

The instructions check SHALL report `payload_over_cap` when the byte sizes of the chain files that exist (default
`~/code2/AGENTS.md`, the project-root file Codex reads above the repository's own; `--chain FILE`, repeatable, or
`INSTRUCTION_CHAIN` separated by the path separator, replace it) plus the repository's root `AGENTS.md` add up to more
than 32,768 bytes, and `root_oversized` when the root `AGENTS.md` alone is more than 12,000 bytes. The global
`~/.codex/AGENTS.md` SHALL NOT be counted, because Codex's budget (`project_doc_max_bytes`) applies to project files
only.

Source: Brian, 2026-11-17: "leets figure this out re core.md this has to be testable and resarch able and might alreayd
be docuemtned"; Codex source `codex-rs/core/src/agents_md_manager.rs` (openai/codex 8011b92b): "The limit applies only
to project files." The 12 KB root guidance is in the `instruction-surfaces` skill.

#### Scenario: Instructions: An oversized root fails

- **GIVEN** a repository whose root `AGENTS.md` is 13,000 bytes
- **WHEN** `lockstep check instructions` runs
- **THEN** it reports `root_oversized` and exits 1

#### Scenario: Instructions: A chain over the cap fails

- **GIVEN** a 30,000-byte chain file and a 5,000-byte root `AGENTS.md`
- **WHEN** the check runs with that chain
- **THEN** it reports `payload_over_cap` and exits 1

### Requirement: Instructions: No CLAUDE.md with its own content

The instructions check SHALL report `claude_md_content` for every `CLAUDE.md` in the repository (outside `.git`,
`node_modules`, virtual environments, `worktrees` and `*_worktrees` folders) whose content is anything other than the
single line `@AGENTS.md`. A pure pointer is counted, not reported.

Source: Brian, 2026-11-17: "shouldnt it be no claude.md since claud code supports agents.md now but codex doesnt
supprot claude.md?"; Claude Code reads `AGENTS.md` only when no `CLAUDE.md` is in or above the working directory
(https://code.claude.com/docs/en/memory.md), and Codex never reads `CLAUDE.md`.

#### Scenario: Instructions: A CLAUDE.md with content fails

- **GIVEN** a repository with a `CLAUDE.md` holding rules
- **WHEN** the check runs
- **THEN** it reports `claude_md_content` for that file and exits 1

#### Scenario: Instructions: A pointer CLAUDE.md passes

- **GIVEN** a `CLAUDE.md` holding only `@AGENTS.md`
- **WHEN** the check runs
- **THEN** it reports no finding for it

### Requirement: Instructions: A nested file repeats nothing from its parents

The instructions check SHALL report `duplicated` for a nested `AGENTS.md` that has three or more lines of 40 or more
characters, after trimming, identical to lines of an `AGENTS.md` above it in the same repository.

Source: Brian, 2026-11-17: "basically you work your way up from the most nested dir and each parent dir only gets what
is relevant" and the policy's delta-only rule, "children do not restate parent policy"
(`project-meta/docs/ops/SUBTREE_INSTRUCTION_HIERARCHY.md`).

#### Scenario: Instructions: A repeated parent block fails

- **GIVEN** a nested `AGENTS.md` that copies three long lines from the root `AGENTS.md`
- **WHEN** the check runs
- **THEN** it reports `duplicated` for the nested file and exits 1

### Requirement: Instructions: Count line and exit status

The instructions check SHALL print one count line `instructions: files=N payload_bytes=N payload_over_cap=N
root_oversized=N claude_md_content=N duplicated=N`, then one line per finding (kind, path, reason), and exit 0 when
there is no finding and 1 otherwise. A repository with no `AGENTS.md` prints the count line with `files=0` and exits 0.

Source: inferred by agent, from the docmeta check's output form.

#### Scenario: Instructions: A clean repository passes

- **GIVEN** a repository with a 2,000-byte root `AGENTS.md`
- **WHEN** the check runs
- **THEN** every count but `files` and `payload_bytes` is 0 and it exits 0

### Requirement: Changed: Requirements that differ from the base are listed with their code and tests

`lockstep check changed --base <rev>` SHALL compare the text of every requirement and scenario in the plan at the current revision (`openspec/specs/` with the spec deltas of active changes applied over it) with the plan at the base revision, treating runs of whitespace as one space. It SHALL print, for each requirement that is new, removed, or whose statement or any scenario is new, removed or different: the requirement ID and its kind (`new`, `changed` or `removed`), which parts differ, the symbols whose docstrings implement it, the tests marked for its scenarios, each labelled `changed`, `unchanged` or `new` against the base revision's copy of that test function, and the plan that names it. `--json` SHALL print the same as JSON. It SHALL read the base revision from git without changing the working tree.

Source: Brian, 2026-11-17: "if there is a change in the nromative docuemtnation then that normative docuemtnation gets updated and then the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842; approved for build 2026-11-17, "i approve"). The output columns are inferred by agent.

#### Scenario: Changed: A reworded requirement is listed with its implementer and tests

- **GIVEN** a requirement whose statement differs from the base, with an implementing docstring and a marked test that is the same as at the base
- **WHEN** `lockstep check changed --base <rev>` runs
- **THEN** it lists the requirement as `changed`, names the implementing symbol, and labels the test `unchanged`

#### Scenario: Changed: Re-wrapped text is not a change

- **GIVEN** a requirement whose statement differs from the base only in line breaks and spacing
- **WHEN** the check runs
- **THEN** it lists nothing and exits 0

#### Scenario: Changed: A changed scenario marks its requirement changed

- **GIVEN** a requirement whose statement is the same as at the base and one of whose scenarios has different text
- **WHEN** the check runs
- **THEN** it lists the requirement as `changed` and names that scenario as the part that differs

#### Scenario: Changed: Text in an active change counts before it is archived

- **GIVEN** an active change whose spec delta gives an existing requirement a different statement
- **WHEN** the check runs
- **THEN** it lists the requirement as `changed` and names the change as its plan

#### Scenario: Changed: A test edited since the base is labelled changed

- **GIVEN** a changed requirement whose marked test function differs from the base revision's copy
- **WHEN** the check runs
- **THEN** the test is labelled `changed`

### Requirement: Changed: Every listed requirement is named by a plan in the same change set

The changed check SHALL report a listed requirement as `unplanned` and exit 1 when no plan that is new or different from the base revision names it. A plan names a requirement when it is an OpenSpec change (active, or archived since the base) whose spec delta has a heading for that requirement, or a page in `docs/plans/` or an OpenSpec change's `proposal.md` whose `Closes:` or `Wording-only:` line lists the requirement ID.

Source: Brian, 2026-11-17: "the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842; approved for build 2026-11-17, "i approve"). Which files count as a plan is inferred by agent (the two places `lockstep status` already reads a `Closes:` line from).

#### Scenario: Changed: A spec edited with no plan is unplanned

- **GIVEN** a requirement whose statement was edited in `openspec/specs/` since the base, and no change or plan page added or edited since the base
- **WHEN** the check runs
- **THEN** it reports the requirement as `unplanned` and exits 1

#### Scenario: Changed: An archived change in the same change set is its plan

- **GIVEN** a requirement whose statement differs from the base, and a change archived since the base whose spec delta has a heading for it
- **WHEN** the check runs
- **THEN** it names the archived change as the plan and reports no `unplanned` finding

#### Scenario: Changed: A plan page that was not touched does not count

- **GIVEN** a requirement whose statement differs from the base, and a page in `docs/plans/` with a `Closes:` line for it that is identical at the base
- **WHEN** the check runs
- **THEN** it reports the requirement as `unplanned`

### Requirement: Changed: A changed statement needs a changed scenario or a wording-only declaration

The changed check SHALL report `no-scenario-changed` and exit 1 when a requirement's statement differs from the base while none of its scenarios is new or different, unless a plan that is new or different from the base lists the requirement ID on a `Wording-only:` line. It SHALL print each wording-only declaration it accepted with the plan's path, and count them in its count line. A `Wording-only:` line MAY list scenario IDs as well as requirement IDs; a requirement ID covers its statement and all its scenarios.

Source: inferred by agent (a statement that changes while every scenario stays the same leaves nothing to test the change; the declaration is the one typed statement in the design and is printed so it can be read. Follows code2-workspace decision 0006, "a gap closes only through new evidence").

#### Scenario: Changed: A statement changed with no scenario changed fails

- **GIVEN** a requirement, named by a plan in the same change set, whose statement differs from the base and whose scenarios are all the same
- **WHEN** the check runs
- **THEN** it reports `no-scenario-changed` for the requirement and exits 1

#### Scenario: Changed: A wording-only declaration is accepted and printed

- **GIVEN** the same requirement, and a plan in the same change set with the line `Wording-only: <requirement id>`
- **WHEN** the check runs
- **THEN** it exits 0, prints the declaration with the plan's path, and its count line has `wording_only=1`

### Requirement: Changed: Count line and exit status

The changed check SHALL end with the line `RESULT changed requirements=<n> unplanned=<n> no_scenario=<n> wording_only=<n> small=<n> full=<n> no_plan_size=<n> no_planning_package=<n> exit=<0|1>`, exiting 1 when `unplanned`, `no_scenario` or `no_planning_package` is above zero; `no_plan_size` counts warnings and SHALL NOT change the exit status. `small` and `full` SHALL count the listed requirements of each size. When `<rev>` does not name a commit it SHALL check nothing, print `RESULT changed skipped="base <rev> not found" exit=0` and exit 0. `changed` SHALL be a check name in `lockstep.yaml` with the same `block`, `warn` and `off` modes as the other checks.

Source: inferred by agent (the same count-line, missing-base and mode rules the other Lockstep checks follow; the four size fields count what the plan-size requirement reports). Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs", approving the 2026-12-08 gate review's recommendation to demote the plan-size finding to a warning (0 real catches in 6 refusals; the fix was always one line).

#### Scenario: Changed: Nothing changed gives a zero count and exit 0

- **GIVEN** a repository whose plan is the same as at the base
- **WHEN** the check runs
- **THEN** its last line is `RESULT changed requirements=0 unplanned=0 no_scenario=0 wording_only=0 small=0 full=0 no_plan_size=0 no_planning_package=0 exit=0`

#### Scenario: Changed: A missing base is reported, not crashed

- **GIVEN** a base revision that does not exist
- **WHEN** the check runs
- **THEN** it prints the skipped line and exits 0

#### Scenario: Changed: Mode off skips the check

- **GIVEN** `lockstep.yaml` with `checks: {changed: off}`
- **WHEN** `lockstep check changed` runs
- **THEN** it prints `skipped (off)` and exits 0

#### Scenario: Changed: A missing plan size is counted without failing

- **GIVEN** a repository with `planning.gate` set to `block`, and a requirement whose only finding is `no-plan-size`
- **WHEN** the check runs
- **THEN** the count line has `no_plan_size=1` and ends `exit=0`, and it exits 0

### Requirement: Test-first: A changed scenario needs a test that fails before the change

`lockstep check test-first --base <rev>` SHALL, for each scenario that both revisions define and whose text differs (runs of whitespace counting as one space; text from an active change's spec delta replacing the spec's), run every test marked for it against the base revision's source, and SHALL report `no-failing-test <scenario id>` and exit 1 when none of them fails there. It SHALL NOT check a scenario that a plan new or different from the base declares on a `Wording-only:` line, by its own ID or its requirement's. Its count line SHALL add `changed=<n>`, the number of changed scenarios checked, and `no_failing_test=<n>`.

Source: Brian, 2026-10-15: "we plan out with models and diagrams and then those are linked to tests presumablhy in a tdd way"; Brian, 2026-11-17: "the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842). That one failing test is enough for a changed scenario, where every test must fail for a new one, is inferred by agent (a changed scenario keeps tests for the parts that did not change).

#### Scenario: Test-first: A changed scenario whose tests all pass on the base fails the check

- **GIVEN** a scenario whose text differs from the base and whose only test passes on the base source
- **WHEN** the check runs
- **THEN** it reports `no-failing-test` for the scenario and exits 1

#### Scenario: Test-first: One test that fails on the base is enough for a changed scenario

- **GIVEN** a scenario whose text differs from the base, with one test that passes on the base source and one that fails there
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: Test-first: A wording-only scenario is not checked

- **GIVEN** a scenario whose text differs from the base, whose only test passes on the base source, and a plan in the same change set with `Wording-only:` listing its requirement
- **WHEN** the check runs
- **THEN** it exits 0

### Requirement: Changed and test-first: The base is where the branch started

`lockstep check changed --base <rev>` and `lockstep check test-first --base <rev>` SHALL compare the current revision with the merge base of `<rev>` and the current commit, so that what was merged into `<rev>` after the branch started is not counted as this branch's change. When `<rev>` and the current commit share no history, or the repository has no commit yet, they SHALL compare with `<rev>` itself.

Source: inferred by agent, from the first run of the changed check on a branch behind `origin/main` (2026-11-17): four requirements merged there after the branch started were listed as removed and unplanned.

#### Scenario: Changed: A requirement added on the base branch after the branch started is not listed

- **GIVEN** a branch that changed no requirement, and a requirement added on `main` after the branch started
- **WHEN** `lockstep check changed --base main` runs on the branch
- **THEN** it lists no requirement and exits 0

#### Scenario: Test-first: A scenario reworded on the base branch after the branch started is not checked

- **GIVEN** a branch that changed no scenario, and a scenario reworded on `main` after the branch started
- **WHEN** `lockstep check test-first --base main` runs on the branch
- **THEN** it checks no changed scenario and exits 0

### Requirement: Trace: A marked quote matches its requirement

The trace check SHALL read, in every Markdown file tracked by git outside `openspec/`, each passage between `<!-- lockstep quote: <requirement id> -->` and `<!-- /lockstep quote -->`. It SHALL report `stale-quote` and fail when the passage, with runs of whitespace counting as one space, does not appear in the text of that requirement or of one of its scenarios, in `openspec/specs/` or in an active change's spec delta. It SHALL report `unknown` when no spec or active change defines the ID, and `unclosed-quote` when a start marker has no end marker after it in the same file. Each finding SHALL name the file and line of the start marker. A marker inside a code span or a fenced code block is shown as code, not used as a marker, and SHALL be skipped; a passage SHALL be compared with its code words kept. In a folder that is not a git repository it SHALL read every Markdown file outside `openspec/` and folders whose name starts with a dot.

Source: Brian, 2026-10-22: "this doc string linkage system where the normative and docs tring stuff and gaps and planns would stay algined over time" (code2-workspace decision 0006); Brian, 2026-11-17: "if there is a change in the nromative docuemtnation ..." (code2-workspace issue 842, where seven hand-typed copies of one requirement's number stayed unchanged after the requirement changed). The marker form is inferred by agent.

#### Scenario: Trace: A quote that matches passes

- **GIVEN** a Markdown file with a marked passage that appears word for word in its requirement's statement
- **WHEN** the trace check runs
- **THEN** it reports no finding for the passage

#### Scenario: Trace: A quote left behind by a changed requirement fails

- **GIVEN** the same file after the requirement's statement changed so that the passage no longer appears in it
- **WHEN** the trace check runs
- **THEN** it reports `stale-quote` with the file and line, and exits 1

#### Scenario: Trace: A quote of a scenario's text passes

- **GIVEN** a marked passage that appears in the text of one of the requirement's scenarios
- **WHEN** the trace check runs
- **THEN** it reports no finding for the passage

#### Scenario: Trace: A quote of an unknown requirement fails

- **GIVEN** a marked passage naming an ID no spec defines
- **WHEN** the trace check runs
- **THEN** it reports `unknown` for the passage and exits 1

#### Scenario: Trace: A quote matching an active change's text passes

- **GIVEN** a marked passage that appears only in an active change's spec delta for that requirement
- **WHEN** the trace check runs
- **THEN** it reports no finding for the passage

#### Scenario: Trace: A start marker with no end marker fails

- **GIVEN** a Markdown file with a start marker and no end marker after it
- **WHEN** the trace check runs
- **THEN** it reports `unclosed-quote` with the file and line, and exits 1

#### Scenario: Trace: A marker written as code is not a quote

- **GIVEN** a Markdown file that shows the marker inside backticks and inside a fenced block
- **WHEN** the trace check runs
- **THEN** it reports no finding for those lines

#### Scenario: Trace: A quoted passage keeps its code words

- **GIVEN** a marked passage containing a backticked command that appears in its requirement's statement
- **WHEN** the trace check runs
- **THEN** it reports no finding for the passage

### Requirement: Changed: Documents that quote a listed requirement are listed with it

The changed check SHALL print, for each requirement it lists, every marked quote of it (`<!-- lockstep quote: <id> -->` in a tracked Markdown file outside `openspec/`) as `<path>:<line>` with the label `current` when the passage appears in the requirement's or its scenarios' current text and `stale` when it does not, and SHALL include them in its JSON output.

Source: Brian, 2026-11-17: "if there is a change in the nromative docuemtnation then that normative docuemtnation gets updated and then the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842). Inferred by agent: that the list shows documents beside code and tests.

#### Scenario: Changed: A document quoting a changed requirement is listed as stale

- **GIVEN** a requirement whose statement differs from the base and a Markdown file with a marked quote of the old statement's words
- **WHEN** `lockstep check changed --base <rev>` runs
- **THEN** the requirement's block names the file and line with the label `stale`

### Requirement: Changed: Every plan that names a listed requirement states its size

The changed check SHALL read, in each plan that names a listed requirement, every line `Plan size: small` or `Plan size: full` that stands outside a fenced code block: in the `proposal.md` of an OpenSpec change, or in the page itself for a page in `docs/plans/`. A listed requirement's size SHALL be `full` when any plan naming it says `full`, otherwise `small` when one says `small`. When `planning.gate` in `lockstep.yaml` is enabled (`warn` or `block`), the check SHALL report `no-plan-size` as a warning, without exiting 1, for a listed requirement that a plan names when no plan naming it gives a size, and the warning SHALL name the file the line belongs in; when `planning.gate` is `off` (the default), omitting `Plan size:` SHALL NOT report `no-plan-size`. For a requirement whose size is explicitly `full`, regardless of `planning.gate`, it SHALL report `no-planning-package` and exit 1 unless a plan naming it has, outside a fenced code block, a line `Planning package: <path>` (the path with or without backticks) whose path is a file in the repository. It SHALL print each listed requirement's size in its text block and include it in its JSON output. A requirement reported `unplanned` SHALL get no size finding.

Source: Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs" (gate review: demote the plan-size finding to a warning); Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (3A: remove Company Planning Plan size ceremony when planning.gate is off); earlier Brian, 2026-11-17 (Decision 7A).

#### Scenario: Changed: A plan marked small passes

- **GIVEN** a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has the line `Plan size: small`
- **WHEN** the check runs
- **THEN** the requirement's block prints the size `small`, there is no size finding, the count line has `small=1`, and it exits 0

#### Scenario: Changed: A plan with no size line passes when planning gate is off

- **GIVEN** a repository with `planning.gate` unset or `off`, a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has no `Plan size:` line
- **WHEN** the check runs
- **THEN** there is no `no-plan-size` finding, the count line has `no_plan_size=0`, and it exits 0

#### Scenario: Changed: A plan with no size line is a warning when the planning gate is on

- **GIVEN** a repository with `planning.gate` set to `warn` or `block`, a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has no `Plan size:` line
- **WHEN** the check runs
- **THEN** it reports a `no-plan-size` warning for the requirement with the path of that `proposal.md`, the count line has `no_plan_size=1`, and it exits 0

#### Scenario: Changed: A size line inside a code block does not count

- **GIVEN** the same change in a repository with `planning.gate` set to `warn` or `block`, whose `proposal.md` has the line `Plan size: small` only inside a fenced code block
- **WHEN** the check runs
- **THEN** it reports a `no-plan-size` warning for the requirement and exits 0

#### Scenario: Changed: A full plan that names an existing planning package passes

- **GIVEN** a plan naming the requirement with the lines `Plan size: full` and `Planning package: docs/planning/planning-package.json`, and that file present in the repository
- **WHEN** the check runs
- **THEN** the requirement's block prints the size `full`, there is no size finding, the count line has `full=1`, and it exits 0

#### Scenario: Changed: A full plan with no planning package line fails

- **GIVEN** a plan naming the requirement with the line `Plan size: full` and no `Planning package:` line
- **WHEN** the check runs
- **THEN** it reports `no-planning-package` for the requirement, the count line has `no_planning_package=1`, and it exits 1

#### Scenario: Changed: A full plan naming a planning package that does not exist fails

- **GIVEN** a plan naming the requirement with the lines `Plan size: full` and `Planning package: docs/planning/missing.json`, and no such file in the repository
- **WHEN** the check runs
- **THEN** it reports `no-planning-package` for the requirement, naming the missing path, and exits 1

#### Scenario: Changed: Small in one plan and full in another counts as full

- **GIVEN** two plans naming the requirement, one with `Plan size: small` and one with `Plan size: full` and a `Planning package:` line naming a file that exists
- **WHEN** the check runs
- **THEN** the requirement's size is `full`, and the count line has `small=0` and `full=1`

#### Scenario: Changed: An unplanned requirement gets no size finding

- **GIVEN** a requirement whose statement was edited in `openspec/specs/` since the base, and no change or plan page added or edited since the base
- **WHEN** the check runs
- **THEN** it reports `unplanned` for the requirement and no `no-plan-size`, and the count line has `no_plan_size=0`

### Requirement: Trace: Comment lines in configured files implement requirements

The trace check SHALL also read `Implements:` lines in the files, and the files under the folders, listed in
`[tool.lockstep] comment_sources` in `pyproject.toml`: a line whose text, after optional leading space and a
comment opener (`#`, `{#`, `//` or `<!--`), starts with `Implements:`, naming one or more IDs separated by
commas, with any closing `#}` or `-->` removed. A line with no comment opener (such as a docstring line in a `.py.jinja` file) is not read. With no
`comment_sources`, no such file is read.

Source: Brian, 2026-11-23: "i approve", item (c) of `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`; open question Q50
in `docs/planning/open-questions.json` (recommendation "Yes, for configured paths only").

#### Scenario: Trace: A Jinja comment in a configured folder implements a requirement

- **GIVEN** `comment_sources = ["template"]` and `template/Makefile.jinja` holding `{# Implements: core/do-the-thing #}`
- **WHEN** the trace check runs
- **THEN** it reports no unimplemented finding for `core/do-the-thing`

#### Scenario: Trace: A docstring line in a configured folder is not read

- **GIVEN** `comment_sources = ["template"]` and `template/core.py.jinja` whose docstring says `Implements: other/unknown`
- **WHEN** the trace check runs
- **THEN** it reports no finding for `other/unknown`

#### Scenario: Trace: An unconfigured file is not read

- **GIVEN** no `comment_sources` and `copier.yml` holding `# Implements: core/do-the-thing`
- **WHEN** the trace check runs
- **THEN** it reports `core/do-the-thing` as unimplemented

### Requirement: Sources: The statement comes before its Source line

The sources check SHALL fail when an OpenSpec requirement's first paragraph is its `Source:` line, printing
`source-first <id>` with the file, so every requirement reads statement first and the spec reader never takes an
empty statement.

Source: Brian, 2026-11-23: "i approve", to Q49 in `docs/planning/open-questions.json` ("Should every requirement put
its statement first and its `Source:` line after it, checked by `lockstep check`?").

#### Scenario: Sources: A Source line before the statement fails

- **GIVEN** a requirement whose first line under its heading is `Source: Brian, 2026-11-23: "yes"` and whose statement follows
- **WHEN** `lockstep check sources` runs
- **THEN** it prints `source-first` with that requirement's ID and exits 1, and once the statement comes first it reports nothing for it

### Requirement: Suppressions: An added suppression comment names its reason

`lockstep check suppressions --base <rev>` SHALL read the lines added between where the branch started (as for the
changed check) and the working tree in tracked `.py` files, and report each added line holding `# noqa`,
`# type: ignore`, `# pyright: ignore` or `# pylint: disable` that is not followed, later on the same line, by a
further `#` comment of at least three words, printing `unreasoned <path>:<line> <directive>`. Lines present at the
base SHALL never be reported.

Source: Brian, 2026-11-24: "i approve adding the redit ideas to the plan and i will trust your jdugement on the
impelemtnation prirotiy" (this session; plan in `.project-brain/now.md`). The reason format and the three-word
minimum are inferred by agent: mypy rejects `# type: ignore[x] -- reason` and accepts a further `#` comment.

#### Scenario: Suppressions: An added noqa with no reason fails

- **GIVEN** a branch that adds the line `import os  # noqa: F401` to a tracked Python file
- **WHEN** `lockstep check suppressions --base main` runs
- **THEN** it prints `unreasoned` with that file and line and exits 1

#### Scenario: Suppressions: A reason after the directive passes

- **GIVEN** a branch that adds `import os  # noqa: F401  # re-exported for the plugin loader` and `x = f()  # type: ignore[no-untyped-call]  # vendored stub has no types`
- **WHEN** `lockstep check suppressions --base main` runs
- **THEN** it reports neither line and exits 0

#### Scenario: Suppressions: A suppression already at the base is not judged

- **GIVEN** a file that holds `import os  # noqa: F401` at the base and a branch that changes a different line of it
- **WHEN** `lockstep check suppressions --base main` runs
- **THEN** it reports nothing and exits 0

### Requirement: Suppressions: An added import-linter ignore names its reason

The suppressions check SHALL report each entry added to an import-linter `ignore_imports` list with no reason,
printing `unreasoned <path>:<line> ignore_imports`. In `.importlinter` and `setup.cfg` the reason SHALL be a `#` or `;`
comment line of at least three words directly above the entry; in `pyproject.toml` it SHALL be a `#` comment of at
least three words on the entry's line.

Source: as the requirement above (Brian, 2026-11-24). Inferred by agent: import-linter reads `.importlinter` with
configparser, which strips a full-line comment and keeps an inline `#` as part of the value.

#### Scenario: Suppressions: An INI ignore needs a comment line above it

- **GIVEN** a branch that adds two entries under `ignore_imports` in `.importlinter`, one directly below `# the CLI wires the adapter in` and one with no comment above it
- **WHEN** `lockstep check suppressions --base main` runs
- **THEN** it reports only the entry with no comment above it and exits 1

### Requirement: Suppressions: Count line and exit status

The suppressions check SHALL end with `RESULT suppressions added=<n> reasoned=<n> unreasoned=<n> exit=<0|1>`,
counting added suppressions, and exit 1 when `unreasoned` is above zero. When `<rev>` names no commit it SHALL
check nothing, print `RESULT suppressions skipped="base <rev> not found" exit=0` and exit 0.

Source: as the requirements above (Brian, 2026-11-24); the line shape follows the changed check's.

#### Scenario: Suppressions: A base that names no commit skips

- **GIVEN** a repository with no revision named `nope`
- **WHEN** `lockstep check suppressions --base nope` runs
- **THEN** it prints `RESULT suppressions skipped="base nope not found" exit=0` and exits 0

### Requirement: Maintainability: Only findings the branch adds fail

`lockstep check maintainability --base <rev>` SHALL compare the merge base with the working tree over the Python
files under `--folders` (default `src,scripts`) and exit 1 only on a finding the branch adds: a blind `except` or
`try/except/pass` (ruff BLE, S110, S112), a function over the complexity limit more complex than on the base (C901),
more repeated 6-line windows of code, or a file over `--max-lines` (default 500) that grew. It SHALL end with
`RESULT maintainability new=<n> base_findings=<n> head_findings=<n> exit=<0|1>`, SHALL exit 0 with a `skipped=` line
when the base is missing or no Python file changed, and SHALL exit 2 when a tool fails.

Source: Brian, 2026-11-24 (Reddit-ideas plan, slice 3), Brian, 2026-11-25 (moved into Lockstep), and Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: lowered default `--max-lines` file-growth cap from 800 to 500).

#### Scenario: Maintainability: Only findings the branch adds fail

- **GIVEN** a branch that adds a blind `except`, raises a function's complexity, adds a third copy of a block, or
  grows a large file
- **WHEN** `lockstep check maintainability --base main` runs
- **THEN** it exits 1 naming the finding; a finding already on the base, moved or renamed, passes

### Requirement: Mutation: Lists surviving mutants per repository

`lockstep check mutation [--timeout S]` SHALL run `mutmut run` in the repository (mutmut from its `.venv/bin`, else
PATH; what to mutate from its `[tool.mutmut]`), read `mutmut results --all true`, print one `<module>: <n> survived`
line per module and end with `mutation: <n> survived, <n> killed[, <n> <status>] of <n> mutants in <s>s (<name>)`,
where `<name>` is `mutation.name` in `lockstep.yaml`, else the origin repository's name.

Source: Brian, 2026-11-24: "i approve adding the redit ideas to the plan" (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations" (moved into Lockstep)

#### Scenario: Mutation: Lists surviving mutants per repository

- **GIVEN** mutmut results with survivors in two modules
- **WHEN** the check runs
- **THEN** it prints each module's survived count, most first, and the summary line

### Requirement: Mutation: Survivors are a report and a broken run is a failure

The mutation check SHALL exit 0 when mutmut finished or was stopped at the time limit, survivors or not, and 2 when
mutmut is missing, fails (naming any test that failed in mutmut's copy), gives no results, or was stopped at the limit
twice running without fewer mutants left unchecked. A run stopped at the limit SHALL stop mutmut's whole process group,
and a results file cut off by the stop SHALL be set aside so mutmut checks those mutants again. In `warn` mode the 2
becomes 0 with a warning, so a nightly run SHALL use `block`.

Source: Brian, 2026-11-24 (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations"

#### Scenario: Mutation: Survivors are a report and a broken run is a failure

- **GIVEN** a run with survivors, a run where a test fails in mutmut's copy, and two stopped runs with no progress
- **WHEN** the check runs
- **THEN** the first exits 0, the second exits 2 naming the test, the second stopped run exits 2

### Requirement: Mutation: One agent issue carries the survivors

With `--issue`, the mutation check SHALL first rerun the shown survivors by name, then keep one open `owner:agent`
issue titled `Mutation testing: code changes <name>'s tests let pass` in `mutation.issue_repo` (default: the origin
repository): open it when none is open and something survived, comment when the survived counts per module changed,
and leave it otherwise, with up to 30 diffs under GitHub's body limit.

Source: Brian, 2026-11-24 (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations"

#### Scenario: Mutation: One agent issue carries the survivors

- **GIVEN** survivors on three runs, the third with one more
- **WHEN** the check runs with `--issue` each time
- **THEN** the first opens the issue, the second leaves it, the third comments on it

### Requirement: Mutation: Off unless switched on and set per repository

`mutation` SHALL be `off` when absent from `lockstep.yaml`. Its last survivors and progress SHALL be kept per
repository under `<git-common-dir>/lockstep-mutation/`, and `mutation.issue_repo` and `mutation.name` SHALL set where
the issue goes and the name in its title and summary.

Source: Brian, 2026-11-25: "ia prpove yourr ecommednations" (directive: issue repository from `lockstep.yaml`, default origin; AES sets code2-workspace)

#### Scenario: Mutation: Off unless switched on and set per repository

- **GIVEN** no `mutation` in `lockstep.yaml`, then `checks: {mutation: block}` with `mutation: {issue_repo: Acme/tracker, name: Widget}`
- **WHEN** `lockstep check mutation --issue` runs each time
- **THEN** the first is skipped and runs nothing; the second opens `Mutation testing: code changes Widget's tests let
  pass` in `Acme/tracker` and keeps its state in the repository's git folder

### Requirement: Arch: A LikeC4 run ends without its caller

`lockstep check arch` SHALL send LikeC4's output to a file, not a pipe, and SHALL limit each LikeC4 run to 600
seconds. A run past the limit SHALL be reported as a tool failure, not as an invalid diagram. Where GNU `timeout`
is installed, the limit SHALL stop LikeC4 and the processes it started even after Lockstep has been killed.

Source: inferred by agent from BrianMills2718/personal-file-infra#383: a `likec4 export` whose test run had been
stopped was still using a CPU core more than four hours later. The 600 second figure is inferred by agent: an export
took 5 seconds on 2026-11-28, and the same machine had run test suites about 70 times slower than usual that night.

#### Scenario: Arch: A LikeC4 run past the limit is a tool failure

- **GIVEN** an npx whose LikeC4 process does not finish
- **WHEN** the model is exported and the limit passes
- **THEN** a tool failure is raised, not an invalid diagram, and the process npx started is gone

#### Scenario: Arch: A killed Lockstep leaves no LikeC4 past the limit

- **GIVEN** GNU `timeout`, and an npx whose LikeC4 process does not finish
- **WHEN** the process running the check is killed and the limit passes
- **THEN** the process npx started is gone

#### Scenario: Arch: LikeC4 output does not depend on a living reader

- **GIVEN** an npx whose LikeC4 writes output after the process running the check has been killed
- **WHEN** it writes
- **THEN** the write succeeds and it runs to its end

### Requirement: Declared source facts have one authority

`lockstep check project` SHALL generate Markdown fact blocks declared by
`projections` in `lockstep.yaml`, each with id, source, target and fields,
with an optional Python symbol. It SHALL read Markdown YAML front matter,
JSON/YAML mapping fields and Python AST descriptions and signatures without
importing or executing source. `--check` SHALL report stale target paths and
exit 1 without writing. Generation SHALL preserve unrelated target content,
include a relative source link (or an HTTP(S) source_base_url link when configured), escape HTML and table delimiters in projected scalar values, and remain idempotent. Consumers with no recognized OpenSpec requirement text SHALL project only
declared facts, without creating an empty coverage page or rewriting historical plans.

Source: Brian, 2026-11-12, "its not jsut a status tag ... ther should be hooks and stuff that automatically keep this all up to date", followed by "ok proceed"; AES-CTX-004 and accepted Decision 0013.

#### Scenario: Markdown facts regenerate and stale check is read only

- **GIVEN** a declared wiki block for a plan's description and status
- **WHEN** the source changes from active to done
- **THEN** check mode exits 1 without writes and generation updates both facts while preserving other prose

#### Scenario: Python description and interface are static

- **GIVEN** a source module that would fail if imported, with a documented function
- **WHEN** its description or signature changes
- **THEN** the AST projection detects and repairs the stale block without executing the module

#### Scenario: Evidence fields are read from native records

- **GIVEN** a JSON or YAML evidence record's result is projected
- **WHEN** that native result changes
- **THEN** the target is stale until regenerated from that record

### Requirement: Invalid input is not a pass

Projection SHALL reject missing sources or fields, invalid or duplicate marker
pairs and paths escaping the repository, including symlinks. It SHALL validate
all declared fact projections before any projection write and report invalid
input with exit 2. Targets SHALL NOT also be sources.

Source: inferred by agent from AES-POL-002, source-local authority and the read-only untrusted-tree boundary.

#### Scenario: Invalid projection input fails before writing

- **GIVEN** a missing field/source/marker, duplicate marker or escaping path
- **WHEN** generation or checking is requested
- **THEN** it exits 2, names the problem and leaves every target unchanged

### Requirement: Installed edit and merge paths maintain facts

`lockstep refresh` SHALL refresh declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated Markdown files are edited, as well as keeping implementing `.py` `Requirement text (generated):` docstring blocks current unless `project.docstring_text` is `false`. `lockstep init` and the starter template SHALL install it as a PostToolUse hook for Claude Code, Codex, and Antigravity CLI while preserving existing hooks. It SHALL include `lockstep check project --check` in the `pre-push` command (migrating any exact earlier generated `pre-commit` `lockstep` command to `pre-push` so commit hooks stay fast) so edits bypassing hooks are still checked. Refresh SHALL append one trace per run to a daily projection log with source/target hashes and rewritten paths. When neither `projections:` nor `generated_wiki` nor `file_index` nor OpenSpec specs apply, refresh SHALL be a fast no-op.

Source: Brian, 2026-11-12, "ther should be hooks and stuff that automatically keep this all up to date"; extending PostToolUse refresh to `generated/wiki/` and `generated/files.md` approved by Brian, 2026-12-02; synced requirement docstrings (`2B`, 2026-12-06); moving the lefthook command from `pre-commit` to `pre-push` per Brian, 2026-12-06 ("i apprve your recommendation", Policy `lean-commit-hooks-and-docs-fast-lane`).

#### Scenario: Refresh only updates declared facts

- **GIVEN** a consumer with declared fact blocks and a docs directory (and neither `generated_wiki` nor `file_index` enabled)
- **WHEN** refresh runs
- **THEN** only those blocks change and no empty coverage page is created

#### Scenario: Installed post edit hook refreshes and precommit rejects stale

- **GIVEN** fresh initialization or a repository with `generated_wiki: true` and `file_index: true`
- **WHEN** the installed refresh command receives a source edit event
- **THEN** it updates declared fact targets as well as `generated/wiki/` and `generated/files.md` and records the rewrite in the trace; `lefthook.yml` places `lockstep check project --check` under `pre-push` (not `pre-commit`) and a source edit bypassing the hook fails the read-only freshness check

### Requirement: Declared record arrays project as rows

A projection MAY declare `items` as the name of a top-level JSON or YAML array. It MAY declare `key`, the name of the field that identifies each record (default `id`). It MAY declare `link`, one of its fields whose values are repository-relative paths; that column SHALL render as a relative Markdown link from the target to the path, and a path that is absolute or climbs out with `..` SHALL fail. Its `fields` SHALL include that key and identify scalar fields in each record. The projector SHALL render one escaped Markdown table row per source record in source order and preserve the source link and markers. Each record SHALL have a distinct nonempty string key and each selected field SHALL be a non-null scalar. Missing arrays, invalid records, missing fields and duplicate keys SHALL fail before any target write. The check and installed refresh paths SHALL apply the same validation and freshness rules as ordinary projections; refresh traces SHALL record selected array facts and source identity.

Source: inferred by agent from Brian's 2026-11-12 request for hooks that keep documentation current and Company Planning's work-unit status records.  The optional `key` and `link` are inferred by agent, so `lockstep.yaml` layout rows (keyed by `path`) can project (change every-file-planned, 2026-11-24).

#### Scenario: Array facts remain current

- **GIVEN** a declared projection of unit IDs and statuses from a native record array
- **WHEN** a status changes
- **THEN** the read-only check reports stale without writing and refresh updates the matching row in source order

#### Scenario: A record array keyed by another field projects

- **GIVEN** a projection with `key: path` and `link: path` over records that have `path` and `purpose` and no `id`
- **WHEN** projection runs
- **THEN** one row per record is written in source order with each path a relative link, and a duplicate `path` or a path climbing out with `..` exits 2 without writing

#### Scenario: Invalid array facts fail before writing

- **GIVEN** an array with missing or non-scalar selected fields, invalid or duplicate IDs, or an invalid array
- **WHEN** projection or refresh is requested
- **THEN** it exits 2 and leaves every target unchanged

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

### Requirement: Work units form a checked DAG

`lockstep plan units` SHALL read `docs/planning/work-units.json` (record type `work_units`, a list `units`) and exit 1, naming each problem, unless: each unit has a unique `id`, a `title`, a `depends_on` list of existing unit ids (empty means it can start now), a `touches` list of repository paths, and a `status` of `planned`, `in progress` or `merged`; a `merged` unit has `evidence`; and the dependencies contain no cycle. It SHALL print the units that are ready (not merged, every dependency merged), the longest chain of unmerged units, and each pair of unmerged units with no dependency path between them whose `touches` overlap (paths are compared as exact strings, so a directory and a file inside it do not overlap). It exits 2 when the file is missing or not JSON. `lockstep plan check` SHALL report the same problems when the file is present.

Source: Brian, 2026-11-14: "we should always have a dag as part of the plans so we can optimally parallelize and stay on track"; approved with "i apporve your recs".

#### Scenario: Independent units are both ready

- **GIVEN** units A and B with empty `depends_on` and different `touches`
- **WHEN** `lockstep plan units` runs
- **THEN** it exits 0 and lists both as ready

#### Scenario: A cycle fails

- **GIVEN** unit A depending on B and B depending on A
- **WHEN** `lockstep plan units` runs
- **THEN** it exits 1 and names the cycle

#### Scenario: A dependency on a missing unit fails

- **GIVEN** a unit whose `depends_on` names an id no unit has
- **WHEN** `lockstep plan units` runs
- **THEN** it exits 1 and names the unit and the missing id

#### Scenario: Independent units touching one file are flagged

- **GIVEN** unmerged units A and B with no dependency path between them that both touch `src/x.py`
- **WHEN** `lockstep plan units` runs
- **THEN** it reports the conflict naming both units and the file

#### Scenario: A merged unit needs evidence

- **GIVEN** a `merged` unit without `evidence`
- **WHEN** `lockstep plan units` runs
- **THEN** it exits 1 naming the unit

### Requirement: `lockstep plan check` runs Company Planning's validator

`lockstep plan check` SHALL accept `--repo PATH` (default the current directory) and `--json`. It SHALL run Company
Planning's `validate_planning_package.py` on `docs/planning/planning-package.json` under the repository, fetched from
origin/main of Company Planning and run by the same function and interpreter choice `ship` uses (so
`SHIP_PLANNING_VALIDATOR`, `SHIP_COMPANY_PLANNING` and `SHIP_VALIDATOR_PYTHON` work the same), print the validator's
output, and exit with the validator's exit status, except that, as in `ship`, a package that fails only the freshness
check (it passes with `--no-freshness`) exits 0 with a warning. When `docs/planning/work-units.json` exists it SHALL also report the
work-unit problems and exit 1 when there are any. It SHALL exit 2, saying why, when the repository has no planning
package or the validator cannot be fetched or run, or exits with a status other than 0 or 1. With `--json` it SHALL print one object with `ok`, the validator's
exit status and output, and the work-unit problems. Lockstep SHALL hold no copy of the validator's checks.

Source: Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 5: "`lockstep plan check` validates it"); one plan checker approved by Brian, 2026-11-25: "ia prpove yourr ecommednations though" (Company Planning's validator kept as that checker: inferred by agent, the archived one-plan-checker proposal, restored by `docs/retired/2026-11-25.md`).

#### Scenario: The validator's verdict is the command's verdict

- **GIVEN** a repository with a planning package and a validator that exits 1
- **WHEN** `lockstep plan check` runs
- **THEN** it prints the validator's output and exits 1; with a validator that exits 0 it exits 0

#### Scenario: A package out of date only by freshness passes with a warning

- **GIVEN** a validator that exits 1, and 0 with `--no-freshness`
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 0 and prints a warning that the package is out of date

#### Scenario: A repository with no planning package cannot be checked

- **GIVEN** a repository without `docs/planning/planning-package.json`
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 2 and names the missing package

#### Scenario: Work-unit problems are added

- **GIVEN** a planning package the validator passes and a work-units file with a unit depending on a missing unit
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 1 and names the work-unit problem

### Requirement: The validator's source is set in lockstep.yaml

`ship` and `lockstep plan check` SHALL take Company Planning's validator from the first of: `SHIP_PLANNING_VALIDATOR`
(a file, used as given); `SHIP_COMPANY_PLANNING` (a local Company Planning checkout, read at `origin/<ref>`);
`planning.validator.repo` in `lockstep.yaml` on the repository's default branch at `origin` (an address git can clone,
kept as a bare clone under `$XDG_CACHE_HOME/lockstep/`, default `~/.cache/lockstep/`, in a folder named by a hash of
the address, cloned or fetched under a file lock with `GIT_TERMINAL_PROMPT=0`, ssh `BatchMode=yes` and a 300-second
timeout, and read at `<ref>`); else `~/code2/company-planning` read at `origin/<ref>`. `planning.validator.ref` SHALL
name a branch, `main` when absent. Each run SHALL print and log the line `ship: planning validator: <source>` naming
the source that won and why, and SHALL print and log a warning when an environment variable overrides a configured
repository. A `planning.validator` that is not a mapping of a text `repo` and an optional text `ref` SHALL refuse with
a configuration error naming the setting. A clone or fetch that fails or times out SHALL be reported as the validator
not fetchable, naming the address. Credentials SHALL come only from the user's own git setup, never from
`lockstep.yaml`.

Source: Brian, 2026-11-25: "the whole systm should be configurable so you can congfigure what is on or off or any other settings. for any piece." Inferred by agent: the order of sources, the cache, the default branch `main` and the log line (`docs/planning/next.goal.md`, slice 2).

#### Scenario: A configured repository is the source

- **GIVEN** `lockstep.yaml` on the default branch naming `planning.validator.repo`, and neither environment variable set
- **WHEN** `lockstep plan check` runs
- **THEN** the validator from that repository runs, and the output names that repository as the source

#### Scenario: An environment variable overrides a configured repository with a warning

- **GIVEN** a configured repository and `SHIP_COMPANY_PLANNING` set
- **WHEN** `lockstep plan check` runs
- **THEN** the validator from `SHIP_COMPANY_PLANNING` runs and a warning names the configured repository it overrode

#### Scenario: The ref picks the branch

- **GIVEN** a configured repository whose `release` branch holds a different validator, and `ref: release`
- **WHEN** `lockstep plan check` runs
- **THEN** the validator from the `release` branch runs

#### Scenario: An unreachable configured repository cannot be fetched

- **GIVEN** a configured repository address that does not exist
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 2 and names the address it could not fetch

#### Scenario: A bad validator setting is a configuration error

- **GIVEN** `planning.validator` set to a text instead of a mapping
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 2 and names `planning.validator`

### Requirement: The validator can use an installed graph schema

When the operator sets a nonempty `SHIP_TYPED_GRAPH_SCHEMA`, both `ship` and `lockstep plan check` SHALL pass that local path as the value of the Company Planning validator's `--typed-graph-schema` option for the initial check and any freshness retry. An unset or empty variable SHALL leave the option absent so that the selected validator uses its own default. The validator SHALL continue to judge the graph.

Source: Brian, 2026-11-27, AES clean Linux validator goal. Inferred by agent: reuse the upstream CLI option and the existing trusted shell settings for validator dependencies.

#### Scenario: Both validator entry points use the installed graph schema

- **GIVEN** an operator-provisioned schema whose path contains a space and a real package due for a fresh review
- **WHEN** either command runs the validator and retries without the freshness check
- **THEN** both invocations receive the same schema path as one argument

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

### Requirement: A planned file without a cog plan copy is judged by its Implements block

In a layout repository, a planned file carries `Implements:` pointers (with `Requirement text (generated):` synced from accepted `openspec/specs/` by `lockstep check project` and `PostToolUse` `lockstep refresh` unless `project.docstring_text: false`); the edit hook and whole-tree check SHALL allow editing planned files without injecting OpenSpec prose at edit time and without blocking on stale docstring copies during `PreToolUse` edits.

Source: Brian, 2026-12-07 ("yeah do it", syncing generated docstring text from accepted `openspec/specs/` only); earlier 2026-12-06, 2026-12-05, and 2026-12-02.

#### Scenario: An existing file with a current Implements block can be edited

- **GIVEN** a planned file in a layout repository holding an `Implements:` pointer and no cog block
- **WHEN** an agent edits it under `PCW_MODE=block`
- **THEN** the edit is allowed cleanly without injecting edit-time requirement prose

#### Scenario: A stale Implements block names the command that fixes it

- **GIVEN** that planned file and an accepted spec update in `openspec/specs/` that rewords its requirement
- **WHEN** an agent edits it under `PCW_MODE=block` and `lockstep check project` runs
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
- **WHEN** an agent's edit adds a public function its layout row does not export, under `PCW_MODE=block`
- **THEN** the edit is refused naming the row's `exports:` in lockstep.yaml and not `aes plan`

#### Scenario: A refusal points to lockstep show, not the wiki

- **GIVEN** a layout repository with no `.aes/` folder
- **WHEN** the edit hook refuses a write to an unplanned file
- **THEN** the refusal names `uv run lockstep show` and does not name `python -m lockstep.wiki`

### Requirement: Lockstep governs its own package

The design this repository ships says: Its opinionated approach starts with planned structure: name the behavioral units, the files that hold them, their public typed seams, the requirements they implement and the tests or other checks that establish success. Then implement inside those boundaries. In the layout route, OpenSpec owns behavior and `lockstep.yaml` owns file purpose, requirement links, test paths and optional exports. This repository SHALL follow it for its own package: its `lockstep.yaml` SHALL list `src/lockstep/` under `governed:`, SHALL mark it `fixed:`, and SHALL have one `layout:` row for every file tracked under `src/lockstep/`; its `.claude/settings.json` and `.codex/hooks.json` SHALL run `lockstep-hook` before edits.

Source: Brian, 2026-11-23, "i approve" to turning the full system on in AES (`https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`); the checkable form inferred by agent.

#### Scenario: Every package file is planned and the hook refuses an unplanned one

- **GIVEN** this repository at HEAD
- **WHEN** its `lockstep.yaml` and client settings are read
- **THEN** every tracked file under `src/lockstep/` has a layout row, `src/lockstep/` is governed and fixed, both client settings run `lockstep-hook` on PreToolUse, and the hook refuses a write to `src/lockstep/not_planned.py`

### Requirement: AES plans every tracked file

This repository's `lockstep.yaml` SHALL govern `src/lockstep/` (laying out every file tracked under `src/lockstep/` without duplicating non-package files in `layout:`) and SHALL set `file_index: true` so `lockstep check project` generates `generated/files.md` directly from each Git-tracked file's own file-local metadata (module docstring first sentence, Markdown front-matter `description:` / `## Purpose` / `# Heading`, or comment/type fallback), linked from `wiki/index.md`.

Source: Brian, 2026-11-13, AES #849 ("Every Git-tracked file must be reachable and summarized from `wiki/index.md`"); file-local index and shrinking AES `lockstep.yaml` to `src/lockstep/` approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D4).

#### Scenario: Every tracked file has a planned row and the catalog page is current

- **GIVEN** this repository at HEAD
- **WHEN** its tracked files, `lockstep.yaml` and `generated/files.md` are read
- **THEN** `lockstep.yaml` governs `src/lockstep/` with `file_index: true` and no `layout:` rows outside `src/lockstep/`, `generated/files.md` is current with a file-local summary for every tracked file, and `wiki/index.md` links `generated/files.md`

### Requirement: A layout repository generates one wiki page per capability

In a repository with `lockstep.yaml` whose `lockstep.yaml` says `generated_wiki: true` (with or without a `layout:` section), `lockstep check project` SHALL write `generated/wiki/index.md`, with one line per OpenSpec capability (its summary and a link to its page), a `## Pre-code contracts` section listing discovered pre-code contract files (architecture/UML diagrams such as `*.c4`/`*.puml`/`*.mmd`, `docs/GOAL.md`, `docs/architecture/GOAL.md`, `docs/architecture/arc42.md`, `docs/UI_MODEL.md`, `docs/REVIEW_BRIEF.md`, files under `docs/model/`, `schemas/`, `docs/schemas/`, `human-facing/`, semantic-spectrum/domain-model files under `docs/`, and non-normative `research/` synthesis pages excluding `research/raw/` and `README.md`, with one-line file-local summaries and relative links and zero duplicated prose), and `generated/wiki/<capability>.md` for each capability; when `file_index: true` is set, it SHALL also write `generated/files.md` from file-local metadata without requiring `layout:`. Each capability page SHALL be purely navigational: it SHALL link to `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list a one-line summary (first sentence of the requirement text, without copying subsequent paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose docstrings implement it with their `file:line`, each scenario with the tests tagged with its ID, and the requirement's coverage state (unimplemented, untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the same in every checkout; `lockstep status` gives pass or fail. A page for a capability that no longer exists SHALL be removed.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: auto-index pre-code contracts in generated/wiki/index.md without duplicating prose); earlier 2026-11-27 & 2026-12-02.

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a repository with `lockstep.yaml` setting `generated_wiki: true` (with or without `layout:`), a multi-sentence requirement implemented by a function and a scenario with a tagged test
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/index.md` has one line for the capability and its page links to the owning spec, shows only a one-line requirement summary (not later sentences or paragraphs), lists deduplicated implementing `file:line` links, the test, and coverage state

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `generated/wiki/` folder is written

#### Scenario: Generated wiki index links pre-code contracts without duplicating prose

- **GIVEN** a repository with `generated_wiki: true` containing a LikeC4 diagram (`docs/architecture/model.c4`), a schema (`schemas/item.json`), a `human-facing/ui-model.md` contract, and a `research/landscape.md` synthesis page
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/index.md` contains a `## Pre-code contracts` section linking each file relative to `generated/wiki/` with a one-line file-local summary and passes `wiki_reach`

### Requirement: Project check fails on stale or unreachable wiki pages

`lockstep check project --check` SHALL name each `generated/wiki/` page that differs from what would be written, and SHALL exit 1. It SHALL also report each generated page that is more than two links from the index or whose link has no summary beside it, and exit 1.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1 (restore the dropped wiki generator); told the agent to proceed without waiting. Reusing the existing reachability rule inferred by agent.

#### Scenario: A stale page fails the check

- **GIVEN** committed generated pages and a test added after
- **WHEN** `lockstep check project --check` runs
- **THEN** it names the capability page and exits 1, and it writes nothing

### Requirement: Generated wiki pages need no layout row

A file under `generated/wiki/` SHALL NOT be reported as unplanned in a layout repository, and the Markdown file cap SHALL NOT count it.

Source: Brian, 2026-11-17, "skip generated" (the cap); the layout-row exemption inferred by agent, since the pages change with the specs.

#### Scenario: A generated page is not unplanned

- **GIVEN** a layout repository governing `.` and a file `generated/wiki/index.md` with no layout row
- **WHEN** the whole-tree rule judges it
- **THEN** it is not reported as unplanned, and a file `generated/other.md` with no row still is

### Requirement: A generated wiki shows test results at this checkout

In a layout repository whose `lockstep.yaml` says `generated_wiki: true` and whose git ignores `generated/wiki/results.md`, `lockstep check project` SHALL write that page with every requirement and scenario and the state `lockstep status` gives them (passing, failing, skipped, not run at this revision, untested, unimplemented), a line naming the commit the test results are from or why no results were used, and each plan or change whose `Closes:` IDs are not all passing with those IDs. `--check` SHALL NOT report the page and a run SHALL NOT remove it. When git does not ignore the path the page SHALL NOT be written. The committed index SHALL name the page on one line without linking to it.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 2 ("tests pass at <commit>" written back) and decision 12 (results kept outside git, shown when regenerated); told the agent to proceed without waiting. The page path, the ignore condition and the plan section are inferred by agent: a committed page holding results would make itself stale.

#### Scenario: Results at this commit show on the page

- **GIVEN** a layout repository with `generated_wiki: true`, the results page ignored by git, and test results recorded at HEAD on a clean tree
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/results.md` names that commit and shows a passing scenario as passing and a failing one as failing, and lists the plan that closes the failing ID

#### Scenario: Results from another commit are not used

- **GIVEN** the same repository with results recorded at an older commit
- **WHEN** `lockstep check project` runs
- **THEN** the page says the results are from the older commit and shows the tested scenarios as not run at this revision

#### Scenario: The page is build output

- **GIVEN** the same repository after `lockstep check project` wrote the page
- **WHEN** the results change and `lockstep check project --check` runs
- **THEN** it does not name `generated/wiki/results.md`, and a run of `lockstep check project` keeps the page; without the ignore entry no page is written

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

### Requirement: Requirement text is written into the implementing docstring

`lockstep check project` SHALL write the concise requirement statement of each requirement a docstring implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks in the same docstring), word for word from accepted specifications in `openspec/specs/` (`read_plan(root)`) only — never from unaccepted draft deltas in `openspec/changes/` — in one marked `Requirement text (generated):` block in every repository by default (including `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing `Requirement text (generated):` blocks SHALL be stripped). Removal and line-budget counting of generated blocks SHALL stay strictly bounded to lines indented deeper than the `Requirement text (generated):` header, and a trailing blank line SHALL separate the block from any docstring content immediately following `Implements:` so authored sections (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project --check` SHALL fail when a block differs from the accepted spec, writing nothing, distinguishing stale `.py` requirement docstrings from other generated targets and naming both `lockstep check project` and the `project: {docstring_text: false}` opt-out when `.py` docstrings are stale. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py` docstrings current when `openspec/specs/`, `lockstep.yaml`, or implementing Python files are edited (ignoring unaccepted `openspec/changes/` drafts). It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-12-07 ("yeah do it", adopting accepted-spec-only docstring sync and clearer upgrade stale diagnostics); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B).

#### Scenario: Opening quote line declarations receive canonical text

- **GIVEN** a repository with a docstring whose `Implements:` content starts on the opening quote line
- **WHEN** `project` runs
- **THEN** the text is written under it, other source is unchanged, and a second run changes nothing

#### Scenario: Projection rewrites the block

- **GIVEN** a repository where an accepted spec requirement in `openspec/specs/` is reworded after its block was written
- **WHEN** `project` runs
- **THEN** the block holds the new wording once

#### Scenario: Stale requirement text fails the check

- **GIVEN** a repository where a block differs from the accepted spec
- **WHEN** `project --check` runs
- **THEN** it exits 1, names the `.py` file, mentions both `lockstep check project` and `project.docstring_text: false`, and writes nothing

#### Scenario: Unaccepted OpenSpec change deltas do not rewrite source docstrings

- **GIVEN** a repository with an accepted spec in `openspec/specs/` synced into a Python file and a draft modification under `openspec/changes/<name>/specs/`
- **WHEN** `lockstep check project`, `lockstep check project --check`, and `lockstep refresh` (for the edited draft file) run
- **THEN** the Python file's `Requirement text (generated):` block keeps the accepted `openspec/specs/` wording unchanged and `--check` exits 0

#### Scenario: A planned file's plan copy follows a reworded requirement

- **GIVEN** a layout repository whose planned file carries consecutive or multiple `Implements:` lines
- **WHEN** `project` runs, the accepted spec requirement is reworded, `project` runs again, and then `project: {docstring_text: false}` is set
- **THEN** `project` writes the requirement statement for every declared ID into one `Requirement text (generated):` block, updates it after rewording, keeps a second run idempotent, and strips the block only when `project.docstring_text: false` is set

#### Scenario: PostToolUse refresh updates implementing docstrings on spec or code edits

- **GIVEN** a repository with OpenSpec specs and an implementing Python file
- **WHEN** `lockstep refresh` runs after editing `openspec/specs/` or the implementing Python file
- **THEN** the file's `Requirement text (generated):` block is written and kept in sync automatically

#### Scenario: Docstring text immediately after Implements is preserved across repeated runs

- **GIVEN** a Python function whose docstring has an `Args:` section immediately after `Implements:` with no blank line between them
- **WHEN** `lockstep check project` runs twice, `lockstep check project --check` runs, and `count_prod_lines` counts the file
- **THEN** the `Args:` section is preserved intact after both runs, `--check` reports 0 stale files, and `count_prod_lines` still counts the `Args:` lines as authored production lines

### Requirement: Status flows back into the plan

`lockstep check project` SHALL write a generated status block into each plan that has a `Closes:` line, listing each ID with its implementers and tests, and `--check` SHALL fail when the block is stale. A block written by code2check SHALL be replaced, not left beside the new one.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: Plan block lists coverage

- **GIVEN** a plan with a `Closes:` line
- **WHEN** `project` runs
- **THEN** a block after the `Closes:` paragraph lists each ID's implementers and tests

#### Scenario: A plan block written by code2check is replaced not duplicated

- **GIVEN** a plan holds a code2check status block
- **WHEN** `project` runs
- **THEN** one lockstep block remains and no code2check marker

### Requirement: The docs site shows coverage at its commit

`lockstep check project` SHALL write `docs/status.md` in a repository with a `docs/` folder and recognized OpenSpec requirements, listing every requirement and scenario with the state `lockstep status` gives when no test run is recorded, and `--check` SHALL fail when the page is stale, except that when git ignores `docs/status.md` the page is build output and `--check` SHALL not report it.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). Inferred by agent, 2026-11-21 (code2-template#37, clean-home milestone run): an ignored page is build output, so parallel plans do not conflict on it. Brian, 2026-11-23, "i approve" to the page staying at `docs/status.md` rather than the wiki (DESIGN.md:47), listed in back-on-design slice 3

#### Scenario: Status page lists every requirement with its coverage state

- **GIVEN** a repository with `docs/`
- **WHEN** `project` runs
- **THEN** `docs/status.md` lists every requirement and scenario with its state

#### Scenario: Stale status page fails the check

- **GIVEN** a test is added after the page was written
- **WHEN** `project --check` runs
- **THEN** it names `docs/status.md`

#### Scenario: An ignored status page is not reported stale

- **GIVEN** a repository whose `.gitignore` lists `docs/status.md`, and a test added after the page was written
- **WHEN** `project --check` runs
- **THEN** it does not name `docs/status.md`, and `project` still rewrites the page

### Requirement: Status links each requirement to its code and tests

`lockstep status` SHALL list, for each requirement, the symbols whose docstrings implement it with each symbol's `file:line`, and for each scenario, the tests marked with its ID, recomputed from the repository on every run, as a table, as JSON (`--json`) or as the Markdown page (`--md`). `lockstep check project` SHALL write `docs/links.json` in a repository with a `docs/` folder and recognized OpenSpec requirements: a `version` and a list of `nodes`, each with `id`, `type` (`capability`, `requirement`, `scenario`, `test`, `file`, `symbol`, `plan`, `quote` or `decision`), `title`, `file`, `line` and `links` (the IDs of the nodes it points to: capability to its requirements, requirement to its scenarios and implementing symbols, scenario to its tests, symbol and test to their file, plan to the IDs on its `Closes:` line, quote to the ID in its `lockstep quote` marker, decision to the files, folders, requirements and capabilities its `Governs:` line names), and `--check` SHALL not report the file when git ignores it. A `plan` node SHALL be written for each plan in `docs/plans/` and each active or archived OpenSpec change proposal with a `Closes:` line, with `state` `active` or `archived`; a `quote` node, with ID `<file>:<line>`, for each quote marker, with `state` from the trace check; an ID either names that no node has SHALL be listed in its `unknown` field, not in `links`. Each requirement node SHALL carry `source`, the text of its `Source:` line, and `source_kind`, as the sources check classifies it. A `decision` node, with ID `decision/<file stem>`, SHALL be written for each record in `docs/decisions/`, with `status`, `superseded_by`, `source`, `source_kind` and `governs` (every `Governs:` target as written); a path target SHALL also be a `file` node.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

Source: Brian, 2026-11-23: "isnt there like a file that has how everythign is linked to everythign else like how capabilities link to fils link to successc riteria"; plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/linked-chain-core-2026-11-23.md

Source: Brian, 2026-11-23: "i approve" (decision -> requirement or code links that the hook hands over, read from lines that already exist); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: Status lists implementers and tests

- **GIVEN** a requirement with an implementer and a marked test
- **WHEN** `lockstep status` runs
- **THEN** both appear, and a RESULT line ends the output

#### Scenario: The link file lists the whole chain

- **GIVEN** a requirement with an implementing function and a scenario with a marked test
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` holds the capability, requirement, scenario, test, symbol and both files as nodes, linked capability to requirement to scenario to test, and requirement to symbol to file with its line

Source: Brian, 2026-11-23: "i approve" (reading the existing `Closes:`, `Source:` and quote lines into `links.json`); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: The link file reads plans, sources and quotes

- **GIVEN** a plan and an archived change proposal with `Closes:` lines, a document with a quote marker, and a requirement with a `Source:` line
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` has an active and an archived `plan` node and a `quote` node linking to the IDs they name, and the requirement node carries its source and its source kind

#### Scenario: The link file lists decisions and what they govern

- **GIVEN** decision records with `Governs:` lines naming a file, a folder, a capability and a rule ID, one of them superseded
- **WHEN** `lockstep check project` runs
- **THEN** `docs/links.json` has a `decision` node for each, linking to the file, folder and capability nodes, with its status, successor, source and every target as written

### Requirement: Status reads test results from this revision

`lockstep status` SHALL mark a scenario passing, failing or skipped only from a test-result file recorded at the current commit with a clean tree, or recorded on working files whose git tree equals the current commit's tree when nothing is uncommitted now, and SHALL mark it `not run at this revision` otherwise. `make check` SHALL record that git tree in `.code2check/run.json` as `tree`, through `lockstep record-tree`, after its last step that rewrites files and also when a test fails: the tree of the tracked files and the untracked files git does not ignore, as they are on disk, built in a temporary index so that the repository's own index is not changed. `lockstep record-tree` SHALL record nothing and exit 1 when there is no run record from `make check`, or its test-result file is older than that record.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). Brian, 2026-11-27 18:50: "Pass or fail only appears after make check on that exact commit, and it isn't written back into this page". The tree rule is inferred by agent from the 2026-11-28 isolated Haiku run on a fresh copy (commit 1fcf203), which ran `make check`, committed exactly what it tested, and was told its results were recorded with uncommitted changes.

#### Scenario: Results from this revision set pass and fail

- **GIVEN** results recorded at HEAD on a clean tree
- **WHEN** `lockstep status` runs
- **THEN** scenarios are passing or failing as recorded

#### Scenario: Results from another revision are not used

- **GIVEN** results recorded at an older commit
- **WHEN** `lockstep status` runs
- **THEN** scenarios are `not run at this revision`

#### Scenario: Results tested on the files that were then committed are used

- **GIVEN** results recorded with uncommitted changes, with the tree of those working files, and those files then committed unchanged
- **WHEN** `lockstep status` runs
- **THEN** scenarios are passing or failing as recorded, and the note says the tested tree matches the commit
- **AND** after one more edit to a tracked file, scenarios are `not run at this revision`

#### Scenario: Recording the tested tree leaves the index alone

- **GIVEN** a repository with a staged change, an unstaged change and a new untracked file
- **WHEN** `lockstep record-tree` runs
- **THEN** `.code2check/run.json` keeps its `commit` and `clean` and gains `tree`, which equals the tree of a commit of all three files, and `git diff --cached` is the same as before

### Requirement: A plan closes requirement ids only when they pass

`lockstep status` SHALL read the `Closes:` line of each plan and OpenSpec change and report each listed ID that is unimplemented, untested or not passing as open for that plan. It SHALL give a requirement or scenario the state `changed, not archived` when an active change's spec delta holds text for it that differs from the spec's (runs of whitespace counting as one space), whatever its tests' results, and SHALL report it as open for a plan that lists it.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows). The `changed, not archived` state: Brian, 2026-11-17: "if there is a change in the nromative docuemtnation then ... the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842); its name and rule are inferred by agent.

#### Scenario: Open ids of a plan are listed

- **GIVEN** a plan closing an ID that fails and an ID that does not exist
- **WHEN** `lockstep status` runs
- **THEN** both are listed as open with their state

#### Scenario: A requirement reworded in an active change is open, not passing

- **GIVEN** a requirement with an implementer and a passing test, and an active change whose spec delta gives it a different statement and whose proposal lists it on its `Closes:` line
- **WHEN** `lockstep status` runs
- **THEN** the requirement's state is `changed, not archived` and the plan lists it as open

### Requirement: Show prints what a file must keep true

`lockstep show FILE` SHALL print each requirement the file's docstrings implement, with its text, its scenarios and their status.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: Show lists a file's requirements

- **GIVEN** a file implementing one requirement
- **WHEN** `lockstep show FILE` runs
- **THEN** the requirement, its text, its scenarios and states print

### Requirement: The pytest plugin ships as a pytest11 entry point

Installing Lockstep SHALL register the `req` marker with pytest through a `pytest11` entry point (`lockstep.checks.plugin`), and registering it SHALL stay compatible with a project that also declares `req` in its own pytest configuration.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: The plugin registers the req marker

- **GIVEN** Lockstep is installed
- **WHEN** pytest starts with `--strict-markers`
- **THEN** tests marked `req` run, with or without the project's own declaration

### Requirement: Project, status and show are Lockstep commands

`lockstep check project`, `lockstep status` and `lockstep show` SHALL be commands of the one `lockstep` tool; `project` SHALL take its mode (block, warn or off) from `lockstep.yaml` like the other checks, and SHALL read source and test folders from `[tool.lockstep]` in `pyproject.toml`, else from `[tool.code2check]`.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: The commands are top-level and check modes apply

- **GIVEN** a repository with a stale docstring block
- **WHEN** `lockstep check project --check` runs with mode block, warn or off
- **THEN** it exits 1, exits 0 with a warning, or skips

### Requirement: Links show planned files and exports

In a repository whose `lockstep.yaml` has `layout:` rows, `docs/links.json` SHALL hold a `file` node for each row's path and a `symbol` node for each declared export, each with `state` `planned` when the file (or, for an export, the top-level function or class of that name in the file) does not exist yet and `exists` when it does. A row's `file` node SHALL link to the requirements the row implements and to its test files; an export's `symbol` node, with ID the file's module path and the export name, SHALL link to the file. An implementer found in a comment line (no Python symbol) SHALL link its requirement to the `file` node directly.

Source: Brian, 2026-11-23: "i approve", item (c) of `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`; `docs/architecture/LOCKSTEP.md:23-26` (requirement, file and symbol are one chain); plan `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md`, step 4.

#### Scenario: A planned file that does not exist yet is shown as planned

- **GIVEN** a layout row for `src/pkg/new.py` implementing `core/do-the-thing`, with tests `tests/test_new.py` and export `make() -> int`, and no such file
- **WHEN** the links are built
- **THEN** node `src/pkg/new.py` has type `file`, state `planned` and links to `core/do-the-thing` and `tests/test_new.py`, and node `pkg.new.make` has type `symbol`, state `planned` and links to `src/pkg/new.py`

#### Scenario: A laid-out file with its export is shown as existing

- **GIVEN** the same row and `src/pkg/new.py` defining `def make() -> int`
- **WHEN** the links are built
- **THEN** both nodes have state `exists`

### Requirement: A fixed planned file without a plan copy is reported

In a layout repository, `fixed:` planned Python files hold `Implements:` pointers rather than committed `[[[cog` plan copies, so `lockstep check project` SHALL NOT report `no-copy` for pointer-only files under `fixed:` globs.

Source: Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); supersedes Q53's cog-copy requirement for layout repositories.

#### Scenario: A fixed file with no plan copy fails the check

- **GIVEN** `fixed: ["src/greeter/*"]` and a layout row for `src/greeter/__init__.py` whose file has a clean pointer docstring with no cog block
- **WHEN** `lockstep check project --check` runs
- **THEN** it reports no `no-copy` error and exits 0

### Requirement: Status lists each part with its mode and last gate result

`lockstep status --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`' check list
with its mode (`block`, `warn` or `off`, defaults as the commit checks apply them), `planning.gate`,
`planning.one_page_plans`, and `planning.intent_check` (default `warn`), `planning.validator` only when `lockstep.yaml` sets
it, `guard.mode` (`warn (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and `feedback` as `per-repository control unavailable`. Modes SHALL be read from
`lockstep.yaml` in the working tree with the same mode normalization as the hook, and the output SHALL say that ship reads the planning and `prior-art` settings from the default
branch at origin. For `planning.gate`, `planning.one_page_plans`, `planning.intent_check`, and `prior-art` the last result SHALL be the outcome, time and short
head of the newest record (by its `time`) among `planning-verdicts/*.jsonl` in ship's log folder (`$SHIP_LOG_DIR`, else
`~/code2/.ship-logs` where `~/code2` exists, else the XDG state folder) whose `repo` is this repository's owner/name from
origin, gate `planning gate`, `one-page plans`, `intent check`, or `prior-art`; every other row, and a gate with no matching record, SHALL say
`no record`. A record line that is not JSON SHALL be skipped. `--json` SHALL print the rows as a JSON list. The command
SHALL exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value the commit checks reject.

Source: Brian, 2026-12-07 ("why nto jsut turn it on everythwere?" and "yeah do it", defaulting `planning.intent_check` to `warn`); earlier Brian, 2026-12-06 and 2026-11-25.

#### Scenario: Each part's mode comes from the working tree's settings

- **GIVEN** a `lockstep.yaml` setting `checks: {trace: warn}` and `planning: {gate: block}`
- **WHEN** `lockstep status --parts` runs
- **THEN** trace is `warn`, mutation is `off`, arch is `block`, `planning.gate` is `block`, `planning.one_page_plans` is `off`, `planning.intent_check` is `warn`, `guard.mode` is `warn (default)`, rules and feedback are `per-repository control unavailable`, and no `helper-reuse`, `planning.skills`, or validator row is listed

#### Scenario: The newest planning-gate record for this repository is shown

- **GIVEN** ship's log folder holding records for this repository's planning gate on two days and a newer record for another repository
- **WHEN** `lockstep status --parts` runs
- **THEN** the planning gate row shows the outcome and head of this repository's newer record, and `planning.one_page_plans` says `no record`

#### Scenario: Unreadable settings exit 2

- **GIVEN** a `lockstep.yaml` whose check mode is not block, warn or off
- **WHEN** `lockstep status --parts` runs
- **THEN** it exits 2 naming the problem

### Requirement: A fresh copy rewrites its results page after each commit

A fresh copy of the template SHALL run `lockstep check project` from a tracked `post-commit` hook (`.githooks/post-commit`, a lefthook `post-commit` job), so that its git-ignored `generated/wiki/results.md` gives pass or fail for the new commit when the commit holds the files `make check` tested.

Source: Brian, 2026-11-27 18:50: "Pass or fail only appears after make check on that exact commit, and it isn't written back into this page". Running it from a post-commit hook is inferred by agent: the pre-commit hook runs before the commit exists, so it cannot name it.

#### Scenario: A commit in a fresh copy rewrites the results page

- **GIVEN** a fresh copy of the template
- **WHEN** its hooks are read
- **THEN** `.githooks/post-commit` is executable and runs lefthook's `post-commit` jobs, and `lefthook.yml` has a `post-commit` job that runs `lockstep check project`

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

### Requirement: Seams: Component public interfaces are declared in Python and enforced at check time

`lockstep check seams` (default `off`, configurable `block`, `warn`, or `off` in `checks.seams`) MUST verify each module or package named in `seams:` in `lockstep.yaml` (or mapped from `.importlinter` when `seams: arch`) statically via Python AST without executing repository code: each seam MUST exist, define a static `__all__` (supporting `=`, `+=`, and `.extend`), define or import every name in `__all__`, type-annotate every exported function (including multi-hop internal re-exports), every exported class's `__init__` parameters and public methods, and every field on exported data-shape classes (`dataclass`, `BaseModel`, `TypedDict`, `NamedTuple`, `Protocol`), and no production source module outside a seam package may import internal submodules, private names not in `__all__`, wildcard imports, or access non-`__all__` attributes on an imported seam alias. Any unparseable production Python file MUST be reported as a `syntax-error` finding (fail closed). Internal modules within the same seam package MUST remain unconstrained. `lockstep seams scaffold` MUST create typed stub `__init__.py` files for missing declared seams without overwriting existing files.

Source: Brian, 2026-12-04: "i approve all of these" (fixing Opus review seam gaps, data-shape checks, fail-closed parsing, and upfront seam scaffolding).

#### Scenario: Valid typed package seam allows internal sibling imports and public external imports

- **WHEN** a package declared in `seams:` defines `__all__` (via `=` or `+=`) with typed exported functions and typed data-shape classes, internal submodules import each other freely, and external modules import only names in `__all__` from the package root
- **THEN** `lockstep check seams` passes with `findings=0` and exit 0

#### Scenario: Missing seam or missing **all** or untyped export fails the seams check

- **WHEN** a declared seam file does not exist, lacks a static `__all__`, lists a missing symbol in `__all__`, exports a function (directly or via multi-hop internal re-export) or exported class method missing type annotations, or declares an untyped data-shape class field
- **THEN** `lockstep check seams` reports each finding and exits 1 under `block`

#### Scenario: External import of internal submodule or non-**all** name fails the seams check

- **WHEN** a production source module outside a seam package imports an internal submodule of the seam, imports a name not in `__all__`, accesses a non-`__all__` attribute on an imported seam alias, uses a wildcard import from the seam, or has a syntax error
- **THEN** `lockstep check seams` reports each violation (failing closed on syntax errors) and exits 1 under `block`

#### Scenario: Seams from arch reads mapped components from .importlinter

- **WHEN** `seams: arch` is configured in `lockstep.yaml` and `.importlinter` contains generated component contracts
- **THEN** `lockstep check seams` checks every mapped component module from `.importlinter`

#### Scenario: Seams check obeys block warn and off modes

- **WHEN** `checks.seams` is unset/`off`, `warn`, or `block` in `lockstep.yaml`
- **THEN** `lockstep check seams` skips with exit 0 under `off`, warns with exit 0 under `warn`, and exits 1 under `block` when findings exist

#### Scenario: Seams scaffold creates missing seam stubs without overwriting existing files

- **WHEN** `lockstep seams scaffold` runs for a repository declaring one missing seam and one existing seam in `seams:`
- **THEN** it creates a typed stub `__init__.py` with `__all__` for the missing seam, leaves the existing seam untouched, and exits 0

### Requirement: Layout sync updates exports from Python AST without hand-editing YAML

`lockstep layout sync` MUST read typed public signatures from Python source files via AST (without executing code), default to propose/check mode (reporting drift without modifying `lockstep.yaml`), apply updates atomically with wide YAML formatting (`width=4096`, preserving comments and avoiding trailing-space re-wrapping) only when `--write` is passed, refuse untyped public functions instead of mirroring them, compare normalized signatures via `parse_export`, exit 2 on Python syntax errors, and strip only a leading `./` prefix from `--file` paths.

Source: Brian, 2026-12-04: "i approve all of these" (hardening layout sync and preventing post-hoc mirroring by default).

#### Scenario: Layout sync updates exports in lockstep.yaml from typed Python signatures

- **WHEN** `lockstep layout sync --write` runs after a planned Python module's typed public function signature changes
- **THEN** `lockstep.yaml` is atomically updated with the matching quoted signature while preserving comments and wide lines without trailing spaces, and untyped public functions are refused

#### Scenario: Layout sync --check reports drift without modifying lockstep.yaml

- **WHEN** `lockstep layout sync` (default propose mode) or `lockstep layout sync --check` runs while `exports:` in `lockstep.yaml` differs from the Python AST signatures
- **THEN** it exits 1 reporting the out-of-date file and leaves `lockstep.yaml` untouched

### Requirement: Symbol gate honors **all** when present

When a planned Python source file declares a static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__` are not flagged as undeclared public exports.

Source: Brian, 2026-12-04: "i approve all of these" (unifying public-symbol definition onto `__all__` across seams and symbol gate).

#### Scenario: Helper omitted from **all** is not refused by symbol gate

- **WHEN** a planned Python file defines `__all__ = ["public_fn"]` and adds a helper function `internal_helper()` not in `__all__`
- **THEN** `added_symbol_problems` and `symbol_problems` report no undeclared-export finding for `internal_helper`

### Requirement: Maintainability enforces an opt-in max_prod_lines repository budget

When `lockstep.yaml` sets `maintainability: {max_prod_lines: <positive int>}` and `checks.maintainability` is enabled (`block` or `warn`), `lockstep check maintainability` SHALL sum the non-generated line counts of all Python files under its checked production folders (`src`, `scripts` by default) — excluding `Requirement text (generated):` docstring blocks from both `max_prod_lines` and the 500-line per-file growth cap — and report a `budget-exceeded` finding whenever the working tree exceeds `max_prod_lines` without reducing the total line count below the merge base. When `maintainability.addons: {root: <folder at least two levels deep>, max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}` is set, files under the root's sub-folders SHALL be left out of that sum and each sub-folder SHALL be checked alone against its limit (its `caps` entry, else the add-on `max_prod_lines`) the same way, its finding naming the folder. Invalid (non-integer or non-positive) `maintainability.max_prod_lines` values, and an `addons` value that is not a mapping with a repository-relative `root` at least two levels deep and positive integer limits, SHALL exit 2 as a configuration error.

Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1 (add-ons count outside the core budget, each with its own cap, default 2,500 lines).

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from line budgets); earlier Brian, 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: Max prod lines blocks growth over budget and allows trimming

- **WHEN** `lockstep.yaml` sets `checks: {maintainability: block}` and `maintainability: {max_prod_lines: 4}` on a repository whose base Python total is 6 lines
- **THEN** a branch that grows to 7 lines fails with a `budget-exceeded` finding and exit 1, while a branch that trims to 5 lines exits 0

#### Scenario: Generated docstring requirement blocks do not consume line budgets

- **WHEN** `lockstep check project` inserts a `Requirement text (generated):` block into a Python module near or above `--max-lines` or `max_prod_lines`
- **THEN** `lockstep check maintainability` reports zero `file-growth` and zero `budget-exceeded` findings from the generated block

#### Scenario: Add-on folders get their own budget

- **WHEN** `lockstep.yaml` sets `maintainability: {max_prod_lines: 4, addons: {root: src/addons, max_prod_lines: 3}}` on a repository whose base core total is 4 lines
- **THEN** a branch adding a 3-line add-on under `src/addons/one/` exits 0, and a branch growing it to 4 lines fails with a `budget-exceeded` finding naming `src/addons/one`

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `plan`, `accept`, `run-plan`, `record-tree`, `session-start`, `contract-lock`, and `criteria-coverage` lazily without top-level importing `agentic_engineering_system`.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" retiring `reads`/`record`/`replay` in 6A); earlier 2026-12-05. `contract-lock` and `criteria-coverage` added 2026-12-08 (Brian: "go", moving the deletion guards into lockstep).

#### Scenario: The CLI dispatches the deletion guards

- **WHEN** `lockstep contract-lock --base nope` runs in a git repository
- **THEN** it exits 2 saying it cannot run

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`

### Requirement: Maintainability: Defaults to block with 500-line file cap and honors warn or off

`maintainability` SHALL default to `block` when absent from `checks:` in `lockstep.yaml` (using a `500`-line default file-growth cap), and SHALL honor `warn` (warning with exit 0) and `off` (`maintainability: skipped (off)` with exit 0).

Source: Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: make diff-ratchet maintainability check default-on across repositories).

#### Scenario: Maintainability blocks by default and skips when set to off

- **GIVEN** a branch adding a blind `except` or growing a file past 500 lines with no `maintainability` setting in `lockstep.yaml`
- **WHEN** `lockstep check maintainability` runs, then runs again after `checks: {maintainability: off}`
- **THEN** the first exits 1 with its RESULT line; the second prints `maintainability: skipped (off)` and exits 0

### Requirement: Projections can read committed facts from sibling repositories

A `projections:` entry in `lockstep.yaml` MAY declare an optional `repo` slug (matching `^[A-Za-z0-9][A-Za-z0-9._-]*$`, never `..` or path separators) and an optional `ref` (defaulting to the sibling repository's default remote branch `origin/HEAD`, then `origin/main`, then `HEAD`). Lockstep SHALL resolve `repo` generically without hardcoded machine paths—checking `LOCKSTEP_REPO_MAP` (a JSON/YAML slug-to-path mapping or list of `{id, path}` records), then `LOCKSTEP_REPO_ROOT/<repo>`, then `<repo_parent>/<repo>`—and read the source file read-only from the committed git ref (or safe relative file when the sibling is not a git repo). Invalid `repo` slugs, invalid `source` paths, or missing source files/fields in a present sibling repository SHALL fail closed with exit 2 without writing. If the sibling repository is absent locally (for example offloaded or in a single-repo clone), projection and `--check` SHALL skip that entry with an explicit warning rather than failing or silently claiming it was verified.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Cross-repo projection reads committed ref and rejects invalid slugs

- **GIVEN** a consumer repository whose `lockstep.yaml` declares a projection with `repo: sibling-lib` pointing to a sibling git repository that has committed facts on `main` and an uncommitted local edit
- **WHEN** `lockstep check project` runs
- **THEN** it projects the committed fact from `sibling-lib` (ignoring the uncommitted edit), exits 0 on `--check`, and exits 2 without writing if `repo` contains `..` or `/`

#### Scenario: Missing sibling repo skips with an explicit warning

- **GIVEN** a consumer repository whose `lockstep.yaml` declares a projection with `repo: absent-lib` that is not present locally
- **WHEN** `lockstep check project --check` runs
- **THEN** it prints a warning naming `absent-lib` and `skipped_external=1` and exits 0 without crashing or modifying targets

### Requirement: Docmeta folders and exclusions are configurable

`lockstep.yaml` MAY declare `docmeta.folders` (a non-empty list of repository-relative folder paths, defaulting to `["wiki"]`) and `docmeta.exclude` (an optional list of repository-relative folder or file prefixes to skip). `lockstep check docmeta` SHALL apply its front matter checks (`type`, `status`, `last_checked`, `successor`, `source_of_truth_for`) and two-link reachability from `<folder>/index.md` (when that index exists, exempting `index.md`, `log.md`, and `README.md`) to every Markdown file under each configured folder that is not excluded.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Configured docmeta folders check docs front matter while skipping excluded prefixes

- **GIVEN** a repository with `docmeta: {folders: [wiki, docs], exclude: [docs/decisions]}` containing an unlabelled Markdown draft under `docs/notes.md` and an excluded file under `docs/decisions/0001.md`
- **WHEN** `lockstep check docmeta` runs
- **THEN** it reports `missing_type` for `docs/notes.md`, skips `docs/decisions/0001.md`, and exits 1

### Requirement: Trace can flag untraced public source modules

`lockstep.yaml` MAY declare `trace.untraced_modules` set to `off` (default), `warn`, or `block`, and optional `trace.exclude_modules` glob patterns. When `trace.untraced_modules` is `warn` or `block`, `lockstep check trace` SHALL inspect configured Python source folders for non-private modules (excluding `__init__.py`, `_*.py`, and `trace.exclude_modules` matches) that define at least one public class or function and have zero `Implements:` lines. Under `warn`, it SHALL print each `untraced-module` finding as a warning and still exit 0 when no other trace finding exists; under `block`, any `untraced-module` finding SHALL fail `lockstep check trace` with exit 1.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Untraced public modules obey off, warn, and block modes

- **GIVEN** a repository with a public source module `src/demo/extra.py` defining `def helper()` with no `Implements:` line
- **WHEN** `lockstep check trace` runs with `trace.untraced_modules` set to `off`, `warn`, and `block`
- **THEN** `off` reports 0 findings and exits 0, `warn` prints `untraced-module` for `src/demo/extra.py` and exits 0, and `block` prints `untraced-module` and exits 1

### Requirement: Sync rules renders and checks client instruction files from user config

`lockstep sync-rules` (dispatched lazily by `lockstep.cli:cli` without importing legacy `agentic_engineering_system`) SHALL read a user-local YAML config file (default `~/.config/aes/config.yaml`, overridable via `--config <path>`), falling back to a bundled generic public starter `src/lockstep/defaults/core.md` (`<70` lines, `<4 KB`, packaged via `pyproject.toml`) when `rules.core` (or the default config file itself) is omitted. When `rules.profile` is set, it SHALL expand standalone relative `@file` include lines inside the profile (rejecting missing, escaping, or cyclic includes). It SHALL render one deterministic UTF-8 Markdown document starting with `<!-- synced by lockstep sync-rules from <core> [+ <profile>] -->\n`, enforce `rules.max_bytes` (default `12000`) fail-closed with exit 1 before any write when exceeded, support `--check` (exiting 0 only when every configured client file matches the rendered bytes and size is within `max_bytes`, else printing drift/diff and exiting 1 without writing), and in apply mode write each configured client target (`claude`, `codex`, `antigravity` by default) atomically via a same-directory temp file and `os.replace`, saving overwritten differing content to `<target>.prev`.

Source: inferred by agent (portable cross-client instruction rendering with deterministic provenance, size cap, atomic writes, and a bundled generic public starter so external users can run lockstep sync-rules out of the box).

#### Scenario: Sync rules uses bundled default core when config or core is omitted

- **GIVEN** no user config file exists at the default location (or a config omits `rules.core`) and client paths point into a temporary directory
- **WHEN** `lockstep sync-rules` runs via CLI dispatch
- **THEN** it exits 0 without importing `agentic_engineering_system`, writes the bundled `<70`-line / `<4 KB` generic starter `defaults/core.md` with the `<!-- synced by lockstep sync-rules from lockstep/defaults/core.md -->` header to every configured client target, and a subsequent `--check` exits 0

#### Scenario: Sync rules expands relative profile includes and writes provenance header

- **GIVEN** a user config pointing `rules.core` to a custom `core.md` and `rules.profile` to a `profile.md` containing a relative `@identity.yaml` line
- **WHEN** `lockstep sync-rules --config <path>` runs
- **THEN** the rendered output starts with `<!-- synced by lockstep sync-rules from <core> + <profile> -->\n`, includes the core body followed by the profile with `@identity.yaml` expanded inline, and fails closed (exit 1) when an `@file` include is missing, escapes the profile directory, or cycles

#### Scenario: Sync rules rejects rendered output over max_bytes without writing

- **GIVEN** a user config whose rendered UTF-8 output exceeds `rules.max_bytes`
- **WHEN** `lockstep sync-rules --config <path>` and `lockstep sync-rules --config <path> --check` run
- **THEN** both exit 1 with a byte-count error message and leave all client targets untouched

#### Scenario: Sync rules check mode reports drift and exits non-zero without writing

- **GIVEN** configured client targets where one matches, one differs, and one is missing
- **WHEN** `lockstep sync-rules --config <path> --check` runs
- **THEN** it exits 1, reports missing and differing targets with unified diff output, and modifies no files on disk

#### Scenario: Sync rules writes atomically and backs up differing targets to prev

- **GIVEN** three configured client targets (`claude`, `codex`, `antigravity`) where one already matches, one holds differing prior text, and one does not exist yet
- **WHEN** `lockstep sync-rules --config <path>` runs
- **THEN** all three targets end with identical rendered bytes via `os.replace`, the differing target's prior bytes are saved to `<target>.prev`, the already-matching target creates no `.prev`, and a second run leaves all targets unchanged with exit 0

### Requirement: Project syncs OpenSpec capability index into AGENTS.md markers

When a repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL write the sorted list of capabilities as `- [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `## Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Project syncs OpenSpec capability index into AGENTS.md markers and detects staleness

- **GIVEN** a repository with `openspec/specs/alpha/spec.md` and `openspec/specs/beta/spec.md` and an `AGENTS.md` containing `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers with outdated content
- **WHEN** `lockstep check project --check`, then `lockstep check project`, then `lockstep check project --check` run
- **THEN** the first exits 1 reporting `stale` for `AGENTS.md` without writing it, the second atomically writes the sorted capability links and 1-line purposes between the markers preserving unrelated prose, and the third exits 0

#### Scenario: Project skips placeholder TBD purpose and warns when AGENTS.md omits openspec specs

- **GIVEN** a repository with `openspec/specs/draft/spec.md` whose `## Purpose` starts with `TBD`, and separately a repository whose `AGENTS.md` has neither `lockstep:specs` markers nor any `openspec/specs` reference
- **WHEN** `lockstep check project` runs on each repository
- **THEN** the first renders `- [draft](openspec/specs/draft/spec.md)` without copying `TBD` placeholder text, malformed markers exit 2 without writing, and the second emits a non-breaking `warning:` guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/` while exiting 0

### Requirement: Core model: Spec changes check for Core Model in AGENTS.md

`lockstep check core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:` so existing consumer repositories receive a non-breaking adopt-when-changed warning until they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>` (including untracked spec files). When no `AGENTS.md` exists at the repository root, or `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0` and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3; adopt-when-changed and Policy `prototype-exempt-before-v1`).

#### Scenario: Core model check flags missing section when specs change and honors block warn and off

- **GIVEN** a git repository with `AGENTS.md` lacking `## Core Model` (or holding it only inside a fenced code block) and a branch that adds or edits `openspec/specs/core/spec.md`
- **WHEN** `lockstep check core-model --base main` runs with `checks.core-model` unset (default `warn`), set to `block`, and set to `off`
- **THEN** default `warn` prints `missing-core-model AGENTS.md` with a warning and exits 0, `block` prints `missing-core-model AGENTS.md` and exits 1, and `off` prints `skipped (off)` and exits 0

#### Scenario: Core model check passes when Core Model or Current Working Baseline exists or no specs changed

- **GIVEN** a git repository whose branch edits `openspec/specs/core/spec.md` with `## Core Model` (or `## Current Working Baseline`) in `AGENTS.md`, and a branch that changes only Python code without touching `openspec/specs/`
- **WHEN** `lockstep check core-model --base main` runs under `checks.core-model: block`
- **THEN** both pass with exit 0

#### Scenario: Core model check skips prototype exempt repos and repos without AGENTS.md

- **GIVEN** a git repository with `prototype_exempt: true` in `lockstep.yaml` (even with `checks.core-model: block` and `AGENTS.md` lacking `## Core Model`), a repository without `AGENTS.md`, and a repository with an invalid non-boolean `prototype_exempt`
- **WHEN** `lockstep check core-model --base main` runs on each after modifying `openspec/specs/core/spec.md`
- **THEN** the `prototype_exempt` repository and the repository without `AGENTS.md` both pass with exit 0, and the invalid `prototype_exempt` value exits 2

### Requirement: A skipped test fails unless it says why skipping is right

Wherever Lockstep is installed, its pytest plugin SHALL report a test that skips (in setup or in the call) as
failed, naming the skip reason, unless the test carries `@pytest.mark.skip_ok("<reason>")` with a non-empty
reason. A test file that skips at collection SHALL be reported as a collection error. An expected failure
(`xfail`) SHALL be reported as pytest reports it.

Source: Brian, 2026-12-08: "go" (fix D: a test may no longer count as passed when it skipped itself because a
tool was missing). The `skip_ok` marker and the collection-time rule are inferred by agent (ignorance cannot
render green; an allow must be explicit and reasoned).

#### Scenario: A test that skips because a tool is missing fails

- **GIVEN** a test that calls `pytest.skip("node not installed")`
- **WHEN** pytest runs with Lockstep installed
- **THEN** the run exits non-zero and the failure names "node not installed"

#### Scenario: A reasoned skip_ok skip stays a skip

- **GIVEN** a skipped test marked `@pytest.mark.skip_ok("Windows-only behavior")`
- **WHEN** pytest runs
- **THEN** the test is reported as skipped and the run exits 0

#### Scenario: A skip_ok with no reason does not allow the skip

- **GIVEN** a skipped test marked `@pytest.mark.skip_ok` with no reason
- **WHEN** pytest runs
- **THEN** the run exits non-zero

#### Scenario: A file that skips at collection is an error

- **GIVEN** a test file whose top level calls `pytest.importorskip("a_module_that_is_missing")`
- **WHEN** pytest runs
- **THEN** the run exits non-zero and names the missing module

#### Scenario: An expected failure is unchanged

- **GIVEN** a test marked `xfail` that fails
- **WHEN** pytest runs
- **THEN** it is reported as xfailed and the run exits 0
