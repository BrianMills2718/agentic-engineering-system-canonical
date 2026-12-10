# ship chooses the repository's own check

`ship --check CMD` lets the merging agent pick any check command, so an agent can merge with a weaker check than
the repository's own (measured 2026-12-09: 67 of 199 recent merges passed their own `--check`). This is step (a)
of the rollout in `aes-config/docs/plans/aes-direction.md` (open question 6, "step 0"), plus the log record that
step (c) replays.

What changes: when `--check` is not given, `ship` takes the check from `ship.check` in `lockstep.yaml` on the
default branch at `origin`, else `make check` when the Makefile has a `check` target, else refuses with nothing
pushed. When `--check` is given and differs, `ship.check_override` (`off`, `warn` or `block`, default `warn`)
decides: `block` refuses. Every run records which check ran and where it came from.

Source: Brian, 2026-12-09, agreement to the build order in the plan above (rollout step (a), logging for step (c)).

## Prior art

Decision: modify

Modify `ship_budget`'s pattern of reading `ship.*` settings from the default branch (`_on_default_branch`) and
`record_gate_verdict` (add optional extra fields); add one small module for the choice.

Candidates evaluated:

- A branch-protection / required-status-check on GitHub: rejected, the repository's check is local (decision 0008).
- An environment-variable skip or allow-list of flags: rejected, "enforced" means a committed, configurable refusal.

## Verbatim request

"Build the first part of closing a merge-gate hole in `ship` ... This task is rollout step (a) only, plus logging that step (c) will need." (Brian's agreed build order, 2026-12-09, aes-direction.md open question 6.)

## Shortcuts / Left Out

- Rollout steps (b) (committing `ship.check` in every consumer repository), (c) (replaying past logs) and (d) (flipping the default to `block`) are not done here.
- The Makefile `check` target is read from the branch's working tree, not the default branch; a branch can still edit what `make check` runs. Only the committed `ship.check` and `ship.check_override` are default-branch-only.
