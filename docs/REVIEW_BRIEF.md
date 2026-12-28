---
description: Self-contained current-state review briefing for AES canonical (deliverable, design, verified evidence, and open limits)
status: current
---

# Review Brief: Agentic Engineering System (AES) Canonical

> Current-state, self-contained context briefing for external reviewers, cross-model constructive critique, and returning collaborators. Edit in place (one file per repository; `git log` holds history). Refresh Section 4 from real runs before sharing.

## 1. Deliverable & Domain Reviewer Bar

- **What this is:** One focused Python developer-governance and traceability toolkit (**Lockstep + OpenSpec + LikeC4 + `ship`**) plus a Copier starter template (`template/`) and six switchable add-ons (`src/aes_addons/worktree_cleanup/`, `src/aes_addons/plan_fidelity/`, `src/aes_addons/full_checks/`, `src/aes_addons/seams/`, `src/aes_addons/feedback_triage/`, and `src/aes_addons/semantic_spectrum/`).
- **Intended audience / decision:** Brian (repository owner) and coding agents (Claude Code, Codex, Antigravity CLI) deciding whether AES canonical genuinely matches and enforces its own standards before rolling it out to other software repositories.
- **Domain practitioner bar:** Staff-level developer-tooling engineer + mostly non-technical product owner who judges clarity directly from `docs/INDEX.md` and `docs/` in rendered Markdown preview without reading diffs.

## 2. Current Output & Core Claims

