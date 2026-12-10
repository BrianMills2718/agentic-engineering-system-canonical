## REMOVED Requirements

### Requirement: Work units form a checked DAG

**Reason**: no repository has `docs/planning/work-units.json`; the check never ran on real work.

**Migration**: plans list their tasks in OpenSpec `tasks.md` and GitHub issues; restore with `git show 786ab0cd6:src/lockstep/work_units.py`.

### Requirement: `lockstep plan check` runs Company Planning's validator

**Reason**: it also read the retired work-units file; replaced by "`lockstep plan check` runs only Company Planning's validator".

**Migration**: same command and flags; the `--json` object no longer has `work_units`.

## ADDED Requirements

### Requirement: `lockstep plan check` runs only Company Planning's validator

`lockstep plan check` SHALL accept `--repo PATH` (default the current directory) and `--json`. It SHALL run Company
Planning's `validate_planning_package.py` on `docs/planning/planning-package.json` under the repository, fetched from
origin/main of Company Planning and run by the same function and interpreter choice `ship` uses (so
`SHIP_PLANNING_VALIDATOR`, `SHIP_COMPANY_PLANNING` and `SHIP_VALIDATOR_PYTHON` work the same), print the validator's
output, and exit with the validator's exit status, except that, as in `ship`, a package that fails only the freshness
check (it passes with `--no-freshness`) exits 0 with a warning. It SHALL exit 2, saying why, when the repository has no planning
package or the validator cannot be fetched or run, or exits with a status other than 0 or 1. With `--json` it SHALL print one object with `ok` and the validator's
exit status and output. `lockstep plan units` (the work-unit check, retired 2026-12-10) SHALL exit 2 saying it was retired and naming the commit that holds it. Lockstep SHALL hold no copy of the validator's checks.

Source: Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 5: "`lockstep plan check` validates it"); one plan checker approved by Brian, 2026-11-25: "ia prpove yourr ecommednations though" (Company Planning's validator kept as that checker: inferred by agent, the archived one-plan-checker proposal, restored by `docs/retired/2026-11-25.md`).

#### Scenario: The validator's verdict is the command's verdict

- **GIVEN** a repository with a planning package and a validator that exits 1
- **WHEN** `lockstep plan check` runs
- **THEN** it prints the validator's output and exits 1; with a validator that exits 0 it exits 0

#### Scenario: A package out of date only by freshness passes with a warning

- **GIVEN** a validator that exits 1, and 0 with `--no-freshness`
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 0 and prints a warning that the package is out of date

#### Scenario: A repository with no planning package cannot be checked

- **GIVEN** a repository without `docs/planning/planning-package.json`
- **WHEN** `lockstep plan check` runs
- **THEN** it exits 2 and names the missing package

Source of the retirement: Brian, 2026-12-10, approving the keep-or-retire sweep: "i want all fo thee done".

#### Scenario: The retired work-unit command says so

- **GIVEN** any repository
- **WHEN** `lockstep plan units` runs
- **THEN** it exits 2 and says the command was retired
