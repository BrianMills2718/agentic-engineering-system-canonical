# Feedback learning

## Purpose

Compare the human cost of delivering work and decide whether an intervention addresses the cause of a failure. Keep the supporting observations local and separate from policy.

## Requirements

### Requirement: Compare task outcomes and review common causes

The offline feedback commands SHALL use the existing local event log. Record one current outcome per task in a named comparison, even when the same task spans repositories, retaining corrections as history. Show baseline and trial groups separately with counts of known observations for human correction minutes, minutes to useful delivery, requirement violations, avoidable work minutes and maintenance minutes. Missing measurements SHALL remain unknown. A comparison alone cannot establish causality.

A learning record SHALL cite existing finding keys or feedback items, a shared cause, the proposed change and its evidence. Consider removing or simplifying a constraint before changing the design, tools, context, an existing rule or adding a rule. A lasting intervention requires distinct evidence references for the original failure, a different ordinary case and a preserved working case. Provisional containment stays separate. Recording an intervention SHALL never change enforcement automatically or count retries as independent tasks.

Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best, starting with fixing the feedback system"

#### Scenario: A corrected task counts once

- **GIVEN** a baseline observation, its correction from another repository and a trial observation with unknown maintenance time
- **WHEN** the results are reviewed
- **THEN** the correction replaces the earlier observation and unknown time contributes neither a value nor a denominator

#### Scenario: A lasting intervention needs evidence

- **GIVEN** incidents in two repositories with a common cause
- **WHEN** an agent records an intervention
- **THEN** the record retains the linked evidence and alternatives and refuses lasting status without all three independent checks
