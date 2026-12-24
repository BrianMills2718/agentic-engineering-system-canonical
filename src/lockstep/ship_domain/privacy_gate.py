"""Refuse to publish a commit of a public repository that no privacy check read.

A read is recorded per commit, keyed on the commit's message and the content it adds (not its sha), so a
rebase does not undo it while a changed message or added line does. Records are lines in
$SHIP_STATE_DIR/privacy.jsonl (default ~/.local/state/ship), scoped to the origin URL. A record is the
caller's statement that a check ran; it does not prove one did.

Status: Active; blocks public merges without a recorded privacy review and picks the right GitHub account.

Implements: privacy-gate/publish-only-commits-a-privacy-check-read
Implements: privacy-gate/route-gh-by-repository-owner

Requirement text (generated):
    privacy-gate/publish-only-commits-a-privacy-check-read: After it has caught up with the default
        branch and before it pushes, `ship` SHALL list every commit of the branch that is not on the
        default branch. Pure-deletion commits (non-octopus commits whose `--no-renames` patch adds
        zero content lines, zero new files, and zero added or modified binary files, and whose
        commit message carries no secret-token pattern) SHALL auto-pass without requiring a recorded
        privacy read and log that they were skipped. It SHALL go on when every remaining commit has
        a recorded privacy read, or when `gh repo view <owner/name> --json visibility` says
        `PRIVATE` or `INTERNAL` for every address `git remote get-url --push --all origin` gives.
        Otherwise (a public repository, a push address that is not on GitHub, or a visibility or
        commit list that cannot be read) it SHALL refuse with nothing pushed, naming the unread
        commits and the command that records a read with the head filled in. A read SHALL be
        recorded by `ship --record-privacy-check <sha> --by <who>`, which covers the commits up to
        `<sha>` and ships nothing, also when `<sha>` is empty. A record SHALL still cover a commit
        after a rebase that keeps its message and added content, whatever the user's git diff
        settings, and SHALL not cover a commit whose message or added content differs; a merge of
        three or more branches is covered only at the same commit id. When every commit was read
        before `ship` rebased the branch and the rebase replayed only those, the rebased and
        regenerated commits SHALL count as read, also when regenerating then fails. A host is on
        GitHub only when it is `github.com`, or an SSH name that `ssh -G` resolves to it.
        `--privacy-override "<reason>"` SHALL let the run go on, also when the commits cannot be
        listed, and append the reason to the record file.
    privacy-gate/route-gh-by-repository-owner: `ship` and its `privacy_gate` visibility probe SHALL
        select the `gh` executable for a repository by its `origin` owner instead of hardcoding
        plain `gh`: use `SHIP_GH` when set, else plain `gh` when `GH_CONFIG_DIR` is explicitly set
        in the environment, else the `github_accounts:` wrapper configured for the `origin` owner in
        `graph-config.yaml` when available on `PATH`, else a matching `gh-<owner>` wrapper on `PATH`
        (case-insensitive, punctuation stripped), else plain `gh`.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

_OPEN_TO_FEW = {"PRIVATE", "INTERNAL"}
# The user's git settings must not change what a commit's patch says, or a key would miss content or stop matching.
_PLAIN = ("-c", "diff.noprefix=false", "-c", "diff.mnemonicPrefix=false", "-c", "diff.srcPrefix=a/",
          "-c", "diff.dstPrefix=b/", "-c", "log.showSignature=false")


def _git(repo: Path, *args: str) -> bytes:
    """git's output; RuntimeError when git cannot answer, so what would be published is not known."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def _records_file() -> Path:
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship")) / "privacy.jsonl"


def _origin(repo: Path) -> str:
    """The origin URL without any user or token, to scope records."""
    return re.sub(r"//[^/@]*@", "//", _git(repo, "remote", "get-url", "origin").decode().strip())


def _new_commits(repo: Path, head: str) -> list[str]:
    """The commits up to head that the default branch does not have, oldest first."""
    named = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    for ref in (named, "origin/main", "origin/master"):
        if ref and not subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", ref],
                                      capture_output=True).returncode:
            return _git(repo, "rev-list", "--reverse", f"{ref}..{head}").decode().split()
    return _git(repo, "rev-list", "--reverse", head, "--not", "--remotes=origin").decode().split()


