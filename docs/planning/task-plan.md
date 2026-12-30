# Task Plan

## Verbatim request

"make sure to document all the decisions and any open questions and do any other documentation updating then proceed" — implement Stage 1 (`concept-page`: whole-repo plain-English Concept & Architecture page) and Stage 2 (`boundary-guard`: declarative conceptual boundary allowlists in `lockstep.yaml`) as opt-in add-ons under `src/aes_addons/semantic_spectrum/` while keeping core production lines `<= 13,750`.

## Deliverables

- Record the 2026-12-30 decision in `docs/decisions/DECISIONS.md` and open question `Q72` in `docs/planning/open-questions.json`.
- Add OpenSpec specs `openspec/specs/concept-page/spec.md` and `openspec/specs/boundary-guard/spec.md` (`Source: Brian, 2026-12-30`).
- Implement `src/aes_addons/semantic_spectrum/concept_page.py` (`lockstep concept render|check`) and `src/aes_addons/semantic_spectrum/boundary_guard.py` (`lockstep boundaries check`), wire both into `src/lockstep/cli.py` and `src/lockstep/checks_cli.py` (`pre-push`), and dogfood `addons.concept-page: {mode: block}` on AES Canonical (`docs/generated/concept.md` marked `regenerable`).
- Add positive and negative-control unit tests (`tests/addons/test_concept_page.py`, `tests/addons/test_boundary_guard.py`), pass full `verify`, `gitleaks`, independent `publish-checker` (`Verdict: publish`), and merge via `ship`.

## Shortcuts / Left Out

- Stage 3 real-output review (`Inspect Output` + `Request fix`) lives in `personal-vps` `hive-dashboard` / `pipeline_runner` first until `Q72` settles whether to promote an `output_proof` contract into AES Canonical defaults.

## Failure modes & controls

- Core production line budget (`<= 13,750`) breached by wiring two new subcommands: keep all implementation under `src/aes_addons/semantic_spectrum/` (separate `2,500`-line add-on budget) and keep core wiring in `cli.py` / `checks_cli.py` to `<= 8` lines total.
- Stale `docs/generated/concept.md` or invalid boundary regex silently passing: both fail closed (`exit 1` for stale/violations in `block` mode, `exit 2` for invalid config/regex), covered by negative-control tests.

## Decision

- Source: Brian, 2026-12-30: "make sure to document all the decisions and any open questions and do any other documentation updating then proceed" (recorded in `docs/decisions/DECISIONS.md` and `Q72`).
