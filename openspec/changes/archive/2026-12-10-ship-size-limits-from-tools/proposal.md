## Why

The 15,000-line total budget blocked unrelated merges (core sat at 14,998 lines on 2026-12-10) while saying nothing
about whether a coding agent can actually read a file. Brian chose "Option B" on 2026-12-10: the total stops blocking
and only reports; `ship` instead blocks the two things that hurt agents directly, a core file too big for one read and
a function nothing uses. The same day he added the idea of per-file size estimates, so the expected size of each file
and of the whole repository is written down and sprawl shows up against it.

## Verbatim request

"Option B" (Brian, 2026-12-10: the total-size budget stops blocking merges and only reports; `ship` blocks any core
file too big for one read by a coding agent and functions nothing uses). And: "estimating up front for each
file/behavior how many lines of code it will be ... valuable for properly splitting behaviors into sizes that a coding
agent can read in one read tool call and would provide an approximate for the amount of code the repo should have
when done which could help flag when the repo was sprawling" (Brian, 2026-12-10).

## What Changes

- `maintainability.total_mode` (`report` default, or `block`): the `max_prod_lines` total and add-on budgets are
  printed on every `ship` run (total, base, growth) and refuse only under `block`. `lockstep check maintainability`
  follows the same setting. The banned evaluation-file rule keeps blocking.
- `maintainability.max_file_bytes` with `maintainability.file_mode` (`block` default, `report`, `off`): `ship` refuses
  a production `.py` file over the byte limit that the branch grew; a file already over that the branch did not grow
  is reported. AES sets 80,000 (the read tool's 25,000-token cap at about 4 bytes per token, minus headroom; the plan
  `aes-config/docs/plans/aes-direction.md`, "Size limits come from the tools").
- `maintainability.unused_mode` (`block`, `report` default, `off`): `ship` refuses a top-level function or class in
  production code that no word in `src/`, `scripts/`, `template/` or `pyproject.toml` names outside its own
  definition, when the branch added it or removed its last use. Already-unused names are reported. AES sets `block`.
- Layout rows may carry `size_estimate: <lines>`; `ship` prints the sum of estimates next to the actual total, reports
  each touched file over `estimate_ratio` (default 1.5) times its estimate, and reports an estimate too big for one
  read as "plan a split". Report only.
- Removes `shell_targets.shell_write_words` and its private helper, which only tests used.

## Shortcuts / Left Out

- The unused check counts words, not resolved references: a name mentioned in a comment, a docstring or another file's
  same-named function counts as used. This errs toward letting a merge through; a call-graph tool (vulture) was not
  adopted because its confidence levels need a whitelist file and it does not read `template/` or `pyproject.toml`.
- Unused detection covers top-level functions and classes only, not methods or module constants.
- No automatic `size_estimate` backfill: only rows of files this change touches get one (their current size).
- Code defaults for other repositories are the safe ones (`unused_mode: report`, no `max_file_bytes` means no file
  check), so a pin bump never starts blocking a consumer without its own committed setting (inferred by agent).

## Capabilities

### Modified Capabilities

- `ship`: total budget becomes report-by-default; new per-file read limit, unused-function gate and size estimates.
- `lockstep-checks`: `lockstep check maintainability` reports the total budget unless `total_mode: block`.

## Prior art

Decision: modify. The existing sprawl gate (`ship_sprawl.py`, Policy `anti-sprawl-repo-budgets`) already reads its
settings from the default branch, counts production lines per tree and compares against the merge base; the new rules
reuse that file set, settings source and base comparison. Off-the-shelf: `vulture` finds unused code but needs a
whitelist for entry points and has no merge-base comparison; `cloc`/`radon raw` count lines but have no budgets.

## Impact

`src/lockstep/ship_sprawl.py`, new `src/lockstep/ship_unused.py`, `src/lockstep/checks/{config,cli}.py`,
`src/lockstep/shell_targets.py`, `lockstep.yaml`, their tests.
