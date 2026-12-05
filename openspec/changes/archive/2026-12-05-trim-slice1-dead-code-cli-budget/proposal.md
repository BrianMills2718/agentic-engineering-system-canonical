# Trim Slice 1: Remove Retired Learning-Loop/Concern-Repair Code, Decouple CLI, Add max_prod_lines Budget

Plan size: small
Wording-only: learning-loop/the-loop-runs-without-project-meta

## Why

Auditing AES measured 37,485 production lines (and 31,447 test lines) including disabled `learning_loop` scripts (5 timers retired on 2026-12-03), the retired `concern_repair` verifier, and top-level coupling of the `lockstep` CLI entrypoint (`lockstep.check:cli`) to the legacy `agentic_engineering_system` package. Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05) directs removing parked dead code, decoupling lean Lockstep from legacy AES, and adding an opt-in `max_prod_lines` repo size budget.

## What Changes

- Remove the disabled feedback-loop collector/problems/subagents/fix-owner/policies/licences/effects scripts, their disabled systemd units, the retired `concern_repair` verifier and prompts, and their matching tests while keeping every script with active callers (`external_ideas`, `external_judge`, `feedback_log`, `label_items`, `notify`, `alert`, `records`, `transcripts`).
- Extract a thin `src/lockstep/cli.py` entrypoint (`lockstep = "lockstep.cli:cli"`) that dispatches subcommands without top-level importing `agentic_engineering_system`.
- Add opt-in `maintainability.max_prod_lines` support to `lockstep.checks.config` and `lockstep check maintainability` so lean repositories can enforce a production-line budget while still allowing PRs that reduce line count toward the cap.

## Prior art

- `lockstep.checks.maintainability`: already checks per-file `max_lines` growth against the merge base; extending it with an opt-in repo-total `max_prod_lines` setting reuses the existing Python file inventory and `checks.maintainability` mode (`block`/`warn`/`off`) with no new dependency.
- `lockstep.check:cli`: existing CLI router; moving `cli()` into `src/lockstep/cli.py` and re-exporting it from `src/lockstep/check.py` preserves backwards compatibility while removing the top-level legacy import.
- Decision: modify existing Lockstep modules (`cli.py`, `checks/config.py`, `checks/maintainability.py`) and `git rm` verified zero-caller retired scripts in place.
