# ship Delta Specification

## REMOVED Requirements

### Requirement: Merge only the commit whose check passed
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Prepare a fresh worktree's environment before the check
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Skip a check that already passed on the same tree
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Keep its own lane when the caller still needs it
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Merge with a method the repository allows
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Limit how many checks run at once
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Refuse a merge whose OpenSpec change lacks a prior-art record
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Rebase a branch that is behind the default branch before checking it
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Refuse a branch whose hidden acceptance run failed or is out of date
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Install ship as a command from the public repository
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Regenerate a status-page conflict and rerun hidden tests after ship's own rebase
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: The project graph is named in lockstep.yaml
**Reason**: Split from mega-spec `ship` into 1-behavior spec `project-graph`.
**Migration**: See `openspec/specs/project-graph/spec.md`.

### Requirement: Publish only commits a privacy check read
**Reason**: Split from mega-spec `ship` into 1-behavior spec `privacy-gate`.
**Migration**: See `openspec/specs/privacy-gate/spec.md`.

### Requirement: Route gh by repository owner
**Reason**: Split from mega-spec `ship` into 1-behavior spec `privacy-gate`.
**Migration**: See `openspec/specs/privacy-gate/spec.md`.

### Requirement: Do not delete the caller's live working directory
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: A departure report compares the change with its plan
**Reason**: Split from mega-spec `ship` into 1-behavior spec `plan-run`.
**Migration**: See `openspec/specs/plan-run/spec.md`.

### Requirement: Hidden acceptance tests are written before and run after implementation
**Reason**: Split from mega-spec `ship` into 1-behavior spec `plan-run`.
**Migration**: See `openspec/specs/plan-run/spec.md`.

### Requirement: One driver runs a plan with Claude or Codex
**Reason**: Split from mega-spec `ship` into 1-behavior spec `plan-run`.
**Migration**: See `openspec/specs/plan-run/spec.md`.

### Requirement: The agents are told to lay out the planned files
**Reason**: Split from mega-spec `ship` into 1-behavior spec `plan-run`.
**Migration**: See `openspec/specs/plan-run/spec.md`.

### Requirement: A change that adds a requirement carries a prior-art record
**Reason**: Split from mega-spec `ship` into 1-behavior spec `prior-art`.
**Migration**: See `openspec/specs/prior-art/spec.md`.

### Requirement: A candidate cannot be left undecided and the decision must follow from the candidates
**Reason**: Split from mega-spec `ship` into 1-behavior spec `prior-art`.
**Migration**: See `openspec/specs/prior-art/spec.md`.

### Requirement: Only a change that adds a requirement, from the start date, needs a record
**Reason**: Split from mega-spec `ship` into 1-behavior spec `prior-art`.
**Migration**: See `openspec/specs/prior-art/spec.md`.

### Requirement: Ship prior-art gate obeys checks.prior-art from the default branch
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-merge`.
**Migration**: See `openspec/specs/ship-merge/spec.md`.

### Requirement: Enforce max_prod_lines repository budget before running the check
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-sprawl`.
**Migration**: See `openspec/specs/ship-sprawl/spec.md`.

### Requirement: Refuse newly added evaluation or benchmark harnesses under src
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-sprawl`.
**Migration**: See `openspec/specs/ship-sprawl/spec.md`.

### Requirement: Run fast checks on a separate lane for doc-only branches
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-fast-lane`.
**Migration**: See `openspec/specs/ship-fast-lane/spec.md`.

### Requirement: Retry transient base-branch-modified merge races
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-fast-lane`.
**Migration**: See `openspec/specs/ship-fast-lane/spec.md`.

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-fast-lane`.
**Migration**: See `openspec/specs/ship-fast-lane/spec.md`.

