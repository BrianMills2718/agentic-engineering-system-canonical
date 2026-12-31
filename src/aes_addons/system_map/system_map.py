"""Find governing facts and affected readers from either end of a change.

Status: Plan review comparisons, local lookup and optional file-purpose check for pre-push and independent verification.

Implements: system-map/one-lookup-shows-current-context-and-change-impact
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from aes_addons.system_map import file_purpose, system_graph
from lockstep.checks_domain.routing_index import _active_open_questions, _goal_summary
from lockstep.checks_domain.status_report import Report, links, report
from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import default_merge_base, git_read
from lockstep.plumbing.hook_io import append_event
from lockstep.plumbing.openspec_io import Plan, add_spec_text, effective_plan, implementers, read_plan, req_markers


@dataclass(frozen=True)
class _Policy:
    mode: str
    trial_id: str = ""
    until: str = ""
    active: bool = False


def _trial(settings: dict) -> _Policy:
    if not isinstance(settings, dict) or set(settings) != {"id", "until"}:
        raise ValueError("addons.system-map.trial requires only id and until (YYYY-MM-DD)")
    name, end = settings["id"], str(settings["until"])
    if not isinstance(name, str) or not name.strip() or len(name.splitlines()) != 1:
        raise ValueError("addons.system-map.trial.id must be a nonempty name")
    try:
        expires = date.fromisoformat(end)
        if expires.isoformat() != end:
            raise ValueError
    except ValueError as exc:
        raise ValueError("addons.system-map.trial.until requires a UTC date (YYYY-MM-DD)") from exc
    return _Policy("warn", name.strip(), end, datetime.now(timezone.utc).date() < expires)


def _policy(root: Path, ref: str | None = None) -> _Policy:
    addons = (load_lockstep_yaml(root, ref=ref) or {}).get("addons", {})
    settings = addons.get("system-map", {}) if isinstance(addons, dict) else None
    if not isinstance(settings, dict) or set(settings) - {"mode", "trial"}:
        raise ValueError("lockstep.yaml addons.system-map accepts only mode and optional trial")
    value = settings.get("mode", "off")
    if value is False:  # unquoted YAML off
        value = "off"
    if value not in ("off", "warn", "block"):
        raise ValueError("set addons.system-map.mode to off, warn or block in lockstep.yaml")
    if "trial" not in settings:
        return _Policy(str(value))
    if value != "warn":
        raise ValueError("addons.system-map.trial requires mode: warn")
    return _trial(settings["trial"])


def mode(root: Path, ref: str | None = None) -> str:
    return _policy(root, ref).mode


def export(result: Report, root: Path) -> dict:
    """Preserve v1 alongside the optional typed map."""
    data = links(result, root)
    if mode(root) != "off":
        data["map"] = system_graph.build(root, result, data["nodes"])
    return data


def snapshot(root: Path, result: Report | None = None) -> dict:
    """Read original sources even if the ignored links cache is stale."""
    coverage = result or report(root, use_results=False)
    return system_graph.build(root, coverage, links(coverage, root)["nodes"])


def _base(root: Path, requested: str | None) -> str:
    if requested and not requested.startswith("-"):
        ref = git_read(root, "rev-parse", "--verify", "--quiet", f"{requested}^{{commit}}")
        if ref:
            return ref.strip()
    raise ValueError("cannot establish a base. Fetch the target branch or pass --base <commit> to lockstep map")


def _record(root: Path, start: float, policy: _Policy, base: str | None, findings: list[dict],
            status: int, error: str = "") -> int:
    outcome = "error" if error else ("block" if status else "warn" if findings else "pass")
    try:
        revision = (git_read(root, "rev-parse", "--verify", "--quiet", "HEAD") or "").strip()
    except (OSError, subprocess.SubprocessError):
        revision = ""  # A Git failure must still leave an error event.
    record: dict = {
        "event": "check_run", "client": "cli", "check": "system-map", "mode": policy.mode,
        "run_id": uuid4().hex, "base": base, "revision": revision or None, "findings": findings,
        "outcome": outcome, "exit_code": 2 if error else int(bool(findings)), "effective_exit": status,
        "elapsed_ms": round(1000 * (time.monotonic() - start)),
    }
    if task := os.environ.get("LOCKSTEP_TASK_ID", "").strip():
        record["task_id"] = task
    if policy.trial_id:
        record.update(trial_id=policy.trial_id, trial_until=policy.until, trial_active=policy.active)
    if error or findings:
        record["detail"] = error or f"{len(findings)} file-purpose finding(s)"
    append_event(root, record, stderr_prefix="lockstep map")
    return status


def _effective(root: Path, commit: str, current: _Policy) -> _Policy:
    """A candidate cannot relax the target branch's active protections."""
    if current.mode == "block":
        return current
    previous = _policy(root, commit)
    return previous if previous.mode == "block" or previous.active else current


