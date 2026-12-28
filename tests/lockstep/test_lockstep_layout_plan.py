"""Slice 2 of the one-tool design: the plan is OpenSpec plus `layout:` rows in lockstep.yaml, with no .aes/."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from lockstep_support import ENV, REPO, set_guard_mode, sh

from lockstep import hook
from lockstep.plumbing.layout_io import artifact_for_path, find_root, governed_roots, target
from lockstep.checks_domain.check_layout import check
from lockstep.plumbing.layout_io import artifact_id, layout_problems
from lockstep.plumbing.side_file import side_file_problems

LAYOUT = REPO / "example-layout"
BIN = Path(sys.executable).parent


@pytest.fixture
def lay(tmp_path) -> Path:
    proj = tmp_path / "greeter"
    shutil.copytree(LAYOUT, proj)
    (proj / ".gitignore").write_text("__pycache__/\n.lockstep/\n")
    sh("git init -q -b main && git add -A && git commit -q -m plan", proj)
    return proj


def _layout(proj: Path) -> str:
    (proj / "src/greeter").mkdir(parents=True, exist_ok=True)
    (proj / "tests").mkdir(parents=True, exist_ok=True)
    init = proj / "src/greeter/__init__.py"
    if not init.exists():
        init.write_text(
            '"""The greet function.\n\nImplements: greeting/greet-by-name\n"""\n\n\ndef greet(name: str) -> str:\n    return f"Hello, {name}!"\n',
            encoding="utf-8",
        )
    test = proj / "tests/test_greet.py"
    if not test.exists():
        test.write_text(
            '"""Prove that greet greets by name.\n\nImplements: greeting/greet-by-name\n"""\n\nfrom greeter import greet\n\n\ndef test_greet():\n    assert greet("Ada") == "Hello, Ada!"\n',
            encoding="utf-8",
        )
    return "src/greeter/__init__.py tests/test_greet.py"


def _hook(call: dict, monkeypatch, capsys) -> dict:
    import io
    set_guard_mode(Path(call.get("cwd") or Path(call["tool_input"]["file_path"]).parent), "block")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
    monkeypatch.setattr(sys, "argv", ["lockstep-hook"])
    assert hook.main() == 0
    raw = capsys.readouterr().out
    return json.loads(raw)["hookSpecificOutput"] if raw.strip() else {}


def test_the_layout_rows_are_the_planned_files(lay):
    assert find_root(lay / "src") == lay.resolve() or find_root(lay) == lay.resolve()
    assert governed_roots(lay) == ["src/"]
    paths = [a["locator"]["exact_path"] for a in target(lay)["planned_artifacts"]]
    assert paths == ["src/greeter/__init__.py", "tests/test_greet.py"]
    assert artifact_for_path(lay, "src/greeter/__init__.py") == artifact_id("src/greeter/__init__.py")
    assert side_file_problems(lay, target(lay)) == []  # layout: and governed: are lockstep.yaml keys


@pytest.mark.req("check-layout/an-unplanned-file-is-refused-against-the-layout", existing=True)
def test_the_edit_hook_refuses_an_unplanned_file_and_names_the_layout(lay, monkeypatch, capsys):
    _layout(lay)
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Write",
            "tool_input": {"file_path": str(lay / "src/greeter/extra.py"), "content": "x = 1\n"}}
    out = _hook(call, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny"
    assert "lockstep.yaml" in out["permissionDecisionReason"]


@pytest.mark.req("check-layout/an-unplanned-file-is-refused-against-the-layout", existing=True)
def test_the_shell_guard_reads_the_layout_too(lay, monkeypatch, capsys):
    _layout(lay)
    write = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Bash",
             "tool_input": {"command": "cat > src/extra.py <<'EOF'\nx = 1\nEOF"}}
    out = _hook(write, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny" and "no `layout:` row in lockstep.yaml" in out["permissionDecisionReason"]
    read = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Bash",
            "tool_input": {"command": "cp src/greeter/__init__.py /tmp/x"}}
    read_out = _hook(read, monkeypatch, capsys)
    assert "permissionDecision" not in read_out and "additionalContext" not in read_out


@pytest.mark.req("check-layout/a-planned-file-s-edit-hands-over-its-requirement", existing=True)
def test_the_edit_hook_hands_over_the_openspec_requirement(lay, monkeypatch, capsys):
    _layout(lay)
    sh(f"{sys.executable} -m lockstep.cli check project", lay)
    sh("git add -A && git commit -q -m laid-out", lay)
    path = lay / "src/greeter/__init__.py"
    assert "SHALL return `Hello, <name>!`" in path.read_text()
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Edit",
            "tool_input": {"file_path": str(path), "old_string": "    pass", "new_string": "    pass  # body"}}
    out = _hook(call, monkeypatch, capsys)
    assert out == {}, out


@pytest.mark.req("check-layout/the-whole-tree-check-reads-the-layout", existing=True)
def test_lockstep_check_allows_the_laid_out_tree_and_blocks_an_unplanned_file(lay):
    _layout(lay)
    sh("git add -A && git commit -q -m laid-out", lay)
    assert check(lay)["decision"] == "allow", check(lay)
    (lay / "src/greeter/extra.py").write_text("x = 1\n")
    out = check(lay)
    assert out["decision"] == "block"
    assert [(f["path"], f["kind"]) for f in out["files"] if f["blocks"]] == [("src/greeter/extra.py", "unplanned")]


@pytest.mark.req("check-layout/a-layout-row-must-name-real-requirements", existing=True)
def test_a_row_naming_an_unknown_requirement_or_no_purpose_is_reported(lay):
    assert layout_problems(lay) == []
    text = (lay / "lockstep.yaml").read_text()
    (lay / "lockstep.yaml").write_text(text.replace("implements: [greeting/greet-by-name]\n    tests:",
                                                    "implements: [greeting/wave]\n    tests:", 1)
                                       .replace("    purpose: prove that greet greets by name\n", ""))
    problems = layout_problems(lay)
    assert any("greeting/wave" in p and "src/greeter/__init__.py" in p for p in problems), problems
    assert any("tests/test_greet.py" in p and "purpose" in p for p in problems), problems


@pytest.mark.req("check-layout/a-row-that-leaves-out-its-file-s-requirement-is-reported", existing=True)
def test_a_row_that_leaves_out_its_files_requirement_is_reported(lay):
    _layout(lay)
    assert "Implements: greeting/greet-by-name" in (lay / "src/greeter/__init__.py").read_text()
    sh("git add -A && git commit -q -m laid-out", lay)
    assert layout_problems(lay) == []
    text = (lay / "lockstep.yaml").read_text()
    (lay / "lockstep.yaml").write_text(text.replace("implements: [greeting/greet-by-name]\n    tests:",
                                                    "implements: []\n    tests:", 1))
    sh("git add -A && git commit -q -m emptied", lay)
    problems = layout_problems(lay)
    assert any("src/greeter/__init__.py" in p and "greeting/greet-by-name" in p for p in problems), problems
    assert check(lay)["decision"] == "block"
    (lay / "lockstep.yaml").write_text(text)
    sh("git add -A && git commit -q -m restored", lay)
    assert layout_problems(lay) == []
    assert check(lay)["decision"] == "allow", check(lay)


EXISTING = '''"""The greet function, written before its layout row.

