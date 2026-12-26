"""Tests for turning the LikeC4 diagram into import-linter contracts."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

from lockstep.checks_domain.check_arch import contracts_from_model, render

MODEL = {
    "elements": {
        "cli": {"id": "cli", "metadata": {"python": "app.cli"}},
        "detect": {"id": "detect", "metadata": {"python": "app.detect"}},
        "apply": {"id": "apply", "metadata": {"python": "app.apply"}},
        "docs": {"id": "docs"},
    },
    "relations": {
        "r1": {"source": {"model": "cli"}, "target": {"model": "detect"}},
        "r2": {"source": {"model": "cli"}, "target": {"model": "apply"}},
    },
}


@pytest.mark.req("check-arch/arch-missing-arrow-forbids-the-import")
def test_missing_arrow_forbids_the_import():
    forbidden = contracts_from_model(MODEL)
    assert forbidden == {
        "app.apply": ["app.cli", "app.detect"],
        "app.cli": [],
        "app.detect": ["app.apply", "app.cli"],
    }


@pytest.mark.req("check-arch/arch-diagram-changed-without-regenerating")
def test_diagram_changed_without_regenerating():
    old = render(contracts_from_model(MODEL), root="app")
    changed = {**MODEL, "relations": {**MODEL["relations"],
               "r3": {"source": {"model": "detect"}, "target": {"model": "apply"}}}}
    new = render(contracts_from_model(changed), root="app")
    assert old != new
    assert "app.apply" not in new.split("[importlinter:contract:app.detect]")[1].split("[")[0]


@pytest.mark.slow  # runs LikeC4 through npx (network or npx cache)
@pytest.mark.req("check-arch/arch-invalid-diagram-stops-generation")
def test_invalid_diagram_stops_generation(tmp_path):
    from lockstep.checks_domain.check_arch import export_model

    arch = tmp_path / "docs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "model.c4").write_text(
        "specification {\n  element component\n}\n"
        "model {\n"
        "  cli = component 'Command line'\n"
        "  views = component 'Views'\n"
        "  cli -> views 'shows'\n"
        "}\n"
    )
    with pytest.raises(RuntimeError, match="Invalid"):
        export_model(tmp_path)


# --- the code is checked against the committed contracts, not only the contracts against the diagram ---

import lockstep.checks_domain.check_arch as arch_mod
from lockstep.checks_cli import run as run_check
from lockstep_checks_support import write, repo  # noqa: F401  # re-exported as pytest fixture

CONTRACTS = render(contracts_from_model(MODEL), root="app")


def _app(repo, detect_source):
    write(repo, "src/app/__init__.py", "")
    write(repo, "src/app/cli.py", "from app.detect import greet\n")
    write(repo, "src/app/apply.py", "")
    write(repo, "src/app/detect.py", detect_source)
    write(repo, ".importlinter", CONTRACTS)
    # the diagram check is not under test here: pretend the committed file is current
    return repo


@pytest.fixture
def fresh(monkeypatch):
    monkeypatch.setattr(arch_mod, "generate", lambda root, likec4=arch_mod.LIKEC4: CONTRACTS)


@pytest.mark.req("check-arch/arch-an-import-the-diagram-forbids-is-refused")
def test_an_import_the_diagram_forbids_is_refused(repo, fresh, capsys):
    _app(repo, "from app.cli import greet\n")
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "app.detect" in out and "app.cli" in out and "BROKEN" in out


@pytest.mark.req("check-arch/arch-an-import-the-diagram-forbids-is-refused")
def test_code_that_follows_the_diagram_is_accepted(repo, fresh, capsys):
    _app(repo, "def greet():\n    return 'hello'\n")
    assert run_check(["arch", "check", "--repo", str(repo)]) == 0
    assert "exit=0" in capsys.readouterr().out


@pytest.mark.req("check-arch/arch-missing-import-linter-fails-loudly")
def test_a_missing_import_linter_fails_loudly(repo, fresh, monkeypatch, capsys):
    _app(repo, "def greet():\n    return 'hello'\n")
    monkeypatch.setattr(arch_mod, "lint_imports_command", lambda: None)
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    assert "import-linter is not installed" in capsys.readouterr().out


@pytest.mark.req("check-arch/arch-a-diagram-that-maps-no-packages-passes")
def test_a_diagram_that_maps_no_packages_passes_without_running_import_linter(tmp_path, monkeypatch):
    """code2-workspace's diagram maps no Python packages: there is nothing to check, so the check passes.

    Before the fix import-linter crashed on the empty `root_packages =` and Lockstep counted that as one broken
    contract (reported by the code-88 session, 2026-11-12).
    """
    from lockstep.checks_domain import check_arch as arch_mod

    (tmp_path / ".importlinter").write_text(arch_mod.HEADER + "[importlinter]\nroot_packages =\n")
    monkeypatch.setattr(arch_mod, "lint_imports_command", lambda: (_ for _ in ()).throw(AssertionError("ran")))
    broken, report = arch_mod.lint_imports(tmp_path)
    assert broken == 0
    assert "no contracts" in report


@pytest.mark.req("check-arch/arch-mermaid-block-updates-on-gen-and-fails-check-when-stale")
def test_mermaid_block_updates_on_gen_and_fails_check_when_stale(repo, monkeypatch, capsys):
    write(repo, "docs/architecture/model.c4", "// diagram\n")
    write(
        repo,
        "docs/architecture/arc42.md",
        "# Arch\n\n<!-- lockstep arch-diagram -->\nold\n<!-- /lockstep arch-diagram -->\n",
    )
    write(repo, "src/app/__init__.py", "")
    write(repo, "src/app/cli.py", "")
    write(repo, "src/app/detect.py", "")
    write(repo, "src/app/apply.py", "")
    model_v1 = {
        "elements": {
            "cli": {"id": "cli", "title": "CLI", "metadata": {"python": "app.cli"}},
            "detect": {"id": "detect", "title": "Detect", "metadata": {"python": "app.detect"}},
            "apply": {"id": "apply", "title": "Apply", "metadata": {"python": "app.apply"}},
        },
        "relations": {
            "r1": {"source": {"model": "cli"}, "target": {"model": "detect"}, "title": "calls"},
        },
    }
    monkeypatch.setattr(arch_mod, "export_model", lambda root, likec4=arch_mod.LIKEC4: model_v1)
    assert run_check(["arch", "gen", "--repo", str(repo)]) == 0
    arc = (repo / "docs/architecture/arc42.md").read_text(encoding="utf-8")
    assert "```mermaid" in arc and "flowchart TD" in arc
    assert 'cli["CLI (app.cli)"]' in arc
    assert 'cli -->|"calls"| detect' in arc
    assert "*Generated from [model.c4](model.c4)" in arc

    # Fresh check passes; adding a new relation makes the arc42 diagram stale and exits 1.
    monkeypatch.setattr(arch_mod, "lint_imports", lambda root: (0, "ok"))
    assert run_check(["arch", "check", "--repo", str(repo)]) == 0
    model_v2 = {
        **model_v1,
        "relations": {
            **model_v1["relations"],
            "r2": {"source": {"model": "cli"}, "target": {"model": "apply"}, "title": "runs"},
        },
    }
    monkeypatch.setattr(arch_mod, "export_model", lambda root, likec4=arch_mod.LIKEC4: model_v2)
    # Keep .importlinter matching model_v2 so staleness comes strictly from arc42.md.
    (repo / ".importlinter").write_text(arch_mod.render(arch_mod.contracts_from_model(model_v2)), encoding="utf-8")
    capsys.readouterr()
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "docs/architecture/arc42.md" in out and "stale=1" in out


@pytest.mark.req("check-arch/arch-nested-module-contracts-skip-ancestor-pairs-and-render-declared-views")
def test_nested_module_contracts_inherit_arrows_and_render_declared_views(repo):
    nested_model = {
        "elements": {
            "pkg": {"id": "pkg", "title": "Package", "metadata": {"python": "app.pkg"}},
            "pkg.a": {"id": "pkg.a", "title": "Behavior A", "metadata": {"python": "app.pkg.a"}},
            "pkg.b": {"id": "pkg.b", "title": "Behavior B", "metadata": {"python": "app.pkg.b"}},
            "core": {"id": "core", "title": "Core", "metadata": {"python": "app.core"}},
        },
        "relations": {
            "r1": {"source": {"model": "pkg.a"}, "target": {"model": "pkg.b"}, "title": "calls"},
            "r2": {"source": {"model": "pkg"}, "target": {"model": "core"}, "title": "uses"},
        },
        "views": {
            "index": {
                "title": "Landscape view",
                "nodes": [{"id": "pkg"}, {"id": "core"}],
                "edges": [{"source": "pkg", "target": "core", "label": "uses"}],
            },
            "overview": {
                "title": "Package overview",
                "nodes": [{"id": "pkg"}, {"id": "core"}],
                "edges": [{"source": "pkg", "target": "core", "label": "uses"}],
            },
            "pkg_behaviors": {
                "title": "Package behaviors",
                "nodes": [{"id": "pkg.a"}, {"id": "pkg.b"}],
                "edges": [{"source": "pkg.a", "target": "pkg.b", "label": "calls"}],
            },
        },
    }
    forbidden = contracts_from_model(nested_model)
    assert forbidden == {
        "app.core": ["app.pkg"],
        "app.pkg": [],
        "app.pkg.a": [],
        "app.pkg.b": ["app.pkg.a"],
    }
    primary = arch_mod.render_mermaid(nested_model)
    assert 'pkg["Package (app.pkg)"]' in primary
    assert 'core["Core (app.core)"]' in primary
    assert "pkg_a" not in primary and "pkg_b" not in primary

    write(repo, "docs/architecture/model.c4", "// diagram\n")
    write(repo, "docs/architecture/arc42.md", "# Arch\n\n<!-- lockstep arch-diagram -->\n<!-- /lockstep arch-diagram -->\n")
    assert arch_mod.sync_arch_diagram(repo, nested_model, check=False) is True
    arc = (repo / "docs/architecture/arc42.md").read_text(encoding="utf-8")
    assert "#### Package overview" in arc and "#### Package behaviors" in arc
    assert 'pkg_a -->|"calls"| pkg_b' in arc
    assert arch_mod.sync_arch_diagram(repo, nested_model, check=True) is False


# --- a LikeC4 that could not run is a tool failure, not a verdict on the diagram ---

# npm's own output when it cannot write its cache: the 2026-11-18 nightly failure in enforced-planning,
# which `invalid_diagram=1` made look like a broken diagram (BRI-118).
NPM_EACCES = (
    "npm error code EACCES\n"
    "npm error syscall mkdir\n"
    "npm error path /home/node/.npm/_cacache\n"
    "npm error Your cache folder contains root-owned files, due to a bug in previous versions of npm\n"
)
LIKEC4_INVALID = "ERROR likec4 Invalid /repo/docs/architecture/model.c4\n    Line 5: Expecting token of type '}'\n"


def _npx(monkeypatch, validate: subprocess.CompletedProcess, version: subprocess.CompletedProcess):
    """Make npx present and answer `validate` and `--version` with the given results."""
    monkeypatch.setattr(arch_mod.shutil, "which", lambda name: f"/usr/bin/{name}")

    def run(command, *args, **kwargs):
        idx = next(i for i, a in enumerate(command) if Path(a).stem == "npx")
        npx = command[idx:]
        assert Path(npx[0]).stem == "npx" and npx[1:3] == ["--yes", arch_mod.LIKEC4], command
        return version if npx[3:] == ["--version"] else validate

    monkeypatch.setattr(arch_mod.subprocess, "run", run)


@pytest.mark.req("check-arch/arch-a-missing-npx-is-a-tool-failure")
def test_a_missing_npx_is_a_tool_failure(repo, monkeypatch, capsys):
    monkeypatch.setattr(arch_mod.shutil, "which", lambda name: None)
    monkeypatch.setattr(arch_mod.subprocess, "run", lambda *a, **k: pytest.fail("npx was run anyway"))
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "RESULT arch-check tool_unavailable=1 exit=1" in out
    assert "invalid_diagram" not in out
    assert "npx is not installed" in out


@pytest.mark.req("check-arch/arch-a-likec4-that-cannot-start-is-a-tool-failure")
def test_a_likec4_that_cannot_start_is_a_tool_failure(repo, monkeypatch, capsys):
    # npm fails before LikeC4 runs, so `--version` fails too: nothing was learned about the diagram.
    _npx(monkeypatch,
         validate=subprocess.CompletedProcess([], 1, "", NPM_EACCES),
         version=subprocess.CompletedProcess([], 1, "", NPM_EACCES))
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "RESULT arch-check tool_unavailable=1 exit=1" in out
    assert "invalid_diagram" not in out
    assert "root-owned files" in out  # npm's own report is carried through


@pytest.mark.req("check-arch/arch-a-failing-diagram-export-is-a-tool-failure")
def test_a_failing_json_export_is_a_tool_failure(repo, monkeypatch, capsys):
    # The diagram validated, so a failing export is the tool's problem, not the diagram's.
    _npx(monkeypatch,
         validate=subprocess.CompletedProcess([], 0, "", ""),
         version=subprocess.CompletedProcess([], 0, "1.60.0\n", ""))

    def run(command, *args, **kwargs):
        exported = "export" in command
        return subprocess.CompletedProcess(command, 1 if exported else 0, "", "out of memory\n" if exported else "")

    monkeypatch.setattr(arch_mod.subprocess, "run", run)
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "RESULT arch-check tool_unavailable=1 exit=1" in out
    assert "invalid_diagram" not in out


@pytest.mark.req("check-arch/arch-invalid-diagram-stops-generation")
def test_an_invalid_diagram_is_still_an_invalid_diagram(repo, monkeypatch, capsys):
    # LikeC4 ran (`--version` works), so its non-zero validate is a verdict on the diagram.
    _npx(monkeypatch,
         validate=subprocess.CompletedProcess([], 1, LIKEC4_INVALID, ""),
         version=subprocess.CompletedProcess([], 0, "1.60.0\n", ""))
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "RESULT arch-check invalid_diagram=1 exit=1" in out
    assert "tool_unavailable" not in out


@pytest.mark.slow  # runs LikeC4 through npx (network or npx cache)
@pytest.mark.req("check-arch/arch-invalid-diagram-stops-generation")
def test_a_real_invalid_diagram_reports_invalid_diagram(repo, capsys):
    write(repo, "docs/architecture/model.c4",
          "specification {\n  element component\n}\n"
          "model {\n"
          "  cli = component 'Command line'\n"
          "  views = component 'Views'\n"  # `views` is a keyword LikeC4 cannot parse here
          "  cli -> views 'shows'\n"
          "}\n")
    assert run_check(["arch", "check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "RESULT arch-check invalid_diagram=1 exit=1" in out
    assert "tool_unavailable" not in out


def _stuck_npx(tmp_path, monkeypatch, script: str) -> Path:
    """Put an `npx` that runs `script` first on PATH and return the folder it writes its marker files in."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "npx").write_text(f"#!/bin/sh\ncd '{tmp_path}'\n{script}\n")
    (bin_dir / "npx").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return tmp_path


