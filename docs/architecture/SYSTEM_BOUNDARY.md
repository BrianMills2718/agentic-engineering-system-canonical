---
description: Active AES canonical architecture clauses and external ownership boundaries under Lean AES v2
status: current
---

# Canonical AES system boundary

Status: active clauses enforced by Lean AES v2 (`Lockstep + OpenSpec + LikeC4 + ship`). For product purpose read [GOAL.md](GOAL.md), [Lockstep](LOCKSTEP.md), and [DOCUMENTATION.md](DOCUMENTATION.md).

Historical umbrella clauses (`AES-PLAN-*`, `AES-ECON-*`, `AES-DOGFOOD-*`, `AES-LEARN-*`, `ECOSYSTEM.md`, and `FEEDBACK_AND_POLICY.md`) were retired from `main` on 2026-12-07 when this repository's documentation was reconciled to the Lean AES v2 one-tool boundary; their complete text stays in git history (`git show 9a1b7b9b5:docs/architecture/SYSTEM_BOUNDARY.md`, `ECOSYSTEM.md`, and `FEEDBACK_AND_POLICY.md`) and tag `v0.1.0`.

## Owned outside this repository

- **Machine-wide agent rules, workstation ops, and feedback timers (`code2-workspace`):** Shared instructions (`agents/core.md`), rule sources (`agents/rule-sources.md`), `learning_loop` scripts (`scripts/learning_loop/`), ecosystem discovery scripts, and `lane_sweep` moved to `BrianMills2718/code2-workspace` in Trim Slice 2 (2026-12-06).
- **Retired planning packages (`company-planning`):** Full multi-file planning derivation (`src/aes_addons/company_planning/` and `ship`'s Company Planning gates) was retired from this repository on 2026-12-11 (PR `#1277`); `planning.gate` stays only as a default-`off` compatibility knob in `lockstep check changed`. Of the former planning gates, only `prior-art` and `planning.intent_check` (default `warn`) remain alongside `ship`'s full gate set in [ship/spec.md](../../openspec/specs/ship/spec.md).
- **Project-agnostic documentation methodology (`wiki_methodology`):** Adopted by pinned revision (`BrianMills2718/wiki_methodology@0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe`) rather than duplicated here.

## AES-SYS-002 — Integration without authority collapse

AES may compose external tools (OpenSpec, LikeC4, `import-linter`, `lefthook`, Zensical), but integration does not transfer their native authority. Each mutable fact has one owning authority or is a derived projection.

## AES-SYS-004 — Incumbent preservation

Existing implementations and tools remain authoritative for capabilities they already own until an explicit evidence-backed disposition replaces or retires them.

## AES-SYS-006 — Parts and consumers

Lockstep (`src/lockstep/` in this repository) is the active tool shipped by AES canonical: it links OpenSpec specs, code (`Implements:` pointers with synced `Requirement text (generated):` docstrings), tests (`@pytest.mark.req`), LikeC4 layer contracts, declared `projections:`, navigational `generated/wiki/` + `generated/files.md`, narrow edit hooks, and `ship`.

Project Brains and coding agents (Claude Code, Codex, Antigravity CLI) are consumers of Lockstep; they are not parts inside Lockstep.

Source: Brian, 2026-11-06 ("lockstep is meant to be part of aes canonical"; "the project brains are not even part of lockstep"); narrowed under Lean AES v2 (Brian, 2026-12-02).

## AES-CAP-001 — Capability-first residual implementation

Before hand-authoring reusable behavior, check existing tools and providers first and record reuse, configure, compose, or residual local implementation in the proposal's `## Prior art` section.

## AES-CAP-002 — External-first provider sourcing

Prefer stable off-the-shelf tools and mature open-source packages over custom local machinery. Apparent novelty increases the obligation to search existing options before writing custom code.

## AES-CAP-003 — Established modular design, not a parallel platform

Apply ordinary modular engineering rather than building a parallel platform or framework. Keep reusable behavior behind clean module seams and product policy in configuration (`lockstep.yaml`) and thin adapters; avoid speculative plugin systems or premature generalization. See [Decision 0009](../decisions/0009-modular-product-design-without-parallel-aca-platform.md).

## AES-CAP-004 — Native publication and product acceptance

Reusable implementations stay with their natural package owner and publish through normal package/git dependency pins rather than a central monolith. Protect consumers through immutable version pins (`@<sha-or-tag>`) and explicit retirement errors for removed active features.

## AES-CAP-005 — Delivery before speculative mechanism research

Routine product work does not require bespoke benchmark frameworks or standalone research machinery. New governance mechanisms bear the burden of proof and require measured evidence rather than assumed lift.

## AES-POL-002 — Ignorance cannot render green

Controls preserve explicit states (`pass`, `fail`, `off`, `warn`, `skipped`, `error`, `stale`). Missing tools, missing observations, or silent hook exits never count as success.

## AES-POL-003 — Recovery on block

Every blocking control prints a concrete runnable recovery command or names the explicit human escalation boundary.

## AES-POL-004 — Controls prove they can fail

Controls are verified with negative controls (failing inputs that must be caught) rather than passing cases alone.

## AES-CTX-001 — Auto-generated routing front door vs. optional research wiki

Software repositories use auto-generated `generated/INDEX.md` (linking `docs/GOAL.md`, active `docs/planning/open-questions.json`, capabilities/behaviors with 1-to-1 docstring `Status:` and coverage state, `docs/decisions/DECISIONS.md`, `generated/files.md`, and `generated/wiki/index.md`) as the single routing front door without duplicating normative prose or committing live test pass/fail. `wiki/` is optional and reserved for Karpathy/OKF knowledge-synthesis repositories (`SessionStart` prefers `generated/INDEX.md`, then `wiki/index.md`, then `generated/wiki/index.md`).

## AES-CTX-002 — Source-local context after realization

Concise accepted requirement statements from `openspec/specs/` are projected downward into implementing Python docstrings (`Requirement text (generated):`, deduplicated once per requirement per file, opt-outable via `project.docstring_text: false`) so agents see constraints beside the code they edit. Projected blocks never become authority over `openspec/specs/`.

## AES-CTX-004 — Truth lives where it is edited

A fact about one artifact is authored inside that artifact (`description` front matter, module docstring, or 1-to-1 behavior `Status:` note) and projected outward into generated catalogs (`generated/INDEX.md`, `generated/files.md`, `generated/wiki/`, `<!-- lockstep facts: -->`). A rule governing many artifacts is authored once in `openspec/specs/` and projected downward into implementing docstrings (AES-CTX-002). Live commit-bound test pass/fail stays in `lockstep status` and never enters committed generated files or docstrings. See [Decision 0013](../decisions/0013-truth-lives-where-it-is-edited.md) and [DECISIONS.md](../decisions/DECISIONS.md).

## AES-EVID-001 — Append-only observations, current projections

Operational observations (`hook-*.jsonl`, `projection-*.jsonl`, `planning-verdicts/*.jsonl`) remain append-only outside versioned current-state docs; current views derive from revision-bound evidence rather than timeless status prose.

## Environment-variable overrides (current exceptions)

Repository policy settings (`guard.mode`, `ship.regenerate`, `ship.accept_rerun`, `ship.check_override`, and check modes) live in committed `lockstep.yaml` and do not accept environment-variable overrides. Operational machine/runtime plumbing explicitly allows environment overrides where specified: `$PROJECT_GRAPH`, `$AES_CONFIG`, `$LOCKSTEP_REPO_MAP`, `$LOCKSTEP_REPO_ROOT`, `$LOCKSTEP_LOG_DIR`, `$GH_CONFIG_DIR`, `$SHIP_GH`, and `ship` slot/memory/worker variables (`SHIP_*`, `PYTEST_XDIST_AUTO_NUM_WORKERS`).

## Add-on governance tier

Switchable add-ons under `src/aes_addons/<name>/` (starting with `worktree-cleanup`) carry their own 2,500-line maintainability budget (`maintainability.addons`) outside the 15,000-line `src/lockstep/` core budget and may read optional machine-level user settings (`~/.config/aes/config.yaml` / `$AES_CONFIG`, falling back to built-in defaults when absent). Add-on code is exempt from core `lockstep.yaml` `governed:`/`layout:` rows while still governed by its OpenSpec spec and tests.
