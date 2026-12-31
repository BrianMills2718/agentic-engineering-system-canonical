# semantic-spectrum Specification

## Purpose

Optional offline Semantic Spectrum and two-layer glossary checker (`addons.semantic-spectrum` / `lockstep spectrum check|terms`, default `off`) that validates a repository's declared spectrum rungs (`on` vs. `off` with a 1-line reason) and enforces deterministic glossary rules over `docs/model/glossary.yaml` against the shared AES base vocabulary.

## Requirements

### Requirement: Semantic spectrum validates declared project rungs and enforces two-layer glossary integrity

When configured under `addons.semantic-spectrum` in `lockstep.yaml` (`mode: off | warn | block`, default `off`, rejecting underscore typo `semantic_spectrum` with exit `2`), `lockstep spectrum check [--repo PATH] [--json]` (and `pre_push_check` / `verify`) SHALL validate both the repository's declared Semantic Spectrum rungs and its project glossary (`docs/model/glossary.yaml`) using stdlib + centralized `lockstep.plumbing.config_io` parsing (zero direct `yaml` imports):

- **Declared rungs (`rungs:`):** Every declared rung name SHALL be a known Semantic Spectrum rung (`glossary`, `kinds`, `domain_model`, `schema`, `rules`, `instances`, `architecture`, `behavior_models`, `interface_contracts`, `executable_specs`, `simulation`), accepting `on`, `off: <reason>`, or `{enabled: bool, reason?: str, source?: str, sources?: [str]}` (rejecting unknown keys or absolute/`..` paths with exit `2`). Every skipped (`off`) rung SHALL include a non-empty one-line reason (`rung-no-reason`); every active (`on`) rung SHALL be verified via `spectrum_project.verify_rungs` to confirm declared `sources:` exist (`rung-missing-source`) and at least one authoritative artifact/item resolves for that rung (`rung-empty-artifact`).
- **Two-layer glossary rules (`docs/model/glossary.yaml` vs. shared AES base vocabulary):** Every project term SHALL declare a non-empty `definition`, a valid `kind` (`direction`, `ask`, `test`, `risk`, `means`, `artifact`, `concept`, `mechanism`), and a `source` provenance line; no `alias` SHALL map to two different terms; every `ambiguous_words` entry SHALL reference at least two defined terms (shared or project); no two terms SHALL collide under normalized near-duplicate comparison; no project term SHALL silently redefine a shared AES base term; and every entry in `links` SHALL target a defined term (shared or project).
- **Modes & CLI contract:** In `off` mode, `lockstep spectrum check` prints `spectrum: skipped (off)` and exits `0`; in `warn` mode, findings print with exit `0`; in `block` mode, any finding exits `1` (invalid config exits `2`), ending plain output with `RESULT spectrum findings=<n> terms=<m> exit=<rc>`. `lockstep spectrum terms [--repo PATH] [--json]` lists the combined shared + project glossary terms.

Source: Brian, 2026-12-28: `/grill-me` Q1/Q5/Q6/Q8 ("Both the Human-Attention Review Gate and the Glossary/Spectrum rung, as opt-in Lockstep add-ons... One structured glossary file per repo checked against the shared AES glossary... Declare active spectrum rungs in lockstep.yaml... dogfooded in block mode on AES canonical").

#### Scenario: Valid shared-plus-project glossary and declared spectrum rungs pass and list combined terms

- **GIVEN** a repository with `addons.semantic-spectrum: {mode: block, glossary: docs/model/glossary.yaml, rungs: ...}`, a valid `docs/model/glossary.yaml` with non-colliding project terms, aliases, typed links, ambiguous words, and `source` provenance, plus `docs/architecture/model.c4` and `openspec/specs/`
- **WHEN** `lockstep spectrum check` and `lockstep spectrum terms --json` run
- **THEN** `check` exits `0` with `RESULT spectrum findings=0` and `terms` includes both the inherited shared AES base terms and the project terms

#### Scenario: Negative controls refuse glossary violations, shared-term redefinition, unreasoned skipped rungs, and bad config

- **GIVEN** known-bad repositories exercising each rule in `mode: block`: (1) missing `definition`, invalid `kind`, or missing `source`, (2) duplicate `alias` pointing to two terms, (3) `ambiguous_words` entry naming an unknown term or fewer than two terms, (4) near-duplicate term names (`project-brains` vs `Project Brains`), (5) project term redefining shared AES base term `spec`, (6) broken `links` target, (7) skipped rung missing a reason or active `architecture` rung missing `docs/architecture/*.c4`, and (8) underscore config typo `addons.semantic_spectrum`
- **WHEN** `lockstep spectrum check` runs against each known-bad repository
- **THEN** every rule violation exits `1` naming the specific finding, invalid config exits `2`, and switching `mode: warn` exits `0` while still printing findings
