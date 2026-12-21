# Refactor `worktree-cleanup` add-on into 9 1-behavior specs & modules

Plan size: small

## Verbatim request

> on d1 yes. and on d2 dont worry abotu othe rrepos until we get aes canonical into a good state

## Why

`openspec/specs/worktree-cleanup/spec.md` was the last remaining multi-file Python capability in `agentic-engineering-system-canonical` (15 requirements spread across 9 modules). Splitting it into 9 1-behavior specs matching the 9 existing modules under `src/aes_addons/worktree_cleanup/` gives every Python capability in the repository (43 core Lockstep + 9 add-on = 52 total) a 1-to-1 `Status:` row in `generated/INDEX.md` and allows governing `src/aes_addons/worktree_cleanup/` by convention in `lockstep.yaml`.

## Prior art

Decision: modify

- No off-the-shelf tool replaces the existing `aes-worktree-cleanup` add-on's git/systemd/rescue safety rules; this change aligns the existing add-on modules with canonical's 1-behavior = 1-spec = 1-file layout.

## Shortcuts / Left Out

- Zero behavior changes to `aes-worktree-cleanup` CLI (`aes-worktree-cleanup`, `python -m aes_addons.worktree_cleanup`) or `addons.worktree-cleanup` settings.
- Consumer repository pin rollouts remain deferred until canonical is finalized.

## Requirements covered

Closes: check-layout/lockstep-governs-its-own-package, check-layout/aes-plans-every-tracked-file

- `check-layout/aes-plans-every-tracked-file`
- `check-layout/lockstep-governs-its-own-package`

- `worktree-gitlane/prune-merged-orphan-local-branches`
- `worktree-leftovers/remove-leftovers-the-sweep-can-verify-as-safe`
- `worktree-primary/fast-forward-primary-checkouts-that-are-clean-and-idle`
- `worktree-removal/archive-then-remove-idle-unmerged-lanes`
- `worktree-removal/count-ignored-files-a-repository-declares-regenerable-as-caches`
- `worktree-rescue/rescue-idle-uncommitted-work-to-a-pushed-branch`
- `worktree-review/hand-rescued-work-to-an-agent-for-review`
- `worktree-settings/settings-come-from-config`
- `worktree-settings/switch-and-tune-the-add-on-from-the-aes-settings-file`
- `worktree-sweep/count-kept-lanes-per-repository`
- `worktree-sweep/keep-lanes-git-will-not-remove-without-force`
- `worktree-sweep/keep-locked-worktrees`
- `worktree-sweep/remove-finished-lanes-and-report-the-rest`
- `worktree-sweep/sweep-a-repository-reached-through-a-symlink-once`
- `worktree-usage/keep-lanes-that-a-systemd-user-unit-runs-from`
