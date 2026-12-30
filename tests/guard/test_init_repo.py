"""`lockstep init` installs Lockstep in a repository: config, Claude Code/Codex/Antigravity hooks, native `.githooks/pre-push`."""

import json
import os
from pathlib import Path
import subprocess

import pytest
import yaml

from lockstep.plumbing.checks_config import CHECK_NAMES, DEFAULT_OFF, load
from lockstep.guard_domain.init_repo import init_repo, owner_from_origin

FILES = ("lockstep.yaml", ".claude/settings.json", ".codex/hooks.json", ".githooks/pre-push")


def _git_repo(path: Path, origin: str | None = None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    if origin:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", origin], check=True)
    return path


def _snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git/" not in p.as_posix()}


@pytest.mark.req("init-repo/fresh-repository-gets-all-four")
def test_fresh_repository_gets_all_four(tmp_path, capsys):
    root = _git_repo(tmp_path / "r")
    assert init_repo(root, owner="Acme") == 0
    for rel in FILES:
        assert (root / rel).is_file(), rel
    cfg = yaml.safe_load((root / "lockstep.yaml").read_text())
    assert cfg["profile"] == "lean"
    assert cfg["generated_wiki"] is True and cfg["file_index"] is True
    assert cfg["session_start"] == {"specs": False}
    assert cfg["checks"] == {"docs": False}
    loaded = load(root)
    assert loaded.profile == "lean"
    assert [loaded.mode(n) for n in ("project", "arch", "layout", "maintainability")] == ["block"] * 4
    assert [loaded.mode(n) for n in ("docs", "trace", "changed", "sources", "seams")] == ["off"] * 5
    assert "layout" not in cfg and "governed" not in cfg and "human_pattern" in cfg["sources"]
    assert loaded.planning["intent_check"] == "off"
    assert cfg["guard"] == {"mode": "warn", "derived_targets": "block"}
    assert "wiki/" in cfg["document_homes"] and "research/" in cfg["document_homes"] and "human-facing/" in cfg["document_homes"]
    assert not (root / "wiki/index.md").exists()
    for rel in (".claude/settings.json", ".codex/hooks.json"):
        hook = json.loads((root / rel).read_text())["hooks"]["PreToolUse"][0]["hooks"][0]
        assert "lockstep-hook" in hook["command"] and "uvx --from git+https://" in hook["command"]
        assert "PCW_MODE" not in hook["command"]
    assert "--client codex" in (root / ".codex/hooks.json").read_text()
    assert not (root / "lefthook.yml").exists()
    assert not (root / ".githooks/pre-commit").exists()
    hook_path = root / ".githooks/pre-push"
    assert os.access(hook_path, os.X_OK)
    hook_text = hook_path.read_text(encoding="utf-8")
    assert "lockstep pre-push" in hook_text and "lockstep check project --check" in hook_text
    assert "lefthook run" not in hook_text and " layout " not in hook_text
    hooks_path = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True, text=True, check=True).stdout.strip()
    assert hooks_path == ".githooks"
    assert ".lockstep/" in (root / ".gitignore").read_text().splitlines()
    ga = (root / ".gitattributes").read_bytes()
    assert b".githooks/* text eol=lf\n" in ga and b"\r\n" not in ga
    out = capsys.readouterr().out
    assert all(f"wrote   {rel}" in out for rel in (*FILES, ".gitattributes"))
    assert "100755" in out and "worktrees share `core.hooksPath=.githooks`" in out
    assert "lockstep check project" in out and "docs/INDEX.md" in out
    assert "docs/generated/wiki/index.md" not in out
    # Q27: preserve custom core.hooksPath and warn clearly.
    custom = _git_repo(tmp_path / "custom-hooks")
    subprocess.run(["git", "-C", str(custom), "config", "--local", "core.hooksPath", "/tmp/other-hooks"], check=True)
    assert init_repo(custom, owner="Acme", human_pattern=r"\bbrian\b") == 0
    note_out = capsys.readouterr().out
    assert "core.hooksPath" in note_out and ".githooks/pre-push" in note_out
    assert subprocess.run(["git", "-C", str(custom), "config", "--get", "core.hooksPath"], capture_output=True, text=True, check=True).stdout.strip() == "/tmp/other-hooks"
    assert yaml.safe_load((custom / "lockstep.yaml").read_text())["sources"]["human_pattern"] == r"\bbrian\b"
    # Existing custom .git/hooks/* files are preserved without silently overriding them via core.hooksPath.
    with_local = _git_repo(tmp_path / "local-hooks")
    local_hook = with_local / ".git/hooks/pre-commit"
    local_hook.parent.mkdir(parents=True, exist_ok=True)
    local_hook.write_text("#!/bin/sh\necho custom\n", encoding="utf-8")
    assert init_repo(with_local, owner="Acme") == 0
    local_out = capsys.readouterr().out
    assert ".git/hooks" in local_out and "pre-commit" in local_out
    assert subprocess.run(["git", "-C", str(with_local), "config", "--get", "core.hooksPath"], capture_output=True, text=True).returncode != 0


