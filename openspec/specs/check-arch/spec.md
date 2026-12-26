# Architecture Contract Check

## Purpose

Turns the component diagram (`model.c4`) into import rules and blocks code that imports across forbidden boundaries.

## Requirements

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

### Requirement: Arch: Mermaid diagram block projects from model.c4 into arc42.md

When `docs/architecture/arc42.md` contains an ordered `<!-- lockstep arch-diagram -->` and `<!-- /lockstep arch-diagram -->` marker pair, `lockstep check arch gen` SHALL project a deterministic Mermaid flowchart rendered from the validated LikeC4 JSON model (showing each component, its Python module when mapped, and each allowed relation, with a visible `*Generated from ...; edit ..., not this block.*` caption) into that marked block alongside `.importlinter`, and `lockstep check arch check` SHALL fail with exit 1 when that block is out of date with `docs/architecture/*.c4`. When `arc42.md` has no `<!-- lockstep arch-diagram -->` markers, `arch gen` and `arch check` SHALL leave `arc42.md` untouched.

Source: Brian, 2026-12-23: "what is th .c4 file? i assuem it is suppsoe dto be a diagram but it doesnt render that way?" -> after proposing auto-projecting a rendered Mermaid diagram from `model.c4` into Section 5 of `arc42.md` -> "yes."

#### Scenario: Arch: Mermaid block updates on gen and fails check when stale

- **GIVEN** a repository with `docs/architecture/model.c4` and `docs/architecture/arc42.md` containing `<!-- lockstep arch-diagram -->` markers
- **WHEN** `lockstep check arch gen` runs and later a new relation is added to the model without regenerating
- **THEN** `arch gen` writes a Mermaid `flowchart TD` block with the model's components, relations, and visible source caption into `arc42.md`, and `arch check` exits 1 reporting `docs/architecture/arc42.md` stale until regenerated

### Requirement: Arch: Nested elements inherit package arrows and project declared views

When `model.c4` nests Python-mapped behavior modules inside a Python-mapped package element, `contracts_from_model` SHALL skip ancestor/descendant module pairs (so a package does not forbid its own child modules), SHALL inherit outgoing/incoming package relations down to nested child elements, and SHALL prune redundant child forbidden entries when an ancestor package is already forbidden. When the validated LikeC4 model defines named views (outside the implicit `index` view), `render_mermaid` SHALL render the primary declared view (preferring `lockstep_packages` when present) and `sync_arch_diagram` SHALL project each declared view cleanly into `docs/architecture/arc42.md` so humans see readable zoomed views while `.importlinter` enforces the full fine-grained module graph.

Source: Brian, 2026-12-26: "even if it is unreabale for a human i feel like it would potentially be very helpful for ai coding agents, and also allows this the plans to be more rpgamatically checkable?" (2026-12-26 `DECISIONS.md` entry, Refactor PR 2).

#### Scenario: Arch: Nested module contracts skip ancestor pairs and render declared views

- **GIVEN** a LikeC4 model with package `pkg` (`app.pkg`) containing nested `pkg.a` (`app.pkg.a`) and `pkg.b` (`app.pkg.b`), a relation `pkg.a -> pkg.b`, a relation `pkg -> core` (`app.core`), and a named view `overview` containing only `pkg` and `core`
- **WHEN** `contracts_from_model` and `render_mermaid` run
- **THEN** `app.pkg` does not forbid `app.pkg.a` or `app.pkg.b`, `app.pkg.b` forbids `app.pkg.a` while inheriting permission to import `app.core`, and `render_mermaid` renders only the `overview` view nodes and edges
