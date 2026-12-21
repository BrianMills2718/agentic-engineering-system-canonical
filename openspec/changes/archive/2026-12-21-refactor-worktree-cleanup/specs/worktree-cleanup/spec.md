# worktree-cleanup Delta

## REMOVED Requirements

### Requirement: Remove finished lanes and report the rest
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-sweep`.
**Migration**: Replaced by `worktree-sweep/remove-finished-lanes-and-report-the-rest`.

### Requirement: Fast-forward primary checkouts that are clean and idle
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-primary`.
**Migration**: Replaced by `worktree-primary/fast-forward-primary-checkouts-that-are-clean-and-idle`.

### Requirement: Keep lanes that a systemd user unit runs from
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-usage`.
**Migration**: Replaced by `worktree-usage/keep-lanes-that-a-systemd-user-unit-runs-from`.

### Requirement: Keep lanes git will not remove without force
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-sweep`.
**Migration**: Replaced by `worktree-sweep/keep-lanes-git-will-not-remove-without-force`.

### Requirement: Keep locked worktrees
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-sweep`.
**Migration**: Replaced by `worktree-sweep/keep-locked-worktrees`.

### Requirement: settings-come-from-config
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-settings`.
**Migration**: Replaced by `worktree-settings/settings-come-from-config`.

### Requirement: Archive then remove idle unmerged lanes
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-removal`.
**Migration**: Replaced by `worktree-removal/archive-then-remove-idle-unmerged-lanes`.

### Requirement: Count kept lanes per repository
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-sweep`.
**Migration**: Replaced by `worktree-sweep/count-kept-lanes-per-repository`.

### Requirement: Prune merged orphan local branches
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-gitlane`.
**Migration**: Replaced by `worktree-gitlane/prune-merged-orphan-local-branches`.

### Requirement: Switch and tune the add-on from the AES settings file
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-settings`.
**Migration**: Replaced by `worktree-settings/switch-and-tune-the-add-on-from-the-aes-settings-file`.

### Requirement: Rescue idle uncommitted work to a pushed branch
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-rescue`.
**Migration**: Replaced by `worktree-rescue/rescue-idle-uncommitted-work-to-a-pushed-branch`.

### Requirement: Hand rescued work to an agent for review
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-review`.
**Migration**: Replaced by `worktree-review/hand-rescued-work-to-an-agent-for-review`.

### Requirement: Sweep a repository reached through a symlink once
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-sweep`.
**Migration**: Replaced by `worktree-sweep/sweep-a-repository-reached-through-a-symlink-once`.

### Requirement: Remove leftovers the sweep can verify as safe
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-leftovers`.
**Migration**: Replaced by `worktree-leftovers/remove-leftovers-the-sweep-can-verify-as-safe`.

### Requirement: Count ignored files a repository declares regenerable as caches
**Reason**: Split out of the 15-requirement `worktree-cleanup` umbrella spec into 1-behavior capability `worktree-removal`.
**Migration**: Replaced by `worktree-removal/count-ignored-files-a-repository-declares-regenerable-as-caches`.
