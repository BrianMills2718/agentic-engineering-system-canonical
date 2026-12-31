# Task Plan

## Verbatim request

"well i want ot pln allt his out using aes and more improtnly improve aes in th same way that i focus on these compounding capabilties aes is i think the most improtant core of thi tht i am alwya more itnreed inimrpvoing th eproces thn any one proejct ... i aprpvoe" (3 compounding AES Canonical improvements: `lockstep doctor` `remote-backup` & `gate-drift`, Windows `python -m` template hooks, and opt-in `require_code_vs_agent` in `plan-contract`.)

## Deliverables

- Add offline `remote-backup` (flags local-only repos missing `origin`) and `gate-drift` (flags `guard.spec_first`, `checks.docs`, or `trace.untraced_modules` left `off` when `src/` or `openspec/specs/` exists) checks to `src/lockstep/guard_domain/repo_doctor.py` and `openspec/specs/repo-doctor/spec.md`.
- Switch `template/.githooks/pre-push` and `template/lockstep.yaml.jinja` `ship.check` to `uv run python -m ...` so Windows Smart App Control (`os error 4551`) does not block `.venv/Scripts/*.exe` shims on fresh worktrees.
- Add opt-in `require_code_vs_agent: bool` and `## Code vs. Agent Boundaries` scaffolding/validation to `src/aes_addons/plan_fidelity/plan_contract.py` and `openspec/specs/plan-contract/spec.md`.
- Add positive and negative-control tests in `tests/guard/test_repo_doctor.py` and `tests/aes_addons/test_plan_contract.py`, verify with `lockstep.plumbing.verify`, run `publish-checker`, and ship to `main`.

## Shortcuts / Left Out

- `remote-backup` and `gate-drift` emit `WARN` (not `FAIL`) so fresh offline `git init` repos and existing doctor tests stay non-blocking while surfacing actionable recovery commands.
- Upgrading consumer repos to adopt the new pin and planning `claim-extraction` Slices 1–3 follow in the next step after this PR merges.

## Failure modes & controls

- Core line cap (`13,750`) exceeded: controlled by keeping `repo_doctor.py` additions compact (~21 lines) and putting `require_code_vs_agent` in `src/aes_addons/plan_fidelity/`.
- Existing doctor tests breaking on temp repos without an `origin` remote: controlled by reporting `WARN` (exit `0`) for `remote-backup` and `gate-drift`, verified by `test_repo_doctor.py`.

## Code vs. Agent Boundaries

- **Programmatic (Hard Boundary):** Git remote lookup (`remote-backup`), `lockstep.yaml` gate inspection (`gate-drift`), `python -m` hook invocation, and offline Markdown section validation (`require_code_vs_agent`) — zero LLM calls.
- **Agentic:** Authoring the substantive `## Code vs. Agent Boundaries` placement analysis for each project's task plan.

## Decision

- Source: Brian, 2026-12-30: "i aprpvoe".
