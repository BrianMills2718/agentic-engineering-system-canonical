# Task Plan

## Verbatim request

"do the optional suff first hen i will reivew" (speed up `tests/ship/test_ship_merge.py` & `tests/ship/test_intent_gate.py` plus eliminate redundant `git` subprocesses in `git_io.default_branch` and `privacy_gate.refusal`)

## Deliverables

- Add a fast loose-ref filesystem lookup in `src/lockstep/plumbing/git_io.py:default_branch` (falling back to `git symbolic-ref`/`rev-parse` for packed refs) to eliminate ~24 redundant `git` subprocess spawns per `ship` run.
- Avoid computing `_key(repo, c)` twice per commit (or at all when no prior privacy receipts exist) in `src/lockstep/ship_domain/privacy_gate.py:refusal`.
- Cache per-worker throwaway template git repos (`shutil.copytree`) in `tests/ship/test_ship_merge.py` and `tests/ship/test_intent_gate.py` and run real `worktree_cleanup` only on the 5 lane-sweep tests (`sweep_repo` fixture), cutting slowest `test_ship_merge.py` test durations by ~2.6x while keeping 100% real `ship` and `gh` execution.
- Cap interactive `verify.py` default workers at `6` (`min(6, max(2, cpu_count // 2))`) to avoid Windows xdist memory spikes under concurrent sessions.
- Keep core production lines `<= 13,750`, pass full `verify`, `gitleaks`, independent `publish-checker`, and merge via `ship`.

## Shortcuts / Left Out

- Kept real fake-`gh` subprocesses and real `git push` in `test_ship_merge.py` and `test_intent_gate.py` so end-to-end merge tests stay authentic without mocking `ship`.

## Failure modes & controls

- Stale cached git refs across tests or in-process commits: controlled by reading live `.git/refs/remotes/` loose files directly (never caching ref contents in memory) and falling back to `git` when packed.
- Windows `.git/config` remote URL mismatch on copied templates: controlled by escaping backslashes cleanly and verified by `test_privacy_override` and all 134 tests in `test_ship_merge.py` + `test_intent_gate.py`.

## Decision

- Source: Brian, 2026-12-30: "do the optional suff first hen i will reivew".
- Agent call: confidence=high, reversible=true, reason="Optimize ship loose-ref lookup, privacy_gate key hashing, and ship test template caching with zero behavior or API change."
