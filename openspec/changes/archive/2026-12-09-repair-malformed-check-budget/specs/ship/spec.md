## ADDED Requirements

### Requirement: A lockstep.yaml-only change may repair a malformed default-branch check budget

When the default branch's `ship.check_budget` is malformed, `ship` SHALL accept a change that touches only
`lockstep.yaml` and whose own `ship.check_budget` is valid, SHALL enforce that valid value for that one
merge, and SHALL print that the merge is a repair. Any other change SHALL stay refused, and there SHALL be
no bypass switch.

Source: aes_20261209 session request, 2026-12-09 (same pattern as a plan repair never being refused)

#### Scenario: A lockstep.yaml-only repair merges

- **GIVEN** the default branch holds a malformed `ship.check_budget` and the branch changes only `lockstep.yaml` to a valid one
- **WHEN** `ship` runs the check
- **THEN** it does not refuse for the budget and prints that the merge is a repair

#### Scenario: Another change stays refused while the budget is malformed

- **GIVEN** the default branch holds a malformed `ship.check_budget` and the branch changes another file too
- **WHEN** `ship` runs the check
- **THEN** it refuses naming `ship.check_budget` and its expected shape
