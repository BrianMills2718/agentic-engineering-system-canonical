"""Tests for once-per-session per-file context handover (`src/lockstep/guard_domain/file_brief.py`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from lockstep.checks_domain.check_show import parts
from lockstep.guard_domain import edit_guard
from lockstep.guard_domain.file_brief import MAX_BRIEF_BYTES
from lockstep.plumbing.hook_clients import format_client_result, normalize_antigravity
from lockstep.plumbing.side_file import side_file_problems


def _setup_repo(tmp_path: Path, *, file_brief: str = "on") -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "main"], check=True)
    (root / "lockstep.yaml").write_text(
        f"schema: lockstep.side.v1\nprofile: lean\nguard:\n  mode: warn\n  derived_targets: block\n  file_brief: {file_brief}\n",
        encoding="utf-8",
    )
    (root / "docs" / "decisions").mkdir(parents=True)
    (root / "docs" / "decisions" / "DECISIONS.md").write_text(
        "# Decisions\n\n## Accepted Decisions\n\n"
        "### 2026-12-27 — Use single gateway for app parsing\n\n"
        "- Status: accepted\n"
        "- Governs: src/app.py\n"
        "- Source: Brian, 2026-12-27\n\nKeep parsing behind one gateway.\n\n"
        "### 2026-12-20 — Old superseded rule\n\n"
        "- Status: superseded by 2026-12-27\n"
        "- Governs: src/app.py\n"
        "- Source: Brian, 2026-12-20\n\nRetired.\n",
        encoding="utf-8",
    )
    (root / "openspec" / "specs" / "app").mkdir(parents=True)
    (root / "openspec" / "specs" / "app" / "spec.md").write_text(
        "# app Specification\n\n## Purpose\n\nApp.\n\n## Requirements\n\n"
        "### Requirement: Parse input through one gateway\n\n"
        "SHALL parse via one gateway.\n\nSource: Brian, 2026-12-27\n",
        encoding="utf-8",
    )
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text(
        '"""App module.\n\nImplements: app/parse-input-through-one-gateway\n"""\nX = 1\n',
        encoding="utf-8",
    )
    (root / "src" / "plain.py").write_text('"""Ungoverned helper."""\nY = 2\n', encoding="utf-8")
    (root / "docs" / "INDEX.md").write_text("# Index\n", encoding="utf-8")
    return root


@pytest.mark.req("file-brief/first-allowed-edit-emits-capped-brief-once-per-session-skips-unrelated-or-denied-edits-and-preserves-antigravity-session-id")
def test_file_brief_emits_once_per_session_respects_cap_and_denials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))
    root = _setup_repo(tmp_path, file_brief="on")

    # Config validation accepts on/off/true/false, rejects warn/block, keeps context_handover retired, surfaces in status --parts.
    assert side_file_problems(root, {}) == []
    assert any(p.part == "guard.file_brief" and p.mode == "on" for p in parts(root))
    bad_root = _setup_repo(tmp_path / "bad", file_brief="block")
    assert any("guard.file_brief" in p for p in side_file_problems(bad_root, {}))

    # Denied multi-file apply_patch (src/app.py + docs/INDEX.md) denies AND does NOT burn dedupe state for src/app.py!
    denied_call = {
        "cwd": str(root),
        "session_id": "sess-1",
        "tool_name": "apply_patch",
        "tool_input": {
            "patch": (
                "*** Begin Patch\n"
                "*** Update File: src/app.py\n@@\n-X = 1\n+X = 9\n"
                "*** Update File: docs/INDEX.md\n@@\n-# Index\n+# Hacked\n"
                "*** End Patch\n"
            ),
        },
    }
    denied = edit_guard.decide(denied_call)
    assert denied is not None and denied["hookSpecificOutput"]["permissionDecision"] == "deny"

    # First allowed edit to src/app.py in sess-1 emits capped brief (active decision + req title, excluding superseded).
    edit_call = {
        "cwd": str(root),
        "session_id": "sess-1",
        "tool_name": "Edit",
        "tool_input": {"file_path": str(root / "src/app.py"), "old_string": "X = 1", "new_string": "X = 2"},
    }
    first = edit_guard.decide(edit_call)
    assert first is not None
    brief = first["hookSpecificOutput"]["additionalContext"]
    assert len(brief.encode("utf-8")) <= MAX_BRIEF_BYTES
    assert "Use single gateway for app parsing" in brief
    assert "Parse input through one gateway" in brief
    assert "Old superseded rule" not in brief
    # Claude formatting strips permissionDecision on allow (handing-over-text-never-approves-an-edit).
    claude_out = format_client_result("claude", first)
    assert claude_out is not None and "permissionDecision" not in claude_out["hookSpecificOutput"]

    # Second allowed edit in the SAME session is deduped (returns None).
    assert edit_guard.decide(edit_call) is None

    # New session emits brief once again.
    second_sess = edit_guard.decide({**edit_call, "session_id": "sess-2"})
    assert second_sess is not None and "Use single gateway" in second_sess["hookSpecificOutput"]["additionalContext"]
    assert edit_guard.decide({**edit_call, "session_id": "sess-2"}) is None

    # Ungoverned file emits nothing.
    plain_call = {
        "cwd": str(root),
        "session_id": "sess-3",
        "tool_name": "Edit",
        "tool_input": {"file_path": str(root / "src/plain.py"), "old_string": "Y = 2", "new_string": "Y = 3"},
    }
    assert edit_guard.decide(plain_call) is None

    # Antigravity payload preserves sessionId and conversationId for per-session dedupe and formats cleanly.
    ag_payload = {
        "cwd": str(root),
        "sessionId": "ag-session-9",
        "toolCall": {"id": "c1", "name": "edit_file", "args": {"Path": str(root / "src/app.py"), "Target": "X = 1", "Replacement": "X = 2"}},
    }
    ag_norm = normalize_antigravity(ag_payload)
    assert ag_norm["session_id"] == "ag-session-9"
    ag_conv = normalize_antigravity({
        "cwd": str(root),
        "conversationId": "ag-conv-42",
        "toolCall": {"id": "c2", "name": "edit_file", "args": {"Path": str(root / "src/app.py"), "Target": "X = 1", "Replacement": "X = 2"}},
    })
    assert ag_conv["session_id"] == "ag-conv-42"
    ag_first = edit_guard.decide(ag_conv)
    assert ag_first is not None
    ag_fmt = format_client_result("antigravity", ag_first)
    assert ag_fmt is not None and ag_fmt["decision"] == "allow" and "Use single gateway" in ag_fmt["reason"]
    assert edit_guard.decide(ag_conv) is None

    # Disabled (off) emits nothing even on a governed file.
    off_root = _setup_repo(tmp_path / "off", file_brief="off")
    off_call = {
        "cwd": str(off_root),
        "session_id": "sess-off",
        "tool_name": "Edit",
        "tool_input": {"file_path": str(off_root / "src/app.py"), "old_string": "X = 1", "new_string": "X = 2"},
    }
    assert edit_guard.decide(off_call) is None

    # Verify JSON serialization of dedupe state stays valid and bounded.
    seen_file = next((tmp_path / "logs").rglob("file-brief-seen.json"))
    assert isinstance(json.loads(seen_file.read_text(encoding="utf-8")), list)


@pytest.mark.req("file-brief/file-context-follows-current-rules-across-formats")
def test_brief_follows_rules_across_formats_and_same_session_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from lockstep.guard_domain.file_brief import brief_for_edit
    from lockstep.plumbing.openspec_io import implementers

    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))
    root = _setup_repo(tmp_path)
    (root / "pyproject.toml").write_text('[tool.lockstep]\ncomment_sources = ["copier.yml", "src/templates"]\n')
    requirement = "app/parse-input-through-one-gateway"
    copier = root / "copier.yml"
    copier.write_text(f"# Implements: {requirement}\n", encoding="utf-8")
    (root / "src/templates").mkdir()
    template = root / "src/templates/a.py.jinja"
    template.write_text(f"{{# Implements: {requirement} #}}\n{{{{ invalid_python }}}}", encoding="utf-8")
    spec = root / "openspec/specs/app/spec.md"
    spec.write_text(spec.read_text() + "\n#### Scenario: Example\n\n- **THEN** first result\n", encoding="utf-8")
    (root / "tests").mkdir()
    test = root / "tests/test_app.py"
    test.write_text('@pytest.mark.req("app/example")\ndef test_example(): pass\n', encoding="utf-8")

    def visit(path: Path) -> str:
        return brief_for_edit(root, path, path.relative_to(root).as_posix(), session_id="same") or ""

    for path in (copier, template):
        assert implementers(root, only=path) == [m for m in implementers(root) if m[1] == f"{path.relative_to(root).as_posix()}:1"]
    for path in (copier, template, spec, test, root / "src/app.py"):
        brief = visit(path)
        assert requirement in brief and "first result" in brief
        assert not visit(path)
    original = spec.read_text()
    spec.write_text(original + "\n#### Scenario: Sibling\n\n- **THEN** sibling result\n")
    assert not visit(test)
    test.write_text(test.read_text().replace("app/example", "app/sibling"))
    focused = visit(test)
    assert "sibling result" in focused and "first result" not in focused
    spec.write_text(original + "\n### Requirement: Unrelated\n\nSHALL leave this alone.\n")
    assert not visit(copier)
    spec.write_text(original.replace("first result", "changed result"))
    assert "changed result" in visit(copier)
    assert not visit(copier)
    spec.write_text(original)
    assert requirement in visit(copier)  # reverting the change also replaces the last context
    spec.write_text(original.replace("via one gateway", "via a dedicated gateway"))
    assert requirement in visit(copier)
    assert requirement in visit(root / "src/app.py")
    assert not visit(root / "src/app.py")
    decisions = root / "docs/decisions/DECISIONS.md"
    decisions.write_text(decisions.read_text(encoding="utf-8").replace("behind one gateway", "behind the new gateway"), encoding="utf-8")
    assert "Use single gateway" in visit(root / "src/app.py")
    assert not visit(copier)
    delta = root / "openspec/changes/next/specs/app/spec.md"
    delta.parent.mkdir(parents=True)
    delta.write_text(original.replace("first result", "pending result"))
    assert "pending result" in visit(copier)
    assert "pending result" in visit(delta)
    assert not visit(copier)

    names = [f"app/action-{n}-" + "x" * 70 for n in range(20)]
    copier.write_text("# Implements: " + ", ".join(names) + "\n")
    brief = visit(copier)
    assert len(brief.encode()) <= MAX_BRIEF_BYTES
    assert "20 requirements" in brief and "lockstep map copier.yml" in brief
    assert 0 < sum(name in brief for name in names) == brief.count("app/action-")


def test_only_the_edited_file_supplies_class_method_markers(tmp_path: Path) -> None:
    from lockstep.plumbing.openspec_io import req_markers

    tests = tmp_path / "tests"
    tests.mkdir()
    edited = tests / "test_app.py"
    edited.write_text(
        'class TestA:\n    @pytest.mark.req("app/first")\n    def test_load(self): pass\n'
        'class TestB:\n    @pytest.mark.req("app/second", existing=True)\n    def test_load(self): pass\n',
        encoding="utf-8-sig",
    )
    (tests / "test_unrelated.py").write_text("invalid syntax!", encoding="utf-8")
    markers = req_markers(tmp_path, only=edited)
    assert markers == [
        ("app/first", "tests/test_app.py:2", "tests/test_app.py::TestA::test_load"),
        ("app/second", "tests/test_app.py:5", "tests/test_app.py::TestB::test_load"),
    ]
    assert req_markers(tmp_path, existing=True, only=edited) == markers[1:]
