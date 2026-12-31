"""Pure IO, git, gh, state-file, and environment helpers for `ship` (no domain behavior imports)."""

from __future__ import annotations

import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

from lockstep.contracts import TimedCheck, outside_fences
from lockstep.plumbing.git_io import default_branch, git_or_empty as _git_read

PLANS_DIR = "docs/plans/"
SMALL_PLAN = re.compile(r"^Plan size:[ \t]*small[ \t]*$", re.M)
SMALL_PLAN_PARTS = ("Goal", "How Brian judges it", "Cost and time", "Scoring fixed beforehand", "What already exists")
SMALL_PLAN_LINES = 150
SMALL_PLAN_READ = re.compile(r"^Independent read:.*$", re.M)
SMALL_PLAN_PASS = re.compile(r"Independent read:[ \t]*(\d{4}-\d{2}-\d{2}),[ \t]*pass\b")
SMALL_PLAN_READ_FORM = "Independent read: <YYYY-MM-DD>, pass (<who read it, and what was fixed>)"

DEFAULT_CHECK = "make check"
ENVIRONMENTS = [
    (("uv.lock", "pyproject.toml"), ".venv", ["uv", "sync", "--all-extras"], True),
    (("package-lock.json",), "node_modules", ["npm", "ci"], False),
]

METHODS = {"MERGE": "merge", "REBASE": "rebase", "SQUASH": "squash"}
ENABLED_BY = {"merge": "mergeCommitAllowed", "rebase": "rebaseMergeAllowed", "squash": "squashMergeAllowed"}
FALLBACK_ORDER = ("rebase", "squash", "merge")
SETTINGS_FIELDS = "defaultBranchRef,viewerDefaultMergeMethod," + ",".join(ENABLED_BY.values())


class _Unavailable(str):
    """A planning-gate refusal that is not a plan verdict (no validator to run); `warn` still refuses it."""


def workspace_root(*, home: Path | None = None, platform: str | None = None, win_code: Path = Path("C:/code")) -> Path:
    """Brian-style workspace folder: ~/code2 when present, else C:/code on native Windows if present, else ~/code2."""
    code2 = (home or Path.home()) / "code2"
    if code2.is_dir():
        return code2
    if (platform or sys.platform) == "win32" and win_code.is_dir():
        return win_code
    return code2


def default_graph_config() -> Path:
    """graph-config.yaml beside `$PROJECT_GRAPH`, else `<workspace_root()>/aes-config/graph-config.yaml`."""
    graph = os.environ.get("PROJECT_GRAPH")
    return (Path(graph).parent if graph else workspace_root() / "aes-config") / "graph-config.yaml"


def default_log_dir(name: str) -> Path:
    """`~/code2/.<name>-logs` when `~/code2` exists, else `${XDG_STATE_HOME:-~/.local/state}/<name>/logs`."""
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / f".{name}-logs"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / name / "logs"


def state_dir() -> Path:
    """Return ship's state folder: `$SHIP_STATE_DIR`, else `~/.local/state/ship`."""
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship"))


def _passed_record() -> Path:
    return state_dir() / "passed.jsonl"


def already_passed(tree: str, check: str, repo: Path | None = None) -> dict | None:
    """Return the newest record of `tree` passing `check` (scoped to `repo` when given), or None."""
    found = None
    try:
        lines = _passed_record().read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    repo_str = str(repo) if repo is not None else None
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if (isinstance(entry, dict) and entry.get("tree") == tree and entry.get("check") == check
                and (repo_str is None or entry.get("repo") == repo_str)):
            found = entry
    return found


