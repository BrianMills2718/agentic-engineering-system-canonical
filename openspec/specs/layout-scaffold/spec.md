# Layout Scaffolder & Export Sync

## Purpose

Layout scaffolding and export sync (`lockstep layout` and `lockstep layout sync`): generates missing planned Python stubs with `Implements:` docstrings and syncs typed exports from Python AST.

## Requirements

### Requirement: Layout sync updates exports from Python AST without hand-editing YAML

`lockstep layout sync` MUST read typed public signatures from Python source files via AST (without executing code), default to propose/check mode (reporting drift without modifying `lockstep.yaml`), apply updates atomically with wide YAML formatting (`width=4096`, preserving comments and avoiding trailing-space re-wrapping) only when `--write` is passed, refuse untyped public functions instead of mirroring them, compare normalized signatures via `parse_export`, exit 2 on Python syntax errors, and strip only a leading `./` prefix from `--file` paths.

Source: Brian, 2026-12-04: "i approve all of these" (hardening layout sync and preventing post-hoc mirroring by default).

#### Scenario: Layout sync updates exports in lockstep.yaml from typed Python signatures

- **WHEN** `lockstep layout sync --write` runs after a planned Python module's typed public function signature changes
- **THEN** `lockstep.yaml` is atomically updated with the matching quoted signature while preserving comments and wide lines without trailing spaces, and untyped public functions are refused

#### Scenario: Layout sync --check reports drift without modifying lockstep.yaml

- **WHEN** `lockstep layout sync` (default propose mode) or `lockstep layout sync --check` runs while `exports:` in `lockstep.yaml` differs from the Python AST signatures
- **THEN** it exits 1 reporting the out-of-date file and leaves `lockstep.yaml` untouched
