## ADDED Requirements

### Requirement: Ship prior-art gate obeys checks.prior-art from the default branch

`ship` MUST read `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to `block`): `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a change lacks a valid record (still refusing when the check tool itself cannot run), and `block` MUST refuse merges with missing or invalid prior-art records.

Source: Brian, 2026-12-04: "all of the aes fucntionality should be configurable with at least on-block, on-warn, and off options."

#### Scenario: Ship skips prior-art when checks.prior-art is off on the default branch

- **WHEN** `checks.prior-art` is `off` in `lockstep.yaml` on the default branch at `origin`
- **THEN** `ship` skips running the prior-art check and allows the merge

#### Scenario: Ship warns and merges when checks.prior-art is warn and a prior-art record is missing

- **WHEN** `checks.prior-art` is `warn` in `lockstep.yaml` on the default branch at `origin` and a new OpenSpec change lacks a prior-art record
- **THEN** `ship` prints a warning with the prior-art failure and continues the merge
