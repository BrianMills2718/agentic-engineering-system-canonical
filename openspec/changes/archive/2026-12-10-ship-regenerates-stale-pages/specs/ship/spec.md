## ADDED Requirements

### Requirement: Ship regenerates stale generated pages before the check

Before the check, when `lockstep.yaml` exists on the default branch at `origin` and `ship.regenerate` is not `off` (`on` is the default), `ship` SHALL run the regenerate command (`SHIP_REGENERATE`, default `uv run lockstep check project`) on the clean tree and, when it exits 0 and changed files, SHALL commit exactly those files in one commit before the privacy read, the gates and the check see the head. A regenerate command that exits non-zero SHALL be refused with the tail of its output and nothing pushed. The setting SHALL be read from the default branch, never the branch being shipped; a value other than `on` or `off` SHALL refuse the merge naming `ship.regenerate`. The check SHALL still run unchanged, so a failure that regeneration does not fix still stops the merge.

Source: issue #1258 (from #1255 recommendation a, 2026-12-09); the default `on` is inferred by agent.

#### Scenario: A stale generated page is regenerated and committed

- **GIVEN** a branch whose generated page is stale and `lockstep.yaml` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerated page is committed on the branch before the check and the merge proceeds

#### Scenario: The setting off leaves stale pages to the check

- **GIVEN** `ship.regenerate: off` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerate command does not run

#### Scenario: A failing regenerate command refuses

- **GIVEN** a regenerate command that exits non-zero
- **WHEN** `ship` runs
- **THEN** ship refuses with the command's output tail and nothing is pushed

#### Scenario: A non-generated failure still stops the merge

- **GIVEN** a regenerate command that changes nothing and a check that fails
- **WHEN** `ship` runs
- **THEN** the check fails and nothing is pushed

#### Scenario: A malformed setting refuses

- **GIVEN** `ship.regenerate: maybe` on the default branch
- **WHEN** `ship` runs
- **THEN** ship refuses naming `ship.regenerate`
