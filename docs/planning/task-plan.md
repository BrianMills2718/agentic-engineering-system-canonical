# Task Plan

## Verbatim request

Fix issue 1267: test-first drops the repository's own .venv site-packages so pytest cannot read pluggy metadata; keep installed packages while still dropping in-tree source and test paths, with a test that fails before the fix

## Deliverables

- `lockstep check test-first` keeps import paths inside the running Python's own installation (`sys.prefix`), so a `.venv` inside the repository keeps pytest's plugin metadata (issue 1267).
- It still drops every other import path under the repository root, so an editable install cannot load current source into the base run.
- New spec requirement in `check-test-first` with two scenarios; a test for each. The installed-packages test fails before the fix; the editable-install test fails when the path filter is disabled.

## Shortcuts / Left Out

- Changing AGENTS.md install instructions to `uv sync` (the issue's second option) is left out; the check fix removes the failure either way.

## Failure modes & controls

- A `.pth` that points back into the current tree from inside `.venv` would still be kept; uv and pip write editable paths to the source folder, not into the venv, so this is not guarded.

## Code vs. Agent Boundaries

- None

## Output & Scale Check

- None (no agent output)

Agent call:
- confidence: high
- reversible: true
- reason: Small bug fix for issue 1267 requested by Brian's 2026-12-31 task (lift the skipper pin pause); one-line path filter change with a failing-first test.
