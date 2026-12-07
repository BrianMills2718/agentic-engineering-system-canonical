## REMOVED Requirements

### Requirement: A session's writes are listed with what was read first

**Reason**: Zero external callers invoke `lockstep reads`; retired in 6A (Brian, 2026-12-06) to reclaim production line headroom under `15,000`.
**Migration**: Git history preserves `src/lockstep/read_before_write.py`.

### Requirement: Claude and Codex session files are both read

**Reason**: Retired alongside `lockstep reads` (`src/lockstep/read_before_write.py`) in 6A (Brian, 2026-12-06).
**Migration**: Git history preserves `src/lockstep/read_before_write.py`.

### Requirement: A session replay shows each hand-over and read mark

**Reason**: Zero external callers invoke `lockstep replay`; retired in 6A (Brian, 2026-12-06) to reclaim production line headroom under `15,000`.
**Migration**: Git history preserves `src/lockstep/replay.py` and `src/lockstep/replay.html`.

### Requirement: The replay has a plan, code and wiki view

**Reason**: Retired alongside `lockstep replay` in 6A (Brian, 2026-12-06).
**Migration**: Git history preserves `src/lockstep/replay.py` and `src/lockstep/replay.html`.

### Requirement: The replay marks writes to the plan

**Reason**: Retired alongside `lockstep replay` in 6A (Brian, 2026-12-06).
**Migration**: Git history preserves `src/lockstep/replay.py` and `src/lockstep/replay.html`.

### Requirement: The replay shows each write's plan standing, requirement progress and the wiki read

**Reason**: Retired alongside `lockstep replay` in 6A (Brian, 2026-12-06).
**Migration**: Git history preserves `src/lockstep/replay.py` and `src/lockstep/replay.html`.

### Requirement: A command's file changes are recorded for replay

**Reason**: Zero external callers invoke `lockstep record`; retired alongside `lockstep replay` in 6A (Brian, 2026-12-06).
**Migration**: Git history preserves `src/lockstep/record.py`.

### Requirement: Init writes the Company Planning plugin keys when planning.skills is on

**Reason**: Zero repositories enable `planning.skills`; retired alongside `src/lockstep/checks/plugin_settings.py` in 6A (Brian, 2026-12-06).
**Migration**: Configure Claude/Codex plugin marketplaces directly in `.claude/settings.json` if needed.
