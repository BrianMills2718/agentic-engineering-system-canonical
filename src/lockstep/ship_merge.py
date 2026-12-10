"""Ship's merge step: choose a merge method the repository allows, route `gh` by owner, and push, open, merge and
read back the pull request pinned to the checked head.

Implements: ship/merge-with-a-method-the-repository-allows
Implements: ship/route-gh-by-repository-owner

Requirement text (generated):
    ship/merge-with-a-method-the-repository-allows: Before the check, `scripts/ship.py` SHALL read
        which merge methods the repository allows (`gh repo view --json
        mergeCommitAllowed,rebaseMergeAllowed,squashMergeAllowed,viewerDefaultMergeMethod,defaultBranchRef`)
        and whether its default branch requires linear history (branch protection
        `required_linear_history` or an active ruleset rule of type `required_linear_history`);
        linear history rules out `merge`. It SHALL merge with `--method` when that method is
        allowed, else with the repository's default method when allowed, else with the first allowed
        of rebase, squash, merge, and SHALL print and log each replacement of `--method`. When no
        method is allowed it SHALL stop with exit status 1 before the check and push nothing. When
        the settings cannot be read it SHALL use `--method`, else `merge`, and say the settings were
        unreadable (a branch that is not protected, or protection that cannot be read without admin
        rights, is not a refusal).
    ship/route-gh-by-repository-owner: `ship` and its `privacy_gate` visibility probe SHALL select
        the `gh` executable for a repository by its `origin` owner instead of hardcoding plain `gh`:
        use `SHIP_GH` when set, else plain `gh` when `GH_CONFIG_DIR` is explicitly set in the
        environment, else the `github_accounts:` wrapper configured for the `origin` owner in
        `graph-config.yaml` when available on `PATH`, else a matching `gh-<owner>` wrapper on `PATH`
        (case-insensitive, punctuation stripped), else plain `gh`.
"""
import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from lockstep import privacy_gate
from lockstep.ship_fast import merge_pr_with_retry, push_env
from lockstep.ship_run import Run

METHODS = {"MERGE": "merge", "REBASE": "rebase", "SQUASH": "squash"}
# The repository settings that enable each method, and the order tried when the wanted one is not allowed.
ENABLED_BY = {"merge": "mergeCommitAllowed", "rebase": "rebaseMergeAllowed", "squash": "squashMergeAllowed"}
FALLBACK_ORDER = ("rebase", "squash", "merge")
SETTINGS_FIELDS = "defaultBranchRef,viewerDefaultMergeMethod," + ",".join(ENABLED_BY.values())


def read_json(result: subprocess.CompletedProcess):
    """Return the JSON a gh step printed, or None when it failed or did not print JSON."""
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def _gh_for(run: Run, repo: Path) -> str:
    """Resolve the owner-routed gh executable for `repo` and log non-default wrappers."""
    gh = privacy_gate.gh_for_repo(repo)
    if gh != "gh":
        run.say(f"ship: gh wrapper: {gh}")
    return gh


def requires_linear_history(run: Run, branch: str, gh: str = "gh") -> bool:
    """Return whether the branch's protection or an active ruleset requires linear history.

    Unprotected, or protection this login cannot read (404, 403), counts as not required: GitHub enforces
    the rule at merge time, and a rule that cannot be seen is no reason to refuse before the check.
    """
    protection = read_json(run.step(f"read protection of {branch} (exit 1 with a 404 means none)",
                                    [gh, "api", f"repos/{{owner}}/{{repo}}/branches/{branch}/protection"]))
    if isinstance(protection, dict) and (protection.get("required_linear_history") or {}).get("enabled"):
        return True
    rules = read_json(run.step(f"read rulesets of {branch}",
                               [gh, "api", f"repos/{{owner}}/{{repo}}/rules/branches/{branch}"]))
    return isinstance(rules, list) and any(isinstance(r, dict) and r.get("type") == "required_linear_history"
                                           for r in rules)


def choose_method(run: Run, requested: str | None, gh: str = "gh") -> str | None:
    """Return the merge method to use, or None when the repository allows none (the caller stops the run).

    Read before the check, so a repository that cannot take the merge costs no check. Settings that cannot
    be read leave the old behaviour (the requested method, else merge) and say so.
    """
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


def _merge(run: "Run", branch: str, head: str, method: str, gh: str = "gh", post: Callable[[str], None] | None = None) -> int:
    """Push the checked head, open the pull request when there is none, `post` the `ship` status on it, merge it, read it back."""
    if run.step("push", ["git", "push", "-u", "origin", branch], env=push_env()).returncode != 0:
        return run.fail("push failed")
    # Only an open one: `gh pr view <branch>` also returns a merged pull request, and merging that again
    # exits 0 and reads back MERGED while the new commit never lands (code2-workspace #206, 2026-11-07).
    view = run.step("find open pull request", [gh, "pr", "list", "--head", branch, "--state", "open", "--json", "number", "-q", ".[0].number"])
    number = view.stdout.strip() if view.returncode == 0 else ""
    if not number:
        created = run.step("open pull request", [gh, "pr", "create", "--fill", "--head", branch])
        if created.returncode != 0: return run.fail("could not open the pull request")
        number = created.stdout.strip().rsplit("/", 1)[-1]
    if post: post(head)  # after the push: GitHub refuses a status on a commit it does not have
    if merge_pr_with_retry(run, number, method, head, gh=gh).returncode != 0:
        return run.fail(f"gh pr merge #{number} failed")
    state = run.step(f"read back #{number}", [gh, "pr", "view", number, "--json", "state,mergeCommit"])
    data = json.loads(state.stdout or "{}") if state.returncode == 0 else {}
    if data.get("state") != "MERGED":
        return run.fail(f"#{number} reads back as {data.get('state', 'unknown')}, not MERGED")
    run.say(f"ship: merged #{number} as {(data.get('mergeCommit') or {}).get('oid', '?')}; exit status 0")
    return 0
