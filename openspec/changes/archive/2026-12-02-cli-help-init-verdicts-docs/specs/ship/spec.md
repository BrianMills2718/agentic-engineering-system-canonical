## MODIFIED Requirements

### Requirement: Every planning-gate run is recorded

Each time ship runs one of its two planning gates it SHALL append one JSON line to `planning-verdicts/<YYYY-MM-DD>.jsonl` beside the day's ship log, holding `time`, `repo` (owner/name from origin), `branch`, `head`, `gate`, `mode`, `outcome` (`pass`, `skipped`, `warn`, `refuse`, `unavailable` or `off`), `reason` (the refusal or skip reason, or null) and `log` (the day's ship log). When zero one-page plans are touched or the planning validator is skipped because no plan content changed, `outcome` SHALL be `skipped` rather than `pass`. A record that cannot be written SHALL NOT stop the merge; the day's log SHALL say so.

Source: Brian, 2026-11-25: "i agree witht he warn but we should be recoridn these so we can review them afterwards to see whether they were helpful or not and how to make the paperwork actually valuable"; separating `skipped` from `pass` approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations").

#### Scenario: A warned gate is recorded

- **GIVEN** a new repository with no planning package and no planning setting
- **WHEN** ship merges it with a warning
- **THEN** a `planning gate` record has outcome `warn`, the reason, the branch, the 40-character head and the log path

#### Scenario: Refused, passed and off gates are recorded

- **GIVEN** a new repository with no planning package and the gate set to block
- **WHEN** ship refuses it, and then merges it after the default branch sets the gate off
- **THEN** the records hold a `refuse` and an `off` for the planning gate and a `skipped` for the one-page plans

#### Scenario: A skipped gate is recorded as skipped

- **GIVEN** a repository with a planning package where a branch changes only code and adds no one-page plan
- **WHEN** ship merges the branch
- **THEN** both `one-page plans` and `planning gate` are recorded with outcome `skipped` and a non-empty reason
