"""Tests for `boundary-guard` add-on (`lockstep boundaries check`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_addons.semantic_spectrum.boundary_guard import main


def _write_cfg(repo: Path, mode: str) -> None:
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "addons:\n"
        "  boundaries:\n"
        f"    mode: {mode}\n"
        "    rules:\n"
        "      - id: single-telegram-gateway\n"
        "        description: Only apps/relay.py may call Telegram\n"
        "        pattern: api\\.telegram\\.org\n"
        "        roots: [apps]\n"
        "        allowed: [apps/relay.py]\n",
        encoding="utf-8",
    )


@pytest.mark.req("boundary-guard/authorized-gateway-passes-and-unauthorized-caller-is-blocked")
def test_authorized_gateway_passes_and_rogue_caller_blocked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_cfg(tmp_path, "block")
    (tmp_path / "apps").mkdir()
    (tmp_path / "apps" / "relay.py").write_text("URL = 'https://api.telegram.org/botX/sendMessage'\n", encoding="utf-8")
    assert main(["check", "--repo", str(tmp_path)]) == 0
    capsys.readouterr()

    (tmp_path / "apps" / "worker.py").write_text("URL = 'https://api.telegram.org/botX/sendMessage'\n", encoding="utf-8")
    assert main(["check", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "boundary-violation" in out and "single-telegram-gateway" in out and "apps/worker.py" in out and "apps/relay.py" in out


@pytest.mark.req("boundary-guard/warn-mode-reports-violations-without-blocking-and-off-mode-skips")
def test_warn_and_off_modes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "apps").mkdir()
    (tmp_path / "apps" / "worker.py").write_text("URL = 'https://api.telegram.org/botX/sendMessage'\n", encoding="utf-8")
    _write_cfg(tmp_path, "warn")
    assert main(["check", "--repo", str(tmp_path)]) == 0
    assert "boundary-violation" in capsys.readouterr().out

    _write_cfg(tmp_path, "off")
    assert main(["check", "--repo", str(tmp_path)]) == 0
    assert "skipped (off)" in capsys.readouterr().out


def test_boundary_guard_rejects_malformed_rule_keys_empty_or_escape_roots_and_scans_tsx(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for bad_rule, needle in (
        ("      - id: r1\n        pattern: foo\n        bogus: 1\n", "unknown keys"),
        ("      - id: r1\n        pattern: foo\n        roots: []\n", "non-empty"),
        ("      - id: r1\n        pattern: foo\n        roots: [../outside]\n", "repo-relative"),
    ):
        (tmp_path / "lockstep.yaml").write_text(
            "schema: lockstep.side.v1\naddons:\n  boundaries:\n    mode: block\n    rules:\n" + bad_rule,
            encoding="utf-8",
        )
        assert main(["check", "--repo", str(tmp_path)]) == 2
        assert needle in capsys.readouterr().err

    _write_cfg(tmp_path, "block")
    (tmp_path / "apps").mkdir(exist_ok=True)
    (tmp_path / "apps" / "view.tsx").write_text("fetch('https://api.telegram.org/botX/sendMessage')\n", encoding="utf-8")
    assert main(["check", "--repo", str(tmp_path)]) == 1
    assert "apps/view.tsx" in capsys.readouterr().out


def test_boundary_guard_rejects_duplicate_rule_ids(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  boundaries:\n    mode: block\n    rules:\n"
        "      - id: dup-rule\n        pattern: foo\n        roots: [apps]\n"
        "      - id: dup-rule\n        pattern: bar\n        roots: [apps]\n",
        encoding="utf-8",
    )
    assert main(["check", "--repo", str(tmp_path)]) == 2
    assert "duplicate rule id" in capsys.readouterr().err



@pytest.mark.req("boundary-guard/authorized-gateway-passes-and-unauthorized-caller-is-blocked")
def test_allowed_file_under_a_dot_folder_is_exempt(tmp_path: Path) -> None:
    from aes_addons.semantic_spectrum.boundary_guard import check_boundaries, load_config

    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  boundaries:\n    mode: block\n    rules:\n"
        "      - id: r\n        pattern: FORBIDDEN\n        roots: ['.']\n        extensions: [yml]\n"
        "        allowed: ['.github/workflows/x.yml', './docs/y.yml']\n", encoding="utf-8")
    for rel in (".github/workflows/x.yml", "docs/y.yml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("FORBIDDEN\n", encoding="utf-8")
    assert [f.path for f in check_boundaries(tmp_path, load_config(tmp_path).rules)] == []