def _key(repo: Path, commit: str) -> str:
    """A hash of the commit's message and the content it adds."""
    digest = hashlib.sha256(_git(repo, *_PLAIN, "show", "-s", "--format=%B", commit).strip())
    if len(_git(repo, *_PLAIN, "show", "-s", "--format=%P", commit).split()) > 2:
        # git cannot show what a merge of three or more branches adds itself, so only this very commit is covered.
        digest.update(b"\0octopus\0" + commit.encode())
        return digest.hexdigest()
    patch = _git(repo, *_PLAIN, "show", "--format=", "--patch", "--root", "--no-renames", "--no-textconv",
                 "--no-ext-diff", "--no-color", "--full-index", "--submodule=short", "--diff-merges=remerge", commit)
    in_hunk, path, blob = False, b"", b""
    for line in patch.split(b"\n"):
        if line.startswith(b"diff --git "):
            path, in_hunk = line, False
        elif line.startswith(b"@@"):
            in_hunk = True
        elif in_hunk:
            if line.startswith(b"+"):
                digest.update(b"\0" + path + b"\0" + line)
        elif line.startswith(b"new file mode "):
            digest.update(b"\0new\0" + path)
        elif line.startswith(b"index "):
            blob = line.split()[1].split(b"..")[-1]
        elif line.startswith(b"Binary files ") and not line.endswith(b" and /dev/null differ"):
            digest.update(b"\0binary\0" + path + b"\0" + blob)
    return digest.hexdigest()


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
             "keys": [_key(repo, c) for c in commits]})
    return f"ship: privacy read recorded: {len(commits)} commits up to {head[:12]}, read by {by}"


def _all_read(repo: Path) -> set[str]:
    """HEAD's commits to publish when every one has a recorded read, else none."""
    try:
        commits = _new_commits(repo, "HEAD")
        read = _read_keys(_origin(repo))
        return set(commits) if all(_key(repo, c) in read for c in commits) else set()
    except (RuntimeError, OSError):
        return set()


def keeping_reads(repo: Path, rebase: Callable[[], str | None], say: Callable[[str], None]) -> str | None:
    """Run ship's rebase; when it replayed only commits that were read before it, record the result as read."""
    seen = _all_read(repo)
    before = _git(repo, "rev-parse", "HEAD").decode().strip()
    why = rebase()
    # After the rebase's fetch, what the old head has beyond the default branch is what was replayed: a commit the
    # default branch has since lost shows up here, was in nobody's read, and so nothing is carried over.
    if seen and _git(repo, "rev-parse", "HEAD").decode().strip() != before and set(_new_commits(repo, before)) <= seen:
        say(_record_read(repo, "HEAD", "ship, after rebasing commits that were all read"))
    return why


