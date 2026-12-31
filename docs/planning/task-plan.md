# Task Plan

## Verbatim request

"i approve" — Enforce committed justifications (`not_applicable`) for empty structural Concept page sections in `lockstep concept check`, allow simultaneous `workflow` and `pipeline` views, and dogfood concrete `pipeline:` + `addons.boundaries` (`zero-outbound-http`) on `agentic-engineering-system-canonical`.

## Deliverables

- Validate and project optional `not_applicable` justifications (`non_goals`, `glossary`, `capabilities`, `boundaries`, `decisions`) in `concept_page.py` and `spectrum_project.py`, blocking silently empty structural sections (`empty-concept-section`) and stale excuses (`stale-not-applicable`).
- Update `openspec/specs/concept-page/spec.md`, `docs/decisions/DECISIONS.md`, `docs/model/concept.yaml` (add concrete 4-stage `pipeline:` alongside `workflow:`), and `lockstep.yaml` (enable `addons.boundaries` `zero-outbound-http`).
- Add positive and negative-control tests in `tests/addons/test_concept_page.py`, pass full `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Consumer repository updates (multi-tab Concept viewer rendering and populating missing sections or `not_applicable` justifications) follow immediately once this canonical PR merges.

## Output & Scale Check

- Run full `uv run --all-extras python -m lockstep.plumbing.verify`, confirm `docs/generated/concept.json` includes both `workflow`, `pipeline`, `spectrum`, `boundaries` (`1`), and `not_applicable` (`{}`), and verify `core <= 13,750` lines and `addons <= 2,500` lines.

## Failure modes & controls

- Breaking minimal fixtures with empty sections: verified across all existing tests in `tests/addons/test_concept_page.py` and `tests/aes_addons/test_spectrum_project.py`.
- Exceeding per-file 500-line cap in `concept_page.py` or `spectrum_project.py`: kept under 500 lines and checked via `lockstep check maintainability`.

## Decision

- Source: Brian, 2026-12-30: "i approve".
