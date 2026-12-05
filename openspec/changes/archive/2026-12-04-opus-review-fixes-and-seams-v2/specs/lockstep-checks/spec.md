## MODIFIED Requirements

### Requirement: Prior-art and layout checks obey lockstep.yaml modes

`lockstep check prior-art` and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:` in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the repository has a `layout:`/`governed:`/`.aes/target.yaml` plan and `off` otherwise), and `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.

Source: Brian, 2026-12-04: "i approve all of these" (fixing Opus review defects on uniform defaults and YAML exit 2).

#### Scenario: Prior-art check honors warn and off in lockstep.yaml

- **WHEN** `checks.prior-art` is set to `off` or `warn` in `lockstep.yaml` and a change lacks a prior-art record
- **THEN** `lockstep check prior-art` skips with exit 0 under `off`, prints a warning and exits 0 under `warn`, and exits 1 under `block`

#### Scenario: Layout check defaults to off and honors block warn and off

- **WHEN** `lockstep check layout` runs on a repository without a layout plan, or with `checks.layout` set to `off`, `warn`, or `block`
- **THEN** it defaults to `off` without a layout plan and `block` with one, skips with exit 0 under `off`, warns with exit 0 under `warn`, and fails with exit 1 under `block`

#### Scenario: Whole-tree check honors explicit checks.layout mode

- **WHEN** `lockstep check --repo` runs on a repository with a layout problem and `checks.layout` is `off` or `warn`, or when `lockstep.yaml` is malformed YAML
- **THEN** it exits 0 under `off` (skipping), exits 0 with a warning under `warn` while printing an `OUTCOME` line, and exits 2 on malformed YAML

### Requirement: Seams: Component public interfaces are declared in Python and enforced at check time

`lockstep check seams` (default `off`, configurable `block`, `warn`, or `off` in `checks.seams`) MUST verify each module or package named in `seams:` in `lockstep.yaml` (or mapped from `.importlinter` when `seams: arch`) statically via Python AST without executing repository code: each seam MUST exist, define a static `__all__` (supporting `=`, `+=`, and `.extend`), define or import every name in `__all__`, type-annotate every exported function (including multi-hop internal re-exports), every exported class's `__init__` parameters and public methods, and every field on exported data-shape classes (`dataclass`, `BaseModel`, `TypedDict`, `NamedTuple`, `Protocol`), and no production source module outside a seam package may import internal submodules, private names not in `__all__`, wildcard imports, or access non-`__all__` attributes on an imported seam alias. Any unparseable production Python file MUST be reported as a `syntax-error` finding (fail closed). Internal modules within the same seam package MUST remain unconstrained. `lockstep seams scaffold` MUST create typed stub `__init__.py` files for missing declared seams without overwriting existing files.

Source: Brian, 2026-12-04: "i approve all of these" (fixing Opus review seam gaps, data-shape checks, fail-closed parsing, and upfront seam scaffolding).

#### Scenario: Valid typed package seam allows internal sibling imports and public external imports

- **WHEN** a package declared in `seams:` defines `__all__` (via `=` or `+=`) with typed exported functions and typed data-shape classes, internal submodules import each other freely, and external modules import only names in `__all__` from the package root
- **THEN** `lockstep check seams` passes with `findings=0` and exit 0

#### Scenario: Missing seam or missing **all** or untyped export fails the seams check

- **WHEN** a declared seam file does not exist, lacks a static `__all__`, lists a missing symbol in `__all__`, exports a function (directly or via multi-hop internal re-export) or exported class method missing type annotations, or declares an untyped data-shape class field
- **THEN** `lockstep check seams` reports each finding and exits 1 under `block`

#### Scenario: External import of internal submodule or non-**all** name fails the seams check

- **WHEN** a production source module outside a seam package imports an internal submodule of the seam, imports a name not in `__all__`, accesses a non-`__all__` attribute on an imported seam alias, uses a wildcard import from the seam, or has a syntax error
- **THEN** `lockstep check seams` reports each violation (failing closed on syntax errors) and exits 1 under `block`

#### Scenario: Seams from arch reads mapped components from .importlinter

- **WHEN** `seams: arch` is configured in `lockstep.yaml` and `.importlinter` contains generated component contracts
- **THEN** `lockstep check seams` checks every mapped component module from `.importlinter`

#### Scenario: Seams check obeys block warn and off modes

- **WHEN** `checks.seams` is unset/`off`, `warn`, or `block` in `lockstep.yaml`
- **THEN** `lockstep check seams` skips with exit 0 under `off`, warns with exit 0 under `warn`, and exits 1 under `block` when findings exist

#### Scenario: Seams scaffold creates missing seam stubs without overwriting existing files

- **WHEN** `lockstep seams scaffold` runs for a repository declaring one missing seam and one existing seam in `seams:`
- **THEN** it creates a typed stub `__init__.py` with `__all__` for the missing seam, leaves the existing seam untouched, and exits 0

### Requirement: Layout sync updates exports from Python AST without hand-editing YAML

`lockstep layout sync` MUST read typed public signatures from Python source files via AST (without executing code), default to propose/check mode (reporting drift without modifying `lockstep.yaml`), apply updates atomically with wide YAML formatting (`width=4096`, preserving comments and avoiding trailing-space re-wrapping) only when `--write` is passed, refuse untyped public functions instead of mirroring them, compare normalized signatures via `parse_export`, exit 2 on Python syntax errors, and strip only a leading `./` prefix from `--file` paths.

Source: Brian, 2026-12-04: "i approve all of these" (hardening layout sync and preventing post-hoc mirroring by default).

#### Scenario: Layout sync updates exports in lockstep.yaml from typed Python signatures

- **WHEN** `lockstep layout sync --write` runs after a planned Python module's typed public function signature changes
- **THEN** `lockstep.yaml` is atomically updated with the matching quoted signature while preserving comments and wide lines without trailing spaces, and untyped public functions are refused

#### Scenario: Layout sync --check reports drift without modifying lockstep.yaml

- **WHEN** `lockstep layout sync` (default propose mode) or `lockstep layout sync --check` runs while `exports:` in `lockstep.yaml` differs from the Python AST signatures
- **THEN** it exits 1 reporting the out-of-date file and leaves `lockstep.yaml` untouched

## ADDED Requirements

### Requirement: Symbol gate honors **all** when present

When a planned Python source file declares a static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__` are not flagged as undeclared public exports.

Source: Brian, 2026-12-04: "i approve all of these" (unifying public-symbol definition onto `__all__` across seams and symbol gate).

#### Scenario: Helper omitted from **all** is not refused by symbol gate

- **WHEN** a planned Python file defines `__all__ = ["public_fn"]` and adds a helper function `internal_helper()` not in `__all__`
- **THEN** `added_symbol_problems` and `symbol_problems` report no undeclared-export finding for `internal_helper`
