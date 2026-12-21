# Python Component Seams Check

## Purpose

Component seams check (`lockstep check seams` and `lockstep seams scaffold`): verifies static `__all__` public interfaces, type annotations, and external import boundaries via Python AST.

## Requirements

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
