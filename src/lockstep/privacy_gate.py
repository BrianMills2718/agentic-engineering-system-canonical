"""Refuse to publish a commit of a public repository that no privacy check read.

A read is recorded per commit, keyed on the commit's message and the content it adds (not its sha), so ship's
own rebase does not undo it while a changed message or added line does. Records are lines in
$SHIP_STATE_DIR/privacy.jsonl (default ~/.local/state/ship), scoped to the origin URL. A record is the
caller's statement that a check ran; it does not prove one did.

Implements: ship/publish-only-commits-a-privacy-check-read

Requirement text (generated):
    ship/publish-only-commits-a-privacy-check-read: After it has caught up with the default branch
        and before it pushes, `ship` SHALL list the commits of the branch that are not on the
        default branch and add content (a line, a binary file or a new file). It SHALL go on when
        each has a recorded privacy read or when `gh repo view --json visibility` says `PRIVATE` or
        `INTERNAL`. Otherwise (a public repository, or a visibility or commit list that cannot be
        read) it SHALL refuse with nothing pushed, naming the unread commits and the command that
        records a read with the head filled in. A read SHALL be recorded by `ship
        --record-privacy-check <sha> --by <who>`, which covers the commits up to `<sha>` and ships
        nothing. A record SHALL still cover a commit after a rebase that keeps its message and added
        content, and SHALL not cover a commit whose message or added content differs.
        `--privacy-override "<reason>"` SHALL let the run go on and append the reason to the record
        file. A branch whose commits add nothing SHALL not be checked, and ship SHALL say so.

[[[cog import lockstep.cogtext as c; c.docstring("src:lockstep:privacy_gate.py", indent=0)]]]
Plan (generated from lockstep.yaml layout and OpenSpec; edit the spec or the layout row, not this text):

Implements: ship/publish-only-commits-a-privacy-check-read

### Requirement: Publish only commits a privacy check read

After it has caught up with the default branch and before it pushes, `ship` SHALL list the commits of the branch that
are not on the default branch and add content (a line, a binary file or a new file). It SHALL go on when each has a
recorded privacy read or when `gh repo view --json visibility` says `PRIVATE` or `INTERNAL`. Otherwise (a public
repository, or a visibility or commit list that cannot be read) it SHALL refuse with nothing pushed, naming the
unread commits and the command that records a read with the head filled in. A read SHALL be recorded by
`ship --record-privacy-check <sha> --by <who>`, which covers the commits up to `<sha>` and ships nothing. A record
SHALL still cover a commit after a rebase that keeps its message and added content, and SHALL not cover a commit
whose message or added content differs. `--privacy-override "<reason>"` SHALL let the run go on and append the reason
to the record file. A branch whose commits add nothing SHALL not be checked, and ship SHALL say so.

Source: Brian, 2026-11-28, "continue", to the recommendation that `ship` enforce the privacy check (issue #1122).
Refusing, the override, the match on content and skipping delete-only commits are inferred by agent: publishing
cannot be undone, and an exact-head match would be invalidated by ship's own rebase.

#### Scenario: An unread commit on a public repository pushes nothing

- **GIVEN** a public repository and a branch with no recorded read
- **WHEN** ship runs
- **THEN** it exits 1, names the record command, and the branch is not on the remote

#### Scenario: A recorded read merges, and still counts after a rebase

- **GIVEN** a public repository and a read recorded at the branch head
- **WHEN** ship runs, including after the default branch moved and ship rebased the branch
- **THEN** it merges

#### Scenario: A commit added after the read is refused

- **GIVEN** a read recorded at a head, and one more commit that adds content
- **WHEN** ship runs
- **THEN** it exits 1, names only the new commit as unread, and the branch is not on the remote

#### Scenario: A private repository and a delete-only branch need no read

- **GIVEN** a private repository, or a branch whose commits only delete lines
- **WHEN** ship runs with no record
- **THEN** it merges; and a repository whose visibility cannot be read is refused

#### Scenario: An override ships and is recorded

- **GIVEN** a public repository with no record
- **WHEN** ship runs with `--privacy-override "reason"`
- **THEN** it merges and the record file holds the reason

Tested by: tests/test_ship.py

Declares (typed signatures, from the plan):
  add_arguments(parser: argparse.ArgumentParser) -> None
  record_command(repo: Path, sha: str, by: str | None, say: Callable[[str], None], fail: Callable[[str], int]) -> int
  refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None
[[[end]]]
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

_OPEN_TO_FEW = {"PRIVATE", "INTERNAL"}


def _git(repo: Path, *args: str) -> bytes:
    """git's output; RuntimeError when git cannot answer, so what would be published is not known."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def _records_file() -> Path:
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship")) / "privacy.jsonl"


def _origin(repo: Path) -> str:
    return _git(repo, "remote", "get-url", "origin").decode().strip()


def _new_commits(repo: Path, head: str) -> list[str]:
    """The commits up to head that the default branch does not have, oldest first."""
    named = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
                           capture_output=True, text=True).stdout.strip()
    return _git(repo, "rev-list", "--reverse", f"{named or 'origin/main'}..{head}").decode().split()


