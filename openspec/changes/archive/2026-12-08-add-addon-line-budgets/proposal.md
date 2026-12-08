## Why

Brian's harness plan of 2026-12-08 (`aes-config` `docs/plans/aes-core-and-add-ons.md`, step 1) makes AES a small
core plus switchable add-ons under `src/aes_addons/`. Add-ons must not eat the core's 15,000-line budget, and the
core budget must not let add-ons grow without limit. This change lands the budget rule first, alone, so the merge
gate that checks the add-on pull request already knows the rule from the default branch.

## Verbatim request

"Make ship_sprawl count `src/aes_addons/` outside the core's 15,000 budget and give each add-on folder its own cap
(default 2,500 production lines, settable), so add-ons cannot bloat core." (Brian's task brief, 2026-12-08, harness
plan step 1.)

## What Changes

- `ship` (`ship_sprawl`) and `lockstep check maintainability`: an optional `maintainability.addons` setting
  (`root`, `max_prod_lines` default 2,500, per-folder `caps`) counts each sub-folder of the root alone, outside
  `max_prod_lines`. Files directly in the root still count as core.
- Both budgets are read from one `lockstep.yaml`: the default branch's when it sets either, else `HEAD`'s at initial
  adoption. A feature branch therefore cannot declare its own add-on folder to move core code out of the budget.
- Invalid `addons` values (root not relative or less than two levels deep, non-positive limits) exit 2.
- AES's `lockstep.yaml` sets `addons: {root: src/aes_addons, max_prod_lines: 2500}`.
- `lockstep check test-first`: the base-tree pytest run drops the current tree's paths from `sys.path`, so an
  editable install cannot leak new packages into the "before" run.

## Shortcuts / Left Out

- No generic add-on loader or registry: the budget only needs a folder root. A loader waits for a second add-on.
- Add-on code is counted per folder only; no cross-add-on total cap (none was asked for).
- The test-first `sys.path` fix has no dedicated regression test; the existing test-first tests cover the base run.

## Capabilities

### Modified Capabilities

- `ship`: add-on line budgets in the `max_prod_lines` gate.
- `lockstep-checks`: add-on line budgets in `lockstep check maintainability`.

## Prior art

Decision: modify. The existing `maintainability.max_prod_lines` gate (`ship_sprawl.py`, Policy
`anti-sprawl-repo-budgets`) already counts production lines per tree and reads the budget from the default branch;
the add-on budget reuses its counter and its default-branch rule and only splits the count by folder. Off-the-shelf
line counters (`cloc`, `radon raw`) count lines but have no merge-base comparison or per-folder budgets.

## Impact

`src/lockstep/ship_sprawl.py`, `src/lockstep/checks/{config,maintainability,cli,test_first}.py`, `lockstep.yaml`,
their tests.