@pytest.mark.req("init-repo/a-second-run-changes-nothing", existing=True)
def test_a_second_run_changes_nothing(tmp_path, capsys):
    root = _git_repo(tmp_path / "r")
    init_repo(root)
    before = _snapshot(root)
    capsys.readouterr()
    assert init_repo(root) == 0
    assert _snapshot(root) == before
    out = capsys.readouterr().out
    assert all(f"skipped {rel}" in out for rel in FILES) and "wrote=0" in out


@pytest.mark.req("init-repo/a-second-run-changes-nothing", existing=True)
def test_an_existing_lockstep_yaml_is_never_overwritten(tmp_path):
    root = _git_repo(tmp_path / "r")
    (root / "lockstep.yaml").write_text("checks:\n  trace: off\n")
    init_repo(root, owner="Acme")
    assert (root / "lockstep.yaml").read_text() == "checks:\n  trace: off\n"


@pytest.mark.req("init-repo/existing-settings-keep-their-other-keys", existing=True)
def test_existing_settings_keep_their_other_keys(tmp_path):
    root = _git_repo(tmp_path / "r")
    other = {"type": "command", "command": "echo other"}
    existing = {"model": "opus", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [other]}],
                                           "PostToolUse": [{"matcher": "Edit", "hooks": [other]}]}}
    (root / ".claude").mkdir()
    (root / ".claude/settings.json").write_text(json.dumps(existing))
    init_repo(root)
    init_repo(root)
    data = json.loads((root / ".claude/settings.json").read_text())
    assert data["model"] == "opus"
    assert data["hooks"]["PostToolUse"][0] == existing["hooks"]["PostToolUse"][0]
    assert sum("lockstep refresh" in h["command"] for e in data["hooks"]["PostToolUse"] for h in e["hooks"]) == 1
    pre = data["hooks"]["PreToolUse"]
    assert pre[0] == existing["hooks"]["PreToolUse"][0]
    assert sum("lockstep-hook" in h["command"] for e in pre for h in e["hooks"]) == 1


@pytest.mark.req("init-repo/existing-settings-keep-their-other-keys", existing=True)
def test_an_existing_pre_push_hook_is_never_overwritten(tmp_path, capsys):
    root = _git_repo(tmp_path / "r")
    hook = root / ".githooks/pre-push"
    hook.parent.mkdir(parents=True)
    custom = "#!/bin/sh\necho custom-push-check\n"
    hook.write_text(custom, encoding="utf-8")
    assert init_repo(root, owner="Acme") == 0
    assert hook.read_text(encoding="utf-8") == custom
    out = capsys.readouterr().out
    assert "skipped .githooks/pre-push" in out and "already exists without Lockstep" in out
    assert init_repo(root, owner="Acme") == 0
    assert hook.read_text(encoding="utf-8") == custom


