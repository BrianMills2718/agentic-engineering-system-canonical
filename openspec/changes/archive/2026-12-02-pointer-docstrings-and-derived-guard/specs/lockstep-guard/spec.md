## ADDED Requirements

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml`, when an agent edit or shell write targets a tracked/non-ignored file under `generated/` or modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, the edit hook SHALL refuse (or warn in warn mode), naming the owning source file and `uv run lockstep refresh` (or `uv run lockstep check project` for `generated/`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, or editing the owning source file itself, SHALL NOT be refused by this rule.

Source: Brian, 2026-12-02 ("you wouldnt be able to edit the current impelemtnation status outside of the code file because that is the soruce of truth"; "ok i approve all your reocmmendations", D3).

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `PCW_MODE=block`
- **WHEN** an agent edits lines inside `<!-- lockstep facts: mod-status -->` in `docs/page.md`
- **THEN** the hook denies the edit naming `src/mod.py` and `lockstep refresh`

#### Scenario: Editing prose outside a projected fact block is allowed

- **GIVEN** the same `docs/page.md` with prose above `<!-- lockstep facts: mod-status -->`
- **WHEN** an agent edits only the prose outside the fact block
- **THEN** the hook does not refuse the edit

#### Scenario: Editing a generated wiki file directly is refused

- **GIVEN** a layout repository with `generated/wiki/core.md` and `PCW_MODE=block`
- **WHEN** an agent writes or edits `generated/wiki/core.md`
- **THEN** the hook denies the edit naming `openspec/specs/` and `lockstep check project`
