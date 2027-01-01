---
description: AES canonical architecture in standard arc42 sections, including visual component diagram, constraints, Lockstep mechanisms, document authority, and honest risks
status: current
---

# AES Canonical Architecture (arc42)

Sections follow [arc42](https://arc42.org). This is the single normative architecture document for `agentic-engineering-system-canonical`, paired with the editable component diagram [model.c4](model.c4) (rendered visually in [Section 5](#5-building-block-view)). Earlier pre-arc42 architecture files were consolidated here on 2026-12-23 (`git log` preserves their history).

## 1. Introduction and Goals

**North star:** autonomous, effective coding agents; code, spec, and documentation alignment serves that outcome. Full scope, 3-part core loop, and falsifiable thesis live in [docs/GOAL.md](../GOAL.md). The broader direction (core plus optional add-ons) lives in the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).

## 2. Constraints

Off-the-shelf tools first, fast deterministic checks, and ordinary modular engineering:

- **Use existing tools before building custom code (`AES-CAP-001`):** Before hand-authoring reusable behavior, check existing tools and providers first and record the choice in the proposal's `## Prior art` section.
- **Prefer mature open-source packages (`AES-CAP-002`):** Prefer stable off-the-shelf tools over custom local machinery.
- **Ordinary modular engineering, not a parallel platform (`AES-CAP-003`):** Use shared typed contracts (`contracts.py`), clean package seams, and committed `lockstep.yaml` policy settings instead of building a parallel framework or speculative plugin system. See [Modular product design through AES](../decisions/DECISIONS.md#2026-09-22--modular-product-design-through-aes-instead-of-a-parallel-platform).
- **Normal package publication (`AES-CAP-004`):** Publish through standard Python package and pinned git dependencies (`@<sha-or-tag>`) with explicit errors if a retired feature is still configured.
- **Evidence before new governance machinery (`AES-CAP-005`):** New governance checks bear the burden of proof and require measured real-world catches rather than assumed lift.
- **Native cross-platform execution:** `lockstep`, `lockstep-hook`, `ship`, and `python -m lockstep.plumbing.verify` run natively on Windows and Linux without WSL or GNU `make`, with explicit UTF-8 file IO across `src/`.

## 3. Context and Scope

This repository owns one focused toolkit (**Lockstep + OpenSpec + LikeC4 + `ship`**) plus optional switchable add-ons under `src/aes_addons/` (`full_checks`, `seams`, `worktree_cleanup`, `plan_fidelity`, `feedback_triage`, and `semantic_spectrum`). Project Brains and coding agents (Claude Code, Codex, Antigravity CLI) are consumers of Lockstep, not parts inside it (Brian, 2026-11-06 & 2026-12-02).

### Owned Outside This Repository

- **Machine-wide agent rules, workstation ops, and background timers (`code2-workspace`):** Shared instructions, rule sources, feedback scripts, ecosystem discovery, and lane sweeps moved to `BrianMills2718/code2-workspace` in December 2026.
- **Retired planning packages (`company-planning`):** Multi-file planning derivation (`src/aes_addons/company_planning/` and Company Planning merge gates) retired in December 2026; `planning.gate` stays only as a default-`off` compatibility knob in `lockstep check changed`. Only `prior-art` and default-`warn` `planning.intent_check` remain alongside `ship`'s merge gates ([ship-merge](../../openspec/specs/ship-merge/spec.md)).
- **Retired 2026 prototype engine:** The earlier `.aes/` / `pcw` / `cog` engine retired from `main` to git tag `v0.1.0` in December 2026.
- **Project-agnostic documentation methodology (`wiki_methodology`):** Adopted at pinned revision [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe).

### Integration Without Authority Collapse

- **Compose external tools cleanly:** AES composes external tools (OpenSpec, LikeC4, `import-linter`, native `.githooks/`, and optional docs site builders) without collapsing their native authority. Each mutable fact has one owning file or is an auto-generated projection.
- **Preserve working incumbents:** Existing tools remain authoritative for capabilities they already own until an explicit evidence-backed decision replaces or retires them.

## 4. Solution Strategy

The [project map](../../openspec/specs/system-map/spec.md) joins tracked paths to the existing OpenSpec, implementation, decision, example and test declarations. The CLI composes this read-only view with the existing relationship export. The optional add-on can inspect the completed change against its base without an editor hook. It reads local inputs only. Aggregate views are navigation aids. Readers change facts in the owning source.


> "<!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->Its opinionated approach starts with planned structure: name the behavioral units, the files that hold them, their public typed seams, the requirements they implement and the tests or other checks that establish success. Then implement inside those boundaries.<!-- /lockstep quote -->"
>
> *Verified quote from [check-layout spec](../../openspec/specs/check-layout/spec.md).*

The linked chain is: **requirement (`openspec/specs/`) → scenario (`@pytest.mark.req`) → single behavior module (`Implements:` + `Status:`) → architecture layer (`model.c4`) → routing front door (`docs/INDEX.md`)**.

### What Moves Down and What Moves Up

- **Downward into source-local context:** For existing multi-file repositories using `layout:`, "<!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->In the layout route, OpenSpec owns behavior and
`lockstep.yaml` owns file purpose, requirement links, test paths and optional
exports.<!-- /lockstep quote -->" *(verified quote from [check-layout spec](../../openspec/specs/check-layout/spec.md))* Canonical itself governs its 4 behavior folders directly by 1-behavior OpenSpec convention (zero hand-maintained `layout:` rows). [project_docstrings.py](../../src/lockstep/checks_domain/project_docstrings.py) and after-edit `lockstep refresh` can project deduplicated concise `Requirement text (generated):` blocks beneath `Implements:` lines (`project.docstring_text`, default `false` under `profile: lean` and `true` under `profile: full`). Projected blocks never override `openspec/specs/`.
- **Upward into derived navigation:** [routing_index.py](../../src/lockstep/checks_domain/routing_index.py) renders committed `docs/INDEX.md` with the goal summary, top links to prior normative docs (`GOAL.md`, `arc42.md`, `model.c4`, `DECISIONS.md`, `REVIEW_BRIEF.md`), active open questions, behaviors grouped by feature folder (core Lockstep first, optional add-ons after) with plain-English `What it does (from spec)` summaries, 1-to-1 code `Status (from code)` lines (flagging `(spec changed — review Status:)` on unarchived deltas), configured check modes, and a live `## Projection Flow Map (Source → Target)` showing how specs, code, tests, architecture diagrams, and generated docs connect. [project_wiki.py](../../src/lockstep/checks_domain/project_wiki.py) renders `docs/generated/files.md` and the Projection Flow Map (per-capability `docs/generated/wiki/*.md` pages were retired in favor of direct links in `docs/INDEX.md`). Committed generated files never carry commit hashes or live test pass/fail verdicts.
- **Revision-bound test proof:** [status_report.py](../../src/lockstep/checks_domain/status_report.py) (`lockstep status`) recomputes links and reads `.code2check/junit.xml` only when `.code2check/run.json` matches the current commit/tree cleanly. Agent-written `Status:` is orientation only, never proof.
- **No upward normative editing from docstrings:** Deferred; OpenSpec specs remain the single normative write surface.

## 5. Building Block View

Enforceable package boundaries live in [model.c4](model.c4). Running `uv run lockstep check arch gen` turns `model.c4` into `.importlinter` (and refreshes the visual diagram below), and `lockstep check arch check` blocks commits that violate any layer boundary:

<!-- lockstep arch-diagram -->

*Generated from [model.c4](model.c4) by `lockstep check arch gen`; edit `model.c4`, not this block.*

#### Which Lockstep packages may import which (acyclic DAG)

```mermaid
flowchart TD
    ls_addons["Optional add-ons (aes_addons)"]
    ls_checks["Checks domain (lockstep.checks_domain)"]
    ls_cli["Lockstep CLI & shims"]
    ls_contracts["Contracts (lockstep.contracts)"]
    ls_guard["Guard domain (lockstep.guard_domain)"]
    ls_plumbing["Plumbing (lockstep.plumbing)"]
    ls_ship["Ship domain (lockstep.ship_domain)"]
    ls_addons -->|"reads trace & status reports"| ls_checks
    ls_addons -->|"imports shared contracts"| ls_contracts
    ls_addons -->|"uses shared plumbing helpers"| ls_plumbing
    ls_checks -->|"imports"| ls_contracts
    ls_checks -->|"imports"| ls_plumbing
    ls_cli -->|"dispatches optional add-on commands"| ls_addons
    ls_cli -->|"imports"| ls_checks
    ls_cli -->|"imports"| ls_contracts
    ls_cli -->|"imports"| ls_guard
    ls_cli -->|"imports"| ls_plumbing
    ls_cli -->|"imports"| ls_ship
    ls_guard -->|"runs layout and wiki checks"| ls_checks
    ls_guard -->|"imports"| ls_contracts
    ls_guard -->|"imports"| ls_plumbing
    ls_plumbing -->|"imports shared contracts and constants"| ls_contracts
    ls_ship -->|"runs docstring sync checks"| ls_checks
    ls_ship -->|"imports"| ls_contracts
    ls_ship -->|"imports"| ls_plumbing
```

#### Core checks domain acyclic projection pipeline (lockstep.checks_domain)

```mermaid
flowchart TD
    ls_checks_check_arch["Arch check (lockstep.checks_domain.check_arch)"]
    ls_checks_check_docs["Docs check (lockstep.checks_domain.check_docs)"]
    ls_checks_check_sources["Sources check (lockstep.checks_domain.check_sources)"]
    ls_checks_check_trace["Trace check (lockstep.checks_domain.check_trace)"]
    ls_checks_project_docstrings["Project docstrings (lockstep.checks_domain.project_docstrings)"]
    ls_checks_project_facts["Project facts (lockstep.checks_domain.project_facts)"]
    ls_checks_project_wiki["Project wiki & catalog (lockstep.checks_domain.project_wiki)"]
    ls_checks_routing_index["Routing index (lockstep.checks_domain.routing_index)"]
    ls_checks_status_report["Status report (lockstep.checks_domain.status_report)"]
    ls_checks_check_docs -->|"validates docstring Status: lines"| ls_checks_routing_index
    ls_checks_project_docstrings -->|"renders declared fact blocks"| ls_checks_project_facts
    ls_checks_project_docstrings -->|"renders file catalog & results"| ls_checks_project_wiki
    ls_checks_project_docstrings -->|"renders docs/INDEX.md"| ls_checks_routing_index
    ls_checks_project_docstrings -->|"renders plan coverage blocks"| ls_checks_status_report
    ls_checks_project_wiki -->|"checks arc42 diagram markers"| ls_checks_check_arch
    ls_checks_project_wiki -->|"formats checkout results page"| ls_checks_status_report
    ls_checks_routing_index -->|"renders flow map & file metadata"| ls_checks_project_wiki
    ls_checks_routing_index -->|"computes capability coverage"| ls_checks_status_report
    ls_checks_status_report -->|"reads decision sources"| ls_checks_check_sources
    ls_checks_status_report -->|"computes requirement coverage"| ls_checks_check_trace
```

#### Guard domain behavior dependencies (lockstep.guard_domain)

```mermaid
flowchart TD
    ls_guard_edit_guard["Edit guard (lockstep.guard_domain.edit_guard)"]
    ls_guard_file_brief["File brief handover (lockstep.guard_domain.file_brief)"]
    ls_guard_hook_telemetry["Hook telemetry (lockstep.guard_domain.hook_telemetry)"]
    ls_guard_init_repo["Init repo (lockstep.guard_domain.init_repo)"]
    ls_guard_repo_doctor["Repo doctor & upgrade (lockstep.guard_domain.repo_doctor)"]
    ls_guard_session_start["Session start (lockstep.guard_domain.session_start)"]
    ls_guard_shell_targets["Shell targets (lockstep.guard_domain.shell_targets)"]
    ls_guard_edit_guard -->|"emits once-per-session file brief"| ls_guard_file_brief
    ls_guard_edit_guard -->|"records hook decisions"| ls_guard_hook_telemetry
    ls_guard_edit_guard -->|"parses shell write paths"| ls_guard_shell_targets
    ls_guard_file_brief -->|"stores per-session dedupe state"| ls_guard_hook_telemetry
    ls_guard_repo_doctor -->|"reuses canonical source URL & default pin"| ls_guard_init_repo
    ls_guard_session_start -->|"records session starts"| ls_guard_hook_telemetry
```

#### Ship domain behavior dependencies (lockstep.ship_domain)

```mermaid
flowchart TD
    ls_ship_contract_lock["Contract lock (lockstep.ship_domain.contract_lock)"]
    ls_ship_criteria_coverage["Criteria coverage (lockstep.ship_domain.criteria_coverage)"]
    ls_ship_intent_gate["Intent gate (lockstep.ship_domain.intent_gate)"]
    ls_ship_prior_art["Prior art (lockstep.ship_domain.prior_art)"]
    ls_ship_privacy_gate["Privacy gate (lockstep.ship_domain.privacy_gate)"]
    ls_ship_ship_budget["Check budget (lockstep.ship_domain.ship_budget)"]
    ls_ship_ship_check_choice["Check choice (lockstep.ship_domain.ship_check_choice)"]
    ls_ship_ship_fast_lane["Fast lane (lockstep.ship_domain.ship_fast_lane)"]
    ls_ship_ship_merge["Ship merge (lockstep.ship_domain.ship_merge)"]
    ls_ship_ship_regen["Auto regen (lockstep.ship_domain.ship_regen)"]
    ls_ship_ship_sprawl["Sprawl gate (lockstep.ship_domain.ship_sprawl)"]
    ls_ship_ship_status["Commit status (lockstep.ship_domain.ship_status)"]
    ls_ship_contract_lock -->|"runs criteria coverage guard"| ls_ship_criteria_coverage
    ls_ship_ship_check_choice -->|"checks branch ruleset status"| ls_ship_ship_status
    ls_ship_ship_merge -->|"enforces deletion guards"| ls_ship_contract_lock
    ls_ship_ship_merge -->|"enforces intent alignment"| ls_ship_intent_gate
    ls_ship_ship_merge -->|"enforces OpenSpec prior art"| ls_ship_prior_art
    ls_ship_ship_merge -->|"enforces public privacy read"| ls_ship_privacy_gate
    ls_ship_ship_merge -->|"reports check timing budget"| ls_ship_ship_budget
    ls_ship_ship_merge -->|"chooses committed check"| ls_ship_ship_check_choice
    ls_ship_ship_merge -->|"uses doc fast-lane & PR retry"| ls_ship_ship_fast_lane
    ls_ship_ship_merge -->|"auto-regenerates stale docs"| ls_ship_ship_regen
    ls_ship_ship_merge -->|"enforces line & unused caps"| ls_ship_ship_sprawl
    ls_ship_ship_merge -->|"posts commit status"| ls_ship_ship_status
```

<!-- /lockstep arch-diagram -->

*Note: `docs/architecture/model.c4` enforces a strict acyclic DAG (`cli -> {addons, guard, ship} -> checks -> plumbing -> contracts`) with zero domain-to-domain cycles.*

| Layer / Package | Role | Key boundary |
| --- | --- | --- |
| `src/lockstep/cli.py`, `checks_cli.py`, `refresh_cli.py`, `verify.py` | Top-level CLI entrypoints, refresh orchestrator, and verify runner (`Lockstep CLI & shims`) | May dispatch into any core package or add-on |
| `src/lockstep/contracts.py` | Shared data contracts, constants, and pure text validators | Stdlib-only; zero internal imports; explicit `__all__` checked by `seams` |
| `src/lockstep/plumbing/` | Shared IO, config, OpenSpec, layout, git, AST, markdown, receipt, and cross-platform adapters | May import `contracts`; zero `*_domain` or `aes_addons` imports |
| `src/lockstep/checks_domain/` | Core 1-behavior commit checks, acyclic projections, routing index, and status reporting | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` (live counts in [docs/INDEX.md](../INDEX.md)) |
| `src/lockstep/guard_domain/` | 1-behavior edit guard, shell parser, session-start, `init`, `doctor`/`upgrade`, `file_brief`, and telemetry modules | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` |
| `src/lockstep/ship_domain/` | 1-behavior merge runner, gates, sprawl/budget checks, and regen modules | Governed 1-to-1 by `openspec/specs/<kebab>/spec.md` |
| `src/aes_addons/full_checks/` | Opt-in `profile: full` checks (`changed`, `test-first`, `suppressions`, `docmeta`, `instructions`, `core-model`) | Separate 2,500-line add-on budget; governed 1-to-1 by convention |
| `src/aes_addons/seams/` | Opt-in Python component seam boundary checker (`lockstep check seams`) | Separate 2,500-line add-on budget; governed 1-to-1 by convention |
| `src/aes_addons/worktree_cleanup/` | 1-behavior worktree-cleanup add-on modules | Separate 2,500-line add-on budget; governed 1-to-1 by convention |
| `src/aes_addons/plan_fidelity/` | Optional offline `plan-contract` task-plan validator and `require_plan_lines` threshold (`lockstep plan-fidelity`, LLM verifier retired 2026-12-30) | Separate 2,500-line add-on budget; governed 1-to-1 by convention |
| `src/aes_addons/feedback_triage/` | Optional offline telemetry catch/false-alarm triage and local `agent-feedback.v1` queue (`lockstep feedback`) | Separate 2,500-line add-on budget; governed 1-to-1 by convention |
| `src/aes_addons/semantic_spectrum/` | Optional Semantic Spectrum rung/glossary checker (`lockstep spectrum`) and proportional Human-Attention Review Packet (`lockstep plan-review`) | Separate 2,500-line add-on budget; governed 1-to-1 by convention |

Every Git-tracked file is summarized automatically in [docs/generated/files.md](../generated/files.md).

### Source-Owned Fact Projection (Live Self-Dogfooding)

The block below is projected statically from `src/lockstep/checks_domain/project_facts.py` by `lockstep check project` and verified read-only by `python -m lockstep.plumbing.verify --step doc-facts` and `.githooks/pre-push`:

<!-- lockstep facts: projection-component-assessment -->

*Generated from [src/lockstep/checks_domain/project_facts.py](../../src/lockstep/checks_domain/project_facts.py); edit the source, not this block.*

| Field | Value |
| --- | --- |
| description | Project declared source-local facts into Markdown; never execute source or repository code. |

<!-- /lockstep facts: projection-component-assessment -->

## 6. Runtime View

1. **Session start (`SessionStart`):** `.agents/hooks.json`, `.claude/settings.json`, and `.codex/hooks.json` invoke `lockstep session-start`, delivering `docs/INDEX.md` (with case-exact checks on Windows/macOS and fallbacks for legacy repos), open `criteria-list.json` rows, and local-only stale-checkout warnings.
2. **During editing (`PreToolUse` / `PostToolUse`):** `lockstep-hook` blocks direct edits to `docs/INDEX.md`, `docs/generated/`, `<!-- lockstep facts: -->` blocks, `<!-- lockstep arch-diagram -->` blocks, `<!-- lockstep:specs:start -->` blocks, `Requirement text (generated):` blocks, misplaced docs outside `document_homes:`, and unplanned governed files (`fixed:`). After each edit, `lockstep refresh` updates affected docstrings (when enabled), fact blocks, `docs/INDEX.md`, and `docs/generated/files.md`.
3. **Before push & merge (`pre-push` / `ship`):** `ship` regenerates stale generated text if safe (`ship_regen`), checks privacy and intent receipts, runs `python -m lockstep.plumbing.verify` (configured checks under `profile: lean | full` + overrides, `mypy`, and `pytest`), checks sprawl and deletion guards, posts the commit status, and merges via GitHub PR.

## 7. Deployment View

Lockstep installs as a standard Python package from this repository (`pyproject.toml`, Python 3.11+) via `uv` or pinned `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@<sha-or-tag>`. Verification is provider-independent ([Provider-independent verification](../decisions/DECISIONS.md#2026-09-18--provider-independent-verification-and-transitive-evidence-reuse)): local execution is first-class and hosted CI is optional.

## 8. Crosscutting Concepts

### Source Ownership & Document Roles (Truth Lives Where It Is Edited)

| Document Kind | Owning Home | Rule |
| --- | --- | --- |
| Purpose & thesis | `docs/GOAL.md` | One-page forward-intent contract; edit in place |
| Architecture & diagram | `docs/architecture/arc42.md` + `docs/architecture/model.c4` | Only `arc42.md` and diagram files (`*.c4`/`*.mmd`/`*.puml`) unless explicitly listed in `docs.architecture_allow_extra` |
| Required behavior | `openspec/specs/<behavior>/spec.md` | Authoritative requirements and scenarios; never inferred from code |
| Settled choices & ruled-out options | `docs/decisions/DECISIONS.md` | Single living file (`docs/decisions/` holds only `DECISIONS.md` unless explicitly listed in `docs.decisions_allow_extra`); every decision carries `Source:` |
| Review & current evidence | `docs/REVIEW_BRIEF.md` & `.project-brain/now.md` | Self-contained current-state briefing; verified from fresh runs |
| Active open questions | `docs/planning/open-questions.json` | Active items only; prune resolved items (`git log` holds history) |
| Generated navigation | `docs/INDEX.md`, `docs/generated/files.md` | Rebuildable output; read-only at edit time; never an independent authority (optional `docs/generated/wiki/results.md` is git-ignored build output) |
| Research / synthesis `wiki/` | `research/` (promotion wall) or `wiki/` (research repos only) | Software repos forbid `wiki/` (`docs.repo_kind: software`); `research/` forbids `### Requirement:` and `Implements:` |

### Control Discipline

- **Missing tools never render green:** Controls preserve explicit states (`pass`, `fail`, `off`, `warn`, `skipped`, `error`, `stale`); missing tools or silent hook exits never count as success.
- **Actionable recovery on block:** Every blocking control prints a runnable recovery command or explicit human escalation boundary.
- **Controls prove they can fail:** Every blocking check is verified with negative-control tests proving it refuses known-bad inputs.
- **Append-only observation logs:** Hook, projection, and planning-verdict logs (`hook-*.jsonl`, `projection-*.jsonl`, `planning-verdicts/*.jsonl`) stay append-only outside versioned current-state docs.

### Committed Settings vs. Environment-Variable Exceptions

All repository policy settings (`checks.*`, `docs.*`, `guard.*`, `ship.regenerate`, `ship.accept_rerun`, `ship.check_override`) live solely in committed `lockstep.yaml` and accept zero environment-variable overrides. Operational machine/runtime plumbing explicitly permits environment overrides where specified: `$PROJECT_GRAPH`, `$AES_CONFIG`, `$LOCKSTEP_REPO_MAP`, `$LOCKSTEP_REPO_ROOT`, `$LOCKSTEP_LOG_DIR`, `$GH_CONFIG_DIR`, `$SHIP_GH`, and `ship` worker/slot variables (`SHIP_*`, `PYTEST_XDIST_AUTO_NUM_WORKERS`).

### Add-on Governance Tier

Switchable add-ons under `src/aes_addons/<name>/` (`worktree_cleanup`, `plan_fidelity`, `full_checks`, `seams`, `feedback_triage`, `semantic_spectrum`) carry their own 2,500-line maintainability budget (`maintainability.addons`) outside the `src/lockstep/` core budget configured in `lockstep.yaml` and may read optional machine-level settings (`~/.config/aes/config.yaml` / `$AES_CONFIG`, with safe defaults when absent).

## 9. Architecture Decisions

All active decisions and ruled-out options live in one uniform living file: [docs/decisions/DECISIONS.md](../decisions/DECISIONS.md) (including the earlier decisions from 2026-09-18 through 2026-10-15 folded in on 2026-12-23).

## 10. Quality Requirements

All behavioral capabilities and their executable scenarios live in `openspec/specs/` and are counted and indexed automatically in plain English in [docs/INDEX.md](../INDEX.md).

## 11. Risks, Honest Benchmark Status, and Technical Debt

1. **Unproven outcome lift in synthetic benchmarks:** Controlled synthetic coding-agent benchmarks (`ledgerflow`, `v2-large`, `v3-stress`) have shown **no proven quality lift over plain coding yet**, with measured overhead ranging from `+4.5%` cost / `-11.4%` turns (`v3-stress`) to `+32%` cost / `+46%` time (`v2-large`) and `+136%` on Haiku `v2-large`.
   - **Pre-declared dogfood keep/cut thresholds:** Evaluate over live usage (`>= 7` days and `>= 10` substantive tasks) tracking real catches, false alarms, misses, and human administration minutes. Any check or guard with `0` real catches across `>= 20` firings moves to `off` by default; any rule above a `30%` false-alarm rate is narrowed or downgraded to `warn`; zero silent source corruption or unresolved false blocks is tolerated.
2. **Core production line budget (now blocking):** Core `src/lockstep/` is capped by `maintainability.total_mode: block` in `lockstep.yaml` (alongside blocking 500-line/80 KB per-file caps and newly-unused code checks), forcing future feature additions to prune or simplify existing code rather than accumulate unchecked bloat. Run `uv run lockstep check maintainability` for the exact current count.
3. **Intent-alignment gap (`planning.intent_check`):** Cold-read receipts are procedural attestations rather than proof of cognitive independence, so `planning.intent_check` remains `warn` by default while live user verification stays primary.
4. **Open questions:** Active items live in [docs/planning/open-questions.json](../planning/open-questions.json) and are surfaced in [docs/INDEX.md](../INDEX.md) and [docs/REVIEW_BRIEF.md](../REVIEW_BRIEF.md).

## 12. Glossary

- **Lockstep:** The Python CLI (`lockstep`, `lockstep-hook`, `ship`) that enforces specs, architecture imports, doc standards, projections, and merge gates.
- **OpenSpec:** The plain-Markdown specification format (`openspec/specs/<behavior>/spec.md` for accepted behavior; `openspec/changes/` for proposed changes).
- **LikeC4:** The architecture-as-code diagram language used in `docs/architecture/model.c4`; `lockstep check arch gen` turns it into `.importlinter` import rules and the visual Mermaid diagram in Section 5.
- **`ship`:** The local merge tool that runs all checks, verifies privacy/review receipts, opens and merges the GitHub pull request, and cleans up the branch.
- **1-behavior convention:** One OpenSpec spec (`openspec/specs/<kebab>/spec.md`), one Python file (`<= 500` prod lines), and matching tests, with shared typed contracts in `contracts.py`.
- **Routing index (`docs/INDEX.md`):** Auto-generated front door summarizing goal, normative docs, open questions, grouped plain-English behaviors with 1-to-1 code `Status:`, and declared fact/diagram projections.
- **Worktree:** A separate working folder checked out from the same git repository so feature work runs cleanly beside `main`.
- **Hooks (`SessionStart`, `PreToolUse`, `PostToolUse`):** Automatic callbacks run by coding-agent clients when a session starts, right before an edit (guard), and right after an edit (auto-refresh).