def test_init_cli_rejects_malformed_json_settings_cleanly(tmp_path, capsys):
    from lockstep.guard_domain.init_repo import init_cli

    root = _git_repo(tmp_path / "bad")
    settings = root / ".claude/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text("{not-json", encoding="utf-8")
    assert init_cli(["--repo", str(root), "--owner", "Acme"]) == 2
    assert settings.read_text(encoding="utf-8") == "{not-json"
    assert "error:" in capsys.readouterr().err


@pytest.mark.req("init-repo/no-written-file-holds-an-absolute-path", existing=True)
def test_no_written_file_holds_an_absolute_path(tmp_path):
    root = _git_repo(tmp_path / "r")
    init_repo(root)
    for rel, data in _snapshot(root).items():
        text = data.decode()
        assert "/home/" not in text and "~/" not in text and str(tmp_path) not in text, rel
        for line in text.splitlines():
            if line.startswith("#!/bin/sh"):
                continue
            for token in line.replace('"', " ").replace("'", " ").split():
                assert not token.startswith("/"), (rel, token)
    for rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json", ".githooks/pre-push"):
        text = (root / rel).read_text()
        assert "agentic-engineering-system-canonical@" in text, (rel, text)


@pytest.mark.req("init-repo/owner-lands-in-lockstep-yaml", existing=True)
def test_owner_lands_in_lockstep_yaml(tmp_path):
    root = _git_repo(tmp_path / "a")
    init_repo(root, owner="Acme")
    assert load(root).owner == "Acme"
    other = _git_repo(tmp_path / "b", origin="git@github.com:Widgets/thing.git")
    init_repo(other)
    assert load(other).owner == "Widgets"
    bare = _git_repo(tmp_path / "c")
    init_repo(bare)
    assert load(bare).owner not in (None, "")


def test_owner_is_read_from_https_and_ssh_origins():
    assert owner_from_origin("https://github.com/Foo/bar.git") == "Foo"
    assert owner_from_origin("git@github-personal:Foo/bar.git") == "Foo"
    assert owner_from_origin("") is None


@pytest.mark.req("init-repo/a-lockstep-yaml-copied-to-another-repository-is-read-there", existing=True)
def test_a_lockstep_yaml_copied_to_another_repository_is_read_there(tmp_path):
    a = _git_repo(tmp_path / "a")
    init_repo(a, owner="Acme")
    text = (a / "lockstep.yaml").read_text().replace("docs: off", "docs: warn")
    b = _git_repo(tmp_path / "b")
    (b / "lockstep.yaml").write_text(text)
    cfg = load(b)
    assert cfg.mode("docs") == "warn" and cfg.mode("project") == "block" and cfg.owner == "Acme"
    assert cfg.human_pattern == yaml.safe_load(text)["sources"]["human_pattern"]


def test_cli_wires_init(tmp_path, monkeypatch, capsys):
    from lockstep.cli import cli
    root = _git_repo(tmp_path / "r")
    monkeypatch.setattr("sys.argv", ["lockstep", "init", "--repo", str(root), "--owner", "Acme"])
    assert cli() == 0
    assert (root / "lockstep.yaml").is_file()


@pytest.mark.req("init-repo/fresh-repository-gets-all-four", existing=True)
def test_init_counts_brian_source_lines_as_human_by_default_and_takes_a_pattern(tmp_path):
    """`lockstep init` wrote `human_pattern: "human"`, which matched none of 124 `Source: Brian, <date>` lines.

    It now writes the same default the checks use (code-88 session, 2026-11-12), and `--human-pattern` overrides it.
    """
    import re

    from lockstep.checks_domain.check_sources import DEFAULT_HUMAN_PATTERN

    (tmp_path / "a").mkdir()
    init_repo(tmp_path / "a")
    pattern = yaml.safe_load((tmp_path / "a" / "lockstep.yaml").read_text())["sources"]["human_pattern"]
    assert pattern == DEFAULT_HUMAN_PATTERN
    assert re.match(pattern, "Brian, 2026-11-12", re.IGNORECASE)
    (tmp_path / "b").mkdir()
    init_repo(tmp_path / "b", human_pattern="tyler|brian")
    assert yaml.safe_load((tmp_path / "b" / "lockstep.yaml").read_text())["sources"]["human_pattern"] == "tyler|brian"


def test_the_part_sections_are_known_keys(tmp_path):
    """`mutation` (2026-11-25) and the part sections are lockstep.yaml keys; reporting them as unknown failed the check."""
    from lockstep.plumbing.side_file import side_file_problems
    (tmp_path / "lockstep.yaml").write_text(yaml.safe_dump({
        "schema": "lockstep.side.v1", "mutation": {"name": "X"}, "planning": {"gate": "warn"}, "guard": {},
        "rules": {}, "feedback": {}}))
    assert not [p for p in side_file_problems(tmp_path, {"outcomes": []}) if "unknown key" in p]


def test_aes_own_lockstep_yaml_has_no_unknown_key():
    """AES's own lockstep.yaml (with `mutation:`) was reported as holding an unknown key."""
    from lockstep.plumbing.side_file import side_file_problems
    aes_root = Path(__file__).resolve().parents[2]
    assert (aes_root / "lockstep.yaml").is_file()
    assert not [p for p in side_file_problems(aes_root, {"outcomes": []}) if "unknown key" in p]


OLD_CLAUDE = 'cd "$CLAUDE_PROJECT_DIR" && PCW_MODE=block uvx --from {s} lockstep-hook'
OLD_CODEX = "PCW_MODE=block uvx --from {s} lockstep-hook --client codex"


def _old_install(root: Path, guard: bool | str, claude: str = OLD_CLAUDE) -> None:
    """A repository an earlier `lockstep init` set up: the hardcoded PCW_MODE=block hook, with or without `guard:`.

    `guard` True writes `guard: {mode: block}`; a string is written as the guard line itself.
    """
    from lockstep.guard_domain.init_repo import SOURCE
    line = "guard: {mode: block}\n" if guard is True else f"{guard}\n" if guard else ""
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\n" + line)
    for rel, cmd in ((".claude/settings.json", claude), (".codex/hooks.json", OLD_CODEX)):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Edit", "hooks": [{"type": "command", "command": cmd.format(s=SOURCE), "timeout": 30}]}]}}))


def _guard_commands(root: Path) -> list[str]:
    return [h["command"] for rel in (".claude/settings.json", ".codex/hooks.json")
            for e in json.loads((root / rel).read_text())["hooks"]["PreToolUse"] for h in e["hooks"]
            if "lockstep-hook" in h["command"]]


@pytest.mark.req("init-repo/an-old-hook-command-is-upgraded-where-guard-is-set", existing=True)
@pytest.mark.parametrize("guard", [True, "guard: {mode: warn}"])
def test_an_old_hook_command_is_upgraded_where_guard_is_set(tmp_path, capsys, guard):
    root = _git_repo(tmp_path / "r")
    _old_install(root, guard=guard)
    init_repo(root, owner="Acme")
    commands = _guard_commands(root)
    assert len(commands) == 2 and not any("PCW_MODE" in c for c in commands), commands
    out = capsys.readouterr().out
    assert "wrote   .claude/settings.json" in out and "wrote   .codex/hooks.json" in out
    init_repo(root, owner="Acme")
    out = capsys.readouterr().out
    assert "skipped .claude/settings.json" in out and "skipped .codex/hooks.json" in out


@pytest.mark.req("init-repo/an-old-hook-command-stays-where-guard-is-not-set", existing=True)
@pytest.mark.parametrize("guard", [False, "guard:", "guard: {}", "guard: {mode: null}"])
def test_an_old_hook_command_stays_where_guard_is_not_set(tmp_path, capsys, guard):
    root = _git_repo(tmp_path / "r")
    _old_install(root, guard=guard)
    init_repo(root, owner="Acme")
    commands = _guard_commands(root)
    assert len(commands) == 2 and all("PCW_MODE=block" in c for c in commands), commands
    assert "guard: {mode: block}" in capsys.readouterr().out


@pytest.mark.req("init-repo/a-custom-hook-command-is-left-alone", existing=True)
def test_a_custom_hook_command_is_left_alone(tmp_path, capsys):
    root = _git_repo(tmp_path / "r")
    custom = "PCW_MODE=block uvx --from {s}@v1 lockstep-hook --extra"
    _old_install(root, guard=True, claude=custom)
    init_repo(root, owner="Acme")
    from lockstep.guard_domain.init_repo import SOURCE
    assert custom.format(s=SOURCE) in _guard_commands(root)
    assert "guard: {mode: block}" not in capsys.readouterr().out


@pytest.mark.req("init-repo/lockstep-init-writes-a-default-max-prod-lines-budget", existing=True)
def test_lockstep_init_writes_default_max_prod_lines_budget(tmp_path, capsys):
    from lockstep.plumbing.side_file import side_file_problems
    empty_repo = _git_repo(tmp_path / "empty")
    init_repo(empty_repo, owner="Acme")
    data = yaml.safe_load((empty_repo / "lockstep.yaml").read_text())
    assert data["maintainability"]["max_prod_lines"] == 3000
    assert not [p for p in side_file_problems(empty_repo, {"outcomes": []}) if "unknown key" in p]

    large_repo = _git_repo(tmp_path / "large")
    (large_repo / "pkg").mkdir()
    (large_repo / "pkg" / "__init__.py").write_text("X = 1\n")
    (large_repo / "pkg" / "big.py").write_text("\n".join(f"v{i} = {i}" for i in range(4000)) + "\n")
    init_repo(large_repo, owner="Acme")
    large_data = yaml.safe_load((large_repo / "lockstep.yaml").read_text())
    assert large_data["maintainability"]["max_prod_lines"] == 4500


def test_default_source_resolves_direct_url_commit_id_and_pins(monkeypatch):
    from lockstep.guard_domain import init_repo as mod

    sha = "a" * 40

    class _FakeDist:
        def read_text(self, name: str) -> str | None:
            if name != "direct_url.json":
                return None
            return json.dumps({
                "url": "https://github.com/BrianMills2718/agentic-engineering-system-canonical",
                "vcs_info": {"vcs": "git", "commit_id": sha},
            })

    monkeypatch.setattr(mod.importlib.metadata, "distribution", lambda _name: _FakeDist())
    assert mod._default_source() == f"{mod.SOURCE}@{sha}"

    class _NoVcsDist:
        def read_text(self, _name: str) -> str | None:
            return None

    monkeypatch.setattr(mod.importlib.metadata, "distribution", lambda _name: _NoVcsDist())
    pinned = mod._default_source()
    assert pinned.startswith(f"{mod.SOURCE}@") and len(pinned.split("@", 1)[1]) >= 4
    repo_root = Path(mod.__file__).resolve().parents[3]
    if (repo_root / ".git").exists():
        expected = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "-q", "--verify", "origin/main^{commit}"],
            capture_output=True, text=True, check=False,
        ).stdout.strip()
        if expected:
            assert pinned == f"{mod.SOURCE}@{expected}"


