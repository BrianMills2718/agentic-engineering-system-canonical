# Task Plan

## Verbatim request

Find, confirm and fix bugs in the coding-agent tooling: real correctness bugs (wrong results, silent failures, data loss, races, Windows breakage), each reproduced independently, fixed at the root in small pull requests with a test that failed before, merged through ship

## Deliverables

- `lockstep status`, `show` and `check project` give a class-method test (`tests/x.py::TestX::test_y`) its own outcome instead of crashing; a test fails before the fix.
- `lockstep check changed` lists a class-method test instead of crashing; a test fails before the fix.
- `lockstep check test-first` builds the right node ID for a class method from the JUnit report, so a class test that already passed on the base is reported; a test fails before the fix.
- Reading `@pytest.mark.req` markers accepts a test file saved with a UTF-8 byte-order mark; a test fails before the fix.

## Shortcuts / Left Out

- Other confirmed bugs from the same sweep go in separate small pull requests.

## Failure modes & controls

- None

## Code vs. Agent Boundaries

- None

## Output & Scale Check

- None (no agent output)

Agent call: confidence: high, reversible: true, reason: Crash and silent-pass bug fixes requested by Brian's 2026-12-31 bug-hunt task; behaviour matches the existing specs, each with a failing-first test
