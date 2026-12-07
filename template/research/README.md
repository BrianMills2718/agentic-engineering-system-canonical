# Research (non-normative)

This folder holds upstream research before anything becomes a normative requirement:

- `research/raw/` — Immutable raw inputs (fetched articles, transcripts, vendor docs, benchmark dumps). Never edit raw inputs in place.
- `research/*.md` — Synthesis notes, literature comparisons, and tradeoff analyses linking back to `research/raw/`.

## Hard promotion wall

`research/` is strictly **non-normative**. Do not declare OpenSpec requirements or code implementation links inside `research/` — Lockstep blocks normative requirement headings or `Implements:` markers under `research/` (excluding `research/raw/` and fenced examples).

When a finding is accepted, promote it explicitly through an OpenSpec change under `openspec/changes/<name>/` into `openspec/specs/` (or a decision record under `docs/decisions/`).
