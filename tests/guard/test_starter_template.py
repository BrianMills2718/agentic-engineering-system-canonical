"""Tests that the template in this repository renders a portable repository (spec starter-template).

Moved from code2-template `tests/test_portable.py` on 2026-11-21. Renders with copier and `--skip-tasks`, so no
network, git or tool installs are needed; the full copy with its tasks is run by hand from the public address.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ADDRESS = "gh:BrianMills2718/agentic-engineering-system-canonical"
LOCKSTEP_URL = "https://github.com/BrianMills2718/agentic-engineering-system-canonical"
_OWNER = re.compile(r"~/|github-personal|Brian|[\w.+-]+@[\w-]+\.[\w.]+")


def machine_bound(repo: Path) -> list[str]:
    """Return `<file>:<line>: <text>` for each owner-specific mention in AGENTS.md, pyproject.toml and lefthook.yml.

    A home-folder path, the private SSH alias, the owner's name or an e-mail address counts; the public URL Lockstep
    installs from does not.
    """
    found = []
    for name in ("AGENTS.md", "pyproject.toml", "lefthook.yml"):
        path = repo / name
        if path.exists():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if _OWNER.search(line.replace(LOCKSTEP_URL, "")):
                    found.append(f"{name}:{number}: {line.strip()}")
    return found


def render(tmp_path: Path, *data: str) -> Path:
    if not shutil.which("uvx"):
        pytest.skip("uvx is not installed")
    src = tmp_path / "src"
    src.mkdir()
    shutil.copy(ROOT / "copier.yml", src)
    shutil.copytree(ROOT / "template", src / "template", ignore=shutil.ignore_patterns(".venv", "__pycache__"))
    out = tmp_path / "out"
    args = ["uvx", "copier", "copy", "--trust", "--defaults", "--skip-tasks", "--data", "project_name=demo",
            "--data", "description=Demo", *[x for d in data for x in ("--data", d)], str(src), str(out)]
    subprocess.run(args, check=True, capture_output=True, text=True, timeout=300)
    return out


@pytest.mark.req("starter-template/default-copy-has-no-machine-bound-parts", existing=True)
def test_default_copy_has_no_machine_bound_parts(tmp_path):
    out = render(tmp_path)
    hooks = (out / "lefthook.yml").read_text()
    assert "remotes:" not in hooks and "name: no-env-file" in hooks and "name: secrets-staged" in hooks
    assert machine_bound(out) == []
    assert "authors" not in (out / "pyproject.toml").read_text()
    answers = (out / ".copier-answers.yml").read_text()
    for line in ("code2_workspace: false",):
        assert line in answers


@pytest.mark.req("starter-template/workspace-copy-keeps-the-remote", existing=True)
def test_workspace_copy_keeps_the_remote(tmp_path):
    out = render(tmp_path, "code2_workspace=true")
    hooks = (out / "lefthook.yml").read_text()
    assert "github-personal:BrianMills2718/code2-workspace.git" in hooks and "hooks/base.yml" in hooks
    assert "`~/code2/AGENTS.md`" in (out / "AGENTS.md").read_text()
    assert "git_user_name: BrianMills2718" in (out / ".copier-answers.yml").read_text()


@pytest.mark.req("starter-template/the-template-is-served-from-here", existing=True)
def test_the_template_is_served_from_here():
    copier = (ROOT / "copier.yml").read_text()
    assert "_subdirectory: template" in copier and ADDRESS in copier
    assert f"copier copy --trust {ADDRESS}" in (ROOT / "README.md").read_text()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name)
    env = {"PATH": os.environ["PATH"], "HOME": str(repo.parent), "TMPDIR": str(repo.parent), "TEMP": str(repo.parent), "TMP": str(repo.parent), "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", "-C", str(repo), "add", name], check=True, env=env)
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           "commit", "-m", name], capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    return done.stdout + done.stderr


def _lefthook_runnable() -> bool:
    exe = shutil.which("lefthook")
    if not exe:
        return False
    try:
        return subprocess.run([exe, "version"], capture_output=True, timeout=10).returncode == 0
    except OSError:
        return False


@pytest.mark.skip_ok("lefthook is optional on Windows hosts")
@pytest.mark.req("starter-template/a-moved-copy-and-a-worktree-still-run-the-hooks", existing=True)
def test_a_moved_copy_and_a_worktree_still_run_the_hooks(tmp_path):
    if not _lefthook_runnable():
        pytest.skip("lefthook is not runnable on this host")
    out = render(tmp_path)
    for hook in ("pre-commit", "pre-push"):
        script = out / ".githooks" / hook
        assert os.access(script, os.X_OK) and f"lefthook run {hook}" in script.read_text()
        assert not _OWNER.search(script.read_text()) and "/home/" not in script.read_text()
    tasks = (ROOT / "copier.yml").read_text()
    assert "git config --local core.hooksPath .githooks" in tasks and "lefthook install" not in tasks
    assert "no_auto_install: true" in (out / "lefthook.yml").read_text()
    (out / "lefthook.yml").write_text("pre-commit:\n  jobs:\n    - name: marker\n      run: echo HOOK-MARKER\n")
    subprocess.run(["git", "init", "-q", "-b", "main", str(out)], check=True)
    subprocess.run(["git", "-C", str(out), "config", "--local", "core.hooksPath", ".githooks"], check=True)
    subprocess.run(["git", "-C", str(out), "add", "-A"], check=True)  # a worktree checks out only committed files
    assert "HOOK-MARKER" in _commit(out, "first")
    moved = tmp_path / "moved"
    out.rename(moved)
    assert "HOOK-MARKER" in _commit(moved, "after-move")
    tree = tmp_path / "tree"
    subprocess.run(["git", "-C", str(moved), "worktree", "add", "-q", "-b", "side", str(tree)], check=True)
    assert "HOOK-MARKER" in _commit(tree, "in-worktree")


@pytest.mark.req("starter-template/a-commit-in-a-fresh-copy-rewrites-the-results-page")
def test_a_commit_in_a_fresh_copy_rewrites_the_results_page(tmp_path):
    out = render(tmp_path)
    script = out / ".githooks" / "post-commit"
    assert os.access(script, os.X_OK) and "lefthook run post-commit" in script.read_text()
    hooks = (out / "lefthook.yml").read_text()
    assert "post-commit:" in hooks and "lockstep check project" in hooks.split("post-commit:", 1)[1]
    make = (out / "Makefile").read_text()
    assert make.count("lockstep record-tree") == 2  # after the last rewrite, and on a test failure
    assert "docs/generated/wiki/results.md" in (out / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_machine_bound_names_each_mention(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Rules: `~/code2/AGENTS.md`\n")
    (tmp_path / "pyproject.toml").write_text(f'x = "{LOCKSTEP_URL}.git"\n')
    assert machine_bound(tmp_path) == ["AGENTS.md:1: Rules: `~/code2/AGENTS.md`"]


@pytest.mark.req("starter-template/default-and-workspace-copies-omit-lockstep-fast-from-pre-commit-and-keep-pre-push", existing=True)
def test_default_and_workspace_copies_omit_lockstep_fast_from_pre_commit_and_keep_pre_push(tmp_path):
    import yaml

    default_dir = tmp_path / "default"
    workspace_dir = tmp_path / "workspace"
    default_dir.mkdir()
    workspace_dir.mkdir()
    default_out = render(default_dir)
    workspace_out = render(workspace_dir, "code2_workspace=true")

    default_hooks = yaml.safe_load((default_out / "lefthook.yml").read_text(encoding="utf-8"))
    pre_jobs = default_hooks["pre-commit"]["jobs"]
    assert [j["name"] for j in pre_jobs] == ["no-env-file", "secrets-staged"]
    pre_text = yaml.safe_dump(default_hooks["pre-commit"])
    assert "lockstep-fast" not in pre_text and "make fast" not in pre_text and "lockstep check project" not in pre_text

    workspace_hooks = yaml.safe_load((workspace_out / "lefthook.yml").read_text(encoding="utf-8"))
    assert "pre-commit" not in workspace_hooks

    for label, out, hooks in (("default", default_out, default_hooks), ("workspace", workspace_out, workspace_hooks)):
        post_jobs = hooks["post-commit"]["jobs"]
        assert any(j["name"] == "results-page" and "lockstep check project" in j["run"] for j in post_jobs), label
        push_jobs = hooks["pre-push"]["jobs"]
        assert any(j["name"] == "lockstep-fast" and j["run"].strip() == "make fast" for j in push_jobs), label
        agents = (out / "AGENTS.md").read_text(encoding="utf-8")
        assert "runs on commit" not in agents and "`make fast` runs on push" in agents, label


@pytest.mark.req("starter-template/fresh-copy-ships-portable-decisions-md-with-ruled-out-table")
def test_fresh_copy_ships_portable_decisions_md_with_ruled_out_table(tmp_path):
    from lockstep.checks_domain import check_sources as sources_check
    from lockstep.checks_domain.check_sources import read_decisions
    from lockstep.plumbing.layout_io import misplaced_documents

    out = render(tmp_path)
    decisions_path = out / "docs/decisions/DECISIONS.md"
    assert decisions_path.is_file()
    assert not list((out / "docs/decisions").glob("0001-*.md"))
    text = decisions_path.read_text(encoding="utf-8")
    assert _OWNER.search(text) is None
    assert "## Accepted Decisions" in text
    assert "## Ruled Out (Do Not Re-Propose Without New Evidence)" in text
    assert "decisions/DECISIONS.md" in (out / "docs/GUIDE.md").read_text(encoding="utf-8")
    assert "docs/decisions/DECISIONS.md" in (out / "AGENTS.md").read_text(encoding="utf-8")
    assert "{% if _copier_operation == 'update' %}docs/decisions/DECISIONS.md{% endif %}" in (ROOT / "copier.yml").read_text(encoding="utf-8")
    (first,) = read_decisions(out)
    assert first.file == "docs/decisions/DECISIONS.md"
    assert first.paths == ["docs/architecture/model.c4"]
    assert not [i for i in sources_check.check(out) if i.source == "missing"]
    _git(out, "init", "-q", "-b", "main")
    _git(out, "add", "-A")
    assert misplaced_documents(out) == []


@pytest.mark.req("starter-template/a-rendered-copy-has-both-hook-files", existing=True)
def test_a_rendered_copy_has_both_hook_files(tmp_path):
    import json
    out = render(tmp_path)
    for rel in (".claude/settings.json", ".codex/hooks.json"):
        config = json.loads((out / rel).read_text())
        commands = [h["command"] for g in config["hooks"]["PreToolUse"] for h in g["hooks"]]
        assert commands and all(
            "--git-common-dir" in c and "uv run" in c and "lockstep-hook" in c and "PCW_MODE" not in c
            for c in commands
        ), rel
        assert any("Edit" in g["matcher"] or "apply_patch" in g["matcher"] for g in config["hooks"]["PreToolUse"])
    assert "--client codex" in (out / ".codex/hooks.json").read_text()
    assert "docs/links.json" in (out / ".gitignore").read_text().splitlines()


@pytest.mark.req("starter-template/a-rendered-copy-s-decision-governs-a-real-file", existing=True)
def test_a_rendered_copy_s_decision_governs_a_real_file(tmp_path):
    from lockstep.checks_domain.check_sources import read_decisions as read
    out = render(tmp_path)
    assert not list((out / "docs/decisions").glob("0001-*.md"))
    (first,) = read(out)
    assert first.file == "docs/decisions/DECISIONS.md"
    assert first.raw == ["docs/architecture/model.c4"] and first.paths == ["docs/architecture/model.c4"]


def _git(repo: Path, *args: str) -> None:
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1"}
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
        env.pop(name, None)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True, text=True, env=env)


@pytest.mark.req("starter-template/a-fresh-copy-refuses-an-unplanned-source-file")
@pytest.mark.req("edit-guard/a-fresh-template-copy-refuses-an-unplanned-source-file")
def test_a_fresh_copy_refuses_an_unplanned_source_file(tmp_path):
    import json
    import sys

    import yaml

    out = render(tmp_path)
    plan = yaml.safe_load((out / "lockstep.yaml").read_text())
    assert plan["profile"] == "lean"
    assert plan["generated_wiki"] is True and plan["file_index"] is True
    assert plan["checks"]["docs"] == "block"
    assert "layout" not in plan and "governed" not in plan and "fixed" not in plan
    for rel in ("src/demo/__init__.py", "src/demo/contracts.py", "src/demo/core.py", "src/demo/cli.py"):
        text = (out / rel).read_text()
        assert "[[[" + "cog" not in text, rel
    assert "class VersionInfo" in (out / "src/demo/contracts.py").read_text()
    core_text = (out / "src/demo/core.py").read_text()
    assert "Implements: core/reports-its-version" in core_text and "Status:" in core_text
    (out / "docs" / "generated" / "wiki").mkdir(parents=True, exist_ok=True)
    (out / "docs" / "INDEX.md").write_text("# Index\n", encoding="utf-8")
    (out / "docs" / "generated" / "wiki" / "core.md").write_text("# core\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PCW_MODE"}
    for gen_rel in ("docs/INDEX.md", "docs/generated/wiki/core.md"):
        call_gen = {"tool_name": "Write", "tool_input": {"file_path": str(out / gen_rel), "content": "# hacked\n"}}
        done = subprocess.run([sys.executable, "-c", "from lockstep.guard_domain.edit_guard import main; raise SystemExit(main())"],
                              input=json.dumps(call_gen), cwd=out, capture_output=True, text=True, env=env, timeout=60)
        decision = json.loads(done.stdout)["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny" and "openspec/specs/" in decision["permissionDecisionReason"], gen_rel
    call_py = {"tool_name": "Write", "tool_input": {"file_path": str(out / "src/demo/extra.py"), "content": "x = 1\n"}}
    ok = subprocess.run([sys.executable, "-c", "from lockstep.guard_domain.edit_guard import main; raise SystemExit(main())"],
                        input=json.dumps(call_py), cwd=out, capture_output=True, text=True, env=env, timeout=60)
    assert not ok.stdout.strip() or json.loads(ok.stdout)["hookSpecificOutput"]["permissionDecision"] != "deny"
    for settings in (".claude/settings.json", ".codex/hooks.json"):
        post = json.loads((out / settings).read_text())["hooks"]["PostToolUse"]
        assert any("lockstep refresh" in h["command"] for row in post for h in row["hooks"]), settings
    assert "lockstep check --repo . --base" in (out / "Makefile").read_text()


@pytest.mark.slow
@pytest.mark.req("starter-template/an-update-of-an-older-copy-keeps-it-without-a-plan", existing=True)
def test_an_update_of_an_older_copy_keeps_it_without_a_plan(tmp_path):
    import sys

    if not shutil.which("uvx"):
        pytest.skip("uvx is not installed")
    old_ref = "2e8791447"  # the template just before it shipped lockstep.yaml (#1027)
    if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{old_ref}^{{commit}}"]).returncode != 0:
        pytest.skip(f"commit {old_ref} is not in this clone")
    src = tmp_path / "src"
    src.mkdir()
    archive = subprocess.run(["git", "-C", str(ROOT), "archive", old_ref, "copier.yml", "template"],
                             check=True, capture_output=True)
    subprocess.run(["tar", "-x", "-C", str(src)], input=archive.stdout, check=True)
    _git(src, "init", "-q", "-b", "main")
    _git(src, "add", "-A")
    _git(src, "commit", "-qm", "old")
    _git(src, "tag", "v1")
    out = tmp_path / "out"
    base = ["uvx", "copier"]
    subprocess.run([*base, "copy", "--trust", "--defaults", "--skip-tasks", "--vcs-ref", "v1", "--data",
                    "project_name=demo", "--data", "description=Demo", str(src), str(out)],
                   check=True, capture_output=True, text=True, timeout=300)
    assert not (out / "lockstep.yaml").exists()
    starters = {p.name: p.read_text() for p in (out / "src/demo").glob("*.py")}
    assert "Implements: core/reports-its-version" in starters["core.py"]
    _git(out, "init", "-q", "-b", "main")
    _git(out, "add", "-A")
    _git(out, "commit", "-qm", "copy")
    shutil.rmtree(src / "template")
    shutil.copy(ROOT / "copier.yml", src / "copier.yml")
    shutil.copytree(ROOT / "template", src / "template", ignore=shutil.ignore_patterns(".venv", "__pycache__"))
    _git(src, "add", "-A")
    _git(src, "commit", "-qm", "new")
    _git(src, "tag", "v2")
    subprocess.run([*base, "update", "--trust", "--defaults", "--skip-tasks", "--vcs-ref", "v2"], cwd=out,
                   check=True, capture_output=True, text=True, timeout=300)
    assert not (out / "lockstep.yaml").exists()
    assert {p.name: p.read_text() for p in (out / "src/demo").glob("*.py")} == starters
    assert "lockstep check project" in (out / "AGENTS.md").read_text()
    trace = subprocess.run([sys.executable, "-c", "import sys; from lockstep.cli import cli; "
                            "sys.argv = ['lockstep', 'check', 'trace', '--repo', '.']; raise SystemExit(cli())"],
                           cwd=out, capture_output=True, text=True, timeout=120)
    assert trace.returncode == 0, trace.stdout + trace.stderr
    _git(out, "add", "-A")
    _git(out, "commit", "-qm", "update")
    (out / "src/demo/extra.py").write_text("x = 1\n")
    _git(out, "add", "-A")
    _git(out, "commit", "-qm", "change")
    whole = subprocess.run([sys.executable, "-c", "import sys; from lockstep.cli import cli; "
                            "sys.argv = ['lockstep', 'check', '--repo', '.', '--base', 'HEAD~1']; raise SystemExit(cli())"],
                           cwd=out, capture_output=True, text=True, timeout=120)
    assert whole.returncode == 0 and "decision=allow" in whole.stdout, whole.stdout + whole.stderr


@pytest.mark.slow
@pytest.mark.req("starter-template/a-default-copy-with-no-remote-passes-make-check", existing=True)
def test_a_default_copy_with_no_remote_passes_make_check(tmp_path):
    if not (shutil.which("uvx") and shutil.which("openspec")):
        pytest.skip("uvx or openspec is not installed")
    src = tmp_path / "src"
    src.mkdir()
    shutil.copy(ROOT / "copier.yml", src)
    shutil.copytree(ROOT / "template", src / "template", ignore=shutil.ignore_patterns(".venv", "__pycache__"))
    out = tmp_path / "out"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "VIRTUAL_ENV", "PYTHONPATH"))}
    copied = subprocess.run(
        ["uvx", "copier", "copy", "--trust", "--defaults", "--data", "project_name=demo-project",
         "--data", "package_name=demo", "--data", "description=Demo", str(src), str(out)],
        capture_output=True, text=True, env=env, timeout=900,
    )
    assert copied.returncode == 0, copied.stdout[-3000:] + copied.stderr[-3000:]
    for command in (["uv", "build", "--wheel"], ["uv", "run", "python", "-c", "import demo; import demo.core"]):
        result = subprocess.run(command, cwd=out, capture_output=True, text=True, env=env, timeout=180)
        assert result.returncode == 0, result.stdout + result.stderr
    constructor = out / ".code2check" / "constructor.py"
    constructor.parent.mkdir(exist_ok=True)
    constructor.write_text(
        '"""Example for the generated documentation linter settings."""\n\n'
        'class Example:\n'
        '    """Store a value."""\n\n'
        '    def __init__(self, value: str) -> None:\n'
        '        """Set the initial value.\n\n'
        '        Args:\n'
        '            value: The initial value.\n'
        '        """\n'
        '        self.value = value\n',
    )
    for linter in ("pydoclint", "interrogate"):
        result = subprocess.run(
            ["uv", "run", linter, str(constructor)], cwd=out, capture_output=True, text=True, env=env, timeout=60,
        )
        assert result.returncode == 0, result.stdout + result.stderr
    _git(out, "add", "-A")
    _git(out, "commit", "-qm", "first", "--no-verify")
    done = subprocess.run(["make", "check"], cwd=out, capture_output=True, text=True, env=env, timeout=900)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    assert (out / "docs/INDEX.md").is_file() and (out / "docs/generated/files.md").is_file()
    (out / "src/demo/extra.py").write_text('"""A normal module added without layout rows."""\n')
    _git(out, "add", "src/demo/extra.py")
    subprocess.run(["uv", "run", "lockstep", "check", "project"], cwd=out, check=True, capture_output=True, text=True, env=env, timeout=180)
    _git(out, "add", "-A")
    _git(out, "commit", "-qm", "extra", "--no-verify")
    allowed = subprocess.run(["make", "check"], cwd=out, capture_output=True, text=True, env=env, timeout=900)
    assert allowed.returncode == 0, allowed.stdout[-2000:] + allowed.stderr[-2000:]


