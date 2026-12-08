## ADDED Requirements

### Requirement: The edit hook refuses code until the proposal records its prior-art search

When an agent writes a code file (through the Edit/Write tools or a shell write the hook can parse) in a repository where an unarchived OpenSpec change needs a prior-art record (by the rules of `src/lockstep/prior_art.py`: dated on or after its start date and adding a requirement) and has no decided record committed at HEAD, the edit hook SHALL refuse the write when `checks.prior-art` is `block` (the default), let it through with a warning and log `would_block` when it is `warn`, and skip this check when it is `off`. The message SHALL name each change lacking a record and say where to record it. A code file is any file outside `openspec/` and `generated/` whose suffix is not `.md`, `.txt` or `.rst`; writes to other files SHALL not be checked, so the proposal and its record can be written first.

Source: Brian, 2026-11-17: "every cpaability/featuer shoul dhave a prior art search so that we are only buidling what we need to. that needs to be ienforced" (code2-workspace Policy `prior-art-per-feature`). Timing moved from merge to proposal: Brian, 2026-12-08, "2 i aprpve", after the 2026-12-08 merge-gate review found 126 merge-time refusals in 30 days, each record written 18 to 60 seconds after the refusal (aes-config `docs/plans/harness-todo.md`, Gate review). The definition of a code file, requiring the record to be committed (so the hook and ship's commit-order check agree), and repository-wide blocking were inferred by agent.

#### Scenario: A code write while a change lacks its record is refused

- **GIVEN** an unarchived change that adds a requirement and has no prior-art record, and `checks.prior-art` unset
- **WHEN** an agent writes `src/app.py`
- **THEN** the hook refuses the write and names the change

#### Scenario: The proposal and its record can be written first

- **GIVEN** the same change with no record
- **WHEN** an agent writes `openspec/changes/<name>/prior-art.json` or a Markdown file
- **THEN** the hook does not refuse the write

#### Scenario: A decided record lets code through

- **GIVEN** the change's `proposal.md` has a `## Prior art` section with a decision and a candidate, committed
- **WHEN** an agent writes `src/app.py`
- **THEN** the hook does not refuse the write

#### Scenario: The prior-art setting decides refuse, warn or skip

- **GIVEN** a change with no record and `checks.prior-art: warn` (or `off`) on the default branch
- **WHEN** an agent writes `src/app.py`
- **THEN** the write goes through with a warning naming the change (with `off`, with no warning)
