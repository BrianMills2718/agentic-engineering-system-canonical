# Let a lockstep.yaml-only change repair a malformed default-branch budget

With a malformed `ship.check_budget` on the default branch, every `ship` refuses, including the change
that fixes it. Add a narrow repair path, the same pattern as "a plan repair is never refused": when the
default branch's value is malformed, the branch's value is valid and the change touches only
`lockstep.yaml`, `ship` accepts it and enforces the branch's valid value for that one merge. Any other
change stays refused. No bypass switch.

Source: aes_20261209 session request, 2026-12-09 ("add a repair path ... Any other change stays refused. Requirement plus a test with the known-bad main value. No bypass switch.")

## Prior art

Decision: modify

Modify `ship_budget.report_budget`, following the existing plan-repair pattern in `ship` (a branch that only repairs the plan is never refused for the plan gate).

Candidates evaluated:

- ship's plan-repair exemption — reused as the pattern: refuse everything except the narrow change that fixes the broken setting.
- A bypass environment variable or flag — rejected by the requester and by the workspace rule that enforcement is never skipped by an environment switch.
- Letting any branch value apply when the default branch's is bad — rejected: it would let an unrelated change merge unchecked while main is broken.
