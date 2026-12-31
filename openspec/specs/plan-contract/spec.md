# plan-contract Specification

## Purpose

Offline upfront task-plan contract (`docs/planning/task-plan.md` or changed OpenSpec `proposal.md`): strict `addons.plan-fidelity` config validation via centralized `config_io`, plan scaffolding with optional `## Failure modes & controls`, offline plan validation, and changed-line thresholding (`require_plan_lines`).

## Requirements

### Requirement: Plan-contract settings are validated strictly from lockstep.yaml

`aes_addons.plan_fidelity.plan_contract` SHALL read `addons.plan-fidelity` from `lockstep.yaml` via `lockstep.plumbing.config_io.load_lockstep_yaml`, defaulting to `mode: off`, `require_plan: false`, `require_plan_lines: 0`, `require_failure_modes: false`, and `require_code_vs_agent: false` when absent. It SHALL normalize PyYAML's unquoted `off` (`False`) to `"off"`, reject unknown keys (including retired LLM transport keys), invalid modes, non-boolean `require_plan`/`require_failure_modes`/`require_code_vs_agent`, negative or boolean `require_plan_lines`, escaping `plan_file` paths, unreadable files, and the underscore typo `addons.plan_fidelity` with exit code `2` without failing open.

Source: Brian, 2026-12-30: "i am fine with this ... Subtract first (retire dead plan-fidelity LLM code, collapse redundant planning commands)" (removing retired LLM HTTP verifier while keeping offline `plan-contract`); earlier Brian, 2026-12-27 & 2026-12-25.

#### Scenario: Missing config defaults to off and invalid or typo keys fail closed

- **GIVEN** a repository with no `addons.plan-fidelity` section, then unquoted `mode: off`, then typo `addons.plan_fidelity`, then unknown key, then negative `require_plan_lines` or non-boolean `require_failure_modes`
- **WHEN** `lockstep plan-fidelity` loads config or runs `pre_push_check`
- **THEN** absent and unquoted `off` return `mode == "off"` and exit `0` with zero network calls, while invalid settings and the underscore typo fail closed with exit code `2`

### Requirement: Lightweight upfront task plan scaffolds failure modes and validates active branch plans offline

`lockstep plan-fidelity init --ask TEXT` SHALL scaffold `docs/planning/task-plan.md` (or configured `plan_file`) with `## Verbatim request`, `## Deliverables`, `## Shortcuts / Left Out`, `## Failure modes & controls`, and `## Code vs. Agent Boundaries` headings and no broken relative Markdown links, refusing to overwrite a branch-modified file unless `--force` is passed (while safely overwriting a stale untouched plan from the base branch). `lockstep plan-fidelity check-plan` SHALL validate offline (zero LLM calls) that an active branch plan (a changed OpenSpec `proposal.md` or a branch-modified/untracked `plan_file`, ignoring stale untouched plans from the base branch) contains non-empty ask, deliverable/change, and shortcuts/left-out sections outside fenced code blocks with no unfilled placeholders, SHALL also require a non-placeholder `## Failure modes & controls` section when `require_failure_modes: true` (ignoring the optional placeholder when `false`), and SHALL also require a non-placeholder `## Code vs. Agent Boundaries` section when `require_code_vs_agent: true` (ignoring the optional placeholder when `false`).

Source: Brian, 2026-12-27: "ok lets do tier 1" (`## Failure modes & controls` section with opt-in `require_failure_modes`); Brian, 2026-12-30: "i aprpvoe" (`## Code vs. Agent Boundaries` section with opt-in `require_code_vs_agent`); earlier Brian, 2026-12-25.

#### Scenario: Init scaffolds a valid task-plan template and check-plan rejects unfilled, fenced, stale, or missing failure-modes plans

- **GIVEN** a git repository initialized with `lockstep plan-fidelity init --ask "Add CSV export"`
- **WHEN** `check-plan` runs on the unfilled template, then after filling deliverables/shortcuts (leaving optional failure modes placeholder), then with `require_failure_modes: true` before and after filling failure modes, then with headings spoofed inside a fenced code block, and finally on a new branch where `task-plan.md` is untouched since `main`
- **THEN** `check-plan` rejects the unfilled template, missing required failure modes, fenced spoof, and stale untouched plan with exit `1`, and accepts the filled branch-modified plan with exit `0`

### Requirement: Offline line threshold requires an active branch plan on substantive diffs

When `addons.plan-fidelity.require_plan_lines` is set to a positive integer, `pre_push_check` SHALL count added lines across the authored file set (`git diff --numstat` added column skipping binary rows, plus line counts of non-binary untracked authored files, respecting `exclude_globs` and active plan exclusions) completely offline with zero network calls. When the authored added-line count reaches or exceeds `require_plan_lines` and no active branch plan exists, it SHALL fail with exit `1` (under `mode: off` or `mode: block`) or warn and exit `0` (under `mode: warn`), while smaller diffs below the threshold or excluded-only/binary-only diffs SHALL skip cleanly with exit `0`.

Source: Brian, 2026-12-27: "ok lets do tier 1" (offline `require_plan_lines` threshold so `plan-fidelity` activates automatically on substantive branches without blocking tiny tweaks).

#### Scenario: Substantive diffs at or above require_plan_lines require an active branch plan offline while small and binary diffs skip

- **GIVEN** a repository with `addons.plan-fidelity` setting `mode: off` and `require_plan_lines: 10`
- **WHEN** `pre_push_check` runs on a 3-line code edit, then a binary file addition, then a 12-line authored addition with no active plan (in both `mode: off` and `mode: warn`), and finally after adding a valid filled branch task plan
- **THEN** the 3-line edit and binary addition skip with exit `0` and zero HTTP calls, the 12-line diff with no plan exits `1` in `mode: off` (`missing-plan`) and `0` with a warning in `mode: warn`, and once a valid filled plan is added it exits `0` offline
