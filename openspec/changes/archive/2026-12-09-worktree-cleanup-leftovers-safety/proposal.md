## Why

A review of the first leftovers build (issue 1253, PR 1254) found two safety gaps: a standalone clone whose pushed branch was later deleted on the remote counted its commits as pushed through the stale remote-tracking ref and was removed with no bundle, and a report-only run wrote bundles while naming no leftover by path.

## What Changes

- Run `git fetch --prune origin` in a standalone clone before deciding its commits are on a remote; a failed fetch keeps it.
- Write a clone's bundle only with `--apply`; without it, list each removable empty tree, removable clone and movable broken registration by path.
- Add tests for a launcher-locked lane a live process uses, the deleted-remote-branch clone, and the report-only listing.

## Impact

`src/aes_addons/worktree_cleanup/leftovers.py`, spec `worktree-cleanup`.

## Prior art

Tightens the existing `aes-worktree-cleanup` leftovers rule shipped in PR 1254; `git fetch --prune` is git's own way to drop remote-tracking refs whose branch is gone, so no new tool is needed. Local residual: about 20 lines in `leftovers.py`.

Decision: modify
