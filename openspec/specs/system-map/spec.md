# Project map

## Purpose

Find the one place to change a fact and the people, code and checks affected by that change. A link to a test tells a reader what to run. The result requires separate current evidence.

## Requirements

### Requirement: One lookup shows current context and change impact

The offline map command SHALL answer from a file, rule or example, identify source locations and readers in both directions and display applicable rules, examples, test names and current evidence. It SHALL distinguish intent from an observed result and surface uncertainty. Refresh using current inputs on each lookup. Show an overview by default and affected files for a proposed change. An opt-in final check SHALL report findings in warning mode, refuse unjustified files in blocking mode and name a recovery path. Support the same checks without editor hooks. When both plan review and the system map are enabled, a triggered review SHALL compare affected examples against the accepted base, show where to check the consequences, and surface linked questions without asserting delivery.

Each enabled check SHALL log all individual findings with stable reason codes and exact targets, a unique run identifier, available task and revision context and the actual enforcement outcome. Operational errors SHALL remain separate from findings. A warning baseline MAY run a named trial blocking unexplained additions until a committed date. The trial SHALL expire automatically without lowering standing protections.

Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best, starting with fixing the feedback system" (preserve individual incidents and allow reversible blocking trials).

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

#### Scenario: Feedback preserves each independent finding

- **GIVEN** a change with two unexplained paths and a supplied work item
- **WHEN** checking the same change twice and then checking with an invalid comparison base
- **THEN** each check writes one local record, both valid comparisons preserve both targets and causes, the work item and revision survive, retries have distinct run IDs, and the invalid comparison is a separate operational error

#### Scenario: An experiment ends without weakening baseline protections

- **GIVEN** a named blocking trial on a warning baseline with an exclusive UTC end date
- **WHEN** an unexplained addition and an unrelated lost reader are checked during and after the trial
- **THEN** the trial blocks the unexplained addition alone, expiry restores warnings automatically, and a permanent block on the base remains enforced
