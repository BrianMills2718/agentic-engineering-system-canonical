## ADDED Requirements

### Requirement: Ship confirms the prior-art record came before the change's code

After Lockstep's prior-art check passes, `ship` SHALL refuse the merge (inside the same `checks.prior-art` gate, so `warn` warns and `off` skips) when a change in the merge that needs a record had its record first committed later than the first non-merge commit in the merge (merge base to HEAD) that touches a code file (as the edit hook defines it). The record is present at a commit when `prior-art.json` exists in the change's folder (unarchived, or archived as `openspec/changes/archive/<date>-<name>/`) or its `proposal.md` has a `## Prior art` section naming a decision. A record present at the merge base, or first committed in the same commit as the first code change, SHALL pass. The refusal SHALL name the change and both commits.

Source: Brian, 2026-12-08, "2 i aprpve": "Ship should then only confirm the record exists and was committed before the first code commit of that change" (rule source Brian, 2026-11-17, Policy `prior-art-per-feature`). Checking presence rather than the full schema at each commit was inferred by agent: the full check still runs on the final tree.

#### Scenario: A record committed after the code is refused

- **GIVEN** a branch whose first commit changes `src/app.py` and whose later commit adds the change with its record
- **WHEN** `ship` runs with `checks.prior-art` unset
- **THEN** it refuses with nothing pushed, naming the change and both commits

#### Scenario: A record committed first or with the code merges

- **GIVEN** a branch whose record is committed before, or in the same commit as, its first code change
- **WHEN** the ordering check runs
- **THEN** it finds nothing wrong
