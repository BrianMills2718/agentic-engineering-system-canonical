## MODIFIED Requirements

### Requirement: Ship prior-art gate obeys checks.prior-art from the default branch

`ship` MUST read `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to `block`, tolerating unknown sibling check names written by newer Lockstep versions) and record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`): `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a change lacks a valid record (still refusing when the check tool itself cannot run), and `block` MUST refuse merges with missing or invalid prior-art records.

Source: Brian, 2026-12-04: "i approve all of these" (recording prior-art verdicts and isolating `check_setting` from unknown sibling check names).

#### Scenario: Ship skips prior-art when checks.prior-art is off on the default branch

- **WHEN** `checks.prior-art` is `off` in `lockstep.yaml` on the default branch at `origin` (even alongside an unknown sibling key in `checks:`)
- **THEN** `ship` skips running the prior-art check, records an `off` verdict, and allows the merge

#### Scenario: Ship warns and merges when checks.prior-art is warn and a prior-art record is missing

- **WHEN** `checks.prior-art` is `warn` in `lockstep.yaml` on the default branch at `origin` and a new OpenSpec change lacks a prior-art record
- **THEN** `ship` prints a warning with the prior-art failure, records a `warn` verdict shown by `lockstep status --parts`, and continues the merge
