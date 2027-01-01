---
description: Living register of accepted AES canonical decisions and ruled-out options
status: current
---

# AES canonical decisions

Single living decisions log and ruled-out options register for `agentic-engineering-system-canonical`.
Earlier standalone numbered decision files (`0008`, `0009`, `0011`, `0013`, `0015`) were folded into this
file on 2026-12-23 so every active decision uses one uniform format (`git log` preserves their full original
history). `lockstep check docs` enforces that `docs/decisions/` holds only `DECISIONS.md` unless extra files
are explicitly listed under `docs.decisions_allow_extra` in `lockstep.yaml`.

## Accepted Decisions

### 2026-12-31 — One editable owner per fact, with a generated project map

- Status: accepted
- Governs: system-map, system-graph, file-purpose, file-brief, src/aes_addons/system_map/, src/lockstep/checks_domain/status_report.py, src/lockstep/checks_domain/project_docstrings.py
- Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best" (AES system map)

Use the existing specification, source, test, decision and projection declarations as owners. Compute the reverse links. Keep the operational reason for a separate file in the file or its owning manifest. Use a narrow exception only where the format cannot carry it. Recreating a parallel hand-edited inventory would duplicate every edit.

Give a reader an immediate, bounded brief and a full lookup on demand. Keep stable rules and examples in read-only views. Test results depend on the revision. Start the file-purpose check as advice, observe real mistakes and false alarms, then promote only after a clean pilot. Revisit if agents take longer to reach the correct source or ordinary work needs repeated exemptions.

### 2026-12-31 — Feedback decisions use independent tasks and verified remedies

- Status: accepted
- Governs: src/aes_addons/feedback_triage/feedback_cases.py, src/aes_addons/feedback_triage/feedback_triage.py, src/aes_addons/feedback_triage/feedback_learning.py, src/lockstep/checks_cli.py, src/lockstep/plumbing/hook_io.py, docs/GOAL.md
- Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best, starting with fixing the feedback system"

Count repeated interventions as effort. A recommendation to remove a control requires independent work and a review of the cause. Prefer simplifying the existing system. Time-limited enforcement experiments can strengthen a warning, and expire without changing permanent protections. Preserve human review of consequential policy changes.

### 2026-12-31 — Confirm the worked example and check the delivered result

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/plan_workflow.py, src/aes_addons/semantic_spectrum/plan_review.py, src/lockstep/checks_domain/status_report.py, src/lockstep/checks_domain/pytest_plugin.py, src/lockstep/checks_domain/check_docs.py
- Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement them in my github repos and fix the earlier PR too"
- Source: Brian, 2026-12-31: "ok i approve all your recommendations" following the strategy review, including the example below.
- Source: Brian, 2027-01-01: "Confirm this example on current main" for the updated comparison against 61602ac4. Routine fixes stay autonomous. New user-facing behavior or major strategy requires a confirmed worked example.
- Source: Brian, 2027-01-01: Delegated the choice to the agent after the three-record example was presented again against main at 3b523ff5. The agent retained all matching records because the command promises every match.
- Worked example: An export promises all three matches even when only two rows are visible. A passing planning check or a test that ignores a missing row cannot verify delivery. Show that the export returns all three rows. Changing the promise to visible rows only reopens review.
- Confirmed review: 82cbb2ca8d2cbc3d097b9d8146ab9c1b987c502e76357d65098ef149514a4945
- Consequence: A test that reads the example without checking the output can no longer close the plan.

Planning checks report configured findings. Change size informs review scope. Choose a strategy from the outcome, uncertainty and consequences of error. Confirm the outcome and strategy where a choice matters. Preserve safe exploration and settled decisions. Compare recorded results with the agreed example and review the current code and documentation together. A source citation alone cannot establish current agreement. A recorded confirmation identifies the reviewed content and cannot authenticate the person.

### 2026-12-31 — Whole-repo sweep Wave 2: strict AST Example-Table enforcement, unified quote-aware C4 parser, and AST reverse-dependency test selection

- Status: accepted
- Governs: src/lockstep/checks_domain/check_trace.py, src/lockstep/plumbing/openspec_io.py, src/lockstep/verify.py, src/aes_addons/semantic_spectrum/spectrum_project.py, src/aes_addons/semantic_spectrum/plan_review.py, src/aes_addons/semantic_spectrum/concept_page.py, openspec/specs/check-trace/spec.md
- Source: Brian, 2026-12-31: "/repo-sweep" / "i approve your recs"

Complete the three structural refactors from the 6-pass whole-repo sweep while staying under the blocking `13,750`-line core cap and `500`-line per-file cap:
1. **Strict AST + outcome Example-Table enforcement (`check_trace.py`, `openspec_io.py`):** Delete fragile whole-file substring/literal matching in `_unexecuted_example_findings`. Require either an AST-verified `spec_examples(<sid>)` call inside a `@pytest.mark.req(<sid>)`-marked test function (including decorators and constant string bindings) or matching working-tree `.code2check/example-results.json` entries with all cases `passed: true`, and scan active `openspec/changes/` spec deltas alongside `openspec/specs/`.
2. **Unified quote- and brace-aware LikeC4 parser (`spectrum_project.py`):** Replace the three divergent `split("//", 1)[0]` regex C4 parsers across `spectrum_project.py`, `plan_review.py`, and `concept_page.py` with one quote-, comment-, and brace-aware `parse_c4()` parser in the zero-sibling-import `spectrum_project.py` leaf (preserving `https://` URLs inside strings, ignoring `/* ... */` comments, and handling single-line blocks).
3. **AST reverse-dependency test selection (`verify.py`):** Replace stem-based `_convention_test_targets` in `_changed_test_targets` with an AST BFS reverse-import closure from changed `src/**/*.py` files to all transitively affected downstream `tests/**/test_*.py` files, falling back to the full test suite whenever any changed file cannot be mapped safely.

### 2026-12-31 — Whole-repo sweep Wave 1: fail-closed guard/parser bugfixes, dead-code removal, and `check-trace` / `repo-doctor` refinements

- Status: accepted
- Governs: src/lockstep/checks_domain/status_report.py, src/lockstep/checks_domain/project_docstrings.py, src/lockstep/checks_domain/project_facts.py, src/lockstep/checks_domain/pytest_plugin.py, src/lockstep/checks_domain/routing_index.py, src/lockstep/guard_domain/edit_guard.py, src/lockstep/guard_domain/shell_targets.py, src/lockstep/guard_domain/init_repo.py, src/lockstep/guard_domain/repo_doctor.py, src/lockstep/ship_domain/contract_lock.py, src/lockstep/ship_domain/ship_sprawl.py, src/aes_addons/plan_fidelity/plan_contract.py, src/aes_addons/semantic_spectrum/spectrum_project.py, src/aes_addons/semantic_spectrum/boundary_guard.py, src/aes_addons/semantic_spectrum/plan_review.py, src/aes_addons/semantic_spectrum/concept_page.py, openspec/specs/check-trace/spec.md, openspec/specs/repo-doctor/spec.md
- Source: Brian, 2026-12-31: "/repo-sweep" / "i approve your recs"