@pytest.mark.req("starter-template/a-fresh-copy-has-the-wiki-and-checks-it")
def test_a_fresh_copy_has_the_wiki_and_checks_it(tmp_path):
    out = render(tmp_path)
    assert "generated_wiki: true" in (out / "lockstep.yaml").read_text(encoding="utf-8")
    assert "docs: block" in (out / "lockstep.yaml").read_text(encoding="utf-8")
    assert not (out / "wiki/index.md").exists()
    assert "index.md" not in {p.name for p in (out / "docs").iterdir()}
    makefile = (out / "Makefile").read_text(encoding="utf-8")
    fast_body = makefile.split("\nfast:\n", 1)[1].split("\ncheck:", 1)[0]
    assert "lockstep check layout" in fast_body and "lockstep check docs" in fast_body and "lockstep check docmeta" in fast_body
    assert "python -m lockstep.checks_domain.project_wiki" in makefile and "lockstep check docmeta" in makefile
    for name in ("AGENTS.md", "docs/GUIDE.md", "README.md"):
        text = (out / name).read_text(encoding="utf-8")
        assert "docs/INDEX.md" in text and "docs/generated/files.md" in text, name
    assert "pointer-only; never paste spec prose" not in (out / "AGENTS.md").read_text(encoding="utf-8")


