# Task Plan

## Verbatim request

"and it seems to say that an agent is handling projections rather than hooks? ... ys" (wire `concept-page` and `plan-review` projections into `PostToolUse` `lockstep refresh` and `ship` `lockstep check project` auto-regeneration, and move projection regeneration into the Hooks lane on `docs/model/concept.yaml`)

## Deliverables

- Add `addon_projections_enabled()` and `refresh_addon_projections()` in `src/aes_addons/semantic_spectrum/plan_workflow.py` (idempotent, LF-safe, zero overhead when add-ons are `off`, safe when `origin/main` is absent in unit-test fixtures).
- Call `refresh_addon_projections()` from `src/lockstep/refresh_cli.py` (`PostToolUse` `lockstep refresh`) and `src/lockstep/checks_cli.py` (`lockstep check project`, invoked by `ship` auto-regen), staying strictly within `maintainability.max_prod_lines: 13750`.
- Update `docs/model/concept.yaml` (move projection regeneration into the Hooks lane), record the 2026-12-30 decision in `docs/decisions/DECISIONS.md`, update `openspec/specs/concept-page/spec.md`, add regression tests in `tests/addons/test_concept_page.py`, pass full `verify`, `gitleaks`, independent `publish-checker` (`Verdict: publish`), merge via `ship`, and refresh `aes-canonical/concept` live.

## Shortcuts / Left Out

- Consumer repos pick up automatic hook/`ship` add-on projection refresh automatically on their next canonical pin bump.

## Failure modes & controls

- `PostToolUse` `lockstep refresh` failing in repos without `origin/main` or halfway through editing `docs/model/concept.yaml`: controlled by catching `OSError`/`ValueError` inside `refresh_addon_projections()` while keeping `lockstep concept check` and `lockstep pre-push` strictly fail-closed.
- Exceeding core's blocking `13,750`-line cap: controlled by placing add-on refresh logic inside `src/aes_addons/semantic_spectrum/plan_workflow.py` and verifying with `lockstep check maintainability`.

## Decision

- Source: Brian, 2026-12-30: "and it seems to say that an agent is handling projections rather than hooks?" / "ys" (recorded in `docs/decisions/DECISIONS.md`).
