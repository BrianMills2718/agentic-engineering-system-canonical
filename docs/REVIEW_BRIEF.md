---
description: Self-contained current-state review briefing for AES canonical (deliverable, design, verified evidence, and open limits)
status: current
---

# Review Brief: Agentic Engineering System (AES) Canonical

> Current-state, self-contained context briefing for external reviewers, cross-model constructive critique, and returning collaborators. Edit in place (one file per repository; `git log` holds history). Refresh Section 4 from real runs before sharing.

## 1. Deliverable & Domain Reviewer Bar

- **What this is:** One focused Python developer-governance and traceability toolkit (**Lockstep + OpenSpec + LikeC4 + `ship`**) plus a Copier starter template (`template/`) and one switchable add-on (`src/aes_addons/worktree_cleanup/`).
- **Intended audience / decision:** Brian (repository owner) and coding agents (Claude Code, Codex, Antigravity CLI) deciding whether AES canonical genuinely matches and enforces its own standards before rolling it out to other software repositories.
- **Domain practitioner bar:** Staff-level developer-tooling engineer + non-technical product owner who judges clarity directly from `docs/INDEX.md` and `docs/` without reading diffs.

## 2. Current Output & Core Claims

- **Front door & normative docs:** [docs/INDEX.md](INDEX.md) (auto-generated, grouped in plain English), [docs/GOAL.md](GOAL.md), [docs/architecture/arc42.md](architecture/arc42.md), [docs/architecture/model.c4](architecture/model.c4), [docs/decisions/DECISIONS.md](decisions/DECISIONS.md), and this brief.
- **1-behavior = 1-spec = 1-file structure across the entire codebase:** All 53 Python behavior modules across `src/lockstep/guard_domain/` (6), `src/lockstep/checks_domain/` (23), `src/lockstep/ship_domain/` (15), and `src/aes_addons/worktree_cleanup/` (9) map 1-to-1 to `openspec/specs/<behavior>/spec.md` with plain-English `Status:` docstrings projected into [docs/INDEX.md](INDEX.md), plus stdlib-only `src/lockstep/contracts.py` and zero-domain-import `src/lockstep/plumbing/`.
- **Canonical enforces its own standards at `block`:** All 15 automated commit checks (`project`/doc-facts, `instructions`, `trace`, `sources`, `arch`, `docmeta`, `docs`, `test-first`, `changed`, `suppressions`, `core-model`, `layout`, `prior-art`, `maintainability`, `seams`) run via `python -m lockstep.plumbing.verify` and `ship` natively on Windows and Linux without WSL (`mutation` is configured at `block` and runs separately via `lockstep check mutation`).

## 3. Methodology & System Design

- **3-part core loop:** Normative specs (`openspec/specs/`) → deduplicated downward `Requirement text (generated):` docstrings ↔ upward 1-to-1 `Status:` notes → committed `docs/INDEX.md` + `docs/generated/files.md` + `docs/generated/wiki/`. Live test pass/fail stays strictly in `lockstep status` and git-ignored `docs/generated/wiki/results.md`.
- **Single authority & no competing wiki:** Hand-maintained `wiki/` is forbidden in software repositories (`docs.repo_kind: software`), `docs/architecture/` holds only `arc42.md` and diagrams (`model.c4`), `docs/index.md` is retired to avoid Windows/macOS case collisions with `docs/INDEX.md`, and every relative Markdown link across `docs/`, `README.md`, and `AGENTS.md` is verified by `lockstep check docs`.
- **Committed configuration only:** Every check and guard feature is configured solely in committed `lockstep.yaml` (`block`, `warn`, or `off`) with zero environment-variable policy overrides.

## 4. Mechanically Verified Evidence & Audits

- **Automated verification (on PR `#1290` `66847c2a` and refreshed on this branch before shipping):**
  - `uv run --all-extras python -m lockstep.plumbing.verify` (native Windows): `891 passed, 109 skip_ok`, `mypy src/` 0 issues across 83 source files, `arch-check` 0 broken contracts, `seams` 0 findings, `maintainability` 0 findings (every module ≤500 prod lines), `check-trace` 0 findings.
  - `lockstep check docs` on canonical itself: verified 0 findings (`docs: block`) covering required `docs/` files, clean `docs/architecture/`, zero `wiki/` files, zero broken relative Markdown links, and 100% `Status:` coverage on all 53 governed behavior modules.
- **Live host hook check (Windows native):** `.agents/hooks.json` verified live via `cmd /c` (`PreToolUse` denies `docs/INDEX.md`; `SessionStart` injects `docs/INDEX.md` without duplicate spec dumps; `PostToolUse` `lockstep refresh` runs UTF-8 cleanly under `PYTHONUTF8=0`; `~8 ms` `PreToolUse` latency measured on PR `#1290` `66847c2a`).
- **Honest benchmark status:** Controlled synthetic benchmarks (`ledgerflow`, `v2-large`, `v3-stress`) have **not yet proved** outcome lift over plain coding; live dogfood evaluation (`Q71`) against pre-declared keep/cut thresholds (`0` true positives in `>= 20` firings or `> 30%` false-positive rate) remains open.

## 5. Known Limits & Open Questions for Review

- **Core line budget:** `src/lockstep/` is slightly above its 15,000-line report threshold (`total_mode: report`) after adding `check_docs.py`; single-file 500-line/80 KB caps and newly-unused checks remain `block`.
- **Consumer repo rollout deferred by design:** Other local repositories remain untouched on legacy `generated/` (and `checks.docs: off`) until Brian verifies canonical itself matches what he wants.

### Active Open Questions (Projected from `docs/planning/open-questions.json`)

<!-- lockstep facts: projection-open-questions -->

*Generated from [docs/planning/open-questions.json](planning/open-questions.json); edit the source, not this block.*

| id | status | owner | short |
| --- | --- | --- | --- |
| Q25 | open | agent | Fresh-user default session hook loading and sync parity |
| Q57 | open | agent | Project Meta local-only data |
| Q59 | open | agent | Next switchable add-on after worktree-cleanup |
| Q71 | open | agent | Live dogfood outcome evaluation (TP/FP labelling) |

<!-- /lockstep facts: projection-open-questions -->
