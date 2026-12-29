# ship-fast-lane Specification

## Purpose

Speeds up doc-only merges, retries transient GitHub merge races, and waits safely when system memory is tight.

## Requirements

### Requirement: Run fast checks on a separate lane for doc-only branches

When `ship` runs with the default check command (`make check`), `SHIP_DOC_FAST` is not `0`, and every file changed between the default branch merge-base and `HEAD` is a doc-only path — a retired OpenSpec archive path (`openspec/changes/archive/...`), an immutable note or source record (`raw/sources/...` or `notes/...`), or a `.md`, `.txt`, or `.rst` file outside `tests/`, `template/`, and `openspec/` — `ship` SHALL route the check onto the separate lightweight check-slot pool (`check-slots-fast`, capacity `$SHIP_FAST_SLOTS`, default `4`, skipping the heavy `check-slots` queue and memory admission wait), running `make fast` when the repository `Makefile` defines a `fast:` target or keeping `make check` on the fast lane when no `fast:` target exists. Explicit `--check` commands, non-doc changes (including `openspec/specs/...`, active `openspec/changes/<name>/...`, `tests/...`, `template/...`, and code or config files outside `raw/sources/`, `notes/`, and `openspec/changes/archive/`), or `SHIP_DOC_FAST=0` SHALL run on the normal check path.

Source: Brian, 2026-12-06, "fix ship now" (solving multi-minute doc-only merge delays across repositories); updated Brian, 2026-12-06, "i apprve your recommendation" (broadening doc-only paths to retired OpenSpec archives, `raw/sources/`, `notes/`, `.txt`, `.rst`, and using the fast lane even without a `Makefile` `fast:` target).

#### Scenario: A doc-only branch with a Makefile fast target uses make fast on the fast slot lane

- **GIVEN** a clean branch changing only `.md` files outside `tests/` and `template/` in a repository whose `Makefile` declares `fast:`
- **WHEN** `ship` resolves the check command and runs the tree check
- **THEN** it selects `make fast` on the `check-slots-fast` lane without waiting on occupied heavy `check-slots`

#### Scenario: A branch changing a Python file or setting SHIP_DOC_FAST=0 uses the normal check

- **GIVEN** a branch that changes any non-`.md` file (or a `.md` file under `tests/` or `template/`), or a run with `SHIP_DOC_FAST=0` or a custom `--check`
- **WHEN** `ship` resolves the check command
- **THEN** it keeps the requested check command on the standard `check-slots` lane

#### Scenario: Doc-only archives, notes, raw sources, and repos without a fast target use the fast lane

- **GIVEN** a branch changing only `openspec/changes/archive/...`, `raw/sources/...`, `notes/...`, `.txt`, `.rst`, or `.md` files (including in a repository whose `Makefile` has no `fast:` target)
- **WHEN** `ship` resolves the check command
- **THEN** it routes to the `check-slots-fast` lane (using `make fast` when `fast:` exists and `make check` on the fast lane when `fast:` is absent), while active `openspec/changes/<name>/...`, `openspec/specs/...`, `tests/...`, `template/...`, and code or config files outside `openspec/changes/archive/`, `raw/sources/`, and `notes/` remain on the standard lane

### Requirement: Retry transient base-branch-modified merge races

When `gh pr merge --match-head-commit <head>` fails with output containing `Base branch was modified`, `ship` SHALL retry the exact same merge command (still pinned to `<head>`) up to `$SHIP_MERGE_RETRIES` times (default `2`) with `$SHIP_MERGE_RETRY_DELAY` seconds between attempts (default `2.0`). Any other merge error SHALL fail immediately without retrying.

Source: Brian, 2026-12-06, "fix ship now" (avoiding wasted full re-runs when another PR merges concurrently on disjoint files).

#### Scenario: A transient base-branch-modified error succeeds on retry

- **GIVEN** `gh pr merge` returns exit 1 with `Base branch was modified` on attempt 1 and exit 0 on attempt 2
- **WHEN** `ship` merges the pull request
- **THEN** it logs the retry, retries with the same `--match-head-commit`, and returns exit 0

