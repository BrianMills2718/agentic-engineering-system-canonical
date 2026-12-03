# Tasks

- [x] Write OpenSpec proposal and spec delta (`ship-owner-gh-and-safe-cwd`).
- [x] Add `gh_for_repo` in `src/lockstep/privacy_gate.py` and wire into `src/lockstep/ship.py` and `src/lockstep/privacy_gate.py`.
- [x] Update `sweep_lanes` and `--sweep-current` in `src/lockstep/ship.py` to protect live caller `cwd`.
- [x] Fold `workspace-into-aes-split.md` folder table into `docs/architecture/ECOSYSTEM.md`, fix `open-questions.json:818,825`, and clean stale script/docstring refs.
- [x] Add unit tests in `tests/test_ship.py`, archive OpenSpec change, run `make check`, `publish-checker`, and `ship`.
