# Feedback cases

## Purpose

Keep observations separate until the evidence supports a shared cause.

## Requirements

### Requirement: Preserve individual findings and separate retries from decisions

Each reported finding SHALL have a distinct review identity within the relevant task, repository, rule and target. Capture source references, trial and outcome when available. Repeat observations of the same issue on the same task are effort, even across a mode change. Unknown task identities and old broad labels SHALL NOT supply independent evidence. A shorter lookback SHALL NOT turn a task first seen earlier into a new vote. Ignore malformed evidence when deciding whether to retire a control. Keep legacy logs readable and separate check infrastructure errors from governance decisions.

Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best, starting with fixing the feedback system"

#### Scenario: A label cannot follow another file

- **GIVEN** a drill input and an unreferenced file reported together
- **WHEN** the first is labeled a false alarm and only the second recurs
- **THEN** both remain reviewable and the second stays unlabeled across retries

#### Scenario: A trial can only strengthen a warning temporarily

- **GIVEN** a warning check, including one with per-spec warnings, with a named time-limited blocking experiment
- **WHEN** the check runs inside and after the experiment
- **THEN** it blocks during the experiment and resumes warning at expiry without weakening existing blocks
