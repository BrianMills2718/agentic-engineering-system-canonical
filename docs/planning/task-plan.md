# Task Plan

## Verbatim request

"if nothing else i would want to be able to drag around the nodes and click on nodes or edges for more info. i thought we had a better system for this already with aes" — "yes"

## Deliverables

- Upgrade `src/aes_addons/semantic_spectrum/concept_page.py` to parse nested `model.c4` elements, `description` strings, dotted relationships (with parent rollup in high-level views so zero connected nodes float), named `views {}`, `lockstep.glossary.v1` dict glossaries, and Brian-first open questions.
- Emit companion `docs/generated/concept.json` (`lockstep.concept.v1` containing `typed-graph/v1` views consumable directly by the shared Representation Router `GraphViewer`) alongside `docs/generated/concept.md`, and verify both in `lockstep concept check`.
- Update `openspec/specs/concept-page/spec.md`, `tests/addons/test_concept_page.py`, and regenerated `docs/generated/concept.md` + `docs/generated/concept.json`, pass full `verify`, `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Serving the interactive `GraphViewer` UI in `personal-vps` `apps/hive-dashboard/server.py` lands in the immediately following `personal-vps` PR once this canonical add-on merges.

## Failure modes & controls

- High-level `model.c4` views hiding edges from nested components (causing floating nodes): controlled by `_resolve_node_in_view()` rolling nested endpoints up to their included parent and verified in `test_concept_render_and_fresh_check`.
- `lockstep.glossary.v1` dict glossaries silently skipped: controlled by supporting both dict and list `terms:` shapes and verified in `test_concept_render_and_fresh_check`.

## Decision

- Source: Brian, 2026-12-30: "if nothing else i would want to be able to drag around the nodes and click on nodes or edges for more info. i thought we had a better system for this already with aes" / "yes".
- Agent call: Emit companion `typed-graph/v1` `concept.json` from `concept_page.py` so `hive-dashboard` reuses existing `graph-viewer.js` directly (confidence: high, reversible: true, reason: eliminates static Mermaid limitations and reuses Brian's existing shared viewer with zero core line increase).
