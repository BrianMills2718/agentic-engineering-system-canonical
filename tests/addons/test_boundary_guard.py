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
