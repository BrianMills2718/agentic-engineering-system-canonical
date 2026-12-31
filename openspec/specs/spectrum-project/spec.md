# spectrum-project Specification

## Purpose

Strict leaf module (`src/aes_addons/semantic_spectrum/spectrum_project.py`) that statically extracts and verifies all 11 Semantic Spectrum rungs from authoritative repository files (zero code execution), projects the full Semantic Spectrum ladder into `docs/generated/concept.json` and `docs/generated/concept.md`, auto-projects `model.c4`-backed zone parts, and enforces typed grounding on `authority_matrix` and `zones` in `docs/model/concept.yaml`.

## Requirements

### Requirement: Extract and verify all eleven Semantic Spectrum rungs from authoritative sources

`spectrum_project` SHALL provide static, zero-execution extraction (`extract_spectrum`) and fail-closed verification (`verify_rungs`) over all 11 Semantic Spectrum rungs (`glossary`, `kinds`, `domain_model`, `schema`, `rules`, `instances`, `architecture`, `behavior_models`, `interface_contracts`, `executable_specs`, `simulation`) without importing sibling add-on modules:

- **Explicit `sources:` support (Hybrid discovery -> deterministic check):** Any rung in `lockstep.yaml` MAY declare `{enabled: true, sources: ["path", ...]}` (or `source: "path"`). Every declared source path MUST be repo-relative without `..`, MUST exist (`rung-missing-source`), and MUST resolve to at least one non-empty artifact (`rung-empty-artifact`). Recognized formats (`.c4`, `.py`, `.sql`, `.json`, `.toml` key-names-only without raw values, `.yaml`/`.yml`, `.md`, `.mmd`) receive structured extraction; any other non-empty text file (such as `.ts`, `.go`, `.rs`, `.proto`, `Dockerfile`) succeeds as a verified source artifact so non-Python and brownfield repositories work with zero brittle filename-guessing heuristics.
- **Formal Lockstep inputs when `sources:` is omitted (zero brittle file-guessing globs):** Lockstep-native rungs read only formal repo declarations (`glossary` -> `docs/model/glossary.yaml`, `kinds` -> `model.c4` element kinds + glossary kinds, `schema` -> `**/*.schema.json` + committed `schema:`/`schema_version` headers, `rules` -> `addons.boundaries.rules` + blocking `checks.*`/`guard.*`/`maintainability.*` in `lockstep.yaml`, `instances` -> locked OpenSpec Scenario Example Tables via `openspec_io.scenario_examples`, `architecture` -> `docs/architecture/*.c4` with `>= 1` parsed `model {}` node, `behavior_models` -> `workflow`/`pipeline` in `docs/model/concept.yaml` or `stateDiagram`/`sequenceDiagram` in `docs/architecture/*.mmd`, `interface_contracts` -> `seams:` in `lockstep.yaml` + `pyproject.toml` `[project.scripts]`, `executable_specs` -> `openspec/specs/*/spec.md` with `>= 1` requirement and `>= 1` scenario). Domain-specific rungs (`domain_model`, `simulation`, TOML/SQL schemas, or custom layouts) declare explicit `sources: [...]` in `lockstep.yaml`, and `concept.json` emits full extracted items without arbitrary silent truncation.
- **Fail-closed verification:** Every skipped (`off`) rung without a non-empty reason emits `rung-no-reason`; every active (`on`) rung with `0` extracted items or artifacts emits `rung-empty-artifact`.
- **Upward projection:** `render_spectrum_markdown(spectrum)` renders a deterministic Markdown ladder table covering all 11 rungs (status, authoritative sources, projected summary) plus compact active-rung details for `docs/generated/concept.md`, and `extract_spectrum` supplies the additive `"spectrum"` object for `docs/generated/concept.json` (`lockstep.concept.v1`).

Source: Brian, 2026-12-30: "am noticing that all these concept pages seem to have the glossary but not the other aspects of the semantic spectrum. is there a reason for that?" / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'".

#### Scenario: Active rungs extract real artifacts and fail closed when empty or missing sources

- **GIVEN** a repository declaring Semantic Spectrum rungs (`glossary`, `kinds`, `schema`, `rules`, `instances`, `architecture`, `interface_contracts`, `executable_specs`, plus an explicit `sources:` rung and an `off: <reason>` rung)
- **WHEN** `extract_spectrum` and `verify_rungs` run against a complete repository, again when `config/settings.toml` holds a sensitive value, and again against known-bad repositories (empty `model {}`, missing explicit `sources:` path, empty `instances: on` with zero spec examples, and empty `openspec/specs/` directory)
- **THEN** the complete repository passes with `0` findings and projected items for every active rung, TOML key names appear without raw values, and each known-bad repository fails closed naming the exact rung and rule (`rung-missing-source` or `rung-empty-artifact`)

