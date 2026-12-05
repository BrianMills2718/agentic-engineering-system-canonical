## MODIFIED Requirements

### Requirement: Agents get requirement text from the shell too

In a repository with OpenSpec specs, the edit hook SHALL answer a shell command that writes a file whose docstrings carry `Implements:` lines with those requirements' text, without a `permissionDecision`, and SHALL log the call as `openspec_text` with the requirement IDs; read-only shell commands (`cat`, `sed -n`, `grep`) and commands writing no implementing or decision-governed file SHALL get no requirement-text handover so read-only sessions do not bloat context.

Source: Brian, 2026-12-04: "i approve all of these" (stopping read-only shell commands from inflating agent context from 154k to 513k tokens).

#### Scenario: A shell command on an implementing file gets its requirement text

- **GIVEN** a file whose docstring says `Implements: ship/<requirement>`
- **WHEN** the agent writes it with a heredoc (`cat >`), edits it with `sed -i`, or redirects output into it, versus reading it with `cat`, `sed -n`, or `grep`
- **THEN** the write commands receive that requirement's text and no decision, while the read-only commands receive no requirement text

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, `symbols`, and `context_handover`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, `context_handover` defaulting to `warn` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). A set `PCW_MODE` environment variable (`block`, `warn`, or `off`) MUST override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-04: "i approve all of these" (fixing `PCW_MODE` precedence and `fixed:` consistency under explicit `warn`).

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `context_handover: off` and `derived_targets: block`
- **THEN** editing an implementing source file injects no requirement text while editing a `generated/` file is still refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and `PCW_MODE=block` overrides a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key or an invalid mode value for a guard sub-key
- **THEN** `side_file_problems` reports the invalid key or value and the hook treats an invalid sub-key mode as `block`