def record_pass(repo: Path, tree: str, check: str, head: str, *, elapsed: float | None = None) -> None:
    """Append that `tree` passed `check` to `passed.jsonl`."""
    record = _passed_record()
    record.parent.mkdir(parents=True, exist_ok=True)
    entry: dict[str, object] = {
        "tree": tree, "check": check, "repo": str(repo), "head": head,
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    if elapsed is not None:
        entry["elapsed"] = round(elapsed, 3)
    with record.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def _windows_git_bash_env(env: dict[str, str], *, platform: str = sys.platform) -> dict[str, str]:
    """On Windows, prepend Git Bash's bin dir so `bash` avoids the retired WSL System32\\bash.exe stub."""
    if platform != "win32":
        return env
    git_exe = shutil.which("git")
    cands = [Path(r"C:\Program Files\Git\bin")] + ([Path(git_exe).resolve().parent.parent / "bin"] if git_exe else [])
    git_bin = next((c for c in cands if (c / "bash.exe").is_file()), None)
    if git_bin is None:
        return env
    cur = next((v for k, v in env.items() if k.lower() == "path"), "")
    if cur.split(";")[0].rstrip("\\").lower() == str(git_bin).rstrip("\\").lower():
        return env
    clean = {k: v for k, v in env.items() if k.lower() != "path"}
    return {**clean, "PATH": f"{git_bin};{cur}" if cur else str(git_bin)}


def run_timed(cmd: list[str] | str, cwd: Path, env: dict[str, str]) -> TimedCheck:
    """Run `cmd` with stderr merged into stdout, stamping each output line with elapsed seconds."""
    started = time.monotonic()
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=_windows_git_bash_env({**env, "PYTHONUNBUFFERED": "1"}), text=True, encoding="utf-8", errors="replace", bufsize=1,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    assert proc.stdout is not None
    stamps = [(time.monotonic() - started, line.rstrip("\n")) for line in proc.stdout]
    code = proc.wait()
    output = "".join(f"{line}\n" for _, line in stamps)
    return TimedCheck(subprocess.CompletedProcess(cmd, code, output, ""), time.monotonic() - started, stamps)


def timed_step(run: Any, name: str, cmd: list[str] | str, env: dict[str, str] | None) -> subprocess.CompletedProcess[str]:
    """Stream and stamp one check step, recording `run.last_timed`."""
    run.last_timed = timed = run_timed(cmd, run.repo, {**os.environ, "NO_COLOR": "1", **(env or {})})
    run.say(f"ship: {name}: exit status {timed.result.returncode} ({timed.elapsed:.1f} s)")
    run.write(timed.result.stdout)
    return timed.result


class Run:
    """One ship run: prints each step and appends it, with output, to the day's log."""

    def __init__(self, repo: Path, log_dir: Path | None = None):
        self.repo = repo
        self.rebased_from: str | None = None
        self.fetch_ok: bool = False
        self.default_tip: str | None = None
        log_dir = log_dir or Path(os.environ.get("SHIP_LOG_DIR") or default_log_dir("ship"))
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log = log_dir / f"{datetime.date.today().isoformat()}.log"
        self.write(f"\n=== ship {repo} at {datetime.datetime.now().isoformat(timespec='seconds')}")

    def write(self, text: str) -> None:
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(text.rstrip("\n") + "\n")

    def say(self, line: str) -> None:
        print(line)
        self.write(line)

    def step(
        self, name: str, cmd: list[str] | str, *, shell: bool = False,
        env: dict[str, str] | None = None, timed: bool = False, cwd: Path | None = None,
    ) -> subprocess.CompletedProcess:
        started = time.monotonic()
        if sys.platform == "win32" and isinstance(cmd, list) and cmd and not shell:
            resolved = shutil.which(cmd[0])
            if resolved:
                cmd = [resolved, *cmd[1:]]
        if timed:
            return timed_step(self, name, cmd, env)
        result = subprocess.run(
            cmd, cwd=cwd or self.repo, shell=shell, capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**os.environ, "NO_COLOR": "1", **(env or {})},
        )
        self.say(f"ship: {name}: exit status {result.returncode} ({time.monotonic() - started:.1f} s)")
        self.write(result.stdout + result.stderr)
        return result

    def fail(self, message: str) -> int:
        self.say(f"ship: stopped: {message}; exit status 1 (log {self.log})")
        return 1


def git(repo: Path, *args: str) -> str:
    """Return git's stripped stdout, raising on failure."""
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout.strip()


