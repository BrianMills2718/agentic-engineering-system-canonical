# Active Process & Systemd Usage Detection

## Purpose

Detects running processes or background services still using a worktree so active workspaces are never deleted.

## Requirements

### Requirement: Keep lanes that a systemd user unit runs from

`aes-worktree-cleanup` SHALL keep a lane, and report it with the unit's name, when any systemd user unit
names a path inside it in a unit file or a drop-in (`<unit>.service.d/*.conf`), on any line (for example
`WorkingDirectory`, `ExecStart` or `Environment`), whether or not a process is running from it. It SHALL read
every folder systemd loads user units from: `~/.config/systemd/user`, the transient folder
`$XDG_RUNTIME_DIR/systemd/transient` (`/run/user/<uid>` when the variable is unset), the runtime
`$XDG_RUNTIME_DIR/systemd/user`, `~/.local/share/systemd/user` and `/etc/systemd/user`. A timer's job is no
process until the timer fires, and `systemd-run --user --on-calendar` writes its unit only to the transient
folder, so reading `~/.config/systemd/user` alone lets the sweep remove a lane that a scheduled run will start
from.

Source: inferred by agent from BrianMills2718/code2-workspace#76 (the issue Brian's session filed on 2026-10-30, with its stated rule: treat as in use "any lane path appearing in a loaded user unit or pending timer's WorkingDirectory, ExecStart or Environment"); the folder list is the user-unit search path of `systemd.unit(5)`.

#### Scenario: A lane a pending transient timer runs from is kept

- **GIVEN** a finished worktree named in the `WorkingDirectory`, `Environment` and `ExecStart` of a service that `systemd-run --user --on-calendar` wrote to the transient folder, and no running process using it
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its branch stay and the lane is reported with the unit's name (code2-workspace#76)

#### Scenario: A lane named only in a unit's drop-in is kept

- **GIVEN** a finished worktree named only in `<unit>.service.d/*.conf`, not in the unit's own file
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its branch stay and the lane is reported with the unit's name

#### Scenario: A unit that names another folder does not keep a lane

- **GIVEN** a finished worktree and a unit that names only a sibling folder whose name starts with the lane's name, and the lane's parent folder
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder and the local branch are gone

### Requirement: Fail closed when active process inspection is unavailable

On non-Windows POSIX platforms where `/proc` process inspection is unavailable (and `rename()` would otherwise succeed under a live working directory), `busy()` SHALL NOT return `None`; it SHALL return a non-empty platform reason so callers keep the lane rather than risking an active workspace. On Windows (`win32`), where NTFS mandatory directory and file-handle locks block `git worktree move` and `remove` on active lanes, `busy()` returns `None` so finished merged lanes remain sweepable after `ship`.

Source: Brian, 2026-12-26: "yeah, and make sure you have docuemtned our deicsions which i assuemd would be the first part" (PR 1 surgical bug fix from the 2026-12-26 refactor audit).

#### Scenario: POSIX without /proc keeps the lane

- **GIVEN** a non-Windows POSIX platform where `/proc` is unavailable
- **WHEN** `worktree_usage.busy(path, set())` is called
- **THEN** it returns a non-empty reason naming the unavailable `/proc` probe instead of `None`
