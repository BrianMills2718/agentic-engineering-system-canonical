## Why

Measured from `~/code2/.ship-logs` (2026-10-24 to 2026-12-09): the merge check took about 114 of ship's 153 hours; the
median check took 16 s but the slowest 10% took over 150 s, and 79 runs over 10 minutes took 26 hours. Nothing told an
author which step of a slow check was the slow one, and nothing marked a check as too slow. This change gives every
repository a time budget for its merge check and makes an overrun name the slow steps.

## Verbatim request

"Give each repository a time budget for its merge check. Anything slower is a bug to fix." and "'Enforced' here means
a check in ship plus a test proving it fires on a known-bad case." (Brian, approved 2026-12-09; brief from the AES design
session, plan `aes-config/docs/plans/aes-direction.md`, open question 7.)

## What Changes

- `ship` streams the check's output and stamps each line with its arrival time (`ship_budget.py`).
- `ship.check_budget` in `lockstep.yaml` (`seconds`, default 120; `mode` `off`/`report`/`block`, default `report`) is read from
  the default branch, so a branch cannot loosen its own budget.
- An overrun prints and logs `ship: check budget exceeded: ...` with the three longest silent gaps and the output line
  before each (the step that was running). `report` lets the merge go on; `block` refuses a passing-but-slow check and
  does not record its pass.

## Shortcuts / Left Out

- Default mode is `report`, not `block`: blocking a merge whose check passed only because it was slow is a new refusal
  and is each repository's committed choice (`mode: block`), not a default. Decided by the agent; veto by setting the
  default in `ship_budget.py`.
- Step names come from output gaps, so a check that prints nothing reports one unnamed gap. No per-command profiler.
- Cached passes (tree already checked) take no time and are not reported.

## Capabilities

### Modified Capabilities

- `ship`: the check time budget and slow-step report.

## Prior art

Decision: adopt the idea, write the small part. `pytest --durations` and `make --debug` name slow tests or targets but only
for one tool; the repositories' checks mix make, pytest, vitest, mypy and shell, so only the output stream is common to
all. The setting follows the existing default-branch-read pattern (`planning_setting`, `maintainability.max_prod_lines`).

## Impact

`src/lockstep/ship.py`, `src/lockstep/ship_budget.py`, `lockstep.yaml`, `tests/test_ship_budget.py`.
