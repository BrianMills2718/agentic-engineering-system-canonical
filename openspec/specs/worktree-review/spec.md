# Rescued Work Agent Review Issue

## Purpose

Posts a structured review comment to the configured GitHub issue after an `--apply` sweep rescues or refuses dirty idle lanes.

## Requirements

### Requirement: Hand rescued work to an agent for review

After an `--apply` run that rescued at least one lane or had a rescue refused, and when the
`review_issue_repo` setting names a repository, `aes-worktree-cleanup` SHALL add one comment to the open issue in
that repository titled `Review rescued worktrees` and labelled `owner:agent`, creating that issue with that label
when none is open. The comment SHALL list, for each rescued lane, the repository, the branch, the commit, the commit
subjects on the branch that are not on the remote default branch, the files the branch changes against that branch,
and the restore command, for each refused rescue the lane path and the refusal, and the idle dirty lanes kept
because their origin is not a private repository of the owner; it SHALL ask the agent that takes
the issue to review each branch and either finish work of real value as a normal pull request, or put it to the
person in plain words, or else leave the branch. GitHub SHALL be called through the gh command of
"settings-come-from-config" for that repository's owner. When the issue cannot be found, created or commented on, the
run SHALL log the failure and exit 1, and SHALL NOT undo any rescue. With no `review_issue_repo` the run SHALL say
in its report that no review issue is configured.

Source: Brian, 2026-12-08, harness plan step 1: after a run that rescued anything, open or update one `owner:agent`
issue in `code2-workspace` listing the rescued branches for an agent to review (finish work of real value as a PR or
raise it to Brian in plain words, else leave the branch); the nightly `work-taker` picks up `owner:agent` issues.

#### Scenario: A run that rescued a lane comments on the open review issue

- **GIVEN** `review_issue_repo` set, an open `owner:agent` issue titled `Review rescued worktrees` there, and an idle dirty lane that is rescued
- **WHEN** the sweep runs with `--apply`
- **THEN** that issue gets one comment naming the repository, the rescue branch, its commit subjects, its files and the restore command, and no new issue is created

#### Scenario: The first rescue opens the review issue

- **GIVEN** `review_issue_repo` set with no open issue of that title, and an idle dirty lane that is rescued
- **WHEN** the sweep runs with `--apply`
- **THEN** an issue titled `Review rescued worktrees` with the label `owner:agent` is created listing the branch

#### Scenario: A failed issue call keeps the rescue and fails the run

- **GIVEN** an idle dirty lane that is rescued and a gh command that exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the rescue branch stays on origin, the lane is removed, the log names the failed issue call, and the run exits 1

#### Scenario: A run with nothing rescued leaves the issue alone

- **GIVEN** `review_issue_repo` set and no lane to rescue
- **WHEN** the sweep runs with `--apply`
- **THEN** gh is not asked about the review issue
