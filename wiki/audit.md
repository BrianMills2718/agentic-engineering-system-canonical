---
type: Audit
title: Repository audit — inconsistencies, concerns, recommendations and open questions
description: Complete current-state map of AES canonical with explicit architectural inconsistencies, code/doc bugs, risks, prioritized recommendations, and open questions
status: current
last_checked: 2026-12-06
---

# AES Canonical Audit: Inconsistencies, Concerns, Recommendations, and Open Questions

This page is the single scannable register of everything currently in `agentic-engineering-system-canonical`, where its architecture, specs, template, and code contradict each other, what risks remain, what we recommend doing, and which open questions require alignment before building further.

- **Checked against:** `main` at `30141eb72` (2026-12-06, after Trim Slices 1–3 and PRs `#1205`–`#1212`) plus this branch's `shell_targets.py` fix.
- **Owning question ledger:** [docs/planning/open-questions.json](../docs/planning/open-questions.json) (projected table in [open-questions.md](open-questions.md)).
- **Complete per-file index:** [generated/files.md](../generated/files.md).

---

## 1. Repository map at a glance

Measured counts on `main` (at `30141eb72` + `shell_targets.py` fix): **262 tracked files**, **35/40** counted Markdown files (`md-file-cap` limit 40, zero exceptions), **64 production Python files (`14,893` lines counted by `ship_sprawl.py`: `62` in `src/lockstep/` = `14,820` lines + `2` in `scripts/` = `73` lines)** vs. the `15,000`-line budget in `lockstep.yaml` (`107` lines headroom), **60 test files (`13,947` lines)**, **3 OpenSpec capability specs** (`174` requirements, `471` scenarios, `0` accepted trace gaps), and **252 open GitHub issues** (`17` active, `235` `on-hold`).

