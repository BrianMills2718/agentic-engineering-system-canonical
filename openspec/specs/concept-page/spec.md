# concept-page Specification

## Purpose

Projects a single plain-English whole-repository Concept & Architecture page (`docs/generated/concept.md`) from existing normative files so a human can review and agree on a project's conceptual model in a few minutes without stitching together multiple files or reading code.

## Requirements

### Requirement: Render a plain-English whole-repo Concept and Architecture page

When `addons.concept-page` is configured in `lockstep.yaml` (`mode: off | warn | block`, default `off`, optional `output` path defaulting to `docs/generated/concept.md`), `lockstep concept render` SHALL project one deterministic Markdown page (`docs/generated/concept.md`) plus a companion structured `typed-graph/v1` JSON file (`docs/generated/concept.json` consumable by shared interactive viewers such as `GraphViewer`) directly from existing normative repository files:
1. Purpose and non-goals from `docs/GOAL.md` (when present);
2. Conceptual architecture from `docs/architecture/model.c4` (when present), preserving nested components, element `description` fields, dotted edges (rolled up cleanly to included parent nodes in high-level views so no connected system floats), and named `views {}`;
3. Key domain terms from `docs/model/glossary.yaml` (when present, supporting both `lockstep.glossary.v1` mapping and list shapes);
4. Active plain-English capabilities from `openspec/specs/*/spec.md` and declared hard boundaries from `addons.boundaries` in `lockstep.yaml`;
5. Accepted decisions from `docs/decisions/DECISIONS.md` and open questions from `docs/planning/open-questions.json` (separating human owner calls from agent housekeeping items).

`lockstep concept check` (and `lockstep pre-push` when `addons.concept-page.mode` is `block` or `warn`) SHALL verify that both the generated Concept Markdown and companion JSON exist and match the current normative sources, refusing stale or missing outputs in `block` mode with the runnable recovery command `lockstep concept render`.

Source: Brian, 2026-12-30: "yeah but i also want a more systematic way to be able to look at the normative architecture of something and see whether i agree with it conceptually, then aes should enforce that is what is built, and then also checking the output." / "if nothing else i would want to be able to drag around the nodes and click on nodes or edges for more info. i thought we had a better system for this already with aes".

#### Scenario: Rendering produces all conceptual sections and check passes when fresh

- **GIVEN** a repository with `addons.concept-page: {mode: block}`, `docs/GOAL.md`, `docs/architecture/model.c4`, `openspec/specs/sample/spec.md`, `docs/decisions/DECISIONS.md`, and `docs/planning/open-questions.json`
- **WHEN** `lockstep concept render` runs followed by `lockstep concept check`
- **THEN** `docs/generated/concept.md` is written containing the Purpose, Conceptual Architecture Mermaid diagram, Capabilities & Hard Boundaries, Accepted Decisions, and Open Questions sections, and `lockstep concept check` exits `0`

#### Scenario: Stale or missing Concept page is blocked in block mode

- **GIVEN** a repository with `addons.concept-page: {mode: block}` whose `docs/generated/concept.md` is missing or out of date after a `docs/GOAL.md` edit
- **WHEN** `lockstep concept check` runs
- **THEN** it exits `1` with a finding naming `docs/generated/concept.md` and instructing the caller to run `lockstep concept render`