#### Scenario: A non-transient merge error fails without retrying

- **GIVEN** `gh pr merge` returns exit 1 with a merge conflict error
- **WHEN** `ship` merges the pull request
- **THEN** it fails after one attempt without retrying

### Requirement: Wait for pending required GitHub status checks before retrying merge

When `gh pr merge --match-head-commit <head>` fails with output matching `Required status check` and `SHIP_WAIT_CHECKS` is not `0`, `ship` SHALL wait for required checks via `gh pr checks <number> --required --watch --fail-fast` (retrying the watch call once after `$SHIP_MERGE_RETRY_DELAY` seconds when GitHub has not yet reported any checks on the newly created PR). When the required checks exit `0`, `ship` SHALL retry the exact same `gh pr merge --match-head-commit <head>` command; when the required checks exit non-zero, `ship` SHALL stop immediately with exit `1` without retrying the merge.

Source: Brian, 2026-12-29, "approve" (closing `fb-20261229-f8b1ee`: avoiding failed autonomous merges when GitHub Actions required checks like `verify` are still running right after PR creation).

#### Scenario: Pending required status check passes and merge succeeds

- **GIVEN** `gh pr merge` returns exit 1 with `GraphQL: Required status check "verify" is expected. (mergePullRequest)` and `gh pr checks <number> --required --watch --fail-fast` exits 0
- **WHEN** `ship` merges the pull request
- **THEN** it waits for the required checks, retries the exact same `--match-head-commit` merge command, and returns exit 0

#### Scenario: Failing required status check stops the merge without retrying

- **GIVEN** `gh pr merge` returns exit 1 with `Required status check "verify" is expected.` and `gh pr checks <number> --required --watch --fail-fast` exits 1
- **WHEN** `ship` merges the pull request
- **THEN** it stops immediately with exit 1 without retrying `gh pr merge`

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include `lockstep-fast`, `lockstep-full`, `lockstep`, and `lockstep-project` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes the worktree-cleanup add-on after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so the add-on's launcher imports `aes_addons` from the same source tree as `ship` without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup); updated Brian, 2026-12-06, "i apprve your recommendation" (excluding `lockstep-full` in addition to `lockstep-fast`); extended 2026-12-07 to `lockstep` and `lockstep-project` after PR `#1227` moved `lockstep init`'s hooks to `pre-push`.

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast,lockstep-full,lockstep,lockstep-project` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so the add-on imports cleanly

### Requirement: Gate ship checks on memory admission and cap pytest xdist auto workers

Before acquiring a check slot for a non-fast repository check inside `ship`, `ship` SHALL wait while Linux reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0` percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure does not clear, so processes sleeping on memory pressure never hold a check slot. Setting `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0` disables the PSI check; missing `/proc` files are treated as clear. When invoking the repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set in the environment.

Source: Brian, 2026-12-06, "do all 4" (closing the gap where concurrent `ship` checks launched unbounded `pytest` workers and exhausted host swap); updated Brian, 2026-12-06, "i apprve your recommendation" (running memory admission before acquiring a check slot to eliminate slot deadlocks).

#### Scenario: Ship waits under memory pressure until available RAM recovers or times out

- **GIVEN** Linux memory pressure initially exceeds the configured `SHIP_MIN_MEM_GIB` or `SHIP_MAX_MEM_STALL` threshold and then clears on a later poll (or remains pressured past the wait budget)
- **WHEN** `ship` runs its memory admission wait before launching a check
- **THEN** it logs that it is deferring under memory pressure, returns `None` once pressure clears, and returns the pressure reason if the wait budget expires

#### Scenario: Ship check environment caps PYTEST_XDIST_AUTO_NUM_WORKERS without overriding explicit settings

