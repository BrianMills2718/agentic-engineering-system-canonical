# Justification for tracked changes

## Purpose

Keep the project navigable while allowing reversible work and legitimate new files.

## Requirements

### Requirement: New files need a purpose and a consumer

Compare the complete tracked change with its base. A new, copied or moved path SHALL have a specific responsibility and evidence of use. Prefer existing declarations to a manual entry. A catalog listing alone SHALL NOT justify a file. Surface evidence lost by moves and removals where resolvable. Keep old unrelated gaps advisory. An exceptional item SHALL state its purpose, consumer, lifetime and why it needs a separate file. Temporary exceptions need a machine-checkable end. Findings guide repair and never authorize deletion.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (AES system map, justified additions and staged adoption).

#### Scenario: An unclaimed JSON addition is reported

- **GIVEN** a new operations JSON file with no owner or consumer and a legitimate linked addition
- **WHEN** checking the change against its base
- **THEN** the first file needs justification and the linked file passes

#### Scenario: A regression test has a declared reader

- **GIVEN** a regression module under a declared pytest test path, an empty module and an example outside that path
- **WHEN** checking additions without acceptance markers
- **THEN** only the regression module has a test runner as a consumer. Selection alone establishes no execution result
