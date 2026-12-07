## MODIFIED Requirements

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

### Requirement: Changed: Every plan that names a listed requirement states its size

The changed check SHALL read, in each plan that names a listed requirement, every line `Plan size: small` or `Plan size: full` that stands outside a fenced code block: in the `proposal.md` of an OpenSpec change, or in the page itself for a page in `docs/plans/`. A listed requirement's size SHALL be `full` when any plan naming it says `full`, otherwise `small` when one says `small`. When `planning.gate` in `lockstep.yaml` is enabled (`warn` or `block`), the check SHALL report `no-plan-size` and exit 1 for a listed requirement that a plan names when no plan naming it gives a size, and the finding SHALL name the file the line belongs in; when `planning.gate` is `off` (the default), omitting `Plan size:` SHALL NOT report `no-plan-size`. For a requirement whose size is explicitly `full`, regardless of `planning.gate`, it SHALL report `no-planning-package` and exit 1 unless a plan naming it has, outside a fenced code block, a line `Planning package: <path>` (the path with or without backticks) whose path is a file in the repository. It SHALL print each listed requirement's size in its text block and include it in its JSON output. A requirement reported `unplanned` SHALL get no size finding.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (3A: remove Company Planning Plan size ceremony when planning.gate is off); earlier Brian, 2026-11-17 (Decision 7A).

#### Scenario: Changed: A plan marked small passes

- **GIVEN** a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has the line `Plan size: small`
- **WHEN** the check runs
- **THEN** the requirement's block prints the size `small`, there is no size finding, the count line has `small=1`, and it exits 0

#### Scenario: Changed: A plan with no size line passes when planning gate is off

- **GIVEN** a repository with `planning.gate` unset or `off`, a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has no `Plan size:` line
- **WHEN** the check runs
- **THEN** there is no `no-plan-size` finding, the count line has `no_plan_size=0`, and it exits 0

#### Scenario: Changed: A plan with no size line fails

- **GIVEN** a repository with `planning.gate` set to `warn` or `block`, a requirement that differs from the base, and an OpenSpec change naming it whose `proposal.md` has no `Plan size:` line
- **WHEN** the check runs
- **THEN** it reports `no-plan-size` for the requirement with the path of that `proposal.md`, the count line has `no_plan_size=1`, and it exits 1

#### Scenario: Changed: A size line inside a code block does not count

- **GIVEN** the same change in a repository with `planning.gate` set to `warn` or `block`, whose `proposal.md` has the line `Plan size: small` only inside a fenced code block
- **WHEN** the check runs
- **THEN** it reports `no-plan-size` for the requirement and exits 1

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
