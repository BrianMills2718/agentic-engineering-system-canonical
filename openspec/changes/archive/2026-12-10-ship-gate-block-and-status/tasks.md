## 1. Check choice

- [x] 1.1 Tests first for the block default, the no-check refusal and the bootstrap path
- [x] 1.2 Pure `decide()` in `ship_check_choice.py`, shared by `choose_check` and the replay
- [x] 1.3 `scripts/replay_check_choice.py`; run it on `~/code2/.ship-logs/planning-verdicts/` and check each refusal

## 2. Commit status and ruleset

- [x] 2.1 Tests first for the status post order, a failed post and `ship.post_status: false`
- [x] 2.2 `ship_status.post_status` called in `_merge` between push and merge
- [x] 2.3 `ship-ruleset` with `--dry-run` and `--remove`; tests for create, update and dry run
- [ ] 2.4 After merge: see one real `ship` run post the status, then apply the ruleset to this repository only
