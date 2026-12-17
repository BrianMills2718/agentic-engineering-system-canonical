# lockstep-guard Specification

## Purpose

Edit-time PreToolUse guard, repository initialization, and Copier starter template.

## Requirements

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

### Requirement: A refusal lists the files the plan allows

When the edit hook refuses (or warns about) a write to a file the plan does not name, its message SHALL also list the files the plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's folder first, at most 15, then "and N more".

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json; legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: A refusal lists the files the plan allows

- **GIVEN** a plan that names `src/greeter/__init__.py` and `guard: {mode: block}` in `lockstep.yaml`
- **WHEN** an agent writes `src/greeter/extra.py`, by an edit or by a shell command
- **THEN** the refusal message lists `src/greeter/__init__.py` under "The plan does allow these files" and no more than 15 paths, with "and N more" for the rest

### Requirement: Handing over text never approves an edit

When the edit hook lets a call through with only a warning (`warn`-mode guard warning for unplanned files, misplaced documents, symbols, or derived targets), its answer to Claude Code and to Codex SHALL carry that warning without a `permissionDecision`, so the agent's own permission settings still decide whether the edit runs; a refusal SHALL keep `permissionDecision: deny` and its reason.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: edit-time requirement prose handover retired in favor of synced docstrings; warning-only guard messages still omit `permissionDecision`); earlier inferred by agent (2026-11-23).

#### Scenario: A context-only answer carries no decision

- **GIVEN** an edit the hook lets through with a `warn`-mode guard warning
- **WHEN** the hook answers for Claude Code
- **THEN** the answer has `additionalContext` and no `permissionDecision`

### Requirement: The edit hook names the home of a misplaced document

When `lockstep.yaml` declares `document_homes:` and an agent writes a Markdown file (via Edit/Write tools or shell redirection/commands, in both layout-free and `layout:` repositories) that sits under no home (the same rule as the layout check, for a file no layout row names and git does not ignore), the edit hook SHALL let the write through with a warning that names each home and what belongs there, and log `would_block`, unless the guard mode is `block`, where it SHALL refuse the write.

Source: Brian, 2026-11-27 19:05; shell parity in `layout:` repositories fixed after cold-start review, 2026-12-07.

#### Scenario: Writing a note outside every home is warned about

