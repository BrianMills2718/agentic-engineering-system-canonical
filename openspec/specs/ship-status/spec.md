# ship-status Specification

## Purpose

Posts the `ship` pass/fail commit status to GitHub and configures the branch protection ruleset.

## Requirements

### Requirement: ship posts a commit status on the checked commit

After the check passed (or was skipped because the same tree already passed it) on the exact commit being merged, and after that commit is pushed, `ship` SHALL post a GitHub commit status on it with context `ship`, state `success`, and a description naming the check and the tree hash, before merging the pull request (`gh api repos/{owner}/{repo}/statuses/{sha}`). When posting fails, `ship` SHALL log the failure and still merge; GitHub itself refuses the merge when a ruleset requires the status. `ship.post_status` in `lockstep.yaml` on the default branch (`true` default, or `false`) SHALL switch the post off; any other value SHALL refuse the merge naming the setting.

Source: Brian, 2026-12-09, open question 1 ("on b yes": a GitHub ruleset on `main` requiring a status check only `ship` posts); Brian, 2026-12-10 ("i want all fo thee done").

#### Scenario: The status is posted between push and merge

- **GIVEN** a passing check
- **WHEN** `ship` merges
- **THEN** it posts a `ship` success status on the checked head after the push and before the merge

#### Scenario: A failed post does not stop the merge

- **GIVEN** a status post that GitHub refuses
- **WHEN** `ship` merges
- **THEN** the failure is logged and the merge proceeds

#### Scenario: The setting false posts nothing

- **GIVEN** `ship.post_status: false` on the default branch
- **WHEN** `ship` merges
- **THEN** no status is posted

### Requirement: A command sets the ship ruleset on a repository

`ship-ruleset --repo OWNER/NAME` SHALL create, or update when one named `ship` exists, a repository ruleset named `ship` on the default branch (`~DEFAULT_BRANCH`) requiring the status check `ship`, active, with no bypass actors and no up-to-date requirement, and SHALL enable GitHub's `delete_branch_on_merge` repository setting (`PATCH repos/OWNER/NAME`) when it is not already `true`. It SHALL be idempotent, `--dry-run` SHALL print the repository's visibility and the requests it would send without sending them, and `--remove` SHALL delete only the `ship` ruleset (the recovery path when the rule blocks a needed merge).

Source: Brian, 2026-12-09, open question 1 ("on b yes"); Brian, 2026-12-10 ("i want all fo thee done"); Brian, 2026-12-30 ("yes": also enable `delete_branch_on_merge` on repositories configured via `ship-ruleset`).

#### Scenario: A repository without the ruleset gets one

- **GIVEN** a repository with no `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it creates one requiring the `ship` status check on the default branch

#### Scenario: Running it again updates rather than duplicates

- **GIVEN** a repository with a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it updates that ruleset and creates no second one

#### Scenario: Dry run sends nothing

- **GIVEN** any repository
- **WHEN** `ship-ruleset --repo o/r --dry-run` runs
- **THEN** it prints the visibility and the request and sends no write

#### Scenario: Remove deletes the ship ruleset

- **GIVEN** a repository with or without a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r --remove` runs
- **THEN** it deletes the `ship` ruleset when one exists and sends no write when none does
