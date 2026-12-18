# Change: Reconcile docs, CLI retirement message, open-questions register, and spec drift (Phase A)

## Verbatim request

> use repomix and muse ember to search for an inconsietices or open quesitons or ways to improve/consolidae/make more compendious this docuemnation
>
> proceed

## Why

A 4-pass Repomix + Muse Ember Max documentation audit (with adversarial falsification, 2026-12-18) found concrete spec-vs-code drift left over from the 2026-12-11 Company Planning retirement, stale doc counts, missing CLI entries in `README.md`, 13 stale/transferred open questions in `docs/planning/open-questions.json`, and front-door duplication across `AGENTS.md`, `.project-brain/now.md`, `wiki/index.md`, and `README.md`.

## What Changes

- **MODIFIED** `lockstep-checks/lockstep-cli-entrypoint-does-not-import-legacy-agentic-engineering-system`: remove `plan` from the active subcommand list and add an explicit retired `plan` branch in `src/lockstep/cli.py` that exits 2 naming git `786ab0cd6` (matching `.project-brain/now.md`).
- **MODIFIED** `lockstep-guard/a-repository-made-with-the-defaults-works-for-anyone`: remove retired `ship_planning_gate: false` and `ship_one_page_plans: false` from `.copier-answers.yml` in the requirement and scenario so the spec matches `copier.yml`.
- **Docs & register cleanup (no new behavior):**
  - Remove retired `lockstep plan check` instructions from `wiki/lockstep.md`.
  - Demote `wiki/audit.md` §1 hand-maintained counts to a dated snapshot pointer (4 specs, 15 checks).
  - Add `core-model` default (`warn`), `ship-ruleset`, and `lockstep telemetry` to `README.md`; clarify `planning.gate` scoped retirement, `ship` gate list, `planning.intent_check` default (`warn`), `DOCUMENTATION.md` dated snapshot heading, `0009` Company Planning cell, `template/AGENTS.md.jinja` layout/recovery wording, and `SYSTEM_BOUNDARY.md` env-var exceptions + add-on governance tier.
  - Align `mutmut` pin across `pyproject.toml`, `template/pyproject.toml.jinja`, and `src/lockstep/checks/mutation.py`.
  - Close/transfer 13 stale open questions in `docs/planning/open-questions.json` (keeping stable IDs) and trim long resolved `evidence` blocks to concise pointers.
  - Deduplicate `AGENTS.md` current-state block, `.project-brain/now.md`, `wiki/index.md`, and `README.md` Lineage; `git rm` the two 2026-12-11 archived OpenSpec change folders.

## Prior art

- **Existing OpenSpec specs and `lockstep check project` projections (`src/lockstep/doc_projection.py`, `src/lockstep/cli.py`)**: already own CLI dispatch, docstring sync, and `wiki/open-questions.md` projection.
- **Standalone doc linters or custom retirement shims**: unnecessary; `src/lockstep/cli.py` already dispatches subcommands directly and `openspec archive` merges spec deltas cleanly.
- Decision: modify existing `src/lockstep/cli.py`, `openspec/specs/`, `docs/planning/open-questions.json`, and existing docs in place without adding new tools or scripts.

## Shortcuts / Left Out

- **Left out (deferred by adversarial falsification):** Retiring `wiki/audit.md` or `docs/architecture/arc42.md`, merging `wiki/lockstep.md`, renaming/merging OpenSpec requirement headings (which would churn `Implements:` and `@pytest.mark.req` slugs), and splitting `open-questions.json` into two files. Revisit only after the live dogfood evaluation (`Q71`) closes.
- **No `Wording-only:` needed:** Both modified requirements include updated/added scenarios verified by pytest.
