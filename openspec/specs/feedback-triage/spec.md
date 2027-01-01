# feedback-triage Specification

## Purpose

Lean zero-daemon local feedback loop (`lockstep feedback review|label|log|close|digest`) that triages non-pass Lockstep and `ship` firings as true catches, paperwork, or false alarms against `docs/GOAL.md` keep/cut thresholds, and tracks evidence-backed qualitative friction/correction items until closed.

## Requirements

### Requirement: Local feedback triage labels telemetry firings, enforces provenanced items, and renders a cut-threshold digest

The offline CLI SHALL retain review, label, log, close and digest with explicit path overrides, local-only JSONL and the existing event schema. Review keys identify a specific finding. Each label needs a reason and may add a task, cause, evidence and remedy. A corrected label supersedes the earlier one only for its own finding.

Keep counts of attempts, cases and independently reviewed tasks separate. An unidentified task, mixed or incomplete verdicts, corrupt rows and infrastructure failures cannot justify retiring a rule. Report only advisory retirement candidates after at least seven observed days and ten independent reviewed tasks for that rule, using the thresholds in docs/GOAL.md. Report unreviewed evidence and follow-up even when no rule qualifies. Surface evidence of the same cause across distinct tasks even when the original report was closed. A closed item stays closed.

Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best, starting with fixing the feedback system"

#### Scenario: Review, label, and digest weight firings, separate infra errors, and flag GOAL.md cut candidates

- **GIVEN** recurring warnings, repeated blocks, legacy labels, infrastructure errors and independent reviews
- **WHEN** a reviewer labels a case and checks the digest
- **THEN** repeated events cannot trigger retirement, errors stay separate and only sufficient independent evidence produces a recommendation

#### Scenario: Qualitative feedback log enforces evidence, drains on close, and keeps agent-feedback.v1 wire compatibility

- **GIVEN** an isolated `events.jsonl` path
- **WHEN** `lockstep feedback log` is called first without `--evidence` (negative control), then with valid `--kind`, `--target`, `--summary`, and `--evidence`, followed by `lockstep feedback digest`, `lockstep feedback close`, and a second `close` on the same ID (negative control)
- **THEN** the missing-evidence call exits `2` without writing, the valid call appends an `agent-feedback.v1` item row and appears as open in `digest`, closing drains the open count to `0`, and closing the already-closed or an unknown ID exits `2`
