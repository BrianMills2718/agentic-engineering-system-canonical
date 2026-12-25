"""`lockstep init` installs Lockstep in a repository: config, Claude Code and Codex hooks, lefthook."""

import json
from pathlib import Path
import subprocess

import pytest
import yaml

from lockstep.plumbing.checks_config import CHECK_NAMES, DEFAULT_OFF, load
from lockstep.guard_domain.init_repo import init_repo, owner_from_origin

FILES = ("lockstep.yaml", ".claude/settings.json", ".codex/hooks.json", "lefthook.yml")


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
    lefthook = yaml.safe_load((root / "lefthook.yml").read_text())
    assert "pre-commit" not in lefthook
    assert "lockstep" in lefthook["pre-push"]["commands"]
    assert " layout " not in lefthook["pre-push"]["commands"]["lockstep"]["run"]
    assert ".lockstep/" in (root / ".gitignore").read_text().splitlines()
    out = capsys.readouterr().out
    assert all(f"wrote   {rel}" in out for rel in FILES)
    assert "lockstep check project" in out and "docs/INDEX.md" in out
    assert "docs/generated/wiki/index.md" not in out
    # Q27: warn clearly when core.hooksPath overrides lefthook.yml (naming pre-push).
    custom = _git_repo(tmp_path / "custom-hooks")
    subprocess.run(["git", "-C", str(custom), "config", "--local", "core.hooksPath", "/tmp/other-hooks"], check=True)
    assert init_repo(custom, owner="Acme", human_pattern=r"\bbrian\b") == 0
    note_out = capsys.readouterr().out
    assert "core.hooksPath" in note_out and "pre-push" in note_out
    assert yaml.safe_load((custom / "lockstep.yaml").read_text())["sources"]["human_pattern"] == r"\bbrian\b"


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
def test_an_existing_lefthook_keeps_its_commands(tmp_path):
    root = _git_repo(tmp_path / "r")
    (root / "lefthook.yml").write_text("# mine\npre-commit:\n  commands:\n    lint:\n      run: ruff check\n")
    init_repo(root)
    text = (root / "lefthook.yml").read_text()
    data = yaml.safe_load(text)
    assert text.startswith("# mine") and set(data["pre-commit"]["commands"]) == {"lint"}
    assert set(data["pre-push"]["commands"]) == {"lockstep"}


@pytest.mark.req('project-facts/installed-post-edit-hook-refreshes-and-precommit-rejects-stale', existing=True)
def test_init_upgrades_recognized_lefthook_command(tmp_path):
    root = _git_repo(tmp_path/'r')
    init_repo(root)
    path = root/'lefthook.yml'
    data = yaml.safe_load(path.read_text())
    commands = data['pre-push']['commands']
    commands['lockstep']['run'] = commands['lockstep']['run'].split(' && uvx')[0]
    commands['lint'] = {'run': 'ruff check'}
    path.write_text('# keep this\n'+yaml.safe_dump(data))
    init_repo(root)
    upgraded = yaml.safe_load(path.read_text())['pre-push']['commands']
    assert 'project --check' in upgraded['lockstep']['run']
    assert upgraded['lint'] == {'run': 'ruff check'}
    assert path.read_text().startswith('# keep this')
    before = path.read_bytes()
    init_repo(root)
    assert path.read_bytes() == before


@pytest.mark.req("init-repo/init-migrates-its-own-old-pre-commit-lockstep-command-to-pre-push", existing=True)
@pytest.mark.parametrize("with_project_check", [False, True])
def test_init_migrates_old_pre_commit_lockstep_to_pre_push(tmp_path, with_project_check):
    root = _git_repo(tmp_path / "r")
    init_repo(root)
    path = root / "lefthook.yml"
    current_run = yaml.safe_load(path.read_text())["pre-push"]["commands"]["lockstep"]["run"]
    old_cmd = current_run if with_project_check else current_run.split(" && uvx")[0]
    path.write_text(
        "# keep comment\n"
        + yaml.safe_dump({"pre-commit": {"commands": {"lint": {"run": "ruff check"}, "lockstep": {"run": old_cmd}}}})
    )
    assert init_repo(root) == 0
    migrated = yaml.safe_load(path.read_text())
    assert set(migrated["pre-commit"]["commands"]) == {"lint"}
    assert "project --check" in migrated["pre-push"]["commands"]["lockstep"]["run"]
    assert path.read_text().startswith("# keep comment")
    before = path.read_bytes()
    assert init_repo(root) == 0
    assert path.read_bytes() == before

    # Also verify an empty pre-commit section is pruned cleanly when lockstep was its only command.
    solo = _git_repo(tmp_path / "solo")
    (solo / "lefthook.yml").write_text(yaml.safe_dump({"pre-commit": {"commands": {"lockstep": {"run": old_cmd}}}}))
    assert init_repo(solo) == 0
    solo_data = yaml.safe_load((solo / "lefthook.yml").read_text())
    assert "pre-commit" not in solo_data
    assert "project --check" in solo_data["pre-push"]["commands"]["lockstep"]["run"]

    # An entry with extra user-added fields (e.g. priority) is treated as custom and preserved in pre-commit.
    extra = _git_repo(tmp_path / "extra")
    (extra / "lefthook.yml").write_text(
        yaml.safe_dump({"pre-commit": {"commands": {"lockstep": {"run": old_cmd, "priority": 1}}}})
    )
    assert init_repo(extra) == 0
    extra_data = yaml.safe_load((extra / "lefthook.yml").read_text())
    assert extra_data["pre-commit"]["commands"]["lockstep"] == {"run": old_cmd, "priority": 1}
    assert "project --check" in extra_data["pre-push"]["commands"]["lockstep"]["run"]


