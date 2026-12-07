## ADDED Requirements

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