def merge_base(repo: Path) -> str:
    """Commit where this branch left the default branch, or `""` when unavailable."""
    return _git_read(repo, "merge-base", "HEAD", default_branch(repo))


def passing_read(text: str) -> bool:
    """Whether the last `Independent read:` line records a valid-date pass."""
    reads = SMALL_PLAN_READ.findall(text)
    found = SMALL_PLAN_PASS.match(reads[-1]) if reads else None
    if not found:
        return False
    try:
        datetime.date.fromisoformat(found.group(1))
    except ValueError:
        return False
    return True


def one_page_plan_gaps(text: str) -> list[str] | None:
    """Return missing parts of a small one-page plan (`[]` when complete), or None if not marked small."""
    own = outside_fences(text)
    if not SMALL_PLAN.search(own):
        return None
    gaps = [f"the heading `## {part}`" for part in SMALL_PLAN_PARTS
            if not re.search(rf"^## {re.escape(part)}[ \t]*$", own, re.M)]
    lines = len(text.splitlines())
    if lines > SMALL_PLAN_LINES:
        gaps.append(f"a length of at most {SMALL_PLAN_LINES} lines (it has {lines})")
    if not passing_read(own):
        gaps.append(f"the line `{SMALL_PLAN_READ_FORM}` recording an independent read that passed")
    return gaps


