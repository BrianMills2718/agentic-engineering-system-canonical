# Task Plan

## Verbatim request

"if you agree i would say 1-3" (PR 2: core surgical bugfixes, headroom cleanup, `worktree_cleanup` YAML plumbing ban, and faster default `verify` workers)

## Deliverables

- Read `ship.doc_check` from `origin`'s default branch via `load_default_branch_yaml(repo)` in `src/lockstep/ship_domain/ship_fast_lane.py` (removing working-tree regex read and reclaiming core headroom).
- Validate `ship.check_budget` unconditionally on cached passes (`ship_merge.py`, `ship_budget.py`, `ship_io.py`) and invalidate cached passes when the default branch tightens to `mode: block` without a recorded in-budget elapsed time.
- Harden `contract_lock.py` (compare normalized JS `expect(...)` lines, match `test.each`/`it.each`, require target file name in cross-file deletion approvals) and expand `privacy_gate.py` `_MSG_SECRET_RE` (`gh[pousr]_`, `glpat-`, `xox[baprs]-`, PEM private keys, JWTs).
- Harden `edit_guard.py` (always protect `docs/INDEX.md` even when gitignored; fail closed cleanly on malformed `lockstep.yaml` in `_spec_first_reason`), `init_repo.py` (`_merge_hooks` JSON shape validation), `git_io.py` (`default_branch` verified `origin/HEAD -> origin/main -> origin/master` probe), `template/.agents/hooks.json` (`wiki/index.md` fallback), and `verify.py` (default `PYTEST_XDIST_AUTO_NUM_WORKERS` up to 8 workers).
- Route `src/aes_addons/worktree_cleanup/worktree_settings.py` through `lockstep.plumbing.config_io.parse_yaml_mapping` and add `src/aes_addons/worktree_cleanup` to `lockstep.yaml` `maintainability.banned_imports`.
- Add unit + negative-control tests, confirm net core lines drop below `13,750`, pass `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Spec-bound compatibility shims (`verify.py`, `docs/links.json`, `pytest11`, `one_page_plans`) were intentionally preserved after falsification confirmed active tests/specs pin them.
- Reducing per-test subprocess setup overhead in `tests/ship/test_ship_merge.py` (22 of the 25 slowest tests) is deferred as a separate optional test-refactoring task.

## Failure modes & controls

- Core line ceiling (`13,750`) exceeded: controlled by reclaiming ~29 net core lines during cleanup and verifying via `lockstep check maintainability`.
- Cached `ship` pass bypassing tightened `mode: block` or malformed branch `check_budget`: controlled by `resolve_budget` + `cached_pass_valid` and negative-control test `test_cached_pass_validates_budget_and_rechecks_when_default_tightens_to_block`.

## Decision

- Source: Brian, 2026-12-30: "if you agree i would say 1-3" (recorded in `docs/decisions/DECISIONS.md`).
