# plan-fidelity Specification

## Purpose

Provides an optional, lightweight upfront task-plan contract (`docs/planning/task-plan.md` or changed OpenSpec `proposal.md`) and a configurable diff-vs-ask fidelity check (`addons.plan-fidelity` in `lockstep.yaml`) that catches dropped asks, placeholder stubs, weakened guards, and unrequested scope creep before push.

## Requirements

### Requirement: Plan-fidelity settings are validated strictly from lockstep.yaml

`aes_addons.plan_fidelity` SHALL read its configuration from `addons.plan-fidelity` in `lockstep.yaml`, defaulting to `mode: off` and `require_plan: false` when absent. It SHALL normalize PyYAML's unquoted `off` (`False`) to `"off"`, reject unknown keys, invalid modes, non-positive limits, escaping `plan_file` paths, and the underscore typo `addons.plan_fidelity` with exit code `2` without failing open.

Source: Brian, 2026-12-25: "ok well it seems like maybe we need to work on the planning process up front?" / "whatever you think is best" (configurable upfront planning + diff fidelity check under `src/aes_addons/`, zero core sprawl).

#### Scenario: Missing config defaults to off and invalid or typo keys fail closed

- **GIVEN** a repository with no `addons.plan-fidelity` section, then one with unquoted `mode: off`, then one with typo `addons.plan_fidelity`, then one with an unknown key
- **WHEN** `lockstep plan-fidelity` loads config or runs `pre_push_check`
- **THEN** absent and unquoted `off` return `mode == "off"` and exit `0` with zero network calls, while the underscore typo and unknown key fail closed with exit code `2`

### Requirement: Lightweight upfront task plan scaffolds and validates active branch plans offline

`lockstep plan-fidelity init --ask TEXT` SHALL scaffold `docs/planning/task-plan.md` (or configured `plan_file`) with `## Verbatim request`, `## Deliverables`, and `## Shortcuts / Left Out` headings and no broken relative Markdown links, refusing to overwrite an existing file unless `--force` is passed. `lockstep plan-fidelity check-plan` SHALL validate offline (zero LLM calls) that an active branch plan (a changed OpenSpec `proposal.md` or a branch-modified/untracked `plan_file`, ignoring stale untouched plans from the base branch) contains non-empty ask, deliverable/change, and shortcuts/left-out sections outside fenced code blocks with no unfilled template placeholders.

Source: Brian, 2026-12-25: lightweight upfront task contract usable on both brownfield and OpenSpec repositories without heavy ceremony.

#### Scenario: Init scaffolds a valid task-plan template and check-plan rejects unfilled, fenced, or stale plans

- **GIVEN** a git repository initialized with `lockstep plan-fidelity init --ask "Add CSV export"`
- **WHEN** `check-plan` runs on the unfilled template, then after filling deliverables/shortcuts, then with headings spoofed inside a fenced code block, and finally on a new branch where `task-plan.md` is untouched since `main`
- **THEN** `check-plan` rejects the unfilled template, fenced spoof, and stale untouched plan with exit `1`, and accepts the filled branch-modified plan with exit `0`

### Requirement: Diff-vs-plan fidelity verifier checks authored diffs via stdlib HTTP and respects mode

`lockstep plan-fidelity check` and `pre-push` integration SHALL compute the diff from the merge-base excluding configured `exclude_globs` and the active `plan_file` itself, short-circuiting with exit `0` and zero network calls when no authored files changed. When invoked with an active plan or `--ask`/`--ask-file`, it SHALL read the API key solely from the environment variable named by `api_key_env`, call the configured OpenAI-compatible HTTP endpoint via Python's standard library, validate the strict JSON verdict (`PASS` or `FLAG` with `dropped_asks`, `unrequested_changes`, and non-empty `reason`), and log a `check_run` telemetry record. In `block` mode, a `FLAG` verdict SHALL exit `1` and missing API keys, transport errors, or malformed/inconsistent JSON SHALL fail closed with exit `2`; in `warn` mode, findings or transport errors SHALL print a warning and exit `0`.

Source: Brian, 2026-12-24 & 2026-12-25: validated 15/15 adversarial diff-vs-ask stress test (`TP=7/7, TN=8/8`) packaged as a zero-dependency optional add-on.

#### Scenario: Block mode refuses FLAG diffs and transport errors while warn mode warns and excluded-only diffs short-circuit

- **GIVEN** a git repository with an active branch task plan and a mocked OpenAI-compatible endpoint
- **WHEN** `check` and `pre_push_check` run against a `PASS` response, a `FLAG` response in `block` and `warn` modes, a missing API key / malformed JSON response in `block` mode, and a commit touching only excluded generated files
- **THEN** `PASS` exits `0`, `FLAG` exits `1` in `block` mode and `0` with a warning in `warn` mode, missing key and malformed JSON exit `2` in `block` mode, and the excluded-only commit exits `0` with zero HTTP calls
