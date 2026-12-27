# feedback-triage Specification

## Purpose

Lean zero-daemon local feedback loop (`lockstep feedback review|label|log|close|digest`) that triages non-pass Lockstep and `ship` firings as true catches, paperwork, or false alarms against `docs/GOAL.md` keep/cut thresholds, and tracks evidence-backed qualitative friction/correction items until closed.

## Requirements

### Requirement: Local feedback triage labels telemetry firings, enforces provenanced items, and renders a cut-threshold digest

`lockstep feedback` (dispatched lazily from `lockstep.cli` to `aes_addons.feedback_triage.feedback_triage`) SHALL expose five offline subcommands operating strictly on local JSONL logs (never requiring background daemons or LLM calls) with explicit path override flags (`--state-dir`, `--ship-log-dir`, `--verdicts-file`, `--events-file`):

- `review [--days 7] [--unlabeled] [--json]` SHALL scan recent Lockstep `hook-<YYYY-MM-DD>.jsonl` logs and `ship` `planning-verdicts/<YYYY-MM-DD>.jsonl` logs (filtered by filename date), separate governance firings (`pre_tool` `deny`/`would_block`, `check_run` `block`/`warn`, `ship` `refuse`/`warn`) from runtime infrastructure errors (`error` outcomes), group occurrences under deterministic `<repo>|<rule>|<target>` keys with occurrence counts, join last-write-wins labels from `verdicts.jsonl`, and report any corrupt JSONL lines counted.
- `label <key> <true_catch|paperwork|false_alarm> --reason <text> [--fix <ref>] [--force]` SHALL validate the label and non-empty reason (exiting `2` on invalid values), verify `<key>` matches a scanned firing unless `--force` is passed (warning on stderr if forced/unmatched), and append a last-write-wins UTF-8 JSONL row to `verdicts.jsonl`.
- `log --kind <friction|correction|skill_gap> --target <name> --summary <text> --evidence <ref> [--repo <name>]` SHALL require non-empty `--target`, `--summary`, and `--evidence` (exiting `2` on empty/whitespace input so unprovenanced items are refused), append an `agent-feedback.v1` `record_type: "item"` row with a collision-resistant `fb-YYYYMMDD-<6hex>` ID to `events.jsonl`, and print the created ID.
- `close <id> <fixed|wontfix|kept> --note <text>` SHALL validate disposition and non-empty note, refuse unknown or already-closed IDs with exit `2`, and append an `agent-feedback.v1` `record_type: "close"` row so resolved items drain from the open queue.
- `digest [--days 7] [--json]` SHALL weight verdict counts by raw firing occurrences per labeled cluster, compute `false_alarm_rate = false_alarm / labeled_firings`, flag governance rules with `[CUT CANDIDATE (confirm >=10 tasks)]` when `true_catch == 0 and labeled_firings >= 20` or `false_alarm_rate > 0.30 and labeled_firings >= 5` (marking `< 5` labeled firings as `low-sample`, never flagging runtime infrastructure errors as governance cut candidates), list open `events.jsonl` items grouped by target, and end plain output with `RESULT feedback open=<n> unlabeled=<m> cut_candidates=<k> exit=0`.

Source: Brian, 2026-12-27: "ys" (approve lean 3-part zero-daemon feedback loop combining `lockstep telemetry` catch/false-alarm triage with a single provenanced local Windows `events.jsonl` queue and 1-screen digest).

#### Scenario: Review, label, and digest weight firings, separate infra errors, and flag GOAL.md cut candidates

- **GIVEN** a temporary Lockstep state directory containing `6` `Bash` `document_home` `would_block` rows, `20` `maintainability` `block` rows, `2` `post_refresh` runtime `error` rows, and a `ship` `planning-verdicts` `refuse` row
- **WHEN** `lockstep feedback review`, `lockstep feedback label` (labeling the `document_home` cluster `false_alarm` and re-labeling the `maintainability` cluster last-write-wins as `paperwork`), and `lockstep feedback digest` run in plain and `--json` modes
- **THEN** `review` groups each cluster with accurate raw counts, `verdicts.jsonl` folds last-write-wins across all history, `digest` flags both `guard:document_home` (`>30%` false alarms with `>=5` labeled) and `check:maintainability` (`0` true catches across `>=20` labeled) as `[CUT CANDIDATE (confirm >=10 tasks)]`, keeps `post_refresh` runtime errors out of governance cut candidates, and rejects an invalid label or empty reason with exit `2`

#### Scenario: Qualitative feedback log enforces evidence, drains on close, and keeps agent-feedback.v1 wire compatibility

- **GIVEN** an isolated `events.jsonl` path
- **WHEN** `lockstep feedback log` is called first without `--evidence` (negative control), then with valid `--kind`, `--target`, `--summary`, and `--evidence`, followed by `lockstep feedback digest`, `lockstep feedback close`, and a second `close` on the same ID (negative control)
- **THEN** the missing-evidence call exits `2` without writing, the valid call appends an `agent-feedback.v1` item row and appears as open in `digest`, closing drains the open count to `0`, and closing the already-closed or an unknown ID exits `2`
