## ADDED Requirements

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` is not `off`, `ship` SHALL count tracked Python lines under `src/` and `scripts/` on `HEAD` against the merge base with the remote default branch before running the repository check. When `head_lines > max_prod_lines` and `head_lines >= base_lines`, `ship` SHALL refuse and push nothing (or print a warning and continue when `checks.maintainability` is `warn`). A branch that reduces total lines (`head_lines < base_lines`) SHALL be allowed even while over budget.

Source: Brian, 2026-12-05, "yes" (turning on mechanical anti-sprawl gates ecosystem-wide in `ship` and `onto-canon6`).

#### Scenario: A branch exceeding max_prod_lines is refused

- **GIVEN** a repository with `maintainability.max_prod_lines` set in `lockstep.yaml` and a branch whose `src/` + `scripts/` Python line count exceeds that limit without shrinking below the base commit
- **WHEN** ship runs
- **THEN** it refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A branch shrinking an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that reduces total `src/` + `scripts/` Python lines
- **WHEN** ship runs
- **THEN** the budget gate passes

#### Scenario: A repository without max_prod_lines skips the budget gate

- **GIVEN** a repository with no `maintainability.max_prod_lines` configured
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

### Requirement: Refuse newly added evaluation or benchmark harnesses under src

Unless `checks.maintainability` is `off` in `lockstep.yaml`, `ship` SHALL inspect newly added `.py` files under `src/` relative to the merge base with the remote default branch and SHALL refuse any newly added module whose stem matches `(_evaluation|_benchmark|_experiment)(_|$)` (or print a warning and continue when `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL NOT be refused.

Source: Brian, 2026-12-05, "yes" (banning new benchmark/evaluation harnesses from `src/` mechanically in `ship`).

#### Scenario: A newly added evaluation module under src is refused

- **GIVEN** a branch that adds `src/pkg/foo_evaluation_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: A pre-existing evaluation module under src is not refused

- **GIVEN** a repository that already had `src/pkg/foo_evaluation_runner.py` on the base commit and a branch that edits another file
- **WHEN** ship runs
- **THEN** the eval-in-src gate passes
