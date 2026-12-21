# AGENTS.md Core Model Check

## Purpose

Core-model check (`lockstep check core-model`): ensures OpenSpec changes maintain a concise `## Core Model` summary in `AGENTS.md`.

## Requirements

### Requirement: Core model: Spec changes check for Core Model in AGENTS.md

`lockstep check core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:` so existing consumer repositories receive a non-breaking adopt-when-changed warning until they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>` (including untracked spec files). When no `AGENTS.md` exists at the repository root, or `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0` and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3; adopt-when-changed and Policy `prototype-exempt-before-v1`).

#### Scenario: Core model check flags missing section when specs change and honors block warn and off

- **GIVEN** a git repository with `AGENTS.md` lacking `## Core Model` (or holding it only inside a fenced code block) and a branch that adds or edits `openspec/specs/core/spec.md`
- **WHEN** `lockstep check core-model --base main` runs with `checks.core-model` unset (default `warn`), set to `block`, and set to `off`
- **THEN** default `warn` prints `missing-core-model AGENTS.md` with a warning and exits 0, `block` prints `missing-core-model AGENTS.md` and exits 1, and `off` prints `skipped (off)` and exits 0

#### Scenario: Core model check passes when Core Model or Current Working Baseline exists or no specs changed

- **GIVEN** a git repository whose branch edits `openspec/specs/core/spec.md` with `## Core Model` (or `## Current Working Baseline`) in `AGENTS.md`, and a branch that changes only Python code without touching `openspec/specs/`
- **WHEN** `lockstep check core-model --base main` runs under `checks.core-model: block`
- **THEN** both pass with exit 0

#### Scenario: Core model check skips prototype exempt repos and repos without AGENTS.md

- **GIVEN** a git repository with `prototype_exempt: true` in `lockstep.yaml` (even with `checks.core-model: block` and `AGENTS.md` lacking `## Core Model`), a repository without `AGENTS.md`, and a repository with an invalid non-boolean `prototype_exempt`
- **WHEN** `lockstep check core-model --base main` runs on each after modifying `openspec/specs/core/spec.md`
- **THEN** the `prototype_exempt` repository and the repository without `AGENTS.md` both pass with exit 0, and the invalid `prototype_exempt` value exits 2
