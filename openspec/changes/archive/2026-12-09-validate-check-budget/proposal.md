# Refuse a malformed check budget where it is added

A `ship.check_budget` in `lockstep.yaml` was only read from the default branch, so a malformed value
reached the default branch unchecked and then made every later `ship` refuse. Validate the branch's own
value when it is shipped, so a malformed one is refused at its own merge. Refusing stays the rule (no
fall back to report mode), and the refusal names the key and the expected shape.

Source: aes_20261209 session request, 2026-12-09 ("do NOT fall back to report mode ... validate the budget block when a change edits lockstep.yaml ... refuse with a message naming the key and the expected shape ... test with a known-bad example")

## Prior art

Decision: modify

Modify `ship_budget.report_budget` and `parse_budget`, which already parse and refuse a bad value read from the default branch; apply the same parser to the branch's own file.

Candidates evaluated:

- `lockstep.yaml` JSON-schema validation — rejected: the file has no schema today and the budget parser already carries the rules and messages.
- Falling back to report mode on a bad value — rejected by the requester: it is fail-open and contradicts "enforced means a check that blocks".
