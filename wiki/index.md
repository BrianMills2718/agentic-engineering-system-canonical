---
type: Index
title: AES canonical wiki
description: Progressive-disclosure entry point for AES canonical — active Lockstep tool, architecture, audit of inconsistencies/concerns/recommendations, open questions, adopted methodology, and legacy files
status: current
last_checked: 2026-12-21
---

# Agentic Engineering System (AES)

This is the navigational build wiki for people and agents working on `agentic-engineering-system-canonical`.
Every section gives a 1–2 sentence summary and links directly to the owning source.

## Start here: routing index, audit, decisions, and open questions

- **[Auto-generated routing index](../generated/INDEX.md)** — Single generated front door surfacing goal, active open questions, capabilities/behaviors with coverage and 1-to-1 upward docstring `Status:`, and pre-code contracts (`lockstep check project` writes it; never edit it).
- **[Living decisions & ruled-out options](../docs/decisions/DECISIONS.md)** — Settled choices (including the 2026-12-21 core design) and explicit Ruled Out table, alongside legacy numbered ADRs below.
- **[Repository audit (inconsistencies, concerns, recommendations)](audit.md)** — Current-state map, concerns, prioritized recommendations, and open-question links.
- **[Open questions ledger](open-questions.md)** — Active-only open questions (`Q25`, `Q57`, `Q59`, `Q71`), projected automatically from [docs/planning/open-questions.json](../docs/planning/open-questions.json) (closed items live in git history).
- **[Current state snapshot](../.project-brain/now.md)** — Measured counts and recent landed PRs.

## What AES is now

