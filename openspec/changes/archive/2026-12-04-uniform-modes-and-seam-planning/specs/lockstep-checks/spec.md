## ADDED Requirements

### Requirement: Prior-art and layout checks obey lockstep.yaml modes

`lockstep check prior-art` and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:` in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `off`), and `lockstep check --repo` (whole-tree check) MUST honor an explicit `checks.layout` setting (`off` skips, `warn` reports without exiting non-zero).

Source: Brian, 2026-12-04: "yeah i think it should be opt in. all of the aes fucntionality should be configurable with at least on-block, on-warn, and off options."

#### Scenario: Prior-art check honors warn and off in lockstep.yaml

- **WHEN** `checks.prior-art` is set to `off` or `warn` in `lockstep.yaml` and a change lacks a prior-art record
- **THEN** `lockstep check prior-art` skips with exit 0 under `off`, prints a warning and exits 0 under `warn`, and exits 1 under `block`

#### Scenario: Layout check defaults to off and honors block warn and off

- **WHEN** `lockstep check layout` runs on a repository with an unplanned governed file
- **THEN** it skips with exit 0 when `checks.layout` is unset or `off`, warns with exit 0 under `warn`, and fails with exit 1 under `block`

#### Scenario: Whole-tree check honors explicit checks.layout mode

- **WHEN** `lockstep check --repo` runs on a repository with a layout problem and `checks.layout` is explicitly `off` or `warn`
- **THEN** it exits 0 under `off` (skipping) and exits 0 with a warning under `warn` while still printing an `OUTCOME` line

### Requirement: Seams: Component public interfaces are declared in Python and enforced at check time

`lockstep check seams` (default `off`, configurable `block`, `warn`, or `off` in `checks.seams`) MUST verify each module or package named in `seams:` in `lockstep.yaml` (or mapped from `.importlinter` when `seams: arch`) statically via Python AST without executing repository code: each seam MUST exist, define a static `__all__`, define or import every name in `__all__`, type-annotate every exported function's parameters and return value, and no production source module outside a seam package may import internal submodules, private names not in `__all__`, or wildcard imports from that seam. Internal modules within the same seam package MUST remain unconstrained.

Source: Brian, 2026-12-04: "ia m just concerne dhtoguht that we impelemnted somethign badlhy that made ujpfront plannign tedious and that instead of solving th eimplemntation failrue we through away somethign that is from first pricnipels helpful"

#### Scenario: Valid typed package seam allows internal sibling imports and public external imports

- **WHEN** a package declared in `seams:` defines `__all__` with typed exported functions, internal submodules import each other freely, and external modules import only names in `__all__` from the package root
- **THEN** `lockstep check seams` passes with `findings=0` and exit 0

#### Scenario: Missing seam or missing **all** or untyped export fails the seams check

- **WHEN** a declared seam file does not exist, lacks a static `__all__`, lists a missing symbol in `__all__`, or exports a function missing parameter or return type annotations
- **THEN** `lockstep check seams` reports each finding and exits 1 under `block`

#### Scenario: External import of internal submodule or non-**all** name fails the seams check

- **WHEN** a production source module outside a seam package imports an internal submodule of the seam, imports a name not in `__all__`, or uses a wildcard import from the seam
- **THEN** `lockstep check seams` reports the violation and exits 1 under `block`

#### Scenario: Seams from arch reads mapped components from .importlinter

- **WHEN** `seams: arch` is configured in `lockstep.yaml` and `.importlinter` contains generated component contracts
- **THEN** `lockstep check seams` checks every mapped component module from `.importlinter`

#### Scenario: Seams check obeys block warn and off modes

- **WHEN** `checks.seams` is unset/`off`, `warn`, or `block` in `lockstep.yaml`
- **THEN** `lockstep check seams` skips with exit 0 under `off`, warns with exit 0 under `warn`, and exits 1 under `block` when findings exist

### Requirement: Layout sync updates exports from Python AST without hand-editing YAML

`lockstep layout sync` MUST read typed public signatures from Python source files via AST (without executing code) and update (or with `--check`, verify) quoted `exports:` entries in `lockstep.yaml` for planned files that declare `exports:` (or `--file PATH`), preserving existing YAML comments.

Source: Brian, 2026-12-04: "ia m just concerne dhtoguht that we impelemnted somethign badlhy that made ujpfront plannign tedious and that instead of solving th eimplemntation failrue we through away somethign that is from first pricnipels helpful"

#### Scenario: Layout sync updates exports in lockstep.yaml from typed Python signatures

- **WHEN** `lockstep layout sync` runs after a planned Python module's typed public function signature changes
- **THEN** `lockstep.yaml` is updated with the matching quoted signature while preserving existing comments

#### Scenario: Layout sync --check reports drift without modifying lockstep.yaml

- **WHEN** `lockstep layout sync --check` runs while `exports:` in `lockstep.yaml` differs from the Python AST signatures
- **THEN** it exits 1 reporting the out-of-date file and leaves `lockstep.yaml` untouched