@pytest.mark.req("init-repo/an-old-hook-command-stays-where-guard-is-not-set", existing=True)
def test_init_does_not_downgrade_old_blocking_hook_when_lockstep_yaml_was_absent(tmp_path, capsys):
    root = _git_repo(tmp_path / "r")
    _old_install(root, guard=False)
    (root / "lockstep.yaml").unlink()
    init_repo(root, owner="Acme")
    assert all("PCW_MODE=block" in c for c in _guard_commands(root))
    assert "guard: {mode: block}" in capsys.readouterr().out


@pytest.mark.req("init-repo/init-writes-a-cross-platform-pre-push-hook-without-posix-shell-loops")
def test_init_writes_cross_platform_pre_push_hook_without_lefthook(tmp_path):
    from lockstep.checks_cli import run_pre_push

    root = _git_repo(tmp_path / "fresh")
    assert init_repo(root, owner="Acme") == 0
    hook = (root / ".githooks/pre-push").read_text(encoding="utf-8")
    assert "lockstep pre-push" in hook and "lockstep check project --check" in hook
    for forbidden in ("for c in", ">/dev/null", "[ -z", "lefthook run"):
        assert forbidden not in hook
    assert "LEFTHOOK_EXCLUDE" in hook
    assert run_pre_push(["--repo", str(root)]) == 0


