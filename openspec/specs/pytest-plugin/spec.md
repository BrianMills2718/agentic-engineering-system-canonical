# Lockstep Pytest Plugin

## Purpose

Connects pytest to Lockstep markers (`@pytest.mark.req`) and fails any test that skips without a stated reason.

## Requirements

### Requirement: The pytest plugin ships as a pytest11 entry point

Installing Lockstep SHALL register the `req` marker with pytest through a `pytest11` entry point (`lockstep.checks.plugin`), and registering it SHALL stay compatible with a project that also declares `req` in its own pytest configuration.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, slice 6 ("Requirement text in docstrings" and "Status per requirement" rows)

#### Scenario: The plugin registers the req marker

- **GIVEN** Lockstep is installed
- **WHEN** pytest starts with `--strict-markers`
- **THEN** tests marked `req` run, with or without the project's own declaration

### Requirement: A skipped test fails unless it says why skipping is right

Wherever Lockstep is installed, its pytest plugin SHALL report a test that skips (in setup or in the call) as
failed, naming the skip reason, unless the test carries `@pytest.mark.skip_ok("<reason>")` with a non-empty
reason. A test file that skips at collection SHALL be reported as a collection error. An expected failure
(`xfail`) SHALL be reported as pytest reports it.

Source: Brian, 2026-12-08: "go" (fix D: a test may no longer count as passed when it skipped itself because a
tool was missing). The `skip_ok` marker and the collection-time rule are inferred by agent (ignorance cannot
render green; an allow must be explicit and reasoned).

#### Scenario: A test that skips because a tool is missing fails

- **GIVEN** a test that calls `pytest.skip("node not installed")`
- **WHEN** pytest runs with Lockstep installed
- **THEN** the run exits non-zero and the failure names "node not installed"

#### Scenario: A reasoned skip_ok skip stays a skip

- **GIVEN** a skipped test marked `@pytest.mark.skip_ok("Windows-only behavior")`
- **WHEN** pytest runs
- **THEN** the test is reported as skipped and the run exits 0

#### Scenario: A skip_ok with no reason does not allow the skip

- **GIVEN** a skipped test marked `@pytest.mark.skip_ok` with no reason
- **WHEN** pytest runs
- **THEN** the run exits non-zero

#### Scenario: A file that skips at collection is an error

- **GIVEN** a test file whose top level calls `pytest.importorskip("a_module_that_is_missing")`
- **WHEN** pytest runs
- **THEN** the run exits non-zero and names the missing module

#### Scenario: An expected failure is unchanged

- **GIVEN** a test marked `xfail` that fails
- **WHEN** pytest runs
- **THEN** it is reported as xfailed and the run exits 0

### Requirement: Spec examples loader and tree-bound result recorder

`lockstep.checks.plugin` SHALL expose `spec_examples(scenario_id, repo=None)` returning typed `SpecExample(case, input, expected)` rows parsed directly from `openspec/specs/<capability>/spec.md` (failing with `ValueError` when the capability, scenario, or example table is missing or empty), and `record_example_result(...)` appending one JSON object per case to `.code2check/example-results.json`. Each object records the shared pytest run ID, working tree, scenario, case, expected value, observed value and pass flag. The plugin MUST also attach that run ID to the marked JUnit results. Later standalone tests cannot replace evidence from the recorded JUnit run. Record a mismatch or explicit failure as failed. An unavailable working tree cannot fall back to the last commit.

For each example, execute the operation on `row.input`, then call `record_example_result(sid, row.case, actual, expected=row.expected)` and assert the result against the approved expectation. If omitted, the recorder reads the expectation from the named case.

Source: Brian, 2026-12-31: "i approve all your recommendations" (record and verify actual output for every approved example).

Source: Brian, 2026-12-30: "i am fine with this ... Design and build the single locked Example Table loop (spec format + pytest loader/enforcer + Before/After plan-review.md table + Dagu test-first locked stage) as one cohesive, enforced design"

#### Scenario: spec_examples loads literal table rows and record_example_result writes tree-bound outcomes

- **GIVEN** an OpenSpec scenario with a Markdown `| Case | Input | Expected |` table inside a git repository
- **WHEN** a test calls `spec_examples("<capability>/<scenario>")` and `record_example_result(...)`
- **THEN** `spec_examples` returns the exact typed rows, raises `ValueError` on missing scenarios, and `record_example_result` writes a JSONL entry bound to the current working tree
