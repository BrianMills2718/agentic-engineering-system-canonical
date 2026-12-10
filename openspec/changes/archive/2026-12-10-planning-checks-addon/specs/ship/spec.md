## ADDED Requirements

### Requirement: Company Planning checks are a switchable add-on

The Company Planning merge checks (the planning-package gate and its validator launch, the new-repository and
plan-list rules, the one-page-plan check, and the plan-repair, upkeep-only and record-only exemptions) SHALL live in
the add-on `aes_addons.company_planning`, outside core's line budget. `ship` SHALL load it only to run a gate that
`planning.gate` or `planning.one_page_plans` in `lockstep.yaml` (or the copier answers) leaves on; both stay `off`
by default and keep their `off`, `warn` and `block` modes. When the add-on cannot be imported, an enabled gate SHALL
refuse the merge as unavailable (recorded as `unavailable`), never pass silently. A repository's results with the add-on
present SHALL be the same as before the move.

Source: Brian, 2026-12-10 ("i want all fo thee done"; direction: a core plus switchable add-ons, Brian, 2026-12-08).

#### Scenario: An enabled gate whose add-on is missing refuses

- **GIVEN** `planning.gate: block` and the add-on `aes_addons.company_planning` not importable
- **WHEN** ship runs the planning gate
- **THEN** the gate refuses as unavailable, saying the add-on could not be imported, and nothing is pushed

#### Scenario: A gate that is off never loads the add-on's checks

- **GIVEN** `planning.gate: off` and `planning.one_page_plans: off`
- **WHEN** ship runs
- **THEN** it prints each gate as off and runs no planning check
