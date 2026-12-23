---
description: AES canonical architecture in standard arc42 sections, consolidating system boundary, Lockstep mechanism, document authority, and honest risks
status: current
---

# AES Canonical Architecture (arc42)

Sections follow [arc42](https://arc42.org). This is the single normative architecture document for `agentic-engineering-system-canonical`, paired with the enforceable component diagram [model.c4](model.c4). Earlier pre-arc42 files (`SYSTEM_BOUNDARY.md`, `LOCKSTEP.md`, `DOCUMENTATION.md`) were consolidated here on 2026-12-23 (`git log` preserves their full history).

## 1. Introduction and Goals

**North star:** autonomous, effective coding agents; code, spec, and documentation alignment serves that outcome. Full scope, 3-part core loop, and falsifiable thesis live in [docs/GOAL.md](../GOAL.md). The broader direction (core plus switchable add-ons) lives in the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).

## 2. Constraints

Off-the-shelf tools first, fast deterministic checks, and ordinary modular engineering:

- **AES-CAP-001 (Capability-first residual implementation):** Before hand-authoring reusable behavior, check existing tools and providers first and record reuse, configure, compose, or residual local implementation in the proposal's `## Prior art` section.
- **AES-CAP-002 (External-first provider sourcing):** Prefer stable off-the-shelf tools and mature open-source packages over custom local machinery.
- **AES-CAP-003 (Established modular design, not a parallel platform):** Apply ordinary modular engineering (`contracts.py`, clean package seams, `lockstep.yaml` policy configuration) rather than building a parallel framework or speculative plugin system. See [Decision 0009](../decisions/0009-modular-product-design-without-parallel-aca-platform.md).
- **AES-CAP-004 (Native publication and product acceptance):** Publish through normal package/git dependency pins (`@<sha-or-tag>`) with explicit retirement errors for removed active features.
- **AES-CAP-005 (Delivery before speculative mechanism research):** New governance mechanisms bear the burden of proof and require measured evidence rather than assumed lift.
- **Native cross-platform execution:** `lockstep`, `lockstep-hook`, `ship`, and `python -m lockstep.plumbing.verify` run natively on Windows and Linux without WSL or GNU `make`, with explicit UTF-8 file IO across `src/`.

## 3. Context and Scope

This repository owns one focused toolkit (**Lockstep + OpenSpec + LikeC4 + `ship`**) plus switchable add-ons under `src/aes_addons/` (currently `worktree-cleanup`). Project Brains and coding agents (Claude Code, Codex, Antigravity CLI) are consumers of Lockstep, not parts inside it (**AES-SYS-006**; Source: Brian, 2026-11-06 & 2026-12-02).

### Owned Outside This Repository

