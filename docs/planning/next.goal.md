---
description: Lean AES v2 goal and current-state plan — 1 focused tool (Lockstep + OpenSpec + LikeC4 + ship), reactive PostToolUse sync, narrow PreToolUse guard, and standalone multi-session Python validation
---

# Plan: Lean AES v2 — One Focused Tool

Planning package: exempt -- single-repo tool simplification settled with Brian on 2026-12-02 (dropping the 4-part umbrella; earlier planning package retired at `b9c9c714c`).

**Execution profile:** continuous-light

Plan size: small

Source: Brian, 2026-12-02 (`/grill-me` and `/goal` alignment): narrow `agentic-engineering-system-canonical` to one focused tool (`Lockstep + OpenSpec + LikeC4 + ship`), keep machine-wide rules in `code2-workspace`, treat Company Planning and the feedback loop as separate/retired concerns, and validate first on a standalone evolving multi-session Python backend.

## Product boundary

| In scope (AES canonical) | Out of scope (elsewhere or retired) |
| --- | --- |
| **OpenSpec** specifications (`openspec/specs/`) with inline `## Prior art` in `proposal.md` | **Machine-wide agent rules** (`~/code2/workspace/agents/`, owned by `code2-workspace`) |
| **Lockstep** traceability (`Implements:` ↔ `@pytest.mark.req`), navigational `generated/wiki/`, file-local `generated/files.md`, `PostToolUse` `lockstep refresh`, narrow `PreToolUse` derived-target read-only guard | **Company Planning 10-part packages** (`planning.gate` and `one_page_plans` default to `off`; opt-in only) |
| **LikeC4 → `import-linter`** one-way architectural layer contracts (`lockstep check arch`) | **Feedback loop timers** (disabled until a bounded downstream consumer passes dry-run stop rules) |
| **`ship`** local check + merge + public `publish-checker` privacy gate | **Legacy `.aes/` modules and 8 active systemd-coupled workstation scripts** (untouched while existing consumers migrate) |

## Canonical example

A fresh Copier copy (`uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>`) creates a lean `lockstep.yaml` (`generated_wiki: true`, `file_index: true`, `document_homes:`, no `layout:` rows required, `planning` gates off by default).

- Editing a `.py`, test, `openspec/specs/`, or non-generated `.md` file triggers `PostToolUse` `lockstep refresh` to update `generated/wiki/` and `generated/files.md` (plus any declared `projections:` blocks) automatically.
- Hand-editing inside `generated/` or `<!-- lockstep facts: -->` is refused by `PreToolUse` `lockstep-hook` naming the owning source file; normal `.py` edits and new files are never blocked mid-turn unless a repo explicitly opts into `layout:` + `guard.mode: block`.
- `make check` and `ship` enforce OpenSpec `trace`, `sources`, `project --check`, LikeC4 `arch` (`lint-imports` + `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, inline `## Prior art` (when adding a requirement), and `publish-checker` (public repos).

## Active roadmap and validation

| Slice | Status | What it delivers |
| --- | --- | --- |
| PRs #1137–#1142 | Done (2026-12-02) | Operational fixes, pointer-only docstrings (−6,766 lines), navigational wiki + file-local index + shrunk AES `lockstep.yaml` (−3,771 lines), retired 143 clutter files (`md=99/100`, `exception=0`, −23,587 lines), inline `## Prior art` in `proposal.md` |
| PR #1143 (PR 7) | Done (2026-12-02) | Decoupled `generated_wiki` and `file_index` from `layout:`, extended `PostToolUse` `lockstep refresh` to wiki + file index, narrowed layout-free `PreToolUse` derived-target guard, wired `PostToolUse` into `template/` |
| PR 8 | Active | Default `planning.gate` and `one_page_plans` to `off`, simplify `template/lockstep.yaml.jinja` to ~15 lines (layout-free), update this goal doc, verify cold Copier end-to-end test on `origin/main` |
| Slice 9 — Standalone 4-session Python benchmark | Open | Repeatable 4-session evolving Python backend (`domain -> storage -> services -> cli`: v1 build -> requirement change + new module -> cross-cutting refactor + invariant -> edge-case sweep), 1 AES ON vs. 1 AES OFF calibration pair with user plugins disabled, graded by hidden tests + layer/sprawl/cost metrics + full-trace diagnosis |
| Human step (non-gating) | Waiting after Slice 9 | Brian reviews the 1-pair calibration trace report and chooses whether to fix surfaced AES gaps, dogfood on one personal Python repo (`dodaf`), or run pairs 2–3 before any team rollout |

## Boundaries and verification

- Work only in git worktrees of `agentic-engineering-system-canonical` and outside-git benchmark storage (`~/projects/data/aes-pybench/runs/`).
- Every public AES merge runs full `make check`, `gitleaks`, independent `publish-checker` (`Verdict: publish`), and merges through `ship`.
- Earlier multi-part plan history and the held JS/Phaser `aes-gamebench` protocol live in git history (`git show 1b0943741:docs/planning/next.goal.md`).