| Case | Input | Expected |
| --- | --- | --- |
| valid-spectrum | all active rungs backed by real artifacts | findings=0 |
| empty-c4-architecture | architecture=on with empty model {} | rung-empty-artifact:architecture |
| missing-explicit-source | simulation sources=[evals/missing.py] | rung-missing-source:simulation |
| empty-instances | instances=on with 0 examples and 0 fixtures | rung-empty-artifact:instances |

### Requirement: Ground Concept authority matrix cells and project model-c4-linked zones without drift

`spectrum_project` SHALL own `parse_c4_model` (parsing `specification { element ... }` kinds alongside `model {}` nodes and edges), `project_zones_from_c4`, `stamp_authority_evidence`, and `check_concept_integrity`:

- **Typed authority grounding (`evidence_status`):** Each `authority_matrix` cell MAY declare `boundary_ref`, `spec_ref` (`<capability>/<req-or-scenario>` verified against `openspec_io.read_plan`), and/or `test_ref`/`test`/`evidence` repo-relative file paths (with optional `#symbol` or `#section.key` anchors verified inside the target file; rejecting `..` or nonexistent targets, with zero hardcoded extension or filename allowlists). Cells backed by an active `boundary_ref` or any existing non-Markdown/non-text artifact outside `docs/` and `openspec/` (including code, tests, SQL, `.toml`, `Dockerfile`, `compose.yaml`, `.importlinter`, `.githooks/*`) receive `evidence_status: "verified_ref"`; cells backed only by normative policy documents (`spec_ref`, `docs/`, `openspec/`, `.md`, `.txt`) receive `evidence_status: "policy_ref"`; cells with no verified backing receive `evidence_status: "illustrative"`.
- **Configurable grounding enforcement:** When `require_grounded_authority` is `true` (default when `addons.concept-page` is active; opt-out `false` in `lockstep.yaml`), any `illustrative` cell SHALL emit `ungrounded-authority-cell`, and any `level: blocked` cell backed only by `policy_ref` (without `verified_ref`) SHALL emit `unenforced-block-claim`.
- **C4-projected zones & coverage:** Any zone in `docs/model/concept.yaml` MAY declare `nodes: [<c4_id>, ...]` or `parts: [{node: <c4_id>, ...}]`, auto-projecting part `name` and `role` directly from `docs/architecture/model.c4` when omitted and blocking unknown IDs (`broken-concept-ref`). When `require_c4_zone_coverage` is `true` (default when `zones` is declared alongside `model.c4`; opt-out `false`) and top-level `model.c4` nodes whose `kind` is not in `zone_exclude_kinds` (default `["system"]`) are unreferenced by any zone, `check_concept_integrity` SHALL emit `uncovered-c4-node`. Optional `spec_ref` or `node` fields on `workflow`/`pipeline` steps SHALL be verified fail-closed.

Source: Brian, 2026-12-30: "ok aes is supposed to stop drift but we always seem to be drifting so something seems to be very wrong here" / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'".

#### Scenario: Grounded authority and C4-linked zones pass while illustrative cells, unenforced block claims, and uncovered C4 nodes fail

- **GIVEN** a repository with `docs/architecture/model.c4`, `openspec/specs/`, `addons.boundaries`, and `docs/model/concept.yaml`
- **WHEN** `project_zones_from_c4` and `check_concept_integrity` run on valid `nodes:`-linked zones and grounded `authority_matrix` cells (`verified_ref` on `blocked` cells and `policy_ref` on `needs_brian` cells), and again on known-bad variants (an `illustrative` cell, a `blocked` cell citing only `docs/GOAL.md`, a broken `spec_ref`, an unknown `node:` ID, and an uncovered owned `model.c4` node)
- **THEN** the valid configuration auto-projects zone part labels/roles from `model.c4` and returns `0` findings, while each known-bad variant fails closed (`ungrounded-authority-cell`, `unenforced-block-claim`, `broken-concept-ref`, `uncovered-c4-node`), and setting `require_grounded_authority: false` / `require_c4_zone_coverage: false` disables those respective checks cleanly