Close the falsification-confirmed bugs, silent fallbacks, dead code, and doc/template drift surfaced by the 6-pass whole-repo sweep:
1. **Fail-closed guards, parsers, and tree bindings:** Fail closed on `apply_patch` edits lacking an `after` snapshot across derived docstrings, marker blocks, and fact blocks; block `git diff --output`, `awk -i`, `find -fprint*`, `sed w/W`, and Python heredoc shell bypasses; strip UTF-8 BOM in Markdown front-matter; bind `record_example_result` to the working tree (`tested_tree`); verify `origin/main^{commit}` before merge-base fallback in `plan_review`; parse multi-line JS `expect(...)` spans in `contract_lock`; reject duplicate `addons.boundaries` rule IDs; drop permissive `kind: "source_file"` fallback in `spectrum_project`; parse `worktree_settings` via `parse_yaml_mapping`; use AST imports for `ship_sprawl` brain checks and allow `src/llm_client.py`; ignore fenced `Closes:` and `Requirement:` examples; and fix `python -m aes_addons.plan_fidelity`.
2. **Approved spec refinements (`check-trace` and `repo-doctor`):** When multiple `[tool.lockstep] source` folders are configured and at least one exists, `check-trace` scans existing folders while `lockstep doctor` emits a `WARN` for any missing secondary folder (still `FAIL` when all configured source folders are missing). Remove `trace.untraced_modules` from `lockstep doctor` `gate-drift` so lean repositories without `trace.untraced_modules` enabled report clean `PASS`.

### 2026-12-30 — Enforce empty-section justifications (`not_applicable`) on Concept pages and support simultaneous Workflow + Pipeline views

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/concept_page.py, src/aes_addons/semantic_spectrum/spectrum_project.py, openspec/specs/concept-page/spec.md, docs/model/concept.yaml, lockstep.yaml, tests/addons/test_concept_page.py
- Source: Brian, 2026-12-30: "re this 'Some sections hide or go empty when a repo has 0 items in its source files:' do we require justifications for these to be empty? i feel like we should? why not both re this 'Tab 2 is currently either/or (workflow OR pipeline)' ... i approve"

1. **Require explicit justifications for empty structural Concept sections:** In `lockstep concept check`, every structural normative section (`non_goals`, `glossary`, `capabilities`, `boundaries`, `decisions`) must either have items or carry a non-empty `not_applicable.<section>` justification in `docs/model/concept.yaml` (blocking silent empties with `empty-concept-section` and blocking stale `not_applicable` entries once items exist with `stale-not-applicable`). `your_calls` stays allowed-empty without a reason because zero open human calls is the healthy target state.
2. **Allow simultaneous `workflow` and `pipeline` views and dogfood real guardrails on canonical:** Emit both `workflow` and `pipeline` in `docs/generated/concept.json` (`lockstep.concept.v1`) when declared together in `docs/model/concept.yaml`, add canonical's concrete 4-stage `pipeline:` (sample input -> output) alongside `workflow:`, and enable `addons.boundaries` (`zero-outbound-http`) on canonical so `aes-canonical` has zero empty Concept sections.

### 2026-12-30 — `/code-vs-agent` subtraction pass: remove brittle file-guessing & extension lists from `spectrum_project` and fix `post_refresh` `origin/main` errors

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/spectrum_project.py, src/aes_addons/semantic_spectrum/plan_workflow.py, openspec/specs/spectrum-project/spec.md, tests/aes_addons/test_spectrum_project.py, tests/aes_addons/test_plan_workflow.py
- Source: Brian, 2026-12-30: "/code-vs-agent" / "i approve" (approving the placement and brittle-fix audit recommendations grounded in 7-day Lockstep telemetry)

1. **Delete hardcoded file/extension guessing in `spectrum_project.py`:** Remove `_FILE_EXTS`, `_ENFORCING_EXTS`, `_ENFORCING_NAMES`, `_ENFORCING_PREFIXES`, hardcoded source-glob guesses (`src/**/contracts.py`, `src/**/models.py`, `src/**/schema.py`, `config/*.toml`, `fixtures/**/*`, `evals/**/*`), and silent JSON truncation slices (`[:20]`/`[:25]`/`[:8]`). Lockstep-native rungs read formal Lockstep artifacts (`lockstep.yaml`, `model.c4`, `glossary.yaml`, `openspec/specs/`, `concept.yaml`, `pyproject.toml`, `*.schema.json`), while domain-specific rungs use the Hybrid pattern (`rungs.<name>.sources: [...]` declared once and verified deterministically at `$0`), and authority grounding treats any existing non-Markdown file outside `docs/` and `openspec/` (including `Dockerfile`, `compose.yaml`, `.importlinter`, etc.) as `verified_ref` with zero hardcoded allowlists.
2. **Fix the 15x live `hook:post_refresh` error in `plan_workflow.py`:** Replace hardcoded `eval_plan_review(root, "origin/main")` inside `refresh_addon_projections()` with `default_merge_base(root, "HEAD")` so repositories without `origin/main` skip cleanly rather than emitting PostToolUse errors on every edit.

### 2026-12-30 — Single-repo anti-drift enforcement and upward 11-rung Semantic Spectrum projection (`spectrum_project`)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/spectrum_project.py, src/aes_addons/semantic_spectrum/semantic_spectrum.py, src/aes_addons/semantic_spectrum/concept_page.py, src/lockstep/checks_domain/check_docs.py, src/lockstep/plumbing/checks_config.py, openspec/specs/spectrum-project/spec.md, openspec/specs/semantic-spectrum/spec.md, openspec/specs/concept-page/spec.md, openspec/specs/check-docs/spec.md, lockstep.yaml, docs/model/concept.yaml
- Source: Brian, 2026-12-30: "am noticing that all these concept pages seem to have the glossary but not the other aspects of the semantic spectrum. is there a reason for that?" / "files must be justified in their existence (i.e. they can't just proliferate)" / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'"

Close the three verified single-repo drift gaps while staying strictly within canonical's blocking `13,750`-line core ceiling (`<= 0` net core lines) and `2,500`-line add-on ceiling:
1. **Strict leaf `spectrum_project.py` verifying and projecting all 11 Semantic Spectrum rungs:** Move shared C4 parsing (`specification { element ... }` + `model {}`) and Concept integrity helpers into a zero-sibling-import leaf module `src/aes_addons/semantic_spectrum/spectrum_project.py` (acyclic DAG, zero duplicate code). Support optional explicit `sources: [...]` on any rung for language-agnostic brownfield/non-Python repos, auto-discover distinct non-overlapping sources across all 11 rungs (projecting TOML section/key names only, never raw values), fail closed on empty `on` rungs (`rung-empty-artifact`) or missing `sources:` (`rung-missing-source`), and project the full ladder upward into `docs/generated/concept.json` (additive `"spectrum"` key, 100% compatible with `lockstep.concept.v1`) and `docs/generated/concept.md` (`## 6. Semantic Spectrum (Source-Projected)`).
2. **Grounded `authority_matrix` and `model.c4`-projected `zones` in `docs/model/concept.yaml`:** Replace hardcoded folder regexes with typed `boundary_ref`, `spec_ref`, and repo-relative `test`/`evidence` verification (with optional `#symbol`/`#section.key` anchors), distinguish `verified_ref` (enforcing artifacts) from `policy_ref` (policy docs/specs) and `illustrative`, block ungrounded cells (`ungrounded-authority-cell`) and unenforced `blocked` claims (`unenforced-block-claim`) under configurable `require_grounded_authority: true`, auto-project zone parts from `model.c4` via `zones[].nodes` / `parts[].node`, and block uncovered owned `model.c4` nodes under configurable `require_c4_zone_coverage: true` (excluding `system` external nodes by default via `zone_exclude_kinds`).
3. **General opt-in `docs.clean_folders` anti-proliferation gate in `lockstep check docs`:** Generalize `check_docs.py`'s clean-folder helper to accept configurable `docs.clean_folders: {folder: [filename-or-*.ext, ...]}` (default `{}` for zero brownfield breakage; enabled on canonical for `docs/planning` and `docs/model`) while keeping `docs/architecture/` and `docs/decisions/` single-owner defaults intact and leaving `template/lockstep.yaml.jinja` untouched.

