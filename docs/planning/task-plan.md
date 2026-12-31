# Task Plan

## Verbatim request

Fix the reproduced AES assessment bugs as part of all four harness-review workstreams (Brian, 2026-12-31: "yes do this ... all four workstreams"): unify branch task-plan evaluation across early planning and pre-push checks, qualify mixed-reason clusters in feedback triage, prune closed items from open-questions.json, and slim AGENTS.md startup instructions.

## Deliverables

- Add `evaluate_branch_plan` in `src/aes_addons/plan_fidelity/plan_contract.py` and call it from both `_run_offline_gate` and `src/aes_addons/semantic_spectrum/plan_workflow.py` so early planning and pre-push agree on small incomplete plans and opt-in `require_code_vs_agent` checks.
- Track `distinct_samples`, `groups`, and `mixed_reason_groups` in `src/aes_addons/feedback_triage/feedback_triage.py` so mixed failure reasons are never overstated as homogeneous catches.
- Prune already-closed items (`Q59`, `Q71`, `Q72`) from `docs/planning/open-questions.json` (preserving still-open `Q25` and parked `Q73`) and slim `AGENTS.md` startup guidance to start with `.project-brain/now.md` or `docs/INDEX.md`.
- Add offline regression tests covering early-planning/pre-push parity and mixed-reason triage clusters.

## Shortcuts / Left Out

- None; cross-repo workspace `md_file_cap.py` and global rules/skills/hooks are handled in their owning repositories (`code2-workspace` and `agent-skills`).

## Failure modes & controls

- Divergence between early planning and pre-push callers -> prevented by single shared `evaluate_branch_plan` + parity regression test across 3 cases.
- Accidental deletion of open questions -> prevented by keeping `Q25` and parked `Q73` and refreshing projected `docs/INDEX.md` and `docs/REVIEW_BRIEF.md`.

## Code vs. Agent Boundaries

- Programmatic (Hard Boundary): offline branch-plan evaluation and feedback cluster counting stay deterministic in `plan_contract.py` and `feedback_triage.py`.
- Agentic: choosing which governing docs to read on demand in `AGENTS.md`.

## Authority

Agent call:
- confidence: high
- reversible: true
- reason: Surgical internal deduplication and bug fixes explicitly authorized by Brian (2026-12-31) with full offline test coverage.
