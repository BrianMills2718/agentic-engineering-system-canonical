# Reconcile ship environment preparation spec with existing-venv resync

Plan size: small

Closes: ship/prepare-a-fresh-worktree-s-environment-before-the-check
Wording-only: ship/a-fresh-worktree-gets-its-environment-before-the-check

## Why

PR #1161 (`b625ea246`) updated `src/lockstep/ship.py:prepare_environment` to close #1018 and #1084 by running `uv sync --all-extras` before every Makefile check even when `.venv` already exists (such as an empty `.venv` from `uv run --no-sync` or a `.venv` without dev extras from `uv run ship`), while preserving a pre-existing `.venv` on failure. `openspec/specs/ship/spec.md` still stated the older "no `.venv`" rule.

## What changes

- Modify `ship/prepare-a-fresh-worktree-s-environment-before-the-check` to match the resync-on-Makefile-check behavior and preserve pre-existing `.venv` on failure while leaving `node_modules` alone.
- Update `tests/test_ship.py` to test both the non-Makefile skip and the Makefile resync + preserve-on-failure contract under `@pytest.mark.req`.

## Prior art

- `uv sync --all-extras` (off-the-shelf `uv`) is idempotent (~0.3s when synced) and already handles empty, partial, and up-to-date `.venv` directories without custom environment probing.