@pytest.mark.req("starter-template/both-clients-get-the-index-at-session-start")
def test_both_clients_get_the_index_at_session_start(tmp_path):
    import json

    out = render(tmp_path)
    routing = out / "docs/INDEX.md"
    routing.parent.mkdir(parents=True, exist_ok=True)
    front_door = "# Repository Routing Index\n\n- core\n"
    routing.write_text(front_door, encoding="utf-8")
    wiki = out / "docs/generated/wiki/index.md"  # `make check` writes it; this render skips the copier tasks
    wiki.parent.mkdir(parents=True, exist_ok=True)
    index = "# Wiki\n\n- [greeter](greeter.md): says hello\n"
    wiki.write_text(index, encoding="utf-8")
    from lockstep.plumbing.shell_exec import shell_command
    for settings in (".claude/settings.json", ".codex/hooks.json"):
        groups = json.loads((out / settings).read_text(encoding="utf-8"))["hooks"]["SessionStart"]
        command = groups[0]["hooks"][0]["command"]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": out.as_posix()}
        run = subprocess.run(shell_command(command), cwd=out, env=env, capture_output=True, text=True, check=True)
        got = json.loads(run.stdout)["hookSpecificOutput"]
        assert got["hookEventName"] == "SessionStart" and front_door in got["additionalContext"], settings
    # Removing docs/INDEX.md falls back cleanly to docs/generated/wiki/index.md.
    routing.unlink()
    for settings in (".claude/settings.json", ".codex/hooks.json"):
        groups = json.loads((out / settings).read_text(encoding="utf-8"))["hooks"]["SessionStart"]
        command = groups[0]["hooks"][0]["command"]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": out.as_posix()}
        run = subprocess.run(shell_command(command), cwd=out, env=env, capture_output=True, text=True, check=True)
        got = json.loads(run.stdout)["hookSpecificOutput"]
        assert got["hookEventName"] == "SessionStart" and index in got["additionalContext"], settings


