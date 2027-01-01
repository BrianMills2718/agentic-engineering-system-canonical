# OpenSpec Traceability Check

## Purpose

Checks that every requirement is linked to code, every scenario has a test, and quoted requirements in docs still match.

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

### Requirement: Trace can flag untraced public source modules

`lockstep.yaml` MAY declare `trace.untraced_modules` set to `off` (default), `warn`, or `block`, and optional `trace.exclude_modules` glob patterns. When `trace.untraced_modules` is `warn` or `block`, `lockstep check trace` SHALL inspect configured Python source folders for non-private modules (excluding `__init__.py`, `_*.py`, and `trace.exclude_modules` matches) that define at least one public class or function and have zero `Implements:` lines. Under `warn`, it SHALL print each `untraced-module` finding as a warning and still exit 0 when no other trace finding exists; under `block`, any `untraced-module` finding SHALL fail `lockstep check trace` with exit 1.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Untraced public modules obey off, warn, and block modes

- **GIVEN** a repository with a public source module `src/demo/extra.py` defining `def helper()` with no `Implements:` line
- **WHEN** `lockstep check trace` runs with `trace.untraced_modules` set to `off`, `warn`, and `block`
- **THEN** `off` reports 0 findings and exits 0, `warn` prints `untraced-module` for `src/demo/extra.py` and exits 0, and `block` prints `untraced-module` and exits 1

### Requirement: Trace flags missing source folders when Python packages or configured paths exist

When `openspec/specs/` defines requirements and NONE of the folders listed in `[tool.lockstep] source` exist (or `[tool.lockstep] source` is omitted so default `src` is missing while at least one top-level Python package directory with `__init__.py` exists outside `tests`), `lockstep check trace` SHALL emit a `missing-source-dir` finding naming the missing folder(s) and an actionable `[tool.lockstep] source = [...]` fix in `pyproject.toml`, rather than silently scanning zero files. When at least one configured source folder exists and only secondary folder(s) are absent, `lockstep check trace` SHALL scan the existing source folders without blocking (leaving secondary-folder hints to `lockstep doctor`).

Source: Brian, 2026-12-30: "do this first (b) ship the highest-leverage aes-canonical (lockstep) and loop-harness fixes above first." (observed when a repository keeps its Python package at top level instead of `src/`); amended Brian, 2026-12-31: "i approve your recs" (make partial missing secondary source folders a doctor warning rather than a hard trace failure when a primary source folder exists).

#### Scenario: Trace reports missing-source-dir for omitted default src or missing configured folder

- **GIVEN** a repository with an OpenSpec requirement and a top-level package `my_pkg/__init__.py` (no `src/` and no `[tool.lockstep] source`), and a second repository with `[tool.lockstep] source = ["missing_dir"]`
- **WHEN** `lockstep check trace` runs on each
- **THEN** both report a `missing-source-dir` finding with a `[tool.lockstep] source` fix hint and exit 1

### Requirement: Trace supports per-spec mode overrides in lockstep.yaml

`lockstep.yaml` MAY declare `trace.specs` mapping capability directory names to `block`, `warn`, or `off`. When `trace.specs` is set, `lockstep check trace` SHALL evaluate each finding against its capability's configured mode (falling back to `checks.trace` for unlisted capabilities), blocking with exit 1 when any `block`-mode capability (or `missing-source-dir` while any capability is `block`) has a finding while printing `warn`-mode capability findings without blocking.

Source: Brian, 2026-12-30: "do this first (b) ship the highest-leverage aes-canonical (lockstep) and loop-harness fixes above first." (enables locking completed slice specs to `block` immediately during multi-slice builds).

#### Scenario: Per-spec trace overrides block finished specs while warning on others

- **GIVEN** a repository with `checks.trace: warn`, `trace.specs: {alpha: block, beta: warn}`, an unimplemented requirement in `beta`, and a requirement in `alpha`
- **WHEN** `lockstep check trace` runs first with `alpha` unimplemented and then after `alpha` is implemented and tested (while `beta` stays unimplemented)
- **THEN** the first run exits 1 blocking on `alpha`, and the second run warns on `beta` and exits 0

### Requirement: Trace: Scenario example tables are executed by marked tests

For a literal example table in a specification or active change, `lockstep check trace` SHALL check structural coverage. A marked test must call `spec_examples` with the scenario ID, directly or in a decorator, or have a complete passing record for the current tree. Otherwise report `unexecuted-example` with the scenario and file. Ignore comments, strings and calls for another scenario. A loader call establishes linkage only.

The shared reader SHALL accept proof only from the run identified by the marked JUnit tests on the current working tree. With no JUnit report, a standalone trace check uses the latest recorded run. Missing or mixed JUnit session IDs cannot verify an example. Every case must have a distinct name and a recorded passing outcome whose actual and expected values match the approved table. A later result supersedes an earlier result for that case. Missing, malformed, stale or incomplete evidence cannot demonstrate a pass. Do not combine partial results from separate runs.

Source: Brian, 2026-12-31: "i approve all your recommendations" (separate linkage from behavioral evidence and repair the result recorder and reader).

Source: Brian, 2026-12-30: "i am fine with this ... Design and build the single locked Example Table loop (spec format + pytest loader/enforcer + Before/After plan-review.md table + Dagu test-first locked stage) as one cohesive, enforced design"; amended Brian, 2026-12-31: "i approve your recs" (require strict AST call or tree-bound recorded outcome verification and scan active OpenSpec deltas).

#### Scenario: Trace refuses an unexecuted scenario example table and passes when spec_examples loads it

| Case | Input | Expected |
| --- | --- | --- |
| Empty test body ignoring table | `unexecuted` | `unexecuted-example` |
| Test loading table via spec_examples | `executed` | `0` |

- **GIVEN** a spec scenario declaring a literal Markdown example table
- **WHEN** a marked `@pytest.mark.req` test ignores the example table, then is updated to load it with `spec_examples(...)`
- **THEN** the first run reports `unexecuted-example` and exits 1, and the second run reports 0 findings and exits 0
