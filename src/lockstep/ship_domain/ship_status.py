"""The `ship` commit status on the checked head, and `ship-ruleset`, which makes a repository's default branch require it.

After its check passes on the exact commit, `ship` posts a GitHub commit status (context `ship`, state success,
description naming the check and tree hash) on that commit, after the push and before the merge. A refused post is
logged and does not stop the merge. `ship-ruleset --repo OWNER/NAME [--dry-run] [--remove]` creates or updates one
repository ruleset named `ship` on the default branch requiring that status (aes-direction.md open question 1;
Brian, 2026-12-10).

Status: Active in ship; requires `gh` CLI auth to post commit statuses, read/update branch rulesets, and enable `delete_branch_on_merge`.

Implements: ship-status/a-command-sets-the-ship-ruleset-on-a-repository
Implements: ship-status/ship-posts-a-commit-status-on-the-checked-commit
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from typing import Any

from lockstep.plumbing.checks_config import SIDE_FILE, ConfigError

CONTEXT = "ship"


def parse_post_status(data: Any) -> bool:
    """`ship.post_status` from parsed lockstep.yaml, default true; raises ConfigError when it is not true or false."""
    ship = data.get("ship") if isinstance(data, dict) else None
    value = (ship if isinstance(ship, dict) else {}).get("post_status", True)
    if not isinstance(value, bool):
        raise ConfigError(f"{SIDE_FILE}: ship.post_status must be true or false, not {value!r}")
    return value


def post_status(run: Any, head: str, check: str, gh: str = "gh") -> None:
    """Post the `ship` success status on `head`; a refused post is logged and the run goes on."""
    tree = subprocess.run(["git", "-C", str(run.repo), "rev-parse", f"{head}^{{tree}}"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    description = f"{check} passed on tree {tree[:12]}"
    if len(description) > 140:  # GitHub's limit for a status description
        description = description[:137] + "..."
    posted = run.step("post the ship commit status", [gh, "api", f"repos/{{owner}}/{{repo}}/statuses/{head}", "--method", "POST",
                                                       "-f", "state=success", "-f", f"context={CONTEXT}", "-f", f"description={description}"])
    if posted.returncode != 0:
        run.say(f"ship: warning: could not post the `{CONTEXT}` commit status on {head[:12]} ({(posted.stderr or '').strip()[:200]}); "
                "merging anyway (a ruleset requiring it would refuse the merge)")


def ruleset_body() -> dict[str, Any]:
    """The `ship` ruleset: the default branch requires the `ship` commit status, with no bypass."""
    return {"name": CONTEXT, "target": "branch", "enforcement": "active", "bypass_actors": [],
            "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
            "rules": [{"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": False, "required_status_checks": [{"context": CONTEXT}]}}]}


def _gh(args: list[str], body: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([shutil.which("gh") or "gh", *args], input=body, capture_output=True, text=True, encoding="utf-8", errors="replace")


def ruleset_main(argv: list[str] | None = None) -> int:
    """`ship-ruleset`: create or update (or `--remove`) the `ship` ruleset on one repository; exit 0 when done."""
    parser = argparse.ArgumentParser(prog="ship-ruleset", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--repo", required=True, help="OWNER/NAME on GitHub")
    parser.add_argument("--dry-run", action="store_true", help="print what would be sent; send nothing")
    parser.add_argument("--remove", action="store_true", help="delete the `ship` ruleset (the way back)")
    args = parser.parse_args(argv)
    repo = f"repos/{args.repo}"
    seen = _gh(["api", repo])
    if seen.returncode != 0:
        print(f"ship-ruleset: cannot read {args.repo}: {seen.stderr.strip()}")
        return 1
    repo_info = json.loads(seen.stdout or "{}")
    repo_info = repo_info if isinstance(repo_info, dict) else {}
    print(f"ship-ruleset: {args.repo} is {repo_info.get('visibility', 'unknown')} (rulesets on a private personal repository need a paid plan)")
    if not args.remove and repo_info.get("delete_branch_on_merge") is not True:
        p_call, p_body = ["api", repo, "--method", "PATCH", "--input", "-"], json.dumps({"delete_branch_on_merge": True})
        print(f"ship-ruleset: {'would send' if args.dry_run else 'sending'} gh {' '.join(p_call)}\n{p_body}")
        if not args.dry_run and (patched := _gh(p_call, p_body)).returncode != 0:
            print(f"ship-ruleset: cannot enable delete_branch_on_merge on {args.repo}: {patched.stderr.strip()}")
            return 1
    listed = _gh(["api", f"{repo}/rulesets"])
    if listed.returncode != 0:
        print(f"ship-ruleset: cannot list rulesets of {args.repo}: {listed.stderr.strip()}")
        return 1
    found = next((r["id"] for r in json.loads(listed.stdout or "[]") if isinstance(r, dict) and r.get("name") == CONTEXT), None)
    if args.remove:
        if found is None:
            print(f"ship-ruleset: {args.repo} has no `{CONTEXT}` ruleset; nothing to remove")
            return 0
        call, body = ["api", f"{repo}/rulesets/{found}", "--method", "DELETE"], None
    else:
        path, method = (f"{repo}/rulesets", "POST") if found is None else (f"{repo}/rulesets/{found}", "PUT")
        call, body = ["api", path, "--method", method, "--input", "-"], json.dumps(ruleset_body(), indent=2)
    print(f"ship-ruleset: {'would send' if args.dry_run else 'sending'} gh {' '.join(call)}" + (f"\n{body}" if body else ""))
    if args.dry_run:
        return 0
    sent = _gh(call, body)
    print(sent.stdout.strip() or sent.stderr.strip())
    print(f"ship-ruleset: exit status {sent.returncode}")
    return 0 if sent.returncode == 0 else 1
