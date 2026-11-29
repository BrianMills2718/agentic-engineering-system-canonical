"""`lockstep record`: run a command and keep each file version its run saves, for `lockstep replay --store`.

The store holds copies of every watched file, secrets included, so it stays on this machine.

[[[cog import lockstep.cogtext as c; c.docstring("src:lockstep:record.py", indent=0)]]]
Plan (generated from lockstep.yaml layout and OpenSpec; edit the spec or the layout row, not this text):

Implements: lockstep-guard/a-command-s-file-changes-are-recorded-for-replay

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

Tested by: tests/lockstep/test_record.py

Declares (typed signatures, from the plan):
  main(argv: list[str] | None = None) -> int
[[[end]]]

Implements: lockstep-guard/a-command-s-file-changes-are-recorded-for-replay

Requirement text (generated):
    lockstep-guard/a-command-s-file-changes-are-recorded-for-replay: `lockstep record --store DIR
        [--watch PATH] [--every S] -- COMMAND [ARG...]` SHALL run the command with the terminal's
        input and output, and save into `DIR` each version of each regular file under `PATH`
        (default: the current folder) that it sees: when the command starts, every `S` seconds
        (default 0.5) while it runs, and once after it exits. It then stops and exits with the
        command's status. A version is stored as `blobs/<sha256>` and listed in `timeline.jsonl` as
        `{t, path, sha, op}`, where `op` is `initial`, `create`, `modify` or `delete`, the format
        `lockstep replay --store` reads. Folders of tool output (`.git`, `node_modules`, `.venv`,
        caches, `site`) and symbolic links are left out, and a file over 2 MB is listed with a note
        in place of its content. A file rewritten with the same size and time is seen; a file in a
        folder that cannot be read is not listed as deleted. The saved contents are readable by
        their owner only. A save that fails while the command runs is reported, and the command is
        still waited for and its status returned. A store inside the watched folder, or one that
        already holds a recording, SHALL be refused with exit status 2 before the command runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "site"}
MAX_BYTES = 2_000_000
UNSTORED = b"(file larger than 2 MB, not stored)"


Mark = tuple[int, int, int, int]  # size, modification time, change time, inode


def _scan(root: Path) -> tuple[dict[str, Mark], list[str]]:
    """Each regular file under `root` with its mark, and the paths that could not be looked into. Symbolic links
    are not followed."""
    found: dict[str, Mark] = {}
    hidden: list[str] = []

    def unseen(path: str | Path) -> None:
        hidden.append(Path(path).relative_to(root).as_posix())

    def failed(error: OSError) -> None:
        if not isinstance(error, FileNotFoundError):
            unseen(error.filename)

    for folder, dirs, names in os.walk(root, onerror=failed):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in names:
            path = Path(folder, name)
            try:
                info = path.lstat()
            except OSError as error:
                if not isinstance(error, FileNotFoundError):
                    unseen(path)
                continue
            if stat.S_ISREG(info.st_mode):
                found[path.relative_to(root).as_posix()] = (
                    info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)
    return found, hidden


class _Recorder:
    def __init__(self, root: Path, store: Path) -> None:
        self.root = root
        self.blobs = store / "blobs"
        store.mkdir(parents=True, exist_ok=True)
        self.blobs.mkdir(mode=0o700, exist_ok=True)
        self.blobs.chmod(0o700)
        self.timeline = store / "timeline.jsonl"
        self.known: dict[str, Mark] = {}
        self.shas: dict[str, str] = {}
        self.first = True
        self.failed = False

    def _keep(self, data: bytes) -> str:
        sha = hashlib.sha256(data).hexdigest()
        blob = self.blobs / sha
        if not blob.exists():
            partial = self.blobs / f"{sha}.partial"
            partial.write_bytes(data)
            partial.replace(blob)  # a blob that exists is always whole
        return sha

    def look(self) -> None:
        """Save every version that differs from the last look."""
        (now, hidden), t, rows = _scan(self.root), time.time(), []
        shas = dict(self.shas)
        for rel, mark in self.known.items():
            if rel not in now and any(h == "." or rel == h or rel.startswith(h + "/") for h in hidden):
                now[rel] = mark  # not seen is not deleted
        for rel, mark in list(now.items()):
            if self.known.get(rel) == mark:
                continue
            try:
                data = (self.root / rel).read_bytes() if mark[0] <= MAX_BYTES else UNSTORED
            except OSError:  # gone or unreadable just now: forget the new mark so the next look tries again
                if rel in self.known:
                    now[rel] = self.known[rel]
                else:
                    del now[rel]
                continue
            sha = self._keep(data)
            if shas.get(rel) == sha and mark[0] <= MAX_BYTES:
                continue  # touched, not changed
            shas[rel] = sha
            op = "initial" if self.first else "modify" if rel in self.known else "create"
            rows.append({"t": t, "path": rel, "sha": sha, "op": op})
        for rel in self.known:
            if rel not in now:
                shas.pop(rel, None)
                rows.append({"t": t, "path": rel, "sha": None, "op": "delete"})
        with self.timeline.open("a", encoding="utf-8") as out:
            out.writelines(json.dumps(row) + "\n" for row in rows)
        self.known, self.shas, self.first = now, shas, False

    def look_and_report(self) -> None:
        """`look` while the command runs: a failure is said once and tried again, never raised."""
        try:
            self.look()
        except OSError as error:
            if not self.failed:
                print(f"\nlockstep record: could not save, the recording has gaps: {error}", file=sys.stderr)
            self.failed = True


def _run(command: list[str], recorder: _Recorder, every: float) -> int:
    try:
        recorder.look()
    except OSError as error:
        print(f"lockstep record: could not save, the command was not run: {error}", file=sys.stderr)
        return 2
    child: subprocess.Popen[bytes] | None = None
    early: list[int] = []

    def pass_on(number: int, _frame: object) -> None:
        if child is None:
            early.append(number)
        else:
            child.send_signal(number)

    # Ctrl-C reaches the command from the terminal; this process stays to save what the command wrote. A handler,
    # not SIG_IGN, because an ignored signal would be inherited by the command.
    signal.signal(signal.SIGINT, lambda *_: None)
    signal.signal(signal.SIGTERM, pass_on)
    signal.signal(signal.SIGHUP, pass_on)
    try:
        child = subprocess.Popen(command)
    except OSError as error:
        print(f"lockstep record: cannot run {command[0]}: {error}", file=sys.stderr)
        return 127
    for number in early:
        child.send_signal(number)
    while child.poll() is None:
        try:
            child.wait(timeout=every)
        except subprocess.TimeoutExpired:
            recorder.look_and_report()
    recorder.look_and_report()
    return child.returncode if child.returncode >= 0 else 128 - child.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lockstep record", usage="lockstep record --store DIR [--watch PATH] [--every S] -- COMMAND [ARG...]",
        description="Run a command and save each file version under the watched folder, for lockstep replay --store.")
    parser.add_argument("--store", type=Path, required=True, help="where to keep the versions; holds file contents")
    parser.add_argument("--watch", type=Path, default=Path("."), help="folder to record (default: this one)")
    parser.add_argument("--every", type=float, default=0.5, help="seconds between looks (default 0.5)")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    watch, store = args.watch.resolve(), args.store.resolve()
    if not command:
        parser.error("no command to run")
    if not args.every > 0:
        parser.error("--every must be above 0")
    if not watch.is_dir():
        parser.error(f"not a folder: {watch}")
    if store.is_relative_to(watch):
        parser.error(f"the store {store} is inside the watched folder {watch}")
    if (store / "timeline.jsonl").exists():
        parser.error(f"the store {store} already holds a recording; name a new one")
    return _run(command, _Recorder(watch, store), args.every)
