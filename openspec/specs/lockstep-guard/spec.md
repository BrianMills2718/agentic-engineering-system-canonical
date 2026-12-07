# lockstep-guard Specification

## Purpose

Edit-time PreToolUse guard, repository initialization, and Copier starter template.

## Requirements

### Requirement: Shell commands are judged by the paths they write

The edit hook SHALL find the files a shell command writes the way code2check's guard does: redirect and tee
targets read as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination of a
copy (`cp`, `install`, `rsync`), and the paths named by code in the command (a `python -c`, a heredoc script)
only when that code calls something that writes; a `cd` in the command SHALL be followed. In block mode it
SHALL refuse a command that writes a file under a governed folder that the plan does not declare, and it
SHALL NOT refuse a command that only reads a planned file.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md, slice 3: "Port code2check's shell-target parsing. Done when lifelike replays the four cases from lockstep#111").

#### Scenario: A heredoc creating an unplanned file is refused

- **GIVEN** a governed root whose plan does not declare `newfile.py` and PCW_MODE=block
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
- **THEN** the hook allows it and hands over the plan text

### Requirement: A refusal lists the files the plan allows

When the edit hook refuses (or warns about) a write to a file the plan does not name, its message SHALL also list the files the plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's folder first, at most 15, then "and N more".

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json; legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: A refusal lists the files the plan allows

- **GIVEN** a plan that names `src/greeter/__init__.py` and PCW_MODE=block
- **WHEN** an agent writes `src/greeter/extra.py`, by an edit or by a shell command
- **THEN** the refusal message lists `src/greeter/__init__.py` under "The plan does allow these files" and no more than 15 paths, with "and N more" for the rest

### Requirement: Handing over text never approves an edit

When the edit hook lets a call through with only context (requirement text, a plan, a warning), its answer to Claude Code and to Codex SHALL carry that context without a `permissionDecision`, so the agent's own permission settings still decide whether the edit runs; a refusal SHALL keep `permissionDecision: deny` and its reason.

Source: inferred by agent: Claude Code treats a PreToolUse `allow` as approving the call without the user's prompt (probe 2026-11-23: a context-only answer with no decision still reaches the model); the template now installs the hook in every copy (plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/linked-chain-core-2026-11-23.md).

#### Scenario: A context-only answer carries no decision

- **GIVEN** an edit the hook lets through with requirement text
- **WHEN** the hook answers for Claude Code
- **THEN** the answer has `additionalContext` and no `permissionDecision`

### Requirement: Agents get requirement text from the shell too

In a repository with OpenSpec specs, the edit hook SHALL answer a shell command that writes a file whose docstrings carry `Implements:` lines with those requirements' text, without a `permissionDecision`, and SHALL log the call as `openspec_text` with the requirement IDs; read-only shell commands (`cat`, `sed -n`, `grep`) and commands writing no implementing or decision-governed file SHALL get no requirement-text handover so read-only sessions do not bloat context.

Source: Brian, 2026-12-04: "i approve all of these" (stopping read-only shell commands from inflating agent context from 154k to 513k tokens).

#### Scenario: A shell command on an implementing file gets its requirement text

- **GIVEN** a file whose docstring says `Implements: ship/<requirement>`
- **WHEN** the agent writes it with a heredoc (`cat >`), edits it with `sed -i`, or redirects output into it, versus reading it with `cat`, `sed -n`, or `grep`
- **THEN** the write commands receive that requirement's text and no decision, while the read-only commands receive no requirement text

### Requirement: Agents get the decisions that govern a file

In a repository with OpenSpec specs and a `docs/decisions/` folder, the edit hook SHALL hand an agent that edits a file, or names it in a shell command, each decision record whose `Governs:` line names that file, a folder above it (a target ending in `/` or naming an existing folder), or a requirement or capability the file implements, after any requirement text and without a `permissionDecision`. It SHALL read the record's existing lines only: `Governs:` (or `- Governs:`, comma separated, anchors ignored for paths), `status:` front matter or a `Status:` line, and `superseded_by:` or the text after "superseded by". Each decision SHALL be given as its ID, title, status, file and decision paragraph cut at 600 characters, at most three in full (own path first, then requirement or capability, then folder) and the rest by ID; a superseded decision SHALL be flagged with its successor. The hook SHALL log the decision IDs as `decisions` on the `openspec_text` record. No check SHALL fail on a `Governs:` target that names nothing.

Source: Brian, 2026-11-23: "i approve" (decision -> requirement or code links that the hook hands over, read from lines that already exist); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: An edit to a governed file gets its decisions

- **GIVEN** a file implementing a requirement, a superseded decision governing its path, an accepted decision governing the requirement's capability, and a decision governing its folder
- **WHEN** the agent edits it, edits another file in the folder, or rewrites that file with `sed -i`
- **THEN** the hook's answer gives the requirement text, then the three decisions in that order with the superseded one flagged, the log record names them under `decisions`, and a file nothing governs and nothing implements gets no answer

### Requirement: An unplanned file is refused where the plan marks it fixed and warned about elsewhere

The edit hook SHALL refuse a write to a file under a governed folder that no `layout:` row names when the
guard mode is `block`, or when it is `warn` and the file matches a `fixed:` glob. In other `warn` cases it
SHALL allow the write with warning context and log `would_block`. In `off` it SHALL skip edit and shell
guard checks, including fixed-file checks. The guard mode SHALL come from nonblank `PCW_MODE`, then
`guard.mode` in `lockstep.yaml`, then `warn`. Each accepts `block`, `warn` or `off`; bare YAML `true`
means block and `false` means off. The hook SHALL use block on invalid input and name invalid
`PCW_MODE`. The side-file check SHALL name an invalid `guard.mode`. In a fresh template copy (where `layout:` is opt-in and absent by default), the edit hook SHALL refuse direct writes to `generated/` and allow normal `.py` files without blocking mid-turn.

Source: Brian, 2026-11-07, decision D7; narrow layout-free template default approved by Brian, 2026-12-02 (`/grill-me` and `/goal`).

#### Scenario: A governed file outside every fixed glob is warned about

- **GIVEN** a governed folder with no `fixed:` glob over it, no `guard.mode` and no `PCW_MODE` set
- **WHEN** an agent writes a file there that no layout row names
- **THEN** the write goes through with the refusal text as a warning and the hook log records `would_block`

#### Scenario: A file under a fixed glob is refused

- **GIVEN** a file matching a `fixed:` glob
- **WHEN** an agent writes it without a plan entry
- **THEN** the edit hook refuses the write

#### Scenario: A fresh template copy refuses an unplanned source file

- **GIVEN** a fresh copy of the template (no `layout:` section by default)
- **WHEN** an agent writes `generated/wiki/core.md` and separately writes `src/demo/extra.py`
- **THEN** the edit hook refuses `generated/wiki/core.md` and allows `src/demo/extra.py` without blocking

#### Scenario: guard.mode block refuses an unplanned governed file

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}`, no `fixed:` glob and no `PCW_MODE` set
- **WHEN** an agent writes a governed file no layout row names
- **THEN** the edit hook refuses it, and with `guard: {mode: warn}` instead the write goes through with the warning

#### Scenario: PCW_MODE overrides guard.mode

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}`
- **WHEN** `PCW_MODE=warn` is set and an agent writes an unplanned governed file
- **THEN** the write goes through with the warning, and with `guard: {mode: warn}` and `PCW_MODE=block` it is refused

