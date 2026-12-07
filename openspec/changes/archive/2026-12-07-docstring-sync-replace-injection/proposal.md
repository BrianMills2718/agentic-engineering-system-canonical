# Sync concise requirement statements into docstrings and retire PreToolUse context handover (Slice 2 / 2B)

Plan size: small

## Why

Brian approved recommendation `2B` on 2026-12-06 (`"i apprve all yoru recomemdnaitons"`): place concise normative requirement statements directly inside implementing `.py` docstrings (`Requirement text (generated):`) across ALL repositories by default — visible to both coding agents and human reviewers reading the code — exclude those generated docstring blocks from `max_prod_lines` and the 500-line file-growth cap so syncing never eats production code budget, keep them current automatically in `PostToolUse` `lockstep refresh`, and delete the redundant `PreToolUse` `context_handover` edit-time OpenSpec/decision prose injection.

## Prior art

This builds directly on Lockstep's existing `src/lockstep/checks/project.py` docstring projector (`HEADER = "Requirement text (generated):"`), which previously forced `write_text=False` whenever `layout:`, `generated_wiki: true`, or `file_index: true` was enabled. No external package is needed; we reuse and fix Lockstep's own projector, share one pure line-counter across `ship_sprawl.py` and `checks/maintainability.py`, and remove redundant `PreToolUse` prose injection from `hook.py`.

## Affected requirements

Modified:

- `lockstep-checks/requirement-text-is-written-into-the-implementing-docstring`
- `lockstep-checks/maintainability-enforces-an-opt-in-max-prod-lines-repository-budget`
- `lockstep-guard/handing-over-text-never-approves-an-edit`
- `lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start`
- `lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off`
- `ship/enforce-max-prod-lines-repository-budget-before-running-the-check`

Removed:

- `lockstep-guard/agents-get-requirement-text-from-the-shell-too`
- `lockstep-guard/agents-get-the-decisions-that-govern-a-file`

Wording-only: lockstep-checks/opening-quote-line-declarations-receive-canonical-text, lockstep-checks/projection-rewrites-the-block, lockstep-checks/stale-requirement-text-fails-the-check, lockstep-guard/a-context-only-answer-carries-no-decision, lockstep-guard/lockstep-init-and-the-starter-template-install-antigravity-hooks-without-overwriting-others
