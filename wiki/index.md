---
type: Index
title: AES canonical wiki
description: Progressive-disclosure entry point for AES canonical — active Lockstep tool, architecture, audit of inconsistencies/concerns/recommendations, open questions, adopted methodology, and legacy files
status: current
last_checked: 2026-12-06
---

# Agentic Engineering System (AES)

This is the navigational build wiki for people and agents working on `agentic-engineering-system-canonical`.
Every section gives a 1–2 sentence summary and links directly to the owning source.

## Start here: audit, inconsistencies, concerns, recommendations, and open questions

- **[Repository audit (inconsistencies, concerns, recommendations)](audit.md)** — Complete current-state map of everything in this repository, all 9 architectural and code/doc inconsistencies, 6 key risks/concerns, 7 prioritized recommendations, and grouped open questions.
- **[Open questions ledger](open-questions.md)** — Full projected table of every open and resolved question (`Q1`–`Q71`), generated automatically from [docs/planning/open-questions.json](../docs/planning/open-questions.json).
- **[Current state snapshot](../.project-brain/now.md)** — Measured counts (`35/40` Markdown files, `63` production Python files / `14,580` counted prod lines across `src/lockstep/` + `scripts/`, `3` OpenSpec specs / `172` requirements / `466` scenarios, `17` active + `235` on-hold GitHub issues) and recent landed PRs.

## What AES is now

