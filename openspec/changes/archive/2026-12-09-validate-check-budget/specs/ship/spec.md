## ADDED Requirements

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
