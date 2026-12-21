---
type: Audit
title: Repository audit — inconsistencies, concerns, recommendations and open questions
description: Complete current-state map of AES canonical with explicit architectural inconsistencies, code/doc bugs, risks, prioritized recommendations, and open questions
status: current
last_checked: 2026-12-21
---

# AES Canonical Audit: Inconsistencies, Concerns, Recommendations, and Open Questions

This page is the single scannable register of everything currently in `agentic-engineering-system-canonical`, where its architecture, specs, template, and code contradict each other, what risks remain, what we recommend doing, and which open questions require alignment before building further.

- **Checked against:** `main` (dated baseline 2026-12-07, refreshed 2026-12-18 for 4 specs / 15 checks; see [AGENTS.md](../AGENTS.md) specs block and [generated/files.md](../generated/files.md) for live counts).
- **Owning question ledger:** [docs/planning/open-questions.json](../docs/planning/open-questions.json) (projected table in [open-questions.md](open-questions.md)).
- **Complete per-file index:** [generated/files.md](../generated/files.md).

---

## 1. Repository map at a glance (dated snapshot)

Active scope as of 2026-12-18: **4 OpenSpec capability specs** (`lockstep-checks`, `lockstep-guard`, `ship`, and the `worktree-cleanup` add-on), **15 configurable commit checks** (`src/lockstep/checks/config.py:CHECK_NAMES`), core under the `15,000`-line budget and add-ons under `2,500` lines each. For live file and spec inventories, read [AGENTS.md](../AGENTS.md#core-model) and [generated/files.md](../generated/files.md) rather than hand-maintained counts here.

| Area | Path(s) | Live status | What it actually does today |
| --- | --- | --- | --- |
| **Lockstep runtime** | `src/lockstep/`, `src/aes_addons/worktree_cleanup/`, `scripts/ship.py` | **Active** | CLI (`lockstep`, `lockstep-hook`, `ship`, `ship-ruleset`, `aes-worktree-cleanup`), pytest `@pytest.mark.req` plugin, 15 configurable commit checks, 4 configurable `PreToolUse` guard features, `PostToolUse` `lockstep refresh` (with synced requirement docstrings), `SessionStart` orientation (`wiki/index.md` front door), LikeC4 → `.importlinter`, anti-sprawl + fast-lane + memory-admission + delivery-gate + default-`warn` intent-gate + UI-critic + privacy-gated `ship`, and `run-plan`. |
| **Specifications** | `openspec/specs/{lockstep-checks,lockstep-guard,ship,worktree-cleanup}/spec.md` | **Active** | Authoritative requirements and scenarios for Lockstep checks, edit guard/init/template/hooks, `ship`, and `worktree-cleanup`. |
| **Starter template** | `copier.yml`, `template/` | **Active** | Copier template producing new Python repos with lean `lockstep.yaml` (standard 6+9 `document_homes:`, `planning.intent_check: warn`), greenfield 1-behavior-per-file + shared typed `contracts.py` starter (`core.py` with `Status:`), auto-generated `generated/INDEX.md` routing front door (no default `wiki/index.md`; `wiki/` optional for research repos only), crisp 1-page `docs/GOAL.md`, single living `docs/decisions/DECISIONS.md` (with `Governs:` & Ruled Out table, no duplicate `0001` ADR), active-only `docs/planning/open-questions.json`, `research/raw/` + `research/README.md`, `criteria-list.json`, Claude/Codex/Antigravity hooks, LikeC4 `model.c4`, arc42, `openspec/specs/core/spec.md`, and Zensical docs build. |
| **Authored build wiki** | `wiki/{index,audit,lockstep,open-questions}.md` | **Active** | Progressive-disclosure navigation for humans and agents working on AES. |
| **Generated navigation** | `generated/wiki/*.md`, `generated/files.md` | **Active (generated)** | Rebuilt by `lockstep refresh` / `lockstep check project`: one capability page per OpenSpec spec plus one catalog row per tracked file. |
| **Architecture & decisions** | `docs/architecture/{GOAL,LOCKSTEP,DOCUMENTATION,SYSTEM_BOUNDARY,arc42}.md`, `docs/architecture/lockstep.c4`, `docs/decisions/0008`, `0009`, `0011`, `0013`, `0015` | **Active** | Normative intent, component contract, active Lean AES v2 boundary (external owners named cleanly), system model, accepted ADRs, and Lean AES v2 plan (`ECOSYSTEM.md` and `FEEDBACK_AND_POLICY.md` retired to git `9a1b7b9b5`). |
| **Adopted upstream methodology** | `BrianMills2718/wiki_methodology@0cddc6b1d` (pinned in `.agentic/repo.yaml` and `AGENTS.md`) | **Adopted externally** | Defines the 6 universal concern roots + 9 predeclared concern modules (`REPOSITORY_CONCERN_ROOTS.md`), downward normative + upward characterization docstring projections (`AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md`), and ecosystem architecture. Current AES diverges from it in several places (see Inconsistencies #1–#4). |
| **Legacy residue on `main`** | None remaining | **Retired (`Q69`)** | All dead v0.2/PLAN-001 files (`GETTING_STARTED.md`, `greenfield-v0.2/*.yaml`, `.agentic/relationships.yaml`, `docs/failure-modes.md`, `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4` + `pane/*.txt`) retired from `main` to git history / tag `v0.1.0`. |

---

## 2. Inconsistencies

### A. Architectural and design contradictions (require design alignment)

1. **Single navigational wiki front door (`wiki/index.md`) and pre-code contracts (resolved via 1A)** (`Q64`)
   - **Resolved (2026-12-07):** `template/wiki/index.md.jinja` and `lockstep init` now provide `wiki/index.md` as the single progressive-disclosure front door (excluded on `copier update`), `session_start.py` and all Claude/Codex/Antigravity hooks (in both `template/` and AES) prefer `wiki/index.md` with fallback to `generated/wiki/index.md`, and `layout_wiki.py` auto-indexes pre-code contracts (diagrams, schemas, domain models, `UI Object Model`, and non-normative `research/` synthesis) in `generated/wiki/index.md` with one-line summaries and zero duplicated prose.

2. **Docstring sync vs. `PreToolUse` context injection (resolved via 2B)** (`Q65`)
   - **Resolved (2026-12-06):** `lockstep check project` and `PostToolUse` `lockstep refresh` now sync concise OpenSpec requirement statements directly into implementing `.py` docstrings (`Requirement text (generated):`) across all repositories by default (opt-out via `project: {docstring_text: false}`), both `ship_sprawl.py` and `checks/maintainability.py` exclude generated docstring blocks from `max_prod_lines` and the 500-line file-growth cap, and redundant `PreToolUse` `context_handover` edit-time prose injection was deleted from `hook.py` & `side_file.py`. No upward docstring-to-doc sync is added for now (`Q31`).

3. **Pre-implementation planning template and `changed` size ceremony (resolved via 3A)** (`Q66`, `Q32`)
   - **Resolved (2026-12-07):** `template/docs/GOAL.md.jinja` is now a crisp 1-page forward-intent contract (outcome, binary done-when checks, `Out of Scope / Parked`), Company Planning's `template/docs/GOAL.sources.json` is retired, `template/docs/planning/open-questions.json` ships by default, `template/AGENTS.md.jinja`/`docs/index.md.jinja`/`README.md.jinja` align with `planning.gate: off` and synced docstrings, and `checks/changed.py` enforces `no-plan-size` only when `planning.gate` is `warn` or `block` (still validating `Planning package:` when `Plan size: full` is explicitly written).

4. **Adopted `REPOSITORY_CONCERN_ROOTS.md` concern roots and upstream `research/` promotion wall (resolved via 4A)** (`Q67`, `Q72`)
   - **Resolved (2026-12-07):** `document_homes:` in `template/lockstep.yaml.jinja`, `src/lockstep/init_repo.py`, and AES's own `lockstep.yaml` now declare the full `wiki_methodology` 6+9 concern roots (keeping `docs/UI_MODEL.md` alongside `human-facing/`), `template/research/` scaffolds `research/raw/.gitkeep` and `research/README.md`, and `layout_plan.research_promotion_problems()` deterministically refuses `### Requirement:` headings or `Implements:` markers inside `research/` (excluding `research/raw/` and fenced examples).

5. **Whole 5-part umbrella vs. Lean 1-tool scope across AES documents (resolved)** (`Q44`, `Q69`)
   - **Resolved (2026-12-07):** Retired `docs/architecture/ECOSYSTEM.md` and `docs/architecture/FEEDBACK_AND_POLICY.md` from `main` (preserved at git `9a1b7b9b5` and tag `v0.1.0`), reconciled [GOAL.md](../docs/architecture/GOAL.md) and [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md) to the Lean AES v2 one-tool scope (`Lockstep + OpenSpec + LikeC4 + ship`) with an explicit "Owned outside this repository" boundary for `code2-workspace` and `company-planning`, and updated all inbound links.

### B. Concrete code, config, and documentation bugs found on `main`

6. **`side_file.py:_TOP` bug (fixed)** (`Q70`)
   - **Fixed:** Added `docmeta`, `trace`, and `session_start` to [src/lockstep/side_file.py:39-43](../src/lockstep/side_file.py#L39-L43) (`_TOP`) with a regression test, and fixed `ship_sprawl._count_working_prod_lines` to check repo-relative parts instead of skipping checkouts inside `worktrees/`.

7. **`lockstep init` aligned with Copier `template/lockstep.yaml.jinja` (resolved)** (`Q70`)
   - **Resolved (2026-12-07):** [src/lockstep/init_repo.py](../src/lockstep/init_repo.py) now emits the aligned Lean AES v2 starter config (`generated_wiki: true`, `file_index: true`, `guard: {mode: warn, derived_targets: block}`, standard `document_homes:`, no forced `layout:` rows) and creates `wiki/index.md` when absent.

8. **Legacy v0.2 and pre-Trim-Slice-2/3 residue on `main` (retired)** (`Q69`)
   - **Retired from `main` (preserved in git history / tag `v0.1.0`):** `docs/greenfield/GETTING_STARTED.md`, `docs/architecture/greenfield-v0.2/*.yaml`, `.agentic/relationships.yaml`, `docs/failure-modes.md`, `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4` + `pane/*.txt`, and `openspec/changes/archive/2026-12-06-ship-memory-admission/`. The 14 workspace-consolidation GitHub issues were triaged (`#1136` closed as duplicate of `code2-workspace#314`; 13 transferred to `code2-workspace#1218`–`#1230`), leaving 3 active issues in AES (`#1181`, `#1120`, `#856`).

9. **Post-Trim-Slice-2/3 broken links, stale counts, and `pyproject.toml` nits (repaired)**
   - Fixed 9 broken relative links pointing to Trim-Slice-3-deleted modules, removed deleted `src/agentic_engineering_system/` from `.agentic/repo.yaml`, corrected stale doc counts/claims across `AGENTS.md`, `README.md`, `docs/index.md`, `GOAL.md`, `DOCUMENTATION.md`, `FEEDBACK_AND_POLICY.md`, `docs/planning/next.goal.md`, `wiki/index.md`, and `.project-brain/now.md`, and cleaned `pyproject.toml` (removed nonexistent `prompts/` from `[tool.mutmut]`, removed unused `[wiki]` MkDocs extra, and updated the `v0.1.0` tag comment).

---

## 3. Concerns and risks

1. **Intent-alignment gap (mitigated via default-`warn` `planning.intent_check`)** (`Q68`)
   - Lean AES v2 enforces `planning.intent_check` (`off | warn | block`, `src/lockstep/intent_gate.py`, defaulting to `warn` everywhere unless explicitly set `off`) verifying that added/modified OpenSpec proposals record the verbatim ask, explicit `Shortcuts / Left Out`, and an independent cold-read receipt (`ship --record-intent-check`) before merging. Because cold-read receipts are procedural attestations rather than proof of cognitive independence, `planning.intent_check` stays at `warn` (not `block`) until dogfood shows real pre-implementation catches; end-to-end product verification still requires live target-user contact and delivery evidence (`delivery_gate.py`).
2. **Thin live dogfood hook signal and unproven outcome lift** (`Q71`, `Q33`, `Decision 0010`)
   - **Honest benchmark status:** Controlled runs (`ledgerflow`, `v2-large`, `v3-stress`) show **no proven quality lift over plain coding yet**, with measured overhead ranging from `+4.5%` cost / `-11.4%` turns (`v3-stress`) to `+32%` cost / `+46%` time (`v2-large`, `4/5` ON vs. `5/5` OFF due to a hidden-test substring bug) and `+136%` (`$0.59` ON vs. `$0.25` OFF on Haiku `v2-large`).
   - **Existing hook-log audit (2026-12-07):** Inspecting `5,280` logged events across `Team-Brains` (`2,868`), `digimon` (`1,433`), and AES (`979`) showed that almost all `469` historical `deny`/`would_block` events occurred on Nov 23–30 from pre-Lean-v2 `layout:`/`shell_unplanned` and `/tmp/` redirect warnings, dropping to near-zero after Dec 2. Meanwhile `dodaf` (`24` events across `73` commits) and `osint-workbench` (`3` events across `85` commits) went nearly silent because their Claude/Codex hooks lacked a worktree `.venv` fallback (`exit 0` silently).
   - **Pre-declared dogfood keep/cut thresholds (before observation begins):** Require an exposure floor of `>= 7` days and `>= 10` substantive engineering tasks across `dodaf` and `osint-workbench` (tracking catches, false positives, misses, and human administration minutes in a deduplicated ledger). Any individual check or guard with `0` true positives across `>= 20` firings moves to `off` by default; any rule above a `30%` false-positive rate is narrowed or downgraded to `warn`; zero silent source corruption or unresolved false blocks is tolerated.
3. **Production code budget (reclaimed via `6A`, `1,768` lines headroom)** (`Q71`)
   - After retiring unused subsystems (`6A`, PR `#1222`) and excluding generated docstring blocks from line counts (`2B`, PR `#1224`), counted production Python stands at `13,232 / 15,000` lines (`1,768` lines headroom).
4. **Projection module cohesion (`Q24`, resolved)**
   - Slice 2 (`2B`, PR `#1224`) decoupled docstring requirement sync (`project.docstring_text`, default `true`) from `generated_wiki`/`file_index`; `doc_projection.py`, `layout_wiki.py`, and `checks/project.py` each own a distinct projection role orchestrated through `lockstep check project` and `lockstep refresh`.
5. **Host/hook parity on Codex (`Q26` resolved 2026-12-07; `Q59` open)**
   - Live `codex-cli 0.174.0` verification confirmed `SessionStart` orientation delivery, `PreToolUse` `apply_patch` (`tool_input.command`) allow and deny before mutation on `generated/`, and `PostToolUse` `lockstep refresh --client codex` (`tests/lockstep/fixtures/codex-cli-0.174.0-hooks.json`). It also confirmed `codex-cli 0.174.0` runs hooks with `cwd` at the repo root and does **not** set `$CODEX_PROJECT_DIR` (so hooks must guard `cd "$CODEX_PROJECT_DIR"` with `[ -n "${CODEX_PROJECT_DIR:-}" ]`). Shell-based edits that bypass `PreToolUse` remain caught at `pre-push` and `ship`. Second-user Codex run (`Q59`) remains open.
6. **Issue backlog (triaged via `6A`)** (`Q69`)
   - The 14 pre-Trim-Slice-2 workspace-consolidation issues were triaged (`#1136` closed as duplicate of `code2-workspace#314`; 13 transferred to `code2-workspace#1218`–`#1230`), leaving 3 active issues in AES (`#1181`, `#1120`, `#856`, plus `235` `on-hold`).

---

## 4. Prioritized recommendations

### Phase A — Design decisions to settle before implementing new mechanisms

- **R1 — Single navigational front door (`Q64`, done via 1A):** `wiki/index.md` is now the front door and `SessionStart` target in AES, `template/`, and `lockstep init` (falling back to `generated/wiki/index.md`), and `generated/wiki/index.md` auto-indexes pre-code contracts with one-line summaries.
- **R2 — 3-way sync contract (`Q65`, done via 2B):** Downward concise requirement-statement docstring sync is now on by default across all repos (with generated blocks excluded from `max_prod_lines` / 500-line growth and kept fresh by `PostToolUse` `lockstep refresh`), and redundant `PreToolUse` `context_handover` edit-time prose injection is deleted. Upward docstring-to-doc sync remains intentionally out of scope for now (`Q31`).
- **R3 — Pre-implementation planning template, standard concern roots & research promotion wall (`Q66`, `Q67`, `Q72`, done via 3A + 4A):** `template/docs/GOAL.md.jinja` is a 1-page forward-intent contract (no `GOAL.sources.json`), `open-questions.json` ships by default, `checks/changed.py` skips `no-plan-size` when `planning.gate: off`, standard 6+9 `document_homes:` ship everywhere (including AES itself), and `research_promotion_problems()` blocks normative declarations under `research/`.
- **R4 — Default-`warn` pre-implementation intent check (`Q68`, done via 5A + 2026-12-07 reliability PR):** `planning.intent_check` (`off | warn | block`, defaulting to `warn` everywhere unless set `off`) and `src/lockstep/intent_gate.py` (`ship --record-intent-check <sha> --by <reviewer>`, `--intent-override`) verify `## Verbatim request`, `## Shortcuts / Left Out`, and a content-hashed cold-read receipt on added/modified OpenSpec proposals with zero LLM calls in `make check` or `ship`.

### Phase B — Concrete bug fixes and repository hygiene (low risk, independent of Phase A)

- **R5 — `side_file.py:_TOP` and `lockstep init` alignment (`Q70`, done):** `side_file.py:_TOP` accepts `docmeta`/`trace`/`session_start`/`project`, and `src/lockstep/init_repo.py` matches `template/lockstep.yaml.jinja`.
- **R6 — Legacy reconciliation and issue triage (`Q69`, done):** All dead v0.2/PLAN-001/pre-split files (`GETTING_STARTED.md`, `greenfield-v0.2/*.yaml`, `.agentic/relationships.yaml`, `docs/failure-modes.md`, `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4` + `pane/*.txt`), `pyproject.toml` nits, and the 14 workspace-consolidation GitHub issues are cleaned up/transferred (`code2-workspace#1218`–`#1230`, `#1136` closed).
- **R7 — Reclaim `src/lockstep/` line budget before adding v2 features (`Q71`, done):** Retired zero-caller subsystems (`replay`/`record`/`reads`, `helper-reuse`, `plugin_settings`, `wiki.py`, legacy `.aes/` `documents:`/`files:`/`rubrics:` validation), reclaiming >2,000 production Python lines under `15,000`.

---

## 5. Open questions grouped by category

Full structured entries (with question, evidence, recommendation, and default) live in [docs/planning/open-questions.json](../docs/planning/open-questions.json) and are projected in full on [open-questions.md](open-questions.md).

### Remaining architectural and product decisions (owner: Brian)

**0 open** (`Q64`–`Q70` and `Q72` shipped in PRs `#1222`–`#1226`, and the 4 historical repository/rollout calls `Q2`, `Q44`, `Q56`, `Q58` were closed on 2026-12-07 per Brian's approval: Decision 0011 item 4 closed, archived `project-meta` retirement/docs triage settled by GitHub archive, and `BrianMills2718/code2-template` confirmed archived with adopt-when-changed migration for its six copies).

### Remaining verification gaps (owner: agent)

`Q24`, `Q26`, `Q27`, `Q47`, `Q48`, `Q61`, and `Q70` are now resolved; remaining items:

| ID | Topic | Summary |
| --- | --- | --- |
| `Q71` | Dogfood telemetry evidence | Prod-line headroom reclaimed under `15,000` and worktree `.venv` fallback + pre-declared keep/cut criteria added; ongoing live dogfood hook telemetry collection remains open. |
| `Q25`, `Q31`, `Q32` | End-to-end sync proof, upward edits, behavioral typing | Broader default-session sync proof (`Q25`), OpenSpec upward-edit parity (`Q31`), and behavioral typing assessment (`Q32`). |
| `Q59` | Codex second-user run | Verify Codex second-user run when quota is available (`Q59`; live `codex-cli 0.174.0` hook capture `Q26` resolved 2026-12-07). |
| `Q46`, `Q62`, `Q63` | Smaller check/workflow refinements | N/A-with-reason (`Q46`), duplicate session resume (`Q62`), acceptance diff check (`Q63`). |

### Ecosystem and moved-subsystem carryover (owner: agent; code now in `code2-workspace`)

| ID | Topic | Summary |
| --- | --- | --- |
| `Q29`, `Q33`, `Q42` | Feedback loop & concern closure | `scripts/learning_loop/` and `concern_issue.py` moved to `code2-workspace` (Trim Slice 2); collector reliability, effect evidence, and verifier-owned closure remain unverified. |
| `Q35`–`Q41`, `Q57` | Ecosystem discovery & legacy policy inventory | Capability discovery route (`Q36`–`Q38`, `Q41`), legacy review coverage (`Q39`–`Q40`), 263-policy reconciliation (`Q35`), and local-only `project-meta` archive verification (`Q57`). |

---

## 6. Field Recommendations for the AES Canonical Agent (2026-12-06)

*Recorded at Brian's request (`2026-12-06`) from real multi-week project execution to inform design alignment on `Q64`, `Q66`, `Q67`, `Q68`, `Q70`, `Q71`, and `Q72`.*

1. **Keep one navigational wiki over code and specs — do NOT add a Karpathy-style synthesis wiki over editable code (`Q64`, `Q72`, `Decision 0013`):**
   - A compiled LLM wiki over active code, architecture, or specs directly violates [Decision 0013](../docs/decisions/0013-truth-lives-where-it-is-edited.md) ("truth lives where it is edited"): agents edit code and leave hand/LLM-written wiki prose stale.
   - `Q64` already shows that even two overlapping layers (`wiki/` vs. `generated/wiki/`) cause bypassed indexes and drift. Unify around one `wiki/index.md` + `generated/files.md` routing layer with zero duplicate prose.
2. **Place Karpathy-style synthesis strictly upstream as an opt-in concern module (`research/` or `inputs/`) with a hard human promotion wall (`Q66`, `Q67`, `Q72`):**
   - Navigational wikis and Lockstep solve *downstream* alignment once requirements exist. Stakeholder-heavy or research-heavy projects also face an *upstream* problem: messy, accumulating external inputs (meeting notes, discussions, external docs) that silently contradict earlier scope boundaries over time.
   - Support an opt-in upstream `research/` (or `inputs/`) concern pattern (`raw/` immutable inputs -> compiled synthesis + periodic contradiction lint against active specs/plans), enforcing [DOCUMENTATION.md](../docs/architecture/DOCUMENTATION.md#which-source-owns-what): findings and informal asks never become requirements by citation alone; only an explicit human decision promotes an item into `openspec/specs/` or the active plan. Route both layers from the single `wiki/index.md` without duplicating either.
3. **Favor a lightweight, continuously linted scope contract over heavy 10-part planning snapshots (`Q66`):**
   - Multi-file planning packages go stale rapidly when external inputs keep arriving, causing agents to spin up informal parallel roadmaps in sibling folders instead of maintaining the package.
   - Make the default pre-implementation planning unit lightweight and easy to keep current in place: a one-page forward-intent contract (outcome, binary done-when checks, explicit `Out of Scope / Parked` boundary) plus `open-questions.json`, backed by periodic contradiction linting against incoming inputs. Reserve full multi-file packages strictly for explicitly coordinated multi-repo releases.
4. **Close the intent-alignment gap (`Q68`) with a lightweight configurable pre-implementation gate:**
   - Mechanical checks (`trace`, `arch`, `test-first`, `ship`) pass even when an agent builds the wrong thing or silently drops a core requirement.
   - Add an opt-in (`off | warn | block`) pre-implementation intent check verifying that non-trivial proposals carry the verbatim ask, a measurable outcome, an explicit `Shortcuts / Left Out` list, and an independent cold-read pass before coding starts.
5. **Define explicit brownfield and external-owner adoption tiers (`Q67`, `Q70`, `Q71`):**
   - Full Lockstep retrofits on large brownfield repos or collaborator-owned repositories add high migration drag and merge friction with little near-term payoff.
   - Fix `side_file.py:_TOP` + `lockstep init` drift (`Q70`) and reclaim `src/lockstep/` line budget (`Q71`) first, then document a clean incremental tier for existing repos (`document_homes:` + `file_index: true` + OpenSpec for new deltas only, with `trace`/`arch`/`test-first` scoped to new folders or `off` for legacy paths) alongside clear opt-out guidance for external-owner repositories and pre-v1 prototypes.
