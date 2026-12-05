# Tasks: Opus review fixes and seams v2

- [x] Stop read-only shell requirement handover in `src/lockstep/hook.py` (`_shell_spec_text` and layout-repo `_shell_planned_outcome`).
- [x] Fix `PCW_MODE` precedence, `fixed:` under explicit `warn`, `_parse_yaml` deep copy, `config.load` `YAMLError` -> exit 2, tolerant `check_setting`, and unified `layout` defaults.
- [x] Wire `seams` / `layout` / `prior-art` / `maintainability` into `init_repo._lefthook`, `template/Makefile`, `template/lockstep.yaml.jinja`, and AES `Makefile`, and record `ship` prior-art gate verdicts in `ship.py` + `parts.py`.
- [x] Upgrade `src/lockstep/checks/seams.py` (fail-closed syntax errors, `__all__ +=`/`.extend`, multi-hop re-exports, class methods & data-shape fields, seam-alias private attribute access, `lockstep seams scaffold`).
- [x] Unify public-symbol definition on `__all__` in `symbol_gate.py` / `unplanned_symbols.py` and harden `lockstep layout sync` (propose-only default, `--write`, atomic write, `width=4096`, `removeprefix("./")`, `SyntaxError` exit 2, refuse untyped, normalized comparison).
- [x] Update tests, archive OpenSpec change, run `make check`, `publish-checker`, and `ship`.
