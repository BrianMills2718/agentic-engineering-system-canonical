"""An added undeclared public symbol or changed declared signature is warned at edit and refused before commit."""

import io
import json
import sys

import pytest

from lockstep_support import set_guard_mode

from lockstep import hook
from lockstep.checks_domain.check_layout import check
from lockstep.guard_domain.symbol_gate import added_symbol_problems, text_after

REL = "src/greeter/__init__.py"


def test_an_added_public_function_is_reported_and_a_private_one_is_not(proj):
    before = (proj / REL).read_text()
    public = before + "\n\ndef extra_summary(page: str) -> str:\n    return page\n"
    private = before + "\n\ndef _extra_summary(page: str) -> str:\n    return page\n"
    found = added_symbol_problems(proj, REL, public, before)
    assert len(found) == 1 and "extra_summary(page: str) -> str" in found[0] and "does not declare" in found[0]
    assert added_symbol_problems(proj, REL, private, before) == []


def test_a_changed_declared_signature_is_reported_with_both_signatures(proj):
    before = (proj / REL).read_text()
    after = before.replace("def greet(name: str) -> str:", "def greet(name: str, loud: bool = False) -> str:")
    assert after != before
    found = added_symbol_problems(proj, REL, after, before)
    assert len(found) == 1
    assert "loud: bool=False" in found[0] and "declares greet(name: str) -> str" in found[0]


def test_a_problem_already_there_before_the_change_is_not_counted(proj):
    drifted = (proj / REL).read_text() + "\n\ndef extra_summary(page: str) -> str:\n    return page\n"
    later = drifted + "\n# a comment added later\n"
    assert added_symbol_problems(proj, REL, later, drifted) == []
    assert len(added_symbol_problems(proj, REL, later, None)) == 1


def test_removing_a_declared_export_is_reported_and_one_never_written_is_not(proj):
    before = (proj / REL).read_text()
    after = '"""The greet function."""\n'
    found = added_symbol_problems(proj, REL, after, before)
    assert len(found) == 1 and "would no longer define greet" in found[0]
    assert added_symbol_problems(proj, REL, after, after) == []
    assert added_symbol_problems(proj, REL, after, None) == []


def test_an_unplanned_or_non_python_path_is_not_judged(proj):
    assert added_symbol_problems(proj, "src/greeter/not_planned.py", "def x(): pass\n", None) == []
    assert added_symbol_problems(proj, "wiki/index.md", "def x(): pass\n", None) == []


def test_text_after_applies_edit_multiedit_write_and_openhands(tmp_path):
    f = tmp_path / "m.py"
    f.write_text("a = 1\nb = 2\n")
    assert text_after({"tool_name": "Write", "tool_input": {"content": "z"}}, f) == "z"
    assert text_after({"tool_name": "Edit", "tool_input": {"old_string": "a = 1", "new_string": "a = 3"}}, f) == "a = 3\nb = 2\n"
    multi = {"tool_name": "MultiEdit", "tool_input": {"edits": [{"old_string": "a", "new_string": "c"},
                                                                {"old_string": "b", "new_string": "d"}]}}
    assert text_after(multi, f) == "c = 1\nd = 2\n"
    oh = {"tool_name": "file_editor", "tool_input": {"command": "str_replace", "old_str": "b = 2", "new_str": "b = 5"}}
    assert text_after(oh, f) == "a = 1\nb = 5\n"
    assert text_after({"tool_name": "Edit", "tool_input": {"old_string": "missing", "new_string": "x"}}, f) is None


def _edit_call(proj, new_function: str) -> dict:
    path = proj / REL
    text = path.read_text()
    return {"hook_event_name": "PreToolUse", "cwd": str(proj), "tool_name": "Edit",
            "tool_input": {"file_path": str(path), "old_string": text[-20:], "new_string": text[-20:] + new_function}}


def _run_hook(call, monkeypatch, capsys) -> dict:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
    monkeypatch.setattr(sys, "argv", ["lockstep-hook"])
    assert hook.main() == 0
    return json.loads(capsys.readouterr().out)["hookSpecificOutput"]


NEW = "\n\ndef wave(name: str) -> str:\n    return name\n"


@pytest.mark.parametrize("mode", ["warn", "block"])
def test_the_edit_hook_warns_by_default_and_refuses_under_block_mode(proj, mode, monkeypatch, capsys):
    if mode == "block":
        set_guard_mode(proj, "block")
    out = _run_hook(_edit_call(proj, NEW), monkeypatch, capsys)
    if mode == "block":
        assert out["permissionDecision"] == "deny" and "wave(name: str) -> str" in out["permissionDecisionReason"]
    else:
        assert "permissionDecision" not in out
        assert out["additionalContext"].startswith(hook.WARN_PREFIX) and "wave(name: str) -> str" in out["additionalContext"]


def test_lockstep_check_blocks_a_change_that_adds_an_undeclared_function(proj):
    path = proj / REL
    path.write_text(path.read_text() + NEW)
    out = check(proj)
    assert out["decision"] == "block"
    assert [(f["path"], f["kind"]) for f in out["files"]] == [(REL, "symbols")]
    assert "wave(name: str) -> str" in out["files"][0]["reason"] and out["counts"]["symbols"] == 1


def test_lockstep_check_allows_a_change_that_adds_only_a_private_function(proj):
    path = proj / REL
    path.write_text(path.read_text() + "\n\ndef _wave(name: str) -> str:\n    return name\n")
    assert check(proj)["decision"] == "allow"


def test_the_edit_hook_refuses_removing_a_declared_function_before_any_commit(proj, monkeypatch):
    set_guard_mode(proj, "block")
    text = (proj / REL).read_text()
    call = {"tool_name": "Edit", "cwd": str(proj),
            "tool_input": {"file_path": str(proj / REL), "old_string": 'def greet(name: str) -> str:\n    return f"Hello, {name}!"\n', "new_string": ""}}
    out = hook.decide(call)["hookSpecificOutput"]
    hook._PENDING.clear()
    assert out["permissionDecision"] == "deny" and "would no longer define greet" in out["permissionDecisionReason"]
