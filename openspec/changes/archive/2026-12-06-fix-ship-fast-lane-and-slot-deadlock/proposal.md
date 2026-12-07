# Change: Fix ship slot deadlock, broaden doc-only fast lane, exclude lockstep-full on push, cap Makefile xdist workers, and skip docs-only template pre-commit

Plan size: small

## Why

Concurrent `ship` runs across repositories exhibited five process-machinery bottlenecks:

1. `_run_tree_check` acquired a global `check_slot` before calling `wait_for_memory`, so processes sleeping under memory pressure held check slots for 13+ minutes and starved other repositories.
2. `resolve_doc_fast_check` only matched `.md` files and fell back to the slow lane whenever a repository lacked a `Makefile` `fast:` target or touched retired `openspec/changes/archive/`, `raw/sources/`, `notes/`, `.txt`, or `.rst` files.
3. `push_env()` excluded `lockstep-fast` but not `lockstep-full`, causing repos with a `pre-push` `lockstep-full` hook to run `make check` twice on every `ship`.
4. `Makefile` invoked `pytest -n auto` directly, spawning unbounded workers whenever `make check` ran outside `ship`.
5. `template/lefthook.yml.jinja` ran `lockstep check project` and `make fast` even on pure docs-only commits.

## What Changes

- Wait for memory admission in `lockstep.ship._run_tree_check` before acquiring `check_slot`, and disable host memory-pressure gating in `tests/test_ship.py` `make_repo()`.
- Broaden `lockstep.ship_fast._is_doc_only_path` to include `openspec/changes/archive/`, `raw/sources/`, `notes/`, and `.md`/`.txt`/`.rst` outside `tests/`, `template/`, and `openspec/`, and route doc-only branches onto `check-slots-fast` even when `Makefile` has no `fast:` target.
- Exclude both `lockstep-fast` and `lockstep-full` in `lockstep.ship_fast.push_env()` while preserving existing exclusions and `secrets-push`.
- Cap `pytest` xdist workers in `Makefile` via `-n $${PYTEST_XDIST_AUTO_NUM_WORKERS:-2}`.
- Update `template/lefthook.yml.jinja` `pre-commit` `lockstep-fast` to exit 0 immediately on pure docs-only staged commits.

## Prior art

Decision: modify

- Modifies existing stdlib helpers in `src/lockstep/ship.py`, `src/lockstep/ship_fast.py`, `Makefile`, and `template/lefthook.yml.jinja` rather than introducing new tools or wrapper scripts.
- Reuses `pytest-xdist`'s built-in `PYTEST_XDIST_AUTO_NUM_WORKERS`, Lefthook's `LEFTHOOK_EXCLUDE`, and the existing `check-slots-fast` pool.