@pytest.mark.req("starter-template/a-fresh-copy-has-its-homes-and-no-misplaced-document")
def test_a_fresh_copy_has_its_homes_and_no_misplaced_document(tmp_path):
    import json
    import yaml

    from lockstep.checks_cli import run as run_check
    from lockstep.checks_domain.check_layout import check as whole_tree_check
    from lockstep.checks_domain.project_docstrings import project as project_docs
    from lockstep.plumbing.layout_io import misplaced_documents

    out = render(tmp_path)
    homes = yaml.safe_load((out / "lockstep.yaml").read_text(encoding="utf-8"))["document_homes"]
    for root in ("docs/INDEX.md", "docs/generated/", "docs/GUIDE.md", "research/", "proposals/", "experiments/",
                 "evidence/", "evals/", "human-facing/", "deployment/", "operations/", "datasets/",
                 "docs/UI_MODEL.md", "docs/REVIEW_BRIEF.md"):
        assert root in homes, root
    assert "wiki/" not in homes
    assert ".lockstep/" in (out / ".gitignore").read_text(encoding="utf-8")
    assert (out / "research/raw/.gitkeep").is_file() and (out / "research/README.md").is_file()
    assert not (out / "docs/GOAL.sources.json").exists()
    goal_md = (out / "docs/GOAL.md").read_text(encoding="utf-8")
    assert "goal_provenance.py" not in goal_md and "Out of Scope" in goal_md
    oq = json.loads((out / "docs/planning/open-questions.json").read_text(encoding="utf-8"))
    assert oq == {"questions": []}
    agents = (out / "AGENTS.md").read_text(encoding="utf-8")
    assert "research/" in agents and "docs/generated/" in agents
    _git(out, "init", "-q", "-b", "main")
    project_docs(out)
    # what the skipped copier tasks would write: the docs site's copy of the specs and optional UI model
    for rel in ("docs/specs/core/spec.md", "docs/UI_MODEL.md"):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text("# x\n", encoding="utf-8")
    _git(out, "add", "-A")
    assert misplaced_documents(out) == []
    assert whole_tree_check(out)["decision"] == "allow"
    assert run_check(["docs", "--repo", str(out)]) == 0
    # Negative check: a Markdown file outside every declared home must be blocked even without layout: rows.
    (out / "stray_notes.md").write_text("# stray\n", encoding="utf-8")
    _git(out, "add", "stray_notes.md")
    assert any("stray_notes.md" in p for p in misplaced_documents(out))
    blocked = whole_tree_check(out)
    assert blocked["decision"] == "block" and any("stray_notes.md" in f["reason"] for f in blocked["files"])


