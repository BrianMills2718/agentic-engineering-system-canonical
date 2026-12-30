# Task Plan

## Verbatim request

"i feel liek this shoudl be part of aes 'Prevent future buildup: Enable deleteBranchOnMerge on BrianMills2718/brent-chatgpt and set git config --global fetch.prune true.'? ... yes" (add branch-hygiene diagnostics and cleanup defaults across `lockstep doctor`, `ship-ruleset`, `ship`, and `aes-worktree-cleanup`)

## Deliverables

- Add offline `git-hygiene` (`fetch.prune`) and `--online` `branch-delete` (`deleteBranchOnMerge`) diagnostics to `src/lockstep/guard_domain/repo_doctor.py` and `openspec/specs/repo-doctor/spec.md`, with regression tests in `tests/guard/test_repo_doctor.py`.
- Update `ship-ruleset` (`src/lockstep/ship_domain/ship_status.py`, `openspec/specs/ship-status/spec.md`, `tests/ship/test_ship_status.py`) to enable `delete_branch_on_merge: true` via GitHub API `PATCH` when not already enabled (idempotent and dry-run safe).
- Update `push_and_merge` (`src/lockstep/plumbing/ship_io.py`, `openspec/specs/ship-merge/spec.md`, `tests/ship/test_ship_merge.py`) to delete the merged remote head branch via GitHub's refs API after `MERGED` is confirmed (safe inside linked git worktrees; ignores already-deleted 422 responses and never fails a completed merge).
- Update `aes-worktree-cleanup` (`src/aes_addons/worktree_cleanup/worktree_sweep.py`, `openspec/specs/worktree-sweep/spec.md`, `tests/aes_addons/test_worktree_usage_platform.py`) to default `--root` to `C:/code` on native Windows when `~/code2` does not exist and `C:/code` does.
- Stay strictly within `maintainability.max_prod_lines: 13750` (`0` maintainability findings), pass `lockstep pre-push`, full `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Installing `ship` and `aes-worktree-cleanup` onto Windows `PATH` or registering a Windows Task Scheduler job stays a host-level machine setup step rather than a committed canonical code change.

## Failure modes & controls

- `gh pr merge --delete-branch` failing inside linked git worktrees because `main` is checked out in the primary worktree: controlled by deleting only the remote branch via `gh api repos/{owner}/{repo}/git/refs/heads/<branch> --method DELETE` after `MERGED`, leaving local worktree/branch removal to `sweep_lanes`.
- Duplicate delete errors when GitHub's `deleteBranchOnMerge` already deleted the branch: controlled by ignoring `Reference does not exist` responses and logging any unexpected delete error as a non-fatal warning after `MERGED`.
- Exceeding core's blocking `13,750`-line cap: controlled by factoring shared `gh api` JSON helper in `repo_doctor.py` and verifying `lockstep check maintainability` exits `0`.

## Decision

- Source: Brian, 2026-12-30: approved adding `fetch.prune`, `deleteBranchOnMerge`, post-merge remote branch deletion, and Windows `C:/code` worktree-cleanup default to AES.
