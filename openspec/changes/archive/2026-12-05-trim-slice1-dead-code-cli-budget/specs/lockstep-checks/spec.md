## ADDED Requirements

### Requirement: Maintainability enforces an opt-in max_prod_lines repository budget

When `lockstep.yaml` sets `maintainability: {max_prod_lines: <positive int>}` and `checks.maintainability` is enabled (`block` or `warn`), `lockstep check maintainability` SHALL sum the line counts of all Python files under its checked production folders (`src`, `scripts` by default) and report a `budget-exceeded` finding whenever the working tree exceeds `max_prod_lines` without reducing the total line count below the merge base. Invalid (non-integer or non-positive) `maintainability.max_prod_lines` values SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-05: "ui approve rpoceed" (Policy `anti-sprawl-repo-budgets`: hard per-repo production line budget in `lockstep.yaml`).

#### Scenario: Max prod lines blocks growth over budget and allows trimming

- **WHEN** `lockstep.yaml` sets `checks: {maintainability: block}` and `maintainability: {max_prod_lines: 4}` on a repository whose base Python total is 6 lines
- **THEN** a branch that grows to 7 lines fails with a `budget-exceeded` finding and exit 1, while a branch that trims to 5 lines exits 0

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `plan`, `accept`, `run-plan`, `reads`, `record`, `record-tree`, and `replay` lazily without top-level importing `agentic_engineering_system`.

Source: Brian, 2026-12-05: "ui approve rpoceed" (Policy `anti-sprawl-repo-budgets`: decouple lean Lockstep CLI from legacy engine).

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`
