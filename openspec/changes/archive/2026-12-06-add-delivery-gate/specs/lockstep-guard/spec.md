# Spec Delta: lockstep-guard

## ADDED Requirements

### Requirement: SessionStart includes red criteria rows and fresh copies start with criteria-list.json

When a repository contains `criteria-list.json` at its root, `lockstep session-start` (`build_context`) SHALL append a concise summary of declared criteria counts and up to 12 red (`not built`, `unproven`, or `partly`, excluding `cut`) rows for `claude`, `codex`, and `antigravity`, failing open on malformed JSON without breaking orientation output. Fresh copier template copies SHALL include a portable `criteria-list.json` starter (`{"lists": []}`) containing no machine-bound or owner-specific strings and excluded from `copier update` so existing repositories keep their own list.

Source: Brian, 2026-12-06, `"proceed"` (surfacing unmet verbatim asks across all three coding clients at session start and seeding `criteria-list.json` in fresh template copies).

#### Scenario: SessionStart appends red criteria rows for claude, codex, and antigravity

- **GIVEN** a repository with `criteria-list.json` listing one `not built` row, one `partly` row, one `built` row, and one `cut` row
- **WHEN** `lockstep session-start --client <client>` runs for `claude`, `codex`, and `antigravity`
- **THEN** each client receives valid formatted JSON containing the two red rows and counts while omitting the `built` and `cut` rows

#### Scenario: Fresh copier copy includes portable criteria-list.json starter

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `criteria-list.json` is inspected and `delivery_gate.refusal` runs against it
- **THEN** `criteria-list.json` exists with no owner/machine strings, parses as valid JSON, and passes `delivery_gate` cleanly
