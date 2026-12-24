"""The `ship` commit status on the checked head, and `ship-ruleset`, which makes a repository's default branch require it.

After its check passes on the exact commit, `ship` posts a GitHub commit status (context `ship`, state success,
description naming the check and tree hash) on that commit, after the push and before the merge. A refused post is
logged and does not stop the merge. `ship-ruleset --repo OWNER/NAME [--dry-run] [--remove]` creates or updates one
repository ruleset named `ship` on the default branch requiring that status (aes-direction.md open question 1;
Brian, 2026-12-10).

Status: Active in ship; requires `gh` CLI auth to post commit statuses and read branch rulesets.

Implements: ship-status/a-command-sets-the-ship-ruleset-on-a-repository
Implements: ship-status/ship-posts-a-commit-status-on-the-checked-commit

Requirement text (generated):
    ship-status/a-command-sets-the-ship-ruleset-on-a-repository: `ship-ruleset --repo OWNER/NAME`
        SHALL create, or update when one named `ship` exists, a repository ruleset named `ship` on
        the default branch (`~DEFAULT_BRANCH`) requiring the status check `ship`, active, with no
        bypass actors and no up-to-date requirement. It SHALL be idempotent, `--dry-run` SHALL print
        the repository's visibility and the request it would send without sending it, and `--remove`
        SHALL delete the `ship` ruleset (the recovery path when the rule blocks a needed merge).
    ship-status/ship-posts-a-commit-status-on-the-checked-commit: After the check passed (or was
        skipped because the same tree already passed it) on the exact commit being merged, and after
        that commit is pushed, `ship` SHALL post a GitHub commit status on it with context `ship`,
        state `success`, and a description naming the check and the tree hash, before merging the
        pull request (`gh api repos/{owner}/{repo}/statuses/{sha}`). When posting fails, `ship`
        SHALL log the failure and still merge; GitHub itself refuses the merge when a ruleset
        requires the status. `ship.post_status` in `lockstep.yaml` on the default branch (`true`
        default, or `false`) SHALL switch the post off; any other value SHALL refuse the merge
        naming the setting.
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
    print(f"ship-ruleset: {args.repo} is {json.loads(seen.stdout or '{}').get('visibility', 'unknown')} "
          "(rulesets on a private personal repository need a paid plan)")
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
