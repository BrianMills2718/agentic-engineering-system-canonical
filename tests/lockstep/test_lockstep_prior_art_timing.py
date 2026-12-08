"""The prior-art record comes before code: the edit hook refuses code writes, and ship checks commit order."""

import subprocess
from pathlib import Path

import pytest

from lockstep.hook import WARN_PREFIX, decide
from lockstep.prior_art_timing import is_code, order_refusal

DECIDED = "## Prior art\n\nDecision: build. Candidates: none of our tools does this; nothing outside fits.\n"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def add_change(repo: Path, name: str = "add-x", *, record: bool) -> None:
    folder = repo / "openspec" / "changes" / name
    (folder / "specs" / "cap").mkdir(parents=True)
    (folder / ".openspec.yaml").write_text("schema: spec-driven\ncreated: 2026-12-08\n")
    (folder / "proposal.md").write_text("## Why\n\nBecause.\n\n" + (DECIDED if record else ""))
    (folder / "specs" / "cap" / "spec.md").write_text("## ADDED Requirements\n\n### Requirement: X\n")


@pytest.fixture
def project(tmp_path):
    """A repository with a remote whose default branch holds `lockstep.yaml` (checks.prior-art set per test)."""
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "config", "user.email", "t@example.com")
    git(work, "config", "user.name", "t")
    git(work, "remote", "add", "origin", str(remote))

    def setup(mode: str | None = None) -> Path:
        checks = f"checks:\n  prior-art: {mode}\n" if mode else ""
        (work / "lockstep.yaml").write_text("schema: lockstep.side.v1\n" + checks)
        (work / "README.md").write_text("x\n")
        commit(work, "start")
        git(work, "push", "-q", "-u", "origin", "main")
        git(work, "remote", "set-head", "origin", "main")
        return work
    return setup


def write(repo: Path, rel: str) -> dict | None:
    return decide({"tool_name": "Write", "tool_input": {"file_path": str(repo / rel), "content": "x = 1\n"}, "cwd": str(repo)})


def denied(answer: dict | None) -> bool:
    return bool(answer) and answer["hookSpecificOutput"].get("permissionDecision") == "deny"


def test_code_files_are_told_apart_from_records_and_docs():
    assert all(is_code(p) for p in ("src/app.py", "tests/test_app.py", "Makefile", "pyproject.toml", "config/app.yaml"))
    assert not any(is_code(p) for p in ("openspec/changes/x/prior-art.json", "README.md", "docs/guide.md",
                                        "generated/files.md"))


@pytest.mark.req("lockstep-guard/a-code-write-while-a-change-lacks-its-record-is-refused")
def test_a_code_write_while_a_change_lacks_its_record_is_refused(project):
    repo = project()
    add_change(repo, record=False)
    answer = write(repo, "src/app.py")
    assert denied(answer)
    assert "add-x" in answer["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.req("lockstep-guard/a-code-write-while-a-change-lacks-its-record-is-refused")
def test_a_shell_code_write_is_refused_too(project):
    repo = project()
    add_change(repo, record=False)
    (repo / "src").mkdir()
    answer = decide({"tool_name": "Bash", "tool_input": {"command": "echo x > src/app.py"}, "cwd": str(repo)})
    assert denied(answer)


@pytest.mark.req("lockstep-guard/the-proposal-and-its-record-can-be-written-first")
def test_the_proposal_and_its_record_can_be_written_first(project):
    repo = project()
    add_change(repo, record=False)
    assert not denied(write(repo, "openspec/changes/add-x/prior-art.json"))
    assert not denied(write(repo, "notes.md"))


@pytest.mark.req("lockstep-guard/a-decided-record-lets-code-through")
def test_a_decided_record_lets_code_through(project):
    repo = project()
    add_change(repo, record=True)
    answer = write(repo, "src/app.py")
    assert denied(answer) and "commit the prior-art record" in answer["hookSpecificOutput"]["permissionDecisionReason"]
    commit(repo, "record")
    assert not denied(write(repo, "src/app.py"))
    add_change(repo, "old-y", record=False)
    (repo / "openspec/changes/old-y/.openspec.yaml").write_text("created: 2026-11-01\n")
    assert not denied(write(repo, "src/app.py")), "a change dated before the rule needs no record"


@pytest.mark.req("lockstep-guard/the-prior-art-setting-decides-refuse-warn-or-skip")
@pytest.mark.parametrize("mode", ["warn", "off"])
def test_the_prior_art_setting_decides_refuse_warn_or_skip(project, mode):
    repo = project(mode)
    add_change(repo, record=False)
    answer = write(repo, "src/app.py")
    assert not denied(answer)
    context = (answer or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
    if mode == "warn":
        assert context.startswith(WARN_PREFIX) and "add-x" in context
    else:
        assert "add-x" not in context


@pytest.mark.req("ship/a-record-committed-after-the-code-is-refused")
def test_a_record_committed_after_the_code_is_refused(project):
    repo = project()
    base = git(repo, "rev-parse", "HEAD")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("x = 1\n")
    code = commit(repo, "code first")
    add_change(repo, record=True)
    late = commit(repo, "record after")
    found = order_refusal(repo, base)
    assert found and "add-x" in found and code[:9] in found and late[:9] in found


@pytest.mark.req("ship/a-record-committed-first-or-with-the-code-merges")
def test_a_record_committed_first_or_with_the_code_merges(project):
    repo = project()
    start = git(repo, "rev-parse", "HEAD")
    add_change(repo, "add-z", record=True)
    (repo / "src").mkdir()
    (repo / "src" / "z.py").write_text("z = 1\n")
    base = commit(repo, "record and code together")
    assert order_refusal(repo, start) is None
    add_change(repo, record=True)
    commit(repo, "record first")
    (repo / "src" / "app.py").write_text("x = 1\n")
    commit(repo, "code")
    assert order_refusal(repo, base) is None
    (repo / "openspec" / "changes" / "archive").mkdir()
    git(repo, "mv", "openspec/changes/add-x", "openspec/changes/archive/2026-12-08-add-x")
    commit(repo, "archive")
    assert order_refusal(repo, base) is None, "an archived change is matched to its earlier unarchived record"


@pytest.mark.req("ship/a-record-committed-first-or-with-the-code-merges")
def test_a_record_already_on_the_default_branch_counts_as_first(project):
    repo = project()
    add_change(repo, record=True)
    base = commit(repo, "record on main")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("x = 1\n")
    (repo / "openspec/changes/add-x/tasks.md").write_text("- [x] 1.1 done\n")
    commit(repo, "code and tasks")
    assert order_refusal(repo, base) is None


@pytest.mark.req("ship/a-record-committed-first-or-with-the-code-merges")
def test_a_merge_of_the_default_branch_is_not_the_first_code_commit(project):
    repo = project()
    git(repo, "checkout", "-q", "-b", "feature")
    git(repo, "checkout", "-q", "main")
    (repo / "other.py").write_text("o = 1\n")
    commit(repo, "main moves on")
    git(repo, "checkout", "-q", "feature")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "main")
    add_change(repo, record=True)
    commit(repo, "record")
    (repo / "src").mkdir()
    (repo / "src" / "a.py").write_text("a = 1\n")
    commit(repo, "code")
    assert order_refusal(repo, git(repo, "merge-base", "HEAD", "main")) is None
