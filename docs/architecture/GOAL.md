---
description: AES canonical purpose, Lean AES v2 one-tool scope, and falsifiable thesis
doc_role: active_authority
status: current
---

# AES: purpose, scope and thesis

## Introduction and Goals

**North star (AES extension):** autonomous, effective coding agents. Code, spec, and documentation alignment is a means to that outcome, not the goal itself.

Source: Brian, 2026-11-06 (“the real driver which is autonomous effective coding agents”), narrowed to one focused tool under Lean AES v2 (Brian, 2026-12-02; the plan is kept at git `786ab0cd6:docs/planning/next.goal.md`). The current direction (a core plus switchable add-ons, Brian 2026-12-08) is the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).

### Stakeholders

Brian sets product direction; coding agents (Claude Code, Codex, Antigravity CLI) and repository owners consume Lockstep's checks, hooks, projections, and `ship` gates.

### Quality Goals

Keep accepted intent visible beside implementing code, keep derived navigation current without manual maintenance, expose drift deterministically, and keep human administration and check latency low.

## Requirements Overview

### Lean AES v2 Scope (One Tool)

This repository owns one focused developer governance and traceability toolkit: **Lockstep + OpenSpec + LikeC4 + `ship`** (`src/lockstep/`, `template/`, `openspec/specs/`).

| Component | Responsibility | Owning contract |
| --- | --- | --- |
| **OpenSpec specs** | Authoritative behavioral requirements and scenarios (`openspec/specs/`) plus pre-implementation proposals (`openspec/changes/`) | [Lockstep contract](LOCKSTEP.md) |
| **Lockstep checks & projections** | Link specs (`Implements:` + synced `Requirement text (generated):` docstrings), tests (`@pytest.mark.req`), LikeC4 → `import-linter` contracts, declared `projections:`, and navigational `wiki/index.md` / `generated/wiki/` / `generated/files.md` | [lockstep-checks](../../openspec/specs/lockstep-checks/spec.md) |
| **Edit hooks & `init`** | Narrow `PreToolUse` derived-target and `document_homes:` guard, reactive `PostToolUse` `lockstep refresh`, `SessionStart` orientation, and pinned `lockstep init` / Copier template | [lockstep-guard](../../openspec/specs/lockstep-guard/spec.md) |
| **`ship` merge gate** | Deterministic merge verification: `make check`, anti-sprawl (`max_prod_lines`, single-file cap, newly-unused code), deletion guards, `prior-art`, `publish-checker`, `criteria-list.json` delivery gate, UI-critic receipt gate, check-budget/regen/post-status, and default-`warn` `planning.intent_check` (zero LLM calls inside `ship`) | [ship](../../openspec/specs/ship/spec.md) |

Capabilities moved outside this repository (machine-wide agent rules, workstation ops scripts, feedback timers, optional Company Planning validators, and cross-repo ecosystem discovery) stay owned by `code2-workspace` and `company-planning`; see [SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md#owned-outside-this-repository).

## How the loop works

Consider a password-reset feature (illustrative example):

1. Write accepted behavior and scenarios in `openspec/specs/` and, when needed, layer rules in LikeC4 (`model.c4`).
2. Implement code with `Implements:` pointers and tests with `@pytest.mark.req`. `lockstep check project` and `PostToolUse` `lockstep refresh` sync concise accepted requirement text into implementing `.py` docstrings (`Requirement text (generated):`) and rebuild `generated/wiki/` and `generated/files.md` (opt out of docstring text with `project: {docstring_text: false}`).
3. `PreToolUse` refuses direct hand-edits to `generated/`, `<!-- lockstep facts: -->` blocks, and `Requirement text (generated):` blocks without blocking normal code edits or injecting prose mid-turn.
4. `pre-push` and `ship` verify traceability, import contracts, freshness, line budgets, and proposal intent checks deterministically before merging.

## Thesis (AES extension)

> Given equivalent requirements, models, and tasks, AES reduces human corrective intervention and requirement violations across successive coding sessions without materially increasing accepted delivery cost.

Passing linkage or structural checks proves mechanism correctness, not outcome lift. The thesis is falsifiable and evaluated against real dogfood catches, false positives, human administration minutes, and controlled comparisons rather than check pass rates alone.

Source: Brian's [2026-11-06 direction](https://github.com/BrianMills2718/lockstep/blob/14768712cf0c0fe97a347c28267291fa3c487349/wiki/goal.md#what-lockstep-is-in-brians-words-2026-11-06), [AES-CTX-004](SYSTEM_BOUNDARY.md#aes-ctx-004--truth-lives-where-it-is-edited), [Decision 0013](../decisions/0013-truth-lives-where-it-is-edited.md), and the 2026-12-07 empirical review in [wiki/audit.md](../../wiki/audit.md).

### Thesis disproof (AES extension)

The system (or any individual check/guard) fails to justify its upkeep if:

- Agents still repeatedly violate accepted requirements present in code/wiki or require comparable/higher human corrective minutes than ordinary agentic coding.
- A check or guard produces `0` true positives across at least `20` firings over an active exposure window (`>= 7` days and `>= 10` substantive tasks), or exceeds a `30%` false-positive rate — in which case that check moves to `off` or `warn`, or is removed.

## Where does truth live?

Accepted behavior lives in [openspec/specs/](../../openspec/specs/lockstep-checks/spec.md); per-repo configuration lives in `lockstep.yaml`. Code, tests, and revision-bound evidence own observed implementation status. `wiki/index.md` and `generated/` are navigational views only. See [DOCUMENTATION.md](DOCUMENTATION.md).

## Non-goals

- Today this repository does not host machine-wide agent rules, systemd feedback loops, or workstation ops scripts (owned by `code2-workspace` and `agent-skills`). This is current state, not a lasting boundary: the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md) moves harness code into AES as a core plus switchable add-ons (Brian, 2026-12-08).
- This repository does not resurrect the retired v0.1/v0.2 `.aes/` / `pcw` / `cog` engine (preserved at tag `v0.1.0`) or the retired Company Planning gates (removed 2026-12-11, PR `#1277`).
- Shared documentation methodology stays owned by [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe).
- Dated measurements live in [current state](../../.project-brain/now.md) and [audit](../../wiki/audit.md), not here.

## Lineage (AES extension)

This repository replaces `Inside-Success/agentic-engineering-system` (archived 2026-09-26, [Decision 0011](../decisions/0011-inside-success-aes-archived-canonical-is-aes.md)) and consolidated `BrianMills2718/lockstep` into `src/lockstep/`. The legacy v0.1/v0.2 `.aes/` engine retired from `main` to tag `v0.1.0` on 2026-12-05, and workstation ops / feedback scripts moved to `code2-workspace` on 2026-12-06.
