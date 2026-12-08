## Why

The worktree cleanup (`lane-sweep`) left AES for `code2-workspace` on 2026-12-06. Brian's harness plan of
2026-12-08 (`aes-config` `docs/plans/aes-core-and-add-ons.md`, step 1) brings all harness code back to AES as a
small core plus add-ons that are switched in `aes.yaml`, with the worktree cleanup as the first add-on. The same
day he made abandoned worktrees with uncommitted work the agent's call: save them to a pushed `rescue/` branch,
confirm the remote holds the exact commit, then remove the folder (`code2-workspace`
`agents/topics/git-and-repositories.md`, "Deletion exceptions"). Today the sweep only keeps such lanes, so they
pile up, and a repository reached through a symlink is swept twice by two workers at once.

## Verbatim request

"Add-on layout in AES: `src/aes_addons/worktree_cleanup/` (code moved from lane_sweep.py, behavior and all existing
lane-sweep requirements preserved), its tests, its OpenSpec capability (move the lane-sweep spec into AES as capability
`worktree-cleanup`), console entry point `aes-worktree-cleanup`." Settings from `addons.worktree-cleanup` in aes.yaml
(`on`, idle minutes, `rescue_after_hours` default 72, extra cache folders); "Rescue idle uncommitted worktrees ...
commit everything (respecting .gitignore) to `rescue/<lane>-<date>`, push, verify `git ls-remote` equals the local
commit, then remove without --force; if a commit or push check refuses, keep the lane and report the refusal (never
bypass)"; one `owner:agent` review issue in code2-workspace; `mutants/` as a cache; a symlinked repository swept once.
(Brian's task brief, 2026-12-08, harness plan step 1.)

## What Changes

- New package `src/aes_addons/worktree_cleanup/` with console command `aes-worktree-cleanup` (and the launcher
  `src/aes_addons/worktree_cleanup/__main__.py`, linked into `~/.local/bin`): `lane_sweep.py` and `lane_usage.py` moved in from
  `code2-workspace` with every behavior kept, split into files under the 500-line cap; their tests move to
  `tests/aes_addons/`.
- New capability `worktree-cleanup`: the `lane-sweep` spec moved in, plus settings from `aes.yaml`
  (`addons.worktree-cleanup`: `on`, `idle_minutes`, `rescue_after_hours`, `cache_folders`, `review_issue_repo`),
  rescue of idle uncommitted lanes to pushed `rescue/` branches, one `owner:agent` review issue per run that
  rescued anything, `mutants/` as a cache, and symlinked repositories swept once.
- `ship`: the post-merge sweep resolves `aes-worktree-cleanup` instead of `lane-sweep`.
- The add-on's own line budget (`maintainability.addons`, default 2,500) landed first in change
  `add-addon-line-budgets`.
- `code2-workspace` removes its copy (`scripts/lane_sweep.py`, `scripts/lane_usage.py`, tests, spec) in a separate
  pull request after the switch is confirmed live.

## Shortcuts / Left Out

Contract audit (read-only subagent, 2026-12-08) adopted: a gitleaks scan of the staged rescue before commit (a secret
stops the rescue); an exact put-back procedure on refusal; one run lock so the timer and `ship` never sweep at once;
no second idle wait after a rescue; "rescued but kept" when removal fails after a good push; no retry marker; lanes of
public repositories listed in the review issue instead of pushed; a remote branch left behind on a sha mismatch is
reported; `addons` root at least two levels deep, a `caps` map and exit 2 on bad values. Left out on purpose: rescue to
any repository whose owner is not the single configured owner (the archive rule uses the same single owner);
moving `owner` and `github_accounts` into the add-on settings (they stay in graph-config); a generic add-on loader
(one add-on exists). The rescue tests use the real `gitleaks` binary.

## Capabilities

### New Capabilities

- `worktree-cleanup`: finished and abandoned git worktree cleanup, as a switchable add-on.

### Modified Capabilities

- `ship`: post-merge sweep command name.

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

- `src/aes_addons/` (new), `pyproject.toml` (console script), `src/lockstep/ship.py`, the requirement text in
  `src/lockstep/ship_fast.py`, tests.
- Brian's machine: `~/.local/bin/aes-worktree-cleanup`, the `lane-sweep` systemd service, `aes.yaml`
  `addons:` section, `~/.config/aes/config.yaml` `settings:` key.
