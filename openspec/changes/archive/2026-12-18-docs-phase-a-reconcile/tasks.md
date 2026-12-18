# Tasks: Phase A docs reconciliation and consolidation

- [x] Author OpenSpec change `docs-phase-a-reconcile`
- [x] Add failing-on-base test for retired `lockstep plan` subcommand in `tests/lockstep/test_lockstep_contract_lock.py`
- [x] Add explicit retired `plan` branch in `src/lockstep/cli.py`
- [x] Fix confirmed doc inconsistencies, policy gaps, and `mutmut` pin alignment
- [x] Clean up and shrink `docs/planning/open-questions.json` (close/transfer 15 stale questions, trim resolved evidence)
- [x] Consolidate front-door docs (`AGENTS.md`, `.project-brain/now.md`, `wiki/index.md`, `README.md`, `wiki/audit.md`) and `git rm` the two 2026-12-11 archived OpenSpec folders
- [x] Archive `docs-phase-a-reconcile` with `openspec archive`, resync with `lockstep check project`, and ship via `ship`
