## ADDED Requirements

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, `symbols`, and `context_handover`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, `context_handover` defaulting to `warn` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-04: "all of the aes fucntionality should be configurable with at least on-block, on-warn, and off options."

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `context_handover: off` and `derived_targets: block`
- **THEN** editing an implementing source file injects no requirement text while editing a `generated/` file is still refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key or an invalid mode value for a guard sub-key
- **THEN** `side_file_problems` reports the invalid key or value and the hook treats an invalid sub-key mode as `block`
