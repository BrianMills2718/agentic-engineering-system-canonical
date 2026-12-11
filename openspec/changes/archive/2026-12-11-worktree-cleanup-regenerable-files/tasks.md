## 1. Settings and matching

- [x] 1.1 Read `addons.worktree-cleanup.regenerable` from `lockstep.yaml` on the remote default branch; anything unreadable counts nothing
- [x] 1.2 Count matching ignored paths (and files inside collapsed ignored folders) as caches in `ignored_entries`
- [x] 1.3 Accept `addons:` in `lockstep.yaml` and report a mistyped `regenerable`

## 2. Declarations

- [x] 2.1 Declare this repository's four regenerated files in `lockstep.yaml`
- [x] 2.2 Declare the three `lockstep check project` outputs in `template/lockstep.yaml.jinja`

## 3. Specs and tests

- [x] 3.1 Spec delta under `worktree-cleanup`; regenerate synced text (`lockstep check project`)
- [x] 3.2 Tests: a lane holding only declared files is removed; an undeclared ignored file still keeps it; a declaration only on the lane's branch does not count
