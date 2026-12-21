"""The ship run record (`Run`: prints each step and appends it to the day's log), its log folder, and `git`.

A leaf module so ship's other modules can share `Run` without importing `ship` itself; `lockstep.ship` re-exports
these names.
"""
import datetime
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lockstep import ship_budget


def default_log_dir(name: str) -> Path:
    """~/code2/.<name>-logs where the ~/code2 workspace exists (its scripts read it), else
    ${XDG_STATE_HOME:-~/.local/state}/<name>/logs, so another machine gets no ~/code2 folder."""
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / f".{name}-logs"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / name / "logs"


class Run:
    """One ship run: prints each step and appends it, with the check's full output, to the day's log."""

    def __init__(self, repo: Path, log_dir: Path | None = None):
        """Open the day's log (in log_dir when given, e.g. `lockstep plan check`'s own folder) and record the start."""
        self.repo = repo
        self.rebased_from: str | None = None  # the head before ship's own rebase, when it rebased
        self.fetch_ok: bool = False
        self.default_tip: str | None = None
        log_dir = log_dir or Path(os.environ.get("SHIP_LOG_DIR") or default_log_dir("ship"))
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log = log_dir / f"{datetime.date.today().isoformat()}.log"
        self.write(f"\n=== ship {repo} at {datetime.datetime.now().isoformat(timespec='seconds')}")

    def write(self, text: str) -> None:
        """Append text to the day's log."""
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(text.rstrip("\n") + "\n")

    def say(self, line: str) -> None:
        """Print one line and append it to the day's log."""
        print(line)
        self.write(line)

    def step(self, name: str, cmd: list[str] | str, *, shell: bool = False, env: dict[str, str] | None = None, timed: bool = False, cwd: Path | None = None) -> subprocess.CompletedProcess:
        """Run one step in the repository, print and log its exit status and time (`timed`: stamp the output, ship_budget)."""
        started = time.monotonic()
        if sys.platform == "win32" and isinstance(cmd, list) and cmd and not shell:
            resolved = shutil.which(cmd[0])
            if resolved:
                cmd = [resolved, *cmd[1:]]
        if timed: return ship_budget.timed_step(self, name, cmd, env)
        result = subprocess.run(cmd, cwd=cwd or self.repo, shell=shell, capture_output=True, text=True,
                                env={**os.environ, "NO_COLOR": "1", **(env or {})})
        self.say(f"ship: {name}: exit status {result.returncode} ({time.monotonic() - started:.1f} s)")
        self.write(result.stdout + result.stderr)
        return result

    def fail(self, message: str) -> int:
        """Report why the run stopped; exit status 1."""
        self.say(f"ship: stopped: {message}; exit status 1 (log {self.log})")
        return 1


def git(repo: Path, *args: str) -> str:
    """Return git's stripped output, raising on failure."""
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()
