# Proposal: Fix Opus review defects and consolidate upfront seam planning

Plan size: small

## Why

An independent Claude Opus adversarial review of PR #1175 (plus a `git log -p lockstep.yaml` check showing 19 of 21 `exports:` commits changed `src/*.py` in the same commit) surfaced concrete defects and design overlaps:

1. Read-only shell commands (`cat`, `sed`, `grep`) injected 15–80 KB of requirement text per call in `hook.py`, inflating a read-only review from 154k to 513k tokens.
2. `checks.seams` was not wired into `init_repo._lefthook`, `template/Makefile`, or AES's `Makefile`; `layout` had conflicting defaults between `lockstep check layout` and `lockstep check --repo`; `PCW_MODE=block` lost to committed `guard.*` keys; explicit `guard.<feature>: warn` disabled `fixed:` globs; malformed `lockstep.yaml` crashed with exit 1 instead of 2; `_parse_yaml` returned a shared mutable dict; `ship` wrote no verdict record for `prior-art` and parsed unrelated `checks:` keys from `origin/main`.
3. `seams.py` failed open on unparseable caller files, missed `__all__ +=`, multi-hop re-exports, class methods, data-shape fields (`@dataclass` / `BaseModel` / `TypedDict` / `NamedTuple` / `Protocol`), and `import seam as s; s._secret()` attribute access, and lacked upfront stub scaffolding (`lockstep seams scaffold`).
4. `symbol_gate.py` and `unplanned_symbols.py` used a different definition of "public" (non-`_`) from `seams.py` (`__all__`), and `lockstep layout sync` wrote at 80-column width non-atomically without `--write` opt-in or untyped-export refusal.

## What Changes

- Restrict shell requirement-text handover (`_shell_spec_text` and layout-repo `decide_shell`) to shell write commands; read-only shell commands (`cat`, `sed -n`, `grep`) inject nothing.
- Fix `PCW_MODE` precedence (`PCW_MODE` wins over `lockstep.yaml` `guard.*`), preserve `fixed:` blocking under explicit `guard.<feature>: warn`, return deep copies from `side_file._parse_yaml`, catch `yaml.YAMLError` in `config.load` (exit 2), make `check_setting` tolerate unknown sibling check names, unify `layout` default across `check layout`, `check --repo`, and `status --parts`, wire `seams`/`layout`/`prior-art`/`maintainability` into `init_repo._lefthook` and `seams` into `template/Makefile` + AES `Makefile`, and record `ship` `prior-art` gate verdicts.
- Upgrade `seams.py` (fail closed on `SyntaxError`, `__all__ +=`/`.extend`, multi-hop re-exports, exported class methods and data-shape fields, seam-alias attribute access, and `lockstep seams scaffold`).
- Unify public-symbol detection on `__all__` (when present) in `symbol_gate.py` and `unplanned_symbols.py`, and harden `lockstep layout sync` (propose-only by default, `--write` to apply atomically with `width=4096`, refuse untyped functions, `removeprefix("./")`, normalized `parse_export` comparison).

## Prior art

Evaluated existing tools and workspace capabilities (`~/code2/workspace/docs/capabilities.md`):

- **mypy / pyright** (`strict` mode): checks types across modules, but does not enforce `__all__` encapsulation or block external imports of internal submodules in a package.
- **import-linter** (used by `lockstep check arch`): enforces module-to-module import layers, not `__all__` public interfaces or data-shape annotations.
- **Lockstep's existing `checks/seams.py`, `symbol_gate.py`, `scaffold.py`, `hook.py`, `side_file.py`, and `ship.py`**: already own these checks and hooks; fixing and consolidating them in place avoids adding parallel tools or config files.

Decision: modify existing Lockstep modules to fix all confirmed defects, unify "public" onto `__all__`, add data-shape and seam-scaffold support, and eliminate read-only shell context bloat.