### 2026-12-30 — Phase 2: Locked Spec-Example Table, executable pytest loader, and Output & Scale review section

- Status: accepted
- Governs: src/lockstep/contracts.py, src/lockstep/plumbing/openspec_io.py, src/lockstep/checks_domain/check_trace.py, src/lockstep/checks_domain/pytest_plugin.py, src/aes_addons/semantic_spectrum/plan_workflow.py, src/aes_addons/semantic_spectrum/plan_review.py, openspec/specs/check-trace/spec.md, openspec/specs/pytest-plugin/spec.md, openspec/specs/plan-review/spec.md
- Source: Brian, 2026-12-30: "i am fine with this ... Design and build the single locked Example Table loop (spec format + pytest loader/enforcer + Before/After plan-review.md table + Dagu test-first locked stage) as one cohesive, enforced design" + "agent should review the actual output at scale, then provide compendiously enough context for the human to doublecheck while focusing more on quality"

Connect all three AES pillars through one literal artifact inside existing OpenSpec scenarios (zero new normative file types):
1. **Upfront Spec Example Table (`| Case | Input | Expected |`):** Optional Markdown table inside any `#### Scenario:` parsed by `openspec_io.parse_scenario_examples` / `spec_examples()`, giving humans and agents literal input → expected output contracts before coding.
2. **Mechanical test execution & Tier 1 locking:** `check_trace` blocks any scenario Example Table not exercised by its `@pytest.mark.req` test (`unexecuted-example`), `pytest_plugin` exports `spec_examples()` + tree-bound `record_example_result()`, and `plan_review` elevates any modified or deleted existing Example Table row to Tier 1 human approval.
3. **Human review packet (`plan-review.md`):** Surfaces changed/added/removed Example Table rows (collapsing unchanged scenarios to a single count) plus the agent's `## Output & Scale Check` inspection summary directly under `## What to check`.

### 2026-12-30 — Phase 1 subtraction: retire dead LLM `plan-fidelity` verifier and unify `lockstep planning check`

- Status: accepted
- Governs: src/aes_addons/plan_fidelity/plan_contract.py, src/lockstep/cli.py, src/lockstep/checks_cli.py, src/lockstep/verify.py, openspec/specs/plan-contract/spec.md
- Source: Brian, 2026-12-30: "i am fine with this ... Subtract first (retire dead plan-fidelity LLM code, collapse redundant planning commands)" (following the 3-model simplicity brainstorm across Claude Code, Codex, and Repomix/Muse Ember)

1. **Retire the dead LLM HTTP verifier (`plan_fidelity.py` + `openspec/specs/plan-fidelity/spec.md`):** 7-day dogfood telemetry (`Q71`) measured `0` catches across `92` warns and `20` infra errors; remove all `urllib`/LLM verifier code and transport config keys (`model`, `api_base`, `api_key_env`, `timeout_seconds`, `max_diff_chars`) while keeping the offline `plan_contract.py` (`init`, `check-plan`, `pre-push`, `require_plan_lines`) intact under `addons.plan-fidelity` for zero consumer breakage.
2. **Unify planning verification in `verify.py`:** Replace separate `spectrum check` and `plan-review check` subprocesses in `verify._check_format` with one unified `lockstep planning check --repo . --base <base>` gate.
3. **Scaffold optional `## Output & Scale Check`:** Add an optional `## Output & Scale Check` slot to `plan_contract.cmd_init` so agents record their at-scale output inspection summary alongside deliverables before human review.

### 2026-12-30 — Core surgical bugfixes, cached budget enforcement, `worktree_cleanup` YAML ban, and faster default `verify` workers

- Status: accepted
- Governs: src/lockstep/ship_domain/ship_fast_lane.py, src/lockstep/ship_domain/ship_merge.py, src/lockstep/ship_domain/ship_budget.py, src/lockstep/plumbing/ship_io.py, src/lockstep/ship_domain/privacy_gate.py, src/lockstep/ship_domain/contract_lock.py, src/lockstep/guard_domain/edit_guard.py, src/lockstep/guard_domain/init_repo.py, src/lockstep/plumbing/git_io.py, src/lockstep/verify.py, src/aes_addons/worktree_cleanup/worktree_settings.py, lockstep.yaml
- Source: Brian, 2026-12-30: "if you agree i would say 1-3" (Priority 2–3 core hardening and `verify` profiling follow-up)