| Area | Path(s) | Live status | What it actually does today |
| --- | --- | --- | --- |
| **Lockstep runtime** | `src/lockstep/` (62 files), `scripts/{ship,plan_content}.py` | **Active** | CLI (`lockstep`, `lockstep-hook`, `ship`), pytest `@pytest.mark.req` plugin, 15 configurable commit checks, 5 configurable `PreToolUse` guard features, `PostToolUse` `lockstep refresh`, `SessionStart` orientation, LikeC4 → `.importlinter`, anti-sprawl + fast-lane + memory-admission + delivery-gate + privacy-gated `ship`, `run-plan`, and session replay (`reads`/`record`/`replay`). |
| **Specifications** | `openspec/specs/{lockstep-checks,lockstep-guard,ship}/spec.md` | **Active** | 174 requirements and 471 scenarios specifying Lockstep checks, edit guard/template/hooks, and `ship`. (`openspec/changes/archive/{2026-12-06-ship-memory-admission,2026-12-06-add-delivery-gate}/` await standard post-merge archive cleanup.) |
| **Starter template** | `copier.yml`, `template/` (32 files) | **Active** | Copier template producing new Python repos with lean `lockstep.yaml`, `criteria-list.json`, Claude/Codex/Antigravity hooks, LikeC4 `model.c4`, arc42, `docs/GOAL.md`, `openspec/specs/core/spec.md`, and Zensical docs build. |
| **Authored build wiki** | `wiki/{index,audit,lockstep,open-questions}.md` | **Active** | Progressive-disclosure navigation for humans and agents working on AES. |
| **Generated navigation** | `generated/wiki/*.md`, `generated/files.md` | **Active (generated)** | Rebuilt by `lockstep refresh` / `lockstep check project`: one capability page per OpenSpec spec plus one catalog row per tracked file. |
| **Architecture & decisions** | `docs/architecture/{GOAL,LOCKSTEP,DOCUMENTATION,SYSTEM_BOUNDARY,FEEDBACK_AND_POLICY,ECOSYSTEM,arc42}.md`, `docs/architecture/lockstep.c4`, `docs/model/{ODD.md,trace.yaml}`, `docs/decisions/0008–0015`, `docs/planning/next.goal.md` | **Active (partially conflicted)** | Normative intent, component contract, system model, accepted ADRs, and Lean AES v2 plan. Several architecture pages still mix the older 5-part umbrella scope with Lean AES v2 (see Inconsistency #5). |
| **Adopted upstream methodology** | `BrianMills2718/wiki_methodology@0cddc6b1d` (pinned in `.agentic/repo.yaml` and `AGENTS.md`) | **Adopted externally** | Defines the 6 universal concern roots + 9 predeclared concern modules (`REPOSITORY_CONCERN_ROOTS.md`), downward normative + upward characterization docstring projections (`AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md`), and ecosystem architecture. Current AES diverges from it in several places (see Inconsistencies #1–#4). |
| **Legacy residue still on `main`** | `docs/greenfield/GETTING_STARTED.md` (457 lines), `docs/architecture/greenfield-v0.2/*.yaml` (8 files, 3,598 lines), `.agentic/relationships.yaml` (116 lines), `docs/rules/legacy-dispositions.yaml` (3,169 lines), `docs/failure-modes.md` (366 lines), `docs/architecture/aes.c4` + `pane/*.txt` | **Stale / legacy** | Leftovers from the retired v0.2 `.aes/` engine (removed from `main` in Trim Slice 3 behind tag `v0.1.0`), deleted Sept 2026 `PLAN-001`, archived `project-meta`, and the `learning_loop` moved to `code2-workspace` in Trim Slice 2. |

---

## 2. Inconsistencies

### A. Architectural and design contradictions (require design alignment)

1. **Two competing wikis (`wiki/` vs. `generated/wiki/`), and `template/` + `SessionStart` bypass `wiki/index.md`** (`Q64`)
   - **What the adopted methodology and boundary say:** `wiki_methodology@0cddc6b1d` (`REPOSITORY_CONCERN_ROOTS.md`, `AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md §17`), `.agentic/repo.yaml:13`, and [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md#aes-ctx-001--wiki-as-progressive-disclosure) designate top-level `wiki/index.md` as the single progressive-disclosure front door across all concerns, distinct from disposable `generated/`.
   - **What the code and template actually do:** [src/lockstep/layout_wiki.py:22](../src/lockstep/layout_wiki.py#L22) writes `generated/wiki/index.md` covering only OpenSpec specs, [src/lockstep/session_start.py:133](../src/lockstep/session_start.py#L133) and all three client hooks in `template/` inject `generated/wiki/index.md` (never `wiki/index.md`), and `template/` creates no `wiki/` folder at all — even though `template/Makefile:37` runs `lockstep check docmeta`, whose default folder in [src/lockstep/checks/config.py:59](../src/lockstep/checks/config.py#L59) is `wiki/` (checking 0 pages in every fresh template repo).

2. **Docstring sync vs. `PreToolUse` context injection is inverted relative to `GOAL.md`, `wiki_methodology`, and Decision 0013** (`Q65`, `Q25`, `Q31`)
   - **What the architecture says:** [GOAL.md:66](../docs/architecture/GOAL.md#L66), [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md#aes-ctx-002--source-local-context-after-realization) (`AES-CTX-002`/`004`), [Decision 0013](../docs/decisions/0013-truth-lives-where-it-is-edited.md), and `wiki_methodology` (`AGENTIC_CODING_DOCUMENTATION_ARCHITECTURE.md §6–7, §15`) place normative requirements/criteria directly into source docstrings (downward sync) and project observed/current status back upward.
   - **What the code actually does:** PR `#1139` ([src/lockstep/checks/project.py:86,103](../src/lockstep/checks/project.py#L86-L103)) sets `write_text=False` — stripping generated requirement prose from docstrings — for every repo enabling `layout:`, `generated_wiki: true`, or `file_index: true` (i.e., all Lean AES v2 repos), while [src/lockstep/hook.py:166-167](../src/lockstep/hook.py#L166-L167) and [src/lockstep/side_file.py:162-163](../src/lockstep/side_file.py#L162-L163) leave `PreToolUse` `context_handover` ON by default, injecting spec text at edit time instead of syncing it into files.
   - **Upward gap:** No upward sync exists from authored code-docstring status sections back to normative docs (`docstring_up.py` retired in Trim Slice 3; [src/lockstep/checks/status.py](../src/lockstep/checks/status.py) projects only structural links and junit pass/fail into `docs/status.md` and `Closes:` plan blocks).

3. **Pre-implementation planning layer (domain model, semantic spectrum, schemas, UML, layout, typed seams) is defaulted OFF and disconnected from the wiki** (`Q66`, `Q32`)
   - **What the architecture says:** [GOAL.md:43,50](../docs/architecture/GOAL.md#L43-L50) and [DOCUMENTATION.md:96](../docs/architecture/DOCUMENTATION.md#L96) state that planning (supplied by Company Planning) is an essential AES layer; [LOCKSTEP.md:24-27](../docs/architecture/LOCKSTEP.md#L24-L27) describes upfront behavioral units, files, and public typed seams; `wiki_methodology` §5 specifies pre-code topology covering requirements, criteria, boundaries, contracts/schemas, planned subjects, and verification subjects.
   - **What the code and template actually do:** [src/lockstep/checks/config.py:33,39](../src/lockstep/checks/config.py#L33-L39) and [template/lockstep.yaml.jinja](../template/lockstep.yaml.jinja) turn `planning.gate`, `planning.one_page_plans`, `layout:`, and `seams:` OFF by default — yet [template/docs/GOAL.md.jinja:3-4](../template/docs/GOAL.md.jinja#L3-L4) and [template/AGENTS.md.jinja:14-17](../template/AGENTS.md.jinja#L14-L17) still instruct fresh repos to author Company Planning `goal_provenance.py` metadata and `Plan size: full` / `Planning package:` declarations. Meanwhile `generated/wiki/` summarizes only `openspec/specs/`, never semantic spectra, domain models, schemas, UML/LikeC4 diagrams, or `UI Object Model` files.

4. **Adopted `REPOSITORY_CONCERN_ROOTS.md` (6 universal roots + 9 concern modules) is silently narrowed in `template/`, and `template/AGENTS.md.jinja` contradicts `document_homes:`** (`Q67`)
   - **What the adopted standard says:** `wiki_methodology@0cddc6b1d` `REPOSITORY_CONCERN_ROOTS.md` defines 6 universal roots (`.agentic/`, `wiki/`, `docs/`, `tests/`, `generated/`, `scripts/`) plus 9 predeclared concern modules (`research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`).
   - **What `template/` actually does:** [template/lockstep.yaml.jinja:31-41](../template/lockstep.yaml.jinja#L31-L41) omits `wiki/`, `human-facing/`, `proposals/`, `experiments/`, `evals/`, `deployment/`, `operations/`, and `datasets/`. Worse, [template/AGENTS.md.jinja:42-45](../template/AGENTS.md.jinja#L42-L45) (PR `#1207`) tells UI repositories to put their `UI Object Model` in `AGENTS.md` or `docs/UI_MODEL.md`, **but `docs/UI_MODEL.md` is rejected as a misplaced document by `template/lockstep.yaml.jinja`'s own `document_homes:`** ([src/lockstep/layout_plan.py:162-176](../src/lockstep/layout_plan.py#L162-L176)). AES itself declares no `document_homes:` in its own `lockstep.yaml`.

5. **Whole 5-part umbrella vs. Lean 1-tool scope across AES documents** (`Q44`, `Q69`)
   - [docs/planning/next.goal.md](../docs/planning/next.goal.md), [.project-brain/now.md](../.project-brain/now.md), and [AGENTS.md:21-26](../AGENTS.md#L21-L26) narrow AES canonical to one tool (`Lockstep + OpenSpec + LikeC4 + ship`), after Trim Slices 2–3 moved machine-wide rules, ops scripts, and `learning_loop` to `code2-workspace` and retired `src/agentic_engineering_system/` behind tag `v0.1.0`.
   - [GOAL.md:41-52](../docs/architecture/GOAL.md#L41-L52), [SYSTEM_BOUNDARY.md](../docs/architecture/SYSTEM_BOUNDARY.md), [FEEDBACK_AND_POLICY.md](../docs/architecture/FEEDBACK_AND_POLICY.md), [ECOSYSTEM.md](../docs/architecture/ECOSYSTEM.md), and [aes.c4](../docs/architecture/aes.c4) still frame AES canonical as the 5-part umbrella owning Planning, Ecosystem Integration, Lockstep, Feedback Loop, and Policy Layer.

### B. Concrete code, config, and documentation bugs found on `main`

6. **Bug: `side_file.py:_TOP` rejects valid `lockstep.yaml` keys added in PR `#1191`** (`Q70`)
   - [src/lockstep/checks/config.py](../src/lockstep/checks/config.py) and [src/lockstep/session_start.py](../src/lockstep/session_start.py) parse `docmeta:`, `trace:`, and `session_start:` (and [template/lockstep.yaml.jinja:16-24](../template/lockstep.yaml.jinja#L16-L24) advertises them as commented examples).
   - However, [src/lockstep/side_file.py:58-62](../src/lockstep/side_file.py#L58-L62) (`_TOP`) omits all three keys, so uncommenting them in any repo running whole-tree `lockstep check` fails with `lockstep.yaml has an unknown key`.

7. **`lockstep init` and Copier `template/lockstep.yaml.jinja` emit incompatible starter configs** (`Q70`)
   - [template/lockstep.yaml.jinja](../template/lockstep.yaml.jinja) emits layout-free `generated_wiki: true`, `file_index: true`, `document_homes:`, and default-warn `guard` (with `derived_targets: block`).
   - [src/lockstep/init_repo.py:56-105](../src/lockstep/init_repo.py#L56-L105) emits the older shape: `guard: {mode: block}`, `governed: []`, `layout: []`, and omits `generated_wiki`, `file_index`, and `document_homes:`.

8. **Legacy v0.2 and pre-Trim-Slice-2/3 files still tracked on `main`** (`Q69`)
   - [docs/greenfield/GETTING_STARTED.md](../docs/greenfield/GETTING_STARTED.md) (457 lines) teaches the deleted `aes` CLI and points to deleted `src/agentic_engineering_system/planning_protocol.md`.
   - `docs/architecture/greenfield-v0.2/*.yaml` (8 files, 3,598 lines) remain tracked even though [Decision 0010:45](../docs/decisions/0010-greenfield-v0.2-accepted.md#L45) states the directory was retired to git `225c56f82` (only its `.md` files were removed).
   - [.agentic/relationships.yaml](../.agentic/relationships.yaml) (116 lines) consists 100% of dead Sept 2026 `PLAN-001` / `src/agentic_engineering_system/repository_context/*` links.
   - [docs/rules/legacy-dispositions.yaml](../docs/rules/legacy-dispositions.yaml) (3,169 lines of hashes for archived `project-meta`, all `activation: none`) and [docs/failure-modes.md](../docs/failure-modes.md) (366 lines for `learning_loop`, now in `code2-workspace`) remain in AES `main`.
   - `openspec/changes/archive/2026-12-06-ship-memory-admission/` remains after PR `#1205` merged and is ready for standard post-merge archive cleanup.

9. **Post-Trim-Slice-2/3 broken links and stale counts (repaired in this audit pass)**
   - Fixed 9 broken relative links pointing to Trim-Slice-3-deleted modules (`docs/architecture/LOCKSTEP.md` 8 links, `wiki/lockstep.md` 1 link), removed deleted `src/agentic_engineering_system/` from `.agentic/repo.yaml`, and corrected stale doc counts/claims across `AGENTS.md`, `README.md`, `docs/index.md`, `GOAL.md`, `DOCUMENTATION.md`, `FEEDBACK_AND_POLICY.md`, `docs/planning/next.goal.md`, `wiki/index.md`, and `.project-brain/now.md`.
   - Remaining small config nit: `pyproject.toml:102` copies nonexistent `prompts/` in `[tool.mutmut]`, `pyproject.toml:33-37` retains an unused `[wiki]` MkDocs extra (0 imports in `src/lockstep/`; template uses Zensical), and `pyproject.toml:61` still says `# No tags yet` even though `v0.1.0` was tagged on 2026-12-05.

---

## 3. Concerns and risks

1. **Intent-alignment gap (structural traceability ≠ building what was actually asked)** (`Q68`)
   - Lean AES v2 enforces internal mechanical consistency (`trace`, `sources`, `arch`, `maintainability`, `publish-checker`, `ship`), not whether proposed specs, tests, or architectures actually match the stakeholder's verbatim intent and end-to-end outcome. Forward-intent checks and cold-start UX critiques live only in `code2-workspace` agent rules prose, not in AES/Lockstep.
2. **Near-zero real dogfood signal and unproven value beyond mechanism** (`Q71`, `Q33`, `Decision 0010`)
   - Observed local dogfood logs (`dodaf` and `osint-workbench`) show very few non-setup hook triggers, and `dodaf`'s `.importlinter` was observed stale (`lockstep check arch check` returned `stale=1`). Earlier controlled benchmarks showed low overhead (`+4.5%` cost, `-11.4%` turns on `v3-stress`), not yet an accuracy advantage over plain arms.
3. **Production code budget nearly full (`14,893 / 15,000` lines)** (`Q71`)
   - Only `107` lines of headroom remain under `lockstep.yaml`'s `maintainability.max_prod_lines: 15000` (measured by `ship_sprawl.py` across `src/lockstep/` `14,820` + `scripts/` `73` at `30141eb72` + `shell_targets.py` fix), while substantial code remains for legacy `.aes/` side-file features (`documents`, `files`, `rubrics`, `actions`), replay/record UI, and optional planning-validator plumbing.
4. **Overlapping projection/sync engines with surprising interactions** (`Q24`, `Q25`)
   - Three projection paths coexist: `doc_projection.py` (`projections:` fact blocks), `layout_wiki.py` (`generated/wiki/` + `generated/files.md`), and `checks/project.py` (docstring text + `docs/status.md` + `Closes:` blocks). Enabling `generated_wiki: true` or `file_index: true` silently disables docstring requirement projection in `checks/project.py:86`.
5. **Unproven host/hook parity on Codex and global `core.hooksPath` setups** (`Q26`, `Q27`, `Q59`)
   - No captured live Codex `apply_patch` `PreToolUse` event has been replayed through `lockstep-hook` (`Q26`), and clean-install evidence still conflates written lefthook config with an active hook when global `core.hooksPath` overrides it (`Q27`).
6. **Issue and question backlog noise** (`Q69`)
   - 14 of the 17 active GitHub issues (`#1054`, `#1053`, `#1052`, `#1050`, `#1049`, `#1048`, `#1047`, `#1046`, `#1045`, `#1043`, `#1042`, `#943`, `#913`, `#1136`) are pre-Trim-Slice-2 workspace/ecosystem consolidation tickets that belong in `code2-workspace`, alongside `235` `on-hold` issues.

---

## 4. Prioritized recommendations

### Phase A — Design decisions to settle before implementing new mechanisms

- **R1 — Unify the navigational wiki around top-level `wiki/index.md` (`Q64`):** Make `wiki/index.md` the single progressive-disclosure front door in both AES and `template/`, populated with 1–2 sentence summaries and links from every normative doc (specs, architecture, domain model, semantic spectrum, schemas, UML/LikeC4, `UI Object Model`, research, decisions). Point `SessionStart` at `wiki/index.md`, and settle whether capability pages live inside `wiki/` (using marked projected blocks) or remain under `generated/wiki/` linked from `wiki/index.md`.
- **R2 — Settle the 3-way sync contract explicitly (`Q65`, `Q24`, `Q25`, `Q31`):** Decide whether normative summaries project downward into code docstrings (replacing `PreToolUse` `context_handover` injection) or stay injected at edit time, and whether a structured `Current Status` docstring block syncs back upward into normative docs. Keep each direction independently configurable (`block | warn | off`) instead of implicitly coupling docstring projection to `generated_wiki`.
- **R3 — Define the opinionated pre-implementation planning layer and align concern roots (`Q66`, `Q67`):** Decide which pre-implementation artifacts (OpenSpec specs, domain model / semantic spectrum, schemas/contracts, UML/LikeC4 diagrams, `UI Object Model` in `human-facing/`, planned file layout, typed seams) belong in the configurable default AES pipeline vs. opt-in. Align `template/lockstep.yaml.jinja` `document_homes:` with `REPOSITORY_CONCERN_ROOTS.md` (immediately fixing the `docs/UI_MODEL.md` refusal) and remove contradictory Company Planning prose from `template/docs/GOAL.md.jinja` / `template/AGENTS.md.jinja` when `planning.gate: off`.
- **R4 — Decide whether AES enforces intent alignment (`Q68`):** Choose whether AES adds a lightweight configurable pre-implementation intent check (comparing proposed specs/plans against the user's verbatim request and explicit `Shortcuts / Left Out` list) or keeps intent alignment strictly in workspace-level rules.

### Phase B — Concrete bug fixes and repository hygiene (low risk, independent of Phase A)

- **R5 — Fix `side_file.py:_TOP` and unify `lockstep init` with `template/lockstep.yaml.jinja` (`Q70`):** Add `docmeta`, `trace`, and `session_start` to `src/lockstep/side_file.py:_TOP` with a regression test, and align `src/lockstep/init_repo.py` output with `template/lockstep.yaml.jinja`.
- **R6 — Retire dead legacy files on `main` and clean issue/archive residue (`Q69`):** After confirmation, `git rm` `docs/greenfield/GETTING_STARTED.md`, `docs/architecture/greenfield-v0.2/*.yaml`, `.agentic/relationships.yaml`, `docs/rules/legacy-dispositions.yaml`, and `docs/failure-modes.md` (all preserved in git history / tag `v0.1.0`), clean up `openspec/changes/archive/2026-12-06-ship-memory-admission/` in a dedicated cleanup commit (introduced at `cc15d0af2`; record the cleanup commit's parent SHA in the commit message), clean `pyproject.toml`'s stale `[wiki]` extra and `prompts/` entry, and transfer or close the 14 workspace-consolidation GitHub issues.
- **R7 — Reclaim `src/lockstep/` line budget before adding v2 features (`Q71`):** Audit legacy `.aes/` side-file fields (`documents`, `files`, `rubrics`, `actions`) and optional modules (`replay`/`record`/`read_before_write`, `plan_check`) against actual callers to keep `src/lockstep/` comfortably below `15,000` lines.

---

## 5. Open questions grouped by category

Full structured entries (with question, evidence, recommendation, and default) live in [docs/planning/open-questions.json](../docs/planning/open-questions.json) and are projected in full on [open-questions.md](open-questions.md).

### Architectural and product decisions (owner: Brian)

| ID | Topic | Summary |
| --- | --- | --- |
| `Q64` | Single `wiki/index.md` vs. `generated/wiki/` | Unify top-level `wiki/index.md` as the front door and `SessionStart` target across AES and `template/`. |
| `Q65` | 3-way sync: docstrings vs. `PreToolUse` injection | Choose docstring requirement sync vs. `PreToolUse` `context_handover`, plus upward docstring status sync. |
| `Q66` | Pre-implementation planning layer defaults | Decide which planning artifacts (specs, semantic spectrum, schemas, UML, layout, seams) are default vs. opt-in and linked into `wiki/`. |
| `Q67` | Concern roots (`REPOSITORY_CONCERN_ROOTS.md`) & `UI Object Model` | Align `template/lockstep.yaml.jinja` `document_homes:` with the 6+9 concern roots (including `human-facing/` and `wiki/`) and resolve the `docs/UI_MODEL.md` conflict. |
| `Q68` | Intent-alignment check in AES | Decide whether AES includes a pre-implementation intent/contract check or leaves it to workspace rules. |
| `Q72` | Upstream synthesis wiki vs. navigational wiki | Decide whether Karpathy-style raw-to-synthesis + contradiction linting belongs as an opt-in upstream `research/` module (never over editable code/specs, preserving Decision 0013). |
| `Q69` | Legacy residue retirement & issue triage | Confirm `git rm` of retired v0.2/pre-Trim-Slice-3 files on `main` and transfer/closure of 14 workspace-ops issues. |
| `Q2` | Inside Success rollout | Close historical Decision 0011 item 4 (paused v0.2 `aes` CLI rollout) or keep it open. |
| `Q44`, `Q56` | Project Meta retirement & archived docs | Close archived `project-meta` docs triage (`Q56`) and settle any remaining retirement steps (`Q44`). |
| `Q58` | `code2-template` archival | Archive superseded `code2-template` and migrate its 6 repos adopt-when-changed. |

### Implementation bugs and verification gaps (owner: agent)

| ID | Topic | Summary |
| --- | --- | --- |
| `Q70` | `side_file.py:_TOP` bug & `lockstep init` drift | Allow `docmeta`/`trace`/`session_start` in `_TOP` and unify `lockstep init` with `template/lockstep.yaml.jinja`. |
| `Q71` | Prod-line headroom & dogfood telemetry | Reclaim headroom below 15,000 prod lines and verify active hook/arch health on `dodaf` and `osint-workbench`. |
| `Q24`, `Q25`, `Q31`, `Q32` | Sync unification, upward edits, behavioral typing | Consolidate overlapping projectors (`Q24`), prove end-to-end sync (`Q25`), settle upward normative edits (`Q31`), and assess behavioral typing/seams (`Q32`). |
| `Q26`, `Q27`, `Q59` | Codex, clean hook activation & second-user parity | Capture real Codex `apply_patch` payload (`Q26`), test active pre-commit hook (`Q27`), and verify Codex second-user run (`Q59`). |
| `Q46`, `Q47`, `Q48`, `Q61`, `Q62`, `Q63` | Smaller check/workflow refinements | N/A-with-reason (`Q46`), exhaustive union checks (`Q47`), requirement status vs. `Source:` (`Q48`), `pytest.param` markers (`Q61`), duplicate session resume (`Q62`), acceptance diff check (`Q63`). |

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
