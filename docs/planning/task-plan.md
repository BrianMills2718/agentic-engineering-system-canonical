# Task Plan

## Verbatim request

"if you agree i would say 1-3" (PR 1: zero-core-line add-on hardening + `concept.yaml` referential integrity + fail-closed `boundary_guard` + `plan_workflow` parity + refresh ordering & error surfacing)

## Deliverables

- Add `check_concept_integrity()` and `stamp_authority_evidence()` in `src/aes_addons/semantic_spectrum/semantic_spectrum.py` wired into `concept_page.py` (blocking broken zone links, workflow lanes, `boundary_ref` IDs, and missing `test:` paths; stamping `evidence_status: verified_ref | illustrative`), and fix the two broken test paths in canonical's `docs/model/concept.yaml`.
- Harden `src/aes_addons/semantic_spectrum/boundary_guard.py` (reject unknown rule keys, empty or `..`/absolute roots, add `.jsx`/`.tsx`/`.mts`, fail closed on unreadable files).
- Fix `src/aes_addons/semantic_spectrum/plan_workflow.py` (evaluate offline `require_plan_lines` when `mode: off`, return `(rewritten, errors)` from `refresh_addon_projections`, emit valid JSON on `--json` errors) and run add-on refresh before wiki/catalog staging in `refresh_cli.py` and `checks_cli.py` with net `<= 0` core line growth.
- Add unit + negative-control tests, pass `pre-push`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Core surgical bugfixes (`ship.doc_check` deletion, cached `ship_budget` validation, JS `contract_lock`, `privacy_gate` regex, `edit_guard` malformed-YAML fix, `worktree_settings` YAML plumbing) land in PR 2 immediately after PR 1 merges.

## Failure modes & controls

- Concept theater (free-text `test:` paths or boundary claims drifting from reality): controlled by `check_concept_integrity()` failing closed in `lockstep concept check` and verified by `test_concept_integrity_blocks_broken_refs_and_stamps_evidence_status`.
- Core line budget (`13,748 / 13,750`) exceeded: controlled by placing integrity logic in `src/aes_addons/` and keeping `refresh_cli.py`/`checks_cli.py` net `<= 0` lines (verified by `lockstep check maintainability`).

## Decision

- Source: Brian, 2026-12-30: "if you agree i would say 1-3" (recorded in `docs/decisions/DECISIONS.md`).