Close the remaining falsification-confirmed core bugs while reducing net core lines below the `13,750` ceiling:
1. **Tamper-resistant `ship.doc_check` and cached `ship.check_budget`:** Read `ship.doc_check` from `origin`'s default branch (`load_default_branch_yaml`), validate branch and default-branch `check_budget` unconditionally on cached passes, and require a recorded in-budget `elapsed` time when the default branch runs `mode: block`.
2. **Contract-lock and privacy-gate hardening:** Compare normalized JS/TS `expect(...)` lines (matching `test.each`/`it.each`), require cross-file contract deletion approvals to name the deleted file, and expand `privacy_gate._MSG_SECRET_RE` to cover `gh[pousr]_`, `glpat-`, `xox[baprs]-`, PEM private keys, and JWTs.
3. **Fail-closed guard/init/git defaults & YAML ban parity:** Protect `docs/INDEX.md` even when gitignored, catch malformed `lockstep.yaml` cleanly in `edit_guard._spec_first_reason`, validate hook JSON shapes in `init_repo._merge_hooks`, probe verified `origin/HEAD -> origin/main -> origin/master` in `git_io.default_branch`, and route `worktree_settings.py` through `lockstep.plumbing.config_io` under `maintainability.banned_imports`.
4. **Faster interactive `verify` runs:** Default `PYTEST_XDIST_AUTO_NUM_WORKERS` in `lockstep.verify` to `min(8, max(2, cpu_count // 2))` when unset (cutting local suite runtime from ~12m54s to ~4m28s while keeping `ship`'s 2-worker default cap intact).

### 2026-12-30 — Concept referential integrity, fail-closed add-on refresh/boundaries, and `planning check` parity (ChatGPT + Muse Ember sweep)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/semantic_spectrum.py, src/aes_addons/semantic_spectrum/concept_page.py, src/aes_addons/semantic_spectrum/boundary_guard.py, src/aes_addons/semantic_spectrum/plan_workflow.py, src/lockstep/refresh_cli.py, src/lockstep/checks_cli.py, docs/model/concept.yaml
- Source: Brian, 2026-12-30: "if you agree i would say 1-3" (approving Priority 1–3 fixes from the reconciled ChatGPT + Repomix/Muse Ember review)

Harden the opt-in add-on stack with zero net core line growth:
1. **Referential integrity & provenance on `docs/model/concept.yaml`:** `check_concept_integrity()` verifies zone cross-links, workflow lane IDs, authority matrix column counts/levels, active `boundary_ref` IDs, and repo-relative `test:` paths, stamping `evidence_status` (`verified_ref` vs `illustrative`) into `concept.json` and refusing broken references (immediately caught two real stale test paths in canonical's own `concept.yaml`).
2. **Fail-closed `addons.boundaries`:** Reject unknown rule keys, empty `roots: []`, and absolute/`..` roots; scan `.jsx`/`.tsx`/`.mts`; and fail closed on unreadable files.
3. **Refresh ordering, error surfacing, and `planning check` parity:** Run `refresh_addon_projections()` before wiki/catalog generation so newly created `concept.{md,json}` enter `files.md` immediately; surface add-on refresh errors without stamping the worktree clean; evaluate offline `require_plan_lines` in `lockstep planning check` even when LLM `plan-fidelity` is `off`; and emit clean JSON on `--json` error exits.

### 2026-12-30 — Hooks and `ship` auto-regenerate add-on projections (`concept-page` and `plan-review`)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/plan_workflow.py, src/lockstep/refresh_cli.py, src/lockstep/checks_cli.py, docs/model/concept.yaml, openspec/specs/concept-page/spec.md
- Source: Brian, 2026-12-30: "and it seems to say that an agent is handling projections rather than hooks?" / "ys" (after catching on the live `aes-canonical/concept` workflow tab that `concept` and `plan-review` still required manual agent renders instead of hook automation)

Wire enabled add-on projections (`addons.concept-page` `docs/generated/concept.{md,json}` and triggered `addons.plan-review` `docs/generated/plan-review.md`) into both `PostToolUse` `lockstep refresh` (`refresh_cli.py`) and `ship`'s `lockstep check project` auto-regeneration (`checks_cli.py`) via `plan_workflow.refresh_addon_projections()`, keeping zero overhead when those add-ons are `off`. Agents never have to remember manual projection commands; hooks and `ship` own all generated projections mechanically.

### 2026-12-30 — Four-tab human-first Concept & Architecture views (`docs/model/concept.yaml` -> `concept.json`)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/concept_page.py, openspec/specs/concept-page/spec.md, docs/model/concept.yaml, docs/planning/open-questions.json
- Source: Brian, 2026-12-30: "yeah this seems helpful... what do you recommend? ... yes" (after reviewing the 4-view interactive prototype comparing Zones, Workflow Swimlanes, Input-to-Output Data Pipeline, Authority Matrix, and Node-Link Graph)

Standardize the Concept & Architecture payload (`docs/generated/concept.json`, `lockstep.concept.v1`) around four complementary human-first views projected from existing normative sources plus an optional declarative `docs/model/concept.yaml` (stored under `docs/model/` to respect `checks.docs` single-home rules):
1. **Click-to-Zoom Areas (`zones`):** 3–6 plain-English areas that drill down into components and cross-area connections, automatically synthesized from `model.c4` element kinds when a repository has not yet written `docs/model/concept.yaml`.
2. **Workflow Swimlanes (`workflow`) or Data Stage Pipeline (`pipeline`):** Agent/server repositories declare step-by-step role swimlanes; data/product repositories declare input-to-output stages with sample input/output, enforced rules, and failure modes.
3. **Authority & Boundary Matrix (`authority_matrix`):** Active actors/agents (not passive scripts or static pages) mapped against sensitive actions with clickable rule and test provenance.
4. **Interactive Node-Link Graph (`views` / `typed-graph/v1`):** Retained as a secondary detail tab for full component/edge inspection via shared `GraphViewer`, with isolated leaf nodes blocked by `lockstep concept check`.

### 2026-12-30 — Three-stage Human Oversight add-ons: whole-repo Concept & Architecture page (`concept-page`) and declarative boundary allowlists (`boundary-guard`)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/concept_page.py, src/aes_addons/semantic_spectrum/boundary_guard.py, openspec/specs/concept-page/spec.md, openspec/specs/boundary-guard/spec.md, src/lockstep/cli.py, src/lockstep/checks_cli.py, lockstep.yaml, docs/planning/open-questions.json
- Source: Brian, 2026-12-30: "yeah but i also want a more systematic way to be able to look at the normative architecture of something and see whether i agree with it conceptually, then aes should enforce that is what is built, and then also checking the output. basically humans should be part of the upfront planning, and then part of the quality review of output but the aes agent loop takes the middle" / "make sure to document all the decisions and any open questions and do any other documentation updating then proceed"

Extend the existing opt-in `src/aes_addons/semantic_spectrum/` suite (keeping canonical core strictly under the blocking `13,750`-line cap) with two deterministic, offline behaviors that close the upfront-concept and conceptual-boundary gaps without duplicating existing normative files:
1. **Whole-repo Concept & Architecture Page (`lockstep concept render|check`, `addons.concept-page`, default `off`, `block` on canonical):** Projects one 3-minute plain-English summary (`docs/generated/concept.md`, guarded read-only as a derived target under `docs/generated/` and marked `regenerable`) directly from existing repo authorities (`docs/GOAL.md`, top-level conceptual `docs/architecture/model.c4` Mermaid view, `docs/model/glossary.yaml`, plain-English capability purposes from `openspec/specs/*/spec.md`, declared `addons.boundaries` rules, accepted `docs/decisions/DECISIONS.md` titles, and open questions from `docs/planning/open-questions.json`).
2. **Declarative Conceptual Boundary Allowlists (`lockstep boundaries check`, `addons.boundaries`, default `off`):** Enforces non-Python and external-edge conceptual boundaries declaratively in `lockstep.yaml` (`rules: [{id, description, pattern, roots, allowed, extensions}]`), scanning matching files under `roots` and refusing merges at `pre-push` / `ship` whenever any file outside `allowed` matches `pattern` — turning conceptual agreements from Stage 1 into mechanical Stage 2 enforcement without hand-writing per-repo shell scanners.
3. **Stage 3 Real-Output Review (`Q72`):** Consumer platforms (starting with `personal-vps` `/inbox`) attach real-output proof URLs (`output_url` -> `Inspect Output`) rather than forcing humans to read raw code diffs; any future standardization into AES `lockstep.yaml` waits until Brian reviews the first live dogfooded Concept page and Output Proof (`Q72`).

### 2026-12-29 — Close Q71 7-day telemetry evaluation: drop noisy `Bash` guard heuristics and default `plan-fidelity` to `off`

- Status: accepted
- Governs: src/lockstep/guard_domain/edit_guard.py, openspec/specs/edit-guard/spec.md, lockstep.yaml, docs/planning/open-questions.json, docs/REVIEW_BRIEF.md
- Source: Brian, 2026-12-29: "i dont want to wait for 7 days though." / "proceed with all high confidnce work in the order you see best" (approving the three evidence-backed cuts from the 7-day labeled `lockstep feedback digest --days 7` window)

Labeling all 50 groups across the 7-day window (`observed_days=7`, `unlabeled=0`, `corrupt=0`, `11,168` hook events, `343` gate verdicts) settled `Q71` directly against the `docs/GOAL.md` keep/cut thresholds (`0` catches across `>= 20` firings or `> 30%` false-alarm rate):
1. **Kept (100% true catches):** `check:maintainability` (`101/101`), `check:project` (`26/26`), `check:trace` (`6/6`), `check:docs` (`5/5`), `check:arch` (`3/3`), `check:changed` (`2/2`), `guard:unplanned` (`1/1`), `ship:check-choice` (`1/1`), and `guard:derived_target` on direct file edits (`4/4`).
2. **Cut #1 & #2 — Stop running `document_homes` and `derived_targets` heuristics on shell commands (`Bash` / `run_command`):** `guard:document_home` fired `17/17` (`100%`) false alarms exclusively on `Bash` commands touching temp/external markdown names, and `guard:derived_target` fired `3/3` (`100%`) false alarms on `Bash` vs. `4/4` (`100%`) true catches on direct `Edit`/`Write`. Keeping both guards on direct file-edit tools (`Edit`/`Write`/`apply_patch`) eliminates 100% of shell false alarms while `lockstep pre-push` and `ship` continue enforcing `document_homes` and projection freshness deterministically on committed files.
3. **Cut #3 — Turn `addons.plan-fidelity` `off` by default (`lockstep.yaml`):** `check:plan-fidelity` produced `92` paperwork warnings and `20` missing-API-key runtime errors with `0` real catches across 7 days; deterministic offline `addons.plan-review` (`block`) and `guard.spec_first` (`block`) remain active.

### 2026-12-28 — Enforced upfront planning, human-attention review packet (`plan-review`), and Semantic Spectrum glossary rung (`semantic-spectrum`)

- Status: accepted
- Governs: src/aes_addons/semantic_spectrum/, docs/model/glossary.yaml, lockstep.yaml, src/lockstep/cli.py, src/lockstep/checks_cli.py, src/lockstep/verify.py, src/lockstep/guard_domain/edit_guard.py
- Source: Brian, 2026-12-28: `/grill-me` (approved all 8 design decisions: both add-ons under `src/aes_addons/`, structural/substantive triggers, generated `docs/generated/plan-review.md` Markdown + Mermaid preview, two-tier Brian-approved vs. `Agent Call` gate backed purely by committed repo truth, two-layer project glossary checked against shared AES vocabulary, declared active/skipped spectrum rungs in `lockstep.yaml`, dogfooded in `block` mode on canonical and `off` by default elsewhere)

Close the gap between upfront planning and Lockstep enforcement without rebuilding heavy Company Planning paperwork or bloating core (`<= 13,750` lines):
1. **Semantic Spectrum & two-layer glossary (`src/aes_addons/semantic_spectrum/semantic_spectrum.py`, PR 1):** Opt-in `addons.semantic-spectrum` (`off | warn | block`; `block` on canonical) validates declared spectrum rungs in `lockstep.yaml` (every skipped rung requires a 1-line reason; active rungs verify their required artifacts) and enforces deterministic glossary rules on `docs/model/glossary.yaml` against the shared AES base vocabulary (definitions, valid kinds, `source` provenance, no alias collisions, >=2-term `ambiguous_words`, no near-duplicates, no silently redefining shared AES terms, valid `links`). Optional `file_brief` glossary injection is deferred out of PR 1 to protect canonical's core line cap under `.importlinter` isolation.
2. **Human-Attention Review Packet & proportional two-tier gate (`src/aes_addons/semantic_spectrum/plan_review.py`, PR 2):** Opt-in `addons.plan-review` (`off | warn | block`; `block` on canonical) stays silent on tiny fixes and triggers only on structural or substantive changes (new governed behavior module, `model.c4` edit, `docs/model/glossary.yaml` edit, or authored diff `> require_plan_lines`). Projects one gitignored branch review page (`docs/generated/plan-review.md`, guarded read-only by `edit_guard.py` and marked `regenerable`) with a colorblind-safe diff-highlighted `model.c4` Mermaid diagram (blue `[ADDED]`, orange `[CHANGED]`, grey unchanged neighbor), glossary diff map, and two-tier provenance check purely from committed git files (`Source: Brian` / `DECISIONS.md` for Tier 1 structural/high-impact/open-decision changes; explicit reversible `Agent call:` block for Tier 2 confident reversible changes; zero separate local sign-off receipts).

### 2026-12-27 — Lean zero-daemon local feedback triage (`lockstep feedback` add-on & `agent-feedback.v1`)

- Status: accepted
- Governs: src/aes_addons/feedback_triage/, src/lockstep/cli.py, openspec/specs/feedback-triage/spec.md, lockstep.yaml
- Source: Brian, 2026-12-27: "ys" (approving the lean 3-part local Windows feedback loop after auditing 7-day Lockstep telemetry and retired WSL feedback systems)

Replace write-only historical feedback backlogs and retired WSL systemd daemons with a single offline, zero-daemon local feedback add-on (`src/aes_addons/feedback_triage/feedback_triage.py`, zero core line bloat):
1. **Telemetry catch vs. false-alarm triage (`review` / `label` / `digest`):** Scans Lockstep `hook-*.jsonl` and `ship` `planning-verdicts/*.jsonl` for non-pass events, separates runtime infrastructure errors from governance firings, folds last-write-wins verdicts from `~/.local/state/lockstep/verdicts.jsonl`, weights firing counts by occurrence, and flags `docs/GOAL.md` cut candidates (`0` catches across `>= 20` labeled firings or `> 30%` false alarms across `>= 5` labeled firings).
2. **Single provenanced local feedback queue (`agent-feedback.v1` in `~/.local/state/agent-feedback/events.jsonl`):** `log` requires non-empty `--evidence` (refusing unprovenanced noise) and `close` drains resolved items (`fixed | wontfix | kept`) so the open queue returns to zero.

### 2026-12-27 — Tier 1 developer-experience suite (`doctor`/`upgrade`, offline `plan-contract` thresholds & failure modes, and once-per-session `file_brief`)

- Status: accepted
- Governs: src/lockstep/guard_domain/, src/aes_addons/plan_fidelity/, src/lockstep/cli.py, lockstep.yaml, docs/architecture/model.c4
- Source: Brian, 2026-12-27: "ok lets do tier 1"

Add three high-leverage, strictly configurable behaviors (delivered as three 1-behavior PRs, budgeting `maintainability.max_prod_lines: 13600` under `total_mode: block`):
1. **`lockstep doctor` + `lockstep upgrade` (`src/lockstep/guard_domain/repo_doctor.py`):** Offline health diagnostic (config, active git hooks, editor hooks, pin alignment, host tools, plus optional `--online` ruleset check) and one-command pinned SHA updater so consumer repos never silently drift or lose hooks after moves/OS changes.
2. **Offline `plan-contract` failure modes & line threshold (`src/aes_addons/plan_fidelity/plan_contract.py`):** Split offline task-plan scaffolding/validation out of `plan_fidelity.py` (keeping every file `<500` lines and banning direct `yaml` imports), add optional `## Failure modes & controls` (`require_failure_modes: false` default), and add offline `require_plan_lines` thresholding so substantive branches prompt for an active task plan with zero LLM calls.
3. **Once-per-session per-file context handover (`src/lockstep/guard_domain/file_brief.py`):** Opt-in `guard.file_brief: on | off` (default `off`) that injects a short (`<= 600` UTF-8 byte) once-per-session reminder of governing `DECISIONS.md` titles and `Implements:` requirement titles on the first allowed edit of a governed file, keeping retired `guard.context_handover` retired.

### 2026-12-27 — Native `.githooks/` without `lefthook` and `uvx`-safe `ship` regeneration

- Status: accepted
- Governs: src/lockstep/guard_domain/init_repo.py, src/lockstep/ship_domain/ship_merge.py, template/.githooks/, copier.yml, pyproject.toml
- Source: Brian, 2026-12-27: "i approve step 1 then lets discuss step 2"

1. **Drop `lefthook` as a required hook runner:** Unsigned WinGet `lefthook.exe` is blocked by Windows Application Control policy (`WinError 4551`), and `lockstep pre-push` already replaced its shell loops. `template/.githooks/{pre-commit,post-commit,pre-push}` and `lockstep init` (`.githooks/pre-push` + automatic `core.hooksPath .githooks` when no custom hooks conflict) now run directly under git's built-in `sh` with zero third-party hook-runner binary and remove `ruamel.yaml` from runtime dependencies.
2. **`uvx`-safe `ship` regeneration fallback:** When `ship` runs on a brownfield consumer repository whose own `.venv` does not install `agentic-engineering-system` (e.g., `linguistic-core` invoking Lockstep via `uvx`), `ship_merge.py` falls back to `sys.executable -m lockstep.cli check project` instead of failing with `ModuleNotFoundError: No module named 'lockstep'`, while repositories that install `lockstep` locally still run `uv run python -m lockstep.cli check project`.

### 2026-12-26 — Strict 1-behavior decomposition, fine-grained `model.c4`, enforced shared plumbing, offline `ship`, and Option C core slimming

- Status: accepted
- Governs: docs/architecture/model.c4, docs/architecture/arc42.md, lockstep.yaml, src/lockstep/, src/aes_addons/, template/
- Source: Brian, 2026-12-26: "the user might not have thoguht of doign this but what would mater is that the ai caoding agent can", "even if it is unreabale for a human i feel like it would potentially be very helpful for ai coding agents, and also allows this the plans to be more rpgamatically checkable?", and "yeah, and make sure you have docuemtned our deicsions which i assuemd would be the first part"

Adopted from the 2026-12-26 multi-agent + Repomix + Muse Ember refactor assessment (6-PR dogfooded sequence):

1. **Keep strict `1 behavior = 1 spec = 1 file (<500 lines)` (no `_*.py` helper exemptions in governed domains):** AI coding agents decompose systems into clean sub-behaviors with clear contracts and tests (such as `shell_targets.py`). Overloaded 450–500-line files are resolved by decomposing them into real sub-behaviors and moving shared IO/parsing to `src/lockstep/plumbing/`, never by opening a private-helper backdoor.
2. **Enforce single-owner shared plumbing mechanically:** Centralize `lockstep.yaml` config snapshots (`config_io`), OpenSpec parsing, Markdown front-matter/summary extraction, and JSONL receipt storage in `src/lockstep/plumbing/`; surface the shared plumbing toolbox in `docs/INDEX.md`; and block direct `yaml` imports inside governed behavior folders via lint/architecture checks so agents cannot re-duplicate shared plumbing.
3. **Fine-grained behavior-level `model.c4` with human-zoomed views in `arc42.md`:** Upgrade `check_arch.py` so `model.c4` can declare both coarse subsystems and nested individual behavior modules without forbidding parent/child imports, turning the full behavior dependency graph into programmatically checked `.importlinter` contracts for AI agents while rendering readable zoomed views into `docs/architecture/arc42.md`.
4. **Keep `ship` 100% offline and deterministic:** Remove `plan-fidelity pre-push` from canonical's `lockstep.yaml` `ship.check` (keep `addons.plan-fidelity: {mode: warn}` opt-in on `pre-push` and manual CLI).
5. **Option C core slimming & Windows-native lean starter template:** Demote lean-`off` checks and `check_seams` into `src/aes_addons/` behind one unified check registry; retire `delivery_gate`, `ui_critic_gate`, and legacy `generated/` / `.code2check/` compatibility; consolidate `worktree-*` specs; align `template/` to Windows-native `profile: lean` (removing hardcoded 8-tool stacks, POSIX-only `ln -sfn` Makefile steps, and the default `3000`-line cap); and ratchet `maintainability.max_prod_lines` down after each shrinking PR.

### 2026-12-23 — Configurable `profile: lean | full`, live Projection Flow Map, ablation of redundant subsystems, and blocking core line cap

- Status: accepted
- Governs: lockstep.yaml, src/lockstep/plumbing/checks_config.py, src/lockstep/checks_domain/project_wiki.py, docs/INDEX.md, template/lockstep.yaml.jinja
- Source: Brian, 2026-12-23: "ok but with that being said i am fine doing some ablatio if thre is realys tuff we buitl that hoesnt prpvode vue or that we have excessive docuemtnation etc" and "i approve your recomemndations"

1. **Configurable `profile: lean | full` in `lockstep.yaml`:** Default canonical, `lockstep init`, and `template/` to `profile: lean` (running single-source-of-truth projections, `docs`, `arch`, and `layout` at `block` while turning heavy proposal/archive ceremony checks, `project.docstring_text`, and `planning.intent_check` off by default). Every stricter check remains one line away under `checks:` or via `profile: full` (omitting `profile:` defaults to `full` for backward compatibility).
2. **Retire redundant/parked subsystems:** Delete the 55 generated `docs/generated/wiki/*.md` capability pages (linking directly from `docs/INDEX.md` instead) and retire parked/unused subsystems (`plan_run`, `check_mutation`, `layout_scaffold`, `symbol_gate`, `project_graph`) while keeping `git log` as backup.
3. **Live Projection Flow Map in `docs/INDEX.md`:** Auto-generate a Mermaid flowchart and table showing every active single-source-of-truth projection and how specs, Python code (`src/`), tests (`tests/`), import rules (`.importlinter`), and generated docs connect.
4. **Blocking core size ceiling:** Flip canonical's `maintainability.total_mode` to `block` tightly above the measured core line count so future additions force simplification rather than silent growth.

### 2026-12-23 — Enforce standard `docs/` structure with `checks.docs: block` and move generated docs to `docs/INDEX.md` + `docs/generated/`

- Status: accepted
- Governs: docs/GOAL.md, docs/architecture/arc42.md, docs/architecture/model.c4, docs/decisions/DECISIONS.md, docs/REVIEW_BRIEF.md, src/lockstep/checks_domain/check_docs.py, src/lockstep/checks_domain/routing_index.py, template/
- Source: Brian, 2026-12-23: "ok do that" and "i turst your judgemnt on the best fromatting. but i dont udnerstnad why it is that i have to keep catching this myself"

1. **All generated documentation lives inside `docs/`:** Default routing front door moves to `docs/INDEX.md` and generated catalog lives at `docs/generated/files.md`, keeping documentation distinct from program runtime outputs while preserving backward-compatible legacy `generated/` detection (`generated_dir: generated` or existing `generated/` folder) for older consumer repos. Hand-written `docs/index.md` is retired (renamed to `docs/GUIDE.md` in `template/`) so `docs/INDEX.md` never collides on case-insensitive Windows/macOS filesystems.
2. **Enforce documentation standards as a configurable blocking check (`lockstep check docs`):** Set to `block` on canonical and fresh template copies (`off` by default when absent so legacy repos do not break unasked), with every sub-rule configurable in `lockstep.yaml` under `docs:`:
   - Required standard `docs/` files (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`), clean `docs/architecture/` (`arc42.md` + diagrams `*.c4`/`*.mmd`/`*.puml` only unless listed in `docs.architecture_allow_extra`), and clean `docs/decisions/` (`DECISIONS.md` only unless listed in `docs.decisions_allow_extra`).
   - Forbid hand-maintained `wiki/` in software repositories (`docs.repo_kind: software`, default; allowed only with `docs.repo_kind: research`).
   - Block broken relative Markdown links across `docs/`, `README.md`, and `AGENTS.md`.
   - Require a non-empty plain-English `Status:` line on governed 1-behavior Python modules.
3. **Human-readable grouped `docs/INDEX.md` and rendered architecture diagram:** Lead with Goal and `## Start Reading (Architecture & Decisions)` before behaviors, label every projected section and column with its source file, include the live Projection Flow Map, group behaviors by feature folder (core Lockstep first, optional add-ons after), and auto-project a visual Mermaid diagram from `model.c4` into Section 5 of `docs/architecture/arc42.md`.
4. **Canonical self-conformance:** Move `GOAL.md` to `docs/GOAL.md`, rename `lockstep.c4` to `model.c4`, consolidate earlier architecture prose into `docs/architecture/arc42.md`, fold legacy numbered ADRs into `docs/decisions/DECISIONS.md`, remove `wiki/` and legacy `generated/`, and enforce `checks.docs: block` on canonical itself.

### 2026-12-21 — Settled AES core loop, greenfield 1-behavior-per-file layout, and single routing front door

- Status: accepted
- Governs: docs/GOAL.md, docs/architecture/arc42.md, src/lockstep/checks_domain/routing_index.py, template/
- Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding"

Adopt one coherent, zero-rework core loop across canonical, the Copier template, `lockstep init`, and the AES direction plan:
1. **3-part core loop:** Normative specs (`openspec/specs/`) → deduplicated downward `Requirement text (generated):` docstrings (once per requirement per file) ↔ upward 1-to-1 docstring `Status:` (orientation only, with spec-change staleness flag; live commit-bound pass/fail stays in `lockstep status`, never committed inside generated docs or `.py` files) → committed `docs/INDEX.md` routing front door (`docs/generated/files.md` for per-file catalog).
2. **1-behavior = 1-spec = 1-code-file = 1-test-file + `contracts.py`:** Adopted across all 4 canonical behavior domains and shipped in `template/` so upward `Status:` maps cleanly 1-to-1; existing multi-file repositories degrade gracefully to per-capability page pointers.
3. **One home per document kind:** `docs/GOAL.md`, active-only `docs/planning/open-questions.json`, single living `docs/decisions/DECISIONS.md`, `docs/INDEX.md` + `docs/generated/`, and `wiki/` strictly optional for research/knowledge-synthesis repositories.
4. **Parked for later (zero rework when unparked):** standardizing `lockstep run-plan` hidden acceptance tests *(retired 2026-12-23 above)*, moving shared agent-harness add-ons into `src/aes_addons/`, auto-generated API contract pages, and retrofitting existing multi-file consumer repositories to 1-behavior-per-file.

### 2026-10-15 — Off-the-shelf documentation and planning stack

- Status: accepted
- Governs: copier.yml, template/
- Source: Brian, 2026-10-15: "we should use off the shelf stuff to accomplish the goals i was trying to handbuild previously" (moved from `code2-template` on 2026-11-21; Brian: "yes")

Use mature off-the-shelf tools for each governance job rather than hand-building replacements:
- **OpenSpec** owns requirements and executable scenarios (`openspec/specs/`, `openspec/changes/`).
- **arc42** structures the single architecture document (`docs/architecture/arc42.md`).
- **LikeC4** (`docs/architecture/model.c4`) owns the editable component boundary model, and **`import-linter`** enforces those boundaries on real Python imports (with a visual Mermaid diagram projected automatically into `arc42.md`).
- **Copier** (`copier.yml`, `template/`) creates and updates starter repositories (`copier copy` / `copier update`).
- **Lockstep** fills only the remaining gap: deterministically linking specs, code, tests, architecture contracts, and auto-generated navigation (`docs/INDEX.md`, `docs/generated/`).
- *Wrong when:* a repository has a requirement, scenario, or diagram arrow contradicted by code or tests while all checks pass, or checks become slow enough that agents skip them.

### 2026-10-10 — Truth lives where it is edited

- Status: accepted
- Governs: docs/architecture/arc42.md, docs/GOAL.md
- Source: Brian, 2026-10-10: "the source of truth should be at the place where the edits are made. for example if you put the summary of a file in the wiki, then when the agent goes and edits the file it doesnt know to update the wiki. but if you put the summary in the file then when the agent edits the file it sees that summary and updates it so the projection in the wiki stays up to date."

1. A fact about one artifact is authored inside that artifact (`description` front matter for a doc; module docstring and `Status:` line for code). Generated indexes and catalogs project from those files and never hold a second hand-written copy.
2. A rule governing many artifacts stays authored once (`openspec/specs/`) and is projected downward into each implementing site (`Requirement text (generated):`).
3. *Wrong when:* in a sample of 20 substantive edits, 3 or more leave the in-file summary wrong, or a fresh reader using a current generated index picks the wrong doc in 2 or more of 5 tries.

### 2026-09-26 — This repository is the canonical AES; Inside-Success AES is archived

- Status: accepted
- Governs: .agentic/repo.yaml, docs/GOAL.md
- Source: Brian, 2026-09-26: "ok i agree with that ... archive the non canonical version" (updated 2026-12-07: "i apprve all your recommendaitons on all 4 decisions")

1. `BrianMills2718/agentic-engineering-system-canonical` is the single authoritative AES repository. `Inside-Success/agentic-engineering-system` is archived read-only on GitHub (kept clonable at pinned commits for legacy consumers, never revived).
2. Useful ideas from the archived repository are harvested only when a real consumer need triggers them, never bulk-ported.
3. Adoption of Lockstep inside Inside Success repositories is decided per repository rather than forced globally.
4. *Wrong when:* months pass building governance machinery with no measured consumer benefit, or live dogfood counts show zero real catches and zero saved manual checks (which triggers cutting scope, not adding more machinery).

### 2026-09-22 — Modular product design through AES instead of a parallel platform

- Status: accepted
- Governs: docs/architecture/arc42.md#2-constraints
- Source: inferred by agent (Brian Mills 2026-09-22 integration instruction; no verbatim words recorded)

1. Adopt sufficient off-the-shelf tools and frameworks first, and apply ordinary modular engineering (`contracts.py`, clean package seams, committed `lockstep.yaml` policy settings) instead of building a parallel framework, standalone checklist service, or semantic translation layer.
2. Record key design choices inside existing OpenSpec proposals (which off-the-shelf tool is used, what stays shared vs. configurable, what stays local, and which checks verify it) without inventing extra paperwork forms.
3. Clean dependency boundaries and consumer-independent setup matter more than arbitrary adapter line-count targets; ordinary product acceptance and compatibility checks are sufficient without requiring synthetic A/B studies before shipping modular code.
4. Project-agnostic documentation methodology stays owned upstream by `wiki_methodology`.

### 2026-09-18 — Provider-independent verification and transitive evidence reuse

- Status: accepted
- Governs: openspec/specs/ship-merge/spec.md
- Source: inferred by agent (Brian Mills explicit repair approval, 2026-09-18; commit `dd171104e`; no verbatim words recorded)

1. Hosted CI (such as GitHub Actions) is optional infrastructure; runner availability, billing, or queue state is never a PASS or FAIL verdict. Local or authorized external execution is first-class proof.
2. Fresh verification binds to an exact clean Git revision, exact command, and exact verdict.
3. Prior test evidence may be reused only when the complete transitive executed subject is unchanged (directly executed code, transitively imported modules, tests, dependencies, configuration, tools, and material environment) — never from a hand-picked file list. If current output disagrees with prior evidence, repair and run fresh.
4. Passing automated checks never proves human utility; changed user-facing docs or UI still require direct live review.

## Ruled Out (Do Not Re-Propose Without New Evidence)

Before proposing an alternative architecture, tool, or shortcut, check this table. Do not re-propose a ruled-out
option unless you cite concrete new evidence that invalidates the recorded reason.

| Option | Why Ruled Out | Date | Source / Evidence |
| --- | --- | --- | --- |
| Exempting private `_*.py` helper files inside governed domain folders from `1 behavior = 1 spec = 1 file` | Creates a backdoor for agents to hide undocumented, un-diagrammed logic instead of decomposing real sub-behaviors or extracting shared IO into `src/lockstep/plumbing/` | 2026-12-26 | Brian, 2026-12-26 ("what would mater is that the ai caoding agent can") |
| Running LLM HTTP calls inside canonical's `ship.check` merge command | Contradicts `docs/GOAL.md` ("zero LLM calls inside `ship`"), introduces network/API-key dependence during merge, and warns when `OPENROUTER_API_KEY` is unset in Windows shells; `plan-fidelity` stays opt-in in `pre-push`/manual CLI | 2026-12-26 | Brian, 2026-12-26; `docs/GOAL.md`, `lockstep.yaml` |
| Auto-generating one `docs/generated/wiki/<cap>.md` page per capability | Duplicates links already in `docs/INDEX.md`, adds 50+ committed generated files, and bloats repo navigation; `docs/INDEX.md` links directly to the owning spec, code file, and test file | 2026-12-23 | Brian, 2026-12-23 ("i approve your recomemndations"); PR `#1298` |
| Report-only total production line cap (`maintainability.total_mode: report`) | Passive warnings never stop feature accumulation; canonical now enforces `total_mode: block` tightly above core size | 2026-12-23 | Brian, 2026-12-23; `lockstep.yaml` |
| Keeping separate numbered ADR files alongside `DECISIONS.md` | Creates competing filing systems, gaps in numbering, and stale links; `docs/decisions/DECISIONS.md` is the single living decision register (`git log` holds history) and `lockstep check docs` enforces clean `docs/decisions/` by default (`docs.decisions_allow_extra` opt-in for legacy repos) | 2026-12-23 | Brian, 2026-12-23; `src/lockstep/checks_domain/check_docs.py` |
| Keeping both `docs/index.md` and `docs/INDEX.md` in the same repo | Collides as the exact same file on case-insensitive Windows NTFS and macOS APFS filesystems, silently clobbering hand-written prose; `docs/INDEX.md` is the sole index in `docs/` (`docs/GUIDE.md` holds template workflow notes) | 2026-12-23 | Brian, 2026-12-23 ("ok do that"); PR `#1290` live Windows NTFS test |
| Top-level `generated/` folder for new repositories | Ambiguous with runtime program outputs; moving generated documentation into `docs/INDEX.md` + `docs/generated/` keeps all documentation inside `docs/` while keeping legacy `generated/` working for older consumers | 2026-12-23 | Brian, 2026-12-23 ("ok do that"); PR `#1290` |
| Live test pass/fail or commit hashes inside committed `docs/INDEX.md` or `.py` docstrings | Writing test results mutates the git tree hash, invalidating `.code2check/run.json` and causing infinite check churn; live pass/fail belongs in `lockstep status` or git-ignored build output | 2026-12-21 | Brian, 2026-12-21 ("i approve"); `src/lockstep/checks_domain/status_report.py`, `src/lockstep/checks_domain/project_wiki.py` |
| Hand-maintained synthesis `wiki/` as a code-navigation layer in software repositories | Violates "Truth lives where it is edited" (2026-10-10) and creates competing front doors; `wiki/` is forbidden in software repos (`docs.repo_kind: software`) and allowed only for personal research/knowledge-base repos (`docs.repo_kind: research`) | 2026-12-21 | Brian, 2026-12-21 & 2026-12-23; `src/lockstep/checks_domain/check_docs.py` |
| Merging `docs/GOAL.md` and `open-questions.json` into `docs/discovery.md` | Creates needless migration churn; `docs/GOAL.md` + active-only `open-questions.json` + `DECISIONS.md` already work cleanly with 1-behavior-per-file code layout | 2026-12-21 | Brian, 2026-12-21 ("i approve") |
| Company Planning merge gates and add-on (`src/aes_addons/company_planning/`) | Zero active consumers enabled `planning.gate` or `one_page_plans`; heavy paperwork with no measured catch lift | 2026-12-11 | PR `#1277`; AES direction plan §3 |
| Environment-variable overrides for repository policy (`PCW_MODE`, `SHIP_ACCEPT_RERUN`) | Silent environment overrides defeat committed, reviewable enforcement; all check/guard modes live in committed `lockstep.yaml` | 2026-12-10 | PR `#1271`; `docs/architecture/arc42.md` §8 |
| Legacy 2026 prototype engine (`.aes/`, `cog`, `pcw`) on `main` | Retired behind tag `v0.1.0` after collapsing under maintenance weight; replaced by Lockstep + OpenSpec + LikeC4 + `ship` | 2026-12-05 | Tag `v0.1.0` (`df14b9e04`); AES direction plan §3 |
| StrictDoc, Doorstop, or sphinx-needs for requirements | Creates a second requirements store beside OpenSpec | 2026-10-15 | Brian, 2026-10-15 (formerly ADR 0015) |
| Structurizr for C4 architecture enforcement | Enforces C4 rules but requires JVM or Docker; runner-up to LikeC4 | 2026-10-15 | Brian, 2026-10-15 (formerly ADR 0015) |
| Hand-written Mermaid diagrams as architecture source of truth | No enforceable import model behind the picture; Mermaid is auto-projected *from* `model.c4` instead | 2026-10-15 | Brian, 2026-10-15 & 2026-12-23 (formerly ADR 0015; PR `#1293`) |
| `cookiecutter` for starter repositories | Cannot cleanly run `update` to carry template changes into existing repositories (unlike Copier) | 2026-10-15 | Brian, 2026-10-15 (formerly ADR 0015) |
| `erdantic` entity diagrams | Deferred; requires Graphviz system libraries and no repository needs it yet | 2026-10-15 | Brian, 2026-10-15 (formerly ADR 0015) |
