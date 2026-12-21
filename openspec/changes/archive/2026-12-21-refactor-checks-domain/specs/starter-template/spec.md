# starter-template Delta

## ADDED Requirements

### Requirement: A fresh copy rewrites its results page after each commit

A fresh copy of the template SHALL run `lockstep check project` from a tracked `post-commit` hook (`.githooks/post-commit`, a lefthook `post-commit` job), so that its git-ignored `generated/wiki/results.md` gives pass or fail for the new commit when the commit holds the files `make check` tested.

Source: Brian, 2026-11-27 18:50: "Pass or fail only appears after make check on that exact commit, and it isn't written back into this page". Running it from a post-commit hook is inferred by agent: the pre-commit hook runs before the commit exists, so it cannot name it.

#### Scenario: A commit in a fresh copy rewrites the results page

- **GIVEN** a fresh copy of the template
- **WHEN** its hooks are read
- **THEN** `.githooks/post-commit` is executable and runs lefthook's `post-commit` jobs, and `lefthook.yml` has a `post-commit` job that runs `lockstep check project`
