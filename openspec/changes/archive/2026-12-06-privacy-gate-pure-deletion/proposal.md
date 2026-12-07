# Proposal: Auto-pass pure-deletion commits in ship privacy_gate

Plan size: small
Wording-only: ship/a-delete-only-commit-needs-a-read-too

## Why

Public repositories routinely merge pure-deletion commits (such as post-merge `git rm` removal of archived OpenSpec folders). Requiring a separate LLM `publish-checker` subagent run on a commit that adds zero lines, zero new files, and zero binary changes adds multi-minute turnaround overhead without reducing privacy risk.

## What Changes

- Update `src/lockstep/privacy_gate.py` so non-octopus commits with zero added content lines (`+` in hunks under `--no-renames`), zero new files, zero added/changed binary files, and no secret token patterns in the commit message auto-pass `privacy_gate.refusal` with a clear `ship: privacy read: skipped for N pure-deletion commits` log line.
- Update the `ship/publish-only-commits-a-privacy-check-read` OpenSpec scenario and `tests/test_ship.py` accordingly.

## Prior art

- `src/lockstep/privacy_gate.py` (in this repository): already hashes commit messages and added lines with `--no-renames`.
- Decision: modify — extend `privacy_gate.py` directly rather than adding an external hook or weakening public-commit privacy checks for commits that add content.

## Source

Brian, 2026-12-06: `"soudns lik a lto fo process blaot. can we sped thsi up across this and eveyr other project wihtout lsogin much?"` -> `"i approve all ghih onidence decisison"` approving pure-deletion auto-pass in `privacy_gate.py`.
