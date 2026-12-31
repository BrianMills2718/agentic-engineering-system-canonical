# Project map

## Purpose

Find the one place to change a fact and the people, code and checks affected by that change. A link to a test tells a reader what to run. The result requires separate current evidence.

## Requirements

### Requirement: One lookup shows current context and change impact

The offline map command SHALL answer from a file, rule or example, identify source locations and readers in both directions and display applicable rules, examples, test names and current evidence. It SHALL distinguish intent from an observed result and surface uncertainty. Refresh using current inputs on each lookup. Show an overview by default and affected files for a proposed change. An opt-in final check SHALL report findings in warning mode, refuse unjustified files in blocking mode and name a recovery path. Support the same checks without editor hooks. When both plan review and the system map are enabled, a triggered review SHALL compare affected examples against the accepted base, show where to check the consequences, and surface linked questions without asserting delivery.

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (AES system map, human and agent views, pilot before enforcement).

#### Scenario: A reader can follow a rule from either end

- **GIVEN** a linked spec, implementation and test
- **WHEN** looking up any of the three, then changing the example
- **THEN** all paths reveal the same rule and test, the next view reflects the new example and a missing run is not a pass

#### Scenario: A pilot distinguishes advice from refusal

- **GIVEN** a change adding an unsupported file
- **WHEN** the same change is checked in warning and blocking modes
- **THEN** the warning permits it and the blocking check refuses it with a repair path

#### Scenario: A person sees what would change before accepting the plan

- **GIVEN** a plan changing the order of records with a linked question
- **WHEN** the person opens the generated review and the example later changes
- **THEN** the review contrasts the accepted and proposed order, identifies the implementation and test and remaining choice, and the previous review is stale
