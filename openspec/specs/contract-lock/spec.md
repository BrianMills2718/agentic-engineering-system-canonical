# contract-lock Specification

## Purpose

User-contract test deletion/weakening guard (`contract-lock`) and merge-base deletion-guard runner inside `ship`.

## Requirements

### Requirement: Ship runs the deletion guards against the merge base

Before the planning gates and the check, `ship` SHALL run the contract lock and criteria coverage in-process with
`--repo` the repository and `--base` the commit where the branch left the default branch. It SHALL refuse the merge,
pushing nothing, when either guard exits 1 (showing what it printed), when either exits 2 or raises (saying the guard
could not run, which is not a verdict), and when git cannot name a merge base. A repository with no contract test and
no opted-in criteria list SHALL pass silently. No `checks:` setting SHALL turn this gate off, and it SHALL run on every
`ship`, whether or not the tree check is reused from an earlier pass.

Source: Brian, 2026-12-08: "go", approving "`ship` runs the deletion checks at merge time" after the 2026-12-08 history
backtest showed the guards ran only as commit hooks. Refusing on a missing merge base and having no off switch are
inferred by agent (ignorance cannot render green; a per-repository off switch would let the guard be skipped). The
guards' own requirements below moved here from `code2-workspace` on 2026-12-08 and keep their original sources.

#### Scenario: Deleting a contract test is refused at merge

- **GIVEN** a branch that deletes a test function from a contract test file present at the merge base, with no approval comment
- **WHEN** `ship` runs
- **THEN** it exits 1 before the check, names the test, and pushes nothing

#### Scenario: An approved contract change merges

- **GIVEN** the same deletion with a new `# CONTRACT-CHANGE: "<quote>" (YYYY-MM-DD)` comment
- **WHEN** `ship` runs
- **THEN** it merges

#### Scenario: A repository without guarded files merges silently

- **GIVEN** a branch in a repository with no contract test and no `criteria-list.json`
- **WHEN** `ship` runs
- **THEN** it merges and prints no deletion-guard refusal

#### Scenario: No merge base refuses

- **GIVEN** a branch whose merge base with the default branch git cannot find
- **WHEN** `ship` runs
- **THEN** it exits 1 saying the deletion guards could not run, and pushes nothing

### Requirement: Lock applies only when contract tests exist

`lockstep contract-lock` (`src/lockstep/contract_lock.py`) SHALL inspect user-visible contract test files matching `tests/test_user_contract.py`,
`tests/test_user_contract_*.py`, or `tests/user_contract.spec.{js,mjs,ts}` (at any subdirectory depth). In a repository
with no such file at either the base revision (`HEAD`, or `--base REF`) or the current working tree/index, it SHALL
exit 0 and print nothing. A `--base` that does not resolve to a commit SHALL exit 2, never pass.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`, `agents/rule-sources.md`).
Silent opt-in when no contract test exists is inferred by agent so repositories adopt it incrementally.

#### Scenario: Repository without contract tests is silent

- **GIVEN** a git repository with ordinary unit tests and no `test_user_contract*` or `user_contract.spec.*` file
- **WHEN** `lockstep contract-lock` runs
- **THEN** it exits 0 and prints nothing

#### Scenario: Adding a first contract test file passes

- **GIVEN** a git repository with no contract test file at base and a newly added `tests/test_user_contract.py`
- **WHEN** `lockstep contract-lock` runs
- **THEN** it exits 0

#### Scenario: A base that is not a commit cannot pass the contract lock

- **GIVEN** a repository
- **WHEN** the contract lock runs with `--base ""` or `--base no-such-ref`
- **THEN** it exits 2 saying it cannot run

### Requirement: New contract tests and stronger assertions pass

When a contract test file already exists at the base revision, `lockstep contract-lock` SHALL allow adding new
`test_*` functions (Python) or `test(...)`/`it(...)` cases (JS/TS), adding helper code outside existing test functions,
and appending additional `assert` or `expect` statements to an existing contract test while keeping all prior
statements intact.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`: agents can freely add
contract tests and refactor underneath them, but cannot silently weaken existing ones).

#### Scenario: Adding a new test and appending an assertion both pass

- **GIVEN** a committed `tests/test_user_contract.py` with `test_research_question_visible`
- **WHEN** a new `test_desktop_layout` function is added and an extra `assert` is appended to `test_research_question_visible`
- **THEN** `lockstep contract-lock` exits 0

### Requirement: Deleting or weakening a contract test requires dated approval

Compared against the base revision (`HEAD` or `--base REF`), `lockstep contract-lock` SHALL exit 1, naming the file
and test name, whenever an existing contract test file is deleted, an existing `test_*` function (Python) or
`test(...)`/`it(...)` case (JS/TS) is deleted or renamed, an existing test is newly marked skipped or expected-fail
(`skip`, `skipif`, `xfail`, `pytest.skip`, `test.skip`, `it.skip`), or any existing statement inside an existing
contract test is modified or removed — unless the current file adds a new dated approval comment
(`# CONTRACT-CUT: "<quote>" (YYYY-MM-DD)` or `# CONTRACT-CHANGE: "<quote>" (YYYY-MM-DD)` in Python;
`// CONTRACT-CUT:` or `// CONTRACT-CHANGE:` in JS/TS) with a non-empty quote and valid ISO date that was not present at
the base revision. Deleting an entire contract file requires a matching approval comment in a remaining contract file
or an explicit `--allow-file-delete-record` retirement doc under `docs/retired/` naming the deleted file, a non-empty
quote, and a valid ISO date.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`). Exact comment syntax and
AST comparison mechanics are inferred by agent.

#### Scenario: Deleting or weakening an existing test is refused

- **GIVEN** a committed `tests/test_user_contract.py` with two test functions
- **WHEN** one function is deleted and the other has an assertion removed without an approval comment
- **THEN** `lockstep contract-lock` exits 1 and names both tests

#### Scenario: Skipping an existing contract test is refused

- **GIVEN** a committed `tests/test_user_contract.py` with `test_nav_works`
- **WHEN** `@pytest.mark.skip` is added to `test_nav_works` without an approval comment
- **THEN** `lockstep contract-lock` exits 1 and names `test_nav_works`

#### Scenario: Changing a contract test with a quoted dated approval passes

- **GIVEN** a committed `tests/test_user_contract.py` with `test_header_layout`
- **WHEN** `test_header_layout` is modified with a new `# CONTRACT-CHANGE: "switch to Option A" (2026-12-04)` comment
- **THEN** `lockstep contract-lock` exits 0

#### Scenario: Deleting a contract file without a retirement record is refused

- **GIVEN** a committed `tests/test_user_contract.py`
- **WHEN** the file is deleted with no `docs/retired/` record quoting approval
- **THEN** `lockstep contract-lock` exits 1 and names `tests/test_user_contract.py`

#### Scenario: JS contract spec weakening is refused unless approved

- **GIVEN** a committed `tests/user_contract.spec.ts` with a `test("desktop nav", ...)` case
- **WHEN** the case is changed to `test.skip(...)` without a `// CONTRACT-CHANGE:` comment, then approved with one
- **THEN** the unapproved change exits 1 and the approved change exits 0
