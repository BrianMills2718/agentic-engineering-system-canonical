## ADDED Requirements

### Requirement: Publish only commits a privacy check read

After it has caught up with the default branch and before it pushes, `ship` SHALL list the commits of the branch that
are not on the default branch and add content (a line, a binary file or a new file). It SHALL go on when each has a
recorded privacy read or when `gh repo view --json visibility` says `PRIVATE` or `INTERNAL`. Otherwise (a public
repository, or a visibility or commit list that cannot be read) it SHALL refuse with nothing pushed, naming the
unread commits and the command that records a read with the head filled in. A read SHALL be recorded by
`ship --record-privacy-check <sha> --by <who>`, which covers the commits up to `<sha>` and ships nothing. A record
SHALL still cover a commit after a rebase that keeps its message and added content, and SHALL not cover a commit
whose message or added content differs. `--privacy-override "<reason>"` SHALL let the run go on and append the reason
to the record file. A branch whose commits add nothing SHALL not be checked, and ship SHALL say so.

Source: Brian, 2026-11-28, "continue", to the recommendation that `ship` enforce the privacy check (issue #1122).
Refusing, the override, the match on content and skipping delete-only commits are inferred by agent: publishing
cannot be undone, and an exact-head match would be invalidated by ship's own rebase.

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

#### Scenario: A private repository and a delete-only branch need no read

- **GIVEN** a private repository, or a branch whose commits only delete lines
- **WHEN** ship runs with no record
- **THEN** it merges; and a repository whose visibility cannot be read is refused

#### Scenario: An override ships and is recorded

- **GIVEN** a public repository with no record
- **WHEN** ship runs with `--privacy-override "reason"`
- **THEN** it merges and the record file holds the reason