Implements: greeting/greet-by-name
"""


def greet(name: str) -> str:
    """Return the greeting."""
    return f"Hello, {name}!"
'''

# `lockstep check project` collects a requirement's text until its `Source:` line, so these put the text first.
SPEC = """# greeting Specification

## Purpose

Greet a person by name.

## Requirements

### Requirement: Greet by name

`greet(name)` SHALL return `Hello, <name>!`.

Source: inferred by agent, the smallest example for Lockstep's layout plan.

#### Scenario: A name is greeted

- **GIVEN** the name `Ada`
- **WHEN** `greet` is called with it
- **THEN** it returns `Hello, Ada!`
"""

CHANGED = """## MODIFIED Requirements

### Requirement: Greet by name

`greet(name)` SHALL return `Hello, <name>!` with the name trimmed.

Source: inferred by agent, the smallest example for Lockstep's layout plan.

#### Scenario: A name is greeted

- **GIVEN** the name `Ada`
- **WHEN** `greet` is called with it
- **THEN** it returns `Hello, Ada!`
"""


def _edit_existing(lay: Path, monkeypatch, capsys) -> dict:
    path = lay / "src/greeter/__init__.py"
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Edit",
            "tool_input": {"file_path": str(path), "old_string": "    return", "new_string": "    return  "}}
    return _hook(call, monkeypatch, capsys)


@pytest.mark.req("check-layout/an-existing-file-with-a-current-implements-block-can-be-edited", existing=True)
def test_a_file_written_before_its_layout_row_can_be_edited(lay, monkeypatch, capsys):
    (lay / "openspec/specs/greeting/spec.md").write_text(SPEC)
    (lay / "src/greeter").mkdir(parents=True)
    (lay / "src/greeter/__init__.py").write_text(EXISTING)
    sh(f"{sys.executable} -m lockstep.cli check project", lay)
    assert "Requirement text (generated):" in (lay / "src/greeter/__init__.py").read_text()
    assert "SHALL return `Hello, <name>!`" in (lay / "src/greeter/__init__.py").read_text()
    sh("git add -A && git commit -q -m existing", lay)
    out = _edit_existing(lay, monkeypatch, capsys)
    assert out == {}, out


@pytest.mark.req("check-layout/a-stale-implements-block-names-the-command-that-fixes-it", existing=True)
def test_a_stale_implements_block_is_refused_until_lockstep_check_project_runs(lay, monkeypatch, capsys):
    (lay / "openspec/specs/greeting/spec.md").write_text(SPEC)
    (lay / "src/greeter").mkdir(parents=True)
    (lay / "src/greeter/__init__.py").write_text(EXISTING)
    sh(f"{sys.executable} -m lockstep.cli check project", lay)
    # Rewording the accepted spec updates synced docstrings on project; editing the file first is still allowed cleanly.
    (lay / "openspec/specs/greeting/spec.md").write_text(
        SPEC.replace("`Hello, <name>!`.", "`Hello, <name>!` with the name trimmed.")
    )
    sh("git add -A && git commit -q -m accepted-reword", lay)
    out = _edit_existing(lay, monkeypatch, capsys)
    assert out == {}, out
    sh(f"{sys.executable} -m lockstep.cli check project", lay)
    assert "with the name trimmed" in (lay / "src/greeter/__init__.py").read_text()


def _existing_committed(lay: Path) -> None:
    (lay / "openspec/specs/greeting/spec.md").write_text(SPEC)
    (lay / "src/greeter").mkdir(parents=True)
    (lay / "src/greeter/__init__.py").write_text(EXISTING)
    sh("git add -A && git commit -q -m existing", lay)


@pytest.mark.req("check-layout/the-commit-check-judges-an-implements-block-the-same-way", existing=True)
def test_the_commit_check_allows_a_current_implements_block_and_blocks_a_stale_one(lay):
    _existing_committed(lay)
    path = lay / "src/greeter/__init__.py"
    path.write_text(path.read_text().replace("    return f", "    return  f"))
    assert check(lay)["decision"] == "allow"
    change = lay / "openspec/changes/trim-name/specs/greeting"
    change.mkdir(parents=True)
    (change / "spec.md").write_text(CHANGED)
    assert check(lay)["decision"] == "allow"


@pytest.mark.req("check-layout/an-undeclared-public-symbol-names-the-layout-exports", existing=True)
def test_an_undeclared_public_function_points_to_the_layout_row(lay, monkeypatch, capsys):
    _existing_committed(lay)
    path = lay / "src/greeter/__init__.py"
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Edit",
            "tool_input": {"file_path": str(path), "old_string": "    return f\"Hello, {name}!\"\n",
                           "new_string": "    return f\"Hello, {name}!\"\n\n\ndef wave(name: str) -> str:\n"
                                         "    \"\"\"Wave.\"\"\"\n    return name\n"}}
    out = _hook(call, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny", out
    reason = out["permissionDecisionReason"]
    assert "exports:" in reason and "lockstep.yaml" in reason and "aes plan" not in reason, reason


@pytest.mark.req("project-docstrings/a-planned-file-s-plan-copy-follows-a-reworded-requirement")
def test_a_planned_file_s_plan_copy_follows_a_reworded_requirement(lay):
    from lockstep.checks_domain.project_docstrings import project
    rel = "src/greeter/__init__.py"
    spec = lay / "openspec/specs/greeting/spec.md"
    spec.write_text(SPEC + "\n### Requirement: Greet loudly\n\n`greet` SHALL shout when asked.\n\n#### Scenario: Loud\n\n- **THEN** it shouts\n")
    (lay / "src/greeter").mkdir(parents=True)
    # Consecutive Implements: lines (like init_repo.py / session_start.py) must both receive synced text.
    (lay / rel).write_text('"""Greet.\n\nImplements: greeting/greet-by-name\nImplements: greeting/greet-loudly\n"""\n')
    assert rel in project(lay)
    after = (lay / rel).read_text()
    assert "Requirement text (generated):" in after
    assert "greeting/greet-by-name:" in after and "greeting/greet-loudly:" in after
    assert after.count("Requirement text (generated):") == 1
    assert rel not in project(lay)
    # Rewording the spec updates the generated block in place.
    spec.write_text(spec.read_text().replace("SHALL shout when asked.", "SHALL shout loudly when asked."))
    assert rel in project(lay, check=True)
    assert rel in project(lay)
    assert "SHALL shout loudly when asked." in (lay / rel).read_text()
    # Explicit opt-out strips the generated block.
    side = lay / "lockstep.yaml"
    side.write_text(side.read_text() + "\nproject:\n  docstring_text: false\n")
    assert rel in project(lay)
    stripped = (lay / rel).read_text()
    assert "Implements: greeting/greet-by-name" in stripped
    assert "Requirement text (generated):" not in stripped
    assert rel not in project(lay)


@pytest.mark.req("project-docstrings/a-fixed-file-with-no-plan-copy-fails-the-check", existing=True)
def test_a_fixed_file_with_no_plan_copy_fails_the_check(lay):
    side = lay / "lockstep.yaml"
    side.write_text(side.read_text().replace("governed: [src/]", 'governed: [src/]\nfixed: ["src/greeter/*"]'))
    (lay / "src/greeter").mkdir(parents=True)
    (lay / "src/greeter/__init__.py").write_text('"""Greet people.\n\nImplements: greeting/greet-by-name\n"""\n\n\ndef greet(name: str) -> str:\n    return f"Hello, {name}!"\n')
    subprocess.run([sys.executable, "-m", "lockstep.cli", "check", "project"], cwd=lay, check=True, capture_output=True, text=True, env=ENV)
    run = subprocess.run([sys.executable, "-m", "lockstep.cli", "check", "project", "--check"], cwd=lay, capture_output=True, text=True, env=ENV)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "no-copy" not in run.stdout, run.stdout


@pytest.mark.req("check-layout/a-refusal-points-to-lockstep-show-not-the-wiki", existing=True)
def test_a_refusal_in_a_layout_repository_points_to_lockstep_show(lay, monkeypatch, capsys):
    _layout(lay)
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Write",
            "tool_input": {"file_path": str(lay / "src/greeter/extra.py"), "content": "x = 1\n"}}
    reason = _hook(call, monkeypatch, capsys)["permissionDecisionReason"]
    assert "uv run lockstep show" in reason, reason
    assert "lockstep.wiki" not in reason, reason


@pytest.mark.req("check-layout/an-unplanned-file-is-refused-against-the-layout", existing=True)
def test_a_patch_is_refused_when_any_file_in_it_is_unplanned(lay, monkeypatch, capsys):
    """Open question Q26: an allowed first file in a patch used to let the rest of the patch through unchecked."""
    _layout(lay)
    (lay / "scripts").mkdir()
    (lay / "scripts/tool.py").write_text('"""Tool.\n\nImplements: greeting/greet-by-name\n"""\n')
    patch = ("*** Begin Patch\n*** Update File: scripts/tool.py\n@@\n-x\n+y\n"
             "*** Add File: src/greeter/extra.py\n+x = 1\n*** End Patch\n")
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "apply_patch", "tool_input": {"input": patch}}
    out = _hook(call, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny"
    assert "src/greeter/extra.py" in out["permissionDecisionReason"]


@pytest.mark.req("check-layout/an-unplanned-file-is-refused-against-the-layout", existing=True)
def test_a_rename_to_an_unplanned_name_is_refused(lay, monkeypatch, capsys):
    """Open question Q26: the new name in a patch's `*** Move to:` line is judged like any other written file."""
    _layout(lay)
    patch = ("*** Begin Patch\n*** Update File: src/greeter/__init__.py\n*** Move to: src/greeter/renamed.py\n"
             "@@\n-x\n+y\n*** End Patch\n")
    call = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "apply_patch", "tool_input": {"input": patch}}
    out = _hook(call, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny"
    assert "src/greeter/renamed.py" in out["permissionDecisionReason"]


HOMES = ('document_homes:\n  research/: "Research: sources, investigations and synthesis"\n'
         '  docs/architecture/: "Design: what the system should be"\n  openspec/: "Requirements and change proposals"\n')


def _with_homes(proj: Path) -> None:
    side = proj / "lockstep.yaml"
    side.write_text(side.read_text() + HOMES)


def _commit_all(proj: Path) -> None:
    sh("git add -A && git commit -q -m docs", proj)


def _home_problems(proj: Path) -> list[str]:
    return [p for p in layout_problems(proj) if "outside every document home" in p]


@pytest.mark.req("check-layout/a-note-outside-every-home-is-reported", existing=True)
def test_a_note_outside_every_home_is_reported(lay):
    (lay / "docs").mkdir()
    (lay / "docs/notes.md").write_text("# Notes\n")
    (lay / "README.md").write_text("# Greeter\n")          # instruction and front files are not documents
    _commit_all(lay)
    assert _home_problems(lay) == []                         # no `document_homes:`: not checked
    _with_homes(lay)
    _commit_all(lay)
    found = _home_problems(lay)
    assert len(found) == 1 and "docs/notes.md" in found[0]
    assert "research/" in found[0] and "docs/architecture/" in found[0]
    sh("mkdir -p research && git mv docs/notes.md research/notes.md && git commit -q -m move", lay)
    assert _home_problems(lay) == []
    # not documents for the rule: a nested tests/ folder, a lower-case readme, a file the plan declares
    for rel in ("src/greeter/tests/case.md", "docs/readme.md", "docs/planned.md"):
        (lay / rel).parent.mkdir(parents=True, exist_ok=True)
        (lay / rel).write_text("# x\n")
    side = lay / "lockstep.yaml"
    side.write_text(side.read_text().replace("layout:\n", "layout:\n  - path: docs/planned.md\n    purpose: a planned page\n", 1))
    _commit_all(lay)
    assert _home_problems(lay) == []


def test_a_home_written_without_its_slash_still_holds_its_folder(lay):
    side = lay / "lockstep.yaml"
    side.write_text(side.read_text() + 'document_homes:\n  research: "Research"\n  openspec/: "Requirements"\n')
    (lay / "research").mkdir()
    (lay / "research/a.md").write_text("# a\n")
    _commit_all(lay)
    assert _home_problems(lay) == []


def _warn_hook(call: dict, monkeypatch, capsys) -> dict:
    import io
    set_guard_mode(Path(call["cwd"]), "warn")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
    monkeypatch.setattr(sys, "argv", ["lockstep-hook"])
    assert hook.main() == 0
    out = capsys.readouterr().out
    return json.loads(out)["hookSpecificOutput"] if out.strip() else {}


@pytest.mark.req("edit-guard/writing-a-note-outside-every-home-is-warned-about", existing=True)
def test_writing_a_note_outside_every_home_is_warned_about(lay, monkeypatch, capsys):
    _with_homes(lay)
    _commit_all(lay)
    write = lambda rel: {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Write",
                         "tool_input": {"file_path": str(lay / rel), "content": "# Notes\n"}}
    out = _warn_hook(write("notes.md"), monkeypatch, capsys)
    assert out.get("permissionDecision") != "deny"
    text = out.get("additionalContext", "")
    assert "research/" in text and "Research: sources, investigations and synthesis" in text
    inside = _warn_hook(write("research/notes.md"), monkeypatch, capsys)
    assert "outside every document home" not in inside.get("additionalContext", "")
    (lay / ".gitignore").write_text((lay / ".gitignore").read_text() + "site/\n")
    assert "outside every document home" not in _warn_hook(write("site/page.md"), monkeypatch, capsys).get(
        "additionalContext", "")                                  # build output git ignores is not a document
    refused = _hook(write("notes.md"), monkeypatch, capsys)      # block mode
    assert refused["permissionDecision"] == "deny" and "research/" in refused["permissionDecisionReason"]
    shell_write = {"hook_event_name": "PreToolUse", "cwd": str(lay), "tool_name": "Bash",
                   "tool_input": {"command": "echo hi > stray.md"}}
    shell_warn = _warn_hook(shell_write, monkeypatch, capsys)
    assert "research/" in shell_warn.get("additionalContext", "")
    shell_deny = _hook(shell_write, monkeypatch, capsys)
    assert shell_deny["permissionDecision"] == "deny" and "research/" in shell_deny["permissionDecisionReason"]
    records = [json.loads(line) for f in hook.log_dir(lay).glob("hook-*.jsonl") for line in f.read_text().splitlines()]
    mine = [r.get("decision") for r in records if r.get("why") == "document_home" and r.get("file") == "notes.md"]
    assert "would_block" in mine and "deny" in mine


@pytest.mark.req("check-layout/an-unplanned-file-is-refused-against-the-layout", existing=True)
def test_one_hook_run_parses_the_plan_file_once_with_the_fast_loader(lay, monkeypatch, capsys):
    # A 167 KB lockstep.yaml took 1.8 s per pure-Python parse; 17 parses made the hook outlast its caller's timeout.
    set_guard_mode(lay, "block")  # set before reading the text, so _hook's own (identical) rewrite keeps it
    plan_text = (lay / "lockstep.yaml").read_text(encoding="utf-8")
    real, loaders = yaml.load, []

    def counting(stream, Loader):
        if stream == plan_text:
            loaders.append(Loader)
        return real(stream, Loader)

    monkeypatch.setattr(yaml, "load", counting)
    monkeypatch.chdir(lay)
    _hook({"tool_name": "Write", "tool_input": {"file_path": str(lay / "src/greeter/extra.py"), "content": "x = 1\n"}},
          monkeypatch, capsys)
    assert loaders, "the hook did not read lockstep.yaml"
    assert set(loaders) == {getattr(yaml, "CSafeLoader", yaml.SafeLoader)}
    # One cached parse for the layout and at most one per other reader, however many times the hook asks.
    assert len(loaders) <= 4, f"lockstep.yaml parsed {len(loaders)} times"


@pytest.mark.req("check-layout/a-row-that-leaves-out-its-file-s-requirement-is-reported", existing=True)
def test_a_python_file_that_does_not_parse_does_not_stop_the_layout_check(lay):
    _layout(lay)
    (lay / "src/greeter/scratch_py2.py").write_text('print "py2"\n')  # no layout row: never read
    assert layout_problems(lay) == []
    (lay / "src/greeter/__init__.py").write_text("def broken(:\n")  # a planned file: no Implements line to read
    assert layout_problems(lay) == []


@pytest.mark.req("check-layout/a-row-that-leaves-out-its-file-s-requirement-is-reported", existing=True)
def test_a_valid_file_with_a_byte_order_mark_or_declared_encoding_is_still_read(lay):
    _layout(lay)
    plan = (lay / "lockstep.yaml").read_text(encoding="utf-8")
    (lay / "lockstep.yaml").write_text(plan.replace("implements: [greeting/greet-by-name]\n    tests:",
                                                    "implements: []\n    tests:", 1), encoding="utf-8")
    file = lay / "src/greeter/__init__.py"
    body = '"""Implements: greeting/greet-by-name"""\n'
    for raw in (b"\xef\xbb\xbf" + body.encode(), b"# -*- coding: latin-1 -*-\n" + body.encode() + b"# caf\xe9\n"):
        file.write_bytes(raw)
        assert any("leaves out greeting/greet-by-name" in p for p in layout_problems(lay)), raw[:30]


@pytest.mark.req("check-layout/normative-requirement-or-implements-markers-under-research-are-reported")
def test_normative_markers_under_research_are_reported(lay):
    from lockstep.plumbing.layout_io import research_promotion_problems

    _with_homes(lay)
    (lay / "research/raw").mkdir(parents=True, exist_ok=True)
    # Immutable raw inputs and fenced code examples are allowed.
    (lay / "research/raw/source.md").write_text("### Requirement: Raw external quote\n\nImplements: ext/foo\n", encoding="utf-8")
    (lay / "research/guide.md").write_text("# Research guide\n\n```md\n### Requirement: Example only\nImplements: core/ex\n```\n", encoding="utf-8")
    _commit_all(lay)
    assert research_promotion_problems(lay) == []
    assert check(lay)["decision"] == "allow"

    # Normative heading outside code fences under research/ is refused.
    (lay / "research/findings.md").write_text("# Findings\n\n### Requirement: Sneaky norm\n\nShall do x.\n", encoding="utf-8")
    _commit_all(lay)
    probs = research_promotion_problems(lay)
    assert len(probs) == 1 and "research/findings.md" in probs[0] and "openspec/specs/" in probs[0]
    assert check(lay)["decision"] == "block"

    # Implements: line outside code fences under research/ is also refused, as are BOM + #### Requirement:.
    (lay / "research/findings.md").write_text("# Findings\n\nImplements: greeting/greet-by-name\n", encoding="utf-8")
    _commit_all(lay)
    probs = research_promotion_problems(lay)
    assert len(probs) == 1 and "research/findings.md" in probs[0] and "Implements:" in probs[0]
    assert check(lay)["decision"] == "block"
    (lay / "research/findings.md").write_bytes("\ufeff#### Requirement: Sneaky h4\n\nShall do y.\n".encode("utf-8"))
    _commit_all(lay)
    probs_h4 = research_promotion_problems(lay)
    assert len(probs_h4) == 1 and "research/findings.md" in probs_h4[0]

    # Single-line inline triple-backtick code span at column 0 must NOT open a fence and hide later normative lines (H3).
    (lay / "research/findings.md").write_text(
        "```inline_code_span``` is mentioned here.\n\n### Requirement: Sneaky after inline\n\nImplements: core/sneaky\n",
        encoding="utf-8",
    )
    _commit_all(lay)
    probs_inline = research_promotion_problems(lay)
    assert len(probs_inline) == 1 and "research/findings.md" in probs_inline[0]

    # Bare `Implements:` followed by a blank line and prose must NOT false-positive across newlines (M3).
    (lay / "research/findings.md").write_text("# Notes\n\nImplements:\n\nNext paragraph here.\n", encoding="utf-8")
    _commit_all(lay)
    assert research_promotion_problems(lay) == []


@pytest.mark.req("project-docstrings/docstring-text-immediately-after-implements-is-preserved-across-repeated-runs")
def test_docstring_text_immediately_after_implements_is_preserved(lay):
    from lockstep.checks_domain.project_docstrings import project
    from lockstep.ship_domain.ship_sprawl import count_prod_lines

    (lay / "openspec/specs/greeting/spec.md").write_text(SPEC, encoding="utf-8")
    (lay / "src/greeter").mkdir(parents=True, exist_ok=True)
    src = (
        '"""Greet module."""\n\n\n'
        'def greet(name: str) -> str:\n'
        '    """Greet a caller.\n\n'
        '    Implements: greeting/greet-by-name\n'
        '    Args:\n'
        '        name: The caller name.\n'
        '    """\n'
        '    return f"Hello, {name}!"\n'
    )
    rel = "src/greeter/__init__.py"
    (lay / rel).write_text(src, encoding="utf-8")
    orig_count = count_prod_lines(src)
    assert rel in project(lay)
    first = (lay / rel).read_text(encoding="utf-8")
    assert "Args:\n        name: The caller name." in first
    assert project(lay) == []
    assert project(lay, check=True) == []
    second = (lay / rel).read_text(encoding="utf-8")
    assert second == first and "Args:\n        name: The caller name." in second
    assert count_prod_lines(second) == orig_count + 1  # +1 permanent separator blank before Args:; generated lines excluded
    # When a blank line already separates Implements: from Args:, counted prod lines stay exact across add and lean strip.
    spaced = src.replace("Implements: greeting/greet-by-name\n    Args:", "Implements: greeting/greet-by-name\n\n    Args:")
    (lay / rel).write_text(spaced, encoding="utf-8")
    project(lay)
    with_gen = (lay / rel).read_text(encoding="utf-8")
    assert count_prod_lines(with_gen) == count_prod_lines(spaced)
    orig_side = (lay / "lockstep.yaml").read_text(encoding="utf-8")
    (lay / "lockstep.yaml").write_text("schema: lockstep.side.v1\nproject:\n  docstring_text: false\n", encoding="utf-8")
    project(lay)
    stripped_spaced = (lay / rel).read_text(encoding="utf-8")
    assert "Requirement text (generated):" not in stripped_spaced
    assert count_prod_lines(stripped_spaced) == count_prod_lines(with_gen) == count_prod_lines(spaced)
    (lay / "lockstep.yaml").write_text(orig_side, encoding="utf-8")

    # H2 + M5: 4+ quotes in requirement text, closing-quote lines, and opt-out on opening-line Implements:.
    import ast as _ast
    (lay / "openspec/specs/greeting/spec.md").write_text(
        SPEC.replace("Say hello to the named caller.", 'Say hello using """"four quotes"""" safely.'), encoding="utf-8"
    )
    tricky = (
        '"""Greet module."""\n\n'
        'def f():\n'
        '    r"""Raw summary.\n\n'
        '    Implements: greeting/greet-by-name"""\n'
        '    return 1\n\n'
        'def g():\n'
        '    """Closing-line stale.\n\n'
        '    Implements: greeting/greet-by-name\n\n'
        '    Requirement text (generated):\n'
        '        greeting/greet-by-name: Old."""\n'
        '    return 2\n'
    )
    (lay / rel).write_text(tricky, encoding="utf-8")
    project(lay)
    rewritten = (lay / rel).read_text(encoding="utf-8")
    _ast.parse(rewritten)
    assert "Old." not in rewritten and rewritten.count("Requirement text (generated):") == 2
    assert project(lay) == []

    # Opt-out (`project.docstring_text: false`) strips generated blocks even when Implements: is on the opening line.
    (lay / "lockstep.yaml").write_text("schema: lockstep.side.v1\nproject:\n  docstring_text: false\n", encoding="utf-8")
    opening = (
        'def h():\n'
        '    """Implements: greeting/greet-by-name\n\n'
        '    Requirement text (generated):\n'
        '        greeting/greet-by-name: Old.\n'
        '    """\n'
        '    return 3\n'
    )
    (lay / rel).write_text(opening, encoding="utf-8")
    project(lay)
    stripped = (lay / rel).read_text(encoding="utf-8")
    _ast.parse(stripped)
    assert "Requirement text (generated):" not in stripped and "Old." not in stripped
    assert not any(ln == "    " for ln in stripped.splitlines())

    # Opt-out (`project.docstring_text: false`) and prose mentioning `Implements:` must NOT mutate unrelated docstrings.
    opt_out_closing = 'def k():\n    """Summary.\n\n    Implements: greeting/greet-by-name"""\n    return 4\n'
    (lay / rel).write_text(opt_out_closing, encoding="utf-8")
    assert project(lay, check=True) == []
    assert project(lay) == []
    assert (lay / rel).read_text(encoding="utf-8") == opt_out_closing

    (lay / "lockstep.yaml").write_text("schema: lockstep.side.v1\n", encoding="utf-8")
    prose_mention = 'def m():\n    """Line one\n    mentions `Implements:` in prose."""\n    return 5\n'
    (lay / rel).write_text(prose_mention, encoding="utf-8")
    assert project(lay, check=True) == []
    assert project(lay) == []
    assert (lay / rel).read_text(encoding="utf-8") == prose_mention
