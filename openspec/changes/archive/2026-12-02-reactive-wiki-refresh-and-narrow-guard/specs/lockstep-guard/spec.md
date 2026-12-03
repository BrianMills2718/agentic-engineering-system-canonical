## MODIFIED Requirements

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write targets a tracked/non-ignored file under `generated/` or modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, the edit hook SHALL refuse (naming the owning source file and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off` or `PCW_MODE=off`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` files in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-02 ("you wouldnt be able to edit the current impelemtnation status outside of the code file because that is the soruce of truth"; narrow layout-free PreToolUse guard approved in `/grill-me` and `/goal`).

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `PCW_MODE=block`
- **WHEN** an agent edits lines inside `<!-- lockstep facts: mod-status -->` in `docs/page.md`
- **THEN** the hook denies the edit naming `src/mod.py` and `lockstep refresh`

#### Scenario: Editing prose outside a projected fact block is allowed

- **GIVEN** the same `docs/page.md` with prose above `<!-- lockstep facts: mod-status -->`
- **WHEN** an agent edits only the prose outside the fact block
- **THEN** the hook does not refuse the edit

#### Scenario: Editing a generated wiki file directly is refused

- **GIVEN** a repository with `lockstep.yaml` (with or without `layout:`) and `generated/wiki/core.md`
- **WHEN** an agent writes or edits `generated/wiki/core.md` (and separately creates or edits a normal `.py` file when `layout:` is absent)
- **THEN** the hook denies the edit to `generated/wiki/core.md` naming `openspec/specs/` and `lockstep check project`, and allows the normal `.py` edit without blocking
