## MODIFIED Requirements

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count tracked Python lines under `src/`, `scripts/`, and any top-level flat-layout Python package directory (a top-level directory containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch before running the repository check. When `head_lines > max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing (or print a warning and continue when `checks.maintainability` on the default branch is `warn`). A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even while over budget, and a feature branch SHALL NOT disable the sprawl gate by setting `checks.maintainability: off` locally.

Source: Brian, 2026-12-05, "yes" (turning on mechanical anti-sprawl gates ecosystem-wide in `ship` and `onto-canon6`); hardened 2026-12-06 via `/audit` (default-branch mode enforcement, flow/nested YAML parsing, zero-growth allowance).

#### Scenario: A branch exceeding max_prod_lines is refused

- **GIVEN** a repository with `maintainability.max_prod_lines` set in `lockstep.yaml` and a branch whose `src/` + `scripts/` Python line count exceeds that limit without shrinking below the base commit
- **WHEN** ship runs
- **THEN** it refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A flat-layout package exceeding max_prod_lines is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`, `pkg/app.py`, no `src/` folder) with `maintainability.max_prod_lines` set in `lockstep.yaml` and a branch whose line count exceeds that limit without shrinking
- **WHEN** ship runs
- **THEN** it counts the flat-layout package lines, refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A branch shrinking an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that reduces total `src/` + `scripts/` Python lines
- **WHEN** ship runs
- **THEN** the budget gate passes

#### Scenario: A zero-prod-line branch on an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that changes only docs/tests/config (`head_lines == base_lines`)
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

#### Scenario: A feature branch cannot disable the sprawl gate via checks maintainability

- **GIVEN** a repository whose default branch enforces `checks.maintainability: block` and a feature branch that edits `lockstep.yaml` to set `checks: {maintainability: off}` while adding an evaluation module over budget
- **WHEN** ship runs
- **THEN** `ship` reads `checks.maintainability` from the default branch and still refuses the branch

#### Scenario: A repository without max_prod_lines skips the budget gate

- **GIVEN** a repository with no `maintainability.max_prod_lines` configured
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

### Requirement: Refuse newly added evaluation or benchmark harnesses under src

Unless `checks.maintainability` on the remote default branch is `off` in `lockstep.yaml`, `ship` SHALL inspect newly added or renamed `.py` files (`--no-renames`) under `src/` and any top-level flat-layout Python package directory relative to the merge base with the remote default branch and SHALL refuse any newly added or renamed module whose stem matches `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` (or print a warning and continue when `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL NOT be refused.

Source: Brian, 2026-12-05, "yes" (banning new benchmark/evaluation harnesses from `src/` mechanically in `ship`); hardened 2026-12-06 via `/audit` (unprefixed stems and `--no-renames`).

#### Scenario: A newly added evaluation module under src is refused

- **GIVEN** a branch that adds `src/pkg/foo_evaluation_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: A newly added evaluation module under a flat-layout package is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`) and a branch that adds `pkg/foo_benchmark_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: Unprefixed and renamed evaluation modules under src are refused

- **GIVEN** a branch that adds `src/pkg/evaluation.py` and `src/pkg/benchmark_runner.py` and renames `src/pkg/helper.py` to `src/pkg/helper_evaluation.py`
- **WHEN** ship runs
- **THEN** all three offending paths are refused before running the check, nothing is pushed, and ship exits 1

#### Scenario: A pre-existing evaluation module under src is not refused

- **GIVEN** a repository that already had `src/pkg/foo_evaluation_runner.py` on the base commit and a branch that edits another file
- **WHEN** ship runs
- **THEN** the eval-in-src gate passes