- **GIVEN** `document_homes:` declaring `research/`, and guard mode `warn` (and `block`)
- **WHEN** an agent writes `notes.md` via Write or via a shell command in a layout repository
- **THEN** the write goes through with a warning naming `research/` and what belongs there under `warn` and is refused under `block`; writing `research/notes.md` gives no such warning

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write targets a tracked/non-ignored file under `generated/`, modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, or modifies lines inside an existing `Requirement text (generated):` docstring block of a `.py` file (while keeping that symbol in the file), the edit hook SHALL refuse (naming the owning source file or `openspec/specs/` and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off` or `guard.derived_targets: off`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` code and authored docstring text outside `Requirement text (generated):` blocks in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-07 ("yeah do it", extending derived-target protection to `Requirement text (generated):` docstring blocks); earlier Brian, 2026-12-02. Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `guard: {mode: block}`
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

#### Scenario: Editing inside a generated requirement docstring block is refused while normal code edits are allowed

- **GIVEN** a repository with `lockstep.yaml` and a `.py` file holding a `Requirement text (generated):` docstring block
- **WHEN** an agent edits lines inside the `Requirement text (generated):` block, and separately edits authored code or docstring lines outside that block
- **THEN** editing inside `Requirement text (generated):` is denied naming `openspec/specs/` and `lockstep check project`, while editing code or authored docstring text outside the block is allowed

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` — including `layout: block` so its `document_homes:` and `research/` wall are enforced immediately — except the opt-in checks `seams` and `mutation` set to `off` and `core-model` set to `warn` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` `pre-push` command in `lefthook.yml` (keeping `pre-commit` free of slow Lockstep checks and migrating `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push`), and `.lockstep/` in `.gitignore`. When git's `core.hooksPath` is configured to a folder that overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-07 (Option A Phase 3: default `core-model` check to `warn` so existing repositories adopt when changed without breaking); earlier Brian, 2026-12-06 and cold-start review 2026-12-07.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, `lefthook.yml` places `lockstep` under `pre-push` with no `lockstep` command under `pre-commit`, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` (including `layout`) except `seams` and `mutation` set to `off` and `core-model` set to `warn`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder, `init` prints a note warning about it

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once

#### Scenario: Init migrates its own old pre-commit lockstep command to pre-push

- **GIVEN** a repository whose `lefthook.yml` holds `lockstep init`'s exact earlier generated `lockstep` command under `pre-commit` (with or without `project --check`) alongside another `pre-commit` command `lint`
- **WHEN** `lockstep init` runs twice
- **THEN** the first run removes the generated `lockstep` entry from `pre-commit`, keeps `lint` under `pre-commit`, writes `lockstep` (including `project --check`) under `pre-push`, and the second run changes nothing

### Requirement: Installed files name no machine and read their settings from lockstep.yaml

Files `lockstep init` writes SHALL contain no absolute path and no `/home/`; the hook commands SHALL install Lockstep from a pinned git address (`@<commit-sha-or-tag>`) with `uvx` by default (resolving the installed package's PEP 610 `direct_url.json` git commit ID when installed from the canonical git repository, else a pinned canonical commit or release tag, with `--source` overriding). `--owner` SHALL set `owner:` in `lockstep.yaml`, else the owner of the git `origin` remote, else a placeholder. `--human-pattern` SHALL set `sources.human_pattern`, else the checks' own default. The checks SHALL read their modes, `owner` and `sources.human_pattern` from `lockstep.yaml`, so a file copied from one repository works in another.

Source: Brian, 2026-12-07 ("yeah do it", pinning `lockstep init` default source to an immutable revision); earlier Brian, 2026-11-11.

#### Scenario: No written file holds an absolute path

- **GIVEN** a fresh repository
- **WHEN** `lockstep init` runs
- **THEN** no file it wrote contains `/home/`, `~/` or a path starting with `/`, and its generated `uvx --from` source pins an `@<ref>` revision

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

### Requirement: A copy hands an editing agent the requirement text

A repository made from the template SHALL include `.claude/settings.json` and `.codex/hooks.json` whose PreToolUse hooks resolve `.venv/bin/lockstep-hook` locally, then the git common dir's `../.venv/bin/lockstep-hook` (so git worktrees reuse the main checkout's locked virtualenv without failing open silently), and otherwise fall back to `uv run --quiet lockstep-hook` (the copy's own locked Lockstep) on file edits and shell commands, without `PCW_MODE=block`, and SHALL git-ignore `docs/links.json`. Its first decision record SHALL carry a `- Governs:` line naming a file the copy has.

Source: Brian, 2026-12-07 ("yeah do it", adding git-common-dir `.venv` fallback for worktrees); earlier Brian, 2026-11-23.

#### Scenario: A rendered copy has both hook files

- **GIVEN** the template rendered with its defaults
- **WHEN** its `.claude/settings.json` and `.codex/hooks.json` are read
- **THEN** each resolves `.venv`, git-common-dir `.venv`, and falls back to `uv run --quiet lockstep-hook` on edits, neither sets `PCW_MODE=block`, and `.gitignore` lists `docs/links.json`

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

A repository made with `copier copy` SHALL set `generated_wiki: true` and `file_index: true` in its `lockstep.yaml`, ship `wiki/index.md` as its single progressive-disclosure front door (excluded from `copier update` so existing repositories keep their own index), hold committed `generated/wiki/` pages written by its `lockstep check project`, and run `lockstep check project --check`, `python -m lockstep.wiki_reach` and `lockstep check docmeta` in its `make check`. Its `AGENTS.md` SHALL tell the agent to read `wiki/index.md` first (linking `generated/wiki/index.md` and `docs/index.md`), and its `docs/index.md` SHALL name both `wiki/index.md` and `generated/wiki/index.md`.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: single navigational front door at `wiki/index.md`).

#### Scenario: A fresh copy has the wiki and checks it

- **GIVEN** the template rendered with its defaults
- **WHEN** its files are read
- **THEN** its `lockstep.yaml` sets `generated_wiki: true`, `wiki/index.md` exists and links `generated/wiki/index.md`, its Makefile runs `python -m lockstep.wiki_reach` and `lockstep check docmeta`, and its `AGENTS.md` and `docs/index.md` name `wiki/index.md` and `generated/wiki/index.md`

### Requirement: A fresh copy starts each session with the wiki index

A repository made with `copier copy` SHALL have a `SessionStart` hook in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json` that runs `lockstep session-start --client <client>` when available and falls back to printing `wiki/index.md` when present else `generated/wiki/index.md` as the session's added context (`hookSpecificOutput.additionalContext` with `hookEventName` `SessionStart` for Claude Code and Codex; `injectSteps` for Antigravity), and prints nothing (`""` or `"{}"`) when neither file exists.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: SessionStart prefers `wiki/index.md`, falling back to `generated/wiki/index.md`).

#### Scenario: Both clients get the index at session start

- **GIVEN** the template rendered with its defaults
- **WHEN** the `SessionStart` hook command of `.claude/settings.json` and of `.codex/hooks.json` runs with `wiki/index.md` present, and again after `wiki/index.md` is removed with `generated/wiki/index.md` present
- **THEN** each prints JSON whose `hookSpecificOutput.additionalContext` holds the text of `wiki/index.md` first, and falls back to `generated/wiki/index.md` when `wiki/index.md` is absent

### Requirement: A fresh copy declares where each kind of document lives

A fresh copy of the template SHALL declare `document_homes:` in its `lockstep.yaml` covering the standard `wiki_methodology` concern roots (`wiki/`, `docs/index.md`, `docs/GOAL.md`, `docs/REVIEW_BRIEF.md`, `docs/UI_MODEL.md`, `docs/architecture/`, `docs/decisions/`, `docs/model/`, `docs/planning/`, `docs/reference/`, `docs/specs/`, `openspec/`, `generated/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`), ship a 1-page forward-intent `docs/GOAL.md` (with no `GOAL.sources.json` sidecar or mandatory `goal_provenance.py` instructions), ship `docs/planning/open-questions.json` (excluded on `copier update`), ship `research/raw/.gitkeep` and `research/README.md` explaining the human-promotion wall into `openspec/specs/`, and list the homes and synced-docstring workflow in its `AGENTS.md`, so that its own `make check` reports no misplaced document when it is created.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (3A + 4A: crisp 1-page GOAL.md, standard concern roots, and non-normative upstream research/ scaffold).

#### Scenario: A fresh copy has its homes and no misplaced document

- **GIVEN** a fresh copy of the template
- **WHEN** its layout is checked
- **THEN** `lockstep.yaml` declares the standard concern roots (`wiki/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`, `generated/`), `research/raw/.gitkeep`, `research/README.md`, and `docs/planning/open-questions.json` exist, `docs/GOAL.sources.json` does not exist, `docs/GOAL.md` is a 1-page forward-intent contract without `goal_provenance.py`, and no document is reported outside its home

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec prose at edit time (requirement statements live in synced docstrings). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` via `lockstep session-start --client antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: Antigravity SessionStart prefers `wiki/index.md` with fallback to `generated/wiki/index.md`; 2B: synced docstrings); earlier Brian, 2026-12-04.

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow"}` without injecting requirement prose, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes `generated/wiki/` and implementing docstrings, and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs with `wiki/index.md` present and then removed
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `wiki/index.md` first and falls back to `generated/wiki/index.md`

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). Retired guard keys (`context_handover`, `reads`) set to `off` SHALL be tolerated without error for backward compatibility, while setting a retired guard key to `warn`, `block`, or another active value SHALL be reported by `side_file_problems` naming its retirement. No environment variable (including the retired `PCW_MODE`) SHALL override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-07 ("yeah do it", adding retired guard-key compatibility while keeping active retired keys explicit); earlier Brian, 2026-12-06. Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `derived_targets: block` (with or without retired `context_handover: off`) and an agent edits an implementing source file or a `generated/` file
- **THEN** editing the implementing source file injects no requirement text while editing `generated/` is refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and a set `PCW_MODE=block` environment variable does not override a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key, an active retired key (`context_handover: block|warn`, `reads: block|warn`), or an invalid mode value for a guard sub-key (while retired keys set to `off` are accepted silently)
- **THEN** `side_file_problems` accepts retired keys set to `off`, reports active retired keys, unknown keys, or invalid values, and the hook treats an invalid sub-key mode as `block`

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning

`lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short, deterministic orientation block formatted for the chosen client (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode: on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`, `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled, it SHALL include active `openspec/specs/` capability summaries, any configured `baseline_docs` paths, `wiki/index.md` when present (falling back to `generated/wiki/index.md` when `wiki/index.md` is absent), and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving existing hooks.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: SessionStart prefers `wiki/index.md` with fallback to `generated/wiki/index.md`); earlier Brian, 2026-12-05.

#### Scenario: SessionStart emits active specs, baseline docs, wiki index, and stale-checkout warning per client

- **GIVEN** a git repository behind `origin/main` by 2 commits, with `openspec/specs/core/spec.md`, `generated/wiki/index.md`, and `session_start: {baseline_docs: [docs/index.md]}` in `lockstep.yaml`
- **WHEN** `lockstep session-start --client claude` and `--client antigravity` run, and then again with `session_start: {mode: off}`
- **THEN** Claude receives `hookSpecificOutput.additionalContext` and Antigravity receives `injectSteps` containing the `core` capability, `docs/index.md`, the wiki index, and a 2-commit stale-checkout warning; with `mode: off`, Claude prints empty output and Antigravity prints `{}`

#### Scenario: SessionStart prefers wiki/index.md over generated/wiki/index.md when both exist

- **GIVEN** a repository with both `wiki/index.md` and `generated/wiki/index.md`
- **WHEN** `lockstep session-start --client claude` runs, and again after `wiki/index.md` is removed
- **THEN** the first run includes `wiki/index.md` (and not `generated/wiki/index.md` verbatim), and the second run falls back to `generated/wiki/index.md`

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

### Requirement: Commit hooks stay fast without running lockstep-fast or make fast

A repository made from the template SHALL keep `pre-commit` fast (`<3s`) by never putting `lockstep-fast`, `make fast`, or `lockstep check project` in `pre-commit`: with `code2_workspace: false`, `pre-commit` SHALL run only `no-env-file` and `secrets-staged`; with `code2_workspace: true`, `lefthook.yml` SHALL inherit fast shared pre-commit checks from `code2-workspace` (`hooks/base.yml`) without defining a local `pre-commit` `lockstep-fast` job. The template SHALL keep `results-page` (`uv run lockstep check project > /dev/null`) in `post-commit` and `lockstep-fast` (`make fast`) in `pre-push`, and `AGENTS.md` SHALL state that `make fast` runs on push while `ship` runs `make fast` (doc-only) or `make check` at merge time.

Source: Brian, 2026-12-06: "i apprve your recommendation" (Policy `lean-commit-hooks-and-docs-fast-lane`: commit hooks must finish in `<3s`; never put `lockstep-fast` or `make fast` in `pre-commit`).

#### Scenario: Default and workspace copies omit lockstep-fast from pre-commit and keep pre-push

- **GIVEN** the template rendered with `--defaults` (`code2_workspace=false`) and separately with `code2_workspace=true`
- **WHEN** `lefthook.yml` and `AGENTS.md` are read
- **THEN** neither copy has `lockstep-fast`, `make fast`, or `lockstep check project` under `pre-commit`, the default copy keeps `no-env-file` and `secrets-staged` under `pre-commit`, both keep `results-page` under `post-commit` and `lockstep-fast` (`make fast`) under `pre-push`, and `AGENTS.md` does not claim `make fast` runs on commit

### Requirement: Fresh copies ship a portable living DECISIONS.md with a Ruled Out table

A repository made from the template SHALL ship `docs/decisions/DECISIONS.md` (inside the declared `docs/decisions/` document home, containing no machine-bound or owner-specific mentions, and excluded from `copier update` so existing repositories keep their own decision log) containing a compact living decisions summary and an explicit `## Ruled Out (Do Not Re-Propose Without New Evidence)` table. `wiki/index.md`, `docs/index.md`, and `AGENTS.md` SHALL link `docs/decisions/DECISIONS.md` concisely, and `lockstep.decisions.read` SHALL continue to read only numbered `[0-9]*.md` ADRs so `DECISIONS.md` never breaks ADR parsing.

