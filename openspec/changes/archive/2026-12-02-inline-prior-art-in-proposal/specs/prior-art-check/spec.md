## MODIFIED Requirements

### Requirement: A change that adds a requirement carries a prior-art record

`src/lockstep/prior_art.py` (`lockstep check prior-art`) SHALL fail (exit 1) for each unarchived OpenSpec change that needs a record and has neither a valid `prior-art.json` nor a decided inline `## Prior art` section in `proposal.md`, naming the change and where to record it, and for a `prior-art.json` that is not valid JSON or that breaks `src/lockstep/prior-art.schema.json`, printing each violation with its place in the file. An inline `## Prior art` section in `proposal.md` SHALL pass when it contains at least one substantive line naming a decision (`adopt`, `combine`, `fork`, `modify`, or `build`) and SHALL fail when empty, placeholder (`TBD`/`TODO`), or undecided (`not yet evaluated`). It SHALL exit 0 when every change that needs a record passes.

Source: Brian, 2026-11-17 ("every cpaability/featuer shoul dhave a prior art search so that we are only buidling what we need to"); inline `## Prior art` in `proposal.md` without requiring a separate `prior-art.json` file approved by Brian, 2026-12-02.

#### Scenario: No record on a change that adds a requirement

- **GIVEN** an unarchived change dated 2026-11-18 with `## ADDED Requirements`, no `prior-art.json`, and no `## Prior art` section in `proposal.md`
- **WHEN** the check runs
- **THEN** it exits 1 and names `proposal.md` and `prior-art.json`

#### Scenario: Complete record

- **GIVEN** the same change with a complete `prior-art.json`, or with a decided inline `## Prior art` section in `proposal.md`
- **WHEN** the check runs
- **THEN** it exits 0 (and fails if the inline section is empty or says `not yet evaluated`)

#### Scenario: Invalid JSON

- **GIVEN** a `prior-art.json` that is not JSON
- **WHEN** the check runs
- **THEN** it exits 1
