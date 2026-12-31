# concept-page Specification

## Purpose

Projects a single plain-English whole-repository Concept & Architecture page (`docs/generated/concept.md` + `docs/generated/concept.json`) from existing normative files so a human can review and agree on a project's conceptual model in a few minutes without stitching together multiple files or reading code.

## Requirements

### Requirement: Render a plain-English whole-repo Concept and Architecture page

When `addons.concept-page` is configured in `lockstep.yaml` (`mode: off | warn | block`, default `off`, optional `output` path defaulting to `docs/generated/concept.md`, `require_grounded_authority` defaulting to `true`, `require_c4_zone_coverage` defaulting to `true`, and `zone_exclude_kinds` defaulting to `["system"]`), `lockstep concept render` SHALL project one deterministic Markdown page (`docs/generated/concept.md`) plus a companion structured `lockstep.concept.v1` JSON file (`docs/generated/concept.json` consumable by shared interactive viewers) directly from existing normative repository files:
1. Purpose and non-goals from `docs/GOAL.md` (when present);
2. Conceptual architecture from `docs/architecture/model.c4` (when present), preserving nested components, element `description` fields, dotted edges (rolled up cleanly to included parent nodes in high-level views so no connected system floats), and named `views {}`;
3. Optional curated human-first architecture views from `docs/model/concept.yaml` (`zones` with optional `nodes: [<c4_id>]` / `parts[].node` auto-projected from `model.c4`, `workflow` swimlanes, `pipeline` input-to-output stages — both usable simultaneously — `authority_matrix` with typed `boundary_ref`/`spec_ref`/`test` grounding, and `not_applicable` justifications for intentionally empty structural sections), falling back to automatic `zones` grouped from `model.c4` when `docs/model/concept.yaml` omits `zones` and failing closed on malformed or unknown top-level YAML keys;
4. Key domain terms from `docs/model/glossary.yaml` (when present, supporting both `lockstep.glossary.v1` mapping and list shapes);
5. Active plain-English capabilities from `openspec/specs/*/spec.md` and declared hard boundaries from `addons.boundaries` in `lockstep.yaml`;
6. Accepted decisions from `docs/decisions/DECISIONS.md` and open questions from `docs/planning/open-questions.json` (separating human owner calls from agent housekeeping items);
7. Full source-projected **Semantic Spectrum** ladder (`spectrum` in `concept.json` and `## 6. Semantic Spectrum (Source-Projected)` in `concept.md`) extracted statically via `spectrum_project` across all 11 rungs.

`lockstep concept check` (and `lockstep pre-push` when `addons.concept-page.mode` is `block` or `warn`) SHALL verify that both the generated Concept Markdown and companion JSON exist, contain no isolated leaf nodes in rendered `model.c4` views, contain no silently empty structural sections (`non_goals`, `glossary`, `capabilities`, `boundaries`, `decisions` must either have items or carry a non-empty `not_applicable.<section>` justification in `docs/model/concept.yaml`, refusing stale `not_applicable` entries once items exist), satisfy `require_grounded_authority` and `require_c4_zone_coverage` integrity checks via `spectrum_project`, and match the current normative sources, refusing stale, missing, ungrounded, or invalid outputs in `block` mode with the runnable recovery command `lockstep concept render`. Whenever `addons.concept-page` is enabled (`warn` or `block`), `PostToolUse` `lockstep refresh` and `lockstep check project` (`ship` auto-regeneration) SHALL automatically refresh stale `concept.md` and `concept.json` outputs so hooks and `ship` own projection freshness rather than relying on manual agent commands.

Source: Brian, 2026-12-30: "yeah but i also want a more systematic way to be able to look at the normative architecture of something and see whether i agree with it conceptually, then aes should enforce that is what is built, and then also checking the output." / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'" / "do we require justifications for these to be empty? i feel like we should? why not both re this Tab 2 is currently either/or ... i approve".

#### Scenario: Rendering produces all conceptual sections and check passes when fresh

- **GIVEN** a repository with `addons.concept-page: {mode: block}`, `docs/GOAL.md`, `docs/architecture/model.c4`, `openspec/specs/sample/spec.md`, `docs/decisions/DECISIONS.md`, and `docs/planning/open-questions.json`
- **WHEN** `lockstep concept render` runs followed by `lockstep concept check`
- **THEN** `docs/generated/concept.md` is written containing the Purpose, Conceptual Architecture Mermaid diagram, Capabilities & Hard Boundaries, Accepted Decisions, and Open Questions sections, and `lockstep concept check` exits `0`

#### Scenario: Stale or missing Concept page is blocked in block mode

- **GIVEN** a repository with `addons.concept-page: {mode: block}` whose `docs/generated/concept.md` is missing or out of date after a `docs/GOAL.md` edit
- **WHEN** `lockstep concept check` runs
- **THEN** it exits `1` with a finding naming `docs/generated/concept.md` and instructing the caller to run `lockstep concept render`

#### Scenario: Silent empty Concept sections are blocked until populated or justified

- **GIVEN** a repository with `addons.concept-page: {mode: block}` whose structural Concept section (`non_goals`, `glossary`, `capabilities`, `boundaries`, or `decisions`) is empty
- **WHEN** `lockstep concept check` runs without a matching `not_applicable.<section>` justification in `docs/model/concept.yaml`
- **THEN** it exits `1` with an `empty-concept-section` finding, and passes once either real items or a non-empty `not_applicable.<section>` justification is committed (refusing stale `not_applicable` entries once items exist)
