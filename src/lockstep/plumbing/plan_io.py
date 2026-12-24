"""Pure git, subprocess, prompt, and JUnit IO helpers for `plan_run` (no domain behavior imports)."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Protocol

from lockstep.plumbing.shell_exec import shell_command

RUNS = "lockstep-runs"
DEFAULT_TEST_CMD = "uv run pytest -q"
DEFAULT_CHECK_CMD = "make check"
DEFAULT_TIMEOUT = 1800
AGENTS = ("claude", "codex")


class Runner(Protocol):
    def __call__(
        self, agent: str, prompt: str, cwd: Path, transcript: Path, timeout: int,
        env: dict[str, str] | None = None, persist: bool = True,
    ) -> int: ...


def git_run(repo: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {r.stderr.strip()}")
    return r.stdout.strip()


def main_checkout(repo: Path) -> Path:
    """Top folder of the repository (the main checkout, not a linked worktree)."""
    return Path(git_run(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def runs_root(repo: Path) -> Path:
    """`${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<repository>` — outside every worktree."""
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return state / RUNS / main_checkout(repo).name


def agent_command(agent: str, prompt: str, cwd: Path, persist: bool = True) -> tuple[list[str], Path]:
    """The CLI command for `claude` or `codex`, and its working directory."""
    if agent == "claude":
        argv = ["claude", "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "bypassPermissions"]
        if not persist:
            argv.append("--no-session-persistence")
        return argv + [prompt], cwd
    if agent == "codex":
        argv = ["codex", "exec", "--json", "--dangerously-bypass-approvals-and-sandbox", "-C", str(cwd)]
        if not persist:
            argv.append("--ephemeral")
        return argv + [prompt], cwd
    raise ValueError(f"unknown agent {agent!r}; use claude or codex")


def default_runner(
    agent: str, prompt: str, cwd: Path, transcript: Path, timeout: int,
    env: dict[str, str] | None = None, persist: bool = True,
) -> int:
    """Run one agent session, saving its JSON event stream to `transcript`; return 124 on timeout."""
    argv, start = agent_command(agent, prompt, cwd, persist)
    with transcript.open("w", encoding="utf-8") as out, transcript.with_suffix(".stderr").open("w", encoding="utf-8") as err:
        try:
            return subprocess.run(argv, cwd=start, stdout=out, stderr=err, stdin=subprocess.DEVNULL, timeout=timeout, env=env).returncode
        except subprocess.TimeoutExpired:
            err.write(f"\nlockstep: session stopped after {timeout} s\n")
            return 124


def writer_prompt(change: str, accept_dir: Path) -> str:
    return f"""ACCEPTANCE TEST WRITER. ACCEPT_DIR={accept_dir}

You are in a detached git worktree at a commit that holds a PLAN: the OpenSpec change openspec/changes/{change}/
(proposal.md, spec delta under specs/, tasks.md). Nothing is implemented yet. Another agent will implement the plan
later without seeing your tests.

- Read the plan, and the existing code and tests it names, for fixtures and import patterns. When lockstep.yaml
  has `layout:` rows, they are part of the plan: the files to create, their requirements and their `exports`.
- Write pytest files named test_accept_<n>.py (n = 1, 2, ...) into ACCEPT_DIR, outside the repository. Each test
  checks one scenario of the spec delta through the interfaces the plan names (its "Test seam" section when there is
  one). Import from the repository the way its tests do: the files will be copied into tests/ before they run.
- Each test has a docstring naming the scenario. Do not copy the plan's own test code.
- No paid model or provider calls: patch them the way existing tests do.
- The tests should fail now, for the expected reason (missing behaviour), not an import error in your own code.
  Check by copying a file into tests/, running it, and deleting the copy.
- Do not change or commit anything in the repository.

At the end, list each test and the scenario it checks."""


def implementer_prompt(change: str, check_cmd: str) -> str:
    check = f"Run `{check_cmd}` until it exits 0." if check_cmd != "none" else "Run the repository's tests."
    return f"""You are in a git worktree on a new branch. Implement the plan in openspec/changes/{change}/ exactly as written.

