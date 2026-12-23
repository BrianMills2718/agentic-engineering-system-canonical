# intent-gate Specification

## Purpose

Checks that non-trivial proposals record the user's exact request, shortcuts left out, and a cold-read review receipt.

## Requirements

### Requirement: Opt-in pre-implementation intent-alignment check in ship

`ship` SHALL read `planning.intent_check` (`off`, `warn`, or `block`, defaulting to `warn` when absent) from `lockstep.yaml` on the default branch at `origin` (never from the branch being shipped), executing zero LLM calls in `make check` or `ship` and running in gate order only after earlier planning gates pass. When `planning.intent_check` is `off`, `ship` SHALL skip the gate and record outcome `off` in `planning-verdicts/*.jsonl`. When `warn` or `block`, `ship` SHALL inspect every added or modified (`-z --no-renames --diff-filter=AM`, handling non-ASCII/special paths and renames without fail-open while excluding pure deletions) `openspec/changes/**/proposal.md` file since the merge base with the default branch; when none changed, it SHALL record outcome `skipped` and proceed. For each added or modified `proposal.md` (decoded with `utf-8-sig` and parsed outside fenced code blocks), `ship` SHALL require a non-empty `## Verbatim request` section, a non-empty `## Shortcuts / Left Out` section, and a matching content-hashed independent cold-read receipt in `$SHIP_STATE_DIR/intent.jsonl` recorded by `ship --record-intent-check <sha> --by <reviewer>` (refusing `self`, `builder`, `author`, or `implementer`, normalizing `archive/YYYY-MM-DD-` paths so pre-implementation receipts survive both rebases and `openspec archive` while any content edit invalidates them, and reporting `OSError` cleanly without a traceback). Under `warn`, missing sections or a missing receipt SHALL print a `ship: warning: intent check:` line, record outcome `warn`, and allow the merge; under `block`, `ship` SHALL refuse with nothing pushed and record outcome `refuse` unless `--intent-override "<reason>"` is given (which records the override in `intent.jsonl`, logs outcome `warn` with an `override:` reason in `planning-verdicts/*.jsonl`, and proceeds).

Source: Brian, 2026-12-07 ("why nto jsut turn it on everythwere?" and "yeah do it", defaulting `planning.intent_check` to `warn` everywhere while keeping `off` opt-out); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 5A).

#### Scenario: Missing proposal sections or cold-read receipt warns under warn mode and refuses under block mode

- **GIVEN** a branch adding an OpenSpec `proposal.md` lacking `## Verbatim request` or `## Shortcuts / Left Out` (or hiding them only inside fenced code blocks, or renaming+editing a proposal) or lacking a recorded cold-read receipt
- **WHEN** `ship` runs with `planning.intent_check` unset or `warn` on the default branch, and then with `planning.intent_check: block`
- **THEN** unset/`warn` prints a warning, records outcome `warn`, and merges; `block` refuses with nothing pushed, names the missing sections or receipt command, and records outcome `refuse`

#### Scenario: Recorded cold-read intent check passes merge and survives rebase until proposal changes

- **GIVEN** a branch adding an OpenSpec `proposal.md` (including with a UTF-8 BOM) with non-empty `## Verbatim request` and `## Shortcuts / Left Out` sections and `planning.intent_check: block` on the default branch
- **WHEN** `ship --record-intent-check HEAD --by intent-reviewer` runs, the change is archived (`openspec/changes/archive/YYYY-MM-DD-<name>/proposal.md`) and rebased onto a moved default branch, `ship` runs, and then `proposal.md` is edited without re-recording
- **THEN** the recorded receipt passes after both `openspec archive` and rebase, and editing `proposal.md` invalidates the receipt and refuses until re-recorded

#### Scenario: Self-reviewer is refused and override records the bypass reason

- **GIVEN** a branch adding an OpenSpec `proposal.md` with `planning.intent_check: block`
- **WHEN** `ship --record-intent-check HEAD --by self` runs, and then `ship --intent-override "urgent fix"` runs without a receipt
- **THEN** `--by self` exits non-zero without recording a receipt, and `--intent-override` merges, appends the override reason to `intent.jsonl`, and records outcome `warn` with `override:` in `planning-verdicts/*.jsonl`

#### Scenario: Off mode and pure archive-deletion commits skip the intent check

- **GIVEN** a repository with `planning.intent_check: off`, and separately a repository with `planning.intent_check: block` whose branch only deletes a merged `openspec/changes/archive/<name>/proposal.md`
- **WHEN** `ship` runs on each branch
- **THEN** `off` records outcome `off` and merges, and pure archive deletion records outcome `skipped` and merges without requiring a receipt
