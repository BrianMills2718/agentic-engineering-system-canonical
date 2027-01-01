# Task Plan

## Verbatim request

Find, confirm and fix bugs in the coding-agent tooling: real correctness bugs (wrong results, silent failures, data loss, races, Windows breakage), each reproduced independently, fixed at the root in small pull requests with a test that failed before, merged through ship

## Deliverables

- `lockstep status`, `show` and `check project` give a class-method test (`tests/x.py::TestX::test_y`) its own outcome instead of crashing; a test fails before the fix.
- `lockstep check changed` compares each marked test with its own definition, including every enclosing class and its decorators. A new method with the same name as an existing method must be labelled new.
- `lockstep check test-first` builds the right node ID for a class method from the JUnit report, so a class test that already passed on the base is reported; a test fails before the fix.
- Reading markers, tracing example tables and comparing current and archived test source all accept a UTF-8 byte-order mark.
- Apply the same UTF-8 support to the system map and generated catalog. Keep test consumers, Python imports, module status, summaries and public exports visible.

## Shortcuts / Left Out

- Other confirmed bugs from the same sweep go in separate small pull requests.

## Failure modes & controls

- Same-named tests can hide an edit or inherit the wrong result. Exercise sibling classes, nested classes and a module function together, with different labels and outcomes.
- A valid source file can pass marker discovery but fail a later parse. Exercise the complete changed check with the byte-order mark on either revision and the trace check with an example table.
- A source rewrite can shift the first line or discard its byte-order mark. Generate a linked example, verify the original prefix, then check that a second run reports no changes.

## Code vs. Agent Boundaries

- None

## Output & Scale Check

- None (no agent output)

Agent call: confidence: high, reversible: true, reason: Crash and silent-pass bug fixes requested by Brian's 2026-12-31 bug-hunt task; behaviour matches the existing specs, each with a failing-first test

Agent call: confidence: high, reversible: true, reason: The map and catalog already support Python files. A local parser fix preserves the existing file encoding and requires no migration.
