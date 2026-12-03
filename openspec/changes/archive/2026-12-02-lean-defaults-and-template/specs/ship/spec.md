## MODIFIED Requirements

### Requirement: Planning gates are set in lockstep.yaml

`ship` SHALL read `planning.gate` (the planning-package gate) and `planning.one_page_plans` (the one-page-plan check) from `lockstep.yaml` on the default branch at `origin`, never from the branch being shipped. Each SHALL be `block`, `warn` or `off`, a bare YAML `true` meaning `block` and `false` meaning `off`; an absent file, section or key SHALL mean `off`. A gate SHALL be off when either this setting or the `.copier-answers.yml` key says off, and the printed and logged line SHALL name the file that said so (`ship: planning gate: off (lockstep.yaml planning.gate: off)`). Under `warn`, a plan verdict (a validator rejection, a missing planning package, an incomplete one-page plan or a plan-list refusal) SHALL print and log `ship: warning: <gate>: <reason>; not refused (lockstep.yaml planning.<key>: warn)` and the merge SHALL go on, while a validator that cannot be fetched or cannot run SHALL still refuse. Any other value SHALL refuse the merge naming the value, with nothing pushed. The prior-art check has no switch.

Source: Brian, 2026-11-25 ("the whole systm should be configurable"); defaulting absent `planning.gate` and `one_page_plans` to `off` after 1,800-verdict empirical audit approved by Brian, 2026-12-02 (`/grill-me` and `/goal`).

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
