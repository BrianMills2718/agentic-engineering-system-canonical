# plan-workflow Specification

## Purpose

Report the planning checks configured for the current branch, their findings and the locations of project decisions. Keep review scope distinct from the choice of strategy and evidence of delivery.

## Requirements

### Requirement: Unified planning entrypoint reports ordered next steps and runs active planning gates offline

`lockstep planning status [--repo PATH] [--base REF] [--json]` and `lockstep planning check [--repo PATH] [--base REF] [--render] [--json]` SHALL operate purely offline and deterministically without mutating source files (except writing the configured `plan-review` packet when `--render` is passed to `check`):

- **Fail-closed base resolution:** Both `status` and `check` SHALL validate `--base` (default `origin/main`) via `plan_review._resolve_base` unconditionally — even when `addons.plan-review` is `off` — exiting `2` on invalid or missing base refs or invalid `lockstep.yaml` planning settings.
- **Planning status (`status`):** Report the configured checks (`addons.semantic-spectrum`, `addons.plan-review`, `addons.plan-fidelity` and the edit-time `guard.spec_first`). List findings in `next_steps` with blocking issues before warnings and identify their configured modes. Preserve the `normative` inventory of the goal, architecture, glossary, decisions and specifications, including legacy locations. A missing location alone creates no new obligation. Name the absence of planning checks without recommending policy changes. A clean result covers the configured planning checks only. Status SHALL exit `0` after a successful inspection even when it reports findings.
- **Unified check & optional render (`check`):** `lockstep planning check` SHALL run every enabled planning add-on (`semantic-spectrum`, offline `plan-fidelity` when `require_plan` or `require_plan_lines` triggers on authored diffs, and `plan-review` — refreshing `docs/generated/plan-review.md` first when `--render` is passed), keeping `--json` stdout strictly valid JSON, honoring `warn` vs `block` per add-on, exiting `0` when zero `block`-mode findings remain, and exiting `1` when any `block`-mode planning gate fails.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" following the strategy review of planning status and the export example. Brian, 2026-12-28: "yes" (approved 3-part structural fix after flagging that AES planning had no single discoverable entrypoint or pre-code enforcement: "yes but this is concerning to me that even when i asked to do the aes planning process you didnt do it which means it probably will not be follwoe dint he future eithr").

#### Scenario: Planning status separates configured findings from file inventory

- **GIVEN** (1) a repo with no planning add-ons enabled in `lockstep.yaml` and legacy `docs/architecture/GOAL.md`, (2) a repo with `semantic-spectrum` and `plan-review` in `block` mode on an unapproved Tier 1 `model.c4` branch, and (3) the same repo on a small 3-line Tier 0 bugfix
- **WHEN** `lockstep planning status --base main` (and `--json`) runs on each
- **THEN** (1) reports no active checks, legacy locations and no next steps, (2) reports `tier=1` and blocking actions for owner confirmation and `lockstep planning check --render`, and (3) reports `tier=0` with configured planning checks passed and no claim about product correctness

#### Scenario: Review size triggers cannot certify delivery

- **GIVEN** an existing module exporting three matches and only plan review enabled with the default threshold of 60 added lines
- **WHEN** an edit adds 60 or 61 comment lines, or a one-line edit drops the third record
- **THEN** 61 lines triggers review under the configured mode. Both other edits pass planning. The worked example exposes the lost record independently of review size.

#### Scenario: Planning check renders packets, respects warn vs block across add-ons, and fails closed on invalid base

- **GIVEN** a repo with `addons.semantic-spectrum: block`, `addons.plan-review: block`, and `addons.plan-fidelity: {mode: warn, require_plan_lines: 60}`
- **WHEN** `lockstep planning check --base main` runs on (1) a triggered Tier 1 branch with Brian provenance and missing `plan-review.md` (first without `--render`, then with `--render`), (2) a Tier 2 large diff with reversible `Agent call:` in `DECISIONS.md` and no `task-plan.md` (warn-only `plan-fidelity`), (3) a broken glossary entry, and (4) an invalid `--base nonexistent-ref` (including when `plan-review` is `off`)
- **THEN** (1) fails with exit `1` before `--render` and passes with exit `0` (`rendered=1`) with `--render`, (2) prints a `plan-fidelity` warning and exits `0`, (3) exits `1` on the glossary error, and (4) exits `2` on invalid `--base` while `--json` output parses as clean JSON
