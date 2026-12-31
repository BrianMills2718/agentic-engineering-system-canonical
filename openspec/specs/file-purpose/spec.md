# Justification for tracked changes

## Purpose

Keep the project navigable while allowing reversible work and legitimate new files.

## Requirements

### Requirement: New files need a purpose and a consumer

Compare the complete tracked change with its base. A new, copied or moved path SHALL have a specific responsibility and evidence of use. Prefer existing declarations to a manual entry. A catalog listing alone SHALL NOT justify a file. Surface evidence lost by moves and removals where resolvable. Keep old unrelated gaps advisory. An exceptional item SHALL identify a purpose, consumer, lifetime and reason for a separate file. Temporary exceptions need a machine-checkable end. Findings guide repair and never authorize deletion.

The map and catalog SHALL use the file's own description first, then its layout purpose, then an exception purpose. An exception may inherit the existing purpose. Report conflicting exception summaries. A link to a document supports navigation. For data, distinguish a link from a reader. Recognize direct Python reads with literal project paths. A person may explicitly declare a runbook that references its input. A code comment alone cannot establish a reader. Static evidence makes no claim about execution.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (AES system map, justified additions and staged adoption).

#### Scenario: An unclaimed JSON addition is reported

- **GIVEN** a new operations JSON file with no owner or consumer and a linked addition read by code
- **WHEN** checking the change against its base
- **THEN** the first file needs justification and the linked file passes

#### Scenario: A regression test has a declared reader

- **GIVEN** a regression module under a declared pytest test path, an empty module and an example outside that path
- **WHEN** checking additions without acceptance markers
- **THEN** only the regression module has a test runner as a consumer. Selection alone establishes no execution result

#### Scenario: An exception inherits the owning purpose

- **GIVEN** a file described locally or in the layout and an exception naming a runbook
- **WHEN** a competing purpose is added to the exception
- **THEN** both views keep the owning summary and the check reports the conflict until the competing purpose is removed

#### Scenario: A mention is distinct from a data reader

- **GIVEN** a data file linked from a document and mentioned in a code comment
- **WHEN** the code starts reading the file and then removes the read
- **THEN** the link remains visible, the direct read establishes a consumer and its removal is reported
