# Task Plan

## Verbatim request

"i am fine with this ... Subtract first (retire dead plan-fidelity LLM code, collapse redundant planning commands, stop maintaining duplicate per-change planning files) so complexity drops immediately."

## Deliverables

- Delete dead LLM HTTP verifier (`src/aes_addons/plan_fidelity/plan_fidelity.py`, `openspec/specs/plan-fidelity/spec.md`, `tests/aes_addons/test_plan_fidelity.py`) while keeping offline `plan_contract.py` (`init`, `check-plan`, `check`, `pre-push`, `require_plan_lines`) 100% compatible with existing consumer `lockstep.yaml` files.
- Remove unused LLM transport settings (`model`, `api_base`, `api_key_env`, `timeout_seconds`, `max_diff_chars`) from `plan_contract.py` and reject them cleanly as unknown keys.
- Unify `verify.py` (`_check_format`) to run `lockstep planning check` once instead of invoking `spectrum check` and `plan-review check` separately.
- Add an optional `## Output & Scale Check` placeholder to `plan_contract.cmd_init`.

## Shortcuts / Left Out

- Locked spec-example table + Before/After output-proof loop (`spec_examples`, `check_trace`, `plan_review`) lands immediately in Phase 2 (PR 2) right after this subtraction PR merges.

## Failure modes & controls

- Breaking consumer repos whose `lockstep.yaml` declares `addons.plan-fidelity: {mode: off, require_plan_lines: 60}`: controlled by retaining the `addons.plan-fidelity` key and offline `plan_contract.py` entrypoint, verified by `test_plan_contract.py` and `test_plan_workflow.py`.

## Decision

- Source: Brian, 2026-12-30: "i am fine with this ... Subtract first (retire dead plan-fidelity LLM code, collapse redundant planning commands)" (recorded in `docs/decisions/DECISIONS.md`).