@pytest.mark.skip_ok("lefthook is optional on Windows hosts")
def test_template_fetches_remote_hooks_and_links_generated_wiki(tmp_path):
    """Issue #1135: README links generated wiki + file index, and .githooks fetches lefthook remotes once."""
    if not _lefthook_runnable():
        pytest.skip("lefthook is not runnable on this host")
    out = render(tmp_path)
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "(docs/INDEX.md)" in readme and "(docs/generated/files.md)" in readme
    rem = tmp_path / "remote-hooks"
    rem.mkdir()
    _git(rem, "init", "-q", "-b", "main")
    (rem / "base.yml").write_text("pre-commit:\n  jobs:\n    - name: from-remote\n      run: echo REMOTE-HOOK-RAN\n")
    _git(rem, "add", "-A")
    _git(rem, "commit", "-qm", "init")
    (out / "lefthook.yml").write_text(
        f"remotes:\n  - git_url: {rem}\n    ref: main\n    configs:\n      - base.yml\n"
        "no_auto_install: true\npre-commit:\n  jobs:\n    - name: local\n      run: echo LOCAL-HOOK-RAN\n",
        encoding="utf-8",
    )
    _git(out, "init", "-q", "-b", "main")
    _git(out, "config", "--local", "core.hooksPath", ".githooks")
    before = (out / ".githooks/pre-commit").read_text(encoding="utf-8")
    _git(out, "add", "-A")
    output = _commit(out, "check-remote")
    assert "REMOTE-HOOK-RAN" in output and "LOCAL-HOOK-RAN" in output
    assert (out / ".git/info/lefthook-remotes").is_dir()
    assert (out / ".githooks/pre-commit").read_text(encoding="utf-8") == before
    # Failing remote fetch must fail closed loudly rather than silently skipping shared security hooks.
    import sys
    def _rm_ro(fn, p, _exc):
        os.chmod(p, 0o700)
        fn(p)
    rm_kw = {"onexc": _rm_ro} if sys.version_info >= (3, 12) else {"onerror": _rm_ro}
    shutil.rmtree(out / ".git/info/lefthook-remotes", **rm_kw)
    (out / "lefthook.yml").write_text(
        "remotes:\n  - git_url: /nonexistent/remote-hooks.git\n    ref: main\n    configs:\n      - base.yml\n"
        "no_auto_install: true\npre-commit:\n  jobs:\n    - name: local\n      run: echo LOCAL-HOOK-RAN\n",
        encoding="utf-8",
    )
    (out / "broken-remote").write_text("x")
    env = {"PATH": os.environ["PATH"], "HOME": str(out.parent), "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", "-C", str(out), "add", "lefthook.yml", "broken-remote"], check=True, env=env)
    failed = subprocess.run(["git", "-C", str(out), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                             "commit", "-m", "fail-closed"], capture_output=True, text=True, env=env)
    assert failed.returncode != 0 and "ALLOW_MISSING_LEFTHOOK_REMOTES=1" in failed.stderr
    bypass = subprocess.run(["git", "-C", str(out), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                             "commit", "-m", "bypass-once"], capture_output=True, text=True,
                            env={**env, "ALLOW_MISSING_LEFTHOOK_REMOTES": "1"})
    assert bypass.returncode == 0 and "LOCAL-HOOK-RAN" in (bypass.stdout + bypass.stderr)