def gate(root: Path, base: str | None) -> int:
    """Use one policy for the CLI, pre-push and independent verification."""
    start = time.monotonic()
    policy, commit = _Policy("unknown"), None
    step = "invalid configuration"
    try:
        policy = _policy(root)
        if not base and policy.mode == "warn" and not policy.active:
            print("warning: system-map has no merge base. Fetch the target branch to check additions.")
            return _record(root, start, policy, None, [], 0, "missing comparison base")
        if base or policy.mode != "off":
            step = "unresolved comparison base"
            commit = _base(root, base)
            step = "invalid baseline configuration"
            policy = _effective(root, commit, policy)
        if policy.mode == "off" or commit is None:
            print("system-map: skipped (off)")
            return 0
        step = "could not compare file purposes"
        issues, added = file_purpose.inspect_change(root, commit, snapshot(root))
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as exc:
        print(f"system-map: {exc}", file=sys.stderr)
        return _record(root, start, policy, commit, [], 2, step)
    if policy.trial_id:
        state = "blocking unexplained additions" if policy.active else "expired, warnings only"
        print(f"system-map trial {policy.trial_id} until {policy.until} UTC: {state}")
    findings = []
    for issue in issues:
        action = "block" if policy.mode == "block" or (policy.active and issue.target in added) else "warn"
        print(f"{action}: {issue}")
        findings.append({**asdict(issue), "outcome": action})
    status = int(any(item["outcome"] == "block" for item in findings))
    if findings:
        print("Inspect with lockstep map <file>. Link the owning source and consumer, or keep scratch outside Git.")
    print(f"RESULT system-map mode={policy.mode} findings={len(findings)} exit={status}")
    return _record(root, start, policy, commit, findings, status)


class Lookup:
    """Follow the same directional data forward and backward."""

    def __init__(self, root: Path, data: dict, result: Report):
        self.root, self.data, self.result = root, data, result
        self.plan = read_plan(root)
        self.pending = read_plan(root, changes=True)
        self.nodes = {n["key"]: n for n in data["nodes"]}
        self.by_id: dict[str, list[str]] = defaultdict(list)
        self.out: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.back: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for n in data["nodes"]:
            self.by_id[n["id"]].append(n["key"])
        for e in data["edges"]:
            self.out[e["source"]].append((e["relation"], e["target"]))
            self.back[e["target"]].append((e["relation"], e["source"]))

    def targets(self, key: str, relation: str, reverse: bool = False) -> list[str]:
        return [other for label, other in (self.back if reverse else self.out)[key] if label == relation]

    def _rules(self, key: str) -> set[str]:
        found = set()
        for ref in [key, *self.targets(key, "located-in", True)]:
            if self.nodes[ref]["type"] == "requirement":
                found.add(ref)
            for label in ("implements", "closes", "governs", "requires", "quotes"):
                found.update(self.targets(ref, label))
            for example in [ref, *self.targets(ref, "tests")]:
                found.update(self.targets(example, "example", True))
        return {self.nodes[k]["id"] for k in found if self.nodes[k]["type"] == "requirement"}

    def _rule(self, rid: str) -> dict:
        row = self.result.requirements[rid]
        return {"id": rid, "source": row.where, "state": row.state,
                "statement": self.pending.text.get(rid, self.plan.text.get(rid, "")), "implementation": row.files,
                "examples": [{"id": sid, "example": self.pending.scenario_text.get(sid, self.plan.scenario_text.get(sid, "")),
                              "tests": sc.links, "state": sc.state}
                             for sid, sc in self.result.scenarios.items() if sc.requirement == rid]}

    def context(self, query: str) -> dict:
        matches = [query] if query in self.nodes else self.by_id.get(query.removeprefix("./"), [])
        if not matches:
            raise ValueError(f"{query} has no map entry. Check its project-relative path or stage a new path.")
        ids = {rid for key in matches for rid in self._rules(key)}
        related = [{"direction": direction, "relation": label, "item": self.nodes[peer]}
                   for key in matches for direction, index in (("out", self.out), ("in", self.back))
                   for label, peer in index[key]]
        scope = set(matches)
        for rid in ids:
            scope.update(self.by_id[rid] + self.by_id[rid.split("/")[0]])
        for n in self.nodes.values():
            if n["type"] == "directory" and any(self.nodes[k]["file"].startswith(n["id"].rstrip("/") + "/") for k in matches):
                scope.add(n["key"])
        choices = {d for key in scope for d in self.targets(key, "governs", True)}
        return {"items": [self.nodes[k] for k in matches], "relationships": related,
                "decisions": [self.nodes[k] for k in sorted(choices)],
                "requirements": [self._rule(rid) for rid in sorted(ids)],
                "evidence": {"valid": self.result.results_valid, "note": self.result.results_note}}

    def changes(self, base: str) -> dict:
        paths = git_read(self.root, "diff", "--name-only", "-z", "--no-renames", base, "--")
        if paths is None:
            raise ValueError("unable to enumerate the tracked change")
        changes = []
        for path in sorted(filter(None, paths.split("\0"))):
            keys = [k for k in self.by_id.get(path, []) if self.nodes[k]["type"] == "file"]
            ids = sorted({rid for k in keys for rid in self._rules(k)})
            consumers = sorted({self.nodes[t]["file"] for k in keys for label, t in self.back[k]
                                if label in {"imports", "references", "invokes", "registers", "targets-test", "generated-from", "includes", "declared-consumer"}})
            tests = sorted({t for sc in self.result.scenarios.values() if sc.requirement in ids for t in sc.links})
            why = self.nodes[keys[0]].get("purpose") if keys else None
            changes.append({"path": path, "purpose": why or ("unknown" if keys else "removed"),
                            "requirements": ids, "consumers": consumers, "tests": tests})
        return {"base": base, "changes": changes, "findings": file_purpose.check(self.root, base, self.data)}


