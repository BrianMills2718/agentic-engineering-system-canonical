# Refactor `guard` Domain into 1-Behavior-Per-File Specifications and Modules

Plan size: small
Independent read: 2026-12-21, pass (cold-read Refactor Plan Auditor + Brian approval)
Closes: lockstep-guard, edit-guard, hook-telemetry, init-repo, session-start, shell-targets, starter-template

## Verbatim request

> i fel like a full refcgor might be wrarranted ... the fact that one behaviro was pslit into 10 files ... /plan ok lets do that

## Goal

Split the 30-requirement `openspec/specs/lockstep-guard/spec.md` mega-spec and its guard modules into 6 focused 1-behavior units (`edit-guard`, `shell-targets`, `init-repo`, `session-start`, `hook-telemetry`, `starter-template`) under `src/lockstep/guard_domain/` plus `src/lockstep/plumbing/hook_clients.py`, keeping `lockstep-hook` and `python -m lockstep.hook` backward compatible.

## How Brian judges it

Every guard behavior maps 1-to-1 (1 spec, 1 Python module under 500 prod lines with authored `Status:` projected into `generated/INDEX.md`, dedicated tests under `tests/guard/`), with zero regressions in `lockstep.plumbing.verify`.

## Cost and time

Zero API spend; internal structural refactor (PR 3 of 4).

## Scoring fixed beforehand

All Lockstep static checks, LikeC4/import-linter, Windows + Linux `mypy`, and `pytest` pass with 0 regressions, and `generated/INDEX.md` shows 1-to-1 `Status:` rows for all 5 Python guard behaviors.

## What already exists

All 30 requirements already exist verbatim in `openspec/specs/lockstep-guard/spec.md` and are implemented in `src/lockstep/` and `template/`.

## Shortcuts / Left Out

- No CLI flag, hook protocol, or consumer `lockstep.yaml` breaking changes.
- `lockstep-checks` and `layout:` retirement remain in PR 4.

## Prior art

Decision: modify — internal structural refactor splitting existing canonical `openspec/specs/lockstep-guard/spec.md` requirements verbatim into 1-behavior-per-file specs per reconciled AES core design (`docs/decisions/DECISIONS.md` and `aes-config/docs/plans/aes-direction.md` §4c).