def test_pre_push_runs_arch_check_when_importlinter_present(tmp_path, monkeypatch):
    from lockstep import checks_cli

    root = _git_repo(tmp_path / "archrepo")
    assert init_repo(root, owner="Acme") == 0
    (root / ".importlinter").write_text("[importlinter]\nroot_packages =\n    pkg\n", encoding="utf-8")
    seen: list[list[str]] = []
    real_run = checks_cli.run

    def _spy_run(argv: list[str]) -> int:
        seen.append(argv)
        if argv and argv[0] == "arch":
            return 1
        return real_run(argv)

    monkeypatch.setattr(checks_cli, "run", _spy_run)
    assert checks_cli.run_pre_push(["--repo", str(root)]) == 1
    assert any(cmd[:2] == ["arch", "check"] for cmd in seen)


def test_pre_push_runs_contract_lock_and_blocks_deleted_contract_test(tmp_path):
    from lockstep.checks_cli import run_pre_push

    root = _git_repo(tmp_path / "locked")
    assert init_repo(root, owner="Acme") == 0
    ct = root / "tests/test_user_contract.py"
    ct.parent.mkdir(parents=True)
    ct.write_text("def test_core_feature():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "add contract"], check=True)
    # Deleting the contract test without dated approval fails pre-push via contract-lock.
    ct.write_text("# deleted\n", encoding="utf-8")
    assert run_pre_push(["--repo", str(root)]) == 1

    # Behind-main feature branch must compare against merge-base, not raw origin/main tip.
    subprocess.run(["git", "-C", str(root), "checkout", "--", "tests/test_user_contract.py"], check=True)
    default_br = subprocess.run(["git", "-C", str(root), "branch", "--show-current"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "-C", str(root), "checkout", "-q", "-b", "feat/behind"], check=True)
    subprocess.run(["git", "-C", str(root), "checkout", "-q", default_br], check=True)
    new_ct = root / "tests/test_user_contract_new.py"
    new_ct.write_text("def test_from_main():\n    assert True\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "main adds new contract"], check=True)
    main_sha = subprocess.run(["git", "-C", str(root), "rev-parse", default_br], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "-C", str(root), "update-ref", "refs/remotes/origin/main", main_sha], check=True)
    subprocess.run(["git", "-C", str(root), "checkout", "-q", "feat/behind"], check=True)
    assert run_pre_push(["--repo", str(root)]) == 0


def test_init_gitattributes_preserves_rules_ignores_comments_and_fixes_tracked_hook_mode_and_worktree_note(tmp_path, capsys):
    # 1. Existing .gitattributes rules are preserved; commented-out .githooks rule does NOT suppress adding active rule.
    root = _git_repo(tmp_path / "winrepo")
    (root / ".gitattributes").write_text("# .githooks/* text eol=lf\n*.bin binary\n", encoding="utf-8")
    assert init_repo(root, owner="Acme") == 0
    ga_text = (root / ".gitattributes").read_text(encoding="utf-8")
    assert "*.bin binary" in ga_text
    assert any(ln.strip() == ".githooks/* text eol=lf" for ln in ga_text.splitlines())
    out = capsys.readouterr().out
    assert "wrote   .gitattributes" in out and "100755" in out

    # 2. Tracked .githooks/pre-push at mode 100644 is automatically upgraded to 100755 (+x) in git index.
    subprocess.run(["git", "-C", str(root), "-c", "user.name=T", "-c", "user.email=t@e", "add", ".githooks/pre-push"], check=True)
    subprocess.run(["git", "-C", str(root), "update-index", "--chmod=-x", ".githooks/pre-push"], check=True)
    before_mode = subprocess.run(["git", "-C", str(root), "ls-files", "-s", ".githooks/pre-push"], capture_output=True, text=True, check=True).stdout
    assert before_mode.startswith("100644 ")
    assert init_repo(root, owner="Acme") == 0
    after_mode = subprocess.run(["git", "-C", str(root), "ls-files", "-s", ".githooks/pre-push"], capture_output=True, text=True, check=True).stdout
    assert after_mode.startswith("100755 ")
    out2 = capsys.readouterr().out
    assert "skipped .gitattributes" in out2 and "marked .githooks/pre-push executable (100755)" in out2

    # 3. Linked git worktree emits linked-worktree core.hooksPath note without crashing on `.git` file.
    subprocess.run(["git", "-C", str(root), "-c", "user.name=T", "-c", "user.email=t@e", "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=T", "-c", "user.email=t@e", "commit", "-q", "-m", "init"], check=True)
    wt = tmp_path / "linked-wt"
    subprocess.run(["git", "-C", str(root), "worktree", "add", "-q", "-b", "feat/wt", str(wt)], check=True)
    assert init_repo(wt, owner="Acme") == 0
    wt_out = capsys.readouterr().out
    assert "linked worktree:" in wt_out and "core.hooksPath=.githooks" in wt_out


def test_init_malformed_hooks_json_returns_clean_exit_2(tmp_path, capsys):
    from lockstep.guard_domain.init_repo import init_cli

    root = _git_repo(tmp_path / "bad-hooks")
    (root / ".claude").mkdir()
    (root / ".claude" / "settings.json").write_text('{"hooks": "not-an-object"}\n', encoding="utf-8")
    assert init_cli(["--repo", str(root), "--owner", "Acme"]) == 2
    assert "expected object under 'hooks'" in capsys.readouterr().err
