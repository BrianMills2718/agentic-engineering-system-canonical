# Idle Dirty Worktree Rescue

## Purpose

Saves uncommitted work in idle private-repo worktrees onto secret-scanned backup branches before cleanup.

## Requirements

### Requirement: Rescue idle uncommitted work to a pushed branch

`aes-worktree-cleanup` SHALL rescue a lane that has uncommitted changes (tracked edits or untracked files that are
not ignored) when all hold: it passes every other keep check of "Remove finished lanes and report the rest" and
"Archive then remove idle unmerged lanes" (ignored non-cache files under 1 MiB, not in use by a process or a systemd
user unit, not locked, not passed as `--keep-lane`, no submodules, not at the hidden removal path); no merge,
rebase, cherry-pick, revert or bisect is in progress and no path is unmerged; it has been idle for at least the
`rescue_after_hours` setting (the archive limit, with the same overrides; 0 or less turns rescue off), where idle
counts from the newest of the lane's git metadata times and the modification times of its changed files;
`--merged-lane` SHALL NOT shorten this wait; and origin's GitHub owner is the `owner:` setting and GitHub, asked
through that owner's gh wrapper, reports the repository private. A dirty idle lane that fails only the last check
SHALL be kept with the reason `uncommitted changes; not rescued: origin is not a private repository of the owner`,
because a rescue push publishes the work, and SHALL be listed in the next review-issue comment. Every keep check
SHALL run before anything is committed. A dirty lane idle less than the limit SHALL be kept with the reason
`uncommitted changes`.

The rescue SHALL: create the branch `rescue/<lane folder name>-<YYYYMMDD>` at the lane's HEAD (a name that exists
locally or on origin gets `-2`, `-3` and so on appended); stage everything with `git add -A`, so ignored files stay
out; scan the staged changes with `gitleaks git --staged` (gitleaks missing from `PATH` counts as a refusal, so
an unscanned rescue is never pushed); commit with the repository's commit hooks running; push that branch to origin with the push hooks running;
and read the branch back with `git ls-remote origin refs/heads/<branch>`. Only when the remote holds exactly the
local commit SHALL the lane, now clean and with its tip on a remote branch, be removed as in "Archive then remove
idle unmerged lanes" (no second idle wait, but the in-use and move-aside steps still apply), with the rescue branch
kept; a removal that then fails SHALL leave the lane on its pushed rescue branch, reported as rescued but kept. Nothing SHALL pass `--no-verify`, `--force` or any other flag
that skips a check. When the scan, the commit or the push is refused, or the read-back differs, the lane SHALL be
put back (the rescue branch reset to the original commit keeping every file, so all changes are uncommitted and
none is staged; the original branch or detached commit checked out again; the local rescue branch then deleted
with `git branch -d`), kept with the reason `rescue refused: <step>: <first line of the tool's output>`, and the
refusal SHALL be written to the day's log and the review issue. A branch the push or read-back left on origin SHALL
be left there and named in the refusal. The put-back rewrites the lane's HEAD and index, so the idle clock starts
again and the rescue is next tried after another full limit. A rescue SHALL NOT fail the run. Each rescue SHALL append to the day's log the repository, the branch, the commit, the files it holds and the
command `git -C <repo> worktree add <path> <branch>` that brings the lane back. Without `--apply` the lane SHALL
only be listed as rescuable, with nothing committed or pushed.

Source: Brian, 2026-12-08 (`code2-workspace` `agents/topics/git-and-repositories.md`, "Deletion exceptions": "i will
turst your jdugemnt on juice to suqueeze"): an abandoned worktree with uncommitted work is committed to a
`rescue/<name>-<date>` branch, the remote is confirmed to hold that exact commit, and only then is the folder
removed; a commit or push check that refuses the rescue is fixed, never bypassed.
Source of the private-repository limit, the secret scan, the in-progress-operation check, the file-time idle
signal and the one-run-at-a-time lock: inferred by agent and by the 2026-12-08 pre-build contract audit (a push to a
public repository publishes work nobody reviewed; `git add -A` stages any untracked file, and many repositories run
no commit hooks; `git add -A` during a conflict commits conflict markers; editing files changes none of git's own
times; `ship`'s post-merge sweep and the 10-minute timer can overlap, and a rescue with hooks can outlast 10 minutes).

#### Scenario: An idle dirty lane is rescued and removed

- **GIVEN** a lane of a private repository of the owner with an uncommitted edit and an untracked file, idle past the rescue limit, holding an ignored small `.claude/hook_log.jsonl`
- **WHEN** the sweep runs with `--apply`
- **THEN** origin holds `rescue/<name>-<YYYYMMDD>` at a commit with the edit and the untracked file but not the ignored file, the lane folder is gone, the local rescue branch stays, and the day's log names the branch, the commit and the restore command

#### Scenario: A refused commit leaves the lane as it was

- **GIVEN** an idle dirty lane whose repository's pre-commit hook exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays on its original branch with its changes uncommitted, no rescue branch exists locally or on origin, and the lane is listed as `rescue refused: commit`

#### Scenario: A refused push leaves the lane as it was

- **GIVEN** an idle dirty lane whose repository's pre-push hook exits 1
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays on its original branch with its changes uncommitted, no local rescue branch remains, origin has no rescue branch, and the lane is listed as `rescue refused: push`

#### Scenario: A staged secret stops the rescue

- **GIVEN** an idle dirty lane whose untracked file holds a string gitleaks reports as a secret
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed or pushed, the lane stays on its original branch with the file untracked, and it is listed as `rescue refused: scan`

#### Scenario: A dirty lane of a public repository is kept

- **GIVEN** an idle dirty lane whose origin GitHub reports public
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed or pushed and the lane stays with the reason `uncommitted changes; not rescued: origin is not a private repository of the owner`

#### Scenario: A lane in the middle of a rebase is kept

- **GIVEN** an idle dirty lane with a rebase in progress
- **WHEN** the sweep runs with `--apply`
- **THEN** nothing is committed and the lane stays, listed as having a git operation in progress

#### Scenario: A lane edited recently is not rescued

- **GIVEN** a dirty lane whose git metadata is older than the rescue limit but whose edited file changed an hour ago
- **WHEN** the sweep runs with `--apply`
- **THEN** the lane stays, listed as having uncommitted changes

#### Scenario: A taken rescue name gets a suffix

- **GIVEN** an idle dirty lane and an existing `rescue/<name>-<YYYYMMDD>` branch on origin at another commit
- **WHEN** the sweep runs with `--apply`
- **THEN** the rescue goes to `rescue/<name>-<YYYYMMDD>-2` and the existing branch is unchanged

#### Scenario: Without apply a dirty lane is only listed as rescuable

- **GIVEN** an idle dirty lane that would be rescued
- **WHEN** the sweep runs without `--apply`
- **THEN** it is listed as rescuable, nothing is committed or pushed, and the lane stays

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
