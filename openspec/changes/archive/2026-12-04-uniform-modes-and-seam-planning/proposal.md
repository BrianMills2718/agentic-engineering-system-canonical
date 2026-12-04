# Proposal: Uniform block/warn/off modes and low-friction seam planning

Plan size: small

## Why

1. Several AES controls cannot yet be switched independently between `block`, `warn`, and `off` in `lockstep.yaml`:
   - `lockstep check prior-art` and `ship`'s prior-art gate bypass `checks:` modes.
   - `layout:` / `governed:` / `document_homes:` checks are binary (present = hard block, absent = off) rather than `block | warn | off`.
   - `guard:` in `lockstep.yaml` has only one global `mode`, so users cannot independently toggle `derived_targets`, `unplanned_files`, `document_homes`, `symbols`, or `context_handover` (injecting requirement prose on edits).
2. Upfront structural/interface planning in Lockstep became tedious because `layout:` originally cataloged all 653 files and `exports:` forced hand-typed quoted Python signatures in YAML for every internal cross-file helper, plus mid-turn edit refusals.

## What Changes

- Add `prior-art`, `layout`, and `seams` to `CHECK_NAMES` in `lockstep.yaml` (`prior-art` default `block`; `layout` and `seams` opt-in `DEFAULT_OFF`). Route `lockstep check prior-art` and `lockstep check layout` through `checks/cli.py`, honor `checks.layout` in `lockstep check --repo`, and honor `checks.prior-art` (read from the default branch) in `ship`.
- Extend `guard:` in `lockstep.yaml` with independent `block | warn | off` keys (`derived_targets`, `unplanned_files`, `document_homes`, `symbols`, `context_handover`) with `guard.mode` as the fallback default, and surface configured guard settings in `lockstep status --parts`.
- Add opt-in `lockstep check seams` (`src/lockstep/checks/seams.py`) to enforce Python-native component seams (`__all__` + full type annotations on exported functions + no external imports of internal submodules or non-`__all__` names, while leaving intra-package refactoring free).
- Add `lockstep layout sync` (`--check`, `--file`) to sync `exports:` in `lockstep.yaml` from Python AST signatures without hand-typing YAML strings.

## Prior art

Evaluated existing tools and workspace capabilities (`~/code2/workspace/docs/capabilities.md`):

- **import-linter** (already used by `lockstep check arch`): enforces module-to-module import rules from LikeC4, but does not verify `__all__` public interfaces, parameter/return type annotations on seam exports, or block external callers from importing internal submodules of an allowed package.
- **tach** (Rust Python module-boundary tool): enforces declared module `interfaces` (`__all__`/public symbols) across boundaries while leaving internal submodules unconstrained. Adopting `tach` as a second config file (`tach.toml`) alongside `lockstep.yaml` and `.importlinter` would split configuration and add a non-Python binary dependency; implementing the bounded AST seam check directly inside `lockstep.checks.seams` reuses `lockstep.yaml` and `.importlinter` with zero new dependencies.
- **Python `typing.Protocol` / `.pyi` + `mypy` / `pyright`**: already type-checks Python code, so keeping public interface signatures in Python (`__all__` + typed `def`s) instead of duplicating them in YAML avoids drift and syntax bugs.
- **Lockstep's existing `checks/config.py`, `side_file.py`, and `scaffold.py`**: already implement `block | warn | off` for 12 checks and `guard.mode`. Extending these existing modules avoids parallel config systems.

Decision: modify existing Lockstep config, guard, ship, and layout modules and build the bounded `lockstep.checks.seams` AST check inside Lockstep so every control uses `lockstep.yaml` with `block | warn | off`.
