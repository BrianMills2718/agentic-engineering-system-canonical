# Proposal: Prune merged orphan local branches in lane-sweep

Plan size: small

## Why

`scripts/lane_sweep.py` only removes local branches that are still checked out in a linked worktree.
Any local branch whose worktree was removed with `keep_branch=True`, removed manually, or created
in the primary checkout is never pruned — even after its commits land on the remote default branch
or its pull request merges via squash/rebase on GitHub. Across a multi-repo workspace, hundreds to
thousands of merged local branches can accumulate without cleanup.

## Prior art

Decision: modify (`src/lockstep/lane_sweep.py`). `lane_sweep.py` already implements `content_on()`
and `merged_pr_at()` for linked worktrees; extending `sweep_repo()` reuses those exact safety checks
instead of building a second branch-pruning tool.

## What changes

- Add `merged_pr_heads()` (single batched `gh pr list --state merged` call per repository when needed)
  and `sweep_merged_branches()` in `src/lockstep/lane_sweep.py`.
- In `sweep_repo()`, inspect non-default local branches not checked out in any worktree and not under
  `keep/*`; delete (when `--apply`) or report (dry-run) those whose tip is covered by `content_on()`
  or matches a merged GitHub pull request head, logging the exact `git branch <name> <tip>` restore
  command and deleting atomically with `git update-ref -d`.
- Report `branches: removed N, removable M` in the `lane-sweep:` summary line.