#### Scenario: An unknown guard mode refuses and is reported

- **GIVEN** `lockstep.yaml` with `guard: {mode: strict}`
- **WHEN** an agent writes an unplanned governed file, and `python -m lockstep.unplanned_files` runs
- **THEN** the edit hook refuses the write and the check names `guard.mode` and the value `strict`

#### Scenario: Off skips a fixed-file edit and shell write

- **GIVEN** a governed file covered by a fixed glob and no layout row for it
- **WHEN** the agent tries an edit and a shell write with `guard.mode: off`
- **THEN** the guard returns no decision, context or log for either call

#### Scenario: Invalid environment mode fails closed

- **GIVEN** a governed unplanned file with `guard.mode: warn`
- **WHEN** `PCW_MODE=strict` overrides the file setting
- **THEN** the guard refuses the edit and names the invalid environment setting

### Requirement: A session's writes are listed with what was read first

`lockstep reads TRANSCRIPT` SHALL list, in session order, each write to a file inside the repository (`--repo`,
default the current folder) with three marks: whether the session read that file before the write; whether it
read the file's requirement context before the write, meaning the `generated/wiki/<capability>.md` page or the
`openspec/specs/<capability>/spec.md` of a capability named by the file's `Implements:` lines; and whether the
edit hook's requirement text named that file on that write. A write that created the file SHALL be marked `new`:
the Write tool's result says so, a Codex file change says `add`, and for a shell write git had not recorded the
file on any branch before the second the call was made (outside a git repository a shell write is taken as an
overwrite, and an existing file git never saw is taken as new). A file the session wrote whole (the Write tool, or
a shell write that created it) counts as read for its later writes. A call that failed before it ran (a refused
edit, a hook denial) SHALL count as neither a read nor a write; a delete SHALL not count, and a move SHALL count
only its destination. A Claude session's subagent files (`<session>/subagents/agent-*.jsonl`) SHALL be read too,
each agent measured on its own reads. Requirement context is found for Python files only, from their docstrings.
It
SHALL print one warning line for each write to an existing file with neither read, end with
`RESULT writes=N new=N file_read_first=N context_read_first=N handover=N unread=N agents=N`, give the same rows as JSON with
`--json`, and exit 0 whatever it finds; an unreadable transcript SHALL exit 2.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 4 ("Read-before-write
measured, not forced ... report it as a count and a warning, never a block"); exit codes and the `new` mark
inferred by agent.

#### Scenario: An edit after reading only the file is counted and not warned

- **WHEN** a Claude transcript reads `src/greet.py` with the Read tool and then edits it, and `src/greet.py`
  implements `greeter/the-greeter-says-hello`
- **THEN** the row is marked file read first and not context read first, no warning is printed for it, and the
  command exits 0

#### Scenario: A write with nothing read first is warned but not blocked

- **WHEN** a transcript rewrites an existing `src/greet.py` with a shell redirect and reads nothing first
- **THEN** a warning line names `src/greet.py`, the `RESULT` line counts `unread=1`, and the command exits 0

#### Scenario: Reading the wiki page counts as context

- **WHEN** a transcript runs `cat generated/wiki/greeter.md` and then edits `src/greet.py`
- **THEN** the row is marked context read first

#### Scenario: The hand-over is marked

- **WHEN** a Claude transcript has a `hook_additional_context` attachment holding Lockstep's requirement text
  right after an edit of `src/greet.py`
- **THEN** that row is marked handover

#### Scenario: A created file is new, not unread

- **WHEN** a transcript writes `src/new_mod.py` with the Write tool and the result says the file was created
- **THEN** the row is marked `new` and no warning is printed for it

#### Scenario: An unreadable transcript exits 2

- **WHEN** the transcript path does not exist
- **THEN** the command exits 2

### Requirement: Claude and Codex session files are both read

`lockstep reads` SHALL read the four session formats the agents write: a Claude Code transcript and a
`claude -p --output-format stream-json` stream (Read, Edit, MultiEdit, Write, NotebookEdit and Bash calls), and a
Codex rollout file and a `codex exec --json` stream (command executions and file changes). Shell reads SHALL be
found from the command's read commands (`cat`, `head`, `tail`, `sed` without `-i`, `nl`, `less`, `grep`, `rg`) or,
in a Codex rollout, from Codex's own `parsed_cmd` read entries. Shell writes SHALL be the sure ones the existing
shell target parser finds (redirect and tee targets, and what `mv`, `sed -i` and the like write, in a folder that
exists); paths that code inside a command merely names SHALL NOT count, because
which of them the code writes is unknown. A command's reads and writes SHALL keep the order of its simple commands,
and a Codex command's writes SHALL be found even when Codex parsed reads in it. A relative path SHALL be read
against the folder the call was made in, and paths SHALL be compared after resolving symbolic links. A record that
is not of a known shape SHALL be skipped, never stop the report.

Source: Brian, 2026-11-27, core rule "Claude and Codex behave the same" (code2-workspace `agents/core.md`,
Records); the list of read commands inferred by agent.

#### Scenario: A Codex exec stream is read

- **WHEN** a `codex exec --json` stream holds a `command_execution` of `cat src/greet.py` and then a
  `file_change` updating `src/greet.py`
- **THEN** the row is marked file read first

#### Scenario: A Codex rollout uses Codex's own read parse

- **WHEN** a Codex rollout holds a `CommandExecution` whose `parsed_cmd` has a read of `src/greet.py`, then a
  `FileChange` of that file
- **THEN** the row is marked file read first

### Requirement: A session replay shows each hand-over and read mark

`lockstep replay TRANSCRIPT [--repo PATH] [--store DIR] [--port N]` SHALL serve, on 127.0.0.1 only, a page that
steps through one Claude Code or Codex session file in order: the agent's notes, each tool call with its result,
each edit hook hand-over as an event of its own, and each read of a requirement page (`generated/wiki/`) or spec
(`openspec/specs/`) marked as a requirement read. Each write SHALL carry the marks `lockstep reads` gives that
write (file read first, requirement context read first, hand-over, unread), joined by the tool call that made it,
so the page and the report never disagree. A Claude session's subagent files SHALL be offered as further
sessions. With `--store`, the page SHALL also show each file version a recorder saved there
(`timeline.jsonl` and `blobs/<sha256>`); without it, a write shows the text the call wrote. The page SHALL ship
inside the package, so an install from git serves it. The session file SHALL be read again on each page refresh,
so a running session can be followed.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 9 ("Replay viewer
shows it all. The draft from today, moved into a git repository, with the hand-over and wiki reads shown as their
own events"); he told the agent to proceed without waiting.

#### Scenario: A Claude hand-over is its own event before its write

- **WHEN** a Claude transcript holds an edit whose `hook_additional_context` attachment names the edited file
- **THEN** the events hold a `handover` event with that text and the edit's call id, ahead of the write event
- **AND** the write event's marks say `handover`

#### Scenario: A Codex hand-over is its own event before its write

- **WHEN** a Codex rollout holds a developer message with the edit hook's text just before a file change completes
- **THEN** the events hold a `handover` event with that text ahead of the file change's write event
- **AND** the write event's marks say `handover`

#### Scenario: A write carries the read-before-write marks

- **WHEN** a session writes a file it never read
- **THEN** that write event's marks match the `lockstep reads` row for that call, with `unread` true

#### Scenario: A requirement page read is marked

- **WHEN** a session reads `generated/wiki/<capability>.md` or `openspec/specs/<capability>/spec.md`, with a read
  tool or a shell read
- **THEN** that event is marked as a requirement read

#### Scenario: The page and its data are served locally

- **WHEN** `lockstep replay` runs
- **THEN** it listens on 127.0.0.1, serves the page from the package at `/`, the sessions at `/api/sessions`, one
  session's events and file versions at `/api/data`, and a stored version at `/api/blob/<sha256>`; any other path
  or an unknown version answers 404

### Requirement: The replay has a plan, code and wiki view

The replay page SHALL offer a toggle between its timeline view and a plan, code and wiki view that steps through
the same events with the same controls. That view SHALL show the agent's current step; for the file of that step,
its `lockstep.yaml` layout row and the text of the requirements it implements (or that no row names it), its code,
and the requirement pages and specs the agent has read so far; and a band of hook cards (hand-over, refusal,
warning, read marks) marking the ones the current event shows. The server SHALL answer `/api/plan?file=<path>`
with that layout row (or null), whether a governed folder and a `fixed:` glob cover the file, and each implemented
requirement's id and text.

Source: Brian, 2026-11-28: "can you create a version of the session replay (togglable) that looks more like
file://wsl.localhost/Ubuntu-24.04/home/brian/code/inbox/ai-astronauts-hive-brain-explainer.html from the plan code
wiki page". The panes, the hook band and the plain-JSON route are inferred by agent from that page's tab 7.

#### Scenario: The plan route gives a file's row and requirement text

- **WHEN** the page asks `/api/plan?file=src/greet.py` and `lockstep.yaml` has a layout row for it that implements
  a requirement with text in `openspec/specs/`
- **THEN** the answer holds that row, `governed` and `fixed` as the plan sets them, and the requirement's id and text
- **AND** for a governed file no row names, `row` is null and `governed` is true

#### Scenario: The page offers the view as a toggle

- **WHEN** the page is served
- **THEN** it holds a toggle that switches to the plan, code and wiki view, and the timeline view is shown first

### Requirement: The replay marks writes to the plan

Each replay event that wrote, and was not refused, a plan file SHALL carry `plan_write: true`; every other tool
event SHALL carry `plan_write: false`. A plan file is, by its path inside the checkout holding it (a leading `./`
dropped, letter case ignored for names and endings): `lockstep.yaml`; a document (`.md`, `.json`, `.yaml`, `.yml`,
`.txt`, `.rst`, `.adoc`, `.c4`) under `openspec/` other than `openspec/config.yaml`; or an authored document
(`.md`, `.rst`, `.txt`, `.adoc`, `.json`, `.c4`) anywhere else. A file is not a plan file when it is outside the
repository; when a folder on its path, at any depth, is `wiki`, `generated`, `tests`, `test`, `__tests__`,
`fixtures`, `node_modules`, `.venv`, `venv`, `dist`, `build`, `coverage`, `__pycache__`, `.claude`, `.agents`,
`.codex`, `.github`, `.vscode`, `.cursor` or `raw`, or holds `evidence/runs`; or when its name is
`package.json`, `package-lock.json`, `tsconfig*.json`, `jsconfig.json`, `composer.json`, `requirements*.txt`,
`constraints*.txt`, `CMakeLists.txt`, `LICENSE*` or `*.lock`. Each tool event SHALL
carry `plan_file`, true when its file is such a file, so the page marks a read of the plan by the same rule. The plan, code and
wiki view SHALL light an "agent writes the plan" arrow for a plan write, and SHALL say for the whole session whether
the first file the agent wrote was a plan file, naming that file and its time.

Source: Brian, 2026-11-28: "ok the first thing i noticed is that the agent didnt write the plan first" (on the
plan, code and wiki view of the step-5 proof session); Brian, 2026-11-28, on what counts as the plan: "i think i
thought of plan as actually all documentation/files that arent code (other than the navigational wiki) but maybe
thats not best?", then "continue through all remainign hihg condience items". Inferred by agent: generated files,
tests, dependency folders, raw source material, run evidence and config are left out although they are not code,
because a tool or another person writes them, tests have their own stage on the requirement track, and config
changes how code runs; the event field and the session line are
inferred by agent.

#### Scenario: A plan write is marked and a code write is not

- **WHEN** a session writes `lockstep.yaml`, then `src/greet.py`
- **THEN** the first write's event has `plan_write` true and the second's false
- **AND** the page holds the "agent writes the plan" arrow and the plan-first line

#### Scenario: A document write is a plan write and a generated, test, config or wiki write is not

- **WHEN** a session writes `docs/architecture/greet.md`, `generated/files.md`, `tests/test_greet.py`,
  `pyproject.toml` and `wiki/index.md`
- **THEN** only the first write's event has `plan_write` true, and only its `plan_file` is true

#### Scenario: Excluded folders match at any depth inside the checkout

- **WHEN** the replay judges `docs/a.md`, `pkg/tests/notes.md`, `data/raw/source.txt`, `evidence/runs/r1/out.json`,
  `web/package.json`, `requirements-dev.txt`, `openspec/config.yaml` and `openspec/changes/x/plan.yaml`, at the
  repository root and inside a checkout under `.claude/worktrees/`
- **THEN** only `docs/a.md` and `openspec/changes/x/plan.yaml` are plan files, in both places

#### Scenario: A spec read is a plan read and a requirement read

- **WHEN** a session reads `openspec/specs/greeter/spec.md`, then `generated/wiki/greeter.md`
- **THEN** the first event has `plan_file` and `requirement_read` true, and the second only `requirement_read`
- **AND** the page marks a plan read from `plan_file`

### Requirement: The edit hook names the home of a misplaced document

When `lockstep.yaml` declares `document_homes:` and an agent writes a Markdown file that sits under no home (the
same rule as the layout check, for a file no layout row names and git does not ignore), the edit hook SHALL let the write through with a warning that names each home and
what belongs there, and log `would_block`, unless the guard mode is `block`, where it SHALL refuse the write.

Source: Brian, 2026-11-27 19:05: "research goes in one place. generated files go in another". Warn rather than
refuse by default is inferred by agent from the guard's existing default (Brian, 2026-11-07, decision D7: Lockstep
warns and blocks only what the plan marks fixed).

#### Scenario: Writing a note outside every home is warned about

- **GIVEN** `document_homes:` declaring `research/`, and guard mode `warn`
- **WHEN** an agent writes `notes.md`
- **THEN** the write goes through with a warning naming `research/` and what belongs there; writing
  `research/notes.md` gives no such warning

### Requirement: The replay shows each write's plan standing, requirement progress and the wiki read

Each replay write event other than a plan write SHALL carry `planned` (for a shell write, the worst standing of
the files it wrote, in the order below): `planned` when a `lockstep.yaml` layout row names the written file
and no write of that checkout's `lockstep.yaml` after this one added the row; `row added later` when a row names
it, no plan write before this one names it, and an edit of `lockstep.yaml` after this one added it (its new text
holds the path and its old text does not; for a diff, an added line holds it). A later document mention, or a whole
rewrite of `lockstep.yaml` whose earlier text the session does not show, never makes a write `row added later`;
`unplanned` when no row names it and a governed folder covers it; and
`outside` otherwise. A plan write names a file when the text it wrote holds the file's path. The timeline SHALL flag
an `unplanned` write in orange and a `row added later` write in grey. The server SHALL answer `/api/status` with
the note on which test results were used and, for each requirement, its state from `lockstep status`, the files that
implement it and the test files tagged with its scenarios; the plan, code and wiki view SHALL show for each
requirement whether, by the current step, the session had written none of those files, its code, or its tests, and
its state now. The server SHALL answer `/api/wiki` with the paths of the pages under `generated/wiki/`, index
first; the wiki pane SHALL list them with the pages read so far highlighted. A file inside a git checkout under the
repository (a worktree the agent made there) SHALL be judged, for the plan write and requirement read marks and for
`planned`, against that checkout's `lockstep.yaml`, specs and wiki; the session data SHALL name the checkout most of
its writes went to, and `/api/status` and `/api/wiki` SHALL take it as `?checkout=`, answering 404 for a folder that
is not such a checkout.

Source: Brian, 2026-11-28: "continue through all remainign hihg condience items", on the list holding viewer ideas 2
(planned versus unplanned files, orange flag on an unplanned write), 5 (requirement status track) and 6 (the wiki as
the agent saw it). The four standings, the route names and judging against the plan as it is now are inferred by
agent from the layout rows and `lockstep status`. Keeping a write `planned` when only a later document or a whole
rewrite names it is inferred by agent, after documents became plan writes: a row there at the session's start is
not shown by such a write, so it does not prove the row was added.

#### Scenario: A write before its row is added is flagged

- **WHEN** a session writes `src/extra.py`, then writes `lockstep.yaml` with a row naming it, then writes
  `src/other.py`, and the repository's `lockstep.yaml` names `src/extra.py` and governs `src/`
- **THEN** the first write's `planned` is `row added later` and the third's is `unplanned`

#### Scenario: A later document mention does not downgrade a planned write

- **WHEN** the repository's `lockstep.yaml` names `src/greet.py`, `src/extra.py` and `src/late.py`, and a session
  writes `docs/notes.md` naming `src/extra.py`, then `src/extra.py`, `src/greet.py` and `src/late.py`, then
  `docs/after.md` naming `src/greet.py` and `src/late.py`, then all of `lockstep.yaml` with a row for `src/late.py`
- **THEN** each of the three code writes is `planned`

#### Scenario: A write inside a worktree is judged by that worktree's plan

- **WHEN** a session works in `worktrees/feature/`, a git checkout inside the repository, writing its
  `lockstep.yaml`, a file a row there names and a file no row names
- **THEN** the first is a plan write, the second is `planned` and the third `unplanned`
- **AND** the session data names `worktrees/feature/` and `/api/wiki?checkout=worktrees/feature/` lists its index

#### Scenario: The status and wiki routes answer

- **WHEN** the page asks `/api/status` and `/api/wiki` in a repository with an implemented requirement and a
  generated wiki
- **THEN** the status answer holds the requirement with its state and its implementing file, and the wiki answer
  lists `generated/wiki/index.md` first
- **AND** the page holds the requirement track and the wiki list

### Requirement: A command's file changes are recorded for replay

`lockstep record --store DIR [--watch PATH] [--every S] -- COMMAND [ARG...]` SHALL run the command with the
terminal's input and output, and save into `DIR` each version of each regular file under `PATH` (default: the
current folder) that it sees: when the command starts, every `S` seconds (default 0.5) while it runs, and once
after it exits. It then stops and exits with the command's status. A version is stored as `blobs/<sha256>` and
listed in `timeline.jsonl` as `{t, path, sha, op}`, where `op` is `initial`, `create`, `modify` or `delete`, the
format `lockstep replay --store` reads. Folders of tool output (`.git`, `node_modules`, `.venv`, caches, `site`)
and symbolic links are left out, and a file over 2 MB is listed with a note in place of its content. A file
rewritten with the same size and time is seen; a file in a folder that cannot be read is not listed as deleted.
The saved contents are readable by their owner only. A save that fails while the command runs is reported, and
the command is still waited for and its status returned. A store inside the watched folder, or one that already
holds a recording, SHALL be refused with exit status 2 before the command runs.

