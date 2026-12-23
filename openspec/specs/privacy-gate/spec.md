# privacy-gate Specification

## Purpose

Blocks pushing unread commits to public GitHub repos until a privacy check has been recorded for the exact commit.

## Requirements

### Requirement: Publish only commits a privacy check read

After it has caught up with the default branch and before it pushes, `ship` SHALL list every commit of the branch that
is not on the default branch. Pure-deletion commits (non-octopus commits whose `--no-renames` patch adds zero content
lines, zero new files, and zero added or modified binary files, and whose commit message carries no secret-token
pattern) SHALL auto-pass without requiring a recorded privacy read and log that they were skipped. It SHALL go on when
every remaining commit has a recorded privacy read, or when
`gh repo view <owner/name> --json visibility` says `PRIVATE` or `INTERNAL` for every address `git remote get-url --push
--all origin` gives. Otherwise (a public repository, a push address that is not on GitHub, or a visibility or commit
list that cannot be read) it SHALL refuse with nothing pushed, naming the unread commits and the command that records a
read with the head filled in. A read SHALL be recorded by `ship --record-privacy-check <sha> --by <who>`, which covers
the commits up to `<sha>` and ships nothing, also when `<sha>` is empty. A record SHALL still cover a commit after a
rebase that keeps its message and added content, whatever the user's git diff settings, and SHALL not cover a commit
whose message or added content differs; a merge of three or more branches is covered only at the same commit id. When
every commit was read before `ship` rebased the branch and the rebase replayed only those, the rebased and
regenerated commits SHALL count as read, also when regenerating then fails. A host is on GitHub only when it is
`github.com`, or an SSH name that `ssh -G` resolves to it.
`--privacy-override "<reason>"` SHALL let the run go on, also when the commits cannot be listed, and append the reason
to the record file.

Source: Brian, 2026-11-28 ("continue", issue #1122); amended Brian, 2026-12-06 ("i approve all high confidence decisions") to auto-pass pure-deletion commits without a redundant LLM privacy subagent run.

#### Scenario: An unread commit on a public repository pushes nothing

- **GIVEN** a public repository and a branch with no recorded read
- **WHEN** ship runs
- **THEN** it exits 1, names the record command, and the branch is not on the remote

#### Scenario: A recorded read merges, and still counts after a rebase

- **GIVEN** a public repository and a read recorded at the branch head
- **WHEN** ship runs, including after the default branch moved and ship rebased the branch
- **THEN** it merges

#### Scenario: A commit added after the read is refused

- **GIVEN** a read recorded at a head, and one more commit that adds content
- **WHEN** ship runs
- **THEN** it exits 1, names only the new commit as unread, and the branch is not on the remote

#### Scenario: A private repository needs no read and an unreadable one is refused

- **GIVEN** a private repository, or one whose visibility cannot be read, or whose push address is public or not on GitHub
- **WHEN** ship runs with no record
- **THEN** only the private one merges

#### Scenario: A delete-only commit needs a read too

- **GIVEN** a public repository and an unread delete-only commit whose commit message carries a secret-token pattern
- **WHEN** ship runs
- **THEN** it exits 1 and the branch is not on the remote

#### Scenario: A clean delete-only commit auto-passes without a read

- **GIVEN** a public repository and an unread branch whose non-octopus commit only deletes lines and files with a clean commit message
- **WHEN** ship runs
- **THEN** it logs that the pure-deletion commit was skipped, exits 0, and pushes the branch

#### Scenario: A read follows ship's own rebase of a status page

- **GIVEN** a read branch whose status page conflicts with the default branch
- **WHEN** ship rebases it, regenerates the page and goes on
- **THEN** it merges without a second read

#### Scenario: A commit the default branch lost is not carried over as read

- **GIVEN** a read branch built on a commit that was then force-pushed off the default branch
- **WHEN** ship rebases the branch
- **THEN** it exits 1 and the branch is not on the remote

#### Scenario: An override ships and is recorded

- **GIVEN** a public repository with no record
- **WHEN** ship runs with `--privacy-override "reason"`
- **THEN** it merges and the record file holds the reason

### Requirement: Route gh by repository owner

`ship` and its `privacy_gate` visibility probe SHALL select the `gh` executable for a repository by its `origin` owner instead of hardcoding plain `gh`: use `SHIP_GH` when set, else plain `gh` when `GH_CONFIG_DIR` is explicitly set in the environment, else the `github_accounts:` wrapper configured for the `origin` owner in `graph-config.yaml` when available on `PATH`, else a matching `gh-<owner>` wrapper on `PATH` (case-insensitive, punctuation stripped), else plain `gh`.

Source: Brian, 2026-12-03 ("yes proceed", approving AES #1148 fix; issue filed 2026-12-02: "Fix: pick the gh config from the origin owner, as prune_merged_worktrees.py already does").

#### Scenario: Configured or PATH owner wrapper is used instead of plain gh

- **GIVEN** a repository whose `origin` remote belongs to an organization with a configured `github_accounts:` wrapper or matching `gh-<owner>` wrapper on `PATH` and no explicit `GH_CONFIG_DIR`
- **WHEN** `ship` resolves `gh` or runs a merge
- **THEN** every `gh` call uses that owner wrapper rather than plain `gh`

#### Scenario: Explicit GH_CONFIG_DIR keeps plain gh

- **GIVEN** a repository with an organization `origin` remote and `GH_CONFIG_DIR` set in the environment
- **WHEN** `ship` resolves `gh`
- **THEN** it uses plain `gh` so the caller's explicit config directory is honored
