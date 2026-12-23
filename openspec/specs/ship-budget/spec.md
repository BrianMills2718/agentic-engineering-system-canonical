# ship-budget Specification

## Purpose

Times verification runs during `ship` and highlights the slowest steps when checks exceed their time budget.

## Requirements

### Requirement: Report a merge check that overruns its time budget and name its slow steps

`ship` SHALL time the repository check (the check command only, after any check-slot wait and environment setup) against `ship.check_budget` in `lockstep.yaml` on the remote default branch: `seconds` (a positive number, default `120`) and `mode` (`off`, `report` or `block`, default `report`). A feature branch SHALL NOT change its own budget. While the check runs, `ship` SHALL stamp each output line with its arrival time. When the check takes longer than `seconds`, `ship` SHALL print and log `ship: check budget exceeded: <N> s against <budget> s` followed by the three longest silent gaps over 5 s, each as the seconds and the output line that preceded the gap (the step that was running). In `report` mode the merge goes on. In `block` mode a check that passed but overran SHALL be refused with nothing pushed and its pass SHALL NOT be recorded, so the next `ship` runs the check again. `off` SHALL skip the report. A `ship.check_budget` that is not a mapping, has an unknown key, a non-positive `seconds` or an unknown `mode` SHALL refuse the merge, naming the setting.

Source: Brian, 2026-12-09, approval of the merge-check speed plan ("Give each repository a time budget for its merge check. Anything slower is a bug to fix."); report-not-block default inferred by agent.

#### Scenario: A slow check is reported and names the slow step

- **GIVEN** a repository whose default branch sets `ship.check_budget` to 1 s in `report` mode and a check that prints a line and then runs 7 s silently
- **WHEN** ship runs the check
- **THEN** the log holds `ship: check budget exceeded:` naming the printed line as the slow step, and the merge goes on

#### Scenario: Block mode refuses a passing slow check

- **GIVEN** `mode: block` and a check that passes in more than its budget
- **WHEN** ship runs the check
- **THEN** ship refuses with nothing pushed and the pass is not recorded

#### Scenario: A branch cannot loosen its own budget

- **GIVEN** a branch that raises `seconds` and sets `mode: off` in its own `lockstep.yaml`
- **WHEN** ship runs the check
- **THEN** the default branch's budget still applies

### Requirement: Refuse a malformed check budget at the merge that adds it

`ship` SHALL validate the `ship.check_budget` in the branch's own `lockstep.yaml` with the same rules as the
default branch's value, and SHALL refuse the merge, with nothing pushed, when the branch's value is
malformed; it SHALL NOT fall back to report mode. The refusal SHALL name `ship.check_budget`, the offending key or value, and the expected shape (`seconds` a positive number, `mode` one of `off`, `report`, `block`).

Source: aes_20261209 session request, 2026-12-09 (malformed budget must be refused where it is added, never treated as report mode)

#### Scenario: A malformed branch value is refused

- **GIVEN** a branch whose `lockstep.yaml` holds `ship.check_budget: {seconds: -5, mode: sometimes}`
- **WHEN** `ship` runs the check
- **THEN** it refuses with a message naming `ship.check_budget` and its expected shape, and pushes nothing

#### Scenario: A malformed default-branch value is refused with its shape

- **GIVEN** the default branch holds a malformed `ship.check_budget`
- **WHEN** `ship` runs the check
- **THEN** it refuses naming `ship.check_budget` and the expected shape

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
