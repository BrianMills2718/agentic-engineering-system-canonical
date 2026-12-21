# lockstep-guard Delta Specification

## REMOVED Requirements

### Requirement: Shell commands are judged by the paths they write
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `shell-targets`.
**Migration**: See `openspec/specs/shell-targets/spec.md`.

### Requirement: A refusal lists the files the plan allows
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: Handing over text never approves an edit
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: The edit hook names the home of a misplaced document
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: Derived projection targets are read-only at edit time
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: Init installs Lockstep in a repository without overwriting
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `init-repo`.
**Migration**: See `openspec/specs/init-repo/spec.md`.

### Requirement: Installed files name no machine and read their settings from lockstep.yaml
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `init-repo`.
**Migration**: See `openspec/specs/init-repo/spec.md`.

### Requirement: The edit guard logs outside the checkout
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: Init upgrades its own old hook command only where lockstep.yaml sets the guard
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `init-repo`.
**Migration**: See `openspec/specs/init-repo/spec.md`.

### Requirement: A repository made with the defaults works for anyone
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A workspace repository keeps the shared hooks
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Make a repository from this repository
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A copy runs its commit checks after a move and in every worktree
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A copy hands an editing agent the requirement text
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A fresh copy ships its planned file layout
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Updating an older copy adds no layout plan
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A fresh copy generates and checks its wiki
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A fresh copy starts each session with the wiki index
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: A fresh copy declares where each kind of document lives
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `session-start`.
**Migration**: See `openspec/specs/session-start/spec.md`.

### Requirement: Fresh and initialized repositories start with a default max_prod_lines budget
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `init-repo`.
**Migration**: See `openspec/specs/init-repo/spec.md`.

### Requirement: SessionStart includes red criteria rows and fresh copies start with criteria-list.json
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `session-start`.
**Migration**: See `openspec/specs/session-start/spec.md`.

### Requirement: Commit hooks stay fast without running lockstep-fast or make fast
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Fresh copies ship a portable living DECISIONS.md with a Ruled Out table
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Fresh copies ship the piloted off-the-shelf verification stack
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `starter-template`.
**Migration**: See `openspec/specs/starter-template/spec.md`.

### Requirement: Hook lifecycle telemetry records client, latency, refresh, session-start, and aggregates cross-repo summaries
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `hook-telemetry`.
**Migration**: See `openspec/specs/hook-telemetry/spec.md`.

### Requirement: Fresh template AGENTS.md seeds Core Model and auto-synced OpenSpec index
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `init-repo`.
**Migration**: See `openspec/specs/init-repo/spec.md`.

### Requirement: Only lockstep.yaml sets whether an unplanned file is refused or warned about
**Reason**: Split from mega-spec `lockstep-guard` into 1-behavior spec `edit-guard`.
**Migration**: See `openspec/specs/edit-guard/spec.md`.
