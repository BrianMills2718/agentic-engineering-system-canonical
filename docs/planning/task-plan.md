# Task Plan

## Verbatim request

"i approve your recs" — Execute Wave 2 of the 2026-12-31 whole-repo sweep recommendations on `agentic-engineering-system-canonical`: strict AST/outcome Example-Table execution verification, a unified quote- and brace-aware LikeC4 parser replacing the three divergent regex parsers, and AST reverse-dependency test selection in `verify.py`.

## Deliverables

- Upgrade `check_trace.py:_unexecuted_example_findings` and `openspec_io.py` to enforce AST-verified `spec_examples(sid)` calls (or working-tree `.code2check/example-results.json` outcomes) across both `openspec/specs/` and active `openspec/changes/` deltas, removing comment/substring bypasses.
- Replace the three regex C4 parsers in `spectrum_project.py`, `plan_review.py`, and `concept_page.py` with one quote-, comment-, and brace-aware `parse_c4()` parser in `spectrum_project.py`.
- Upgrade `verify.py:_changed_test_targets` to compute an AST reverse-dependency import closure from changed `src/` modules to downstream tests with safe full-suite fallback.
- Add positive and negative-control unit tests for all three refactors, pass full `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- No new CLI flags or config keys added; all three improvements tighten existing mechanisms cleanly within canonical's blocking `13,750`-line core cap.

## Output & Scale Check

- Run full `uv run --all-extras python -m lockstep.plumbing.verify`, `lockstep check maintainability`, `lockstep check docs`, `lockstep check trace`, `gitleaks`, and independent `publish-checker` against every changed line.

## Failure modes & controls

- Core production line budget (`13,750` lines) and 500-line per-file cap (`spectrum_project.py`): verified via `lockstep check maintainability` (`new=0 head_findings=0`).
- False negatives on dynamically imported modules in `verify.py`: every changed `src/` file with zero static reverse-dependency tests (and any non-code/shared helper edit like `conftest.py` or `pyproject.toml`) falls back to the full test suite.

## Decision

- Source: Brian, 2026-12-31: "i approve your recs".