Source: inferred by agent (living `docs/decisions/DECISIONS.md` with an explicit "Ruled Out" table prevents agents from re-proposing rejected architectures across sessions while staying inside the declared `docs/decisions/` home).

#### Scenario: Fresh copy ships portable DECISIONS.md with Ruled Out table

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `docs/decisions/DECISIONS.md`, `wiki/index.md`, `docs/index.md`, `AGENTS.md`, `copier.yml`, `lockstep.decisions.read`, `lockstep.checks.sources.check`, and `misplaced_documents` are inspected
- **THEN** `docs/decisions/DECISIONS.md` exists with zero owner or machine-bound mentions and includes `## Ruled Out (Do Not Re-Propose Without New Evidence)`, `wiki/index.md`, `docs/index.md`, and `AGENTS.md` each link it, `copier.yml` excludes it on `copier update`, `decisions.read` still returns only ADR 0001, `sources.check` reports no missing source, and `misplaced_documents` reports no misplaced document

### Requirement: Fresh copies ship the piloted off-the-shelf verification stack

A repository made from the Copier starter template (`template/`) SHALL ship the portable off-the-shelf verification stack alongside its `<3s` `lefthook.yml`, `docs/decisions/DECISIONS.md`, and `lockstep.yaml`: `ruff` (`ruff>=0.11` in dev dependencies and `[tool.ruff]` in `pyproject.toml`), `import-linter` invoked with `--no-cache`, Astral `ty` (`[tool.ty.src]` and `typecheck-fast` Makefile target failing closed with an install hint when neither `ty` nor `uvx` is available), `ast-grep` (`sgconfig.yml`, `rules/ast-grep/no-bare-except.yml`, `rules/ast-grep/no-subprocess-shell-true.yml` using the generalized AST `kind: call` + `keyword_argument` matcher, and `lint-ast` Makefile target failing closed with an install hint when neither `ast-grep` nor `uvx` is available), and diff-scoped `mutmut` (`[tool.mutmut]` plus optional `mutation` extra in `pyproject.toml`, `mutation-diff` Makefile target, and `mutants/` + `.mutmut-cache` in `.gitignore`), with zero owner-specific or machine-bound strings when rendered with defaults.

