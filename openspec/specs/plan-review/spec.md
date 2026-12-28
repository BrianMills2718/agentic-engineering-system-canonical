# plan-review Specification

## Purpose

Optional proportional Human-Attention Review Packet (`docs/generated/plan-review.md`) and two-tier upfront planning gate (`addons.plan-review` / `lockstep plan-review render|check`, default `off`, `block` on canonical) that stays silent on small fixes and blocks triggered structural or substantive branches lacking a fresh review packet or committed authority provenance.

## Requirements

### Requirement: Proportional plan-review renders colorblind-safe diff diagrams and enforces two-tier committed provenance

When configured under `addons.plan-review` in `lockstep.yaml` (`mode: off | warn | block`, default `off`, `require_plan_lines: int = 60`, `output: docs/generated/plan-review.md`, rejecting underscore typo `plan_review` or boolean `require_plan_lines` with exit `2`), `lockstep plan-review render|check [--repo PATH] [--base REF] [--json]` (and `pre_push_check` / `verify`) SHALL operate purely offline over `base..HEAD` plus working-tree edits (excluding `docs/generated/*` and `docs/INDEX.md`):

- **Proportional trigger:** Small fixes and chores stay silent (`triggered=0 exit=0`, even when `docs/generated/plan-review.md` is absent). The gate triggers ONLY when the branch adds a new governed behavior module or OpenSpec spec, modifies `docs/architecture/model.c4`, modifies `docs/GOAL.md`, weakens a blocking check/guard/cap in `lockstep.yaml`, modifies the configured glossary (`docs/model/glossary.yaml`), or adds more than `require_plan_lines` authored lines.
- **Two-tier authority (committed repo truth only, zero local receipts):**
  - **Tier 1 (human sign-off required):** Any triggered branch adding a new capability spec or governed behavior module, modifying `docs/architecture/model.c4` or `docs/GOAL.md`, weakening a blocking check/guard/cap in `lockstep.yaml`, or explicitly referencing an open question SHALL require branch-added human provenance (`Source: <human_pattern>...` via `check_sources.classify`) in a branch-changed spec or `docs/decisions/DECISIONS.md` entry, refuse new capability requirements marked `inferred` or missing `Source:`, and refuse unresolved open questions in `docs/planning/open-questions.json` ONLY when explicitly linked via `blocks_paths`/`governs` or an explicit `Open-question: <ID>` citation in branch-changed normative/plan files (never intersecting descriptive `sources:`).
  - **Tier 2 (confident reversible agent call allowed):** Other triggered branches (such as `large_diff` or glossary edits without Tier 1 triggers) SHALL accept either Tier 1 human provenance OR a branch-added `Agent call:` block (`confidence`, `reversible: true`, `reason`) in committed `docs/planning/task-plan.md`, `openspec/changes/*/proposal.md`, or `docs/decisions/DECISIONS.md`; `reversible: false` escalates to Tier 1.
- **Deterministic Human-Attention Packet (`docs/generated/plan-review.md`):** `render` writes a deterministic (no volatile SHAs/timestamps) Markdown + Mermaid review page containing trigger reasons, authority tier and sign-off status, an offline pure-Python diff-highlighted `model.c4` Mermaid diagram styled strictly in colorblind-safe blue (`[ADDED]`), orange (`[CHANGED]`), and grey (unchanged neighbors) with zero red/green styling, a glossary change map, branch-changed normative specs/decisions, linked open questions, and active Semantic Spectrum rungs. `docs/generated/plan-review.md` SHALL be gitignored and guarded read-only against direct hand-edits by `edit_guard`. When triggered, `check` verifies the file exists and matches the fresh render alongside zero authority findings, ending plain output with `RESULT plan-review triggered=<0|1> tier=<0|1|2> stale=<0|1> findings=<n> exit=<rc>`.

Source: Brian, 2026-12-28: `/grill-me` Q1–Q8 (proportional triggers on structural/substantive changes, generated `docs/generated/plan-review.md` Markdown + colorblind-safe Mermaid preview, two-tier Brian-approved vs. reversible `Agent Call` gate backed purely by committed repo truth, dogfooded in `block` mode on AES canonical).

#### Scenario: Untriggered fixes pass silently and triggered Tier 1 and Tier 2 branches render and pass with committed provenance

- **GIVEN** a git repository with `addons.plan-review: {mode: block, require_plan_lines: 60}` and an unrelated open question `Q71` listing `lockstep.yaml` in descriptive `sources:`
- **WHEN** (1) a small 5-line bugfix runs `plan-review check` with no `plan-review.md`, (2) a Tier 2 large diff adds an explicit reversible `Agent call:` in `docs/planning/task-plan.md` and runs `render` + `check`, and (3) a Tier 1 branch modifies `docs/architecture/model.c4`, adds a new glossary term and spec with `Source: Brian, 2026-12-28: "approved"`, and runs `render` + `check`
- **THEN** the small bugfix exits `0` silently (`triggered=0`), `Q71`'s descriptive `sources:` does not false-block, both triggered branches pass `check` with exit `0`, the rendered `docs/generated/plan-review.md` contains colorblind-safe blue/orange/grey Mermaid nodes (`[ADDED]`/`[CHANGED]`) and glossary diffs, and `edit_guard` denies direct hand-edits to gitignored `docs/generated/plan-review.md`

#### Scenario: Negative controls refuse stale packet, missing Tier 1 approval, inferred new spec, irreversible agent call, and explicitly linked open question

- **GIVEN** triggered branches in `mode: block` exercising known-bad states: (1) missing or hand-edited stale `docs/generated/plan-review.md`, (2) Tier 1 `model.c4` change with only historical `DECISIONS.md` entries (no branch-added Brian provenance), (3) new capability spec whose requirement uses `Source: inferred by agent`, (4) Tier 2 large diff with `Agent call:` declaring `reversible: false` and no Brian approval, (5) branch explicitly linked to an open question via `blocks_paths` or `Open-question: Q99`, and (6) underscore typo `addons.plan_review` or boolean `require_plan_lines: true`
- **WHEN** `lockstep plan-review check` runs against each known-bad branch
- **THEN** every violation exits `1` with its specific finding rule, invalid config exits `2`, and `mode: warn` prints findings with exit `0`
