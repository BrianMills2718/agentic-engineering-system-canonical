## 1. Move the sweep into the add-on

- [ ] 1.1 Move `lane_sweep.py` and `lane_usage.py` into `src/aes_addons/worktree_cleanup/`, split under 500 lines each
- [ ] 1.2 Move their tests to `tests/aes_addons/`, markers renamed to `worktree-cleanup/...`
- [ ] 1.3 Console script `aes-worktree-cleanup` and launcher `scripts/aes_worktree_cleanup.py`

## 2. Settings

- [ ] 2.1 Read `addons.worktree-cleanup` from the file named by `settings:` in the AES machine config; defaults when absent; exit 2 on bad values
- [ ] 2.2 `on: false` exits 0 doing nothing; flags and `LANE_SWEEP_*` override the file

## 3. New behavior

- [ ] 3.1 Rescue idle uncommitted lanes to pushed, read-back `rescue/` branches; put back on refusal; retry only after change
- [ ] 3.2 Review issue comment after a run that rescued or first refused
- [ ] 3.3 `mutants` cache; symlinked repositories deduplicated by git common folder

## 4. Core

- [ ] 4.1 `ship` resolves `aes-worktree-cleanup`
- [ ] 4.2 `maintainability.addons` budgets in `ship_sprawl` and `lockstep check maintainability`; set in AES `lockstep.yaml`

## 5. Records

- [ ] 5.1 Layout rows, generated files, capability list; archive the change
