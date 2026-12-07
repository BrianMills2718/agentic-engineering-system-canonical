## Why

Lean AES v2 verifies structural traceability (`trace`, `sources`, `arch`, `maintainability`, `publish-checker`, `delivery_gate`) but had no check verifying that newly proposed OpenSpec changes capture the stakeholder's verbatim ask, list explicit shortcuts/left-out items, and received an independent cold-read review before merging (`Q68`, 5A).

Plan size: small

## Verbatim request

> "i apprve all yoru recomemdnaitons" (Brian, 2026-12-06, approving recommendation 5A: opt-in pre-implementation intent-alignment check in `ship`, zero LLM calls in `make check`, default `off` on existing repos and `warn` in new starter repos).

## Prior art

Decision: build a small stdlib-only gate (`src/lockstep/intent_gate.py`) reusing the exact content-hashed JSONL receipt and `--record-*-check` / `--*-override` pattern already proven in `src/lockstep/privacy_gate.py` and `src/lockstep/delivery_gate.py`, plus `checks/config.py` `PLANNING_KEYS` and `checks/gate_records.py` verdict logging. Checked internal work (`privacy_gate.py`, `delivery_gate.py`, `ship_planning.py`) and external OpenSpec CLI (`openspec validate` checks spec syntax only, not verbatim intent alignment or independent review receipts); no off-the-shelf tool checks proposal intent sections plus content-hashed cold-read receipts inside `ship`.

## What Changes

- Add `intent_check` to `PLANNING_KEYS` in `src/lockstep/checks/config.py` (`off | warn | block`; defaults to `off` when absent so existing repositories are unaffected; defaults to `warn` in `template/lockstep.yaml.jinja` and `lockstep init`).
- Add `src/lockstep/intent_gate.py` with:
  - `add_arguments(parser)` adding `--record-intent-check SHA` and `--intent-override REASON` (reusing `--by`),
  - `changed_proposals(repo, head)` selecting added/modified (`--diff-filter=AM`) `openspec/changes/**/proposal.md` files since merge-base (excluding pure archive deletions),
  - `inspect_proposals(repo, head)` verifying each changed `proposal.md` has non-empty `## Verbatim request` and `## Shortcuts / Left Out` sections and computing a content-hashed `proposals_sha256`,
  - `record_command(repo, sha, by, say, fail)` refusing self/builder reviewers or malformed proposals and recording a receipt in `$SHIP_STATE_DIR/intent.jsonl`,
  - `refusal(repo, head, override, say)` checking section completeness + recorded receipt (surviving rebases, invalidated on proposal edit) or recording `--intent-override`,
  - `check_gate(run, repo, head, override)` reading `planning.intent_check` from the default branch at `origin`, honoring `off` / `warn` / `block` / `skipped`, and recording verdicts via `record_gate_verdict`.
- Wire `intent_gate` into `src/lockstep/ship.py` (with `<= 0` net lines added to keep `ship.py` within the maintainability cap) and `src/lockstep/checks/parts.py` (`GATES`).
- Update `template/lockstep.yaml.jinja` and `src/lockstep/init_repo.py` to set `planning: {intent_check: warn}` for fresh repositories.

## Shortcuts / Left Out

- Zero LLM calls are executed inside `make check` or `ship`; the cold-read review itself stays an agent/human subagent step recorded via `ship --record-intent-check <sha> --by <reviewer>`, matching `publish-checker` and `delivery_gate`.
- Existing repositories keep `planning.intent_check: off` by default unless they opt into `warn` or `block` on their default branch.

## Impact

- Modified specs: `ship` (`ADDED`), `lockstep-checks` (`MODIFIED`), `lockstep-guard` (`MODIFIED`)
- Added code: `src/lockstep/intent_gate.py`, `tests/test_intent_gate.py`
- Modified code/config/templates: `src/lockstep/checks/config.py`, `src/lockstep/checks/parts.py`, `src/lockstep/ship.py`, `src/lockstep/init_repo.py`, `template/lockstep.yaml.jinja`, `lockstep.yaml`, `docs/model/trace.yaml`