def committed_plan_pages(repo: Path) -> list[str]:
    """Every tracked `.md` file under `docs/plans/`."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", PLANS_DIR], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return sorted(path for path in listed.stdout.split("\0") if path.endswith(".md")) if listed.returncode == 0 else []


def one_page_plans(repo: Path, paths: list[str] | None = None) -> dict[str, list[str]]:
    """Return `{page: gaps}` for one-page plans among `paths`."""
    if paths is None:
        paths = committed_plan_pages(repo)
    found = {}
    for path in paths:
        try:
            gaps = one_page_plan_gaps((repo / path).read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            continue
        if gaps is not None:
            found[path] = gaps
    return found


def incomplete_pages(pages: dict[str, list[str]]) -> str:
    """Name each incomplete one-page plan and what it lacks."""
    return "; ".join(f"{page} lacks {', '.join(gaps)}" for page, gaps in pages.items() if gaps)


def is_makefile_check(check: str) -> bool:
    """True when `check` is a `make` command."""
    try:
        words = shlex.split(check)
    except ValueError:
        return False
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
        words = words[1:]
    return bool(words) and words[0] == "make"


def prepare_environment(run: Any, repo: Path, check: str = DEFAULT_CHECK) -> str | None:
    """Prepare `.venv` (for Makefile checks) and missing `node_modules`; return error or None."""
    for markers, made, cmd, makefile_only in ENVIRONMENTS:
        if not any((repo / m).is_file() for m in markers):
            continue
        existed = (repo / made).exists()
        if not makefile_only and existed:
            continue
        if makefile_only and not is_makefile_check(check):
            if not existed:
                run.say(f"ship: environment `{' '.join(cmd)}` skipped: the check `{check}` is not a Makefile check")
            continue
        result = run.step(f"environment `{' '.join(cmd)}`", cmd)
        if result.returncode != 0:
            print("\n".join((result.stdout + result.stderr).rstrip().splitlines()[-15:]))
            leftover = repo / made
            if not existed and leftover.is_dir() and not leftover.is_symlink():
                shutil.rmtree(leftover)
                run.write(f"ship: removed the {made} that the failed `{' '.join(cmd)}` left behind")
            return f"`{' '.join(cmd)}` exited {result.returncode}"
    return None


def read_json(result: subprocess.CompletedProcess) -> Any:
    """Return parsed JSON stdout from a gh step, or None on error."""
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def requires_linear_history(run: Run, branch: str, gh: str = "gh") -> bool:
    """Whether `branch` protection or rulesets require linear history."""
    protection = read_json(run.step(
        f"read protection of {branch} (exit 1 with a 404 means none)",
        [gh, "api", f"repos/{{owner}}/{{repo}}/branches/{branch}/protection"],
    ))
    if isinstance(protection, dict) and (protection.get("required_linear_history") or {}).get("enabled"):
        return True
    rules = read_json(run.step(
        f"read rulesets of {branch}",
        [gh, "api", f"repos/{{owner}}/{{repo}}/rules/branches/{branch}"],
    ))
    return isinstance(rules, list) and any(isinstance(r, dict) and r.get("type") == "required_linear_history" for r in rules)


def choose_method(run: Run, requested: str | None, gh: str = "gh") -> str | None:
    """Choose an allowed GitHub merge method before running the check."""
    info = read_json(run.step("read merge settings", [gh, "repo", "view", "--json", SETTINGS_FIELDS]))
    if not isinstance(info, dict):
        method = requested or "merge"
        run.say(f"ship: merge settings unreadable; using {method} unchecked")
        return method
    allowed = [m for m in FALLBACK_ORDER if info.get(ENABLED_BY[m], True)]
    branch = (info.get("defaultBranchRef") or {}).get("name")
    why = "the repository's settings disable it"
    if branch and "merge" in allowed and requires_linear_history(run, branch, gh=gh):
        allowed.remove("merge")
        why = f"{branch} requires linear history"
    if not allowed:
        return None
    default = METHODS.get(info.get("viewerDefaultMergeMethod") or "")
    wanted = requested or default
    if wanted in allowed:
        return wanted
    chosen = allowed[0]
    if wanted is None:
        return chosen
    run.say(f"ship: merge method: {wanted or 'the default'} is not allowed ({why}); using {chosen}")
    return chosen


def _delete_remote_branch(run: Run, branch: str, *, gh: str = "gh") -> None:
    """Best-effort delete of the merged remote branch via GitHub API (safe inside linked git worktrees)."""
    deleted = run.step(f"delete remote branch {branch}", [gh, "api", f"repos/{{owner}}/{{repo}}/git/refs/heads/{quote(branch, safe='/')}", "--method", "DELETE"])
    if deleted.returncode != 0 and "Reference does not exist" not in ((deleted.stdout or "") + (deleted.stderr or "")):
        run.say(f"ship: warning: could not delete remote branch `{branch}` ({(deleted.stderr or '').strip()[:200]})")


def push_and_merge(
    run: Run, branch: str, head: str, method: str, *, gh: str = "gh",
    push_env_fn: Callable[[], dict[str, str]],
    merge_pr_fn: Callable[[Run, str, str, str, str], subprocess.CompletedProcess[str]],
    post: Callable[[str], None] | None = None,
) -> int:
    """Push `head`, open PR if needed, post status, merge pinned to `head`, verify MERGED, and delete remote branch."""
    if run.step("push", ["git", "push", "-u", "origin", branch], env=push_env_fn()).returncode != 0: return run.fail("push failed")
    view = run.step("find open pull request", [gh, "pr", "list", "--head", branch, "--state", "open", "--json", "number", "-q", ".[0].number"])
    number = view.stdout.strip() if view.returncode == 0 else ""
    if not number:
        created = run.step("open pull request", [gh, "pr", "create", "--fill", "--head", branch])
        if created.returncode != 0: return run.fail("could not open the pull request")
        number = created.stdout.strip().rsplit("/", 1)[-1]
    if post: post(head)
    if merge_pr_fn(run, number, method, head, gh).returncode != 0: return run.fail(f"gh pr merge #{number} failed")
    state = run.step(f"read back #{number}", [gh, "pr", "view", number, "--json", "state,mergeCommit"])
    data = json.loads(state.stdout or "{}") if state.returncode == 0 else {}
    if data.get("state") != "MERGED": return run.fail(f"#{number} reads back as {data.get('state', 'unknown')}, not MERGED")
    _delete_remote_branch(run, branch, gh=gh)
    run.say(f"ship: merged #{number} as {(data.get('mergeCommit') or {}).get('oid', '?')}; exit status 0")
    return 0
