## ADDED Requirements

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
