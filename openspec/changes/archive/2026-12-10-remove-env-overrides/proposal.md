## Why

Brian's standing rule: every check is configurable in the repository's committed settings, and turning one off is a
committed settings change, never an environment-variable skip. Two environment variables still overrode committed
settings: `PCW_MODE`, which beat `guard.mode` / `guard.<feature>` in `lockstep.yaml` for the edit guard, and
`SHIP_ACCEPT_RERUN`, which replaced the command `ship` runs to re-check hidden tests after its own rebase.

Source: Brian, 2026-12-10, "i want all fo thee done" (approving the removal of both overrides).

## Verbatim request

> remove the two environment-variable overrides. 1. `PCW_MODE`, the edit-guard mode override [...] The mode should
> come only from `guard.mode` / `guard.<feature>` in `lockstep.yaml`. [...] 2. `SHIP_ACCEPT_RERUN` in
> `src/lockstep/ship.py`. Replace it with a committed `lockstep.yaml` setting such as `ship.accept_rerun`.
> [...] Every such check is configurable in the repository's committed settings; turning one off is a committed
> settings change, never an environment-variable skip.

## What Changes

- The edit hook reads its mode only from `lockstep.yaml` (`guard.<feature>`, then `guard.mode`, then defaults). A set
  `PCW_MODE` no longer changes anything; `guard_feature_mode` loses its `env_override` parameter.
- `lockstep init --upgrade` keeps rewriting an earlier init's `PCW_MODE=block ... lockstep-hook` command, and only
  where `lockstep.yaml` sets `guard.mode` (unchanged requirement).
- `ship` reads the hidden-test rerun command from `ship.accept_rerun` in `lockstep.yaml` on the default branch at
  `origin` (never the branch being shipped), else the built-in default; a malformed value refuses the merge.
- Tests that set `PCW_MODE` now write `guard:` into the test project's `lockstep.yaml`; a new test proves a set
  `PCW_MODE` (off, warn, block, strict) no longer changes the mode, and that `guard.mode: block` still refuses.

## Shortcuts / Left Out

- Consumers whose committed hook commands still set `PCW_MODE=block` (company-planning, digimon, tbench-task-study,
  world-substrate) get their own small changes adding `guard: {mode: block}`; until they bump their Lockstep pin they
  run an older version that still honors `PCW_MODE`, so nothing weakens in the meantime.
- No warning is printed when `PCW_MODE` is set: the variable is simply ignored (a warning would be another passive
  notice nobody acts on; the consumer changes remove the variable at its source).
- Other `SHIP_*` environment variables (`SHIP_GH`, `SHIP_STATE_DIR`, `SHIP_LOG_DIR`, ...) locate tools and folders on
  this machine rather than switch a check, and are out of scope.

## Impact

- `src/lockstep/hook.py`, `src/lockstep/side_file.py`, `src/lockstep/ship.py`, `lockstep.yaml` (export signature),
  README, tests.
- Spec deltas: `lockstep-guard` (mode source, scenarios), `lockstep-checks` (scenario wording), `ship` (rerun command).

## Prior art

Decision: extend (the existing `guard:` and `ship:` sections of `lockstep.yaml` and the default-branch reader that
`ship.check` and `ship.check_budget` already use). See `prior-art.json`.

## Wording-only scenarios

These scenarios only swap `PCW_MODE=block` for `guard: {mode: block}` (or drop "no `PCW_MODE` set") in their setup;
the behavior their tests check is unchanged.

Wording-only: lockstep-checks/a-stale-implements-block-names-the-command-that-fixes-it,
  lockstep-checks/an-existing-file-with-a-current-implements-block-can-be-edited,
  lockstep-checks/an-undeclared-public-symbol-names-the-layout-exports,
  lockstep-checks/an-unplanned-file-is-refused-against-the-layout,
  lockstep-guard/a-governed-file-outside-every-fixed-glob-is-warned-about,
  lockstep-guard/a-heredoc-creating-an-unplanned-file-is-refused,
  lockstep-guard/a-refusal-lists-the-files-the-plan-allows,
  lockstep-guard/editing-inside-a-projected-fact-block-is-refused-naming-the-source,
  lockstep-guard/guard-mode-block-refuses-an-unplanned-governed-file
