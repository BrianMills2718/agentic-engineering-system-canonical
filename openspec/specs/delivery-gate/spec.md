# delivery-gate Specification

## Purpose

Criteria delivery-evidence verification (`surface_link`, independent `judged_by`) and SHA-bound cold-delivery receipts.

## Requirements

### Requirement: Enforce criteria delivery evidence and report row counts in ship

When a repository contains `criteria-list.json` at its root, `ship` SHALL read every declared criteria list (top-level `files` and each entry of `lists`), print one status summary line (`ship: criteria <built> built, <partly> partly, <not_built> not built[, <cut> cut]`), and SHALL refuse before running the check with nothing pushed if any active (non-`cut`) row whose status starts with `built` or `accepted` lacks a non-empty `surface_link` or lacks an independent `judged_by` (non-empty and not `self`, `builder`, or `author`). When the branch adds or updates any active row to `built` or `accepted` relative to the default branch merge base, `ship` SHALL also require a recorded cold-delivery audit receipt in `$SHIP_STATE_DIR/delivery.jsonl` (default `~/.local/state/ship/delivery.jsonl`) keyed on the SHA-256 of the declared criteria files at `HEAD`, recorded via `ship --record-delivery-check <sha> --by <auditor>` (or bypassed with `--delivery-override <reason>`, which logs the override). Repositories without `criteria-list.json`, or branches with no newly-`built` or newly-`accepted` rows and no unverified `built` or `accepted` rows, SHALL pass without requiring a receipt.

Source: Brian, 2026-12-07 (approving closing the `"accepted"` bypass in `delivery_gate.py`); earlier Brian, 2026-12-06 (`"proceed"`, wiring mechanical `criteria-list.json` delivery evidence and content-hashed cold-auditor receipts into AES canonical `ship`).

#### Scenario: Ship prints criteria counts and refuses built rows missing surface link or independent judge

- **GIVEN** a repository with `criteria-list.json` declaring a list containing a `built` row with no `surface_link` or with `judged_by: "self"`
- **WHEN** `ship` runs on the branch
- **THEN** it prints the criteria status counts, refuses before running the check naming the offending row ID, pushes nothing, and exits 1

#### Scenario: Ship refuses newly built rows until a content-hashed delivery check receipt is recorded

- **GIVEN** a branch that updates a criteria row to `built` with a valid `surface_link` and `judged_by: "delivery-auditor"`
- **WHEN** `ship` runs without a recorded delivery receipt, then `ship --record-delivery-check <head> --by delivery-auditor` runs, then `ship` runs again
- **THEN** the first `ship` exits 1 naming the record command, recording the check exits 0, and the second `ship` passes the delivery gate (and `--delivery-override` logs and proceeds)

#### Scenario: Accepted status rows require the same delivery evidence and receipt as built rows

- **GIVEN** a repository with `criteria-list.json` declaring a list containing an active `"accepted"` row missing `surface_link` or independent `judged_by`, and separately an `"accepted"` row with valid evidence before and after recording a cold-delivery receipt
- **WHEN** `ship` runs on the branch
- **THEN** missing evidence refuses before running the check, valid evidence without a receipt refuses until `ship --record-delivery-check <head> --by <auditor>` runs, and after recording the receipt `ship` passes the delivery gate

#### Scenario: Repositories without criteria-list.json or without built rows skip receipt enforcement

- **GIVEN** a repository without `criteria-list.json`, or a branch whose `criteria-list.json` rows are only `not built`, `unproven`, `partly`, or `cut`
- **WHEN** `ship` runs
- **THEN** the delivery gate passes without requiring a delivery check receipt
