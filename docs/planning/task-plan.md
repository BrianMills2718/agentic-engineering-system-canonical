# Task Plan

## Verbatim request

"i am fine with this ... Design and build the single locked Example Table loop (spec format + pytest loader/enforcer + Before/After plan-review.md table + Dagu test-first locked stage) as one cohesive, enforced design" + "agent should review the actual output at scale, then provide compendiously enough context for the human to doublecheck while focusing more on quality."

## Deliverables

- Add typed `SpecExample` contract in `src/lockstep/contracts.py` and Markdown scenario example-table parser + `spec_examples()` loader in `src/lockstep/plumbing/openspec_io.py` (strictly keeping core `<= 13,750` lines).
- Enforce `unexecuted-example` in `src/lockstep/checks_domain/check_trace.py` so every scenario declaring an Example Table must be exercised by its `@pytest.mark.req` test.
- Export `spec_examples` and tree-bound `record_example_result()` from `src/lockstep/checks_domain/pytest_plugin.py`.
- Lock edits/deletions to existing spec Example Table rows as Tier 1 in `plan_review.py` and render `## Approved Spec Examples` + `## Output & Scale Check` in `docs/generated/plan-review.md` via `plan_workflow.py`.
- Dogfood a real Example Table in `openspec/specs/check-trace/spec.md` with positive and negative-control tests.

## Shortcuts / Left Out

- Dagu locked acceptance-test stage on `personal-vps` (`coding-feature.yaml` + `pipeline_runner.py`) lands immediately after this canonical PR merges as Phase 2b.

## Failure modes & controls

- Agent marks `@pytest.mark.req` on an empty test while ignoring the spec's Example Table: refused mechanically by `check_trace` (`unexecuted-example`), verified by negative-control test.
- Agent silently weakens an approved Example Table row: elevated to Tier 1 human approval by `plan_review.py`, verified by negative-control test.
- Core line ceiling (`13,750`) exceeded: controlled by keeping review rendering in `src/aes_addons/semantic_spectrum/` and trimming verbose docstrings in touched core files.

## Output & Scale Check

- Checked all 579+ existing scenarios across `openspec/specs/` to verify zero false-positive table parses on existing prose specs, and verified the new dogfooded `check-trace` Example Table executes end-to-end via `spec_examples()` and renders cleanly inside `docs/generated/plan-review.md`.

## Decision

- Source: Brian, 2026-12-30: "i am fine with this ... Design and build the single locked Example Table loop" (recorded in `docs/decisions/DECISIONS.md`).