def _wait_for(condition, seconds: float = 20) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def _running(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0] != "Z"
    except (FileNotFoundError, ProcessLookupError):
        return False


def _check_in_its_own_process(limit: int) -> subprocess.Popen:
    """Start one LikeC4 run in a separate Python process, which the test can kill as a stopped test run would."""
    code = ("from lockstep.checks_domain import check_arch as arch\n"
            f"arch.NPX_TIMEOUT_SECONDS = {limit}\n"
            "arch._npx(['export'], arch.LIKEC4)\n")
    src = str(Path(arch_mod.__file__).resolve().parents[2])
    return subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": src},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


STUCK = "sleep 60 &\necho $! > grandchild.tmp && mv grandchild.tmp grandchild\nwait"
needs_timeout = pytest.mark.skipif(not (shutil.which("timeout") and Path("/proc").is_dir()),
                                   reason="needs GNU timeout and /proc")


@pytest.mark.skip_ok("needs GNU timeout and /proc on POSIX")
@needs_timeout
@pytest.mark.req("check-arch/arch-a-likec4-run-past-the-limit-is-a-tool-failure")
def test_a_likec4_run_past_the_limit_is_a_tool_failure(tmp_path, monkeypatch):
    marks = _stuck_npx(tmp_path, monkeypatch, STUCK)
    monkeypatch.setattr(arch_mod, "NPX_TIMEOUT_SECONDS", 2, raising=False)
    started = time.monotonic()
    with pytest.raises(arch_mod.DiagramToolUnavailable, match="did not finish"):
        arch_mod.export_model(tmp_path)
    assert time.monotonic() - started < 30
    grandchild = int((marks / "grandchild").read_text())
    assert _wait_for(lambda: not _running(grandchild))


