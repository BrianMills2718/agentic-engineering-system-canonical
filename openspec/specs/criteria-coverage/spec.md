# criteria-coverage Specification

## Purpose

Criteria-list coverage check ensuring every active listed ask maps to a requirement or dated cut (`criteria-coverage`).

## Requirements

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
