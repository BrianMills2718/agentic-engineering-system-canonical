"""Tests for `lockstep sync-rules` cross-client instruction rendering (spec lockstep-checks)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

from lockstep import cli as lockstep_cli

ROOT = Path(__file__).resolve().parents[2]


def _run_cli(argv: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    run_env = {**os.environ, **(env or {})}
    run_env["PYTHONPATH"] = str(ROOT / "src") + (os.pathsep + run_env["PYTHONPATH"] if run_env.get("PYTHONPATH") else "")
    return subprocess.run(
        [sys.executable, "-c", "import sys; from lockstep.cli import cli; sys.exit(cli())", *argv],
        capture_output=True,
        text=True,
        env=run_env,
        timeout=60,
    )


@pytest.mark.req("lockstep-checks/sync-rules-uses-bundled-default-core-when-config-or-core-is-omitted")
def test_sync_rules_uses_bundled_default_core_when_config_or_core_is_omitted(tmp_path, monkeypatch):
    # 1. Bundled starter exists, stays compact (<70 lines / <4 KB), and carries no personal details.
    default_core = ROOT / "src/lockstep/defaults/core.md"
    assert default_core.is_file()
    raw = default_core.read_bytes()
    assert len(raw) < 4096
    assert len(raw.decode("utf-8").splitlines()) < 70

    # 2. Out-of-the-box run with no ~/.config/aes/config.yaml writes all 3 default targets lazily.
    home = tmp_path / "home"
    home.mkdir()
    probe = _run_cli(
        ["sync-rules"],
        env={"HOME": str(home)},
    )
    assert probe.returncode == 0, probe.stdout + probe.stderr
    expected_header = "<!-- synced by lockstep sync-rules from lockstep/defaults/core.md -->\n"
    expected_body = expected_header + raw.decode("utf-8").rstrip("\n") + "\n"
    for rel in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/config/AGENTS.md"):
        target = home / rel
        assert target.is_file(), rel
        assert target.read_text(encoding="utf-8") == expected_body

    # 3. Verify lazy CLI dispatch does not import legacy agentic_engineering_system.
    lazy_check = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.argv = ['lockstep', 'sync-rules', '--check']; "
            "from lockstep.cli import cli; code = cli(); "
            "assert 'agentic_engineering_system' not in sys.modules; sys.exit(code)",
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(home), "PYTHONPATH": str(ROOT / "src")},
        timeout=60,
    )
    assert lazy_check.returncode == 0, lazy_check.stdout + lazy_check.stderr

    # 4. Explicit config omitting rules.core also falls back to bundled defaults/core.md.
    cfg = tmp_path / "config.yaml"
    out_claude = tmp_path / "custom-claude.md"
    cfg.write_text(f"rules:\n  max_bytes: 12000\nclients:\n  claude: {out_claude}\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 0
    assert out_claude.read_text(encoding="utf-8") == expected_body
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg), "--check"])
    assert lockstep_cli.cli() == 0


@pytest.mark.req("lockstep-checks/sync-rules-expands-relative-profile-includes-and-writes-provenance-header")
def test_sync_rules_expands_relative_profile_includes_and_writes_provenance_header(tmp_path, monkeypatch, capsys):
    rules_dir = tmp_path / "rules"
    profile_dir = tmp_path / "profile"
    rules_dir.mkdir()
    profile_dir.mkdir()

    core = rules_dir / "core.md"
    core.write_text("# Shared Core\n\n- Verify claims directly.\n", encoding="utf-8")
    identity = profile_dir / "identity.yaml"
    identity.write_text("user:\n  name: example-user\n  org: your-org/your-repo\n", encoding="utf-8")
    profile = profile_dir / "profile.md"
    profile.write_text(
        "# Local Profile\n\n@identity.yaml\n\n```markdown\n@literal-inside-fence.yaml\n```\n",
        encoding="utf-8",
    )
    target = tmp_path / "out/CLAUDE.md"
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"rules:\n  core: {core}\n  profile: {profile}\nclients:\n  claude: {target}\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 0
    rendered = target.read_text(encoding="utf-8")
    assert rendered.startswith(f"<!-- synced by lockstep sync-rules from {core} + {profile} -->\n")
    assert "# Shared Core" in rendered
    assert "name: example-user" in rendered
    assert "@identity.yaml" not in rendered
    assert "@literal-inside-fence.yaml" in rendered

    # Missing include fails closed with exit 1.
    profile.write_text("# Local Profile\n\n@missing.yaml\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 1
    assert "missing.yaml" in (capsys.readouterr().err)

    # Path-escaping include fails closed with exit 1.
    (tmp_path / "outside.yaml").write_text("secret: nope\n", encoding="utf-8")
    profile.write_text("# Local Profile\n\n@../outside.yaml\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 1
    capsys.readouterr()

    # Cyclic include fails closed with exit 1.
    (profile_dir / "a.md").write_text("@b.md\n", encoding="utf-8")
    (profile_dir / "b.md").write_text("@a.md\n", encoding="utf-8")
    profile.write_text("@a.md\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 1
    assert "cyclic" in (capsys.readouterr().err).lower()


@pytest.mark.req("lockstep-checks/sync-rules-rejects-rendered-output-over-max-bytes-without-writing")
def test_sync_rules_rejects_rendered_output_over_max_bytes_without_writing(tmp_path, monkeypatch, capsys):
    core = tmp_path / "core.md"
    core.write_text("# Core\n\n" + ("x" * 200) + "\n", encoding="utf-8")
    existing = tmp_path / "claude.md"
    existing.write_text("keep-me\n", encoding="utf-8")
    missing = tmp_path / "codex.md"
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"rules:\n  core: {core}\n  max_bytes: 120\nclients:\n  claude: {existing}\n  codex: {missing}\n",
        encoding="utf-8",
    )

    for extra in ([], ["--check"]):
        monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg), *extra])
        assert lockstep_cli.cli() == 1
        err = capsys.readouterr().err
        assert "max_bytes" in err and "120" in err
        assert existing.read_text(encoding="utf-8") == "keep-me\n"
        assert not missing.exists()


@pytest.mark.req("lockstep-checks/sync-rules-check-mode-reports-drift-and-exits-non-zero-without-writing")
def test_sync_rules_check_mode_reports_drift_and_exits_non_zero_without_writing(tmp_path, monkeypatch, capsys):
    core = tmp_path / "core.md"
    core.write_text("# Core\n\n- Line one.\n", encoding="utf-8")
    t_match = tmp_path / "claude.md"
    t_drift = tmp_path / "codex.md"
    t_missing = tmp_path / "antigravity.md"
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"rules:\n  core: {core}\nclients:\n  claude: {t_match}\n  codex: {t_drift}\n  antigravity: {t_missing}\n",
        encoding="utf-8",
    )

    expected = f"<!-- synced by lockstep sync-rules from {core} -->\n# Core\n\n- Line one.\n"
    t_match.write_text(expected, encoding="utf-8")
    t_drift.write_text("stale content\n", encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg), "--check"])
    assert lockstep_cli.cli() == 1
    out = capsys.readouterr().out
    assert "codex" in out and "stale content" in out and "+- Line one." in out
    assert "antigravity" in out and "missing" in out
    assert t_drift.read_text(encoding="utf-8") == "stale content\n"
    assert not t_missing.exists()


@pytest.mark.req("lockstep-checks/sync-rules-writes-atomically-and-backs-up-differing-targets-to-prev")
def test_sync_rules_writes_atomically_and_backs_up_differing_targets_to_prev(tmp_path, monkeypatch, capsys):
    core = tmp_path / "core.md"
    core.write_text("# Core\n\n- Rule alpha.\n", encoding="utf-8")
    t_claude = tmp_path / "claude/CLAUDE.md"
    t_codex = tmp_path / "codex/AGENTS.md"
    t_agy = tmp_path / "agy/AGENTS.md"
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"rules:\n  core: {core}\nclients:\n  claude: {t_claude}\n  codex: {t_codex}\n  antigravity: {t_agy}\n",
        encoding="utf-8",
    )

    expected = f"<!-- synced by lockstep sync-rules from {core} -->\n# Core\n\n- Rule alpha.\n"
    t_claude.parent.mkdir(parents=True)
    t_codex.parent.mkdir(parents=True)
    t_claude.write_text(expected, encoding="utf-8")
    t_codex.write_text("previous codex rules\n", encoding="utf-8")

    replaced: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def spy_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        replaced.append((Path(src), Path(dst)))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", spy_replace)
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 0
    out = capsys.readouterr().out
    assert "unchanged claude" in out

    for target in (t_claude, t_codex, t_agy):
        assert target.read_text(encoding="utf-8") == expected
    assert (t_codex.parent / "AGENTS.md.prev").read_text(encoding="utf-8") == "previous codex rules\n"
    assert not (t_claude.parent / "CLAUDE.md.prev").exists()
    assert not (t_agy.parent / "AGENTS.md.prev").exists()
    # Atomic writes happened in the same parent directory as each written target.
    assert any(dst == t_codex and src.parent == t_codex.parent for src, dst in replaced)
    assert any(dst == t_agy and src.parent == t_agy.parent for src, dst in replaced)

    # Second run is a clean idempotent no-op.
    replaced.clear()
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(cfg)])
    assert lockstep_cli.cli() == 0
    assert replaced == []

    # Explicit missing config fails closed with exit 1.
    monkeypatch.setattr(sys, "argv", ["lockstep", "sync-rules", "--config", str(tmp_path / "missing.yaml")])
    assert lockstep_cli.cli() == 1
