# Change: Route `ship` `gh` calls by repository owner and protect caller's cwd during lane sweep

Plan size: small

Closes `BrianMills2718/agentic-engineering-system-canonical#1148`.

## Why

1. `src/lockstep/ship.py` and `src/lockstep/privacy_gate.py` call plain `gh`. On multi-account machines where an organization repository requires a dedicated `gh-*` wrapper (configured in `graph-config.yaml` `github_accounts:` or on `PATH`), plain `gh` uses the personal account and either fails visibility checks or opens/merges pull requests under the wrong identity.
2. When `ship` is invoked from inside a worktree lane without `--keep-lane`, its post-merge `sweep_lanes` step deletes that worktree out from under the calling shell. Any trailing shell command then fails with `getcwd: cannot access parent directories`, causing background `ship` jobs to report exit 1 after a successful merge.

## What Changes

- Add `gh_for_repo(repo, slug=None)` in `src/lockstep/privacy_gate.py` (reading `graph-config.yaml` `github_accounts:` and `gh-<owner>` PATH discovery) and route all `gh` invocations in `src/lockstep/ship.py` and `src/lockstep/privacy_gate.py` through it (while honoring explicit `SHIP_GH` and `GH_CONFIG_DIR` overrides).
- Detect when `ship` is invoked with `cwd` inside the lane being shipped: keep the current lane via `--keep-lane` (still sweeping other finished lanes) and print `cd <main_repo>` / `--sweep-current` guidance unless `--sweep-current` is explicitly passed.

## Prior art

- `src/lockstep/lane_sweep.py` (`github_accounts()` + `gh_for()`) already maps repository owners in `graph-config.yaml` to `gh` wrappers.
- `scripts/prune_merged_worktrees.py` (`gh_candidates()`) already discovers `gh-*` wrappers on `PATH` without hardcoding organization names.
- `src/lockstep/ship.py` already has `--keep-lane` and `SHIP_KEEP_LANE=1` for keeping the active lane while sweeping others.
- Decision: modify — reuse the `graph-config.yaml` `github_accounts:` schema and `gh-<owner>` PATH discovery in one shared helper `gh_for_repo` in `src/lockstep/privacy_gate.py`, and extend `ship.sweep_lanes` with cwd detection and `--sweep-current` instead of adding a separate wrapper tool.