- **GIVEN** an environment without `PYTEST_XDIST_AUTO_NUM_WORKERS` set, and a second environment where `PYTEST_XDIST_AUTO_NUM_WORKERS=6` is explicitly set
- **WHEN** `ship` builds the check subprocess environment
- **THEN** it sets `PYTEST_XDIST_AUTO_NUM_WORKERS` to `2` (or `SHIP_PYTEST_WORKERS`) when unset, and preserves `6` when explicitly set

#### Scenario: Memory pressure wait runs before acquiring a check slot

- **GIVEN** a non-fast tree check where `wait_for_memory` runs with `SHIP_CHECK_SLOTS=1`
- **WHEN** `ship` executes `_run_tree_check`
- **THEN** no `check-slots` lock file is held while `wait_for_memory` is executing, and the check slot is acquired only after memory admission clears

### Requirement: Rebase and recheck when the default branch moves during the check

After the repository check passes and before pushing or merging, `ship` SHALL probe the remote default branch tip SHA (`git ls-remote origin refs/heads/<default>`). When the initial fetch failed and the probe cannot reach `origin`, `ship` SHALL preserve the existing offline behavior and proceed; when `origin` was reachable initially and the post-check probe fails, `ship` SHALL refuse with nothing pushed. When the remote default tip equals the default tip recorded before the check or is already an ancestor of `HEAD`, `ship` SHALL log that post-check freshness verified the default branch unchanged and proceed directly to merge without extra rebasing or re-checking. When the remote default tip moved ahead and is not an ancestor of `HEAD`, `ship` SHALL perform at most one (`MAX_POST_CHECK_REBASE = 1`) post-check catch-up rebase inside `privacy_gate.keeping_reads`, verify that the moved default tip is now an ancestor of the new `HEAD` (refusing with nothing pushed if rebasing conflicted, failed, or was skipped because the branch is already on the remote), re-run pre-check and privacy gates on the rebased `HEAD`, re-run the repository check on the rebased `HEAD`, and probe the remote default tip once more. If the remote default tip moved again after that single retry, `ship` SHALL refuse with nothing pushed, naming the moved SHA and instructing the caller to re-run `ship`.

Source: Brian, 2026-12-07, approving closing the concurrent-merge TOCTOU race between `catch_up()` and `_merge()` in `ship`.

#### Scenario: Remote default unchanged during check merges after one check

- **GIVEN** a clean feature branch up to date with `origin/main` whose remote default branch does not advance while the check runs
- **WHEN** `ship` runs
- **THEN** the post-check freshness probe logs that `origin/main` is unchanged, the check runs once, and `ship` merges the checked commit and exits 0

#### Scenario: Remote default advancing during check triggers one rebase and recheck before merge

- **GIVEN** a clean feature branch up to date with `origin/main` whose check command simulates another merge advancing `origin/main` on a disjoint file
- **WHEN** `ship` runs
- **THEN** `ship` detects the advance after the first check, rebases onto the new `origin/main`, re-runs the check on the rebased commit, merges the newly checked rebased commit, and exits 0

#### Scenario: Conflicting default branch advance during check aborts rebase and refuses merge

- **GIVEN** a clean feature branch whose check command simulates `origin/main` advancing with a conflicting edit to the same file
- **WHEN** `ship` runs
- **THEN** `ship` aborts the post-check rebase, leaves the branch clean at its earlier commit, pushes nothing, and exits 1 naming the conflicting path

#### Scenario: Remote default advancing again after the retry refuses merge with nothing pushed

- **GIVEN** a clean feature branch whose check command advances `origin/main` during the initial check and advances `origin/main` a second time during the retry check
- **WHEN** `ship` runs
- **THEN** `ship` refuses after the single retry without looping, prints the moved SHA and instructs to re-run `ship`, pushes nothing, and exits 1

#### Scenario: Pushed branch whose default branch advances during check refuses merge with nothing pushed

- **GIVEN** a clean feature branch already pushed to `origin` whose check command advances `origin/main` on a disjoint file
- **WHEN** `ship` runs
- **THEN** `ship` does not force-rebase the remote branch and refuses the stale merge with nothing newly pushed or merged, exiting 1
