## ADDED Requirements

### Requirement: ship chooses the repository's own check

When `--check` is not given, `ship` SHALL run, in this order: `ship.check` (a non-empty text command) from `lockstep.yaml` on the default branch at `origin`, never the branch being shipped; else `make check` when the repository's Makefile has a `check` target; else it SHALL refuse the merge, with nothing pushed, saying how to add the committed setting (`ship: {check: "<command>"}` in `lockstep.yaml`, merged to the default branch). A `ship.check` that is not a non-empty text, or an unknown `ship.check_override`, SHALL refuse the merge naming the setting; other keys under `ship:` SHALL be tolerated. The doc-only fast lane SHALL apply on top of whichever command was chosen.

Source: Brian, 2026-12-09, agreement to the rollout order (a)-(d) in aes-direction.md, open question 6.

#### Scenario: The committed setting is used

- **GIVEN** the default branch sets `ship.check` to a command
- **WHEN** `ship` runs with no `--check`
- **THEN** it runs that command and prints and logs that it came from the committed setting

#### Scenario: Without a setting the Makefile check is used

- **GIVEN** no `ship.check` and a Makefile with a `check` target
- **WHEN** `ship` runs with no `--check`
- **THEN** it runs `make check`

#### Scenario: With neither, ship refuses

- **GIVEN** no `ship.check` and no Makefile `check` target
- **WHEN** `ship` runs with no `--check`
- **THEN** it refuses, pushes nothing, and says how to add `ship.check`

#### Scenario: A branch cannot choose its own check

- **GIVEN** a branch whose `lockstep.yaml` sets `ship.check` but the default branch does not
- **WHEN** `ship` runs with no `--check`
- **THEN** the branch's setting is ignored

### Requirement: A check flag that differs from the repository's check follows ship.check_override

When `--check` names a command that differs from the one chosen in "ship chooses the repository's own check" (the committed setting, else `make check`), `ship` SHALL follow `ship.check_override` from the default branch: `off` runs the flag silently, `warn` (the default when absent) prints and logs one warning line and runs the flag, `block` refuses the merge with nothing pushed and names the repository's check and the committed settings to change. A `--check` equal to the chosen command, or one given where no repository check exists, is not an override. There SHALL be no environment-variable switch.

Source: Brian, 2026-12-09, same agreement; `warn` default pending the replay in rollout step (d), inferred by agent.

#### Scenario: Off mode runs the flag silently

- **GIVEN** a committed check and `ship.check_override: off`
- **WHEN** `ship --check <other>` runs
- **THEN** the other command runs and no warning is printed

#### Scenario: Warn mode warns and runs the flag

- **GIVEN** a committed check and no `ship.check_override`
- **WHEN** `ship --check <other>` runs
- **THEN** one warning line names both commands and the other command runs

#### Scenario: Block mode refuses a differing flag

- **GIVEN** a committed check and `ship.check_override: block`
- **WHEN** `ship --check true` runs
- **THEN** ship refuses, the flag's command does not run, and nothing is pushed

### Requirement: Every ship run records which check it used

For every run that reaches the check choice, `ship` SHALL print and log which check it used and where it came from (`committed`, `makefile` or `flag`), and SHALL append one line to `planning-verdicts/<date>.jsonl` (gate `check-choice`) holding `check`, `check_source`, `committed_check` (the repository's own check, or null) and `flag_overrode_check` (true when a flag differed from it), with the override mode and outcome (`pass`, `warn`, `refuse` or `off`).

Source: Brian, 2026-12-09, same agreement ("logging that step (c) will need").

#### Scenario: The record names the check and its source

- **GIVEN** a run with a committed check and a differing flag in `warn` mode
- **WHEN** ship runs
- **THEN** the record holds the flag as `check`, source `flag`, the committed command, and `flag_overrode_check: true`
