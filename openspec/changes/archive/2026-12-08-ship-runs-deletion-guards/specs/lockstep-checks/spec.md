## MODIFIED Requirements

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `plan`, `accept`, `run-plan`, `record-tree`, `session-start`, `contract-lock`, and `criteria-coverage` lazily without top-level importing `agentic_engineering_system`.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" retiring `reads`/`record`/`replay` in 6A); earlier 2026-12-05. `contract-lock` and `criteria-coverage` added 2026-12-08 (Brian: "go", moving the deletion guards into lockstep).

#### Scenario: The CLI dispatches the deletion guards

- **WHEN** `lockstep contract-lock --base nope` runs in a git repository
- **THEN** it exits 2 saying it cannot run

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`