def _rule_changes(before: Plan, after: Plan, shown: set[str]) -> list[tuple[str, str, str, str, str]]:
    """A changed rule can invalidate an unchanged example."""
    changes = []
    for rid in sorted((before.text.keys() | after.text.keys()) - shown):
        old, new = before.text.get(rid, "No prior statement."), after.text.get(rid, "No proposed statement.")
        if old == new:
            continue
        sid = next((s for s, parent in after.parent.items() if parent == rid), "")
        changes.append((sid, rid, old, new, after.scenario_text.get(sid) or "No linked example in the proposal."))
    return changes


def _example_changes(root: Path, base: str, statuses: dict[str, str]) -> list[tuple[str, str, str, str, str]]:
    """Compare the proposal, including active deltas, to the accepted specs at the base."""
    caps = {Path(p).parent.name for p in statuses
            if Path(p).match("openspec/specs/*/spec.md") or Path(p).match("openspec/changes/*/specs/*/spec.md")}
    if not caps:
        return []
    before, after = Plan(), effective_plan(root, caps=caps)
    for cap in sorted(caps):
        path = f"openspec/specs/{cap}/spec.md"
        add_spec_text(root, root / path, before, git_read(root, "show", f"{base}:{path}") or "")
    changes = []
    for sid in sorted(before.scenarios.keys() | after.scenarios.keys()):
        old = before.scenario_text.get(sid, "No example in the accepted spec.")
        new = after.scenario_text.get(sid, "Example removed from the proposal.")
        rid = after.parent.get(sid) or before.parent.get(sid, "")
        if old != new or before.parent.get(sid) != after.parent.get(sid):
            changes.append((sid, rid, old, new, ""))
    return changes + _rule_changes(before, after, {row[1] for row in changes})


def _review_text(text: str) -> str:
    return (text or "Example has no details.").removeprefix("- **GIVEN** ").replace(
        " - **WHEN** ", " → ").replace(" - **THEN** ", " → ")


def plan_change_view(root: Path, base: str, statuses: dict[str, str], questions: list[tuple[str, str]]) -> list[str]:
    """Project intended outcomes and review targets. Never include volatile execution results."""
    if mode(root) == "off" or not (changes := _example_changes(root, base, statuses)):
        return []
    code, tests = implementers(root), req_markers(root)
    lines = ["## What would change", "", "Check the expected outcome against the accepted specification.", ""]
    for sid, rid, old, new, example in changes[:3]:
        paths = sorted({where.rsplit(":", 1)[0] for ident, where, _ in code if ident == rid})
        cases = sorted({node for ident, _, node in tests if ident == sid})
        title = rid if example else sid
        lines += [f"### {title.split('/')[-1].replace('-', ' ').capitalize()}", "",
                  f"- **Before**  {_review_text(old)}",
                  f"- **Proposed**  {_review_text(new)}",
                  *([f"- **Check this example**  {_review_text(example)}"] if example else []),
                  f"- **Where to check**  {', '.join(paths) or 'No linked implementation'}",
                  f"- **Tests to inspect**  {', '.join(cases) or 'No linked test'}", ""]
    if len(changes) > 3:
        lines += [f"{len(changes) - 3} more changes. See the affected specifications.", ""]
    choices = " · ".join(f"{short} ({qid})" for qid, short in questions) or "No open questions explicitly linked to this change."
    return [*lines, f"**Remaining choices**  {choices}", ""]


