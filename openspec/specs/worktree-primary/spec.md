# Primary Checkout Fast-Forward

## Purpose

Fast-forwards clean, idle primary checkouts (including `canonical_lock` read-only checkouts) to the remote default branch without resetting or rebasing.

## Requirements

### Requirement: Fast-forward primary checkouts that are clean and idle

After judging a repository's lanes, `aes-worktree-cleanup` SHALL fast-forward the repository's primary
checkout (the main worktree, the parent of `--git-common-dir`) to the remote default branch with
`git merge --ff-only`, and only when all hold: the checkout is on the branch that the remote default
branch tracks; `git status --porcelain` is empty (ignored files do not count); the local branch is a
strict ancestor of the remote default branch after the sweep's fetch; no git command holds the checkout's
`index.lock`; and no running process outside the
sweep's own ancestors and session has its working directory inside the checkout, not counting
processes inside a linked worktree nested in it. It SHALL never reset or rebase the checkout. Each
fast-forward SHALL append the checkout, branch, old commit and new commit to the day's log. A checkout
that is behind but not moved SHALL be listed with the reason. Without `--apply` it SHALL only list the
checkout as fast-forwardable. Repositories with no lanes SHALL be fetched and judged too. A checkout
whose root folder is read-only (`canonical_lock.py` locked it while a lane claim is live) SHALL be
moved with `canonical_lock.py --sync` (unlock, `git pull --ff-only`, re-lock) instead of `git merge`.

Source: inferred by agent from BrianMills2718/company-planning#211, option (a), which the issue assigns to `aes-worktree-cleanup`: callers run the adoption gate from `~/code2/company-planning`, which moved only when someone pulled, so the Plan 69 fix on origin/main did not reach them.

#### Scenario: A clean idle primary checkout is fast-forwarded

- **GIVEN** a primary checkout on main with no changes, behind origin/main, in a repository with no lanes
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout's main points at origin/main and the day's log names the old and new commit

#### Scenario: A primary checkout with uncommitted changes is not moved

- **GIVEN** a primary checkout behind origin/main with an uncommitted edit
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for uncommitted changes

#### Scenario: A primary checkout on another branch is not moved

- **GIVEN** a primary checkout on a branch other than main while origin/main has moved
- **WHEN** the sweep runs with `--apply`
- **THEN** neither branch moves and the checkout is listed as skipped for being on another branch

#### Scenario: A primary checkout with its own commits is not moved

- **GIVEN** a primary checkout whose main has a commit that origin/main does not
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for having diverged

#### Scenario: A primary checkout a process is working in is not moved

- **GIVEN** a clean primary checkout behind origin/main that a process in another session has as its working directory
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout stays at its commit and is listed as skipped for being in use

#### Scenario: A process in a lane nested in the checkout does not hold it

- **GIVEN** a clean primary checkout behind origin/main and a process working only inside a linked worktree folder nested in it
- **WHEN** the sweep runs with `--apply`
- **THEN** the checkout's main points at origin/main

#### Scenario: Without apply the checkout is only reported

- **GIVEN** a clean, idle primary checkout behind origin/main
- **WHEN** the sweep runs without `--apply`
- **THEN** the checkout stays at its commit and is listed as fast-forwardable

#### Scenario: A primary checkout with a git lock is not moved

- **GIVEN** a clean primary checkout behind origin/main whose `.git/index.lock` exists
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 0, the checkout stays at its commit, and it is listed as skipped with the lock's age

#### Scenario: A locked primary checkout moves through canonical lock sync

- **GIVEN** a clean, idle primary checkout behind origin/main whose root folder is read-only
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 0, the checkout's main points at origin/main, and the move went through `canonical_lock.py --sync`

Source of the locked-checkout rule: inferred by agent from lane-sweep's 2026-11-05 17:20 failure (process_tracing fast-forward, "unable to unlink old 'docs/CONCERNS.md': Permission denied"); Brian, 2026-11-05: "i still need your help on the 7" (the failing timers).
