## MODIFIED Requirements

### Requirement: Changed: Every listed requirement is named by a plan in the same change set

The changed check SHALL report a listed requirement as `unplanned` and exit 1 when no plan that is new or different from the base revision names it. A plan names a requirement when it is an OpenSpec change (active, or archived since the base) whose spec delta has a heading for that requirement, or a page in `docs/plans/` or an OpenSpec change's `proposal.md` whose `Closes:` or `Wording-only:` line lists the requirement ID, or a `Wording-only:` line in the message of a commit in `base..HEAD` (a one-line declaration that needs no plan file).

Source: Brian, 2026-11-17: "the gaps relevant to that normative docuemntation need to be replanned" (code2-workspace issue 842; approved for build 2026-11-17, "i approve"). Which files count as a plan is inferred by agent (the two places `lockstep status` already reads a `Closes:` line from).

#### Scenario: Changed: A spec edited with no plan is unplanned

- **GIVEN** a requirement whose statement was edited in `openspec/specs/` since the base, and no change or plan page added or edited since the base
- **WHEN** the check runs
- **THEN** it reports the requirement as `unplanned` and exits 1

#### Scenario: Changed: An archived change in the same change set is its plan

- **GIVEN** a requirement whose statement differs from the base, and a change archived since the base whose spec delta has a heading for it
- **WHEN** the check runs
- **THEN** it names the archived change as the plan and reports no `unplanned` finding

#### Scenario: Changed: A plan page that was not touched does not count

- **GIVEN** a requirement whose statement differs from the base, and a page in `docs/plans/` with a `Closes:` line for it that is identical at the base
- **WHEN** the check runs
- **THEN** it reports the requirement as `unplanned`

#### Scenario: Changed: A Wording-only line in a commit message is a plan

- **GIVEN** a requirement whose statement was reworded since the base with no scenario changed and no plan file, and a commit in `base..HEAD` whose message has the line `Wording-only: <requirement id>`
- **WHEN** the check runs
- **THEN** it reports no `unplanned` and no `no-scenario-changed` finding for the requirement, prints the wording-only declaration, and exits 0
