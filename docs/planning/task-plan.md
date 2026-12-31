# Task Plan

## Verbatim request

"am noticing that all these concept pages seem to have the glossary but not the other aspects of the semantic spectrum. is there a reason for that?" / "files must be justified in their existence (i.e. they can't just proliferate)" / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'"

## Deliverables

- Add strict leaf 1-behavior module `src/aes_addons/semantic_spectrum/spectrum_project.py` (`openspec/specs/spectrum-project/spec.md`) statically extracting and fail-closed verifying all 11 Semantic Spectrum rungs (with optional explicit `sources:` for language-agnostic repos and secret-safe TOML key-name-only schema extraction).
- Wire `semantic_spectrum.py` to delegate rung verification to `spectrum_project.verify_rungs` and support optional `source`/`sources` on rung configs.
- Wire `concept_page.py` to emit additive `"spectrum"` in `docs/generated/concept.json` (`lockstep.concept.v1`), render `## 6. Semantic Spectrum (Source-Projected)` in `docs/generated/concept.md`, auto-project `model.c4`-linked `zones[].nodes`, and enforce configurable `require_grounded_authority` (blocking `illustrative` cells and `policy_ref`-only `blocked` claims) and `require_c4_zone_coverage` (excluding external `system` nodes by default).
- Generalize `check_docs.py` clean-folder checking with opt-in `docs.clean_folders` in `lockstep.yaml` (zero brownfield breakage, net `<= 0` core lines staying `<= 13,750`).
- Dogfood on canonical (`lockstep.yaml` `docs.clean_folders`, grounded `docs/model/concept.yaml` with `model.c4` `nodes:`), add positive and negative-control tests (including Spec Example Table execution), and dry-verify read-only against live consumer repositories.

## Shortcuts / Left Out

- `template/lockstep.yaml.jinja` `document_homes` trimming is left out of this PR to keep scope focused on Semantic Spectrum/Concept anti-drift and avoid breaking unrelated locked `starter-template` contracts.
- `check_docs._check_glossary_coverage` intentionally keeps `docs/reference/glossary.md` auto-detection rather than mixing code-module filenames into domain `docs/model/glossary.yaml`.
- Cross-repo service registry / cross-repo drift stays parked under `Q73`.

## Failure modes & controls

- Circular import or duplicate code between `concept_page.py`, `semantic_spectrum.py`, and `spectrum_project.py`: controlled by making `spectrum_project.py` a strict leaf module owning `parse_c4_model`, `stamp_authority_evidence`, and `check_concept_integrity`.
- Secret leakage from `config/*.toml` into committed `concept.md`/`concept.json`: controlled by projecting TOML section and key names ONLY, never values, verified by negative-control test.
- Unenforced `blocked` claims laundered via `docs/GOAL.md` or prose-only `illustrative` cells: refused by `unenforced-block-claim` and `ungrounded-authority-cell`, verified by negative-control tests.
- Core line ceiling (`13,750`) or 500-line per-file cap exceeded: controlled by loop-compacting `checks_config.py`/`check_docs.py` (net `<= 0` core lines) and keeping every file `< 460` lines.

## Output & Scale Check

- Verified on canonical: all 11 Semantic Spectrum rungs render cleanly into `docs/generated/concept.md` (`## 6. Semantic Spectrum (Source-Projected)`) and `docs/generated/concept.json` (`8` active rungs, `3` skipped with reasons, `55` specs / `205` requirements / `582` scenarios / `6` locked examples / `206` links), canonical's own `docs/model/concept.yaml` grounded all `authority_matrix` cells and linked all `7` `model.c4` packages via `nodes:`, and `maintainability` passed with `0` findings (`<= 13,750` core lines and `< 2,500` add-on lines).
- Dry-ran read-only against two live consumer repositories: caught `1` empty active `instances` rung plus `4` uncovered `model.c4` packages, `6` ungrounded authority cells, and `1` unenforced `blocked` claim on a greenfield consumer while cleanly excluding external `system` nodes, and produced `0` false positives (`RESULT docs findings=0 exit=0`) on an existing brownfield consumer.

## Decision

- Source: Brian, 2026-12-30: "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'" (recorded in `docs/decisions/DECISIONS.md`).
