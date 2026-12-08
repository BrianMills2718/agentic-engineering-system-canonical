## ADDED Requirements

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

### Requirement: Coverage is opted into for each list

A project's root `criteria-list.json` SHALL be able to declare more than one list: the list in its top-level keys and
each entry of its `lists` array. `lockstep criteria-coverage` (`src/lockstep/criteria_coverage.py`) SHALL check only a list that has `"coverage": true`,
and SHALL exit 0 and print nothing in a folder with no `criteria-list.json` or no such list. With `--repo DIR --list
FILE` it SHALL check that rows file against that folder's specs whether or not it is declared, writing nothing. A `--base` that does not resolve to a commit SHALL exit 2, never pass.

Source: Brian, 2026-11-28: "yes" to "Adopt these four changes for all projects?" (`agents/rule-sources.md`, Policy
`requirements-list-covered`). Opt-in per list is inferred by agent, so an existing frozen list does not start refusing
commits.

#### Scenario: No opted-in list is silent

- **GIVEN** a folder with no `criteria-list.json`, and one whose declared list has no `coverage` key and rows that name no requirement
- **WHEN** the check runs
- **THEN** it exits 0 and prints nothing

#### Scenario: A second list is checked beside an unchecked one

- **GIVEN** a declaration with an unchecked top-level list and a `lists` entry with `coverage` true and an uncovered row
- **WHEN** the check runs
- **THEN** it exits 1, naming that row and no row of the top-level list

#### Scenario: A named list file is tried by hand

- **GIVEN** an undeclared rows file with an uncovered row
- **WHEN** the check runs with `--list` naming it
- **THEN** it exits 1 and names the row

### Requirement: Every listed item has a written requirement or an approved cut

For each checked list the check SHALL exit 1, naming the file and row id, unless each row has an id unique in its
list, its `criterion` words, where they were said (`source` or `said`), and either `covered_by`, a non-empty array of
`<capability>/<requirement>` IDs each defined by a `### Requirement:` heading in `openspec/specs/<capability>/spec.md`
or in an open change's spec delta, or `cut`, an object with a non-empty `quote` and a `YYYY-MM-DD` `date`. A heading
in a code fence, in an archived change or under `## REMOVED Requirements` SHALL NOT count, and a requirement an open
change removes SHALL NOT count. A list with no rows, or a list file that is missing or not valid JSON, SHALL fail. The
check SHALL NOT judge what any text means.

Source: Brian, 2026-11-28: "Every item needs a written requirement behind it, or his quoted words (with date)
approving a cut or change. Otherwise the commit is refused" (approved with "yes"; Policy `requirements-list-covered`).

#### Scenario: A covered row passes

- **GIVEN** rows naming a requirement in a spec and one in an open change's delta
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: A requirement that does not exist is refused

- **GIVEN** a row with no `covered_by`, one naming an unknown ID, one naming an ID that only an archived change or a code fence holds, and one naming a requirement an open change removes
- **WHEN** the check runs
- **THEN** it exits 1 and names all four rows

#### Scenario: A cut needs a quote and a date

- **GIVEN** a row cut with a quote and a date, and rows cut with an empty quote or no valid date
- **WHEN** the check runs
- **THEN** it exits 1 naming only the incomplete cuts

#### Scenario: A row without its words or its place is refused

- **GIVEN** a covered row with no `source`, one with no `criterion`, and two rows with one id
- **WHEN** the check runs
- **THEN** it exits 1 and names each fault

### Requirement: A recorded item is not dropped or reworded silently

In declaration mode the check SHALL compare the checked rows with those at the base revision (`HEAD`, or `--base
REF`) and exit 1 for a row whose id and words are no longer in any checked list, including a list whose `coverage` was
turned off or removed, unless the row with that id in the same file carries a `cut` or `changed` record (quote and
date) that the base row did not. A row that already
carried a valid `cut` at the base MAY be removed, which is how a list is retired.

Source: Brian, 2026-11-28, the same approval: "his quoted words (with date) approving a cut or change". Comparing with
the base revision is inferred by agent: without it, deleting the row would pass.

#### Scenario: A deleted or reworded row is refused

- **GIVEN** a committed list, then one row deleted and another reworded without a record
- **WHEN** the check runs
- **THEN** it exits 1 and names both

#### Scenario: A reworded row with a new quote passes

- **GIVEN** a committed row, reworded with a `changed` quote and date and still covered
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: A list whose rows were all cut may be removed

- **GIVEN** a committed checked list whose every row carries a valid `cut`
- **WHEN** the list and its declaration are removed
- **THEN** the check exits 0

#### Scenario: Turning coverage off is refused

- **GIVEN** a committed checked list whose `coverage` is then removed
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: A base that is not a commit cannot pass criteria coverage

- **GIVEN** a committed opted-in list
- **WHEN** criteria coverage runs with `--base ""` or `--base no-such-ref`
- **THEN** it exits 2
