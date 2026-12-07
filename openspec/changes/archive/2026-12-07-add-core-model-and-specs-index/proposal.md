# Change: Template Core Model stub, AGENTS.md OpenSpec index sync, and adopt-when-changed Core Model check

Plan size: small

## Verbatim request

> Phase 3 (`agentic-engineering-system-canonical`):
>
> 1. Add a compact, practical `## Core Model` stub (10–25 lines: core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` auto-synced OpenSpec index) right above `## UI Object Model` in `template/AGENTS.md.jinja`.
> 2. Extend `lockstep check project` so any repo with `openspec/specs/*/spec.md` syncs the sorted list of capabilities with their 1-line `## Purpose` (skipping placeholder TBD text cleanly) between `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` in `AGENTS.md` (failing `--check` with `stale` if out of date), and warns when `AGENTS.md` has no `openspec/specs` reference at all.
> 3. Add a fast adopt-when-changed `## Core Model` check (`lockstep check core-model`) that checks when a change adds or modifies `openspec/specs/*/spec.md` in a repo that has `AGENTS.md` and is not `prototype_exempt`, warning by default (configurable `block`/`warn`/`off`) when `AGENTS.md` lacks `## Core Model` (or `## Current Working Baseline`).

## Why

An ecosystem audit across 84 repositories in `~/code2` (2026-12-07) showed that only 6 of 80 repos with `AGENTS.md` document a `## Core Model` section and 27 of 36 repos with `openspec/specs/*/spec.md` never point to `openspec/specs/` in `AGENTS.md`. Seeding `## Core Model` in the Copier template, auto-syncing the OpenSpec capability index inside `AGENTS.md` via `lockstep check project`, and adding an adopt-when-changed `lockstep check core-model` check prevents agents from missing a repository's core conceptual primitives and specifications while remaining non-breaking for existing consumer repositories.

Source: Brian, 2026-12-07: "ok i guess i am very concenre dhtat i had to clairfy this across multipel chat turns ... i want a gnerlaized solution to the root failure mode that works for all isntances in all repos/proejcts" (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

## Prior art

Decision: modify — extends Lockstep's existing `lockstep check project` projection loop (`src/lockstep/checks/project.py`), commit-check CLI/config framework (`src/lockstep/checks/cli.py`, `src/lockstep/checks/config.py`), and Copier starter template (`template/AGENTS.md.jinja`, `template/Makefile.jinja`) with one cohesive helper module (`src/lockstep/checks/core_model.py`) rather than introducing an external doc-sync tool or standalone linter that would duplicate OpenSpec parsing and `lockstep.yaml` mode handling.

## What Changes

- Add `src/lockstep/checks/core_model.py` implementing:
  - OpenSpec capability summary extraction, standalone marker parsing outside fenced code blocks (`<!-- lockstep:specs:start -->` / `<!-- lockstep:specs:end -->`), deterministic `AGENTS.md` spec-index rendering, and missing-reference warning detection.
  - Branch-diff adopt-when-changed `## Core Model` check (`lockstep check core-model [--base origin/main]`) detecting added/modified `openspec/specs/*/spec.md` files and verifying `## Core Model` or `## Current Working Baseline` in `AGENTS.md` while skipping `prototype_exempt: true` repos and repos without `AGENTS.md`.
- Wire `AGENTS.md` spec-index sync and missing-reference warnings into `lockstep check project` (and `PostToolUse` `lockstep refresh`), and register `core-model` in `CHECK_NAMES` with default mode `warn` (`DEFAULT_WARN`) plus `prototype_exempt` support in `src/lockstep/checks/config.py`, `src/lockstep/side_file.py`, `src/lockstep/checks/cli.py`, and `src/lockstep/init_repo.py`.
- Seed `## Core Model` directly above `## UI Object Model` in `template/AGENTS.md.jinja`, wire `lockstep check core-model` into `template/Makefile.jinja` and AES's `Makefile`, and dogfood `## Core Model` + `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` in AES's own `AGENTS.md`.
- Fold cleanup of the previously merged OpenSpec archive `openspec/changes/archive/2026-12-07-ship-recheck-if-default-moved` (parent `a7079476c`).

## Shortcuts / Left Out

- Mass-migrating existing consumer repositories or propagating the new AES pin to consumers is intentionally left out (handled separately after all Option A lanes merge, preserving adopt-when-changed).
- Blocking by default (`checks.core-model: block`) is intentionally left out so existing consumer repositories receive a non-breaking warning until they adopt `## Core Model` or opt into `block`.