Source: Brian, 2026-11-28, "i aprpove", to "Move the recorder into git first" (issue #1129). The command
wrapper, what is left out and the refusals are inferred by agent from the recorder used on 2026-11-27 and 28; the
rules for rewrites, unreadable folders, ownership and failed saves are inferred by agent from a review on 2026-11-28.

#### Scenario: A file written by a shell command is in the replay's versions

- **WHEN** `lockstep record` runs a shell command that creates a file in the watched folder
- **THEN** the store's versions as `lockstep replay` reads them hold that path with `op` `create` and its content

#### Scenario: Changes, deletions and earlier files are listed

- **WHEN** a recorded command changes one file that was there before and deletes another
- **THEN** each has an `initial` entry, then a `modify` or a `delete` entry
- **AND** a rewrite that keeps size and time is a `modify`, and a folder made unreadable adds no `delete`

#### Scenario: The command's exit status is kept

- **WHEN** the recorded command exits with status 3
- **THEN** `lockstep record` exits with status 3 and the files it wrote are in the store
- **AND** when a save fails mid-run it says so, waits for the command and still exits with its status

#### Scenario: A store inside the watched folder is refused

- **WHEN** `--store` is a folder under the watched folder, or holds an earlier recording
- **THEN** it exits with status 2 and the command does not run

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write targets a tracked/non-ignored file under `generated/` or modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, the edit hook SHALL refuse (naming the owning source file and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off` or `PCW_MODE=off`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` files in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-02 ("you wouldnt be able to edit the current impelemtnation status outside of the code file because that is the soruce of truth"; narrow layout-free PreToolUse guard approved in `/grill-me` and `/goal`).

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `PCW_MODE=block`
- **WHEN** an agent edits lines inside `<!-- lockstep facts: mod-status -->` in `docs/page.md`
- **THEN** the hook denies the edit naming `src/mod.py` and `lockstep refresh`

#### Scenario: Editing prose outside a projected fact block is allowed

- **GIVEN** the same `docs/page.md` with prose above `<!-- lockstep facts: mod-status -->`
- **WHEN** an agent edits only the prose outside the fact block
- **THEN** the hook does not refuse the edit

#### Scenario: Editing a generated wiki file directly is refused

- **GIVEN** a repository with `lockstep.yaml` (with or without `layout:`) and `generated/wiki/core.md`
- **WHEN** an agent writes or edits `generated/wiki/core.md` (and separately creates or edits a normal `.py` file when `layout:` is absent)
- **THEN** the hook denies the edit to `generated/wiki/core.md` naming `openspec/specs/` and `lockstep check project`, and allows the normal `.py` edit without blocking

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (a `checks:` map setting every commit check to `block` except `maintainability`, `helper-reuse` and `mutation`, which it writes as `off` with a comment saying what each does, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` with a comment saying what each does, a `guard:` section setting `mode` to `block` with a comment saying what it does, empty `governed` and `layout`), a Claude Code PreToolUse hook in `.claude/settings.json`, a Codex PreToolUse hook in `.codex/hooks.json`, neither setting `PCW_MODE`, and a `lockstep` pre-commit command in `lefthook.yml` (which leaves those three out). It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` unchanged, SHALL add its hook to an existing settings or hooks file without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-02 (lean AES v2 `off` defaults for `planning.gate` and `one_page_plans` settled in `/grill-me` and `/goal`).

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `.claude/settings.json`, `.codex/hooks.json` and `lefthook.yml` exist and each names Lockstep,
  and `lockstep.yaml` sets every check to `block` except `maintainability`, `helper-reuse` and `mutation`, set to `off`, `planning:` sets `gate` and `one_page_plans` to `off`, `guard:` sets `mode` to `block`, and no hook command holds `PCW_MODE`

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once

### Requirement: Installed files name no machine and read their settings from lockstep.yaml

Files `lockstep init` writes SHALL contain no absolute path and no `/home/`; the hook commands SHALL install Lockstep from a git address with `uvx`. `--owner` SHALL set `owner:` in `lockstep.yaml`, else the owner of the git `origin` remote, else a placeholder. `--human-pattern` SHALL set `sources.human_pattern`, else the checks' own default. The checks SHALL read their modes, `owner` and `sources.human_pattern` from `lockstep.yaml`, so a file copied from one repository works in another.

Source: Brian, 2026-11-11: "i approve single tool desing re d4"; proposals/one-planning-tool/DESIGN.md, "Nothing names Brian's machine" and acceptance A5

#### Scenario: No written file holds an absolute path

- **GIVEN** a fresh repository
- **WHEN** `lockstep init` runs
- **THEN** no file it wrote contains `/home/`, `~/` or a path starting with `/`

#### Scenario: Owner lands in lockstep.yaml

- **GIVEN** a fresh repository
- **WHEN** `lockstep init --owner Acme` runs
- **THEN** `lockstep.yaml` says `owner: Acme`

#### Scenario: A lockstep.yaml copied to another repository is read there

- **GIVEN** a `lockstep.yaml` from `init` with one check set to `warn`
- **WHEN** it is copied into another repository
- **THEN** that repository's checks read the same modes and owner

### Requirement: The edit guard logs outside the checkout

The edit guard SHALL append its decision log to `hook-<date>.jsonl` in the folder named by `LOCKSTEP_LOG_DIR` when that is set, and otherwise in `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repository name>/`, where the repository name is the main checkout's folder name for every worktree of it; `lockstep-hook --would-block` SHALL count records there and in the project's older `.lockstep/` and `.pcw/` folders.

Source: Brian, 2026-11-11: "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md named `.lockstep/`); moved outside the checkout by issue #974, inferred by agent: logs inside a worktree were deleted with it after merge and a repository without the `.gitignore` line committed them (2026-11-19). Brian, 2026-11-20, "yes" to the local proofs, whose step 1 is this fix (docs/planning/next.goal.md). Brian, 2026-11-23, "i approve" to keeping the log outside the checkout, a departure from DESIGN.md:48 listed in back-on-design slice 3.

#### Scenario: A decision is logged outside the checkout

- **GIVEN** a project with the edit guard installed and `LOCKSTEP_LOG_DIR` unset
- **WHEN** it decides on an edit
- **THEN** `${XDG_STATE_HOME}/lockstep/<repository name>/hook-<date>.jsonl` holds the record, the project gains no `.lockstep/` or `.pcw/` folder, and records already in the project's `.lockstep/` and `.pcw/` are still counted

#### Scenario: A worktree logs under its repository name

- **GIVEN** a worktree whose `.git` file points into `<main>/.git/worktrees/<name>`
- **WHEN** the guard picks its log folder
- **THEN** it is the same folder as the main checkout's, so the log survives the worktree's removal

#### Scenario: An override names the folder

- **GIVEN** `LOCKSTEP_LOG_DIR` names a folder
- **WHEN** the guard decides on an edit
- **THEN** the record is written in that folder and `--would-block` counts it

### Requirement: Init upgrades its own old hook command only where lockstep.yaml sets the guard

When a settings or hooks file holds the edit-guard command an earlier `lockstep init` wrote (exactly `PCW_MODE=block uvx --from <source> lockstep-hook`, with its client prefix or suffix), `lockstep init` SHALL rewrite that command to the current one when the repository's `lockstep.yaml` has a `guard:` section that sets `mode`, and SHALL otherwise leave it unchanged and print a line saying to add `guard: {mode: block}` to `lockstep.yaml` and run `lockstep init` again. Any other Lockstep hook command SHALL be left unchanged.

Source: inferred by agent: dropping the hardcode without this would leave installed repositories with `PCW_MODE=block`, which wins over `guard.mode`, while rewriting it in a repository whose `lockstep.yaml` has no `guard:` would silently turn its refusals into warnings; the same exact-match rule `lockstep init` already uses for its lefthook command. Requiring `mode`, not the bare key, is inferred by agent (audit 2026-11-27, R2): an empty `guard:` line reads as no mode, so the hook falls back to `warn`, and rewriting the command there turned refusing into warning.

#### Scenario: An old hook command is upgraded where guard is set

- **GIVEN** `.claude/settings.json` holding the old `PCW_MODE=block` command and `lockstep.yaml` with `guard: {mode: block}`
- **WHEN** `lockstep init` runs
- **THEN** the command no longer holds `PCW_MODE`, the file is reported as written, and a second run reports it skipped

#### Scenario: An old hook command stays where guard is not set

- **GIVEN** `.claude/settings.json` holding the old `PCW_MODE=block` command and `lockstep.yaml` with no `guard:` section, or a `guard:` line with nothing under it
- **WHEN** `lockstep init` runs
- **THEN** the command is unchanged and the output says to add `guard: {mode: block}`

#### Scenario: A custom hook command is left alone

- **GIVEN** `.claude/settings.json` holding a `lockstep-hook` command init did not write and `lockstep.yaml` with `guard:`
- **WHEN** `lockstep init` runs
- **THEN** the command is unchanged

### Requirement: Init writes the Company Planning plugin keys when planning.skills is on

When `planning.skills` in `lockstep.yaml` is `{mode: block|warn, marketplace: OWNER/REPO}`, `lockstep init` SHALL merge into `.claude/settings.json` the marketplace `inside-success` (`extraKnownMarketplaces.inside-success.source` = `{source: github, repo: OWNER/REPO}`) and `enabledPlugins."company-planning@inside-success": true`, keeping every other key, and SHALL print `wrote`, `skipped` (everything already matches) or `conflict` for `planning.skills`. It SHALL never overwrite an `inside-success` entry with another source or repository, nor an `enabledPlugins` value that is not `true` (a `false` is a person opting out); each is named in a `conflict` line and left as it is. While `extraKnownMarketplaces.inside-success` names another source or repository, it SHALL NOT add the `enabledPlugins` entry, so the plugin is not turned on from a source the setting did not name; it SHALL still add a missing marketplace entry beside an opt-out `false`. Extra fields such as `autoUpdate` SHALL be kept and SHALL NOT count as a difference. A `.claude/settings.json` that is not valid JSON SHALL make init exit 2. With `mode: off` or no `skills` key it SHALL write and remove nothing for this setting. When on, it SHALL print the two Codex commands with the configured address (`codex plugin marketplace add OWNER/REPO`, `codex plugin add company-planning@inside-success`), reading and writing nothing in `~/.codex/`, and the Claude Code project commands: list marketplaces, register the configured `OWNER/REPO` with `--scope project` only when `inside-success` is absent, then run `claude plugin install company-planning@inside-success --scope project`; it SHALL add that line once to an existing, non-symlinked `AGENTS.md` under a `## Company Planning plugin` heading, and otherwise only print it. A `skills` value with an unknown mode or a marketplace that is not `owner/repo` (or missing when on) SHALL make init exit 2 naming the line. A fresh `lockstep.yaml` SHALL hold the key commented out.

Source: Brian, 2026-11-25, the settings model adopted in docs/planning/next.goal.md ("Company Planning skills | per-person plugin install | slice 3": "the whole systm should be configurable so you can congfigure what is on or off"); slice 3 planned in full 2026-11-26 in docs/planning/next.goal.md, with one independent read. Inferred by agent (audit 2026-11-27, R3): withholding `enabledPlugins` while the marketplace conflicts, since turning it on loaded the plugin from the other source. Inferred by agent: `off` is the default (this switch writes files), no default address (as slice 2), the AGENTS.md note goes only into an existing non-symlinked file (a symlinked AGENTS.md is another repository's source).

#### Scenario: Block writes the keys and a second run skips them

- **GIVEN** a repository whose `lockstep.yaml` says `planning: {skills: {mode: block, marketplace: Inside-Success/company-planning}}`
- **WHEN** `lockstep init` runs twice
- **THEN** the first run prints `wrote   planning.skills`, `.claude/settings.json` holds both keys beside the Lockstep hooks, `lockstep check project` reports no skills problem, and the second run prints `skipped planning.skills` and changes no file

#### Scenario: Warn also writes the keys

- **GIVEN** `planning.skills.mode: warn` with a marketplace
- **WHEN** `lockstep init` runs
- **THEN** both keys are written

#### Scenario: The keys merge into existing settings

- **GIVEN** a `.claude/settings.json` with other keys and hooks
- **WHEN** `lockstep init` runs with skills on
- **THEN** those keys and hooks remain and both plugin keys are added

#### Scenario: A malformed settings file exits 2

- **GIVEN** a `.claude/settings.json` that is not valid JSON and skills on
- **WHEN** `lockstep init` runs
- **THEN** it exits 2 and the file is unchanged

#### Scenario: Off writes nothing and keeps what exists

- **GIVEN** `planning.skills.mode: off`, or no `skills` key, and a settings file already holding the plugin keys
- **WHEN** `lockstep init` runs
- **THEN** the plugin keys are left exactly as they were, none are added to a file without them, and no Codex or install line is printed

#### Scenario: Another source or an opt-out is a conflict left as it is

- **GIVEN** a settings file whose `inside-success` names another repository, or whose `enabledPlugins` entry is `false`
- **WHEN** `lockstep init` runs with skills on
- **THEN** it prints `conflict planning.skills` with a line naming the key, and that value is unchanged

#### Scenario: A conflicting source does not turn the plugin on

- **GIVEN** a settings file whose `inside-success` names another repository and no `enabledPlugins` entry
- **WHEN** `lockstep init` runs with skills on
- **THEN** it prints `conflict planning.skills` and the settings file still has no `enabledPlugins` entry for the plugin

#### Scenario: autoUpdate is tolerated

- **GIVEN** the wanted `inside-success` entry with `autoUpdate: true` added
- **WHEN** `lockstep init` runs
- **THEN** it prints `skipped planning.skills` and the field stays

#### Scenario: Init prints the Codex commands and the install line

- **GIVEN** skills on with marketplace `Inside-Success/company-planning` and an existing `AGENTS.md`
- **WHEN** `lockstep init` runs twice
- **THEN** it prints `codex plugin marketplace add Inside-Success/company-planning`, `codex plugin add company-planning@inside-success` and the ordered Claude marketplace list, conditional project registration and project install commands, and `AGENTS.md` points to registration before its single install line

#### Scenario: A bad skills value stops init

- **GIVEN** `planning.skills` with mode `sometimes`, or a marketplace `not a repo`
- **WHEN** `lockstep init` runs
- **THEN** it exits 2 naming `planning.skills` and the line of `lockstep.yaml`

### Requirement: A repository made with the defaults works for anyone

A repository made with `copier copy --defaults` SHALL have a `lefthook.yml` with no `remotes:` block, whose pre-commit jobs refuse a staged `.env` file and run `gitleaks` on the staged changes; an `AGENTS.md`, `pyproject.toml` and `lefthook.yml` that name no home-folder path (`~/`), SSH alias, person or e-mail address of the template's owner, other than the public URL Lockstep installs from; no `authors` line when `author` is empty; no local git `user.name` or `user.email` unless `git_user_name` and `git_user_email` were answered; and `.copier-answers.yml` with `code2_workspace: false`, `ship_planning_gate: false` and `ship_one_page_plans: false`. Its `make check` SHALL exit 0.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable. we shoudl start with the minimal core than add on other things as needed after the first minimal core milestone". The specific blockers and defaults inferred by agent from a fresh copy on 2026-11-20 (agentic-engineering-system-canonical docs/planning/minimal-core-2026-11-20.md section 7).

#### Scenario: Default copy has no machine-bound parts

- **GIVEN** the template rendered with `--defaults`, a project name and a description
- **WHEN** its files are read
- **THEN** `lefthook.yml` has no `remotes:` and has the jobs `no-env-file` and `secrets-staged`, `AGENTS.md`, `pyproject.toml` and `lefthook.yml` contain no `~/`, `github-personal`, `Brian` (outside the Lockstep URL) or e-mail address, the local git config has no `user.name`, the answers file has the three `false` answers, and `make check` exits 0

### Requirement: A workspace repository keeps the shared hooks

With `code2_workspace: true`, the template SHALL write today's `lefthook.yml` (the `code2-workspace` remote with `hooks/base.yml`) an `AGENTS.md` that links the workspace rules, and set the local git identity to Brian's GitHub name and no-reply address unless other values are answered.

Source: inferred by agent: Brian's own repositories keep the shared hooks and rules they use today (code2-workspace AGENTS.md, "Checks").

#### Scenario: Workspace copy keeps the remote

- **GIVEN** the template rendered with `code2_workspace=true`
- **WHEN** `lefthook.yml` and `AGENTS.md` are read
- **THEN** `lefthook.yml` names the `code2-workspace` remote and `hooks/base.yml`, `AGENTS.md` links `~/code2/AGENTS.md`, and a commit succeeds on a machine with no global git identity

### Requirement: Make a repository from this repository

This repository SHALL hold the template, so `copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>` makes a repository: `copier.yml` at the root with `_subdirectory: template`, and the README naming that command.

Source: Brian, 2026-11-21: "i thoguht as canoncial was one repo that contained all this stuff?", then "yes" to moving code2-template into this repository (session 5651a525).

#### Scenario: The template is served from here

- **GIVEN** this repository
- **WHEN** `copier.yml` and `README.md` are read
- **THEN** `copier.yml` sets `_subdirectory: template` and names `gh:BrianMills2718/agentic-engineering-system-canonical`, and the README gives the `copier copy` command with that address

### Requirement: A copy runs its commit checks after a move and in every worktree

A repository made from the template SHALL hold tracked, executable `.githooks/pre-commit` and `.githooks/pre-push`
scripts that each run `lefthook run` for their hook and name no machine path, and the copier tasks SHALL set the local
`core.hooksPath` to the relative path `.githooks`, so a commit in a moved copy or in any worktree runs the
`lefthook.yml` jobs.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; inferred by agent from the
2026-11-21 milestone run, where a moved copy committed with no hooks because `core.hooksPath` held an absolute path.

#### Scenario: A moved copy and a worktree still run the hooks

- **GIVEN** a rendered copy with `core.hooksPath` set as the copier task sets it and a `lefthook.yml` job that prints a marker
- **WHEN** the copy's folder is moved and a commit is made there, and a commit is made in a new worktree of it
- **THEN** both commits print the marker, and the hook scripts contain no home-folder path

### Requirement: The commit check stages rewritten files that git tracks

The `lockstep-fast` pre-commit job of a copy SHALL stage each file `lockstep check project` reports as rewritten,
except a file git ignores, and SHALL then run `make fast`. An ignored rewritten file SHALL NOT make the commit fail.

Source: inferred by agent (archived change 2026-11-22-hook-skips-ignored-rewrites, proposal.md: the 2026-11-22 second-user test failure, exit 123)

#### Scenario: An ignored status page does not block a commit

- **GIVEN** a copy whose `.gitignore` lists `docs/status.md`
- **WHEN** the job runs and `lockstep check project` reports `rewrote docs/status.md` and `rewrote src/demo/a.py`
- **THEN** the job exits 0, `src/demo/a.py` is staged and `docs/status.md` is not

### Requirement: A copy hands an editing agent the requirement text

A repository made from the template SHALL include `.claude/settings.json` and `.codex/hooks.json` whose PreToolUse hooks run `uv run lockstep-hook` (the copy's own locked Lockstep) on file edits and shell commands, without `PCW_MODE=block`, and SHALL git-ignore `docs/links.json`. Its first decision record SHALL carry a `- Governs:` line naming a file the copy has.

Source: Brian, 2026-11-23: "isnt this the whole thing that makes the whle systme work?"; AES docs/architecture/GOAL.md:88; plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/linked-chain-core-2026-11-23.md

Source: Brian, 2026-11-23: "i approve" (decision -> requirement or code links that the hook hands over, read from lines that already exist); plan https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/links-existing-lines-2026-11-23.md

#### Scenario: A rendered copy has both hook files

- **GIVEN** the template rendered with its defaults
- **WHEN** its `.claude/settings.json` and `.codex/hooks.json` are read
- **THEN** each runs `uv run lockstep-hook` on edits, neither sets `PCW_MODE=block`, and `.gitignore` lists `docs/links.json`

#### Scenario: A rendered copy's decision governs a real file

- **GIVEN** the template rendered with its defaults
- **WHEN** its decision records are read
- **THEN** decision 0001's `Governs:` target is `docs/architecture/model.c4`, a file in the copy

### Requirement: A fresh copy ships its planned file layout

A repository made with `copier copy` SHALL include a lean `lockstep.yaml` setting `generated_wiki: true`, `file_index: true`, and `document_homes:`, without requiring `layout:` rows, `governed:`, or `fixed:` by default (`layout:` and `planning:` are opt-in). Each starter file (`__init__.py`, `core.py`, `cli.py`) SHALL hold a concise docstring and `Implements:` pointer for its requirements (with no cog block). Its edit hook SHALL refuse direct edits to `generated/` while allowing new or edited `.py` files without blocking mid-turn, its `PostToolUse` hook SHALL run `lockstep refresh`, and its `make check` SHALL enforce OpenSpec `trace`, `sources`, `project --check`, LikeC4 `arch` (`lint-imports` and `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, and `zensical build --strict`.

Source: Brian, 2026-12-02 (lean ~10-line template `lockstep.yaml`, opt-in `layout:`, narrow PreToolUse guard, and PostToolUse refresh approved in `/grill-me` and `/goal`).

#### Scenario: A fresh copy refuses an unplanned source file

- **GIVEN** the template rendered with its defaults
- **WHEN** its `lockstep.yaml` is read and the edit hook is asked about writing `generated/wiki/core.md` and `src/demo/extra.py`
- **THEN** `lockstep.yaml` sets `generated_wiki: true` and `file_index: true` with no `layout:` section, starter files carry no cog block and `src/demo/core.py` carries `Implements: core/reports-its-version`, the edit hook denies direct writes to `generated/wiki/core.md`, and allows writing `src/demo/extra.py` without blocking

#### Scenario: A default copy with no remote passes make check

- **GIVEN** a copy made with its defaults and tasks, with one commit and no remote
- **WHEN** `make check` runs
- **THEN** it exits 0 and its output shows the checks allowing the tree

### Requirement: Updating an older copy adds no layout plan

`copier update` of a copy made before the template shipped `lockstep.yaml` SHALL NOT add `lockstep.yaml` and SHALL
leave the copy's starter source files under `src/<package>/` unchanged, while adding or updating the template's other
files.

Source: inferred by agent (cold review finding 1 of https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md: a plan added to an older copy's existing files would refuse them; `_skip_if_exists` protects only a file that already exists; and the 2026-11-23 advisor finding that an update of a copy made from template `2e8791447` replaced `core.py`'s `Implements:` line with a cog block naming a missing row, failing `lockstep check trace`)

#### Scenario: An update of an older copy keeps it without a plan

- **GIVEN** a committed copy made from template version `2e8791447`, which had no `lockstep.yaml`
- **WHEN** it is updated to the current template
- **THEN** it has no `lockstep.yaml`, its starter source files are unchanged, `lockstep check trace` exits 0 in it,
  and its `AGENTS.md` names `uv run lockstep layout`

### Requirement: A fresh copy generates and checks its wiki

A repository made with `copier copy` SHALL set `generated_wiki: true` in its `lockstep.yaml`, hold committed `generated/wiki/` pages written by its `lockstep check project`, and run `lockstep check project --check`, `python -m lockstep.wiki_reach` and `lockstep check docmeta` in its `make check`. Its `AGENTS.md` SHALL tell the agent to read `generated/wiki/index.md` first, and its `docs/index.md` SHALL name that index.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1 (restore the dropped wiki generator); told the agent to proceed without waiting. Which checks run is inferred by agent.

#### Scenario: A fresh copy has the wiki and checks it

- **GIVEN** the template rendered with its defaults
- **WHEN** its files are read
- **THEN** its `lockstep.yaml` sets `generated_wiki: true`, its Makefile runs `python -m lockstep.wiki_reach` and `lockstep check docmeta`, and its `AGENTS.md` and `docs/index.md` name `generated/wiki/index.md`

### Requirement: A fresh copy starts each session with the wiki index

A repository made with `copier copy` SHALL have a `SessionStart` hook in both `.claude/settings.json` and
`.codex/hooks.json` that prints the text of `generated/wiki/index.md` as the session's added context
(`hookSpecificOutput.additionalContext`, with `hookEventName` `SessionStart`), and prints nothing when that file does
not exist.

Source: Brian, 2026-11-27: "the wiki is more for tha gent than anyone. python is fine as the first mielstone ... it
always has the high leve navtiational wiki index in its context". A hook rather than an instruction, and the same
hook for Claude and Codex, are inferred by agent (core.md: Claude and Codex behave the same).

#### Scenario: Both clients get the index at session start

- **GIVEN** the template rendered with its defaults
- **WHEN** the `SessionStart` hook command of `.claude/settings.json` and of `.codex/hooks.json` runs in it
- **THEN** each prints JSON whose `hookSpecificOutput.additionalContext` holds the text of `generated/wiki/index.md`

### Requirement: A fresh copy declares where each kind of document lives

A fresh copy of the template SHALL declare `document_homes:` in its `lockstep.yaml` (design in `docs/architecture/`,
decisions in `docs/decisions/`, requirements and change proposals in `openspec/`, research in `research/`, retained
observations in `evidence/`, generator output in `generated/` and the documentation site's generated copies, and its
front pages), ship an
empty `research/` folder, and list the homes in its AGENTS.md, so that its
own `make check` reports no misplaced document when it is created.

Source: Brian, 2026-11-27 18:51 and 19:05 (see the proposal). The homes are the concern roots of wiki_methodology
`docs/architecture/REPOSITORY_CONCERN_ROOTS.md` at 0cddc6b1d, which AES adopts (`.agentic/repo.yaml`); choosing only
the ones a fresh copy uses on day one is inferred by agent.

#### Scenario: A fresh copy has its homes and no misplaced document

- **GIVEN** a fresh copy of the template
- **WHEN** its layout is checked
- **THEN** `lockstep.yaml` declares `research/` and `generated/` among its homes, the `research/` folder exists, and no
  document is reported outside its home

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` for `generated/wiki/index.md`.

Source: Brian, 2026-12-04: "lets do 1 and investigate 2" (item 1: "Investigate and wire Antigravity CLI hooks in AES (template/ + lockstep init + dodaf/osint-workbench) so real sessions actually log mid-turn hook telemetry").

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow", "reason": ...}` with the requirement text, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes `generated/wiki/`, and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `generated/wiki/index.md`

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, `symbols`, and `context_handover`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, `context_handover` defaulting to `warn` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). A set `PCW_MODE` environment variable (`block`, `warn`, or `off`) MUST override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-04: "i approve all of these" (fixing `PCW_MODE` precedence and `fixed:` consistency under explicit `warn`).

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `context_handover: off` and `derived_targets: block`
- **THEN** editing an implementing source file injects no requirement text while editing a `generated/` file is still refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and `PCW_MODE=block` overrides a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key or an invalid mode value for a guard sub-key
- **THEN** `side_file_problems` reports the invalid key or value and the hook treats an invalid sub-key mode as `block`

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning

`lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short, deterministic orientation block formatted for the chosen client (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode: on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`, `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled, it SHALL include active `openspec/specs/` capability summaries, any configured `baseline_docs` paths, `generated/wiki/index.md` when present, and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving existing hooks.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: SessionStart emits active specs, baseline docs, wiki index, and stale-checkout warning per client

- **GIVEN** a git repository behind `origin/main` by 2 commits, with `openspec/specs/core/spec.md`, `generated/wiki/index.md`, and `session_start: {baseline_docs: [docs/index.md]}` in `lockstep.yaml`
- **WHEN** `lockstep session-start --client claude` and `--client antigravity` run, and then again with `session_start: {mode: off}`
- **THEN** Claude receives `hookSpecificOutput.additionalContext` and Antigravity receives `injectSteps` containing the `core` capability, `docs/index.md`, the wiki index, and a 2-commit stale-checkout warning; with `mode: off`, Claude prints empty output and Antigravity prints `{}`

#### Scenario: Lockstep init installs SessionStart hooks across Claude, Codex, and Antigravity

- **GIVEN** a repository with existing hooks in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`
- **WHEN** `lockstep init` runs twice
- **THEN** all three files gain a `SessionStart` hook running `lockstep session-start --client <client>` without removing existing hooks, and the second run makes no changes

### Requirement: Fresh and initialized repositories start with a default max_prod_lines budget

`template/lockstep.yaml.jinja` and `lockstep init` (`src/lockstep/init_repo.py`) SHALL write an active `maintainability.max_prod_lines` setting into a newly created `lockstep.yaml` (defaulting to `3000` for an empty repository, or existing production Python lines plus 5% headroom rounded up to the nearest `500` when `lockstep init` runs on a repository that already has production Python code).

Source: Brian, 2026-12-05: "but on 2 shouldnt that be part of aes canonical?" and "do all hihg condience work then we will discuss the rest".

#### Scenario: Lockstep init writes a default max_prod_lines budget

- **GIVEN** a repository without `lockstep.yaml`
- **WHEN** `lockstep init` runs
- **THEN** the newly created `lockstep.yaml` includes an active `maintainability.max_prod_lines` integer (at least `3000`, and above any existing production Python line count)

### Requirement: SessionStart includes red criteria rows and fresh copies start with criteria-list.json

When a repository contains `criteria-list.json` at its root, `lockstep session-start` (`build_context`) SHALL append a concise summary of declared criteria counts and up to 12 red (`not built`, `unproven`, or `partly`, excluding `cut`) rows for `claude`, `codex`, and `antigravity`, failing open on malformed JSON without breaking orientation output. Fresh copier template copies SHALL include a portable `criteria-list.json` starter (`{"lists": []}`) containing no machine-bound or owner-specific strings and excluded from `copier update` so existing repositories keep their own list.

Source: Brian, 2026-12-06, `"proceed"` (surfacing unmet verbatim asks across all three coding clients at session start and seeding `criteria-list.json` in fresh template copies).

#### Scenario: SessionStart appends red criteria rows for claude, codex, and antigravity

- **GIVEN** a repository with `criteria-list.json` listing one `not built` row, one `partly` row, one `built` row, and one `cut` row
- **WHEN** `lockstep session-start --client <client>` runs for `claude`, `codex`, and `antigravity`
- **THEN** each client receives valid formatted JSON containing the two red rows and counts while omitting the `built` and `cut` rows

#### Scenario: Fresh copier copy includes portable criteria-list.json starter

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `criteria-list.json` is inspected and `delivery_gate.refusal` runs against it
- **THEN** `criteria-list.json` exists with no owner/machine strings, parses as valid JSON, and passes `delivery_gate` cleanly
