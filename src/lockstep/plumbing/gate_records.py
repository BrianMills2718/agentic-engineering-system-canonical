"""One JSON line per run of ship's planning gates, beside ship's day log, for a later review of whether each helped.

Brian, 2026-11-25: "i agree witht he warn but we should be recoridn these so we can review them afterwards to see
whether they were helpful or not and how to make the paperwork actually valuable".
"""

import datetime
import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

ORIGIN_NAME = re.compile(r"([^/:]+)[/:]([^/:]+?)(?:\.git)?/?$")


def record_gate_verdict(log: Path, repo: Path, gate: str, mode: str, outcome: str, reason: str | None, *,
                        on_error: Callable[[str], None], extra: dict[str, object] | None = None) -> None:
    """Append this gate run to <log's folder>/planning-verdicts/<date>.jsonl; a write that fails goes to on_error.

    Used by the intent check and the prior-art gate; a write that fails never stops the merge.
    """
    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.stdout.strip() if done.returncode == 0 else ""
    found = ORIGIN_NAME.search(git("remote", "get-url", "origin"))
    record = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
              "repo": "/".join(found.groups()) if found else str(repo), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
              "head": git("rev-parse", "HEAD"), "gate": gate, "mode": mode, "outcome": outcome, "reason": reason,
              **({"task_id": task} if (task := os.getenv("LOCKSTEP_TASK_ID", "").strip()) else {}),
              "log": str(log), **(extra or {})}  # extra: gate-specific fields (ship's check-choice record)
    folder = log.parent / "planning-verdicts"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f"{datetime.date.today().isoformat()}.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except OSError as exc:  # a record that cannot be written never stops a merge; ship's day log says so
        on_error(f"ship: warning: could not record the {gate} verdict ({exc})")
