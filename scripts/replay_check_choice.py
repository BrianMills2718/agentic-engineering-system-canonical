"""Replay past `ship` check choices (gate `check-choice` in planning-verdicts/*.jsonl) through today's decision.

Prints one `REFUSE <repo> <branch> <time> <check>` line per past run that `ship_check_choice.decide` would now refuse
under `--mode` (default block, the shipped default), then a count. A run whose record says its branch added the check
(`check_source` `branch`) passes the bootstrap path. Usage:
`python scripts/replay_check_choice.py [--mode block] [DIR]` (DIR defaults to ~/code2/.ship-logs/planning-verdicts).

Implements: ship/every-ship-run-records-which-check-it-used

Requirement text (generated):
    ship/every-ship-run-records-which-check-it-used: For every run that reaches the check choice,
        `ship` SHALL print and log which check it used and where it came from (`committed`,
        `makefile`, `flag`, or `branch` for the bootstrap path), and SHALL append one line to
        `planning-verdicts/<date>.jsonl` (gate `check-choice`) holding `check`, `check_source`,
        `committed_check` (the repository's own check, or null) and `flag_overrode_check` (true when
        a flag differed from it), with the override mode and outcome (`pass`, `warn`, `refuse` or
        `off`). `scripts/replay_check_choice.py` SHALL replay those lines through the same decision
        code `ship` uses, under a given override mode, and print each run that would now be refused.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lockstep.ship_check_choice import decide  # noqa: E402  # imported after src is put on sys.path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--mode", choices=("off", "warn", "block"), default="block")
    parser.add_argument("dir", nargs="?", type=Path, default=Path.home() / "code2" / ".ship-logs" / "planning-verdicts")
    args = parser.parse_args(argv)
    runs = refused = 0
    for path in sorted(args.dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict) or row.get("gate") != "check-choice":
                continue
            runs += 1
            given = row.get("check_source") in ("flag", "branch")
            flag, own = (row.get("check") if given else None), row.get("committed_check")
            source = "makefile" if own == "make check" else "committed" if own else None
            added = flag if row.get("check_source") == "branch" else None
            if decide(flag, own, source, args.mode, added)["refusal"]:
                refused += 1
                print(f"REFUSE {row.get('repo')} {row.get('branch')} {row.get('time')} {row.get('check')!r}")
    print(f"{runs} runs replayed in {args.dir} with check_override {args.mode}; {refused} would be refused")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
