"""Hand rescued work to an agent: one comment on the open `Review rescued worktrees` issue.

Status: Active; posts cleanup rescue and skip summaries to the configured GitHub issue.

Implements: worktree-review/hand-rescued-work-to-an-agent-for-review
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable

from aes_addons.worktree_cleanup.worktree_rescue import Rescue
from aes_addons.worktree_cleanup.worktree_settings import gh_for

TITLE = "Review rescued worktrees"
LABEL = "owner:agent"
ASK = ("Please review each rescued branch below. Finish work of real value as a normal pull request, or put it to "
       "the person in plain words; otherwise leave the branch. A refused rescue is still in its worktree.")


def comment_body(rescues: list[Rescue], not_private: list[str]) -> str:
    """The issue comment: each rescued branch, each refusal and each dirty lane kept because origin is public."""
    parts = [ASK]
    for r in rescues:
        if r.status == "refused":
            parts.append(f"### Refused: `{r.lane}`\n\n{r.reason}")
            continue
        subjects = "\n".join(f"  - {s}" for s in r.subjects[:20]) or "  - (none)"
        files = "\n".join(f"  - `{f}`" for f in r.files[:50]) or "  - (none)"
        kept = f"\n- {r.reason}" if r.status == "rescued-kept" else ""
        parts.append(f"### `{r.repo.name}`: `{r.branch}`\n\n- commit `{r.commit}`{kept}\n- restore: `{r.restore}`\n"
                     f"- commits not on the default branch:\n{subjects}\n- files changed:\n{files}")
    if not_private:
        parts.append("### Kept, not rescued (origin is not a private repository of the owner)\n\n"
                     + "\n".join(f"- `{p}`" for p in not_private))
    return "\n\n".join(parts) + "\n"


def _gh(repo: str, *args: str, body: str | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([gh_for(repo), *args, "-R", repo], input=body, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def post_review(repo: str, rescues: list[Rescue], not_private: list[str], log: Callable[[str], None]) -> bool:
    """Comment on the open review issue in repo, or create it; False (logged) when GitHub refuses."""
    body = comment_body(rescues, not_private)
    found = _gh(repo, "issue", "list", "--state", "open", "--label", LABEL, "--search", f'in:title "{TITLE}"',
                "--json", "number,title")
    if found.returncode != 0:
        log(f"review issue: listing issues in {repo} failed: {found.stderr.strip()[:200]}")
        return False
    try:
        number = next((i["number"] for i in json.loads(found.stdout or "[]") if i.get("title") == TITLE), None)
    except ValueError:
        log(f"review issue: unreadable issue list from {repo}")
        return False
    if number is None:
        done = _gh(repo, "issue", "create", "--title", TITLE, "--label", LABEL, "--body-file", "-", body=body)
    else:
        done = _gh(repo, "issue", "comment", str(number), "--body-file", "-", body=body)
    if done.returncode != 0:
        log(f"review issue: {'creating' if number is None else f'commenting on #{number}'} in {repo} failed: {done.stderr.strip()[:200]}")
        return False
    log(f"review issue: {'created' if number is None else f'commented on #{number}'} in {repo}: {done.stdout.strip()[:200]}")
    return True