def _added_by(repo: Path, commit: str) -> tuple[str, bool]:
    """The commit's key (message and added content) and whether it adds any content."""
    digest = hashlib.sha256(_git(repo, "show", "-s", "--format=%B", commit).strip())
    patch = _git(repo, "show", "--format=", "--patch", "--no-renames", "--no-textconv", "--no-ext-diff",
                 "--no-color", "--full-index", "--diff-merges=remerge", commit)
    adds, in_hunk, path, blob = False, False, b"", b""
    for line in patch.split(b"\n"):
        if line.startswith(b"diff --git "):
            path, in_hunk = line, False
        elif line.startswith(b"@@"):
            in_hunk = True
        elif in_hunk:
            if line.startswith(b"+"):
                digest.update(b"\0" + path + b"\0" + line)
                adds = True
        elif line.startswith(b"new file mode "):
            digest.update(b"\0new\0" + path)
            adds = True
        elif line.startswith(b"index "):
            blob = line.split()[1].split(b"..")[-1]
        elif line.startswith(b"Binary files ") and not line.endswith(b" and /dev/null differ"):
            digest.update(b"\0binary\0" + path + b"\0" + blob)
            adds = True
    return digest.hexdigest(), adds


def _read_keys(origin: str) -> set[str]:
    try:
        lines = _records_file().read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    keys: set[str] = set()
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("origin") == origin and entry.get("kind") == "read":
            keys.update(entry.get("keys") or [])
    return keys


def _append(entry: dict) -> None:
    path = _records_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry["time"] = datetime.datetime.now().isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add ship's three privacy options."""
    parser.add_argument("--record-privacy-check", metavar="SHA",
                        help="record that a privacy check read the commits up to SHA, and ship nothing")
    parser.add_argument("--by", help="who or what read them, with --record-privacy-check")
    parser.add_argument("--privacy-override", metavar="REASON",
                        help="publish commits with no recorded privacy read; the reason is recorded")


def record_command(repo: Path, sha: str, by: str | None, say: Callable[[str], None],
                   fail: Callable[[str], int]) -> int:
    """Run `ship --record-privacy-check`: record the read, or say why not; the exit status."""
    if not (by or "").strip():
        return fail("--record-privacy-check needs --by <who read it>")
    try:
        say(_record_read(repo, sha, str(by)))
    except (RuntimeError, OSError) as exc:
        return fail(f"the read was not recorded: {exc}")
    return 0


def _record_read(repo: Path, sha: str, by: str) -> str:
    """Record that `by` read the commits up to sha; return the line to print."""
    head = _git(repo, "rev-parse", "--verify", f"{sha}^{{commit}}").decode().strip()
    commits = _new_commits(repo, head)
    _append({"kind": "read", "origin": _origin(repo), "head": head, "by": by,
             "keys": [_added_by(repo, c)[0] for c in commits]})
    return f"ship: privacy read recorded: {len(commits)} commits up to {head[:12]}, read by {by}"


def _visibility(repo: Path) -> str:
    """PUBLIC, PRIVATE or INTERNAL as GitHub says, or "UNREADABLE"."""
    done = subprocess.run(["gh", "repo", "view", "--json", "visibility"], cwd=repo, capture_output=True, text=True)
    try:
        return json.loads(done.stdout)["visibility"].upper() if done.returncode == 0 else "UNREADABLE"
    except (ValueError, KeyError, TypeError, AttributeError):
        return "UNREADABLE"


def refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None:
    """Return why pushing head would publish unread commits, or None; `say` prints and logs one line."""
    try:
        keyed = [(c, *_added_by(repo, c)) for c in _new_commits(repo, head)]
        adding = [(c, key) for c, key, adds in keyed if adds]
        if not adding:
            say("ship: privacy read: not needed, the branch adds nothing")
            return None
        origin = _origin(repo)
        read = _read_keys(origin)
        unread = [c for c, key in adding if key not in read]
        if not unread:
            say(f"ship: privacy read: recorded for all {len(adding)} commits that add content")
            return None
        seen = _visibility(repo)
        if seen in _OPEN_TO_FEW:
            say(f"ship: privacy read: not needed, the repository is {seen.lower()}")
            return None
        if override is not None and override.strip():
            _append({"kind": "override", "origin": origin, "head": head, "reason": override, "unread": unread})
            say(f"ship: privacy read: OVERRIDDEN for {len(unread)} unread commits: {override}")
            return None
        listed = "\n".join("  " + _git(repo, "show", "-s", "--format=%h %s", "--abbrev=12", c).decode().strip()
                           for c in unread)
    except (RuntimeError, OSError) as exc:
        return f"privacy read: cannot tell what would be published ({exc})"
    return (f"privacy read: the repository's visibility is {seen.lower()} and {len(unread)} commits have no recorded "
            f"privacy check:\n{listed}\nRun the publish-checker subagent (skill public-publish) on them, then, only "
            f"if it says publish:\n  ship --record-privacy-check {head} --by publish-checker\n"
            "Where no check can run: --privacy-override \"<reason>\" (recorded)")
