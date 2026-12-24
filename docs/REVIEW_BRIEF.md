---
description: Self-contained current-state review briefing for AES canonical (deliverable, design, verified evidence, and open limits)
status: current
---

# Review Brief: Agentic Engineering System (AES) Canonical

> Current-state, self-contained context briefing for external reviewers, cross-model constructive critique, and returning collaborators. Edit in place (one file per repository; `git log` holds history). Refresh Section 4 from real runs before sharing.

## 1. Deliverable & Domain Reviewer Bar

- **What this is:** One focused Python developer-governance and traceability toolkit (**Lockstep + OpenSpec + LikeC4 + `ship`**) plus a Copier starter template (`template/`) and one switchable add-on (`src/aes_addons/worktree_cleanup/`).
- **Intended audience / decision:** Brian (repository owner) and coding agents (Claude Code, Codex, Antigravity CLI) deciding whether AES canonical genuinely matches and enforces its own standards before rolling it out to other software repositories.
- **Domain practitioner bar:** Staff-level developer-tooling engineer + mostly non-technical product owner who judges clarity directly from `docs/INDEX.md` and `docs/` in rendered Markdown preview without reading diffs.

## 2. Current Output & Core Claims

- **Front door & normative docs:** [docs/INDEX.md](INDEX.md) (auto-generated, plain-English, source-labeled), [docs/GOAL.md](GOAL.md), [docs/architecture/arc42.md](architecture/arc42.md) (with auto-projected Mermaid component diagram from [model.c4](architecture/model.c4)), single uniform [docs/decisions/DECISIONS.md](decisions/DECISIONS.md), and this brief.
- **1-behavior = 1-spec = 1-file structure across the entire codebase:** Every Python behavior module across `src/lockstep/checks_domain/`, `src/lockstep/guard_domain/`, `src/lockstep/ship_domain/`, and `src/aes_addons/worktree_cleanup/`, plus the Copier `starter-template`, maps 1-to-1 to `openspec/specs/<behavior>/spec.md` with plain-English `Status:` docstrings and live computed counts in [docs/INDEX.md](INDEX.md), alongside stdlib-only `src/lockstep/contracts.py` and zero-domain-import `src/lockstep/plumbing/`.
- **Canonical enforces its own standards at `block`:** All 15 fast automated commit checks (`project`/doc-facts, `instructions`, `trace`, `sources`, `arch`, `docmeta`, `docs`, `test-first`, `changed`, `suppressions`, `core-model`, `layout`, `prior-art`, `maintainability`, `seams`) run via `python -m lockstep.plumbing.verify` and `ship` natively on Windows and Linux without WSL (optional `mutation` testing is the 16th check and runs separately via `lockstep check mutation`).

## 3. Methodology & System Design

- **3-part core loop:** Normative specs (`openspec/specs/`) → deduplicated downward `Requirement text (generated):` docstrings ↔ upward 1-to-1 `Status:` notes → committed `docs/INDEX.md` + `docs/generated/files.md` + `docs/generated/wiki/`. Live test pass/fail stays strictly in `lockstep status` and git-ignored `docs/generated/wiki/results.md`.
- **Single authority & clean `docs/`:** Hand-maintained `wiki/` is forbidden in software repositories (`docs.repo_kind: software`), `docs/architecture/` holds only `arc42.md` and diagrams (`model.c4`, auto-projected as Mermaid into `arc42.md` §5), `docs/decisions/` holds only `DECISIONS.md` (unless explicitly opted in via `docs.decisions_allow_extra`), `docs/index.md` is retired to avoid Windows/macOS case collisions with `docs/INDEX.md`, every relative Markdown link across `docs/`, `README.md`, and `AGENTS.md` is verified, and `docs.require_status_review: true` requires either updating `Status:` or recording `Status-unchanged: <file> — <reason>` whenever governed code changes.
- **Committed configuration only:** Every check and guard feature is configured solely in committed `lockstep.yaml` (`block`, `warn`, or `off`) with zero environment-variable policy overrides.

## 4. Mechanically Verified Evidence & Audits

- **Automated verification (native Windows, 2026-12-23):**
  - `uv run --all-extras python -m lockstep.plumbing.verify`: `893 passed, 109 skipped` (every skip carries an explicit reason such as Linux-only or optional-tool tests; unreasoned skips fail), `mypy src/` 0 issues, `arch-check` 0 broken contracts on the strict acyclic package DAG and current `arc42.md` Mermaid diagram, `seams` 0 findings, `maintainability` 0 new findings, `check-trace` 0 findings.
  - `lockstep check docs` on canonical itself (`checks.docs: block`, `docs.require_status_review: true`): 0 findings covering required `docs/` files, clean `docs/architecture/` and `docs/decisions/`, zero `wiki/` files, zero broken relative Markdown links, 100% `Status:` coverage, and per-file `Status:` review on governed code changes.
- **Live host hook check (Windows native):** `.agents/hooks.json` verified live via `cmd /c`: before-edit guard (`PreToolUse`) denies hand-edits to `docs/INDEX.md` (`~8 ms` latency), session-start hook (`SessionStart`) injects `docs/INDEX.md` without duplicate spec dumps, and after-edit refresh (`PostToolUse` `lockstep refresh`) runs cleanly with UTF-8 even under Windows default encoding (`PYTHONUTF8=0`).
- **Honest benchmark status:** Controlled synthetic coding-agent benchmarks (`ledgerflow`, `v2-large`, `v3-stress`) have **not yet proved** outcome lift over plain coding; live dogfood evaluation against pre-declared keep/cut thresholds (`0` real catches in `>= 20` firings or `> 30%` false-alarm rate) remains open.

## 5. Known Limits & Open Questions for Review

- **Core line budget:** Core `src/lockstep/` currently exceeds its `15,000`-line report ceiling (run `uv run lockstep check maintainability` for the exact current count; tracked under `maintainability.total_mode: report`), while single-file 500-line/80 KB caps and newly-unused code checks remain `block`.
- **Consumer repo rollout deferred by design:** Other local repositories remain untouched on legacy `generated/` (and `checks.docs: off`) until Brian verifies canonical itself matches what he wants.

### Active Open Questions (Projected from `docs/planning/open-questions.json`)

<!-- lockstep facts: projection-open-questions -->

*Generated from [docs/planning/open-questions.json](planning/open-questions.json); edit the source, not this block.*

| id | status | owner | short |
| --- | --- | --- | --- |
| Q25 | open | agent | Fresh-user default session hook loading and sync parity |
| Q59 | open | agent | Next switchable add-on after worktree-cleanup |
| Q71 | open | agent | Live dogfood outcome evaluation (real catches vs. false alarms) |

<!-- /lockstep facts: projection-open-questions -->
