"""The legacy-file list is read from `.aes/legacy_baseline.json`, in the tree or as committed at a revision."""

import json
from pathlib import Path

import pytest

from lockstep_support import sh
from lockstep.aes_bridge import legacy_files

REL = ".aes/legacy_baseline.json"


def _write(root: Path, files) -> None:
    (root / ".aes").mkdir(exist_ok=True)
    (root / REL).write_text(json.dumps({"files": files}, ensure_ascii=False), encoding="utf-8")


@pytest.mark.req("lockstep-checks/an-aes-plan-repository-s-checks-still-run", existing=True)
def test_legacy_files_come_from_the_baseline_file_in_the_tree(tmp_path):
    _write(tmp_path, ["a.py", "b/c.py"])
    assert legacy_files(tmp_path) == {"a.py", "b/c.py"}


def test_no_baseline_or_no_files_means_no_legacy_files(tmp_path):
    assert legacy_files(tmp_path) == set()
    _write(tmp_path, None)
    assert legacy_files(tmp_path) == set()
    _write(tmp_path, [])
    assert legacy_files(tmp_path) == set()


def test_the_baseline_is_opened_as_utf8_by_name(tmp_path, monkeypatch):
    _write(tmp_path, ["dé–f.py"])
    seen = []
    real = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (seen.append((a, k)), real(self, *a, **k))[1])
    assert legacy_files(tmp_path) == {"dé–f.py"}
    assert seen == [((), {"encoding": "utf-8"})]


def test_with_a_base_the_list_is_the_committed_one(tmp_path):
    _write(tmp_path, ["old.py"])
    sh("git init -q -b main && git add -A && git commit -q -m base", tmp_path)
    _write(tmp_path, ["old.py", "new.py"])  # the change tries to add its own file to the list
    assert legacy_files(tmp_path) == {"old.py", "new.py"}
    assert legacy_files(tmp_path, base="HEAD") == {"old.py"}
    (tmp_path / REL).unlink()
    assert legacy_files(tmp_path) == set()
    assert legacy_files(tmp_path, base="HEAD") == {"old.py"}
