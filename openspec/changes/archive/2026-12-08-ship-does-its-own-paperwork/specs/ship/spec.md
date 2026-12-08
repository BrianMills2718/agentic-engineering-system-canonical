## ADDED Requirements

### Requirement: Choose a check when the repository has no Makefile check

When `--check` is not given, `ship` SHALL use, in this order: the string `ship.check` in `lockstep.yaml` on the
default branch at `origin` (never the branch being shipped); `make check` when the top-level `Makefile`,
`makefile` or `GNUmakefile` defines a `check:` target; otherwise a default it builds from what the repository holds:
`git diff --check <merge base>` (whitespace errors and conflict markers in the merge's changes), then `npm test` when
`package.json` has a `scripts.test` entry, then the Python tests when a `tests/` folder or a top-level `test_*.py` file
exists (`uv run pytest -q` when `pyproject.toml` exists, else `uv run --no-project --with pytest python -m pytest -q`).
It SHALL print and log which check it chose and why (for the detected default, also how to declare one in `lockstep.yaml`). Whether a `check` target exists SHALL be asked of `make` (`make -q check`, exit 2 meaning no such
target) when no plain `check:` line is found. A `--check` given on the command line SHALL be used as given.

Source: Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs", approving the 2026-12-08 gate review
(aes-config `docs/plans/harness-todo.md`), which found 104 runs in 30 days refused only because the repository had no
`make check`, each re-run by hand with `--check`.

#### Scenario: A repository with no Makefile gets a detected check

- **GIVEN** a repository with no Makefile, a `pyproject.toml` and a `tests/` folder, and no `ship.check`
- **WHEN** ship runs without `--check`
- **THEN** it runs `git diff --check` against the merge base followed by `uv run pytest -q`, says it chose that because
  there is no Makefile check, and merges when it passes

#### Scenario: A Makefile with no check target is treated as no Makefile

- **GIVEN** a repository whose Makefile has no `check:` target and no `ship.check`
- **WHEN** ship runs without `--check`
- **THEN** it does not run `make check` and runs the detected default instead

#### Scenario: A declared check on the default branch wins

- **GIVEN** `lockstep.yaml` on the default branch with `ship: {check: "bash scripts/check_all.sh"}`, and a branch whose
  `lockstep.yaml` says `ship: {check: "true"}`
- **WHEN** ship runs without `--check`
- **THEN** it runs `bash scripts/check_all.sh`, the default branch's value

#### Scenario: An explicit check is used as given

- **GIVEN** a repository with a Makefile `check:` target
- **WHEN** ship runs with `--check 'make lint'`
- **THEN** it runs `make lint`

### Requirement: Regenerate generated text before the check

In a repository whose top-level Makefile runs `lockstep check project`, after the rebase and before the gates `ship`
SHALL run the regenerate command (`SHIP_REGENERATE`, default `uv run lockstep check project`). When it changes
tracked files or writes new files under `generated/`, `ship` SHALL commit exactly those as one commit through the
repository's commit hooks and check and merge that commit. When it writes any other new file, `ship` SHALL refuse
naming the files, with nothing pushed. When the command itself exits non-zero, `ship` SHALL print and log one line
saying so and go on, so the check decides.

Source: Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs", approving the 2026-12-08 gate review,
which found about 94 check failures in 30 days that were only generated text out of date (requirement text in
docstrings, generated wiki and status pages), each fixed by regenerating and shipping again.

#### Scenario: Stale generated text is regenerated and committed

- **GIVEN** a repository whose Makefile runs `lockstep check project`, and a branch whose docstring requirement text is
  out of date
- **WHEN** ship runs
- **THEN** it runs the regenerate command, commits the rewritten file, and checks and merges that commit

#### Scenario: Nothing to regenerate adds no commit

- **GIVEN** the same repository with generated text already current
- **WHEN** ship runs
- **THEN** it adds no commit and checks the branch head

#### Scenario: A repository whose check does not run the project check is left alone

- **GIVEN** a repository whose Makefile does not run `lockstep check project`
- **WHEN** ship runs
- **THEN** it does not run the regenerate command

### Requirement: Commit what the check regenerated and check again

When the check passes and leaves the tree changed (HEAD unchanged), and every change is a generated file (a file
under `generated/`, new or modified, or a modified `docs/status.md` or `docs/links.json`), `ship` SHALL commit those files as one commit through the repository's commit hooks, run
the gates that judge a new head again, and run the check once more on the new commit, merging it only when that check
passes and leaves the tree clean. When any change is something else (a modified source, lock or fixture file, a
new file outside `generated/`, a deleted file), or the check moved HEAD, `ship` SHALL refuse as before, naming the paths, with nothing pushed.

Source: Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs", approving the 2026-12-08 gate review,
which counted 42 refusals in 30 days that said "the check changed the tree", each fixed by committing what the check
wrote and shipping again.

#### Scenario: Files the check rewrote are committed and checked again

- **GIVEN** a check that passes and rewrites the tracked `docs/status.md`
- **WHEN** ship runs
- **THEN** it commits the file, runs the check again on the new commit, and merges that commit

#### Scenario: A source file the check rewrote is still refused

- **GIVEN** a check that passes and rewrites a tracked file that is not generated, such as `a.txt` or `uv.lock`
- **WHEN** ship runs
- **THEN** it refuses naming the file, and nothing is pushed

#### Scenario: A new file outside generated is still refused

- **GIVEN** a check that passes and writes a new untracked file `notes.txt` at the top level
- **WHEN** ship runs
- **THEN** it refuses naming `notes.txt`, and nothing is pushed
