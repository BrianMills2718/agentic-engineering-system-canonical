# Lockstep Pytest Plugin

## Purpose

Pytest plugin (`pytest11` entry point `lockstep.checks.plugin` -> `lockstep.checks_domain.pytest_plugin`): registers `@pytest.mark.req` and `@pytest.mark.skip_ok` and fails unreasoned skips.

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
