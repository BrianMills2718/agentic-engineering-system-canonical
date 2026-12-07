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
| **`ship`** local check + merge + public `publish-checker` privacy gate | **Legacy `.aes/`/`pcw`/`cog` engine and workstation ops scripts** (retired from `main` in Trim Slices 2–3: ops scripts moved to `code2-workspace`, legacy engine preserved at tag `v0.1.0`) |

## Canonical example

A fresh Copier copy (`uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>`) creates a lean `lockstep.yaml` (`generated_wiki: true`, `file_index: true`, `document_homes:`, no `layout:` rows required, `planning.gate`/`one_page_plans` off by default, and `planning.intent_check: warn`).

- Editing a `.py`, test, `openspec/specs/`, or non-generated `.md` file triggers `PostToolUse` `lockstep refresh` to update `generated/wiki/` and `generated/files.md` (plus any declared `projections:` blocks) automatically.
- Hand-editing inside `generated/` or `<!-- lockstep facts: -->` is refused by `PreToolUse` `lockstep-hook` naming the owning source file; normal `.py` edits and new files are never blocked mid-turn unless a repo explicitly opts into `layout:` + `guard.mode: block`.
- `make check` and `ship` enforce OpenSpec `trace`, `sources`, `project --check`, LikeC4 `arch` (`lint-imports` + `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, inline `## Prior art` (when adding a requirement), and `publish-checker` (public repos).

## Active roadmap and validation

| Slice | Status | What it delivers |
| --- | --- | --- |
| PRs #1137–#1142 | Done (2026-12-02) | Operational fixes, pointer-only docstrings (−6,766 lines), navigational wiki + file-local index + shrunk AES `lockstep.yaml` (−3,771 lines), retired 143 clutter files (`md=99/100`, `exception=0`, −23,587 lines), inline `## Prior art` in `proposal.md` |
| PR #1143 (PR 7) | Done (2026-12-02) | Decoupled `generated_wiki` and `file_index` from `layout:`, extended `PostToolUse` `lockstep refresh` to wiki + file index, narrowed layout-free `PreToolUse` derived-target guard, wired `PostToolUse` into `template/` |
| PR #1145 (PR 8) | Done (2026-12-02) | Defaulted `planning.gate` and `one_page_plans` to `off`, simplified `template/lockstep.yaml.jinja` (layout-free), updated this goal doc, verified cold Copier end-to-end test on `origin/main` |
| Slice 9 — Standalone 4-session Python benchmark | Done (calibration pair 1, 2026-12-02) | Completed 1 ON vs. 1 OFF 4-session `ledgerflow` pair (`13/13` hidden tests and `0` layer violations on both arms; `on-cal1` `make check` exit 0, 78 `PostToolUse` runs / 25 auto-rewrites / 0 errors; surfaced template/hook regressions fixed in audit repair PR) |
| PRs #1146–#1147 | Done (2026-12-02) | Fixed audit regressions (`document_homes:` in layout-free mode, `guard.mode: off`, `.lockstep/` gitignore, sha256 `outputs`), tightened inline `## Prior art` check, fast-path skipped read-only `Bash` in `PostToolUse`, added `arch-gen` hint |
| Validation Slice 1 — `dodaf` dogfood | Done (2026-12-02, `dodaf` PR #597) | Adopted layout-free `lockstep.yaml` (`generated_wiki: true`, `file_index: true`, `document_homes:`, `PreToolUse`/`PostToolUse` hooks) and 1 traced OpenSpec capability (`pack-loading`); verified live hook/refresh trace and `make check` exit 0 in 5.1s |
| Validation Slice 2 — `v2-large` 4-session Python benchmark | Done (calibration pair 1, 2026-12-02) | Seeded 66-file 6-layer `opsledger` repo with 5 cross-cutting invariants and zero prompt leakage in Sessions 2–4; 1 ON (`225c56f82`) vs. 1 OFF pair completed outside git (`0` layer violations on both arms; raw hidden tests `4/5` ON vs. `5/5` OFF due to hidden-test substring check `"delegate"` rejecting ON's valid `"delegation_grant"` audit action; overhead cut to `+32%` cost `$2.55` vs. `$1.93`, `+46%` time `965s` vs. `660s`, `+17%` turns `56` vs. `48`; ON `make check` exit 0 with `128` unit tests, `6/6` contracts, `7/7` specs, `52` hook logs, `18` auto-rewrites with `0` errors) |
| Validation Slice 3 — AES `.md` trim | Done (2026-12-02 PR #1149; `40/40` on 2026-12-03 PRs #1157–#1159) | Trimmed counted `.md` from 99 to 69, then consolidated 36 OpenSpec capabilities into 7 cohesive specs (`lockstep-checks`, `lockstep-guard`, `ship`, `lane-sweep`, `project-graph`, `machine-ops`, `learning-loop`) to reach `40/40` with zero `.md-file-cap.yaml` exception (`244/244` requirements and `568/568` scenarios preserved) |
| Validation Slice 4 — `osint-workbench` dogfood + `v3-stress` (Haiku 5.5) | Done (2026-12-03) | Upgraded `osint-workbench` (PRs #8–#9) alongside `dodaf` (PRs #597, #605, #612) to lean AES v2; ran `v2-large` Haiku 5.5 (`$0.59` ON vs `$0.25` OFF) and `v3-stress` (118–155 files, 5 sessions, Haiku 5.5): `+4.5%` cost (`$0.2244` vs `$0.2147`), `-11.4%` turns (`101` vs `114`), `0` AST violations, `0` dirty files, `make check` exit `0`, `38.5%` read-only refresh skip rate; both arms kept all 5 invariants, confirming real dogfood telemetry beats further synthetic benchmarks |
| Audit & alignment slices (PRs #1222, #1224–#1230 + `/audit` fixes) | Done (2026-12-06 to 2026-12-07) | Completed all 6 approved recommendations (`Q64`–`Q70`, `Q72` resolved): reclaimed >2,100 prod lines (`6A`), restored downward `Requirement text (generated):` docstring syncing and retired `PreToolUse` `context_handover` (`2B`), unified `wiki/index.md` front door + pre-code contract indexing + 1-page `GOAL.md` + standard 6+9 `document_homes:` + `research/` promotion wall + `lockstep init` (`1A`/`3A`/`4A`), added opt-in `planning.intent_check` in `ship` (`5A`), and completed three waves of independent cold-start hardening plus `/audit` remediation (`34/40` `.md`, `3` specs / `162` requirements / `442` scenarios, `13,232 / 15,000` prod lines). |

## Boundaries and verification

- Work only in git worktrees of `agentic-engineering-system-canonical` and outside-git benchmark storage (`~/projects/data/aes-pybench/runs/`).
- Every public AES merge runs full `make check`, `gitleaks`, independent `publish-checker` (`Verdict: publish`), and merges through `ship`.
- Earlier multi-part plan history and the held JS/Phaser `aes-gamebench` protocol live in git history (`git show 1b0943741:docs/planning/next.goal.md`).
