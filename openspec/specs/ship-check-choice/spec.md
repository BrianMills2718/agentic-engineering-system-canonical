# ship-check-choice Specification

## Purpose

Reads the merge verification command from the main branch so a feature branch cannot weaken its own merge check.

## Requirements

### Requirement: ship chooses the repository's own check

When `--check` is not given, `ship` SHALL run, in this order: `ship.check` (a non-empty text command) from `lockstep.yaml` on the default branch at `origin`, never the branch being shipped; else `make check` when the repository's Makefile has a `check` target; else it SHALL refuse the merge, with nothing pushed, saying how to add the committed setting (`ship: {check: "<command>"}` in `lockstep.yaml`, merged to the default branch). When `--check` is given and the repository has no check (neither of those two) and `ship.check_override` is `block`, `ship` SHALL refuse the merge with nothing pushed, telling the agent to add `ship.check` to `lockstep.yaml` (or a Makefile `check` target) in this change, except when the branch being shipped itself sets `ship.check` in its own `lockstep.yaml` and the flag equals that command (the bootstrap path; a branch that adds a Makefile `check` target already counts as having the Makefile check, so `--check "make check"` or no flag runs it). Under `warn` or `off`, a `--check` where the repository has no check SHALL run the flag. A `ship.check` that is not a non-empty text, or an unknown `ship.check_override`, SHALL refuse the merge naming the setting; other keys under `ship:` SHALL be tolerated. The doc-only fast lane SHALL apply on top of whichever command was chosen.

Source: Brian, 2026-12-09, agreement to the rollout order (a)-(d) in aes-direction.md, open question 6; the refusal of a flag with no repository check and its bootstrap path, Brian, 2026-12-10 ("i want all fo thee done", approving step 0(c) and (d)).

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

#### Scenario: A flag where the repository has no check is refused

- **GIVEN** no `ship.check`, no Makefile `check` target and no `ship.check_override` setting
- **WHEN** `ship --check <command>` runs
- **THEN** it refuses, the command does not run, nothing is pushed, and the message says to add `ship.check` in this change

#### Scenario: A branch that adds its own check ships with it

- **GIVEN** no check on the default branch and a branch whose `lockstep.yaml` sets `ship.check` to a command
- **WHEN** `ship --check <that command>` runs
- **THEN** the command runs, the merge proceeds, and the record names source `branch`

#### Scenario: A flag that differs from the added check is refused

- **GIVEN** no check on the default branch and a branch whose `lockstep.yaml` sets `ship.check` to one command
- **WHEN** `ship --check <another command>` runs
- **THEN** it refuses and nothing is pushed

#### Scenario: A branch that adds a Makefile check ships with make check

- **GIVEN** no check on the default branch and a branch that adds a Makefile `check` target
- **WHEN** `ship --check "make check"` runs
- **THEN** `make check` runs and the merge proceeds

#### Scenario: Warn mode runs a flag where the repository has no check

- **GIVEN** no repository check and `ship.check_override: warn` on the default branch
- **WHEN** `ship --check <command>` runs
- **THEN** the command runs and the merge proceeds

### Requirement: A check flag that differs from the repository's check follows ship.check_override

When `--check` names a command that differs from the one chosen in "ship chooses the repository's own check" (the committed setting, else `make check`), `ship` SHALL follow `ship.check_override` from the default branch: `off` runs the flag silently, `warn` prints and logs one warning line and runs the flag, `block` (the default when absent) refuses the merge with nothing pushed and names the repository's check and the committed settings to change. A `--check` equal to the chosen command is not an override; a `--check` where no repository check exists follows "ship chooses the repository's own check". There SHALL be no environment-variable switch.

Source: Brian, 2026-12-09, same agreement; the `block` default, Brian, 2026-12-10 ("i want all fo thee done", step 0(d)) after the replay of rollout step (c).

#### Scenario: Off mode runs the flag silently

- **GIVEN** a committed check and `ship.check_override: off`
- **WHEN** `ship --check <other>` runs
- **THEN** the other command runs and no warning is printed

#### Scenario: Warn mode warns and runs the flag

- **GIVEN** a committed check and `ship.check_override: warn`
- **WHEN** `ship --check <other>` runs
- **THEN** one warning line names both commands and the other command runs

#### Scenario: Block mode refuses a differing flag

- **GIVEN** a committed check and `ship.check_override: block`
- **WHEN** `ship --check true` runs
- **THEN** ship refuses, the flag's command does not run, and nothing is pushed

#### Scenario: Without a setting a differing flag is refused

- **GIVEN** a committed check and no `ship.check_override`
- **WHEN** `ship --check <other>` runs
- **THEN** ship refuses and nothing is pushed

### Requirement: Every ship run records which check it used

For every run that reaches the check choice, `ship` SHALL print and log which check it used and where it came from (`committed`, `makefile`, `flag`, or `branch` for the bootstrap path), and SHALL append one line to `planning-verdicts/<date>.jsonl` (gate `check-choice`) holding `check`, `check_source`, `committed_check` (the repository's own check, or null) and `flag_overrode_check` (true when a flag differed from it), with the override mode and outcome (`pass`, `warn`, `refuse` or `off`). `scripts/replay_check_choice.py` SHALL replay those lines through the same decision code `ship` uses, under a given override mode, and print each run that would now be refused.

Source: Brian, 2026-12-09, same agreement ("logging that step (c) will need"); the replay script, Brian, 2026-12-10 (step 0(c)).

#### Scenario: The record names the check and its source

- **GIVEN** a run with a committed check and a differing flag in `warn` mode
- **WHEN** ship runs
- **THEN** the record holds the flag as `check`, source `flag`, the committed command, and `flag_overrode_check: true`

#### Scenario: The replay lists runs the new default would refuse

- **GIVEN** log lines for a typed check with no repository check, a run of the committed check, and a differing flag
- **WHEN** the replay runs under `block`
- **THEN** it lists the first and third as refused and the second as passing
