## Why

The 15,000-line total budget blocked unrelated merges (core sat at 14,999 lines on 2026-12-10) while saying nothing
about whether a coding agent can read a file. Brian chose "Option B" on 2026-12-10: the total stops blocking and only
reports. This is the first of two changes: it makes the total report by default. The second adds the rules that block
instead (a file too big for one read, functions nothing uses) and per-file size estimates.

## Verbatim request

"Option B" (Brian, 2026-12-10: the total-size budget stops blocking merges and only reports; `ship` blocks any core
file too big for one read by a coding agent and functions nothing uses).

## What Changes

- `maintainability.total_mode` (`report` default, or `block`): `ship` prints the core total, its base and its growth
  on every run; the `max_prod_lines` total and add-on budgets refuse only under `block`. The banned evaluation-file
  rule keeps blocking. AES's own `lockstep.yaml` sets `total_mode: report`.
- Removes `shell_targets.shell_write_words` and its private helper, which only tests used (the second change's
  unused-function rule would report it).

## Shortcuts / Left Out

- Split in two because the installed `ship` still enforces the old blocking total: this change is small enough to
  fit under the cap, and the second change lands once this one's code runs `ship`.
- `lockstep check maintainability` (run by `make check`) still treats an exceeded budget as a failure; the second
  change makes it follow `total_mode` too.

## Capabilities

### Modified Capabilities

- `ship`: the total budget reports by default and is printed on every run.

## Prior art

Decision: modify. The existing sprawl gate (`ship_sprawl.py`, Policy `anti-sprawl-repo-budgets`) keeps its counting,
settings source and base comparison; only the outcome of an exceeded budget changes.

## Impact

`src/lockstep/ship_sprawl.py`, `src/lockstep/checks/config.py`, `src/lockstep/shell_targets.py`, `lockstep.yaml`,
their tests.
