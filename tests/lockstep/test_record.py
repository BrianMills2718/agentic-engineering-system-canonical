"""`lockstep record`: each file version a command's run saves, in the store `lockstep replay` reads."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep.replay import _changes

UNSTORED = b"(file larger than 2 MB, not stored)"


LOCKSTEP = (sys.executable, "-c", "from lockstep.check import cli; raise SystemExit(cli())", "record")


def record(watch: Path, store: Path, *command: str) -> int:
    """Run `lockstep record` as a user does, around a command started in the watched folder."""
    return subprocess.run(
        [*LOCKSTEP, "--store", str(store), "--every", "0.05", "--", *command],
        cwd=watch, timeout=60, check=False).returncode


def py(script: str) -> tuple[str, str, str]:
    return sys.executable, "-c", script


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    watch = tmp_path / "work"
    watch.mkdir()
    return watch, tmp_path / "store"


@pytest.mark.req("lockstep-guard/a-file-written-by-a-shell-command-is-in-the-replay-s-versions")
def test_a_file_a_shell_command_writes_reaches_the_replay(dirs):
    watch, store = dirs
    assert record(watch, store, "sh", "-c", "echo hello > made.txt") == 0
    rows = [c for c in _changes(store) if c["path"] == "made.txt"]
    assert [c["op"] for c in rows] == ["create"]
    assert (store / "blobs" / rows[0]["sha"]).read_bytes() == b"hello\n"


@pytest.mark.req("lockstep-guard/changes-deletions-and-earlier-files-are-listed")
def test_changes_deletions_and_what_is_left_out(dirs):
    watch, store = dirs
    (watch / "kept.txt").write_text("one")
    (watch / "gone.txt").write_text("two")
    (watch / "node_modules").mkdir()
    (watch / "node_modules/dep.js").write_text("x")
    outside = watch.parent / "outside.txt"
    outside.write_text("not watched")
    (watch / "link.txt").symlink_to(outside)
    script = ("from pathlib import Path; Path('kept.txt').write_text('changed'); Path('gone.txt').unlink(); "
              "Path('big.bin').write_bytes(b'x' * 2_000_001)")
    assert record(watch, store, *py(script)) == 0
    changes = _changes(store)
    ops: dict[str, list[str]] = {}
    for c in changes:
        ops.setdefault(c["path"], []).append(c["op"])
    assert ops == {"kept.txt": ["initial", "modify"], "gone.txt": ["initial", "delete"], "big.bin": ["create"]}
    big = next(c for c in changes if c["path"] == "big.bin")
    assert (store / "blobs" / big["sha"]).read_bytes() == UNSTORED
    lines = (store / "timeline.jsonl").read_text().splitlines()
    assert all(set(json.loads(x)) == {"t", "path", "sha", "op"} for x in lines)
    first = next(c for c in changes if c["path"] == "kept.txt")
    assert first["sha"] == hashlib.sha256(b"one").hexdigest()


@pytest.mark.req("lockstep-guard/the-command-s-exit-status-is-kept")
def test_the_exit_status_is_kept_and_the_last_write_saved(dirs):
    watch, store = dirs
    assert record(watch, store, *py("open('last.txt', 'w').write('z'); raise SystemExit(3)")) == 3
    assert [c["path"] for c in _changes(store)] == ["last.txt"]


@pytest.mark.req("lockstep-guard/a-store-inside-the-watched-folder-is-refused")
def test_a_store_inside_the_watched_folder_is_refused(dirs):
    watch, _ = dirs
    done = subprocess.run(
        [*LOCKSTEP, "--store", str(watch / "store"), "--",
         *py("open('ran.txt', 'w').write('x')")], cwd=watch, timeout=60, check=False, capture_output=True, text=True)
    assert done.returncode == 2
    assert "inside the watched folder" in done.stderr
    assert not (watch / "ran.txt").exists()
    assert not (watch / "store").exists()
