## Why

The 200-merge backtest found agents choosing their own check at merge (67 of 199) more often than editing check files
(aes-config `docs/plans/aes-direction.md`, open questions 1 and 6). Step 0(a) made `ship` run the repository's committed
check; step 0(b) gave the repositories that typed their own `--check` a committed one. This change is steps 0(c) and
0(d) and the GitHub rule that follows: replay the logged check choices through the new logic, refuse by default, and
make GitHub refuse a merge that did not go through `ship`.

Source: Brian, 2026-12-09, "on b yes" (open question 1); Brian, 2026-12-10, "i want all fo thee done".

## What Changes

- `ship.check_override` defaults to `block` (still `off`/`warn`/`block` in committed `lockstep.yaml`; no environment switch).
- Under `block`, a `--check` where the repository has no committed or Makefile check is refused, with a recovery path,
  unless the branch itself adds `ship.check` and the flag equals it (bootstrap; recorded as source `branch`).
- `scripts/replay_check_choice.py` replays `check-choice` log lines through the same decision function.
- `ship` posts a `ship` commit status on the checked head after the push and before the merge (`ship.post_status`,
  default `true`); a failed post is logged and does not stop the merge.
- New command `ship-ruleset` creates or updates a `ship` ruleset on the default branch requiring that status
  (`--dry-run`, `--remove`). Applied only to this repository in this change.

## Impact

- `src/lockstep/ship_check_choice.py`, new `src/lockstep/ship_status.py`, one call site in `src/lockstep/ship.py`,
  `scripts/replay_check_choice.py`, `pyproject.toml` entry point, tests.
- Repositories with no committed check that still ship with a typed `--check` (portfolio, by the replay) are refused
  at their next merge; the refusal says how to add one in that same change.

## Prior art

Decision: adopt (GitHub's own repository rulesets and commit statuses; the check choice extends the existing module).
See `prior-art.json`.

## Verbatim request

Brian, 2026-12-10: "i want all fo thee done" (all seven AES items, including step 0(c)+(d)); Brian, 2026-12-09:
"on b yes" (open question 1, option B: committed checks, refuse typed ones).

## Shortcuts / Left Out

- The ruleset is applied to this repository only; other repositories get it later with `ship-ruleset --repo`.
- A failed status post warns and does not stop the merge; once a ruleset requires the status, GitHub itself refuses.
- Private repositories on a free personal plan cannot use rulesets; `ship-ruleset` says so and GitHub refuses.
