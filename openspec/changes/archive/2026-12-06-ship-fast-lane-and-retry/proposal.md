# Ship fast lane for doc-only changes, merge retry, push dedup, and lane sweep PYTHONPATH

Plan size: small

## Why

Merging a 3-file markdown change in `code2-workspace` took ~7 minutes because:

1. Doc-only branches waited behind heavy multi-minute Python test suites in `ship`'s 3-slot queue and ran the full `make check` suite instead of the repository's `make fast` doc/rule checks.
2. When another pull request merged 1 second earlier, `gh pr merge` failed immediately with `"Base branch was modified"` instead of retrying cleanly.
3. `ship`'s `git push` re-ran `lefthook`'s `lockstep-fast` `pre-push` job right after `ship` had already checked `HEAD`.
4. `sweep_lanes` invoked `lane_sweep.py` directly without `src/` on `PYTHONPATH`, crashing every merge's post-merge cleanup with `ModuleNotFoundError: No module named 'lockstep'`.

## What Changes

- Add `src/lockstep/ship_fast.py` (stdlib-only) and wire it into `src/lockstep/ship.py`:
  - Route pure documentation-only branches (`.md` outside `tests/` and `template/`) in repositories whose `Makefile` declares a `fast:` target to `make fast` on a separate lightweight check-slot pool (`check-slots-fast`, `$SHIP_FAST_SLOTS` default `4`), unless a custom `--check` or `SHIP_DOC_FAST=0` is set.
  - Retry `gh pr merge` up to `$SHIP_MERGE_RETRIES` times (default `2`, delay `$SHIP_MERGE_RETRY_DELAY` default `2.0` s) when GitHub returns `"Base branch was modified"`, keeping `--match-head-commit` pinned to the checked commit.
  - Pass `LEFTHOOK_EXCLUDE=lockstep-fast` (preserving existing exclusions and never excluding `secrets-push`) on `ship`'s `git push` after the tree check passes.
  - Pass `src/` on `PYTHONPATH` when invoking `lane_sweep.py` in `sweep_lanes`.

## Prior art

- `src/lockstep/ship.py` already owns local check slots (`check_slot`), tree-check caching (`passed_checks.py`), `gh pr merge`, and `sweep_lanes`.
- `lefthook` natively supports `LEFTHOOK_EXCLUDE` to skip a named hook job without disabling other jobs (`secrets-push`).
- `git diff --name-only` and `Makefile` `fast:` targets are already standard across `code2` repositories.
- Decision: modify `src/lockstep/ship.py` via a small stdlib helper module (`src/lockstep/ship_fast.py`) rather than introducing an external queue daemon or custom merge service.
