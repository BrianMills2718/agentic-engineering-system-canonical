## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: ship posts a commit status on the checked commit

After the check passed (or was skipped because the same tree already passed it) on the exact commit being merged, and after that commit is pushed, `ship` SHALL post a GitHub commit status on it with context `ship`, state `success`, and a description naming the check and the tree hash, before merging the pull request (`gh api repos/{owner}/{repo}/statuses/{sha}`). When posting fails, `ship` SHALL log the failure and still merge; GitHub itself refuses the merge when a ruleset requires the status. `ship.post_status` in `lockstep.yaml` on the default branch (`true` default, or `false`) SHALL switch the post off; any other value SHALL refuse the merge naming the setting.

Source: Brian, 2026-12-09, open question 1 ("on b yes": a GitHub ruleset on `main` requiring a status check only `ship` posts); Brian, 2026-12-10 ("i want all fo thee done").

#### Scenario: The status is posted between push and merge

- **GIVEN** a passing check
- **WHEN** `ship` merges
- **THEN** it posts a `ship` success status on the checked head after the push and before the merge

#### Scenario: A failed post does not stop the merge

- **GIVEN** a status post that GitHub refuses
- **WHEN** `ship` merges
- **THEN** the failure is logged and the merge proceeds

#### Scenario: The setting false posts nothing

- **GIVEN** `ship.post_status: false` on the default branch
- **WHEN** `ship` merges
- **THEN** no status is posted

### Requirement: A command sets the ship ruleset on a repository

`ship-ruleset --repo OWNER/NAME` SHALL create, or update when one named `ship` exists, a repository ruleset named `ship` on the default branch (`~DEFAULT_BRANCH`) requiring the status check `ship`, active, with no bypass actors and no up-to-date requirement. It SHALL be idempotent, `--dry-run` SHALL print the repository's visibility and the request it would send without sending it, and `--remove` SHALL delete the `ship` ruleset (the recovery path when the rule blocks a needed merge).

Source: Brian, 2026-12-09, open question 1 ("on b yes"); Brian, 2026-12-10 ("i want all fo thee done"); applied only to this repository at first, inferred by agent.

#### Scenario: A repository without the ruleset gets one

- **GIVEN** a repository with no `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it creates one requiring the `ship` status check on the default branch

#### Scenario: Running it again updates rather than duplicates

- **GIVEN** a repository with a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it updates that ruleset and creates no second one

#### Scenario: Dry run sends nothing

- **GIVEN** any repository
- **WHEN** `ship-ruleset --repo o/r --dry-run` runs
- **THEN** it prints the visibility and the request and sends no write

#### Scenario: Remove deletes the ship ruleset

- **GIVEN** a repository with or without a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r --remove` runs
- **THEN** it deletes the `ship` ruleset when one exists and sends no write when none does
