# Nightly Mutation Testing Check

## Purpose

Mutation testing check (`lockstep check mutation`): runs opt-in `mutmut` mutation suites per repository and reports surviving mutants without breaking merges by default.

## Requirements

### Requirement: Mutation: Lists surviving mutants per repository

`lockstep check mutation [--timeout S]` SHALL run `mutmut run` in the repository (mutmut from its `.venv/bin`, else
PATH; what to mutate from its `[tool.mutmut]`), read `mutmut results --all true`, print one `<module>: <n> survived`
line per module and end with `mutation: <n> survived, <n> killed[, <n> <status>] of <n> mutants in <s>s (<name>)`,
where `<name>` is `mutation.name` in `lockstep.yaml`, else the origin repository's name.

Source: Brian, 2026-11-24: "i approve adding the redit ideas to the plan" (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations" (moved into Lockstep)

#### Scenario: Mutation: Lists surviving mutants per repository

- **GIVEN** mutmut results with survivors in two modules
- **WHEN** the check runs
- **THEN** it prints each module's survived count, most first, and the summary line

### Requirement: Mutation: Survivors are a report and a broken run is a failure

The mutation check SHALL exit 0 when mutmut finished or was stopped at the time limit, survivors or not, and 2 when
mutmut is missing, fails (naming any test that failed in mutmut's copy), gives no results, or was stopped at the limit
twice running without fewer mutants left unchecked. A run stopped at the limit SHALL stop mutmut's whole process group,
and a results file cut off by the stop SHALL be set aside so mutmut checks those mutants again. In `warn` mode the 2
becomes 0 with a warning, so a nightly run SHALL use `block`.

Source: Brian, 2026-11-24 (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations"

#### Scenario: Mutation: Survivors are a report and a broken run is a failure

- **GIVEN** a run with survivors, a run where a test fails in mutmut's copy, and two stopped runs with no progress
- **WHEN** the check runs
- **THEN** the first exits 0, the second exits 2 naming the test, the second stopped run exits 2

### Requirement: Mutation: One agent issue carries the survivors

With `--issue`, the mutation check SHALL first rerun the shown survivors by name, then keep one open `owner:agent`
issue titled `Mutation testing: code changes <name>'s tests let pass` in `mutation.issue_repo` (default: the origin
repository): open it when none is open and something survived, comment when the survived counts per module changed,
and leave it otherwise, with up to 30 diffs under GitHub's body limit.

Source: Brian, 2026-11-24 (code2-workspace mutation-nightly) and Brian, 2026-11-25: "ia prpove yourr ecommednations"

#### Scenario: Mutation: One agent issue carries the survivors

- **GIVEN** survivors on three runs, the third with one more
- **WHEN** the check runs with `--issue` each time
- **THEN** the first opens the issue, the second leaves it, the third comments on it

### Requirement: Mutation: Off unless switched on and set per repository

`mutation` SHALL be `off` when absent from `lockstep.yaml`. Its last survivors and progress SHALL be kept per
repository under `<git-common-dir>/lockstep-mutation/`, and `mutation.issue_repo` and `mutation.name` SHALL set where
the issue goes and the name in its title and summary.

Source: Brian, 2026-11-25: "ia prpove yourr ecommednations" (directive: issue repository from `lockstep.yaml`, default origin; AES sets code2-workspace)

#### Scenario: Mutation: Off unless switched on and set per repository

- **GIVEN** no `mutation` in `lockstep.yaml`, then `checks: {mutation: block}` with `mutation: {issue_repo: Acme/tracker, name: Widget}`
- **WHEN** `lockstep check mutation --issue` runs each time
- **THEN** the first is skipped and runs nothing; the second opens `Mutation testing: code changes Widget's tests let
  pass` in `Acme/tracker` and keeps its state in the repository's git folder