@pytest.mark.req("edit-guard/lockstep-init-and-the-starter-template-install-antigravity-hooks-without-overwriting-others")
def test_init_and_template_install_antigravity_hooks_without_overwriting_others(tmp_path):
    import json

    from lockstep.guard_domain.init_repo import init_repo

    # 1. lockstep init merges "lockstep" into .agents/hooks.json while preserving existing named hooks.
    repo = tmp_path / "init-repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".agents").mkdir()
    existing = {"custom-lint": {"PostToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "echo lint"}]}]}}
    (repo / ".agents/hooks.json").write_text(json.dumps(existing), encoding="utf-8")
    assert init_repo(repo, owner="Acme") == 0
    first_bytes = (repo / ".agents/hooks.json").read_bytes()
    assert init_repo(repo, owner="Acme") == 0
    assert (repo / ".agents/hooks.json").read_bytes() == first_bytes
    merged = json.loads(first_bytes.decode("utf-8"))
    assert merged["custom-lint"] == existing["custom-lint"]
    assert "--client antigravity" in merged["lockstep"]["PreToolUse"][0]["hooks"][0]["command"]
    assert "--client antigravity" in merged["lockstep"]["PostToolUse"][0]["hooks"][0]["command"]

    # 2. Rendered template includes .agents/hooks.json with PreToolUse, PostToolUse, and flat SessionStart.
    tpl_dir = tmp_path / "tpl"
    tpl_dir.mkdir()
    out = render(tpl_dir)
    cfg = json.loads((out / ".agents/hooks.json").read_text(encoding="utf-8"))["lockstep"]
    assert "--client antigravity" in cfg["PreToolUse"][0]["hooks"][0]["command"]
    assert "--client antigravity" in cfg["PostToolUse"][0]["hooks"][0]["command"]
    routing = out / "docs/INDEX.md"
    routing.parent.mkdir(parents=True, exist_ok=True)
    front_door = "# Repository Routing Index\n\n- core\n"
    routing.write_text(front_door, encoding="utf-8")
    wiki = out / "docs/generated/wiki/index.md"
    wiki.parent.mkdir(parents=True, exist_ok=True)
    index = "# Wiki\n\n- [core](core.md): core\n"
    wiki.write_text(index, encoding="utf-8")
    from lockstep.plumbing.shell_exec import shell_command
    # Antigravity runs hook commands with CWD = directory containing hooks.json (.agents/).
    run = subprocess.run(shell_command(cfg["SessionStart"][0]["command"]), cwd=out / ".agents",
                         capture_output=True, text=True, check=True)
    got = json.loads(run.stdout)
    assert front_door in got["injectSteps"][0]["systemMessage"]["systemMessage"]
    routing.unlink()
    run_fb = subprocess.run(shell_command(cfg["SessionStart"][0]["command"]), cwd=out / ".agents",
                            capture_output=True, text=True, check=True)
    got_fb = json.loads(run_fb.stdout)
    assert index in got_fb["injectSteps"][0]["systemMessage"]["systemMessage"]


@pytest.mark.req("session-start/fresh-copier-copy-includes-portable-criteria-list-json-starter", existing=True)
def test_fresh_copier_copy_includes_portable_criteria_list_starter(tmp_path):
    import json

    from lockstep.ship_domain import delivery_gate

    out = render(tmp_path)
    cpath = out / "criteria-list.json"
    assert cpath.is_file()
    raw = cpath.read_text(encoding="utf-8")
    assert _OWNER.search(raw) is None
    assert json.loads(raw) == {"lists": []}
    assert delivery_gate.refusal(out, "", None, lambda _s: None) is None
    copier_text = (ROOT / "copier.yml").read_text(encoding="utf-8")
    assert "{% if _copier_operation == 'update' %}docs/REVIEW_BRIEF.md{% endif %}" in copier_text


@pytest.mark.req("starter-template/fresh-copy-includes-ty-ast-grep-rules-ruff-import-linter-no-cache-and-diff-scoped-mutmut", existing=True)
def test_fresh_copy_includes_piloted_verification_stack(tmp_path):
    import tomllib
    import yaml

    out = render(tmp_path)
    makefile = (out / "Makefile").read_text(encoding="utf-8")
    assert "ruff check src tests" in makefile
    assert "lint-imports --no-cache" in makefile
    assert "typecheck-fast:" in makefile and "ty check" in makefile
    assert "lint-ast:" in makefile and "ast-grep scan" in makefile
    assert "mutation-diff:" in makefile and "git diff --name-only" in makefile and "mutmut run" in makefile

    pyproject = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))
    dev_deps = pyproject["dependency-groups"]["dev"]
    assert any(d.startswith("ruff") for d in dev_deps)
    assert any(d.startswith("import-linter") for d in dev_deps)
    assert "ruff" in pyproject["tool"]
    assert pyproject["tool"]["ty"]["src"]["include"] == ["src/demo"]
    assert pyproject["tool"]["mutmut"]["source_paths"] == ["src/demo/"]
    assert any(d.startswith("mutmut") for d in pyproject["project"]["optional-dependencies"]["mutation"])

    sg = yaml.safe_load((out / "sgconfig.yml").read_text(encoding="utf-8"))
    assert sg["ruleDirs"] == ["rules/ast-grep"]
    bare = yaml.safe_load((out / "rules/ast-grep/no-bare-except.yml").read_text(encoding="utf-8"))
    shell_rule = yaml.safe_load((out / "rules/ast-grep/no-subprocess-shell-true.yml").read_text(encoding="utf-8"))
    assert bare["id"] == "no-bare-except" and bare["rule"]["kind"] == "except_clause"
    assert shell_rule["id"] == "no-subprocess-shell-true" and shell_rule["rule"]["kind"] == "call"
    assert shell_rule["rule"]["has"]["has"]["kind"] == "keyword_argument"

    gitignore = (out / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "mutants/" in gitignore and ".mutmut-cache" in gitignore

    hooks = yaml.safe_load((out / "lefthook.yml").read_text(encoding="utf-8"))
    assert [j["name"] for j in hooks["pre-commit"]["jobs"]] == ["no-env-file", "secrets-staged"]
    assert (out / "docs/decisions/DECISIONS.md").is_file()

    for rel in ("Makefile", "pyproject.toml", "sgconfig.yml", "rules/ast-grep/no-bare-except.yml",
                "rules/ast-grep/no-subprocess-shell-true.yml", ".gitignore", "AGENTS.md"):
        text = (out / rel).read_text(encoding="utf-8").replace(LOCKSTEP_URL, "")
        assert _OWNER.search(text) is None, rel


@pytest.mark.skip_ok("ast-grep is optional on Windows hosts")
@pytest.mark.req("starter-template/rendered-ast-grep-rules-flag-bare-except-and-generalized-shell-true-calls", existing=True)
def test_rendered_ast_grep_rules_flag_bare_except_and_generalized_shell_true_calls(tmp_path):
    if not shutil.which("ast-grep"):
        pytest.skip("ast-grep is not installed")
    out = render(tmp_path)
    clean = subprocess.run(["ast-grep", "scan"], cwd=out, capture_output=True, text=True, timeout=60)
    assert clean.returncode == 0, clean.stdout + clean.stderr

    (out / "src/demo/bad.py").write_text(
        '"""Intentional violations for ast-grep guard test."""\n'
        "from subprocess import run as exec_cmd\n\n"
        "def bad() -> None:\n"
        '    exec_cmd("echo hi", shell=True)\n'
        "    try:\n"
        "        pass\n"
        "    except:\n"
        "        pass\n",
        encoding="utf-8",
    )
    bad = subprocess.run(["ast-grep", "scan"], cwd=out, capture_output=True, text=True, timeout=60)
    combined = bad.stdout + bad.stderr
    assert bad.returncode != 0
    assert "no-bare-except" in combined and "no-subprocess-shell-true" in combined


@pytest.mark.skip_ok("requires POSIX sh and symlinks")
@pytest.mark.req("starter-template/typecheck-fast-and-lint-ast-fail-closed-with-install-hints-when-tools-are-absent", existing=True)
def test_typecheck_fast_and_lint_ast_fail_closed_with_install_hints_when_tools_are_absent(tmp_path):
    make_bin = shutil.which("make")
    sh_bin = shutil.which("sh")
    if not (make_bin and sh_bin):
        pytest.skip("make or sh is not installed")
    out = render(tmp_path)
    emptybin = tmp_path / "emptybin"
    emptybin.mkdir()
    try:
        (emptybin / "make").symlink_to(make_bin)
        (emptybin / "sh").symlink_to(sh_bin)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Windows requires symlink privilege")
        raise
    env = {"PATH": str(emptybin), "HOME": str(tmp_path)}

    ty_run = subprocess.run([make_bin, "typecheck-fast"], cwd=out, env=env, capture_output=True, text=True, timeout=30)
    assert ty_run.returncode != 0
    assert "uv tool install ty" in (ty_run.stdout + ty_run.stderr)

    sg_run = subprocess.run([make_bin, "lint-ast"], cwd=out, env=env, capture_output=True, text=True, timeout=30)
    assert sg_run.returncode != 0
    assert "uv tool install ast-grep-cli" in (sg_run.stdout + sg_run.stderr)


@pytest.mark.req("init-repo/fresh-copy-agents-md-includes-core-model-above-ui-object-model-and-lockstep-specs-markers", existing=True)
def test_fresh_copy_agents_md_includes_core_model_above_ui_object_model_and_specs_markers(tmp_path):
    from lockstep.checks_domain import check_instructions as instructions
    from lockstep.checks_domain.project_docstrings import project

    out = render(tmp_path)
    agents_path = out / "AGENTS.md"
    agents = agents_path.read_text(encoding="utf-8")
    core_pos = agents.find("## Core Model")
    ui_pos = agents.find("## UI Object Model")
    start_pos = agents.find("<!-- lockstep:specs:start -->")
    end_pos = agents.find("<!-- lockstep:specs:end -->")
    assert core_pos != -1 and ui_pos != -1 and core_pos < ui_pos
    assert start_pos != -1 and end_pos != -1 and core_pos < start_pos < end_pos < ui_pos
    assert "- [core](openspec/specs/core/spec.md)" in agents[start_pos:end_pos]
    assert machine_bound(out) == []
    assert agents_path.stat().st_size <= instructions.ROOT_CAP
    assert instructions.check(out, chain=[]).findings == []
    assert "AGENTS.md" not in project(out, check=True)
    makefile = (out / "Makefile").read_text(encoding="utf-8")
    assert "lockstep check core-model --base origin/main" in makefile


@pytest.mark.req("starter-template/default-copy-uses-cross-platform-hooks-and-embeds-the-arch-diagram-markers")
def test_default_copy_uses_cross_platform_hooks_and_embeds_arch_diagram_markers(tmp_path):
    out = render(tmp_path)
    hooks = (out / "lefthook.yml").read_text(encoding="utf-8")
    assert "grep -E" not in hooks and "> /dev/null" not in hooks
    arc42 = (out / "docs/architecture/arc42.md").read_text(encoding="utf-8")
    assert "<!-- lockstep arch-diagram -->" in arc42 and "<!-- /lockstep arch-diagram -->" in arc42
    assert "```mermaid\nflowchart TD" in arc42
    assert 'cli["Command line (demo.cli)"]' in arc42
    lockstep_yaml = (out / "lockstep.yaml").read_text(encoding="utf-8")
    assert "docs/index.md" not in lockstep_yaml
    assert "specs: false" in lockstep_yaml
    pyproject_text = (out / "pyproject.toml").read_text(encoding="utf-8")
    assert 'rev = "05d7ea0dc442eaf5e8b30a78ad486505d24b61c3"' in pyproject_text and 'branch = "main"' not in pyproject_text
    assert "uv run lockstep layout" not in (out / "AGENTS.md").read_text(encoding="utf-8")
    assert "mutmut==3.8.1" in (out / "Makefile").read_text(encoding="utf-8")
    agents_hooks = (out / ".agents/hooks.json").read_text(encoding="utf-8")
    assert "'wiki/index.md'" not in agents_hooks and "'generated/INDEX.md'" not in agents_hooks


