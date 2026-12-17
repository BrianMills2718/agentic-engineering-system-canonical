## MODIFIED Requirements

### Requirement: Shell commands are judged by the paths they write

The edit hook SHALL find the files a shell command writes the way code2check's guard does: redirect and tee
targets read as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination of a
copy (`cp`, `install`, `rsync`), and the paths named by code in the command (a `python -c`, a heredoc script)
only when that code calls something that writes; a `cd` in the command SHALL be followed, with a `$VAR` the
command itself set expanded, and a `cd` to a folder that still holds a `$` SHALL leave the folder unchanged. As
the one exception, a command made only of `cd <absolute or ~ path>` steps, then `python3 - <<'NAME'`, its script,
the end line `NAME`, and after it only lines of `cat`, `head`, `tail`, `wc`, `ls`, `grep` or a plain `git status`,
`diff`, `log` or `show` (no `#`, `$`, backquote, redirect or backslash), SHALL count only the files the script's writing calls
target, when the hook can vouch for all of it: every `cd` folder exists; the folder Python starts in holds no file
or package named like a standard-library module; `PATH` has no relative entry and `BASH_ENV` is unset; the script
has no coding declaration, parses, imports only modules on the hook's list and uses only their listed attributes, runs no other code or program, passes
no writer around as a value, and every write target is worked out from string literals, names bound only to such
values, loops over literal lists, `Path(...)`, `/`, `+` and `os.path.join`. Anything else SHALL keep the
every-path rule. In block mode it SHALL refuse a command that writes a file under a governed folder that the plan
does not declare, and it SHALL NOT refuse a command that only reads a planned file.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md, slice 3: "Port code2check's shell-target parsing. Done when lifelike replays the four cases from lockstep#111"); edit-time prose handover retired (`2B`, 2026-12-06). The Python exception and the `cd $VAR` rule: Brian, 2026-12-16, "Fix the hook misreads"; the exact shape and its checks are inferred by agent from issue #1120's four reviews (bash parsing differences, a stand-in `python3` or module in the working folder, Python output run by a later command).

#### Scenario: A heredoc creating an unplanned file is refused

- **GIVEN** a governed root whose plan does not declare `newfile.py` and `guard: {mode: block}` in `lockstep.yaml`
- **WHEN** a shell command is `cat > <governed>/newfile.py <<'EOF' ... EOF`
- **THEN** the hook denies it

#### Scenario: An echo redirect creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `echo 'x = 1' > <governed>/newfile.py`
- **THEN** the hook denies it

#### Scenario: A python one-liner creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `python -c "open('<governed>/newfile.py','w').write('x')"`
- **THEN** the hook denies it

#### Scenario: Copying a planned file out is allowed

- **GIVEN** the same project, with a planned file `<governed>/rule.py`
- **WHEN** a shell command is `cp <governed>/rule.py /tmp/x`
- **THEN** the hook allows it cleanly without injecting plan text at edit time

#### Scenario: A Python script that edits one file and names others counts only the file it writes

- **GIVEN** the same project
- **WHEN** a shell command is `python3 - <<'EOF'` with a script that rewrites `lockstep.yaml` through `open(p, 'w')`
  and whose text names `<governed>/newfile.py` and `<governed>/rule.py`, followed by `git diff --stat`
- **THEN** the hook counts only `lockstep.yaml` as written and does not deny it, and the same shape writing
  `<governed>/rule.py` is still denied

#### Scenario: Python code the hook cannot vouch for keeps the every-path rule

- **GIVEN** the same project
- **WHEN** a Python heredoc that writes `log.txt` also names `<governed>/newfile.py` and runs another program,
  passes `open` or `os.remove` around as a value, writes to a target read from the environment, starts with a
  coding declaration, is piped into a shell, is followed by a line that writes, or runs where a local
  `textwrap.py` or a relative `PATH` entry could stand in for what it uses
- **THEN** the hook counts every path the code names, and denies it

#### Scenario: A cd to a folder the command names in a variable is followed

- **GIVEN** any folder
- **WHEN** a shell command is `S=/elsewhere; cd $S/do && echo x > src/new.py`, or `cd $UNSET && echo x > src/new.py`
- **THEN** the written file is `/elsewhere/do/src/new.py` for the first, and `src/new.py` in the starting folder
  for the second
