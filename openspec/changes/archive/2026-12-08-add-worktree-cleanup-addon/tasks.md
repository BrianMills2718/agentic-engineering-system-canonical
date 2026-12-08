## 1. Move the sweep into the add-on

- [x] 1.1 Move `lane_sweep.py` and `lane_usage.py` into `src/aes_addons/worktree_cleanup/`, split under 500 lines each
- [x] 1.2 Move their tests to `tests/aes_addons/`, markers renamed to `worktree-cleanup/...`
- [x] 1.3 Console script `aes-worktree-cleanup` and launcher `src/aes_addons/worktree_cleanup/__main__.py`

## 2. Settings

- [x] 2.1 Read `addons.worktree-cleanup` from the file named by `settings:` in the AES machine config; defaults when absent; exit 2 on bad values
- [x] 2.2 `on: false` exits 0 doing nothing; flags and `LANE_SWEEP_*` override the file

## 3. New behavior

- [x] 3.1 Rescue idle uncommitted lanes to pushed, read-back `rescue/` branches; scan with gitleaks; put back on refusal; one run lock
- [x] 3.2 Review issue comment after a run that rescued anything (public-repo lanes listed)
- [x] 3.3 `mutants` cache; symlinked repositories deduplicated by git common folder

## 4. Core

- [x] 4.1 `ship` resolves `aes-worktree-cleanup`
- [x] 4.2 `maintainability.addons` budgets in `ship_sprawl` and `lockstep check maintainability`; set in AES `lockstep.yaml`

## 5. Records

- [x] 5.1 Layout rows, generated files, capability list; archive the change
