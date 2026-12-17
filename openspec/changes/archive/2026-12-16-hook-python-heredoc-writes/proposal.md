## Why

The edit hook refuses a shell command by the files it writes. For code in the command (a `python -c`, a heredoc
script) that calls anything that writes, it counts every path the code names as written. Agents edit
`lockstep.yaml`, OpenSpec text and tests with short `python3 - <<'EOF'` scripts whose text names other files, so
the hook refused writes that never happened. Of the 46 shell commands the hook refused in this repository on
2026-12-09 to 2026-12-11 (full commands recovered from the session transcripts by tool call id), reading each
script shows at least 12 refused for a file the command never writes. Eleven were Python scripts that edit
`lockstep.yaml`, `docs/model/trace.yaml`, an OpenSpec proposal or a test file and were refused as writes of
files their text names (`src/lockstep/ship.py\n`, a results page with a trailing `]`, a generated page). One
(`S=/tmp/...; cd $S/do && ...`) was refused because `cd $S/do` was followed as a folder literally named `$S`
inside the repository. With this change 5 of the 12 pass and every refusal for a real write of a planned file
stays; the other 7 ran more commands in the same call (`make check`, `git rm`, `H=$(...)`, a `grep` with a backslash), so they keep the
every-path rule.

Issue #1120 stopped an earlier fix after four reviews, each finding commands that really write a governed file
and passed the narrowed rule: shell text the parser read differently from bash, a stand-in `python3` or module
from the working folder, and Python output run by a later command. This change narrows only one command shape
and checks the folder Python starts in, the two blockers the issue names.

Source: Brian, 2026-12-16, "Fix the hook misreads" (after the repository investigation listed these misreads).

## Verbatim request

> Fix the hook misreads

## What Changes

- New `src/lockstep/python_heredoc.py`: for a command made only of `cd <absolute or ~ path>` steps (each followed
  by `&&` or `;`), then `python3 - <<'NAME'`, its script, the end line `NAME`, and after it only lines of
  `cat`, `head`, `tail`, `wc`, `ls`, `grep` or a plain `git status`/`diff`/`log`/`show`, the hook counts only the files the
  script's writing calls target, read with Python's `ast`. It returns nothing (the caller keeps the every-path
  rule) when a `cd` folder does not exist, the folder Python starts in holds a file or package named like a
  standard-library module, `PATH` has a relative entry or `BASH_ENV` is set, the script has a coding
  declaration, does not parse, imports a module off the list, uses `exec`/`eval`/`getattr`/a dunder attribute,
  passes a writer around as a value, writes to an unknown file object, or writes a target the hook cannot work
  out from literals, names bound only to such values, loops over literal lists, `Path(...)`, `/`, `+` and
  `os.path.join`.
- `shell_targets.written_paths` uses it first and falls back to the every-path rule.
- A `cd $VAR` expands variables the command itself set; a `cd` to a folder that still holds `$` leaves the folder
  unchanged instead of following a folder literally named `$VAR`.

## Shortcuts / Left Out

- `python3 -c` and heredocs on other interpreters keep the every-path rule (no logged misread used them).
- Commands with anything but literal `cd` steps before the script (`H=$(git rev-parse HEAD) && python3 - "$H"`)
  keep the every-path rule.
- The fallback rule's own gaps (`import os as o; o.remove(...)`, `from shutil import copy`, `subprocess.run`
  writes nothing by its regex) stay as they were; this change never makes the fallback looser.
- Writing a planned file from a shell script is still refused (`shell_write`); only files the script does not
  write stop counting.

## Impact

- `src/lockstep/python_heredoc.py` (new), `src/lockstep/shell_targets.py`, `lockstep.yaml` layout row,
  tests in `tests/lockstep/test_lockstep_shell_targets.py`.
- Spec delta: `lockstep-guard` requirement "Shell commands are judged by the paths they write" (narrowed
  exception, `cd $VAR`, three scenarios).

## Prior art

Decision: adapt (the stopped branch `fix/hook-heredoc-paths-v3`'s approach of reading the script with `ast`,
narrowed to one command shape plus the working-folder checks issue #1120 asked for). See `prior-art.json`.
