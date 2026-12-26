# Requirement Source Provenance Check

## Purpose

Checks that every requirement and decision names who asked for it (human quote or agent inference) after the statement.

## Requirements

### Requirement: Sources: Every normative item names its source

The sources check SHALL fail when an OpenSpec requirement (in `openspec/specs` or an active change delta)
or a decision record in `docs/decisions/` (numbered `docs/decisions/[0-9]*.md` ADRs and entries in `docs/decisions/DECISIONS.md`, whether authored as `### <Title>` subsections with `Source:`/`Decider:` lines or rows in the `## Accepted Decisions` table with a `Source / Evidence` column) has no source attribution, so nobody mistakes an agent's guess for the owner's rule. A decision record may give a `Decider:` line instead, and `lockstep.decisions.read` SHALL also read `docs/decisions/DECISIONS.md` entries (including `Governs:` targets when present) alongside numbered ADRs.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (parse `docs/decisions/DECISIONS.md` in `sources` and `decisions.read` alongside numbered ADRs); earlier Brian, 2026-10-15 and 2026-11-11.

#### Scenario: Sources: Requirement without source fails

- **GIVEN** a spec whose requirement "Do the thing" has no `Source:` line
- **WHEN** the sources check runs
- **THEN** it reports `core/do-the-thing` as missing a source and exits 1

#### Scenario: Sources: Decision without source fails

- **GIVEN** a decision record `docs/decisions/0001-x.md` with neither `Source:` nor `Decider:`
- **WHEN** the sources check runs
- **THEN** it reports `decision/0001-x` as missing a source and exits 1

#### Scenario: Sources: Labeled items pass and are classified

- **GIVEN** one requirement with `Source: Brian, 2026-10-15: "..."` and one with `Source: inferred by agent (...)`
- **WHEN** the sources check runs with `--json`
- **THEN** it exits 0 and lists the first as `brian` and the second as `inferred`

#### Scenario: Sources: Living DECISIONS.md entries are checked for source attribution and governs links

- **GIVEN** a repository with `docs/decisions/DECISIONS.md` containing one `###` decision entry with `Source: Brian, 2026-12-21: "ok"` and `Governs: docs/architecture/model.c4`, one `## Accepted Decisions` row with an empty `Source / Evidence` cell, and no numbered ADR files
- **WHEN** `lockstep check sources` and `lockstep.decisions.read` run
- **THEN** `decisions.read` returns the `DECISIONS.md` entries with `docs/architecture/model.c4` in `paths` for the governed entry, and `sources` reports the unattributed row as `missing` and exits 1

#### Scenario: Sources: A configured human pattern replaces the default

- **GIVEN** `lockstep.yaml` with `sources: {human_pattern: dana}` and a requirement whose `Source:` line starts with "Dana"
- **WHEN** the sources check runs with `--json`
- **THEN** it lists that requirement as `brian` (the human class), where without the setting it is `other`

### Requirement: Sources: The statement comes before its Source line

The sources check SHALL fail when an OpenSpec requirement's first paragraph is its `Source:` line, printing
`source-first <id>` with the file, so every requirement reads statement first and the spec reader never takes an
empty statement.

Source: Brian, 2026-11-23: "i approve", to Q49 in `docs/planning/open-questions.json` ("Should every requirement put
its statement first and its `Source:` line after it, checked by `lockstep check`?").

#### Scenario: Sources: A Source line before the statement fails

- **GIVEN** a requirement whose first line under its heading is `Source: Brian, 2026-11-23: "yes"` and whose statement follows
- **WHEN** `lockstep check sources` runs
- **THEN** it prints `source-first` with that requirement's ID and exits 1, and once the statement comes first it reports nothing for it
