## Why

A manual cleanup on 2026-12-09 found five kinds of leftover the sweep could safely remove (issue 1253; Brian: "it's in git anyway, blocking deletes seems dumb").

## What Changes

- Treat launcher locks and locks naming a missing systemd unit as removable when the lane is clean, on a remote and unused.
- Remove empty folder trees and verified standalone clones in `worktrees` and `.worktrees` folders; move broken registrations aside.
- Treat changes to generated files (`uv.lock`, caches) alone as clean.
- Each is switchable in `addons.worktree-cleanup`, default on.

## Impact

`src/aes_addons/worktree_cleanup/` (new `leftovers.py`), spec `worktree-cleanup`.

## Prior art

Extends the existing `aes-worktree-cleanup` add-on (the same sweep, judge and verified-removal path); no off-the-shelf tool removes git worktrees with locks, launcher ownership and bundle-before-delete checks (`git worktree prune` handles only missing folders). Local residual: one new module, `leftovers.py`, about 170 lines.

Decision: modify

Wording-only: worktree-cleanup/keep-locked-worktrees
Wording-only: worktree-cleanup/switch-and-tune-the-add-on-from-the-aes-settings-file
