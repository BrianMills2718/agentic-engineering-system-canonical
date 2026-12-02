#!/usr/bin/env python3
"""Label lessons with Jev into failure-mode families (AES learning loop, slices 1-2).

Design: https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/37dc876cc3dd7f88ece46873f17a0015228af123/proposals/aes-learning-loop/DESIGN.md. The question set is frozen in
question_set_v2.json; changing it means re-running the judged test sets in
datasets/learning-loop/experiments/ before trusting it.

One Jev choice per item: 23 families (each option says what it covers and what
it is not for, per TypeSafe's choice guidance), plus `other` and
`not_a_failure`. Outcome: `fact` (not_a_failure), `other` (a failure no family
fits), else `filed` with every family within `near_top` of the top
probability. `confident` marks confidence >= `confident_at`.

  python3 scripts/learning_loop/label_items.py legacy --out datasets/learning-loop/legacy-learnings-labelled-v2.jsonl
  python3 scripts/learning_loop/label_items.py report --in datasets/learning-loop/legacy-learnings-labelled-v2.jsonl
  python3 scripts/learning_loop/label_items.py issues [--dry-run] [--summary-issue N]

`issues` (slice 2) labels every open issue that has a `kind:*` label and no
`family:*`, `fact` or `other` label yet, records Jev's answer as an issue
comment, and prints the run summary (posted to --summary-issue if given).
GitHub token: GH_TOKEN or GITHUB_TOKEN, else `gh auth token`. Exit status: 0 =
the run completed, possibly with items deferred by --max-items, 1 = some Jev
or GitHub writes failed, 2 = could not finish an issue listing.

Jev is called through Brian's shared llm_client (`call_decisions`), which loads the
OpenRouter key from ~/.secrets/api_keys.env and records every call in its ledger as task
`aes.feedback_labels`, one trace per run (`TRACE_ID`). Resumes: entries already in --out
are skipped. A failed call is written as an error record and counted, never guessed or
retried twice.
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The audit and review skills read agent-skills' copy; label from the same file so the
# two cannot drift (LEARNING_TAXONOMY overrides; docs/failure-modes.md is the fallback).
_SHARED_TAXONOMY = Path.home() / "code2/agent-skills/skills/review/references/failure-modes.md"
TAXONOMY = Path(os.environ.get("LEARNING_TAXONOMY") or
                (_SHARED_TAXONOMY if _SHARED_TAXONOMY.is_file() else ROOT / "docs" / "failure-modes.md"))
MODEL = "typesafe/jev-1.13"
# llm_client tags (strict mode requires all three). One trace per process run; the budget caps the
# whole run: all 2,573 legacy items cost $0.18 on 2026-10-02, a daily run of at most 150 far less.
TASK = "aes.feedback_labels"
TRACE_ID = f"{TASK}/{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{os.getpid()}"
MAX_BUDGET = 1.0
QUESTION_SET = Path(__file__).with_name("question_set_v2.json")
LEGACY_GLOB = "~/code2/learnings-archive/entries/*.json"  # frozen copy (Decision 18)
# Feedback reports are filed here since 2026-10-08 (learned skill); the kind:lesson/friction/problem
# issues in agentic-engineering-system-canonical are the earlier store.
REPO = "BrianMills2718/agent-feedback-log"
GITHUB_API = "https://api.github.com"
KINDS = ("kind:observation", "kind:claim", "kind:action", "kind:lesson", "kind:friction", "kind:problem")
CONCERN = Path(__file__).resolve().parents[1] / "concern_issue.py"  # AES copy (retirement plan, slice 2)
OTHER_THRESHOLD = 2  # failure-modes.md: a new family requires two independent instances


def families() -> dict[str, str]:
    text = TAXONOMY.read_text()
    out = {}
    for m in re.finditer(r"^## ([A-Z]) — (.+?)\s*(\*\*\[register\]\*\*)?\n+> \*(.+?)\*", text, re.M):
        out[m.group(1)] = (m.group(2).strip(), m.group(4).strip())
    if not out:
        sys.exit(f"no families parsed from {TAXONOMY}")
    return out


def question_set() -> dict:
    qs = json.loads(QUESTION_SET.read_text())
    missing = set(families()) - set(qs["letters"].values())
    if missing:
        sys.exit(f"{QUESTION_SET.name} has no option for families {sorted(missing)}")
    return qs


def entry_text(d: dict) -> str:
    return str(d.get("learning") or d.get("finding") or d.get("lesson") or "")


def ask(state: dict, q: dict) -> tuple[dict | None, str | None, float]:
    """One Jev call through llm_client; returns (provider response, error, seconds).

    The response is OpenRouter's own JSON (`answers`, `usage.cost`), so `decide` and the cost
    tallies read it unchanged. Any failure, including an llm_client budget refusal, comes back
    as an error string: the caller records and counts it, and the run exits 1.
    """
    from llm_client import call_decisions  # imported here so `report` and the tests need no llm_client

    t0 = time.perf_counter()
    try:
        result = call_decisions(MODEL, state=state, questions=q, task=TASK, trace_id=TRACE_ID,
                                max_budget=MAX_BUDGET, timeout=60)
        return result.raw_response, None, time.perf_counter() - t0
    except Exception as e:  # recorded per item and counted in the exit status, never swallowed
        return None, f"{type(e).__name__}: {str(e)[:300]}", time.perf_counter() - t0


def decide(ans: dict, qs: dict) -> dict:
    a = ans["kind"]
    probs = {qs["letters"].get(k, k): v for k, v in a["probabilities"].items()}
    choice = qs["letters"].get(a["choice"], a["choice"])
    top = probs[choice]
    near = sorted((k for k, v in probs.items() if v >= top - qs["near_top"] and v > 0.05), key=lambda k: -probs[k])
    if choice == "not_a_failure":
        outcome = "fact"
    elif choice == "other":
        outcome = "other"
    else:
        outcome = "filed"
    return {"outcome": outcome, "choice": choice, "p": round(top, 3),
            "families": [k for k in near if k not in ("other", "not_a_failure")] if outcome == "filed" else [],
            "confidence": a.get("confidence"), "confident": (a.get("confidence") or 0) >= qs["confident_at"],
            "second": sorted(probs, key=lambda k: -probs[k])[1]}


def label_one(f: str, qs: dict) -> dict:
    d = json.load(open(f))
    text = entry_text(d)
    state = {"learning": text[:1800], "recommended_action": str(d.get("recommended_action") or "")[:400]}
    r, err, secs = ask(state, qs["question"])
    rec = {"entry_id": d.get("entry_id") or Path(f).stem, "recorded_at": d.get("recorded_at"), "project": d.get("project"),
           "text": text[:600], "questions": qs["version"], "model": MODEL, "seconds": round(secs, 2)}
    if err:
        rec["error"] = err
    else:
        rec.update(decide(r["answers"], qs))
        rec["cost"] = r.get("usage", {}).get("cost")
    return rec


def cmd_legacy(args) -> int:
    qs = question_set()
    out = Path(args.out)
    done = set()
    if out.exists():
        done = {r["entry_id"] for r in map(json.loads, filter(str.strip, out.open())) if r.get("questions") == qs["version"] and "error" not in r}
    files = sorted(glob.glob(os.path.expanduser(LEGACY_GLOB)))
    if args.limit:
        files = files[: args.limit]
    todo = [f for f in files if Path(f).stem not in done and json.load(open(f)).get("entry_id") not in done]
    counts = collections.Counter(skipped_done=len(files) - len(todo))
    cost = 0.0
    with out.open("a") as fh, ThreadPoolExecutor(max_workers=args.workers) as pool:
        for rec in pool.map(lambda f: label_one(f, qs), todo):
            counts["error" if "error" in rec else rec["outcome"]] += 1
            cost += rec.get("cost") or 0
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
    print(f"labelled: {dict(counts)} cost=${cost:.4f} out={out} questions={qs['version']}")
    return 1 if counts["error"] else 0


def cmd_report(args) -> int:
    qs = question_set()
    rows = [json.loads(l) for l in open(args.inp) if l.strip()]
    rows = [r for r in rows if r.get("questions") == qs["version"]]
    fams = families()
    ok = [r for r in rows if "error" not in r]
    print(f"items ({qs['version']}): {len(rows)}  labelled: {len(ok)}  errors: {len(rows) - len(ok)}  "
          f"cost: ${sum((r.get('cost') or 0) for r in ok):.4f}")
    print("outcomes:", dict(collections.Counter(r["outcome"] for r in ok)))
    filed = [r for r in ok if r["outcome"] == "filed"]
    print(f"filed with one family: {sum(len(r['families']) == 1 for r in filed)}, with several: "
          f"{sum(len(r['families']) > 1 for r in filed)}, confident (>= {qs['confident_at']}): {sum(r['confident'] for r in filed)}")
    first = collections.Counter(r["families"][0] for r in filed)
    anyf = collections.Counter(k for r in filed for k in r["families"])
    print("per family (top label / any label):")
    for k, (t, _) in fams.items():
        print(f"  {k} {first.get(k, 0):5} {anyf.get(k, 0):5}  {t}")
    random.seed(args.seed)
    sample = random.sample(filed, min(10, len(filed)))
    print("\nspot-check sample (10 filed items):")
    for r in sample:
        names = ", ".join(f"{k} ({fams[k][0]})" for k in r["families"])
        print(f"- {r['entry_id']} -> {names} p={r['p']}\n    {r['text'][:220]}")
    others = [r for r in ok if r["outcome"] == "other"]
    print(f"\nother (failures no family fits): {len(others)}")
    for r in random.sample(others, min(5, len(others))):
        print(f"- {r['entry_id']}: {r['text'][:200]}")
    return 0


def github_token() -> str:
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        import subprocess
        tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    if not tok:
        sys.exit("no GitHub token: set GH_TOKEN or log in with gh")
    return tok


def _github_path(url: str) -> str:
    if not url.startswith(f"{GITHUB_API}/"):
        raise ValueError("GitHub API link points outside api.github.com")
    return url.removeprefix(GITHUB_API)


class _GitHubRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Keep Authorization on same-host redirects, such as a renamed repo.
        _github_path(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_GITHUB_OPENER = urllib.request.build_opener(_GitHubRedirectHandler())


def _github_response(method: str, path: str, tok: str, body: dict | None = None):
    req = urllib.request.Request(
        GITHUB_API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"},
    )
    with _GITHUB_OPENER.open(req, timeout=30) as response:
        return json.loads(response.read() or b"null"), response.headers.get_all("Link", [])


def gh(method: str, path: str, tok: str, body: dict | None = None):
    payload, _ = _github_response(method, path, tok, body)
    return payload


def _next_issue_page(links: list[str]) -> str | None:
    # GitHub's REST Link header carries either a page number or an opaque cursor.
    for header in links:
        for link in re.split(r",\s*(?=<)", header):
            match = re.fullmatch(r'<([^>]+)>\s*;\s*rel="([^"]+)"', link.strip())
            if match is None:
                raise ValueError("invalid GitHub pagination Link header")
            url, relation = match.groups()
            if relation == "next":
                return _github_path(url)
    return None


def _list_issues(path: str, tok: str) -> Iterator[dict]:
    next_page: str | None = path
    visited = set()
    while next_page is not None:
        if next_page in visited:
            raise ValueError("GitHub pagination repeated a page URL")
        visited.add(next_page)
        batch, links = _github_response("GET", next_page, tok)
        if not isinstance(batch, list):
            raise ValueError("expected a list of GitHub issues")
        yield from batch
        next_page = _next_issue_page(links)


def _is_quota_error(err: str) -> bool:
    """True when an OpenRouter/LLM error indicates exhausted credits or provider quota."""
    low = err.lower()
    return any(tok in low for tok in ("http 402", "insufficient credits", "quotaexhausted", "provider_quota_exhausted"))


def _post_issue_labels(repo: str, num: int, labels: list[str], d: dict, qs: dict, tok: str,
                       counts: collections.Counter, lines: list[str]) -> None:
    """Apply labels and comment on one GitHub issue, updating counts on write failure."""
    try:
        gh("POST", f"/repos/{repo}/issues/{num}/labels", tok, {"labels": labels})
        gh("POST", f"/repos/{repo}/issues/{num}/comments", tok, {"body": (
            f"Learning loop label run ({qs['version']} questions, {MODEL}): **{', '.join(labels)}**\n\n"
            f"choice `{d['choice']}`, p={d['p']}, confidence={d['confidence']}, runner-up `{d['second']}`. "
            "Wrong label? Relabel by hand and add `kind:friction` to a new issue saying why.")})
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        counts["error"] += 1
        lines[-1] += f" — GitHub write failed ({e}); not labelled"
        counts[d["outcome"]] -= 1


def _record_jev_error(num: int, err: str, remaining: int, counts: collections.Counter, lines: list[str]) -> bool:
    """Record a failed Jev call and return True when quota exhaustion should stop the run."""
    counts["error"] += 1
    lines.append(f"- #{num}: Jev failed ({err[:120]}); left unlabelled")
    if _is_quota_error(err):
        counts["deferred_to_next_run"] += remaining
        lines.append(f"- stopped early: quota exhausted; {remaining} remaining item(s) deferred")
        return True
    return False


def cmd_issues(args) -> int:
    qs, tok = question_set(), github_token()
    seen = {}
    try:
        # Finish listing before selecting the oldest items, or spending on labels.
        for i in _list_issues(f"/repos/{args.repo}/issues?state=open&per_page=100", tok):
            if "pull_request" not in i and {label["name"] for label in i["labels"]} & set(KINDS):
                seen[i["number"]] = i
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        print(f"issues: could not list issues in {args.repo}: {e}", file=sys.stderr)
        return 2
    names = lambda i: {l["name"] for l in i["labels"]}
    todo = [i for i in seen.values() if not any(n.startswith("family:") or n in ("fact", "other") for n in names(i))]
    counts = collections.Counter(already_labelled=len(seen) - len(todo))
    lines, cost = [], 0.0
    # GitHub flags accounts past ~500 content writes an hour; each item is a label and a comment.
    deferred = todo[args.max_items:] if args.max_items else []
    counts["deferred_to_next_run"] = len(deferred)
    batch = sorted(todo, key=lambda i: i["number"])[:args.max_items or None]
    for idx, i in enumerate(batch):
        body = i.get("body") or ""
        m = re.search(r"^recommended_action:\s*(.+)$", body, re.M)
        state = {"learning": (i["title"] + "\n\n" + body)[:1800], "recommended_action": (m.group(1) if m else "")[:400]}
        r, err, secs = ask(state, qs["question"])
        if err:
            if _record_jev_error(i["number"], err, len(batch) - idx - 1, counts, lines):
                break
            continue
        d = decide(r["answers"], qs)
        cost += r.get("usage", {}).get("cost") or 0
        labels = [f"family:{k}" for k in d["families"]] if d["outcome"] == "filed" else [d["outcome"]]
        labels += ["confident"] if d["confident"] and d["outcome"] == "filed" else []
        lines.append(f"- #{i['number']} {i['title'][:80]} -> {', '.join(labels)} (p={d['p']}, confidence={d['confidence']})")
        counts[d["outcome"]] += 1
        if args.dry_run:
            continue
        _post_issue_labels(args.repo, i["number"], labels, d, qs, tok, counts, lines)
    summary = (f"learning loop issues run{' (dry run)' if args.dry_run else ''}: {len(seen)} open kind:* issues, "
               f"{dict(counts)}, cost=${cost:.4f}, questions={qs['version']}")
    print(summary)
    print("\n".join(lines))
    if args.other_concern_repo and not args.dry_run:
        try:
            report_others(args.repo, args.other_concern_repo, tok)
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            print(f"issues: could not list unmatched issues in {args.repo}: {e}", file=sys.stderr)
            return 2
    if args.summary_issue and not args.dry_run:
        gh("POST", f"/repos/{args.repo}/issues/{args.summary_issue}/comments", tok, {"body": summary + "\n\n" + "\n".join(lines)})
    return 1 if counts["error"] else 0


def report_others(repo: str, concern_repo: str, tok: str) -> None:
    """Hand open `other` items (failures no family fits) to an agent once two exist."""
    import subprocess
    issues = _list_issues(f"/repos/{repo}/issues?state=open&labels=other&per_page=100", tok)
    others = {i["number"]: i for i in issues if "pull_request" not in i}
    if len(others) < OTHER_THRESHOLD:
        print(f"other: {len(others)} open (below {OTHER_THRESHOLD}); no concern")
        return
    listing = "\n".join(f"- {repo}#{i['number']} {i['title'][:100]}" for i in others.values())
    body = (f"{len(others)} open feedback items are failures that no family in "
            "`skills/review/references/failure-modes.md` fits (label `other`). For each: does it fit an "
            "existing family after all (relabel it), or do two independent items share a shape the list "
            "lacks? Then add the family to failure-modes.md and to the labeller's question set "
            "(agentic-engineering-system-canonical `scripts/learning_loop/question_set_v2.json`), and "
            "label the items `family:<letter>`. This concern closes when no `other` item is open.\n\n" + listing)
    done = subprocess.run([sys.executable, str(CONCERN), "open", "--repo", concern_repo,
                           "--key", "taxonomy:unmatched-failures", "--source", "learning-loop",
                           "--title", f"Failure-mode list: {len(others)} feedback items fit no family",
                           "--body", body, "--occurrence", ",".join(map(str, others)),
                           "--no-run-claim", "labels feedback issues; diagnoses no run"],
                          capture_output=True, text=True)
    print(f"other: {len(others)} open -> {done.stdout.strip() or done.stderr.strip()[-300:]}")
    if done.returncode:
        raise RuntimeError(f"concern_issue.py exited {done.returncode}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("legacy")
    a.add_argument("--out", required=True)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--workers", type=int, default=8)
    b = sub.add_parser("report")
    b.add_argument("--in", dest="inp", required=True)
    b.add_argument("--seed", type=int, default=20261002)
    c = sub.add_parser("issues")
    c.add_argument("--repo", default=REPO)
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--summary-issue", type=int, default=0)
    c.add_argument("--max-items", type=int, default=150, help="label at most this many per run (0 = all)")
    c.add_argument("--other-concern-repo", default="",
                   help="open a concern here when two or more `other` items are open (e.g. BrianMills2718/agent-skills)")
    args = ap.parse_args()
    return {"legacy": cmd_legacy, "report": cmd_report, "issues": cmd_issues}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
