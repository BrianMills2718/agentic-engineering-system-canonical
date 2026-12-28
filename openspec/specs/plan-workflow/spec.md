# plan-workflow Specification

## Purpose

Single deterministic AES planning entrypoint (`lockstep planning status|check`) that surfaces missing normative planning artifacts and next steps across `semantic-spectrum`, `plan-fidelity`, and `plan-review` in one command so agents and repository owners follow one discoverable planning workflow before coding.

## Requirements

### Requirement: Unified planning entrypoint reports ordered next steps and runs active planning gates offline

`lockstep planning status [--repo PATH] [--base REF] [--json]` and `lockstep planning check [--repo PATH] [--base REF] [--render] [--json]` SHALL operate purely offline and deterministically without mutating source files (except writing the configured `plan-review` packet when `--render` is passed to `check`):

- **Fail-closed base resolution:** Both `status` and `check` SHALL validate `--base` (default `origin/main`) via `plan_review._resolve_base` unconditionally — even when `addons.plan-review` is `off` — exiting `2` on invalid or missing base refs or invalid `lockstep.yaml` planning settings.
- **Unified readiness & next-steps status (`status`):** `lockstep planning status` SHALL inspect normative homes (`docs/GOAL.md` or legacy `docs/architecture/GOAL.md`, `docs/architecture/model.c4`, configured glossary `docs/model/glossary.yaml`, `docs/decisions/DECISIONS.md` or legacy numbered ADRs, and `openspec/specs/`), active planning gates (`addons.semantic-spectrum`, `addons.plan-review`, `addons.plan-fidelity`, and `guard.spec_first`), and current branch evaluation across all active gates, emitting an ordered plain-English `next_steps` checklist (explicitly noting when no planning add-ons are enabled in `lockstep.yaml`, or printing ready-to-code when Tier 0 / all active gates pass) and exiting `0`.
- **Unified check & optional render (`check`):** `lockstep planning check` SHALL run every enabled planning add-on (`semantic-spectrum`, offline `plan-fidelity` when `require_plan` or `require_plan_lines` triggers on authored diffs, and `plan-review` — refreshing `docs/generated/plan-review.md` first when `--render` is passed), keeping `--json` stdout strictly valid JSON, honoring `warn` vs `block` per add-on, exiting `0` when zero `block`-mode findings remain, and exiting `1` when any `block`-mode planning gate fails.

Source: Brian, 2026-12-28: "yes" (approved 3-part structural fix after flagging that AES planning had no single discoverable entrypoint or pre-code enforcement: "yes but this is concerning to me that even when i asked to do the aes planning process you didnt do it which means it probably will not be follwoe dint he future eithr").

#### Scenario: Planning status surfaces unconfigured repos, missing steps, and clean ready branches

- **GIVEN** (1) a repo with no planning add-ons enabled in `lockstep.yaml` and legacy `docs/architecture/GOAL.md`, (2) a repo with `semantic-spectrum` and `plan-review` in `block` mode on an unapproved Tier 1 `model.c4` branch, and (3) the same repo on a small 3-line Tier 0 bugfix
- **WHEN** `lockstep planning status --base main` (and `--json`) runs on each
- **THEN** (1) reports `active_gates=0` and lists enabling `addons.semantic-spectrum`/`addons.plan-review` plus missing normative homes in `next_steps`, (2) reports `tier=1` and actionable `next_steps` naming human sign-off and `lockstep planning check --render`, and (3) reports `tier=0` ready to code with exit `0`

#### Scenario: Planning check renders packets, respects warn vs block across add-ons, and fails closed on invalid base

- **GIVEN** a repo with `addons.semantic-spectrum: block`, `addons.plan-review: block`, and `addons.plan-fidelity: {mode: warn, require_plan_lines: 60}`
- **WHEN** `lockstep planning check --base main` runs on (1) a triggered Tier 1 branch with Brian provenance and missing `plan-review.md` (first without `--render`, then with `--render`), (2) a Tier 2 large diff with reversible `Agent call:` in `DECISIONS.md` and no `task-plan.md` (warn-only `plan-fidelity`), (3) a broken glossary entry, and (4) an invalid `--base nonexistent-ref` (including when `plan-review` is `off`)
- **THEN** (1) fails with exit `1` before `--render` and passes with exit `0` (`rendered=1`) with `--render`, (2) prints a `plan-fidelity` warning and exits `0`, (3) exits `1` on the glossary error, and (4) exits `2` on invalid `--base` while `--json` output parses as clean JSON