AES helps autonomous coding agents deliver software that stays true to its intent.
Under Lean AES v2 ([docs/planning/next.goal.md](../docs/planning/next.goal.md), 2026-12-02), this repository was narrowed to one focused tool — **Lockstep + OpenSpec + LikeC4 + `ship`** — after Trim Slices 2–3 moved machine-wide agent rules, workstation ops scripts, and `learning_loop` to `code2-workspace` and retired the legacy v0.2 `.aes/` / `agentic_engineering_system` / `pcw` / `cog` engine behind tag `v0.1.0`.
How that narrow tool reconciles with the broader planning, concern-root, and 3-way sync architecture is tracked explicitly in [audit.md](audit.md#2-inconsistencies).

## What is in this repository

### 1. Live core (`Lockstep + OpenSpec + LikeC4 + ship`)

| Area | Summary | Owning source |
| --- | --- | --- |
| **Lockstep guide & mechanisms** | CLI (`lockstep`, `lockstep-hook`, `ship`), 15 commit checks, 5 `PreToolUse` guard features, `PostToolUse` `lockstep refresh`, `SessionStart`, LikeC4 → `.importlinter`, and `run-plan`. | [Lockstep wiki](lockstep.md), [component contract](../docs/architecture/LOCKSTEP.md), [src/lockstep/](../src/lockstep/__init__.py) |
| **Required behavior (3 OpenSpec specs)** | 172 requirements and 466 scenarios covering commit/projection checks (`lockstep-checks`), edit guard/init/template (`lockstep-guard`), and merge/plan-run gates (`ship`). | [Generated capability wiki](../generated/wiki/index.md), [lockstep-checks](../openspec/specs/lockstep-checks/spec.md), [lockstep-guard](../openspec/specs/lockstep-guard/spec.md), [ship](../openspec/specs/ship/spec.md) |
| **Copier starter template** | Generates new Python repositories with `lockstep.yaml`, Claude/Codex/Antigravity hooks, LikeC4 `model.c4`, arc42, `docs/GOAL.md`, and `openspec/specs/core/spec.md`. | [copier.yml](../copier.yml), [template/lockstep.yaml.jinja](../template/lockstep.yaml.jinja), [template/AGENTS.md.jinja](../template/AGENTS.md.jinja) |
| **Install, CLI & operations** | How to install Lockstep, scaffold a new repo with Copier, run `lockstep run-plan` / `ship`, and declare `projections:` fact blocks. | [README](../README.md), [Makefile](../Makefile), [pyproject.toml](../pyproject.toml) |
| **Complete file catalog** | Every Git-tracked file in this repository with its one-line summary, generated from file-local metadata and `layout:` rows. | [generated/files.md](../generated/files.md) |

### 2. Architecture, system model, and active decisions

| Question | Read next | Owning source |
| --- | --- | --- |
| What is AES for, and what is its architectural bet? | [Goal and thesis](../docs/architecture/GOAL.md) | [Goal and thesis](../docs/architecture/GOAL.md) |
| What is the Lean AES v2 scope and roadmap? | [Lean AES v2 goal](../docs/planning/next.goal.md) | [docs/planning/next.goal.md](../docs/planning/next.goal.md) |
| How does the Lean AES v2 governance loop work end to end? | [System model (ODD)](../docs/model/ODD.md) | [ODD.md](../docs/model/ODD.md) and checked [trace.yaml](../docs/model/trace.yaml) |
| Which documents are normative, research, plans, evidence, generated output, or wiki? | [Document roles](../docs/architecture/DOCUMENTATION.md) | [Authority and lifecycle](../docs/architecture/DOCUMENTATION.md#which-source-owns-what) |
| What are the detailed normative architecture clauses and package diagram? | [System boundary](../docs/architecture/SYSTEM_BOUNDARY.md) | [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md), [arc42 map](../docs/architecture/arc42.md), [lockstep.c4](../docs/architecture/lockstep.c4) |
| How should corrections become verified improvements, and where do agent rules live? | [Feedback and policy](../docs/architecture/FEEDBACK_AND_POLICY.md) | [FEEDBACK_AND_POLICY.md](../docs/architecture/FEEDBACK_AND_POLICY.md) (runtime `learning_loop` and rules live in `code2-workspace`) |
| How do projects discover existing capabilities, and what survived predecessor reviews? | [Ecosystem and legacy review](../docs/architecture/ECOSYSTEM.md) | [Decision 0014](../docs/decisions/0014-ecosystem-consolidation-and-legacy-review.md), [0014-capability-aliases.yaml](../docs/decisions/0014-capability-aliases.yaml) |
| What is the curated authority reading order? | [Documentation index](../docs/index.md) | [docs/index.md](../docs/index.md) |

### 3. Legacy and unreconciled files still tracked on `main`

These files remain in the working tree from earlier AES eras (see [audit.md](audit.md#b-concrete-code-config-and-documentation-bugs-found-on-main) and `Q69` for retirement recommendations); **do not read them as current runtime instructions**:

- [docs/greenfield/GETTING_STARTED.md](../docs/greenfield/GETTING_STARTED.md) — 457-line tutorial for the retired v0.2 `aes` CLI (code removed in Trim Slice 3, preserved at tag `v0.1.0`).
- `docs/architecture/greenfield-v0.2/*.yaml` (8 YAML files, 3,598 lines) — v0.2 `.aes/` specification YAML whose Markdown companions were retired at `225c56f82` and whose Python engine retired at tag `v0.1.0`.
- [.agentic/relationships.yaml](../.agentic/relationships.yaml) — Sept 2026 `PLAN-001` relationship list referencing deleted `src/agentic_engineering_system/repository_context/*` paths.
- [docs/rules/legacy-dispositions.yaml](../docs/rules/legacy-dispositions.yaml) — 263 provisional hash-only dispositions over archived `project-meta/policy/registry.yaml` (all `activation: none`; `Q35`).
- [docs/failure-modes.md](../docs/failure-modes.md) — 22-family failure taxonomy retained for `learning_loop` (whose scripts moved to `code2-workspace` in Trim Slice 2).
- [docs/architecture/aes.c4](../docs/architecture/aes.c4) and [pane/aes_parts.txt](../docs/architecture/pane/aes_parts.txt) / [pane/aes_loop.txt](../docs/architecture/pane/aes_loop.txt) — 6-part umbrella diagram predating Lean AES v2's repo split.

## Adopted methodology and owning external sources

Pinned external authorities that govern or feed AES:

- **Adopted project-agnostic methodology (`BrianMills2718/wiki_methodology@0cddc6b1d`, pinned in [.agentic/repo.yaml](../.agentic/repo.yaml)):**
  - [REPOSITORY_CONCERN_ROOTS.md](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/REPOSITORY_CONCERN_ROOTS.md) — 6 universal roots (`.agentic/`, `wiki/`, `docs/`, `tests/`, `generated/`, `scripts/`) and 9 predeclared concern modules (`research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`).
  - [AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md) — Pre-code target topology, downward normative projections into source docstrings, upward revision-bound characterizations, and progressive-disclosure `wiki/index.md`.
  - [AGENTIC_ECOSYSTEM_ARCHITECTURE.md](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/AGENTIC_ECOSYSTEM_ARCHITECTURE.md) — Multi-repo capability, contract, and authority boundaries.
- **Workspace rules, ops scripts & `learning_loop` (`BrianMills2718/code2-workspace`):**
  - [agents/core.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/core.md) — Shared agent rules covering authority, workflow, evidence, safety, documentation, and session reporting.
  - [agents/rule-sources.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/rule-sources.md) — Dated stakeholder statements and incidents supporting shared rules, keyed by Policy id.
  - [docs/architecture/model.c4](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/architecture/model.c4) — Workspace harness implementation map.
  - [docs/decisions/0006-planning-and-linkage.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/decisions/0006-planning-and-linkage.md) — Accepted planning/linkage decision and amendments.
- **Planning method (`BrianMills2718/company-planning`):**
  - [bounded-design/SKILL.md](https://github.com/BrianMills2718/company-planning/blob/497405299c68de0da8c3ac92e4c265d4d6c3403e/plugins/company-planning/skills/bounded-design/SKILL.md) — Planning method for deriving bounded outcomes through requirements, failure modes, capabilities, contracts, fixtures, and thin vertical slices.
- **Archived predecessor (`BrianMills2718/project-meta`, `isArchived: true`):**
  - [policy/registry.yaml](https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/policy/registry.yaml) — Original 263-entry policy source (`Q35`).
  - [docs/ops/POLICY_SYSTEM.md](https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/docs/ops/POLICY_SYSTEM.md) — Historical policy-system map.

## Active decision records

Historical v0.1–v0.2 records 0001–0007 and retired docs remain in git history (`git show 225c56f82:<path>`). Code2-workspace decision 0009 ([0009-aes-and-lockstep-fate.md](https://github.com/BrianMills2718/code2-workspace/blob/b8b523d7ec59f54248dac2d7a780441b787d6921/docs/decisions/0009-aes-and-lockstep-fate.md#L27-L28)) records the separate workspace-level Lockstep fate.

- [0008](../docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md): provider-independent verification with transitive subjects (2026-09-18; referenced by `docs/model/trace.yaml`).
- [0009](../docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md): modular product design without a parallel ACA platform (2026-09-22; AES-CAP-003 to 005 stand; referenced by `docs/model/trace.yaml`).
- [0010](../docs/decisions/0010-greenfield-v0.2-accepted.md): AES v0.2 greenfield MVP accepted as realized (2026-09-25; historical — its `.aes/` engine retired from `main` to tag `v0.1.0`).
- [0011](../docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md): this repository is AES; the Inside Success repository is archived (2026-09-26).
- [0012](../docs/decisions/0012-capability-reuse-enforced-at-plan-adoption.md): capability reuse checked against one catalogue (2026-10-08; superseded/reconciled by Decision 0014 / `Q36`).
- [0013](../docs/decisions/0013-truth-lives-where-it-is-edited.md): truth lives where it is edited (2026-10-10).
- [0014](../docs/decisions/0014-ecosystem-consolidation-and-legacy-review.md): AES-owned ecosystem consolidation and source-backed predecessor review (2026-11-13).
- [0015](../docs/decisions/0015-off-the-shelf-documentation-stack.md): off-the-shelf documentation stack for the portable template (2026-11-20).