1. Read proposal.md, the spec delta under specs/, and tasks.md. Read AGENTS.md and the AGENTS.md of each folder you edit.
   When lockstep.yaml has `layout:` rows, they are part of the plan: each names a file to create or change, the
   requirements it implements, its tests and its public functions (`exports`). Run `uv run lockstep layout` before
   writing code; it creates each new planned file with its requirement text.
2. Do the tasks in order. Write each task's test first and see it fail, then make it pass. Tick each task (`- [x]`) when done.
3. When all tasks are done, archive the change: `openspec archive {change} --yes`.
4. {check}
5. Commit with plain `git commit`. If a hook refuses, do what its message asks; do not bypass it.

Stay inside the plan. Do not change files the tasks do not name unless the plan cannot work without it; if you do, or
skip, change or reorder a task, record it as a departure. No paid model or provider calls. Do not push, merge or deploy.
If the plan needs a decision only the repository owner can make, stop and say so.

At the end report: Commits (id and message); Departures (every changed file not named in tasks.md, every task
skipped, changed or reordered, with the reason, or "none"); check result and exit status; every hook refusal, quoted."""


def junit_counts(report: Path, cwd: Path, files: list[str]) -> dict[str, int]:
    """Count pytest outcomes for the copied hidden files in this invocation's JUnit report."""
    root = ET.parse(report).getroot()
    if root.tag != "testsuites" or root.find("testsuite") is None:
        raise ValueError("expected a pytest JUnit testsuite")
    hidden = {(cwd / file).resolve() for file in files}
    counts = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    for case in root.findall("./testsuite/testcase"):
        file = case.get("file")
        if case.find("error") is not None:
            counts["errors"] += 1
        elif file is not None and (cwd / file).resolve() in hidden:
            if case.find("failure") is not None:
                counts["failed"] += 1
            elif case.find("skipped") is not None:
                counts["skipped"] += 1
            elif case.get("name"):
                counts["passed"] += 1
    return counts


def run_hidden_tests(cwd: Path, test_cmd: str, files: list[str], log: Path) -> dict[str, Any]:
    cmd = f"{test_cmd} {' '.join(shlex.quote(f) for f in files)}"
    with tempfile.TemporaryDirectory(prefix="pytest-", dir=log.parent.resolve()) as tmp:
        report = Path(tmp) / "report.xml"
        args = shlex.join([f"--junitxml={report.as_posix()}", f"--rootdir={cwd.as_posix()}", "-o", "junit_family=xunit1"])
        opts = f"{os.environ.get('PYTEST_ADDOPTS', '')} {args}".lstrip()
        r = subprocess.run(shell_command(cmd), cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTEST_ADDOPTS": opts})
        try:
            result: dict[str, Any] = junit_counts(report, cwd, files)
        except (OSError, ValueError, ET.ParseError):
            result = {"passed": None, "failed": None, "errors": None, "skipped": None,
                      "report_error": "No readable pytest JUnit report. Use a pytest command that preserves PYTEST_ADDOPTS."}
        result["report"] = None
        if report.is_file():
            saved_report = log.with_suffix(".xml")
            report.replace(saved_report)
            result["report"] = saved_report.name
    log.write_text(f"$ {cmd}\n{r.stdout}\n{r.stderr}", encoding="utf-8")
    return {"exit": r.returncode, **result}


def hidden_files(run_dir: Path) -> list[Path]:
    return sorted((run_dir / "accept").glob("test_accept_*.py"))


def save_summary(run_dir: Path, summary: dict[str, Any]) -> None:
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def load_acceptance_record(run_dir: Path) -> dict[str, Any]:
    """Read an acceptance receipt, requiring a JSON object."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    if not isinstance(summary, dict):
        raise ValueError("expected a run record object")
    return summary