Source: inferred by agent (consolidates the piloted off-the-shelf verification stack — ruff, import-linter --no-cache, ty, ast-grep, and diff-scoped mutmut — into the portable Copier starter template).

#### Scenario: Fresh copy includes ty, ast-grep rules, ruff, import-linter no-cache, and diff-scoped mutmut

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `Makefile`, `pyproject.toml`, `sgconfig.yml`, `rules/ast-grep/`, `.gitignore`, `lefthook.yml`, and `docs/decisions/DECISIONS.md` are inspected
- **THEN** `Makefile` wires `ruff check`, `lint-imports --no-cache`, `typecheck-fast`, `lint-ast`, and diff-scoped `mutation-diff`, `pyproject.toml` configures `ruff`, `[tool.ty.src]`, and `[tool.mutmut]`, `sgconfig.yml` points to `rules/ast-grep`, both `ast-grep` rules exist with generalized `kind: call` + `keyword_argument` matching for `shell=True`, `.gitignore` ignores `mutants/` and `.mutmut-cache`, `<3s` `lefthook.yml` and `DECISIONS.md` remain intact, and zero owner-specific or machine-bound strings appear

#### Scenario: Rendered ast-grep rules flag bare except and generalized shell-true calls

- **GIVEN** a fresh repository rendered from `template/` with `ast-grep` available
- **WHEN** `ast-grep scan` runs on the clean starter package and then on a module containing bare `except:` and an aliased `run("echo hi", shell=True)` call
- **THEN** the clean starter passes with exit 0 and the violating module fails non-zero reporting both `no-bare-except` and `no-subprocess-shell-true`

