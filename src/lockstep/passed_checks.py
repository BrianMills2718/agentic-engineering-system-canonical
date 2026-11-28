"""ship's record of trees whose check passed, one JSON line each in $SHIP_STATE_DIR/passed.jsonl.

Implements: ship/skip-a-check-that-already-passed-on-the-same-tree

Requirement text (generated):
    ship/skip-a-check-that-already-passed-on-the-same-tree: After the check exits 0 on an unchanged
        tree, `scripts/ship.py` SHALL append the tree hash (`git rev-parse HEAD^{tree}`), check
        command, repository, head and time to `~/.local/state/ship/passed.jsonl` (folder overridable
        by `$SHIP_STATE_DIR`). Before running the check, when an entry has the same tree hash and
        check command, ship SHALL skip the check and print and log `ship: check skipped: tree <hash>
        already passed`<cmd>`at <time> (head <sha>)`. `--recheck` SHALL run the check regardless. A
        failed check SHALL record nothing.

[[[cog import lockstep.cogtext as c; c.docstring("src:lockstep:passed_checks.py", indent=0)]]]
Plan (generated from lockstep.yaml layout and OpenSpec; edit the spec or the layout row, not this text):

Implements: ship/skip-a-check-that-already-passed-on-the-same-tree

### Requirement: Skip a check that already passed on the same tree

After the check exits 0 on an unchanged tree, `scripts/ship.py` SHALL append the tree hash
(`git rev-parse HEAD^{tree}`), check command, repository, head and time to
`~/.local/state/ship/passed.jsonl` (folder overridable by `$SHIP_STATE_DIR`). Before running the
check, when an entry has the same tree hash and check command, ship SHALL skip the check and print
and log `ship: check skipped: tree <hash> already passed`<cmd>`at <time> (head <sha>)`. `--recheck`
SHALL run the check regardless. A failed check SHALL record nothing.

Source: inferred by agent from a 14-day audit of `~/code2/.ship-logs/`: identical trees were re-checked after unrelated failures.

#### Scenario: A tree that already passed skips the check

- **GIVEN** a tree whose check passed in an earlier ship run, now under a different head
- **WHEN** ship runs with the same check command
- **THEN** it prints `check skipped`, does not run the check, merges the new head and exits 0

#### Scenario: Recheck runs the check again

- **GIVEN** a tree whose check already passed
- **WHEN** ship runs with `--recheck`
- **THEN** it runs the check again

#### Scenario: A different check command or a failed check is not skipped

- **GIVEN** a tree whose check failed, or passed only under another command
- **WHEN** ship runs
- **THEN** it runs the check

Tested by: tests/test_ship.py

Declares (typed signatures, from the plan):
  state_dir() -> Path
  already_passed(tree: str, check: str) -> dict | None
  record_pass(repo: Path, tree: str, check: str, head: str) -> None
[[[end]]]
"""

from __future__ import annotations

import datetime
import json
import os
from pathlib import Path


def state_dir() -> Path:
    """Return ship's state folder: $SHIP_STATE_DIR, else ~/.local/state/ship."""
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship"))


def _passed_record() -> Path:
    """Return the file of trees whose check passed."""
    return state_dir() / "passed.jsonl"


def already_passed(tree: str, check: str) -> dict | None:
    """Return the newest record of this tree passing this check command, or None."""
    found = None
    try:
        lines = _passed_record().read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("tree") == tree and entry.get("check") == check:
            found = entry
    return found


def record_pass(repo: Path, tree: str, check: str, head: str) -> None:
    """Append that this tree passed this check command."""
    record = _passed_record()
    record.parent.mkdir(parents=True, exist_ok=True)
    entry = {"tree": tree, "check": check, "repo": str(repo), "head": head,
             "time": datetime.datetime.now().isoformat(timespec="seconds")}
    with record.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
