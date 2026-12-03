## MODIFIED Requirements

### Requirement: Prepare a fresh worktree's environment before the check

Before running the check, `scripts/ship.py` SHALL run `uv sync --all-extras` when the repository top
has a `uv.lock` or `pyproject.toml` and the check is a `make` command (the repository's own Makefile check,
which the default `make check` is) — even when `.venv` already exists, so an empty or partial `.venv` gets
all extras — and `npm ci` when it has a `package-lock.json` and no `node_modules`. A `--check` that is not a
`make` command SHALL NOT trigger `uv sync`, and when `.venv` is absent ship SHALL print one line saying it was
skipped. Each step that runs SHALL be a logged step, and a nonzero exit SHALL stop the run with nothing pushed
and SHALL remove `.venv` or `node_modules` only when that folder did not exist before the step. A present
`node_modules` SHALL be left alone.

Source: inferred by agent from a 14-day audit of `~/code2/.ship-logs/`: fresh worktrees failed the check for a missing `.venv` or `node_modules` (three wasted runs of about 2.5 minutes in one session). Changed 2026-11-17 on Brian's instruction: research_v3 could not ship a hook-only change with `--check` because `uv sync` failed on open-web-retrieval and left an empty `.venv`. Updated 2026-12-03 for #1018 and #1084: an empty or partial `.venv` created by `uv run` still needs `uv sync --all-extras` before `make check` while preserving a pre-existing `.venv` on failure.

#### Scenario: A fresh worktree gets its environment before the check

- **GIVEN** a clean branch with `pyproject.toml` and `package-lock.json` but no `.venv` or `node_modules`
- **WHEN** ship runs with the Makefile check (`make check`), which needs both
- **THEN** it runs `uv sync --all-extras` and `npm ci` first, merges and exits 0, and a later non-Makefile run with both present runs neither while a later Makefile run leaves `node_modules` alone

#### Scenario: A failing environment setup pushes nothing

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and `uv sync` exiting 1
- **WHEN** ship runs the Makefile check
- **THEN** it exits 1 without running the check, and the branch is not on the remote

#### Scenario: A failing environment setup leaves no empty folder

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and a `uv sync` that exits 1 after creating an empty `.venv`
- **WHEN** ship runs the Makefile check
- **THEN** it exits 1 and the `.venv` no longer exists

#### Scenario: A custom check does not sync the python environment

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and a `uv sync` that would exit 1
- **WHEN** ship runs with `--check` set to a command that is not a `make` command
- **THEN** `uv` is never called, the check runs, the branch merges and ship exits 0

#### Scenario: A Makefile check resyncs an existing virtual environment and keeps it on failure

- **GIVEN** a clean branch with `pyproject.toml` and an existing `.venv`
- **WHEN** ship runs `make check` and `uv sync --all-extras` first succeeds and later exits 1
- **THEN** `uv sync --all-extras` runs on the existing `.venv` and a failing sync exits 1 without deleting the pre-existing `.venv`