#### Scenario: Typecheck-fast and lint-ast fail closed with install hints when tools are absent

- **GIVEN** a fresh repository rendered from `template/` invoked with a `PATH` lacking `ty`, `ast-grep`, and `uvx`
- **WHEN** `make typecheck-fast` and `make lint-ast` run
- **THEN** both fail closed with non-zero exit status and print clear install instructions naming `uv tool install ty` and `uv tool install ast-grep-cli`

### Requirement: Hook lifecycle telemetry records client, latency, refresh, session-start, and aggregates cross-repo summaries

`lockstep-hook`, `lockstep refresh --client`, and `lockstep session-start --client` SHALL append one JSON line per invocation to the repository's daily `hook-<YYYY-MM-DD>.jsonl` log (`$LOCKSTEP_LOG_DIR`, else `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repo>/`) through shared helper `src/lockstep/telemetry.py`, recording `event` (`pre_tool`, `post_refresh`, or `session_start`), `client`, and non-negative integer `elapsed_ms` alongside `pre_tool` decision fields, `post_refresh` `outcome` (`rewrote`, `noop`, `error`) plus `rewrote`/`rewrote_count`, and `session_start` `outcome` (`emitted`, `empty`, `error`) plus `context_bytes`. Write failures SHALL never fail or block a hook. `lockstep telemetry [--days 7] [--state-dir DIR] [--ship-log-dir DIR] [--json]` (dispatched lazily by `lockstep.cli:cli` without importing legacy `agentic_engineering_system`) SHALL aggregate hook events across repositories (treating older rows lacking `event` or `client` as `pre_tool` and `unknown`) alongside existing `ship` `planning-verdicts/<YYYY-MM-DD>.jsonl` records, printing a summary table (or JSON) ending with `RESULT telemetry repos=<n> hook_events=<m> gate_verdicts=<k> exit=0`.

Source: Brian, 2026-12-07, "yes observability and hygiene" (after identifying missing `client`, `elapsed_ms`, `PostToolUse`/`SessionStart` logging, and cross-repo dogfood aggregation).

#### Scenario: PreToolUse, PostToolUse refresh, and SessionStart log client, event, and latency

- **GIVEN** a repository with `lockstep.yaml`, `generated_wiki: true`, and `LOCKSTEP_LOG_DIR` pointing to a temporary folder
- **WHEN** `lockstep-hook --client codex`, `lockstep refresh --client codex`, and `lockstep session-start --client codex` run against it
- **THEN** `hook-<today>.jsonl` contains one `pre_tool` row, one `post_refresh` row with `outcome` and `rewrote_count`, and one `session_start` row with `outcome` and `context_bytes`, each carrying `client: "codex"` and integer `elapsed_ms >= 0`

#### Scenario: Lockstep telemetry summarizes hook events and ship gate verdicts across repositories

- **GIVEN** two repository hook logs under `--state-dir` and one `planning-verdicts/<today>.jsonl` file under `--ship-log-dir` holding `intent check` pass and warn rows
- **WHEN** `lockstep telemetry --days 7` runs in plain mode and with `--json`
- **THEN** both outputs report per-repository `pre_tool`, `post_refresh`, and `session_start` counts, client counts, latency stats, and `ship` gate verdict counts, and plain mode ends with `RESULT telemetry repos=2 hook_events=<m> gate_verdicts=<k> exit=0`

#### Scenario: Legacy hook logs without event or client fields are summarized cleanly

- **GIVEN** a legacy `hook-<today>.jsonl` row containing only `at`, `decision`, and `why` (no `event`, `client`, or `elapsed_ms`)
- **WHEN** `lockstep telemetry --days 7 --json` reads it
- **THEN** the row is counted under `pre_tool` and client `unknown` without raising an error

#### Scenario: Telemetry write errors never fail a hook and lockstep.cli dispatches lazily

- **GIVEN** `LOCKSTEP_LOG_DIR` pointing at a regular file path where appending fails with `OSError`, and a fresh Python process importing `lockstep.cli`
- **WHEN** `lockstep session-start --client claude` and `lockstep refresh --client claude` run, and `lockstep.cli` is inspected
- **THEN** both hooks still exit 0 with valid output and `lockstep.cli` exposes `telemetry` without importing `agentic_engineering_system`

