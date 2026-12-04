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
    (watch / ".cache").mkdir()
    (watch / ".cache/uv.bin").write_text("x")
    outside = watch.parent / "outside.txt"
    outside.write_text("not watched")
    (watch / "link.txt").symlink_to(outside)
    script = (f"import os; from pathlib import Path; Path('kept.txt').write_text('changed'); Path('gone.txt').unlink(); "
              f"tmp = Path({str(watch.parent / 'big.tmp')!r}); tmp.write_bytes(b'x' * 2_000_001); os.replace(tmp, 'big.bin')")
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


@pytest.mark.req("lockstep-guard/changes-deletions-and-earlier-files-are-listed")
def test_a_rewrite_that_keeps_size_and_time_is_seen_and_an_unreadable_folder_is_not_a_deletion(dirs):
    watch, store = dirs
    (watch / "same.txt").write_text("aaa")
    (watch / "shut").mkdir()
    (watch / "shut/q.txt").write_text("q")
    script = ("import os; from pathlib import Path; p = Path('same.txt'); at = p.stat().st_mtime_ns; "
              "p.write_text('bbb'); os.utime(p, ns=(at, at)); os.chmod('shut', 0)")
    try:
        assert record(watch, store, *py(script)) == 0
    finally:
        (watch / "shut").chmod(0o700)
    ops = {(c["path"], c["op"]) for c in _changes(store)}
    assert ops == {("same.txt", "initial"), ("same.txt", "modify"), ("shut/q.txt", "initial")}
    assert (store / "blobs").stat().st_mode & 0o077 == 0


@pytest.mark.req("lockstep-guard/the-command-s-exit-status-is-kept")
def test_a_save_that_fails_mid_run_is_reported_and_the_command_is_still_waited_for(dirs):
    watch, store = dirs
    script = (f"import os, time; from pathlib import Path; os.chmod({str(store / 'blobs')!r}, 0o500); "
              "Path('x').write_text('hi'); time.sleep(0.5); Path('late').write_text('l'); raise SystemExit(3)")
    done = subprocess.run([*LOCKSTEP, "--store", str(store), "--every", "0.05", "--", *py(script)],
                          cwd=watch, timeout=60, check=False, capture_output=True, text=True)
    (store / "blobs").chmod(0o700)
    assert done.returncode == 3
    assert (watch / "late").exists()
    assert "could not save" in done.stderr
    assert "Traceback" not in done.stderr


@pytest.mark.req("lockstep-guard/a-store-inside-the-watched-folder-is-refused")
def test_a_store_that_already_holds_a_recording_is_refused(dirs):
    watch, store = dirs
    assert record(watch, store, *py("pass")) == 0
    assert record(watch, store, *py("open('ran.txt', 'w').write('x')")) == 2
    assert not (watch / "ran.txt").exists()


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
