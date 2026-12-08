## Why

A history backtest on 2026-12-08 found that the two deletion guards (the contract lock, which refuses deleting or
weakening a user-visible contract test, and criteria coverage, which refuses dropping a listed requirement) run only
as lefthook commit hooks from `code2-workspace`. A repository without lefthook, or a commit made with `--no-verify`,
skips them, and `ship` merges the result. Brian approved fixing this on 2026-12-08 ("go").

## What Changes

- Move `contract_lock.py` and `criteria_coverage.py` from `code2-workspace/scripts/` into `src/lockstep/` (standard
  library only, as before), callable as `lockstep contract-lock` and `lockstep criteria-coverage`.
- Both guards exit 2 when `--base` names a revision that does not resolve, instead of passing.
- `ship` runs both guards against the merge base before the check, refusing on exit 1, on exit 2, and when it cannot
  find a merge base. There is no `checks.` setting to turn this off: a deletion guard that can be switched off per
  repository protects nothing.
- `code2-workspace` then points its shared commit hooks at the lockstep copies and removes its own (separate pull
  request in that repository).

## Verbatim request

Brian, 2026-12-08: "go", answering: "`ship` runs the deletion checks at merge time, not only at commit time ... Say
"go" for those two fixes and I'll do them."

## Shortcuts / Left Out

- The guards still trust a `CONTRACT-CHANGE` quote as written; nothing checks it against what Brian said (existing gap).
- No `checks:` off switch and no planning-verdict record for this gate; the ship log carries its result.
- `code2-workspace` switches its commit hooks to `lockstep contract-lock` / `lockstep criteria-coverage` and removes
  its copies in its own pull request after this merges.

## Prior art

Decision: modify. Candidates: `prior_art.py`, moved from `code2-workspace` into `src/lockstep/` on 2026-11-20 so ship
needs no private checkout, is the pattern this follows; `delivery_gate.py` already reads `criteria-list.json` in ship
but checks delivery evidence for built rows, a different question from whether a row was dropped, so it is not
extended. Off-the-shelf merge gates (GitHub branch protection, required status checks) need hosted CI, which this
workspace does not use (Decision 0008).

## Impact

- `src/lockstep/contract_lock.py`, `src/lockstep/criteria_coverage.py`, `src/lockstep/deletion_guards.py` (new),
  `src/lockstep/ship.py`, `src/lockstep/cli.py`, `lockstep.yaml`, tests.
- Consumers get the gate when their pinned lockstep moves past this commit.