def _describe(context: dict) -> None:
    for item in context["items"]:
        print(f"{item['type']}  {item['id']}  {item.get('purpose') or item['title']}")
        for name, value in item.get("declaration", {}).items():
            print(f"  {name}: {value}")
    print("Linked requirements:", len(context["requirements"]))
    print("Evidence:", context["evidence"]["note"])
    for decision in context["decisions"]:
        print(f"Decision [{decision.get('status', 'unknown')}] {decision['title']} ({decision['file']})")
    for rule in context["requirements"]:
        print(f"\n{rule['id']} [{rule['state']}]  {rule['source']}\n  {rule['statement']}")
        print("  Implementation:", ", ".join(rule["implementation"]) or "unlinked")
        for example in rule["examples"]:
            print(f"  {example['id']} [{example['state']}] {example['example']}")
            print("    Tests:", ", ".join(example["tests"]) or "unlinked")
    for edge in context["relationships"]:
        arrow = "->" if edge["direction"] == "out" else "<-"
        print(f"  {arrow} {edge['relation']}  {edge['item']['id']}")


def _show(reader: Lookup, args: argparse.Namespace) -> None:
    root, result, data = reader.root, reader.result, reader.data
    if args.changes:
        review = reader.changes(_base(root, args.base or default_merge_base(root, "HEAD")))
        if args.json:
            print(json.dumps(review, indent=2))
        else:
            for change in review["changes"]:
                print(f"{change['path']}  {change['purpose']}")
                for field in ("requirements", "consumers", "tests"):
                    if change[field]:
                        print(f"  {field}: {', '.join(change[field])}")
            print(f"{len(review['changes'])} changed paths. {len(review['findings'])} findings.")
            for issue in review["findings"]:
                print(issue)
    elif args.target:
        context = reader.context(args.target)
        if args.json:
            print(json.dumps(context, indent=2))
        else:
            _describe(context)
    elif args.json:
        print(json.dumps(data, indent=2))
    else:
        _overview(reader)


def _overview(reader: Lookup) -> None:
    data, result = reader.data, reader.result
    if goal := _goal_summary(reader.root):
        print(f"{goal[1]}  ({goal[0]})")
    for question in _active_open_questions(reader.root):
        print(f"Open · {question['owner']} · {question['id']}  {question['short']}")
    kinds = Counter(n["type"] for n in data["nodes"])
    inventory = "tracked files" if data["inventory"] == "git" else "files in export"
    count = sum(n.get("tracked", False) is not False for n in data["nodes"])
    facts = [f"{n} {kind}{'s' if n != 1 else ''}" for kind, n in
             (("requirement", kinds["requirement"]), ("scenario", kinds["scenario"]), ("relationship", len(data["edges"])))]
    print(" · ".join([data["repository"], f"{count} {inventory}", *facts]))
    print("Evidence:", result.results_note)
    for plan in result.plans:
        print(f"{plan.path} · {len(plan.open)} open of {len(plan.closes)}")
    print("Start with docs/INDEX.md. Use lockstep map <file or ID> for sources and tests, --changes for impact.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lockstep map", description="Inspect local sources and affected readers")
    parser.add_argument("target", nargs="?", help="project-relative file, rule, example, test or typed key")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--changes", action="store_true", help="review the tracked change and affected tests")
    group.add_argument("--check", action="store_true", help="run the configured file-purpose policy")
    parser.add_argument("--base", help="comparison commit, defaults to branch merge base")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = args.repo.resolve()
    if (args.target and (args.changes or args.check)) or (args.check and args.json):
        parser.error("choose a single lookup, --changes, or --check without --json")
    try:
        if args.check:
            return gate(root, args.base or default_merge_base(root, "HEAD"))
        result = report(root)
        data = snapshot(root, result)
        reader = Lookup(root, data, result)
        _show(reader, args)
        return 0
    except (ValueError, OSError, SyntaxError, subprocess.SubprocessError) as exc:
        print(f"lockstep map: {exc}", file=sys.stderr)
        return 2
