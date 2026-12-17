## 1. Tests

- [x] 1.1 Test first: a script that edits `lockstep.yaml` and names other files counts only `lockstep.yaml`; a script that writes a planned file is still refused
- [x] 1.2 Test first: code or command shapes the hook cannot vouch for keep the every-path rule (other programs, writers used as values, unknown targets, coding declarations, local module stand-ins, relative `PATH`, output piped to a shell, bash-different heredocs)
- [x] 1.3 Test first: `cd $S/...` with `S` set in the command is followed; an unknown `cd $X` keeps the folder

## 2. Code

- [x] 2.1 `src/lockstep/python_heredoc.py` and its `lockstep.yaml` layout row
- [x] 2.2 `shell_targets.written_paths` tries it first; `cd` expands variables the command set
- [x] 2.3 Replay the 46 refused commands of 2026-12-09 to 2026-12-11 and the 33 bypass commands from issue #1120's reviews (0 regressions)

## 3. Specs

- [x] 3.1 Spec delta under `lockstep-guard`; archive; regenerate synced requirement text (`lockstep check project`)
