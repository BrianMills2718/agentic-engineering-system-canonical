## MODIFIED Requirements

### Requirement: Add-on gates switch off from the copier answers

`scripts/ship.py` SHALL read the keys `ship_planning_gate` and `ship_one_page_plans` from `.copier-answers.yml` on the default branch at `origin` (never from the branch being shipped, so a branch cannot turn its own gate off), reading each as a top-level `key: value` line. When a key's value is `false` (any letter case), ship SHALL skip that gate (the whole planning gate with its plan-repair and upkeep exceptions, or the one-page-plan check) and print and log `ship: planning gate: off (.copier-answers.yml ship_planning_gate: false)` or `ship: one-page plans: off (.copier-answers.yml ship_one_page_plans: false)`. A missing file, a missing key or any other value SHALL leave the gate on. The prior-art check is governed by `checks.prior-art` in `lockstep.yaml` (defaulting to `block`), not `.copier-answers.yml`.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable. we shoudl start with the minimal core than add on other things as needed after the first minimal core milestone". The copier answers file as the one switch, and these two gates as add-ons, inferred by agent in docs/planning/minimal-core-2026-11-20.md sections 5 and 7; reconciled with `checks.prior-art` (2026-12-07).

#### Scenario: The planning gate is switched off

- **GIVEN** a new repository with no planning package whose `.copier-answers.yml` says `ship_planning_gate: false`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints `ship: planning gate: off (.copier-answers.yml ship_planning_gate: false)`

#### Scenario: The one-page-plan check is switched off

- **GIVEN** a branch adding an incomplete one-page plan, in a repository whose `.copier-answers.yml` says `ship_one_page_plans: false`
- **WHEN** ship runs with a passing check
- **THEN** it merges

#### Scenario: No answers file keeps every gate on

- **GIVEN** a new repository with no planning package and no `.copier-answers.yml` on the default branch, or one that only the branch being shipped adds
- **WHEN** ship runs
- **THEN** it is refused as before

### Requirement: Planning gates are set in lockstep.yaml

`ship` SHALL read `planning.gate` (the planning-package gate) and `planning.one_page_plans` (the one-page-plan check) from `lockstep.yaml` on the default branch at `origin`, never from the branch being shipped. Each SHALL be `block`, `warn` or `off`, a bare YAML `true` meaning `block` and `false` meaning `off`; an absent file, section or key SHALL mean `off`. A gate SHALL be off when either this setting or the `.copier-answers.yml` key says off, and the printed and logged line SHALL name the file that said so (`ship: planning gate: off (lockstep.yaml planning.gate: off)`). Under `warn`, a plan verdict (a validator rejection, a missing planning package, an incomplete one-page plan or a plan-list refusal) SHALL print and log `ship: warning: <gate>: <reason>; not refused (lockstep.yaml planning.<key>: warn)` and the merge SHALL go on, while a validator that cannot be fetched or cannot run SHALL still refuse. Any other value SHALL refuse the merge naming the value, with nothing pushed. The prior-art check is configured separately via `checks.prior-art` in `lockstep.yaml`.

Source: Brian, 2026-11-25 ("the whole systm should be configurable"); defaulting absent `planning.gate` and `one_page_plans` to `off` after 1,800-verdict empirical audit approved by Brian, 2026-12-02 (`/grill-me` and `/goal`); reconciled with `checks.prior-art` (2026-12-07).

#### Scenario: Off in lockstep.yaml on the default branch skips the gate

- **GIVEN** a new repository with no planning package whose default branch's `lockstep.yaml` says `planning: {gate: off}`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints `ship: planning gate: off (lockstep.yaml planning.gate: off)`

#### Scenario: A branch cannot switch its own planning gate off in lockstep.yaml

- **GIVEN** a new repository with no planning package and a branch whose own `lockstep.yaml` says `planning: {gate: off}`
- **WHEN** ship runs
- **THEN** it is refused as before

#### Scenario: Warn passes a plan verdict

- **GIVEN** a new repository with no planning package whose default branch's `lockstep.yaml` says `planning: {gate: warn}`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints a `ship: warning: planning gate:` line

#### Scenario: Warn still refuses a validator that cannot be fetched

- **GIVEN** a repository with a planning package, `planning: {gate: warn}` on the default branch and a company-planning source that cannot be fetched
- **WHEN** ship runs
- **THEN** it is refused and nothing is pushed

#### Scenario: A bad planning mode refuses

- **GIVEN** `planning: {gate: sometimes}` on the default branch
- **WHEN** ship runs
- **THEN** it exits 1 naming `sometimes`, with nothing pushed

#### Scenario: An absent planning setting warns

- **GIVEN** a new repository with no planning package and no `planning:` section on its default branch
- **WHEN** ship runs with a passing check
- **THEN** it merges with `planning.gate` off (`ship: planning gate: off (lockstep.yaml planning.gate: off)`) and emits no planning warning

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include `lockstep-fast`, `lockstep-full`, `lockstep`, and `lockstep-project` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes `lane_sweep.py` after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so `lane_sweep.py` can import `lockstep` modules without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup); updated Brian, 2026-12-06, "i apprve your recommendation" (excluding `lockstep-full` in addition to `lockstep-fast`); extended 2026-12-07 to `lockstep` and `lockstep-project` after PR `#1227` moved `lockstep init`'s hooks to `pre-push`.

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast,lockstep-full,lockstep,lockstep-project` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so `lane_sweep.py` imports `lockstep` cleanly
