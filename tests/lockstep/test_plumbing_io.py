"""Direct unit tests for centralized plumbing: config_io, markdown_io, and receipt_io."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from lockstep.contracts import ConfigError
from lockstep.plumbing import config_io, markdown_io, receipt_io


def test_config_io_caches_isolated_copies_and_reads_refs(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks:\n  docs: block\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], check=True)

    first = config_io.load_lockstep_yaml(repo)
    assert first is not None and first["checks"]["docs"] == "block"
    first["checks"]["docs"] = "off"  # mutating returned dict must not poison cache
    second = config_io.load_lockstep_yaml(repo)
    assert second is not None and second["checks"]["docs"] == "block"

    # Working tree edit does not change committed HEAD snapshot.
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks:\n  docs: warn\n", encoding="utf-8")
    assert config_io.load_lockstep_yaml(repo)["checks"]["docs"] == "warn"
    assert config_io.load_lockstep_yaml(repo, ref="HEAD")["checks"]["docs"] == "block"

    with pytest.raises(ConfigError):
        config_io.parse_yaml_mapping("- just-a-list\n", "lockstep.yaml")
    with pytest.raises(ValueError):
        config_io.parse_yaml_mapping(":\n  - [\n", "lockstep.yaml", error_cls=ValueError)


def test_markdown_io_front_matter_purpose_and_heading():
    doc = "---\ntitle: Demo\ndescription: Short desc.\n---\n# Top Heading\n\n## Purpose\n\nPlain purpose line.\n\n## Next\n"
    assert markdown_io.parse_front_matter(doc) == {"title": "Demo", "description": "Short desc."}
    assert markdown_io.strip_front_matter(doc).startswith("# Top Heading")
    assert markdown_io.extract_purpose(doc) == "Plain purpose line."
    assert markdown_io.first_heading(doc) == "Top Heading"
    assert markdown_io.extract_purpose("## Purpose\nTBD later\n") == ""
    assert markdown_io.parse_front_matter("No front matter") is None
    with pytest.raises(ValueError, match="needs YAML front matter"):
        markdown_io.parse_front_matter("No front matter", strict=True, label="doc.md")
    with pytest.raises(ValueError, match="unclosed YAML front matter"):
        markdown_io.parse_front_matter("---\ntitle: Oops\n", strict=True, label="doc.md")


def test_receipt_io_origin_and_jsonl_roundtrip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SHIP_STATE_DIR", str(tmp_path / "state"))
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", "https://user:secret@github.com/org/repo.git"], check=True)
    assert receipt_io.repo_origin(repo) == "https://github.com/org/repo.git"

    receipt_io.append_receipt("demo.jsonl", {"origin": "https://github.com/org/repo.git", "kind": "read", "sha": "abc"})
    receipt_io.append_receipt("demo.jsonl", {"origin": "https://github.com/org/other.git", "kind": "read", "sha": "def"}, utc=True)
    # Inject corrupt JSON line to verify graceful resilience.
    with receipt_io.receipt_path("demo.jsonl").open("a", encoding="utf-8") as fh:
        fh.write("{not-json\n")
    rows = receipt_io.read_receipts("demo.jsonl", origin="https://github.com/org/repo.git", kind="read")
    assert len(rows) == 1 and rows[0]["sha"] == "abc" and "time" in rows[0]


def test_check_specs_registry_is_unique_and_consistent():
    from lockstep.plumbing.checks_config import CHECK_NAMES, CHECK_SPECS, DEFAULT_OFF, DEFAULT_WARN, LEAN_ON, PRE_PUSH_CHECKS

    names = [spec.name for spec in CHECK_SPECS]
    assert len(names) == len(set(names))
    assert tuple(names) == CHECK_NAMES
    assert LEAN_ON == frozenset(s.name for s in CHECK_SPECS if s.lean_on)
    assert DEFAULT_OFF == tuple(s.name for s in CHECK_SPECS if s.full_default == "off")
    assert DEFAULT_WARN == tuple(s.name for s in CHECK_SPECS if s.full_default == "warn")
    assert PRE_PUSH_CHECKS == tuple(s.name for s in CHECK_SPECS if s.pre_push)


def test_markdown_front_matter_strips_utf8_bom() -> None:
    from lockstep.plumbing.markdown_io import parse_front_matter, strip_front_matter

    raw = "\ufeff---\ndescription: BOM doc\nstatus: current\n---\n\n# Heading\n"
    meta = parse_front_matter(raw)
    assert meta == {"description": "BOM doc", "status": "current"}
    assert strip_front_matter(raw).strip() == "# Heading"


def test_verify_changed_test_targets_uses_ast_reverse_dep_closure_with_safe_fallback(tmp_path: Path) -> None:
    import subprocess
    from lockstep.verify import _changed_test_targets

    repo = tmp_path / "revdep"
    for rel, text in (
        ("src/pkg/__init__.py", ""),
        ("src/pkg/leaf.py", "def val(): return 1\n"),
        ("src/pkg/mid.py", "from pkg.leaf import val\ndef doubled(): return val() * 2\n"),
        ("src/pkg/orphan.py", "def lonely(): return 0\n"),
        ("tests/test_mid.py", "from pkg.mid import doubled\ndef test_d(): assert doubled() == 2\n"),
        ("tests/test_other.py", "def test_o(): assert True\n"),
    ):
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "base"], check=True)

    # Editing leaf.py transitively selects tests/test_mid.py (via mid.py) and excludes unrelated tests/test_other.py.
    (repo / "src/pkg/leaf.py").write_text("def val(): return 2\n", encoding="utf-8")
    targets = _changed_test_targets(repo, "HEAD")
    assert "tests/test_mid.py" in targets and "tests/test_other.py" not in targets

    # Editing an unreferenced src module falls back safely to [] (full suite).
    (repo / "src/pkg/orphan.py").write_text("def lonely(): return 1\n", encoding="utf-8")
    assert _changed_test_targets(repo, "HEAD") == []