AES helps autonomous coding agents deliver software that stays true to its intent.
Under Lean AES v2 (2026-12-02; plan kept at git `786ab0cd6:docs/planning/next.goal.md`; current direction: [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md)), this repository was narrowed to one focused tool — **Lockstep + OpenSpec + LikeC4 + `ship`** — after Trim Slices 2–3 moved machine-wide agent rules, workstation ops scripts, and `learning_loop` to `code2-workspace` and retired the legacy v0.2 `.aes/` / `agentic_engineering_system` / `pcw` / `cog` engine behind tag `v0.1.0`.
How that narrow tool reconciles with the broader planning, concern-root, and 3-way sync architecture is tracked explicitly in [audit.md](audit.md#2-inconsistencies).

## What is in this repository

### 1. Live core (`Lockstep + OpenSpec + LikeC4 + ship`)

| Area | Summary | Owning source |
| --- | --- | --- |
| **Lockstep guide & mechanisms** | CLI (`lockstep`, `lockstep-hook`, `ship`), 15 commit checks, 4 `PreToolUse` guard features, `PostToolUse` `lockstep refresh` (with docstring sync), `SessionStart` (`wiki/index.md` front door), LikeC4 → `.importlinter`, default-`warn` `planning.intent_check`, and `run-plan`. | [Lockstep wiki](lockstep.md), [component contract](../docs/architecture/LOCKSTEP.md), [src/lockstep/](../src/lockstep/__init__.py) |
| **Required behavior (1-behavior OpenSpec specs)** | OpenSpec specifications organized 1-to-1 per behavior across commit/projection checks (`checks_domain/`), edit guard/init/template (`guard_domain/`), merge/plan-run gates (`ship_domain/`), and the worktree-cleanup add-on (`worktree-cleanup`). | [Generated routing index](../generated/INDEX.md), [Generated capability wiki](../generated/wiki/index.md), [check-layout](../openspec/specs/check-layout/spec.md), [edit-guard](../openspec/specs/edit-guard/spec.md), [ship-merge](../openspec/specs/ship-merge/spec.md), [worktree-cleanup](../openspec/specs/worktree-cleanup/spec.md) |
| **Copier starter template** | Generates new Python repositories with `lockstep.yaml`, Claude/Codex/Antigravity hooks, LikeC4 `model.c4`, arc42, `docs/GOAL.md`, and `openspec/specs/core/spec.md`. | [copier.yml](../copier.yml), [template/lockstep.yaml.jinja](../template/lockstep.yaml.jinja), [template/AGENTS.md.jinja](../template/AGENTS.md.jinja) |
| **Install, CLI & operations** | How to install Lockstep, scaffold a new repo with Copier, run `lockstep run-plan` / `ship`, and declare `projections:` fact blocks. | [README](../README.md), [Makefile](../Makefile), [pyproject.toml](../pyproject.toml) |
| **Complete file catalog** | Every Git-tracked file in this repository with its one-line summary, generated from file-local metadata and `layout:` rows. | [generated/files.md](../generated/files.md) |

### 2. Architecture, system model, and active decisions

| Question | Read next | Owning source |
| --- | --- | --- |
| What is AES for, and what is its architectural bet? | [Goal and thesis](../docs/architecture/GOAL.md) | [Goal and thesis](../docs/architecture/GOAL.md) |
| What is the current AES direction and roadmap? | [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md) | aes-config `docs/plans/aes-direction.md` |
| How does the Lean AES v2 governance loop work end to end? | [Lockstep contract](../docs/architecture/LOCKSTEP.md) | [LOCKSTEP.md](../docs/architecture/LOCKSTEP.md) and the [ship-merge spec](../openspec/specs/ship-merge/spec.md) |
| Which documents are normative, research, plans, evidence, generated output, or wiki? | [Document roles](../docs/architecture/DOCUMENTATION.md) | [Authority and lifecycle](../docs/architecture/DOCUMENTATION.md#which-source-owns-what) |
| What are the active architecture clauses, external owners, and package diagram? | [System boundary](../docs/architecture/SYSTEM_BOUNDARY.md) | [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md), [arc42 map](../docs/architecture/arc42.md), [lockstep.c4](../docs/architecture/lockstep.c4) |
| What is the curated authority reading order? | [Documentation index](../docs/index.md) | [docs/index.md](../docs/index.md) |

### 3. Retired legacy history (preserved in git / tag `v0.1.0`)

All retired v0.2, PLAN-001, and pre-split umbrella files (`docs/greenfield/GETTING_STARTED.md`, `docs/architecture/greenfield-v0.2/*.yaml`, `.agentic/relationships.yaml`, `docs/failure-modes.md`, `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4`, `docs/architecture/pane/{aes_parts,aes_loop}.txt`, `docs/architecture/ECOSYSTEM.md`, and `docs/architecture/FEEDBACK_AND_POLICY.md`) have been removed from `main` and remain preserved in git history (`9a1b7b9b5` and tag `v0.1.0`).

## Adopted methodology and owning external sources

External ownership boundaries live in [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md#owned-outside-this-repository) and document roles in [DOCUMENTATION.md](../docs/architecture/DOCUMENTATION.md):

- **Documentation methodology:** `BrianMills2718/wiki_methodology@0cddc6b1d` (pinned in [.agentic/repo.yaml](../.agentic/repo.yaml): [concern roots](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/REPOSITORY_CONCERN_ROOTS.md), [coding docs architecture](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md), [ecosystem architecture](https://github.com/BrianMills2718/wiki_methodology/blob/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe/docs/architecture/AGENTIC_ECOSYSTEM_ARCHITECTURE.md)).
- **Workspace rules & ops (`BrianMills2718/code2-workspace`):** [agents/core.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/core.md), [rule-sources.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/rule-sources.md), [model.c4](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/architecture/model.c4), [0006-planning-and-linkage.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/decisions/0006-planning-and-linkage.md).
- **Archived predecessors:** `BrianMills2718/company-planning` ([bounded-design](https://github.com/BrianMills2718/company-planning/blob/497405299c68de0da8c3ac92e4c265d4d6c3403e/plugins/company-planning/skills/bounded-design/SKILL.md), retired from AES 2026-12-11) and `BrianMills2718/project-meta` ([policy/registry.yaml](https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/policy/registry.yaml)).

## Active decision records

Historical v0.1–v0.2 records 0001–0007 and retired docs remain in git history (`git show 225c56f82:<path>`); records 0010 (v0.2 engine accepted), 0012 (capability catalogue at plan adoption) and 0014 (AES-owned ecosystem discovery, moved to `code2-workspace` 2026-12-06) were retired 2026-12-10 (`git show 786ab0cd6:<path>`). Code2-workspace decision 0009 ([0009-aes-and-lockstep-fate.md](https://github.com/BrianMills2718/code2-workspace/blob/b8b523d7ec59f54248dac2d7a780441b787d6921/docs/decisions/0009-aes-and-lockstep-fate.md#L27-L28)) records the separate workspace-level Lockstep fate.

- [0008](../docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md): provider-independent verification with transitive subjects (2026-09-18).
- [0009](../docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md): modular product design without a parallel ACA platform (2026-09-22; AES-CAP-003 to 005 stand).
- [0011](../docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md): this repository is AES; the Inside Success repository is archived (2026-09-26).
- [0013](../docs/decisions/0013-truth-lives-where-it-is-edited.md): truth lives where it is edited (2026-10-10).
- [0015](../docs/decisions/0015-off-the-shelf-documentation-stack.md): off-the-shelf documentation stack for the portable template (2026-11-20).