- **Machine-wide agent rules, workstation ops, and feedback timers (`code2-workspace`):** Shared instructions, rule sources, `learning_loop` scripts, ecosystem discovery, and `lane_sweep` moved to `BrianMills2718/code2-workspace` (2026-12-06, Trim Slice 2).
- **Retired planning packages (`company-planning`):** Multi-file planning derivation (`src/aes_addons/company_planning/` and `ship`'s Company Planning gates) retired on 2026-12-11 (PR `#1277`); `planning.gate` stays only as a default-`off` compatibility knob in `lockstep check changed`. Only `prior-art` and default-`warn` `planning.intent_check` remain alongside `ship`'s merge gates ([ship-merge](../../openspec/specs/ship-merge/spec.md)).
- **Legacy v0.1/v0.2 engine:** `.aes/` / `pcw` / `cog` / `agentic_engineering_system` retired from `main` to tag `v0.1.0` (2026-12-05).
- **Project-agnostic documentation methodology (`wiki_methodology`):** Adopted at pinned revision `BrianMills2718/wiki_methodology@0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe`.

### Integration Without Authority Collapse

- **AES-SYS-002:** AES composes external tools (OpenSpec, LikeC4, `import-linter`, `lefthook`, Zensical) without collapsing their native authority. Each mutable fact has one owning authority or is a derived projection.
- **AES-SYS-004 (Incumbent preservation):** Existing tools remain authoritative for capabilities they already own until an explicit evidence-backed disposition replaces or retires them.

## 4. Solution Strategy

> "<!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->Its opinionated approach starts with planned structure: name the behavioral units, the files that hold them, their public typed seams, the requirements they implement and the tests or other checks that establish success. Then implement inside those boundaries.<!-- /lockstep quote -->"
>
> *Verified quote from [check-layout spec](../../openspec/specs/check-layout/spec.md).*

The linked chain is: **requirement (`openspec/specs/`) → scenario (`@pytest.mark.req`) → single behavior module (`Implements:` + `Status:`) → architecture layer (`model.c4`) → routing front door (`docs/INDEX.md`)**.

### What Moves Down and What Moves Up

- **Downward into source-local context (AES-CTX-002):** "<!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->In the layout route, OpenSpec owns behavior and
`lockstep.yaml` owns file purpose, requirement links, test paths and optional
exports.<!-- /lockstep quote -->" *(verified quote from [check-layout spec](../../openspec/specs/check-layout/spec.md))* Canonical itself governs its 4 behavior folders directly by 1-behavior OpenSpec convention (zero hand-maintained `layout:` rows). [project_docstrings.py](../../src/lockstep/checks_domain/project_docstrings.py) and `PostToolUse` `lockstep refresh` project deduplicated concise `Requirement text (generated):` blocks directly beneath `Implements:` lines (once per requirement per file; opt out via `project: {docstring_text: false}`). Projected blocks never become authority over `openspec/specs/`.
- **Upward into derived navigation (AES-CTX-001, AES-CTX-004):** [routing_index.py](../../src/lockstep/checks_domain/routing_index.py) renders committed `docs/INDEX.md` with the goal summary, top links to prior normative docs (`GOAL.md`, `arc42.md`, `model.c4`, `DECISIONS.md`, `REVIEW_BRIEF.md`), active open questions, behaviors grouped by feature folder with plain-English `What it does` summaries (from spec `## Purpose`) and 1-to-1 authored code `Status:` lines (flagging `(spec changed — review Status:)` on unarchived deltas). [project_wiki.py](../../src/lockstep/checks_domain/project_wiki.py) renders `docs/generated/wiki/*.md` and `docs/generated/files.md`. Committed generated files never carry commit hashes or live test pass/fail verdicts.
- **Revision-bound test proof:** [status_report.py](../../src/lockstep/checks_domain/status_report.py) (`lockstep status`) recomputes links and reads `.code2check/junit.xml` only when `.code2check/run.json` matches the current commit/tree cleanly. Agent-written `Status:` is orientation only, never proof.
- **No upward normative editing from docstrings:** Retired at tag `v0.1.0`; OpenSpec specs remain the single normative write surface (`Q31`, deferred).

## 5. Building Block View

Enforceable package boundaries live in [model.c4](model.c4). Running `uv run lockstep check arch gen` turns `model.c4` into `.importlinter` (and refreshes the visual diagram below), and `lockstep check arch check` blocks commits that violate any layer boundary:

<!-- lockstep arch-diagram -->

*Generated from [model.c4](model.c4) by `lockstep check arch gen`; edit `model.c4`, not this block.*

```mermaid
flowchart TD
    ls_checks["Checks domain (lockstep.checks_domain)"]
    ls_cli["Lockstep CLI & shims"]
    ls_contracts["Contracts (lockstep.contracts)"]
    ls_guard["Guard domain (lockstep.guard_domain)"]
    ls_plumbing["Plumbing (lockstep.plumbing)"]
    ls_ship["Ship domain (lockstep.ship_domain)"]
    ls_checks -->|"imports"| ls_contracts
    ls_checks -->|"layout check uses symbol_gate for declared ex..."| ls_guard
    ls_checks -->|"imports"| ls_plumbing
    ls_checks -->|"maintainability check uses ship_sprawl budgets"| ls_ship
    ls_cli -->|"imports"| ls_checks
    ls_cli -->|"imports"| ls_contracts
    ls_cli -->|"imports"| ls_guard
    ls_cli -->|"imports"| ls_plumbing
    ls_cli -->|"imports"| ls_ship
    ls_guard -->|"edit_guard and init_repo call check_layout, c..."| ls_checks
    ls_guard -->|"imports"| ls_contracts
    ls_guard -->|"imports"| ls_plumbing
    ls_guard -->|"init_repo computes default max_prod_lines via..."| ls_ship
    ls_plumbing -->|"imports shared contracts and constants"| ls_contracts
    ls_ship -->|"intent_gate, ship_sprawl, and ship_regen call..."| ls_checks
    ls_ship -->|"imports"| ls_contracts
    ls_ship -->|"imports"| ls_plumbing
```

<!-- /lockstep arch-diagram -->

| Layer / Package | Role | Key boundary |
| --- | --- | --- |
| `src/lockstep/contracts.py` | Shared data contracts, constants, and pure text validators | Stdlib-only; zero internal imports; explicit `__all__` checked by `seams` |
| `src/lockstep/plumbing/` | Shared IO, config, OpenSpec, layout, git, AST, and cross-platform adapters | May import `contracts`; zero `*_domain` imports |
| `src/lockstep/checks_domain/` | 23 1-behavior commit checks, projections, routing index, and status reporting | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` |
| `src/lockstep/guard_domain/` | 6 1-behavior `PreToolUse` guard, shell parser, symbol gate, session-start, `init`, and telemetry modules | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` |
| `src/lockstep/ship_domain/` | 15 1-behavior merge runner, gates, sprawl/budget checks, regen, and `run-plan` modules | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` |
| `src/aes_addons/worktree_cleanup/` | 9 1-behavior worktree-cleanup add-on modules | Separate 2,500-line maintainability budget; governed 1-to-1 by convention |

Every Git-tracked file is summarized automatically in [docs/generated/files.md](../generated/files.md).

### Source-Owned Fact Projection (Live Self-Dogfooding)

The block below is projected statically from `src/lockstep/checks_domain/project_facts.py` by `lockstep check project` and verified read-only by `make check-doc-facts` and `lefthook`:

<!-- lockstep facts: projection-component-assessment -->

*Generated from [src/lockstep/checks_domain/project_facts.py](../../src/lockstep/checks_domain/project_facts.py); edit the source, not this block.*

| Field | Value |
| --- | --- |
| description | Project declared source-local facts into Markdown; never execute source or repository code. |

<!-- /lockstep facts: projection-component-assessment -->

## 6. Runtime View

1. **Session start (`SessionStart`):** `.agents/hooks.json`, `.claude/settings.json`, and `.codex/hooks.json` invoke `lockstep session-start`, delivering `docs/INDEX.md` (with case-exact checks on Windows/macOS and fallbacks for legacy repos), red `criteria-list.json` rows, and local-only stale-checkout warnings.
2. **During editing (`PreToolUse` / `PostToolUse`):** `lockstep-hook` blocks direct edits to `docs/INDEX.md`, `docs/generated/`, `<!-- lockstep facts: -->` blocks, `Requirement text (generated):` blocks, misplaced docs outside `document_homes:`, and unplanned governed files (`fixed:`). After each edit, `lockstep refresh` updates affected docstrings, fact blocks, `docs/INDEX.md`, `docs/generated/wiki/`, and `docs/generated/files.md`.
3. **Before push & merge (`pre-push` / `ship`):** `ship` regenerates stale generated text if safe (`ship_regen`), checks privacy and intent receipts, runs `python -m lockstep.plumbing.verify` (all 15 automated commit checks, `mypy`, and `pytest`; `mutation` runs separately via `lockstep check mutation`), checks sprawl and deletion guards, posts the commit status, and merges via GitHub PR.

## 7. Deployment View

Lockstep installs as a standard Python package from this repository (`pyproject.toml`, Python 3.11+) via `uv` or pinned `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@<sha-or-tag>`. Verification is provider-independent ([Decision 0008](../decisions/0008-provider-independent-verification-with-transitive-subjects.md)): local execution is first-class and hosted CI is optional.

## 8. Crosscutting Concepts

### Source Ownership & Document Roles (AES-CTX-004, Decision 0013)

| Document Kind | Owning Home | Rule |
| --- | --- | --- |
| Purpose & thesis | `docs/GOAL.md` | One-page forward-intent contract; edit in place |
| Architecture & diagram | `docs/architecture/arc42.md` + `docs/architecture/model.c4` | Only `arc42.md` and diagram files (`*.c4`/`*.mmd`/`*.puml`) unless explicitly listed in `docs.architecture_allow_extra` |
| Required behavior | `openspec/specs/<behavior>/spec.md` | Authoritative requirements and scenarios; never inferred from code |
| Settled choices & ruled-out options | `docs/decisions/DECISIONS.md` (+ existing numbered ADRs) | Every decision carries `Source:`; checked by `lockstep check sources` |
| Review & current evidence | `docs/REVIEW_BRIEF.md` & `.project-brain/now.md` | Self-contained current-state briefing; verified from fresh runs |
| Active open questions | `docs/planning/open-questions.json` | Active items only; prune resolved items (`git log` holds history) |
| Generated navigation | `docs/INDEX.md`, `docs/generated/files.md`, `docs/generated/wiki/` | Rebuildable output; read-only at edit time; never an independent authority |
| Research / synthesis `wiki/` | `research/` (promotion wall) or `wiki/` (research repos only) | Software repos forbid `wiki/` (`docs.repo_kind: software`); `research/` forbids `### Requirement:` and `Implements:` |

### Control Discipline

- **AES-POL-002 (Ignorance cannot render green):** Controls preserve explicit states (`pass`, `fail`, `off`, `warn`, `skipped`, `error`, `stale`); missing tools or silent hook exits never count as success.
- **AES-POL-003 (Recovery on block):** Every blocking control prints a runnable recovery command or explicit human escalation boundary.
- **AES-POL-004 (Controls prove they can fail):** Every blocking check is verified with negative-control tests proving it refuses known-bad inputs.
- **AES-EVID-001 (Append-only observations):** Hook, projection, and planning-verdict logs (`hook-*.jsonl`, `projection-*.jsonl`, `planning-verdicts/*.jsonl`) remain append-only outside versioned current-state docs.

### Committed Settings vs. Environment-Variable Exceptions

All repository policy settings (`checks.*`, `docs.*`, `guard.*`, `ship.regenerate`, `ship.accept_rerun`, `ship.check_override`) live solely in committed `lockstep.yaml` and accept zero environment-variable overrides. Operational machine/runtime plumbing explicitly permits environment overrides where specified: `$PROJECT_GRAPH`, `$AES_CONFIG`, `$LOCKSTEP_REPO_MAP`, `$LOCKSTEP_REPO_ROOT`, `$LOCKSTEP_LOG_DIR`, `$GH_CONFIG_DIR`, `$SHIP_GH`, and `ship` worker/slot variables (`SHIP_*`, `PYTEST_XDIST_AUTO_NUM_WORKERS`).

### Add-on Governance Tier

Switchable add-ons under `src/aes_addons/<name>/` (starting with `worktree-cleanup`) carry their own 2,500-line maintainability budget (`maintainability.addons`) outside the 15,000-line `src/lockstep/` core budget and may read optional machine-level settings (`~/.config/aes/config.yaml` / `$AES_CONFIG`, with safe defaults when absent).

## 9. Architecture Decisions

Settled choices and ruled-out options live in [docs/decisions/DECISIONS.md](../decisions/DECISIONS.md), alongside existing numbered ADRs ([0008](../decisions/0008-provider-independent-verification-with-transitive-subjects.md), [0009](../decisions/0009-modular-product-design-without-parallel-aca-platform.md), [0011](../decisions/0011-inside-success-aes-archived-canonical-is-aes.md), [0013](../decisions/0013-truth-lives-where-it-is-edited.md), [0015](../decisions/0015-off-the-shelf-documentation-stack.md)).

## 10. Quality Requirements

All 54 behavioral capabilities and their executable scenarios live in `openspec/specs/` and are indexed in plain English in [docs/INDEX.md](../INDEX.md).

## 11. Risks, Honest Benchmark Status, and Technical Debt

1. **Unproven outcome lift in synthetic benchmarks (`Q71`):** Controlled synthetic runs (`ledgerflow`, `v2-large`, `v3-stress`) have shown **no proven quality lift over plain coding yet**, with measured overhead ranging from `+4.5%` cost / `-11.4%` turns (`v3-stress`) to `+32%` cost / `+46%` time (`v2-large`) and `+136%` on Haiku `v2-large`.
   - **Pre-declared dogfood keep/cut thresholds:** Evaluate over live usage (`>= 7` days and `>= 10` substantive tasks) tracking catches, false positives, misses, and human administration minutes. Any check or guard with `0` true positives across `>= 20` firings moves to `off` by default; any rule above a `30%` false-positive rate is narrowed or downgraded to `warn`; zero silent source corruption or unresolved false blocks is tolerated.
2. **Core production line budget:** Core `src/lockstep/` currently sits slightly over the 15,000-line report ceiling (`maintainability.total_mode: report`, while per-file 500-line/80 KB caps and newly-unused checks stay `block`). Trim low-value legacy compatibility code before expanding scope further.
3. **Intent-alignment gap (`planning.intent_check`):** Cold-read receipts are procedural attestations rather than proof of cognitive independence, so `planning.intent_check` remains `warn` by default while live user verification stays primary.
4. **Open questions:** Active items live in [docs/planning/open-questions.json](../planning/open-questions.json) and are surfaced in [docs/INDEX.md](../INDEX.md) and [docs/REVIEW_BRIEF.md](../REVIEW_BRIEF.md).

## 12. Glossary

Shared workspace terms live in `code2-workspace` `agents/topics/glossary.md`. Key local terms:
- **Lockstep:** The Python CLI (`lockstep`, `lockstep-hook`, `ship`) that enforces specs, architecture imports, doc standards, projections, and merge gates.
- **1-behavior convention:** One OpenSpec spec (`openspec/specs/<kebab>/spec.md`), one Python file (<500 prod lines), and matching tests, with shared typed contracts in `contracts.py`.
- **Routing index (`docs/INDEX.md`):** Auto-generated front door summarizing goal, normative docs, open questions, and grouped plain-English behaviors with 1-to-1 code `Status:`.
