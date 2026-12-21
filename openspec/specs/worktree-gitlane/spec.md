# Git Worktree Inspection & Orphan Branch Pruning

## Purpose

Inspects git worktrees, default branches, merged content/PR status, and atomically prunes merged orphan local branches with logged restore commands.

## Requirements

### Requirement: Prune merged orphan local branches

`aes-worktree-cleanup` SHALL, for every local branch in each swept repository that is not the
remote default branch, not checked out in any worktree (including the primary checkout), and not
named under `keep/`, delete the branch when `--apply` is set if and only if its content is on the
remote default branch (`content_on`) or GitHub reports a merged pull request for that branch whose
head commit is exactly the branch tip (checked in one batched `gh pr list --state merged` call per
repository when needed). Before deleting each branch, the sweep SHALL log the branch name, its tip,
and the `git -C <repo> branch <name> <tip>` restore command to the day's log, and SHALL delete the
ref atomically with `git update-ref -d refs/heads/<branch> <tip>`. Without `--apply` it SHALL report
each matching branch as removable without deleting it. Branches with unmerged commits, `keep/*`
branches, and checked-out branches SHALL be left untouched.

Source: Brian, 2026-12-04, "i approve all high confidnce work. then anything else we can discuss later if anythign" (approving the root-cause fix for 1,709 accumulated local branches across `~/code2`).

#### Scenario: An orphan local branch whose commits are on main is pruned

- **GIVEN** a local branch not checked out in any worktree whose tip is an ancestor of origin/main or squash-merged onto origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the local branch is deleted and its restore command is written to the day's log

#### Scenario: An orphan local branch at a merged pull request head is pruned

- **GIVEN** a local branch not checked out in any worktree whose files origin/main later changed
- **AND** GitHub reports a merged pull request for that branch whose head commit equals the branch tip
- **WHEN** the sweep runs with `--apply`
- **THEN** the local branch is deleted and its restore command is written to the day's log

#### Scenario: Unmerged, keep, and checked-out orphan branches are preserved

- **GIVEN** an unmerged local branch, a `keep/saved` branch whose tip is on origin/main, and a merged orphan branch checked in dry-run mode
- **WHEN** the sweep runs
- **THEN** the unmerged branch and `keep/saved` stay even with `--apply`, and dry-run reports removable branches without deleting them
