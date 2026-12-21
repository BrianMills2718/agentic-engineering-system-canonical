# Refactor `ship` Domain into 1-Behavior-Per-File Specifications and Modules

Plan size: small
Independent read: 2026-12-21, pass (cold-read Refactor Plan Auditor + Brian approval)
Closes: ship, contract-lock, criteria-coverage, delivery-gate, intent-gate, plan-run, prior-art, privacy-gate, project-graph, ship-budget, ship-check-choice, ship-fast-lane, ship-merge, ship-regen, ship-sprawl, ship-status, ui-critic-gate

## Verbatim request

> i fel like a full refcgor might be wrarranted ... the fact that one behaviro was pslit into 10 files ... /plan ok lets do that

## Goal

Split the 52-requirement `openspec/specs/ship/spec.md` mega-spec and its 23 Python files into 15 focused 1-behavior modules under `src/lockstep/ship_domain/` plus `openspec/specs/project-graph/spec.md`, shared `src/lockstep/contracts.py`, and pure IO adapters in `src/lockstep/plumbing/` (`ship_io.py`, `plan_io.py`), keeping CLI entrypoints and external consumer imports backward compatible.

## How Brian judges it

Every `ship` behavior maps 1-to-1 (1 spec file, 1 Python file under 500 production lines, 1 authored `Status:` docstring line projected into `generated/INDEX.md`, and dedicated tests), with zero regressions in `lockstep.plumbing.verify`.

## Cost and time

Zero API spend; internal structural refactor in one PR (PR 2 of 4).

## Scoring fixed beforehand

All Lockstep static checks (`trace`, `sources`, `project --check`, `arch check`, `changed`, `test-first`, `prior-art`, `maintainability`, `whole-tree`), Windows + Linux `mypy`, and `pytest` pass with 0 regressions, and `generated/INDEX.md` shows 1-to-1 `Status:` rows for all 16 split capabilities.

## What already exists

All 52 requirements already exist verbatim in `openspec/specs/ship/spec.md` and are implemented across `src/lockstep/`.

## Shortcuts / Left Out

- No CLI flag, output format, or consumer `lockstep.yaml` breaking changes.
- `lockstep-guard` (PR 3) and `lockstep-checks` + `layout:` retirement (PR 4) stay in their own sequential PRs.
- `src/aes_addons/worktree_cleanup/` stays out of scope.

## Prior art

Decision: modify — splitting existing canonical `openspec/specs/ship/spec.md` requirements verbatim into 1-behavior-per-file specs per the reconciled AES core design (`docs/decisions/DECISIONS.md` and `aes-config/docs/plans/aes-direction.md` §4c); no external product or library replaces canonical's own internal spec layout.
