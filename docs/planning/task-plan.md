# Task Plan

## Verbatim request

"approve" — teach `ship` (`ship_fast_lane.merge_pr_with_retry`) to wait for pending required GitHub status checks (`gh pr checks <number> --required --watch --fail-fast`) before retrying `gh pr merge --match-head-commit` instead of failing immediately right after PR creation.

## Deliverables

- Add requirement `Wait for pending required GitHub status checks before retrying merge` and two scenarios (passing watch -> retry merge; failing watch -> stop without retrying) to `openspec/specs/ship-fast-lane/spec.md`.
- Update `src/lockstep/ship_domain/ship_fast_lane.py` (`_wait_required_checks`, `merge_pr_with_retry`, updated `Status:`) while keeping core production Python lines under `13,750`.
- Add positive and negative-control unit tests in `tests/ship/test_ship_fast_lane.py` linked via `@pytest.mark.req`.

## Shortcuts / Left Out

- Does not bypass any required check or weaken `--match-head-commit`; callers can disable waiting with `SHIP_WAIT_CHECKS=0`.

## Failure modes & controls

- GitHub Actions check has not registered in the first 1-2s after `gh pr create` ("no checks reported"): retries `gh pr checks --required --watch --fail-fast` once after `$SHIP_MERGE_RETRY_DELAY`.
- A required GitHub check fails: `--fail-fast` exits non-zero and `merge_pr_with_retry` stops immediately without retrying `gh pr merge` (covered by negative-control test).

## Decision

- Approved by Brian on 2026-12-29 ("approve"); recorded in `openspec/specs/ship-fast-lane/spec.md`.
