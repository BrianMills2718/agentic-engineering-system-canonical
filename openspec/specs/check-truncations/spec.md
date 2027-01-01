# Silent Truncation Check

## Purpose

Flags newly added raw Python slice truncations (`[:N]` with `N >= 80`) in production code unless they carry an explicit `# truncate-ok: <reason>` comment, steering callers toward loud truncation helpers such as `llm_client.clip_text`.

## Requirements

### Requirement: Truncations: An added silent slice is flagged

`lockstep check truncations --base <rev>` SHALL read the lines added between where the branch started (as for the
changed check) and the working tree in tracked non-test `.py` files, parse each file with Python's `ast` module,
and report each added subscript slice `x[:N]` or `x[0:N]` where `N` is an integer literal `>= 80` and the line
does not carry a `# truncate-ok:` comment with at least three words of reason, printing
`silent-truncation <path>:<line> [:<N>]`. Lines already present at `<rev>` and test files (`tests/`, `test_*.py`,
`*_test.py`) SHALL never be reported.

Source: Brian, 2027-01-01: "is there any other truncation in any of my projects? truncation is almost never on purpose. it would actually be cool if we could make warnings happen any time something is truncated" / "i approve". The 80-character threshold and `# truncate-ok:` three-word reason format are inferred by agent to avoid flagging short ID/hash prefixes (`[:16]`) while matching the `check-suppressions` reason convention.
Worked example: Adding `body = text[:500]` in a non-test Python file fails `lockstep check truncations --base main` with `silent-truncation src/app.py:2 [:500]`; adding `title = text[:200]  # truncate-ok: UI card preview title` or calling `llm_client.clip_text(text, 500, label="body")` passes.
Confirmed review: 49be37d85655141f4801b76c6a2294147691dc7e726a00cc6497a761df6bdffb

#### Scenario: Truncations: An added silent slice fails

- **GIVEN** a branch that adds `body = text[:500]` to a tracked non-test Python file
- **WHEN** `lockstep check truncations --base main` runs
- **THEN** it prints `silent-truncation` with that file, line, and `[:500]` and exits 1

#### Scenario: Truncations: An explained truncate-ok slice passes

- **GIVEN** a branch that adds `title = text[:200]  # truncate-ok: UI card preview title` and `short = digest[:16]`
- **WHEN** `lockstep check truncations --base main` runs
- **THEN** it reports neither line and exits 0

#### Scenario: Truncations: A slice already at the base is not judged

- **GIVEN** a file that holds `body = text[:500]` at the base and a branch that edits a different line
- **WHEN** `lockstep check truncations --base main` runs
- **THEN** it reports nothing and exits 0

### Requirement: Truncations: Count line and exit status

The truncations check SHALL end with `RESULT truncations added=<n> allowed=<n> flagged=<n> exit=<0|1>`,
counting added slices `>= 80`, and exit 1 when `flagged` is above zero. When `<rev>` names no commit it SHALL
check nothing, print `RESULT truncations skipped="base <rev> not found" exit=0` and exit 0.

Source: as the requirement above (Brian, 2027-01-01); the line shape follows `check-suppressions`.

#### Scenario: Truncations: A base that names no commit skips

- **GIVEN** a repository with no revision named `nope`
- **WHEN** `lockstep check truncations --base nope` runs
- **THEN** it prints `RESULT truncations skipped="base nope not found" exit=0` and exits 0
