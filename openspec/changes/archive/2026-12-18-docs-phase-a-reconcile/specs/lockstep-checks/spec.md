## MODIFIED Requirements

### Requirement: Lockstep CLI entrypoint does not import legacy agentic_engineering_system

The `lockstep` console entrypoint (`lockstep.cli:cli`) SHALL dispatch `check`, `refresh`, `init`, `layout`, `seams`, `status`, `show`, `accept`, `run-plan`, `record-tree`, `session-start`, `contract-lock`, and `criteria-coverage` lazily without top-level importing `agentic_engineering_system`. Invoking the retired `plan` subcommand SHALL print a retirement notice naming git `786ab0cd6` and exit 2.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" retiring `reads`/`record`/`replay` in 6A); earlier 2026-12-05. `contract-lock` and `criteria-coverage` added 2026-12-08 (Brian: "go", moving the deletion guards into lockstep). `plan` retirement reconciled 2026-12-18 (Brian: "proceed" after Muse Ember docs audit).

#### Scenario: The CLI dispatches the deletion guards

- **WHEN** `lockstep contract-lock --base nope` runs in a git repository
- **THEN** it exits 2 saying it cannot run

#### Scenario: Importing lockstep.cli loads no legacy agentic_engineering_system module

- **WHEN** a fresh Python process imports `lockstep.cli`
- **THEN** `agentic_engineering_system` is not present in `sys.modules`

#### Scenario: Retired plan subcommand exits 2 naming git 786ab0cd6

- **WHEN** `lockstep plan check` runs via `lockstep.cli:cli`
- **THEN** it exits 2 and prints a retirement message naming git `786ab0cd6`
