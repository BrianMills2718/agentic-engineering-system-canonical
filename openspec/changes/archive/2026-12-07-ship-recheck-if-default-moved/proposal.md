# Change: Rebase and recheck when the default branch moves during ship's check

Plan size: small

## Verbatim request

> Close the concurrent-merge TOCTOU race in `src/lockstep/ship.py` where `origin/main` advances while `make check` is running (between `catch_up()` and `_merge()`), so two concurrent merges cannot silently combine into a broken `main`.

## Why

`ship` currently runs `catch_up()` before the repository check and then pushes and merges directly after `_run_tree_check()` succeeds. When another branch merges into `origin/main` while `make check` is running, the local check only verified the old base, and GitHub can still merge disjoint commits into a broken `main` (especially combined with `merge_pr_with_retry`). Probing the remote default branch tip after the check and performing at most one automatic rebase + re-check closes the TOCTOU window without introducing infinite retry loops or breaking offline/pre-pushed behavior.

Source: Brian, 2026-12-07, approving closing the post-check default-branch TOCTOU race in `ship`.

## Prior art

Decision: modify — extends `ship`'s existing `catch_up()` rebase path (`src/lockstep/ship.py`) and resilience helpers (`src/lockstep/ship_fast.py`) rather than relying solely on hosted GitHub Merge Queue or strict branch-protection settings (which require hosted CI and repository admin configuration, conflicting with provider-independent local verification under Decision 0008).

## What Changes

- Add stdlib git-remote freshness helpers (`MAX_POST_CHECK_REBASE`, `default_branch_ref`, `remote_ref_sha`, `is_ancestor`) in `src/lockstep/ship_fast.py`.
- Record initial fetch reachability and default branch tip SHA in `Run` / `catch_up()`, and add `_check_and_verify_fresh()` in `src/lockstep/ship.py` to probe `origin`'s default branch right after `_run_tree_check()` and perform at most one bounded catch-up rebase, gate re-check, and tree re-check before `_merge()`.
- Add unit tests in `tests/test_ship.py` covering unchanged default, single advance during check, conflicting advance during check, repeated advance after retry, and already-pushed branch when default advances during check.
- Fold cleanup of the previously merged OpenSpec archive `openspec/changes/archive/2026-12-07-add-hook-lifecycle-telemetry` (parent `164b081a`).

## Shortcuts / Left Out

- Retrying more than once (`MAX_POST_CHECK_REBASE = 1`) is intentionally left out to keep runs bounded under heavy contention; a second advance refuses cleanly and asks the caller to re-run `ship`.
- Splitting `src/lockstep/ship.py` beyond keeping its production line count at or below base is out of scope for this focused race fix.