### Requirement: Fresh template AGENTS.md seeds Core Model and auto-synced OpenSpec index

`template/AGENTS.md.jinja` SHALL include a compact `## Core Model` section (10–25 lines covering core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start -->` ... `<!-- lockstep:specs:end -->` markers for the auto-synced OpenSpec capability index) directly above a `## UI Object Model` section, containing zero owner-specific references when `code2_workspace` is `false` and keeping the rendered `AGENTS.md` within the `12,000`-byte root instruction budget (`lockstep check instructions`), and `template/Makefile.jinja` SHALL run `lockstep check core-model --base origin/main` in its `check` target.

Source: Brian, 2026-12-07: "ok i guess i am very concenre dhtat i had to clairfy this across multipel chat turns ... i want a gnerlaized solution to the root failure mode that works for all isntances in all repos/proejcts" (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Fresh copy AGENTS.md includes Core Model above UI Object Model and lockstep specs markers

- **GIVEN** the Copier starter template rendered with its defaults
- **WHEN** `AGENTS.md` and `Makefile` are read and `lockstep check instructions` and `lockstep check project --check` run on the copy
- **THEN** `AGENTS.md` contains `## Core Model` directly above `## UI Object Model`, contains `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` enclosing the starter `core` spec entry, has no machine-bound owner mentions, stays under 12,000 bytes, passes `lockstep check instructions`, and `Makefile` runs `lockstep check core-model --base origin/main`

### Requirement: Only lockstep.yaml sets whether an unplanned file is refused or warned about

The edit hook SHALL refuse a write to a file under a governed folder that no `layout:` row names when the
guard mode is `block`, or when it is `warn` and the file matches a `fixed:` glob. In other `warn` cases it
SHALL allow the write with warning context and log `would_block`. In `off` it SHALL skip edit and shell
guard checks, including fixed-file checks. The guard mode SHALL come only from
`guard.mode` in `lockstep.yaml`, then `warn`; no environment variable (including the retired `PCW_MODE`) SHALL change it. Each accepts `block`, `warn` or `off`; bare YAML `true`
means block and `false` means off. The hook SHALL use block on invalid input. The side-file check SHALL name an invalid `guard.mode`. In a fresh template copy (where `layout:` is opt-in and absent by default), the edit hook SHALL refuse direct writes to `generated/` and allow normal `.py` files without blocking mid-turn.

Source: Brian, 2026-12-10 ("i want all fo thee done"): renamed from "An unplanned file is refused where the plan marks it fixed and warned about elsewhere" when the `PCW_MODE` override was removed. Earlier source: Brian, 2026-11-07, decision D7; narrow layout-free template default approved by Brian, 2026-12-02 (`/grill-me` and `/goal`). Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: A governed file outside every fixed glob is warned about

- **GIVEN** a governed folder with no `fixed:` glob over it and no `guard.mode`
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

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}` and no `fixed:` glob
- **WHEN** an agent writes a governed file no layout row names
- **THEN** the edit hook refuses it, and with `guard: {mode: warn}` instead the write goes through with the warning

#### Scenario: An environment variable does not change the guard mode

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}` and a `PCW_MODE` environment variable set to `off`, `warn`, `block` or another value
- **WHEN** an agent writes an unplanned governed file by an edit or a shell command
- **THEN** the edit hook refuses it, and with `guard: {mode: warn}` instead the write goes through with the warning, whatever `PCW_MODE` says

#### Scenario: An unknown guard mode refuses and is reported

- **GIVEN** `lockstep.yaml` with `guard: {mode: strict}`
- **WHEN** an agent writes an unplanned governed file, and `python -m lockstep.unplanned_files` runs
- **THEN** the edit hook refuses the write and the check names `guard.mode` and the value `strict`

#### Scenario: Off skips a fixed-file edit and shell write

- **GIVEN** a governed file covered by a fixed glob and no layout row for it
- **WHEN** the agent tries an edit and a shell write with `guard.mode: off`
- **THEN** the guard returns no decision, context or log for either call
