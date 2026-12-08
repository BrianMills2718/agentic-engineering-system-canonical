## Why

The worktree cleanup (`lane-sweep`) left AES for `code2-workspace` on 2026-12-06. Brian's harness plan of
2026-12-08 (`aes-config` `docs/plans/aes-core-and-add-ons.md`, step 1) brings all harness code back to AES as a
small core plus add-ons that are switched in `aes.yaml`, with the worktree cleanup as the first add-on. The same
day he made abandoned worktrees with uncommitted work the agent's call: save them to a pushed `rescue/` branch,
confirm the remote holds the exact commit, then remove the folder (`code2-workspace`
`agents/topics/git-and-repositories.md`, "Deletion exceptions"). Today the sweep only keeps such lanes, so they
pile up, and a repository reached through a symlink is swept twice by two workers at once.

## What Changes

- New package `src/aes_addons/worktree_cleanup/` with console command `aes-worktree-cleanup` (and the launcher
  `scripts/aes_worktree_cleanup.py`, like `scripts/ship.py`): `lane_sweep.py` and `lane_usage.py` moved in from
  `code2-workspace` with every behavior kept, split into files under the 500-line cap; their tests move to
  `tests/aes_addons/`.
- New capability `worktree-cleanup`: the `lane-sweep` spec moved in, plus settings from `aes.yaml`
  (`addons.worktree-cleanup`: `on`, `idle_minutes`, `rescue_after_hours`, `cache_folders`, `review_issue_repo`),
  rescue of idle uncommitted lanes to pushed `rescue/` branches, one `owner:agent` review issue per run that
  rescued anything, `mutants/` as a cache, and symlinked repositories swept once.
- `ship`: the post-merge sweep resolves `aes-worktree-cleanup` instead of `lane-sweep`.
- `ship` and `lockstep check maintainability`: an optional `maintainability.addons` setting counts add-on folders
  outside `max_prod_lines`, each against its own limit (default 2,500). AES's `lockstep.yaml` sets it for
  `src/aes_addons`.
- `code2-workspace` removes its copy (`scripts/lane_sweep.py`, `scripts/lane_usage.py`, tests, spec) in a separate
  pull request after the switch is confirmed live.

## Capabilities

### New Capabilities

- `worktree-cleanup`: finished and abandoned git worktree cleanup, as a switchable add-on.

### Modified Capabilities

- `ship`: post-merge sweep command name; add-on line budgets.
- `lockstep-checks`: add-on line budgets in `lockstep check maintainability`.

## Prior art

Decision: modify. Candidates: the existing `code2-workspace` `scripts/lane_sweep.py` (moved out of AES on
2026-12-06) already does removal, archiving, in-use checks and merged-branch pruning, so it is moved, not rewritten;
its archive path (`archive_and_remove`) already removes a clean lane whose tip is on a remote branch, so a rescue
only has to make the lane clean and its tip remote and then reuse it. The hourly `unpushed-sweep.timer`
(`keep/<date>/<branch>` refs) pushes committed but unpushed branches and never touches uncommitted files, so it
does not cover rescue. Off-the-shelf tools: `git worktree prune` removes only records whose folder is gone;
`git-worktree-clean`-style scripts and `git gc` remove or expire, none commits uncommitted work to a pushed branch
first. A generic add-on loader (entry-point plugins) was rejected: one add-on exists, and the workspace rule says to
extract a shared mechanism only on a second consumer.

## Impact

- `src/aes_addons/` (new), `scripts/aes_worktree_cleanup.py` (new), `pyproject.toml` (console script),
  `src/lockstep/ship.py`, `src/lockstep/ship_sprawl.py`, `src/lockstep/checks/maintainability.py`,
  `src/lockstep/checks/config.py`, `lockstep.yaml`, tests.
- Brian's machine: `~/.local/bin/aes-worktree-cleanup`, the `lane-sweep` systemd service, `aes.yaml`
  `addons:` section, `~/.config/aes/config.yaml` `settings:` key.
