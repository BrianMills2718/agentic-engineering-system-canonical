# Task Plan

## Verbatim request

"i approve your recs" — Execute Wave 1 of the 2026-12-31 whole-repo sweep recommendations on `agentic-engineering-system-canonical`: verified surgical bugfixes, dead-code and permissive-fallback removal, the two approved spec refinements (`check-trace` partial missing source folders and `repo-doctor` `gate-drift`), and documentation/starter-template drift fixes.

## Deliverables

- Apply all verified Wave 1 fixes across core `src/lockstep/` and add-ons `src/aes_addons/`, deduplicate `tested_tree` into `plumbing/git_io.py`, delete dead `project_docstrings.missing_copies`, and stay within the blocking `13,750`-line core cap.
- Update `openspec/specs/check-trace/spec.md`, `openspec/specs/repo-doctor/spec.md`, `openspec/specs/project-docstrings/spec.md`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`, `docs/planning/open-questions.json`, `README.md`, and `template/` starter docs.
- Add regression and negative-control unit tests for every Wave 1 behavior change, pass full `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Wave 2 structural refactors (strict AST-verified Example-Table execution in `check_trace.py`, unified brace- and quote-aware C4 tokenizer in `plumbing/`, and AST reverse-dependency test selection in `verify.py`) ship immediately after Wave 1 in a dedicated follow-up PR.

## Output & Scale Check

- Run full `uv run --all-extras python -m lockstep.plumbing.verify`, `lockstep check maintainability`, `lockstep check docs`, `lockstep doctor`, `gitleaks`, and independent `publish-checker` against every changed line.

## Failure modes & controls

- Core production line budget (`13,750` lines): offset new fix lines by removing duplicate `_tested_tree` in `status_report.py` and dead `missing_copies()` in `project_docstrings.py`, verified by `lockstep check maintainability`.
- Existing starter-template or doctor tests asserting old `gate-drift` or template wording: run full pytest suite and align tests explicitly to the updated specs.

## Decision

- Source: Brian, 2026-12-31: "i approve your recs".