@pytest.mark.parametrize("bad_yaml", [":::not-yaml:\n  - [", "- list-root\n", "pre-push: true\n", "pre-push:\n  commands: []\n"])
def test_init_cli_rejects_malformed_or_non_mapping_lefthook_cleanly(tmp_path, bad_yaml, capsys):
    from lockstep.guard_domain.init_repo import init_cli

    root = _git_repo(tmp_path / "bad")
    lefthook_path = root / "lefthook.yml"
    lefthook_path.write_text(bad_yaml, encoding="utf-8")
    assert init_cli(["--repo", str(root), "--owner", "Acme"]) == 2
    assert lefthook_path.read_text(encoding="utf-8") == bad_yaml
    assert "error:" in capsys.readouterr().err


@pytest.mark.req('project-facts/installed-post-edit-hook-refreshes-and-precommit-rejects-stale', existing=True)
@pytest.mark.parametrize('custom', [False, True])
def test_init_preserves_custom_lefthook_and_does_not_skip_comments(tmp_path, custom):
    root = _git_repo(tmp_path/'r')
    commands = {'lint': {'run': 'ruff check'}}
    if custom:
        commands['lockstep'] = {'run': 'custom-lockstep-check --strict', 'priority': 2}
    path = root/'lefthook.yml'
    path.write_text('# custom lockstep integration\n'+yaml.safe_dump({'pre-push': {'commands': commands}}))
    init_repo(root)
    installed = yaml.safe_load(path.read_text())['pre-push']['commands']
    for name, value in commands.items():
        assert installed[name] == value
    assert any('project --check' in row['run'] for row in installed.values())
    assert path.read_text().startswith('# custom lockstep integration')
    before = path.read_bytes()
    init_repo(root)
    assert path.read_bytes() == before


@pytest.mark.req("init-repo/no-written-file-holds-an-absolute-path", existing=True)
def test_no_written_file_holds_an_absolute_path(tmp_path):
    root = _git_repo(tmp_path / "r")
    init_repo(root)
    for rel, data in _snapshot(root).items():
        text = data.decode()
        assert "/home/" not in text and "~/" not in text and str(tmp_path) not in text, rel
        for token in text.replace('"', " ").replace("'", " ").split():
            assert not token.startswith("/"), (rel, token)
    for rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json", "lefthook.yml"):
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
    from lockstep.checks_domain import check_layout as check
    root = _git_repo(tmp_path / "r")
    monkeypatch.setattr("sys.argv", ["lockstep", "init", "--repo", str(root), "--owner", "Acme"])
    assert check.cli() == 0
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
def test_init_writes_cross_platform_pre_push_hook_and_upgrades_bash_loop(tmp_path):
    from lockstep.checks_cli import run_pre_push
    from lockstep.guard_domain.init_repo import _legacy_lefthook_runs

    root = _git_repo(tmp_path / "fresh")
    assert init_repo(root, owner="Acme") == 0
    run_cmd = yaml.safe_load((root / "lefthook.yml").read_text(encoding="utf-8"))["pre-push"]["commands"]["lockstep"]["run"]
    assert "lockstep pre-push" in run_cmd and "lockstep check project --check" in run_cmd
    for posix_only in ("for c in", ">/dev/null", "[ -z"):
        assert posix_only not in run_cmd
    assert run_pre_push(["--repo", str(root)]) == 0

    # Existing repo with an older bash `for c in` loop upgrades in place cleanly.
    legacy = _git_repo(tmp_path / "legacy")
    assert init_repo(legacy, owner="Acme") == 0
    source = run_cmd.split("--from ", 1)[1].split(" ", 1)[0]
    old_bash = next(c for c in _legacy_lefthook_runs(source) if c.startswith('for c in ""') and "project --check" in c)
    (legacy / "lefthook.yml").write_text(
        yaml.safe_dump({"pre-push": {"commands": {"lockstep": {"run": old_bash}}}}),
        encoding="utf-8",
    )
    assert init_repo(legacy, owner="Acme") == 0
    upgraded = yaml.safe_load((legacy / "lefthook.yml").read_text(encoding="utf-8"))["pre-push"]["commands"]["lockstep"]["run"]
    assert upgraded == run_cmd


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
