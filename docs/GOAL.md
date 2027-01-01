---
description: AES canonical purpose, one-tool scope, core loop, and falsifiable thesis
status: current
---

# AES: purpose, scope and thesis

## Outcome & North Star

**North star:** autonomous, effective coding agents. Code, spec, and documentation alignment is a means to that outcome, not the goal itself.

Source: Brian, 2026-11-06 ("the real driver which is autonomous effective coding agents"), narrowed to one focused tool (Brian, 2026-12-02), with the current direction (core tool plus optional add-ons, Brian 2026-12-08) in the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).

### Stakeholders & Quality Goals

Brian sets product direction; coding agents (Claude Code, Codex, Antigravity CLI) and repository owners consume Lockstep's checks, hooks, projections, and `ship` merge gates. The tool keeps accepted intent visible beside implementing code, keeps derived navigation current without manual maintenance, exposes drift deterministically, and keeps human administration and check latency low.

## Scope (One Focused Tool)

This repository owns one focused developer governance and traceability toolkit: **Lockstep + OpenSpec + LikeC4 + `ship`** (`src/lockstep/`, `src/aes_addons/`, `template/`, `openspec/specs/`).

| Component | What it does | Where it lives |
| --- | --- | --- |
| **OpenSpec specs** | Authoritative behavior requirements and scenarios plus pre-implementation proposals | `openspec/specs/` (indexed in [docs/INDEX.md](INDEX.md)) |
| **Lockstep checks & projections** | Links specs (`Implements:` + optional downward `Requirement text (generated):` docstrings), tests (`@pytest.mark.req`), LikeC4 → `import-linter` contracts, docs standards (`check-docs`), declared `projections:`, and auto-generated `docs/INDEX.md` (with live Projection Flow Map) and `docs/generated/files.md` | [check-layout](../openspec/specs/check-layout/spec.md), [check-docs](../openspec/specs/check-docs/spec.md) |
| **Edit hooks & `init`** | Narrow before-edit guards (protecting generated files, governed folders, and `document_homes:`), automatic after-edit refresh (`lockstep refresh`), session-start orientation, and pinned `lockstep init` / Copier starter template | [edit-guard](../openspec/specs/edit-guard/spec.md) |
| **`ship` merge gate** | Runs all automated checks, enforces file and repo size limits and locked-test guards, verifies public-repo privacy and UI/delivery review receipts, refreshes stale generated docs, and merges cleanly via GitHub PR (zero LLM calls inside `ship`) | [ship-merge](../openspec/specs/ship-merge/spec.md) |

Capabilities moved outside this repository (machine-wide agent rules, workstation ops scripts, background feedback timers, and cross-repo ecosystem discovery) stay owned by `code2-workspace` (and retired Company Planning gates were removed in December 2026); see [arc42.md](architecture/arc42.md#3-context-and-scope).

## How the Core Loop Works

The settled core design ([DECISIONS.md](decisions/DECISIONS.md)) is a **3-part loop** backed by a **1-behavior = 1-spec = 1-code-file = 1-test-file** structure (with shared typed `contracts.py`):

**Normative Specs (`openspec/specs/`) ↔ Code Docstrings (`Implements:` + `Status:`) ↔ Auto-Generated Routing Index (`docs/INDEX.md`)**

1. For new user-facing behavior or major strategy, confirm a worked example and its consequences in dialogue. Reuse settled answers and keep routine work autonomous. Define accepted behavior and scenarios in `openspec/specs/<behavior>/spec.md`, shared typed data models in `src/<pkg>/contracts.py`, and package import boundaries in `docs/architecture/model.c4`.
2. Implement the single behavior file `src/<pkg>/<behavior>.py` with `Implements:` pointers and a plain-English `Status:` line beside the code, plus proving tests marked `@pytest.mark.req`. `lockstep check project` and the after-edit `lockstep refresh` hook:
   - optionally sync **downward** concise accepted requirement statements (`Requirement text (generated):`, once per requirement per file; controlled by `project.docstring_text`, default `false` under `profile: lean` and `true` under `profile: full`), and
   - project **upward** the 1-to-1 docstring `Status:` (flagging `(spec changed — review Status:)` on unarchived spec deltas), goal summary (`docs/GOAL.md`), active open questions (`docs/planning/open-questions.json`), coverage state, configured check modes, and a live **Projection Flow Map** into **`docs/INDEX.md`**, plus tracked-file summaries into `docs/generated/files.md`. Existing multi-file capabilities degrade gracefully without concatenating prose.
   - Live commit-bound test pass/fail never enters committed `docs/INDEX.md` or `.py` docstrings; it stays in `lockstep status` and optional git-ignored build output (`docs/generated/wiki/results.md`).
3. Before-edit hooks (`PreToolUse`) refuse direct hand-edits to `docs/INDEX.md`, `docs/generated/`, `<!-- lockstep facts: -->` blocks, and `Requirement text (generated):` blocks without blocking normal code edits mid-turn (`guard.mode: warn`, `guard.derived_targets: block` by default).
4. `pre-push` verifies fast configured checks (`lockstep pre-push`) and projection freshness (`lockstep check project --check`), while `ship` runs scoped verification (`python -m lockstep.plumbing.verify`: `docs`, `arch`, `trace`, `maintainability`, `seams`, `mypy`, `pytest`) plus privacy and deletion guards deterministically on the exact commit being merged.
5. **Never mix the two wiki concepts:** software repositories use auto-generated `docs/INDEX.md` + `docs/generated/files.md` (enforced by `docs.repo_kind: software`); `wiki/` is allowed only when a repository explicitly declares `docs: {repo_kind: research}`.

## Falsifiable Thesis & Disproof Thresholds

> Given equivalent requirements, models, and tasks, AES reduces human corrective intervention and requirement violations across successive coding sessions without materially increasing accepted delivery cost.

Passing linkage or structural checks proves mechanism correctness, not outcome lift. The system (or any individual check/guard) fails to justify its upkeep if:
- Agents still repeatedly violate accepted requirements present in code/docs or require comparable/higher human corrective minutes than ordinary agentic coding.
- Review a control for simplification, warning mode or retirement after at least 7 observed days and 10 independently reviewed tasks for that rule, when it catches no real defect across at least 20 reviewed tasks or its false-alarm rate exceeds 30%. Count a task once. Retries measure effort. Keep unidentified, disputed and incomplete cases visible outside the rate. A recommendation never changes enforcement by itself.

Source: Brian, 2026-11-06; [Truth lives where it is edited](decisions/DECISIONS.md#2026-10-10--truth-lives-where-it-is-edited); honest benchmark status and thresholds in [arc42.md](architecture/arc42.md#11-risks-honest-benchmark-status-and-technical-debt) and [REVIEW_BRIEF.md](REVIEW_BRIEF.md).

## Out of Scope / Parked

- **Parked for later (zero rework when unparked):** moving shared agent-harness add-ons into `src/aes_addons/`, auto-generated API contract pages, and retrofitting existing multi-file consumer repositories to 1-behavior-per-file.
- **Not hosted here today:** machine-wide agent rules, background workstation timers, and workstation ops scripts (owned by `code2-workspace` and `agent-skills`), the retired 2026 prototype engine (preserved at git tag `v0.1.0`), and the retired Company Planning gates (removed December 2026).
- **Shared documentation methodology:** stays owned by [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe).
- **Dated current-state observations:** live in [.project-brain/now.md](../.project-brain/now.md) and [REVIEW_BRIEF.md](REVIEW_BRIEF.md), not here.
