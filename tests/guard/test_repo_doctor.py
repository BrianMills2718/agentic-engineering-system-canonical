"""Tests for `lockstep doctor` and `lockstep upgrade` (`src/lockstep/guard_domain/repo_doctor.py`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from lockstep.cli import cli
from lockstep.guard_domain.init_repo import init_repo
from lockstep.guard_domain.repo_doctor import diagnose, doctor_cli, upgrade_cli

OLD_SHA = "1" * 40
NEW_SHA = "a" * 40
OTHER_SHA = "b" * 40


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout


def _init_git(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "T")
    return path


@pytest.mark.req("repo-doctor/doctor-passes-on-healthy-initialized-repo-and-flags-unplugged-hooks-stale-lefthook-mixed-pins-and-bad-config")
def test_doctor_passes_healthy_repo_and_worktree_and_flags_defects(tmp_path: Path, capsys) -> None:
    # 1. Healthy initialized repo + linked worktree pass doctor cleanly (including --json).
    repo = _init_git(tmp_path / "healthy")
    assert init_repo(repo, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    _git(repo, "add", "-A")
    _git(repo, "update-index", "--chmod=+x", ".githooks/pre-push")
    _git(repo, "commit", "-q", "-m", "init")
    capsys.readouterr()
    assert doctor_cli(["--repo", str(repo), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["fail"] == 0 and payload["exit"] == 0
    by_name = {c["name"]: c for c in payload["checks"]}
    assert by_name["config"]["status"] == "PASS"
    assert by_name["git-hooks"]["status"] == "PASS"
    assert by_name["editor-hooks"]["status"] == "PASS"
    assert by_name["pins"]["status"] == "PASS"

    wt = tmp_path / "healthy-wt"
    _git(repo, "worktree", "add", "-q", "-b", "feat/wt", str(wt))
    assert doctor_cli(["--repo", str(wt)]) == 0
    assert "RESULT doctor" in capsys.readouterr().out

    # Tracked 100644 .githooks/pre-push warns with actionable chmod fix without failing Windows users.
    _git(repo, "update-index", "--chmod=-x", ".githooks/pre-push")
    _git(repo, "commit", "-q", "-m", "drop exec bit")
    res_mode = {r.name: r for r in diagnose(repo)}
    assert res_mode["git-hooks"].status in ("WARN", "FAIL") and "chmod" in (res_mode["git-hooks"].fix or "")

    # 2. Unplugged hooks (core.hooksPath unset + stale lefthook.yml) fails git-hooks.
    broken = _init_git(tmp_path / "unplugged")
    assert init_repo(broken, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    _git(broken, "config", "--local", "--unset", "core.hooksPath")
    (broken / ".githooks" / "pre-push").unlink()
    (broken / "lefthook.yml").write_text("pre-push:\n  commands: {}\n", encoding="utf-8")
    res_unplugged = {r.name: r for r in diagnose(broken)}
    assert res_unplugged["git-hooks"].status == "FAIL" and "lefthook.yml" in res_unplugged["git-hooks"].detail

    # 3. Mixed canonical pins across files fails pins check.
    mixed = _init_git(tmp_path / "mixed")
    assert init_repo(mixed, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    hook_file = mixed / ".claude/settings.json"
    hook_file.write_text(hook_file.read_text(encoding="utf-8").replace(OLD_SHA, NEW_SHA), encoding="utf-8")
    assert doctor_cli(["--repo", str(mixed)]) == 1
    out_mixed = capsys.readouterr().out
    assert "FAIL pins" in out_mixed and "lockstep upgrade" in out_mixed

    # 4. Silent trace:off with openspec/specs/ fails trace-guard until trace:block or trace.off_reason is set.
    silent = _init_git(tmp_path / "silent-trace")
    assert init_repo(silent, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    (silent / "openspec" / "specs" / "demo").mkdir(parents=True)
    (silent / "openspec" / "specs" / "demo" / "spec.md").write_text("# Demo\n", encoding="utf-8")
    res_silent = {r.name: r for r in diagnose(silent)}
    assert res_silent["trace-guard"].status == "FAIL" and "silently off" in res_silent["trace-guard"].detail
    cfg_path = silent / "lockstep.yaml"
    cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + "\ntrace:\n  off_reason: bash tests\n", encoding="utf-8")
    assert {r.name: r for r in diagnose(silent)}["trace-guard"].status == "WARN"
    cfg_path.write_text(cfg_path.read_text(encoding="utf-8").replace("docs: off", "docs: off\n  trace: block"), encoding="utf-8")
    assert {r.name: r for r in diagnose(silent)}["trace-guard"].status == "PASS"

    # Missing default src/ alongside real top-level package fails trace-guard with actionable pyproject fix.
    (silent / "my_pkg").mkdir()
    (silent / "my_pkg" / "__init__.py").write_text("", encoding="utf-8")
    res_src_miss = {r.name: r for r in diagnose(silent)}
    assert res_src_miss["trace-guard"].status == "FAIL" and "my_pkg" in (res_src_miss["trace-guard"].fix or "")
    (silent / "pyproject.toml").write_text('[tool.lockstep]\nsource = ["my_pkg"]\n', encoding="utf-8")
    assert {r.name: r for r in diagnose(silent)}["trace-guard"].status == "PASS"

    # 4. Malformed lockstep.yaml fails config check.
    bad_cfg = _init_git(tmp_path / "badcfg")
    (bad_cfg / "lockstep.yaml").write_text("schema: wrong.v0\nchecks:\n  docs: invalid_mode\n", encoding="utf-8")
    res_bad = {r.name: r for r in diagnose(bad_cfg)}
    assert res_bad["config"].status == "FAIL"

    # 5. CRLF line endings in .githooks/pre-push fail git-hooks check.
    crlf = _init_git(tmp_path / "crlf")
    assert init_repo(crlf, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    p = crlf / ".githooks/pre-push"
    p.write_bytes(p.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    res_crlf = {r.name: r for r in diagnose(crlf)}
    assert res_crlf["git-hooks"].status == "FAIL" and "CRLF" in res_crlf["git-hooks"].detail

    # 6. git-hygiene checks fetch.prune offline (WARN when false, PASS when true).
    _git(repo, "config", "--local", "fetch.prune", "false")
    res_noprune = {r.name: r for r in diagnose(repo)}
    assert res_noprune["git-hygiene"].status == "WARN" and "fetch.prune true" in (res_noprune["git-hygiene"].fix or "")
    _git(repo, "config", "--local", "fetch.prune", "true")
    assert {r.name: r for r in diagnose(repo)}["git-hygiene"].status == "PASS"

    # 7. remote-backup warns on local-only repos and passes once origin remote is configured.
    res_local = {r.name: r for r in diagnose(repo)}
    assert res_local["remote-backup"].status == "WARN" and "gh repo create" in (res_local["remote-backup"].fix or "")
    _git(repo, "remote", "add", "origin", "https://github.com/Acme/healthy.git")
    assert {r.name: r for r in diagnose(repo)}["remote-backup"].status == "PASS"

    # 8. gate-drift warns when src/ exists and guard.spec_first/checks.docs are off, and passes when active.
    (repo / "src").mkdir(exist_ok=True)
    res_drift = {r.name: r for r in diagnose(repo)}
    assert res_drift["gate-drift"].status == "WARN"
    assert all(k in res_drift["gate-drift"].detail for k in ("guard.spec_first", "checks.docs"))
    assert "trace.untraced_modules" not in res_drift["gate-drift"].detail
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\nguard:\n  mode: warn\n  spec_first: block\n",
        encoding="utf-8",
    )
    assert {r.name: r for r in diagnose(repo)}["gate-drift"].status == "PASS"


def test_doctor_online_checks_delete_branch_on_merge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_git(tmp_path / "online")
    _git(repo, "remote", "add", "origin", "https://github.com/Acme/demo.git")
    monkeypatch.setattr("shutil.which", lambda name: name if name in ("git", "uv", "gh") else None)
    state = {"delete_branch_on_merge": False}

    def fake_run(cmd, **_kwargs):
        if cmd[:3] == ["gh", "api", "repos/Acme/demo"]:
            return subprocess.CompletedProcess(cmd, 0, json.dumps(state), "")
        if cmd[:3] == ["gh", "api", "repos/Acme/demo/rulesets"]:
            return subprocess.CompletedProcess(cmd, 0, "[]", "")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    orig_run = subprocess.run

    def selective_run(cmd, **kwargs):
        if cmd and cmd[0] == "gh":
            return fake_run(cmd, **kwargs)
        return orig_run(cmd, **kwargs)

    monkeypatch.setattr(subprocess, "run", selective_run)
    res_off = {r.name: r for r in diagnose(repo, online=True)}
    assert res_off["branch-delete"].status == "WARN"
    assert "gh repo edit Acme/demo --delete-branch-on-merge" in (res_off["branch-delete"].fix or "")
    state["delete_branch_on_merge"] = True
    res_on = {r.name: r for r in diagnose(repo, online=True)}
    assert res_on["branch-delete"].status == "PASS"


@pytest.mark.req("repo-doctor/upgrade-updates-all-canonical-pins-preserving-unrelated-deps-rejects-branch-refs-and-supports-read-only-check-mode")
def test_upgrade_updates_canonical_pins_safely_and_rejects_branch_refs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    repo = _init_git(tmp_path / "upg")
    assert init_repo(repo, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    (repo / "lockstep.yaml").write_text(
        (repo / "lockstep.yaml").read_text(encoding="utf-8")
        + f"\nship:\n  check: uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA} lockstep pre-push\n",
        encoding="utf-8",
    )
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        '[tool.uv.sources]\n'
        f'agentic-engineering-system = {{ git = "https://github.com/BrianMills2718/agentic-engineering-system-canonical.git", rev = "{OLD_SHA}" }}\n'
        f'other-tool = {{ git = "https://github.com/example/other-tool.git", rev = "{OTHER_SHA}" }}\n',
        encoding="utf-8",
    )
    capsys.readouterr()

    # Floating branch name is refused with exit 2 without modifying files.
    assert upgrade_cli(["--repo", str(repo), "--ref", "main"]) == 2
    assert "invalid --ref" in capsys.readouterr().err
    assert OLD_SHA in (repo / ".githooks/pre-push").read_text(encoding="utf-8")

    # --check reports stale and exits 1 without modifying any file.
    assert upgrade_cli(["--repo", str(repo), "--ref", NEW_SHA, "--check"]) == 1
    assert "stale=6" in capsys.readouterr().out
    assert OLD_SHA in (repo / "pyproject.toml").read_text(encoding="utf-8")

    # Applying upgrade updates all 6 files, preserves unrelated dependency rev, keeps valid JSON and LF pre-push.
    assert upgrade_cli(["--repo", str(repo), "--ref", NEW_SHA]) == 0
    assert "updated=6" in capsys.readouterr().out
    for rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json"):
        text = (repo / rel).read_text(encoding="utf-8")
        assert NEW_SHA in text and OLD_SHA not in text
        json.loads(text)
    pre_push_bytes = (repo / ".githooks/pre-push").read_bytes()
    assert b"\r\n" not in pre_push_bytes and NEW_SHA.encode("ascii") in pre_push_bytes
    pyproj = (repo / "pyproject.toml").read_text(encoding="utf-8")
    assert f'rev = "{NEW_SHA}"' in pyproj and f'rev = "{OTHER_SHA}"' in pyproj
    assert NEW_SHA in (repo / "lockstep.yaml").read_text(encoding="utf-8")

    # Second --check reports 0 stale and exits 0; CLI dispatch wires both doctor and upgrade.
    assert upgrade_cli(["--repo", str(repo), "--ref", NEW_SHA, "--check"]) == 0
    assert "stale=0" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["lockstep", "doctor", "--repo", str(repo)])
    assert cli() == 0
    monkeypatch.setattr("sys.argv", ["lockstep", "upgrade", "--repo", str(repo), "--ref", NEW_SHA, "--check"])
    assert cli() == 0

    # Regression: doctor accepts pyproject.toml `tag = "v..."` pins and upgrade preserves LF on non-pre-push files.
    tag_repo = _init_git(tmp_path / "tag_ok")
    assert init_repo(tag_repo, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@v0.5.0") == 0
    (tag_repo / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo"\nversion = "0.1.0"\n\n[tool.uv.sources]\n'
        b'agentic-engineering-system = { git = "https://github.com/BrianMills2718/agentic-engineering-system-canonical.git", tag = "v0.5.0" }\n'
    )
    tag_checks = {r.name: r for r in diagnose(tag_repo)}
    assert tag_checks["pins"].status == "PASS", tag_checks["pins"]
    (tag_repo / "lockstep.yaml").write_bytes(
        (tag_repo / "lockstep.yaml").read_bytes().replace(b"\r\n", b"\n")
        + b"\nship:\n  check: uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@v0.5.0 lockstep pre-push\n"
    )
    assert upgrade_cli(["--repo", str(tag_repo), "--ref", NEW_SHA]) == 0
    assert b"\r\n" not in (tag_repo / "lockstep.yaml").read_bytes()
    assert b"\r\n" not in (tag_repo / "pyproject.toml").read_bytes()


def test_doctor_partial_missing_source_dir_warns_and_gate_drift_drops_untraced_modules(tmp_path: Path) -> None:
    repo = _init_git(tmp_path / "partial")
    assert init_repo(repo, owner="Acme", source=f"git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@{OLD_SHA}") == 0
    (repo / "src").mkdir()
    (repo / "openspec" / "specs" / "demo").mkdir(parents=True)
    (repo / "openspec" / "specs" / "demo" / "spec.md").write_text("# Demo\n\n### Requirement: R\nR.\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('[tool.lockstep]\nsource = ["src", "optional_extra"]\n', encoding="utf-8")
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\n  trace: block\nguard:\n  spec_first: block\n",
        encoding="utf-8",
    )
    by_name = {r.name: r for r in diagnose(repo)}
    assert by_name["trace-guard"].status == "WARN" and "optional_extra" in by_name["trace-guard"].detail
    assert by_name["gate-drift"].status == "PASS"

    # All configured source folders missing still fails closed.
    (repo / "pyproject.toml").write_text('[tool.lockstep]\nsource = ["missing_a", "missing_b"]\n', encoding="utf-8")
    assert {r.name: r for r in diagnose(repo)}["trace-guard"].status == "FAIL"

