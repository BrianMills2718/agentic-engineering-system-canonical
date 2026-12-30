# Task Plan

## Verbatim request

"yeah this seems helpful... what do you recommend? ... yes" (approving the 4-tab Zones + Workflow/Pipeline + trimmed active-actor Authority Matrix + secondary GraphViewer architecture in AES Canonical and consumer repos)

## Deliverables

- Upgrade `src/aes_addons/semantic_spectrum/concept_page.py` (keeping it strictly `< 500` lines and zero direct `yaml` imports) to load optional `docs/model/concept.yaml` (`zones`, `workflow`, `pipeline`, `authority_matrix`) via `lockstep.plumbing.config_io.parse_yaml_mapping`, synthesize automatic `zones` from `model.c4` when omitted, fail closed on unknown keys or invalid YAML shapes, and emit all four views into `docs/generated/concept.json`.
- Author AES Canonical's own `docs/model/concept.yaml` (Zones, Swimlane Workflow, trimmed active-actor Authority Matrix), record the 2026-12-30 decision in `docs/decisions/DECISIONS.md`, close `Q72` in `docs/planning/open-questions.json`, and update `openspec/specs/concept-page/spec.md`.
- Add unit + negative-control tests in `tests/addons/test_concept_page.py` (covering `docs/model/concept.yaml` loading, auto-zone fallback, and malformed YAML rejection), pass full `verify`, `gitleaks`, independent `publish-checker` (`Verdict: publish`), and merge via `ship`.

## Shortcuts / Left Out

- The 4-tab interactive web renderer in `personal-vps` `apps/hive-dashboard/server.py`, narrowed Tier 1 / safe-deploy authority rules, and rollout to `thesis` and `claim-extraction` land immediately after this canonical PR merges.

## Failure modes & controls

- `concept_page.py` breaching the 500-line `file-growth` cap or importing `yaml` directly: controlled by reusing `parse_yaml_mapping` from `lockstep.plumbing.config_io` and keeping the module under 495 lines (verified by `lockstep check maintainability`).
- Malformed or unknown keys in `docs/model/concept.yaml` silently producing blank tabs: controlled by `_load_concept_views()` raising `ValueError` (exit `2`) and verified by a dedicated negative-control test.

## Decision

- Source: Brian, 2026-12-30: "yeah this seems helpful... what do you recommend? ... yes" (recorded in `docs/decisions/DECISIONS.md`).