def _on_github(url: str) -> bool:
    """False when url names a host other than github.com; a local path names none."""
    if url.startswith("file://") or re.match(r"^[A-Za-z]:[/\\]", url):
        return True
    web = re.match(r"(?:https?|git)://(?:[^/@]*@)?([^/:]+)", url)
    if web:
        return web.group(1) == "github.com"
    shell = re.match(r"ssh://(?:[^/@]*@)?([^/:]+)|(?:[^/@]*@)?([^/:]+):", url)
    if not shell:
        return "://" not in url
    # An SSH alias is github.com only if ssh itself says it connects there.
    resolved = subprocess.run(["ssh", "-G", shell.group(1) or shell.group(2)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL).stdout.splitlines()
    return bool({"hostname github.com", "hostname ssh.github.com"} & set(resolved))


def _owner_from_remote(url: str) -> str | None:
    """Extract the GitHub owner from an SSH or HTTPS remote URL, or None for local paths."""
    u = url.strip().rstrip("/").removesuffix(".git")
    m = re.match(r"^(?:https?|git|ssh)://[^/]+/([^/]+)/[^/]+$", u)
    if m:
        return m.group(1)
    m = re.match(r"^[^/@\s]+@[^:\s]+:([^/]+)/[^/]+$", u)
    return m.group(1) if m else None


DEFAULT_GRAPH_CONFIG = Path.home() / "code2" / "aes-config" / "graph-config.yaml"


def _github_accounts() -> dict[str, str]:
    """Read `github_accounts:` from graph-config.yaml beside PROJECT_GRAPH (or DEFAULT_GRAPH_CONFIG)."""
    env = os.environ.get("PROJECT_GRAPH")
    path = Path(env).parent / "graph-config.yaml" if env else DEFAULT_GRAPH_CONFIG
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    block = re.search(r"^github_accounts:[^\n]*\n((?:[ \t]+[^\n]*\n?)*)", text, re.M)
    return dict(re.findall(r"^[ \t]+([^\s:#]+):[ \t]*([^\s#]+)", block.group(1), re.M)) if block else {}


def gh_for_repo(repo: Path, slug: str | None = None) -> str:
    """Select the gh executable for `repo` by its origin owner.


    """
    if named := os.environ.get("SHIP_GH"):
        return named
    if os.environ.get("GH_CONFIG_DIR"):
        return "gh"
    owner: str | None = None
    if slug and "/" in slug and not slug.startswith("/"):
        owner = slug.split("/", 1)[0]
    else:
        proc = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode == 0:
            owner = _owner_from_remote(proc.stdout)
    if not owner:
        return "gh"
    accounts = _github_accounts()
    wrapper = accounts.get(owner) or next((v for k, v in accounts.items() if k.lower() == owner.lower()), None)
    if wrapper and shutil.which(wrapper):
        return wrapper
    low = owner.lower()
    for cand in dict.fromkeys((f"gh-{low}", f"gh-{re.sub(r'[^a-z0-9]', '', low)}")):
        if cand != "gh-" and shutil.which(cand):
            return cand
    return "gh"


def _visibility(repo: Path) -> str:
    """The most open visibility among the repositories a push to origin writes to, or "UNREADABLE"."""
    seen = "UNREADABLE"
    for url in _git(repo, "remote", "get-url", "--push", "--all", "origin").decode().split():
        if not _on_github(url):
            return "UNREADABLE"
        # By name, not by remote: a bare `gh repo view` may pick `upstream`, and cannot read an SSH host alias.
        name = "/".join(re.split(r"[/\\:]", url.rstrip("/\\").removesuffix(".git"))[-2:])
        gh = gh_for_repo(repo, name)
        gh_exe = shutil.which(gh) or gh
        done = subprocess.run([gh_exe, "repo", "view", name, "--json", "visibility"], cwd=repo, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        try:
            seen = json.loads(done.stdout)["visibility"].upper() if done.returncode == 0 else "UNREADABLE"
        except (ValueError, KeyError, TypeError, AttributeError):
            return "UNREADABLE"
        if seen not in _OPEN_TO_FEW:
            break
    return seen


_MSG_SECRET_RE = re.compile(rb"(?:sk-[A-Za-z0-9_-]{12,}|gh[po]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})")


def _has_no_additions(repo: Path, commit: str) -> bool:
    """True when commit is a non-octopus pure deletion adding zero content, binary, or new files."""
    if len(_git(repo, *_PLAIN, "show", "-s", "--format=%P", commit).split()) > 2:
        return False
    msg = _git(repo, *_PLAIN, "show", "-s", "--format=%B", commit)
    if _MSG_SECRET_RE.search(msg):
        return False
    patch = _git(repo, *_PLAIN, "show", "--format=", "--patch", "--root", "--no-renames", "--no-textconv",
                 "--no-ext-diff", "--no-color", "--full-index", "--submodule=short", "--diff-merges=remerge", commit)
    in_hunk = False
    for line in patch.split(b"\n"):
        if line.startswith(b"diff --git "):
            in_hunk = False
        elif line.startswith(b"@@"):
            in_hunk = True
        elif in_hunk and line.startswith(b"+"):
            return False
        elif not in_hunk and line.startswith(b"new file mode "):
            return False
        elif not in_hunk and line.startswith(b"Binary files ") and not line.endswith(b" and /dev/null differ"):
            return False
    return True


def _read_status_line(total: int, skipped: int) -> str:
    if skipped and skipped == total:
        return f"ship: privacy read: skipped for {skipped} pure-deletion commits"
    if skipped:
        return f"ship: privacy read: recorded for {total - skipped} commits, skipped {skipped} pure-deletion commits"
    return f"ship: privacy read: recorded for all {total} commits"


def refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None:
    """Return why pushing head would publish unread commits, or None; `say` prints and logs one line."""
    unread: list[str] = []
    origin = str(repo)
    try:
        origin = _origin(repo)
        commits = _new_commits(repo, head)
        read = _read_keys(origin)
        pure_del = {c for c in commits if _key(repo, c) not in read and _has_no_additions(repo, c)}
        unread = [c for c in commits if _key(repo, c) not in read and c not in pure_del]
        if not unread:
            say(_read_status_line(len(commits), len(pure_del)))
            return None
        seen = _visibility(repo)
        if seen in _OPEN_TO_FEW:
            say(f"ship: privacy read: not needed, the repository is {seen.lower()}")
            return None
        listed = "\n".join("  " + _git(repo, "show", "-s", "--format=%h %s", "--abbrev=12", c).decode().strip()
                           for c in unread)
        why = (f"privacy read: the repository's visibility is {seen.lower()} and {len(unread)} commits have no recorded "
               f"privacy check:\n{listed}\nRun the publish-checker subagent (skill public-publish) on them, then, only "
               f"if it says publish:\n  ship --record-privacy-check {head} --by publish-checker\n"
               "Where no check can run: --privacy-override \"<reason>\" (recorded)")
    except (RuntimeError, OSError) as exc:
        why = f"privacy read: cannot tell what would be published ({exc})"
    if override is None or not override.strip():
        return why
    try:
        _append({"kind": "override", "origin": origin, "head": head, "reason": override, "unread": unread})
    except OSError as exc:
        return f"{why}\nThe override could not be recorded: {exc}"
    say(f"ship: privacy read: OVERRIDDEN ({len(unread)} unread commits listed): {override}")
    return None
