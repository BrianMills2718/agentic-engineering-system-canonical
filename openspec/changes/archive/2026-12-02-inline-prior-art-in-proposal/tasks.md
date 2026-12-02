# Tasks

- [x] Add test in `tests/lockstep/test_lockstep_prior_art.py` covering inline `## Prior art` in `proposal.md` (passing when decided, failing when missing/empty/undecided).
- [x] Update `src/lockstep/prior_art.py` to accept inline `## Prior art` in `proposal.md` while keeping `prior-art.json` backwards-compatible.
- [x] Update `scripts/game_benchmark/run_build.sh` to disable user-level plugins on both arms via `--settings`.
- [x] Run full `make check`, `publish-checker`, and merge via `ship`.
