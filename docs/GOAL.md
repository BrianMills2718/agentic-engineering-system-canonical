---
description: AES canonical purpose, Lean AES v2 one-tool scope, and falsifiable thesis
doc_role: active_authority
status: current
---

# AES: purpose, scope and thesis

## Outcome & North Star

**North star:** autonomous, effective coding agents. Code, spec, and documentation alignment is a means to that outcome, not the goal itself.

Source: Brian, 2026-11-06 ("the real driver which is autonomous effective coding agents"), narrowed to one focused tool under Lean AES v2 (Brian, 2026-12-02; archived plan at git `786ab0cd6:docs/planning/next.goal.md`), with the current direction (core plus switchable add-ons, Brian 2026-12-08) in the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).

### Stakeholders & Quality Goals

Brian sets product direction; coding agents (Claude Code, Codex, Antigravity CLI) and repository owners consume Lockstep's checks, hooks, projections, and `ship` merge gates. The tool keeps accepted intent visible beside implementing code, keeps derived navigation current without manual maintenance, exposes drift deterministically, and keeps human administration and check latency low.

## Lean AES v2 Scope (One Tool)

This repository owns one focused developer governance and traceability toolkit: **Lockstep + OpenSpec + LikeC4 + `ship`** (`src/lockstep/`, `src/aes_addons/`, `template/`, `openspec/specs/`).

| Component | What it does | Where it lives |
| --- | --- | --- |
| **OpenSpec specs** | Authoritative behavior requirements and scenarios (`openspec/specs/`) plus pre-implementation proposals (`openspec/changes/`) | [docs/INDEX.md](INDEX.md) |
| **Lockstep checks & projections** | Links specs (`Implements:` + synced `Requirement text (generated):` docstrings), tests (`@pytest.mark.req`), LikeC4 → `import-linter` contracts, docs standards (`check-docs`), declared `projections:`, and auto-generated `docs/INDEX.md`, `docs/generated/wiki/`, and `docs/generated/files.md` | [check-layout](../openspec/specs/check-layout/spec.md), [check-docs](../openspec/specs/check-docs/spec.md) |
| **Edit hooks & `init`** | Narrow `PreToolUse` derived-target, governed-folder, and `document_homes:` guard, reactive `PostToolUse` `lockstep refresh`, `SessionStart` orientation, and pinned `lockstep init` / Copier starter template | [edit-guard](../openspec/specs/edit-guard/spec.md) |
| **`ship` merge gate** | Deterministic merge verification: `verify.py`, anti-sprawl (`max_prod_lines`, single-file cap, newly-unused code), deletion guards, `prior-art`, `publish-checker`, `criteria-list.json` delivery gate, UI-critic receipt gate, check-budget/regen/post-status, and default-`warn` `planning.intent_check` (zero LLM calls inside `ship`) | [ship-merge](../openspec/specs/ship-merge/spec.md) |

Capabilities moved outside this repository (machine-wide agent rules, workstation ops scripts, feedback timers, retired Company Planning validators, and cross-repo ecosystem discovery) stay owned by `code2-workspace` and `company-planning`; see [arc42.md](architecture/arc42.md#3-context-and-scope).

## How the Core Loop Works

The settled core design ([DECISIONS.md](decisions/DECISIONS.md)) is a **3-part loop** backed by a **1-behavior = 1-spec = 1-code-file = 1-test-file** structure (with shared typed `contracts.py`):

**Normative Specs (`openspec/specs/`) ↔ Code Docstrings (`Implements:` + `Status:`) ↔ Auto-Generated Routing Index (`docs/INDEX.md`)**

1. Define accepted behavior and scenarios in `openspec/specs/<behavior>/spec.md`, shared typed data models in `src/<pkg>/contracts.py`, and layer boundaries in `docs/architecture/model.c4`.
2. Implement the single behavior file `src/<pkg>/<behavior>.py` with `Implements:` pointers and a plain-English `Status:` line beside the code, plus proving tests marked `@pytest.mark.req`. `lockstep check project` and `PostToolUse` `lockstep refresh`:
   - sync **downward** concise accepted requirement statements (`Requirement text (generated):`, deduplicated once per requirement per file; opt out with `project: {docstring_text: false}`), and
   - project **upward** the 1-to-1 docstring `Status:` (flagging `(spec changed — review Status:)` on unarchived spec deltas), goal summary (`docs/GOAL.md`), active open questions (`docs/planning/open-questions.json`), coverage state, and links into **`docs/INDEX.md`**, `docs/generated/wiki/`, and `docs/generated/files.md`. Multi-file brownfield capabilities degrade gracefully without concatenating prose.
   - Live commit-bound test pass/fail never enters committed `docs/INDEX.md` or `.py` docstrings; it stays in `lockstep status` and optional git-ignored build output (`docs/generated/wiki/results.md`).
3. `PreToolUse` refuses direct hand-edits to `docs/INDEX.md`, `docs/generated/`, `<!-- lockstep facts: -->` blocks, and `Requirement text (generated):` blocks without blocking normal code edits mid-turn (`guard.mode: warn`, `guard.derived_targets: block` by default).
4. `pre-push` and `ship` verify traceability, import contracts, doc standards (`docs`), freshness, line budgets, `DECISIONS.md`/ADR sources, and proposal intent checks deterministically on the exact commit being merged.
5. **Never mix the two wiki concepts:** software repositories use auto-generated `docs/INDEX.md` + `docs/generated/files.md` (enforced by `docs.repo_kind: software`); `wiki/` is allowed only when a repository explicitly declares `docs: {repo_kind: research}`.

## Falsifiable Thesis & Disproof Thresholds

> Given equivalent requirements, models, and tasks, AES reduces human corrective intervention and requirement violations across successive coding sessions without materially increasing accepted delivery cost.

Passing linkage or structural checks proves mechanism correctness, not outcome lift. The system (or any individual check/guard) fails to justify its upkeep if:
- Agents still repeatedly violate accepted requirements present in code/docs or require comparable/higher human corrective minutes than ordinary agentic coding.
- Any individual check or guard produces `0` true positives across at least `20` firings over an active exposure window (`>= 7` days and `>= 10` substantive tasks), or exceeds a `30%` false-positive rate — in which case that check moves to `off` or `warn`, or is removed.

Source: Brian, 2026-11-06; [Decision 0013](decisions/0013-truth-lives-where-it-is-edited.md); honest benchmark status and thresholds in [arc42.md](architecture/arc42.md#11-risks-honest-benchmark-status-and-technical-debt) and [REVIEW_BRIEF.md](REVIEW_BRIEF.md).

## Out of Scope / Parked

- **Parked for later (zero rework when unparked):** standardizing `lockstep run-plan` hidden acceptance tests, consolidating `code2-workspace`/`agent-skills` harness code into `src/aes_addons/`, generated `griffe` contracts pages, and retrofitting legacy brownfield consumer repositories to 1-behavior-per-file.
- **Not hosted here today:** machine-wide agent rules, systemd feedback loops, and workstation ops scripts (owned by `code2-workspace` and `agent-skills`), the retired v0.1/v0.2 `.aes/` / `pcw` / `cog` engine (tag `v0.1.0`), and the retired Company Planning gates (PR `#1277`).
- **Shared documentation methodology:** stays owned by [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe).
- **Dated current-state observations:** live in [.project-brain/now.md](../.project-brain/now.md) and [REVIEW_BRIEF.md](REVIEW_BRIEF.md), not here.