@pytest.mark.skip_ok("needs GNU timeout and /proc on POSIX")
@needs_timeout
@pytest.mark.req("check-arch/arch-a-killed-lockstep-leaves-no-likec4-past-the-limit")
def test_a_killed_lockstep_leaves_no_likec4_past_the_limit(tmp_path, monkeypatch):
    marks = _stuck_npx(tmp_path, monkeypatch, STUCK)
    check = _check_in_its_own_process(limit=5)
    try:
        assert _wait_for((marks / "grandchild").exists)
    finally:
        check.kill()
        check.wait()
    grandchild = int((marks / "grandchild").read_text())
    assert _running(grandchild)  # the kill alone does not reach it; the limit does
    assert _wait_for(lambda: not _running(grandchild))


@pytest.mark.skip_ok("POSIX shell fake npx script requires POSIX exec")
@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell fake npx script")
@pytest.mark.req("check-arch/arch-likec4-output-does-not-depend-on-a-living-reader")
def test_likec4_output_does_not_depend_on_a_living_reader(tmp_path, monkeypatch):
    script = ("touch started\nwhile [ ! -e caller-gone ]; do sleep 0.05; done\n"
              "echo written\necho written >&2\ntouch finished")
    marks = _stuck_npx(tmp_path, monkeypatch, script)
    check = _check_in_its_own_process(limit=60)
    try:
        assert _wait_for((marks / "started").exists)
    finally:
        check.kill()
        check.wait()
    (marks / "caller-gone").touch()
    assert _wait_for((marks / "finished").exists, 10)