### Requirement: Gate ship checks on memory admission and cap pytest xdist auto workers
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-fast-lane`.
**Migration**: See `openspec/specs/ship-fast-lane/spec.md`.

### Requirement: Enforce criteria delivery evidence and report row counts in ship
**Reason**: Split from mega-spec `ship` into 1-behavior spec `delivery-gate`.
**Migration**: See `openspec/specs/delivery-gate/spec.md`.

### Requirement: Opt-in pre-implementation intent-alignment check in ship
**Reason**: Split from mega-spec `ship` into 1-behavior spec `intent-gate`.
**Migration**: See `openspec/specs/intent-gate/spec.md`.

### Requirement: Rebase and recheck when the default branch moves during the check
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-fast-lane`.
**Migration**: See `openspec/specs/ship-fast-lane/spec.md`.

### Requirement: Enforce SHA-bound Cold-Start UX Critic receipt for structural UI changes
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ui-critic-gate`.
**Migration**: See `openspec/specs/ui-critic-gate/spec.md`.

### Requirement: Ship runs the deletion guards against the merge base
**Reason**: Split from mega-spec `ship` into 1-behavior spec `contract-lock`.
**Migration**: See `openspec/specs/contract-lock/spec.md`.

### Requirement: Lock applies only when contract tests exist
**Reason**: Split from mega-spec `ship` into 1-behavior spec `contract-lock`.
**Migration**: See `openspec/specs/contract-lock/spec.md`.

### Requirement: New contract tests and stronger assertions pass
**Reason**: Split from mega-spec `ship` into 1-behavior spec `contract-lock`.
**Migration**: See `openspec/specs/contract-lock/spec.md`.

### Requirement: Deleting or weakening a contract test requires dated approval
**Reason**: Split from mega-spec `ship` into 1-behavior spec `contract-lock`.
**Migration**: See `openspec/specs/contract-lock/spec.md`.

### Requirement: Coverage is opted into for each list
**Reason**: Split from mega-spec `ship` into 1-behavior spec `criteria-coverage`.
**Migration**: See `openspec/specs/criteria-coverage/spec.md`.

### Requirement: Every listed item has a written requirement or an approved cut
**Reason**: Split from mega-spec `ship` into 1-behavior spec `criteria-coverage`.
**Migration**: See `openspec/specs/criteria-coverage/spec.md`.

### Requirement: A recorded item is not dropped or reworded silently
**Reason**: Split from mega-spec `ship` into 1-behavior spec `criteria-coverage`.
**Migration**: See `openspec/specs/criteria-coverage/spec.md`.

### Requirement: Report a merge check that overruns its time budget and name its slow steps
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-budget`.
**Migration**: See `openspec/specs/ship-budget/spec.md`.

### Requirement: Refuse a malformed check budget at the merge that adds it
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-budget`.
**Migration**: See `openspec/specs/ship-budget/spec.md`.

### Requirement: A lockstep.yaml-only change may repair a malformed default-branch check budget
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-budget`.
**Migration**: See `openspec/specs/ship-budget/spec.md`.

### Requirement: ship chooses the repository's own check
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-check-choice`.
**Migration**: See `openspec/specs/ship-check-choice/spec.md`.

### Requirement: A check flag that differs from the repository's check follows ship.check_override
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-check-choice`.
**Migration**: See `openspec/specs/ship-check-choice/spec.md`.

### Requirement: Every ship run records which check it used
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-check-choice`.
**Migration**: See `openspec/specs/ship-check-choice/spec.md`.

### Requirement: Ship regenerates stale generated pages before the check
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-regen`.
**Migration**: See `openspec/specs/ship-regen/spec.md`.

### Requirement: Refuse a production file too big for one read
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-sprawl`.
**Migration**: See `openspec/specs/ship-sprawl/spec.md`.

### Requirement: Refuse functions nothing uses
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-sprawl`.
**Migration**: See `openspec/specs/ship-sprawl/spec.md`.

### Requirement: Report files over their size estimate
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-sprawl`.
**Migration**: See `openspec/specs/ship-sprawl/spec.md`.

### Requirement: ship posts a commit status on the checked commit
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-status`.
**Migration**: See `openspec/specs/ship-status/spec.md`.

### Requirement: A command sets the ship ruleset on a repository
**Reason**: Split from mega-spec `ship` into 1-behavior spec `ship-status`.
**Migration**: See `openspec/specs/ship-status/spec.md`.