- **Front door & normative docs:** [docs/INDEX.md](INDEX.md) (auto-generated, plain-English, source-labeled, with a live **Projection Flow Map** showing every active `source → target` link), [docs/GOAL.md](GOAL.md), [docs/architecture/arc42.md](architecture/arc42.md) (with auto-projected Mermaid component diagram from [model.c4](architecture/model.c4)), single uniform [docs/decisions/DECISIONS.md](decisions/DECISIONS.md), and this brief.
- **1-behavior = 1-spec = 1-file structure across the entire codebase:** Every Python behavior module across `src/lockstep/checks_domain/`, `src/lockstep/guard_domain/`, `src/lockstep/ship_domain/`, and `src/aes_addons/{worktree_cleanup,plan_fidelity,full_checks,seams,feedback_triage,semantic_spectrum}/`, plus the Copier `starter-template`, maps 1-to-1 to `openspec/specs/<behavior>/spec.md` with plain-English `Status:` docstrings and live computed counts in [docs/INDEX.md](INDEX.md), alongside stdlib-only `src/lockstep/contracts.py` and zero-domain-import `src/lockstep/plumbing/` (surfaced in `docs/INDEX.md`'s `## Shared Plumbing` table and protected by `maintainability.banned_imports` with `allow: []`).
- **Configurable `profile: lean | full` with blocking size cap:** `profile: lean` (default for canonical, `lockstep init`, and `template/`) runs the core single-source-of-truth projection, docs/link, architecture, layout, and `maintainability` checks (plus `contract-lock` in `pre-push`) with zero proposal/archive paperwork, while stricter checks (`trace`, `seams`, `changed`, `sources`, `test-first`, etc.), opt-in once-per-session `guard.file_brief`, and optional add-ons (`addons.plan-fidelity` including offline `plan-contract`, `lockstep feedback`, `addons.semantic-spectrum`, and `addons.plan-review`) stay one line away in `lockstep.yaml` (or via `profile: full`). Native `.githooks/` git hooks replace required `lefthook`, and `lockstep doctor` / `lockstep upgrade` diagnose and refresh consumer repos in one command. Canonical enforces `maintainability.total_mode: block` at `13,750` executable core lines (down from `16,587` before the 2026-12-26 structural refactor) so future additions force pruning rather than silent bloat.

## 3. Methodology & System Design

- **3-part core loop:** Normative specs (`openspec/specs/`) ↔ code docstrings (`Implements:` + upward 1-to-1 `Status:`, with optional downward `Requirement text (generated):` controlled by `project.docstring_text`, default `false` under `profile: lean`) → committed `docs/INDEX.md` (with live **Projection Flow Map**) + `docs/generated/files.md`. Redundant per-capability wiki pages (`docs/generated/wiki/*.md`) were retired in favor of direct links in `docs/INDEX.md`. Live test pass/fail stays strictly in `lockstep status` and git-ignored `docs/generated/wiki/results.md`.
- **Single authority & clean `docs/`:** Hand-maintained `wiki/` is forbidden in software repositories (`docs.repo_kind: software`), `docs/architecture/` holds only `arc42.md` and diagrams (`model.c4`, auto-projected as Mermaid into `arc42.md` §5), `docs/decisions/` holds only `DECISIONS.md` (unless explicitly opted in via `docs.decisions_allow_extra`), `docs/index.md` is retired to avoid Windows/macOS case collisions with `docs/INDEX.md`, every relative Markdown link across `docs/`, `README.md`, and `AGENTS.md` is verified, and `docs.require_status_review: true` requires either updating `Status:` or recording `Status-unchanged: <file> — <reason>` whenever governed code changes.
- **Committed configuration only:** Every check and guard feature is configured solely in committed `lockstep.yaml` (`block`, `warn`, or `off`) with zero environment-variable policy overrides.

## 4. Mechanically Verified Evidence & Audits

- **Automated verification (native Windows, 2026-12-28):**
  - `uv run --all-extras python -m lockstep.plumbing.verify` + `lockstep doctor`: `mypy src/` 0 issues across 94 source files, `arch-check` 0 broken contracts across all nested CLI/domain behavior modules in `model.c4`/`.importlinter` and 4 zoomed `arc42.md` Mermaid views, `seams` 0 findings, `maintainability` 0 new findings under blocking `13,750`-line core cap (`13,742` core lines, `banned_imports` `allow: []` across core domains and five add-ons; all six add-on folders under the `2,500`-line per-add-on cap), `planning check` (`spectrum` + `plan-review` + `guard.spec_first`) 0 blocking findings (23 terms), `check-trace` 0 findings, `lockstep doctor` `5/5` (`warn=0 fail=0`), and full pytest suite passing via `ship`.
  - `lockstep check docs` on canonical itself (`checks.docs: block`): 0 findings covering required `docs/` files, clean `docs/architecture/` and `docs/decisions/`, zero `wiki/` files, zero broken relative Markdown links, and 100% `Status:` coverage.
- **Live host hook check (Windows native):** `.agents/hooks.json` verified live: before-edit guard (`PreToolUse`) denies hand-edits to `docs/INDEX.md`, session-start hook (`SessionStart`) injects `docs/INDEX.md` capped at `session_start.max_index_bytes` (`8000` default; `>75%` token reduction on canonical), and after-edit refresh (`PostToolUse` `lockstep refresh`) uses git worktree stamping (`~36ms` warm vs `~1.2s` cold) with explicit UTF-8 IO.
- **Honest benchmark status:** Controlled synthetic coding-agent benchmarks (`ledgerflow`, `v2-large`, `v3-stress`) have **not yet proved** outcome lift over plain coding; live dogfood evaluation against pre-declared keep/cut thresholds (`0` real catches in `>= 20` firings or `> 30%` false-alarm rate) remains open.

## 5. Known Limits & Open Questions for Review

- **Core line budget (now blocking):** After the 2026-12-26 structural refactor and 2026-12-27/28 additions (`repo_doctor`, `plan_contract`, `file_brief`, `feedback_triage`, `semantic_spectrum`, `plan_review`, `plan_workflow`), core production code sits under a blocking `13,750`-line ceiling (`13,742` core lines, down from `16,587`) enforced at `maintainability.total_mode: block`.
- **Consumer repo rollout status:** Brownfield dogfooding is active on `linguistic-core` (native `.githooks/`, `docs/INDEX.md` Code Map, grouped `files.md`, `plan-fidelity: warn`, and `ship` verified end to end) and `thesis`; broader rollout across remaining local repositories remains paused until live dogfood telemetry proves sustained catch value.

### Active Open Questions (Projected from `docs/planning/open-questions.json`)

<!-- lockstep facts: projection-open-questions -->

*Generated from [docs/planning/open-questions.json](planning/open-questions.json); edit the source, not this block.*

| id | status | owner | short |
| --- | --- | --- | --- |
| Q25 | open | agent | Fresh-user default session hook loading and sync parity |
| Q59 | closed | agent | Next switchable add-on after worktree-cleanup |
| Q71 | open | agent | Live dogfood outcome evaluation (real catches vs. false alarms) |

<!-- /lockstep facts: projection-open-questions -->
