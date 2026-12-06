## ADDED Requirements

### Requirement: Run fast checks on a separate lane for doc-only branches

When `ship` runs with the default check command (`make check`), `SHIP_DOC_FAST` is not `0`, the repository `Makefile` defines a `fast:` target, and every file changed between the default branch merge-base and `HEAD` is a Markdown file (`.md`) outside `tests/` and `template/`, `ship` SHALL run `make fast` using a separate lightweight check-slot pool (`check-slots-fast`, capacity `$SHIP_FAST_SLOTS`, default `4`) instead of waiting on the heavy `check-slots` queue. Explicit `--check` commands, non-doc changes, repositories without a `fast:` Makefile target, or `SHIP_DOC_FAST=0` SHALL run on the normal check path.

Source: Brian, 2026-12-06, "fix ship now" (solving multi-minute doc-only merge delays across repositories).

#### Scenario: A doc-only branch with a Makefile fast target uses make fast on the fast slot lane

- **GIVEN** a clean branch changing only `.md` files outside `tests/` and `template/` in a repository whose `Makefile` declares `fast:`
- **WHEN** `ship` resolves the check command and runs the tree check
- **THEN** it selects `make fast` on the `check-slots-fast` lane without waiting on occupied heavy `check-slots`

#### Scenario: A branch changing a Python file or setting SHIP_DOC_FAST=0 uses the normal check

- **GIVEN** a branch that changes any non-`.md` file (or a `.md` file under `tests/` or `template/`), or a run with `SHIP_DOC_FAST=0` or a custom `--check`
- **WHEN** `ship` resolves the check command
- **THEN** it keeps the requested check command on the standard `check-slots` lane

### Requirement: Retry transient base-branch-modified merge races

When `gh pr merge --match-head-commit <head>` fails with output containing `Base branch was modified`, `ship` SHALL retry the exact same merge command (still pinned to `<head>`) up to `$SHIP_MERGE_RETRIES` times (default `2`) with `$SHIP_MERGE_RETRY_DELAY` seconds between attempts (default `2.0`). Any other merge error SHALL fail immediately without retrying.

Source: Brian, 2026-12-06, "fix ship now" (avoiding wasted full re-runs when another PR merges concurrently on disjoint files).

#### Scenario: A transient base-branch-modified error succeeds on retry

- **GIVEN** `gh pr merge` returns exit 1 with `Base branch was modified` on attempt 1 and exit 0 on attempt 2
- **WHEN** `ship` merges the pull request
- **THEN** it logs the retry, retries with the same `--match-head-commit`, and returns exit 0

#### Scenario: A non-transient merge error fails without retrying

- **GIVEN** `gh pr merge` returns exit 1 with a merge conflict error
- **WHEN** `ship` merges the pull request
- **THEN** it fails after one attempt without retrying

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include `lockstep-fast` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes `lane_sweep.py` after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so `lane_sweep.py` can import `lockstep` modules without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup).

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so `lane_sweep.py` imports `lockstep` cleanly
