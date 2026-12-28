"""Proportional Human-Attention Review Packet (`docs/generated/plan-review.md`) and two-tier committed provenance gate.

Status: Active opt-in add-on (`addons.plan-review`, default `off`, `block` on canonical); stays silent on tiny fixes, renders colorblind-safe diff diagrams and glossary changes, and blocks triggered branches missing a fresh review packet or committed authority provenance.

Implements: plan-review/proportional-plan-review-renders-colorblind-safe-diff-diagrams-and-enforces-two-tier-committed-provenance
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from aes_addons.semantic_spectrum.semantic_spectrum import (
    load_addon_section,
    load_config as load_spectrum_config,
    load_glossary_raw,
)
from lockstep.checks_domain.check_sources import DEFAULT_HUMAN_PATTERN, classify
from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.git_io import default_merge_base, git_read

_EXCLUDED_PREFIXES = ("docs/generated/", ".code2check/", ".lockstep/")
_EXCLUDED_EXACT = frozenset({"docs/INDEX.md", ".trace-now.txt", "docs/status.md", "docs/links.json"})
_C4_ELEM_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(?:package|behavior|component|container|system|element)\s+['\"]([^'\"]+)['\"]")
_C4_REL_RE = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*->\s*([A-Za-z_][\w.]*)(?:\s+['\"]([^'\"]*)['\"])?")
_SRC_LINE_RE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(?:Source|Decider)(?:\*\*)?:\s*(.+?)\s*$")
_REQ_RE = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$")
_AGENT_CALL_RE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Agent call(?:\*\*)?:\s*(.*)$", re.IGNORECASE)
_OPEN_Q_RE = re.compile(r"Open-question:\s*(Q\d+)", re.IGNORECASE)
_KV_RE = re.compile(r"\b(confidence|reversible|reason)\s*[:=]\s*([^,;\n]+)", re.IGNORECASE)
_PLAN_HOMES = ("docs/planning/task-plan.md", "docs/decisions/DECISIONS.md")


@dataclass(frozen=True)
class ReviewConfig:
    mode: str
    require_plan_lines: int
    output: str


@dataclass(frozen=True)
class Finding:
    rule: str
    target: str
    reason: str


def load_config(root: Path) -> ReviewConfig:
    """Load and validate `addons.plan-review` from `lockstep.yaml` (default `mode: off`)."""
    mode, sec = load_addon_section(root, "plan-review", "plan_review", {"mode", "require_plan_lines", "output"})
    if not sec:
        return ReviewConfig("off", 60, "docs/generated/plan-review.md")
    rpl = sec.get("require_plan_lines", 60)
    if isinstance(rpl, bool) or not isinstance(rpl, int) or rpl < 1:
        raise ValueError(f"addons.plan-review.require_plan_lines must be a positive integer (got {rpl!r})")
    out = str(sec.get("output") or "docs/generated/plan-review.md").strip()
    if not out:
        raise ValueError("addons.plan-review.output must be non-empty")
    return ReviewConfig(mode, rpl, out)


def _is_excluded(rel: str, output_rel: str) -> bool:
    return rel == output_rel or rel in _EXCLUDED_EXACT or rel.startswith(_EXCLUDED_PREFIXES)


def _git(root: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.stdout if res.returncode == 0 else ""


def _resolve_base(root: Path, base_ref: str) -> str:
    if base_ref == "origin/main" and (mb := default_merge_base(root, "HEAD")):
        return mb
    resolved = (git_read(root, "merge-base", "HEAD", base_ref) or git_read(root, "rev-parse", "--verify", base_ref) or "").strip()
    return resolved or base_ref


def _branch_changes(root: Path, base: str, output_rel: str) -> tuple[dict[str, str], int]:
    """Return `({rel_path: status_letter}, authored_added_lines)` across `base..HEAD` + working tree."""
    statuses: dict[str, str] = {}
    for line in _git(root, "diff", "--name-status", base).splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and not _is_excluded(parts[-1], output_rel):
            statuses[parts[-1]] = parts[0][0]
    untracked = [p for p in _git(root, "ls-files", "--others", "--exclude-standard").splitlines()
                 if p and not _is_excluded(p, output_rel)]
    for p in untracked:
        statuses.setdefault(p, "A")
    added = 0
    for line in _git(root, "diff", "--numstat", base).splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].isdigit() and not _is_excluded(parts[2], output_rel):
            added += int(parts[0])
    for p in untracked:
        fp = root / p
        if fp.is_file():
            raw = fp.read_bytes()
            if b"\x00" not in raw:
                added += len(raw.decode("utf-8", errors="replace").splitlines())
    return statuses, added


def _weakens_governance(root: Path, base: str) -> list[str]:
    base_cfg = load_lockstep_yaml(root, ref=base) or {}
    head_cfg = load_lockstep_yaml(root) or {}
    reasons: list[str] = []
    rank = {"off": 0, False: 0, "warn": 1, "block": 2, True: 2}
    for sec_name in ("checks", "guard"):
        raw_b, raw_h = base_cfg.get(sec_name), head_cfg.get(sec_name)
        b_sec: dict[str, Any] = raw_b if isinstance(raw_b, dict) else {}
        h_sec: dict[str, Any] = raw_h if isinstance(raw_h, dict) else {}
        for k, bv in b_sec.items():
            hv = h_sec.get(k, "off")
            if rank.get(bv, -1) > rank.get(hv, -1) and rank.get(bv, -1) >= 2:
                reasons.append(f"{sec_name}.{k}: {bv} -> {hv}")
    b_cap = (base_cfg.get("maintainability") or {}).get("max_prod_lines")
    h_cap = (head_cfg.get("maintainability") or {}).get("max_prod_lines")
    if isinstance(b_cap, int) and isinstance(h_cap, int) and h_cap > b_cap:
        reasons.append(f"maintainability.max_prod_lines: {b_cap} -> {h_cap}")
    return reasons


def _detect_triggers(
    root: Path, base: str, cfg: ReviewConfig, statuses: dict[str, str], added_lines: int, glossary_rel: str,
) -> tuple[list[str], int]:
    raw_cfg = load_lockstep_yaml(root) or {}
    governed = [str(g).rstrip("/") + "/" for g in (raw_cfg.get("governed") or []) if isinstance(g, str)]
    triggers: list[str] = []
    tier1 = False
    new_mods = [p for p, st in sorted(statuses.items()) if st == "A" and p.endswith(".py")
                and Path(p).name not in ("__init__.py", "__main__.py") and any(p.startswith(g) for g in governed)]
    new_specs = [p for p, st in sorted(statuses.items()) if st == "A" and p.startswith("openspec/specs/") and p.endswith("/spec.md")]
    if new_mods or new_specs:
        triggers.append(f"new behavior ({', '.join((new_mods + new_specs)[:3])})")
        tier1 = True
    if "docs/architecture/model.c4" in statuses:
        triggers.append("architecture boundary change (docs/architecture/model.c4)")
        tier1 = True
    if "docs/GOAL.md" in statuses:
        triggers.append("goal change (docs/GOAL.md)")
        tier1 = True
    if weak := _weakens_governance(root, base):
        triggers.append(f"weakened governance ({', '.join(weak[:2])})")
        tier1 = True
    if glossary_rel in statuses:
        triggers.append(f"glossary change ({glossary_rel})")
    if added_lines > cfg.require_plan_lines:
        triggers.append(f"substantive diff ({added_lines} > {cfg.require_plan_lines} added lines)")
    return triggers, (1 if tier1 else (2 if triggers else 0))


def _parse_c4(text: str) -> tuple[dict[str, str], set[tuple[str, str, str]]]:
    nodes: dict[str, str] = {}
    edges: set[tuple[str, str, str]] = set()
    scope: list[str] = []
    depth, in_model, model_depth = 0, False, -1
    for line in text.splitlines():
        clean = line.split("//", 1)[0]
        if not in_model:
            if re.match(r"^\s*model\s*\{", clean):
                in_model, model_depth = True, depth
            depth += clean.count("{") - clean.count("}")
            continue
        if em := _C4_ELEM_RE.match(clean):
            eid = ".".join([*scope, em.group(1)])
            nodes[eid] = em.group(2)
            if "{" in clean and "}" not in clean:
                scope.append(em.group(1))
        elif rm := _C4_REL_RE.match(clean):
            edges.add((rm.group(1), rm.group(2), rm.group(3) or ""))
        opens, closes = clean.count("{"), clean.count("}")
        depth += opens - closes
        for _ in range(max(0, closes - opens)):
            if scope and depth <= model_depth + len(scope):
                scope.pop()
        if depth <= model_depth:
            in_model = False
    return nodes, edges


def _c4_diff_mermaid(root: Path, base: str) -> str:
    head_path = root / "docs" / "architecture" / "model.c4"
    if not head_path.is_file():
        return ""
    b_nodes, b_edges = _parse_c4(git_read(root, "show", f"{base}:docs/architecture/model.c4") or "")
    h_nodes, h_edges = _parse_c4(head_path.read_text(encoding="utf-8", errors="replace"))
    added_n = set(h_nodes) - set(b_nodes)
    added_e = h_edges - b_edges
    removed_e = b_edges - h_edges
    changed_n = {n for n in set(h_nodes) & set(b_nodes) if h_nodes[n] != b_nodes[n]}
    touched_e = added_e | removed_e
    if not (added_n or changed_n or touched_e):
        return ""
    relevant = added_n | changed_n | {s for s, _, _ in touched_e} | {d for _, d, _ in touched_e}
    all_nodes = {**b_nodes, **h_nodes}
    lines = ["```mermaid", "flowchart LR"]
    for nid in sorted(relevant):
        mid = re.sub(r"[^A-Za-z0-9_]", "_", nid)
        lbl = all_nodes.get(nid, nid).replace('"', "'")
        tag, cls = (" [ADDED]", "added") if nid in added_n else ((" [CHANGED]", "changed") if nid in changed_n else ("", "neighbor"))
        lines.append(f'  {mid}["{lbl}{tag}"]:::{cls}')
    for s, d, lbl in sorted(added_e):
        ms, md = re.sub(r"[^A-Za-z0-9_]", "_", s), re.sub(r"[^A-Za-z0-9_]", "_", d)
        lines.append(f'  {ms} -->|"[ADDED] {lbl or "imports"}"| {md}')
    for s, d, lbl in sorted(removed_e):
        ms, md = re.sub(r"[^A-Za-z0-9_]", "_", s), re.sub(r"[^A-Za-z0-9_]", "_", d)
        lines.append(f'  {ms} -.->|"[REMOVED] {lbl or "imports"}"| {md}')
    lines += [
        "  classDef added fill:#dbeafe,stroke:#2563eb,color:#1e3a8a",
        "  classDef changed fill:#ffedd5,stroke:#d97706,color:#7c2d12",
        "  classDef neighbor fill:#f3f4f6,stroke:#6b7280,color:#374151",
        "```",
    ]
    return "\n".join(lines)


def _glossary_diff(root: Path, base: str, glossary_rel: str) -> list[tuple[str, str, str]]:
    head_path = root / glossary_rel
    if not head_path.is_file():
        return []
    b_raw = git_read(root, "show", f"{base}:{glossary_rel}") or ""
    b_data = parse_yaml_mapping(b_raw, f"{base}:{glossary_rel}", error_cls=ValueError) if b_raw.strip() else {}
    h_data = load_glossary_raw(head_path)
    raw_bt, raw_ht = b_data.get("terms"), h_data.get("terms")
    b_terms: dict[str, Any] = raw_bt if isinstance(raw_bt, dict) else {}
    h_terms: dict[str, Any] = raw_ht if isinstance(raw_ht, dict) else {}
    changes: list[tuple[str, str, str]] = []
    for term in sorted(h_terms):
        defn = str((h_terms[term] or {}).get("definition") or "") if isinstance(h_terms[term], dict) else ""
        if term not in b_terms:
            changes.append(("ADDED", str(term), defn))
        elif h_terms[term] != b_terms[term]:
            changes.append(("CHANGED", str(term), defn))
    return changes


def _added_text_lines(root: Path, base: str, rels: list[str], statuses: dict[str, str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for rel in rels:
        if statuses.get(rel) == "A" and (root / rel).is_file():
            for ln in (root / rel).read_text(encoding="utf-8", errors="replace").splitlines():
                out.append((rel, ln))
            continue
        for ln in _git(root, "diff", "-U0", base, "--", rel).splitlines():
            if ln.startswith("+") and not ln.startswith("+++"):
                out.append((rel, ln[1:]))
    return out


def _check_new_spec_sources(root: Path, statuses: dict[str, str], human_pat: str) -> list[Finding]:
    findings: list[Finding] = []
    for rel, st in sorted(statuses.items()):
        if st != "A" or not (rel.startswith("openspec/specs/") and rel.endswith("/spec.md")):
            continue
        fp = root / rel
        if not fp.is_file():
            continue
        cur_req, cur_src = "", ""
        for ln in fp.read_text(encoding="utf-8", errors="replace").splitlines():
            if rm := _REQ_RE.match(ln):
                if cur_req and classify(cur_src, human_pat) in ("missing", "inferred"):
                    findings.append(Finding("new-spec-unapproved", rel, f"new requirement `{cur_req}` has unapproved Source: {cur_src or 'missing'}"))
                cur_req, cur_src = rm.group(1), ""
            elif (sm := _SRC_LINE_RE.match(ln)) and cur_req and not cur_src:
                cur_src = sm.group(1)
        if cur_req and classify(cur_src, human_pat) in ("missing", "inferred"):
            findings.append(Finding("new-spec-unapproved", rel, f"new requirement `{cur_req}` has unapproved Source: {cur_src or 'missing'}"))
    return findings


def _branch_agent_calls(added: list[tuple[str, str]]) -> list[dict[str, str]]:
    calls: list[dict[str, str]] = []
    cur: dict[str, str] | None = None
    for rel, ln in added:
        if am := _AGENT_CALL_RE.match(ln):
            cur = {"where": rel}
            for k, v in _KV_RE.findall(am.group(1)):
                cur[k.lower()] = v.strip()
            calls.append(cur)
        elif cur is not None:
            kvs = _KV_RE.findall(ln)
            if kvs:
                for k, v in kvs:
                    cur[k.lower()] = v.strip()
            elif ln.strip() == "" or ln.startswith("#"):
                cur = None
    return calls


def _linked_open_questions(root: Path, statuses: dict[str, str], added_norm: list[tuple[str, str]]) -> list[tuple[str, str]]:
    oq_path = root / "docs" / "planning" / "open-questions.json"
    if not oq_path.is_file():
        return []
    data = json.loads(oq_path.read_text(encoding="utf-8"))
    cited = {m.group(1).upper() for _, ln in added_norm for m in _OPEN_Q_RE.finditer(ln)}
    changed = set(statuses)
    hits: list[tuple[str, str]] = []
    for q in data.get("questions") or []:
        if not isinstance(q, dict) or str(q.get("status") or "").lower() != "open":
            continue
        qid = str(q.get("id") or "").upper()
        explicit = [str(p) for p in [*(q.get("blocks_paths") or []), *(q.get("governs") or [])] if isinstance(p, str)]
        matched_path = any(c == p or (p.endswith("/") and c.startswith(p)) for c in changed for p in explicit)
        if matched_path or qid in cited:
            hits.append((qid, str(q.get("short") or q.get("question") or "")))
    return hits


def _audit_authority(
    root: Path, base: str, statuses: dict[str, str], tier: int,
) -> tuple[list[Finding], str, list[tuple[str, str]]]:
    raw_cfg = load_lockstep_yaml(root) or {}
    human_pat = str((raw_cfg.get("sources") or {}).get("human_pattern") or DEFAULT_HUMAN_PATTERN)
    norm_files = sorted(p for p in statuses if p in _PLAN_HOMES
                        or (p.startswith("openspec/specs/") and p.endswith("/spec.md"))
                        or (p.startswith("openspec/changes/") and p.endswith("/proposal.md")))
    added_norm = _added_text_lines(root, base, norm_files, statuses)
    findings = _check_new_spec_sources(root, statuses, human_pat)
    has_brian = any(classify(m.group(1), human_pat) == "brian"
                    for rel, ln in added_norm if (rel == "docs/decisions/DECISIONS.md" or rel.startswith("openspec/specs/"))
                    for m in [_SRC_LINE_RE.match(ln)] if m)
    linked_oq = _linked_open_questions(root, statuses, added_norm)
    for qid, short in linked_oq:
        findings.append(Finding("open-question-unresolved", qid, f"explicitly linked open question remains open: {short}"))
    calls = _branch_agent_calls(added_norm)
    valid_rev = [c for c in calls if c.get("confidence") and c.get("reason") and c.get("reversible", "").lower() == "true"]
    irrev = [c for c in calls if c.get("reversible", "").lower() == "false"]
    eff_tier = 1 if (tier == 1 or irrev or linked_oq) else tier
    if eff_tier == 1 and not has_brian:
        findings.append(Finding("missing-human-approval", "Tier 1", "Tier 1 structural/high-impact change requires branch-added `Source: Brian, <date>: ...` in changed spec or DECISIONS.md"))
        summary = "Tier 1 — BLOCKED (awaiting Brian approval)"
    elif eff_tier == 2 and not has_brian and not valid_rev:
        findings.append(Finding("missing-agent-call", "Tier 2", "Tier 2 substantive change requires either Brian approval or a reversible `Agent call:` (confidence, reversible: true, reason) in task-plan.md / proposal.md / DECISIONS.md"))
        summary = "Tier 2 — BLOCKED (missing Agent call or Brian approval)"
    else:
        summary = f"Tier {eff_tier} — Brian-approved" if has_brian else f"Tier 2 — Agent call (reversible; you can veto: {valid_rev[0].get('reason', '')})"
    return findings, summary, linked_oq


def _render_packet(
    root: Path, base: str, triggers: list[str], auth_summary: str, c4_mermaid: str,
    g_diff: list[tuple[str, str, str]], statuses: dict[str, str], linked_oq: list[tuple[str, str]],
) -> str:
    spec_cfg = load_spectrum_config(root)
    lines = [
        "# Plan Review Packet (Auto-Generated — Do Not Hand-Edit)",
        "",
        "*Projected from committed `model.c4`, `docs/model/glossary.yaml`, `openspec/specs/`, `DECISIONS.md`, and `open-questions.json` via `lockstep plan-review render`.*",
        "",
        "## Triggers & Authority",
        f"- **Authority status:** {auth_summary}",
        "- **Triggered by:** " + "; ".join(triggers),
        "",
    ]
    if c4_mermaid:
        lines += ["## Architecture Diff (`docs/architecture/model.c4`)", "", c4_mermaid, ""]
    if g_diff:
        lines += ["## Glossary Changes", "", "| Change | Term | Definition |", "| --- | --- | --- |"]
        lines += [f"| {ch} | `{t}` | {d} |" for ch, t, d in g_diff] + [""]
    norm_changed = [p for p in sorted(statuses) if p.startswith(("openspec/specs/", "docs/decisions/", "docs/GOAL.md"))]
    if norm_changed:
        lines += ["## Changed Normative Files"] + [f"- `{p}` ({statuses[p]})" for p in norm_changed] + [""]
    if linked_oq:
        lines += ["## Linked Open Questions"] + [f"- **{qid}:** {short}" for qid, short in linked_oq] + [""]
    if spec_cfg.rungs:
        active = [r for r, (on, _) in sorted(spec_cfg.rungs.items()) if on]
        lines += ["## Active Semantic Spectrum Rungs", f"- {', '.join(active)}", ""]
    return "\n".join(lines)


def _evaluate(root: Path, base_ref: str) -> dict[str, Any]:
    cfg = load_config(root)
    if cfg.mode == "off":
        return {"mode": "off", "skipped": True, "triggered": False, "tier": 0, "stale": False, "findings": [], "packet": "", "output": cfg.output}
    base = _resolve_base(root, base_ref)
    spec_cfg = load_spectrum_config(root)
    statuses, added_lines = _branch_changes(root, base, cfg.output)
    triggers, tier = _detect_triggers(root, base, cfg, statuses, added_lines, spec_cfg.glossary_path)
    if not triggers:
        return {"mode": cfg.mode, "skipped": False, "triggered": False, "tier": 0, "stale": False, "findings": [], "packet": "", "output": cfg.output}
    findings, auth_summary, linked_oq = _audit_authority(root, base, statuses, tier)
    packet = _render_packet(root, base, triggers, auth_summary, _c4_diff_mermaid(root, base),
                            _glossary_diff(root, base, spec_cfg.glossary_path), statuses, linked_oq)
    out_path = root / cfg.output
    stale = (not out_path.is_file()) or (out_path.read_text(encoding="utf-8", errors="replace") != packet)
    if stale:
        findings.append(Finding("stale-review-packet", cfg.output, f"{cfg.output} is missing or out of date; run `uv run lockstep plan-review render`"))
    eff_tier = 1 if any(f.target == "Tier 1" or f.rule in ("new-spec-unapproved", "open-question-unresolved") for f in findings) else tier
    return {
        "mode": cfg.mode, "skipped": False, "triggered": True, "tier": eff_tier, "stale": stale,
        "triggers": triggers, "authority": auth_summary, "output": cfg.output, "packet": packet,
        "findings": [{"rule": f.rule, "target": f.target, "reason": f.reason} for f in findings],
    }


def _cmd_render(root: Path, base_ref: str) -> int:
    ev = _evaluate(root, base_ref)
    if ev["skipped"]:
        print("plan-review: skipped (off)")
        return 0
    if not ev["triggered"]:
        print("RESULT plan-review-render triggered=0 wrote=0 exit=0")
        return 0
    out_path = root / ev["output"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(ev["packet"], encoding="utf-8", newline="\n")
    print(f"wrote {ev['output']}")
    print(f"RESULT plan-review-render triggered=1 tier={ev['tier']} wrote=1 exit=0")
    return 0


def _cmd_check(root: Path, base_ref: str, *, as_json: bool = False) -> int:
    ev = _evaluate(root, base_ref)
    if ev["skipped"]:
        if as_json:
            print(json.dumps({"mode": "off", "skipped": True, "findings": []}, indent=2))
        else:
            print("plan-review: skipped (off)")
        return 0
    rc = 1 if (ev["findings"] and ev["mode"] == "block") else 0
    if as_json:
        print(json.dumps({k: v for k, v in ev.items() if k != "packet"} | {"exit": rc}, indent=2))
        return rc
    for f in ev["findings"]:
        print(f"{f['rule']:24s} {f['target']}  ({f['reason']})")
    if ev["findings"] and ev["mode"] == "warn":
        print("warning: plan-review found issue(s) (mode warn in lockstep.yaml); not blocking")
    print(f"RESULT plan-review triggered={int(ev['triggered'])} tier={ev['tier']} stale={int(ev['stale'])} findings={len(ev['findings'])} exit={rc}")
    return rc


def pre_push_check(root: Path, base: str) -> int:
    """Entrypoint called by `lockstep pre-push` when `addons.plan-review` is enabled."""
    try:
        return _cmd_check(root, base, as_json=False)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `lockstep plan-review <render|check>`."""
    ap = argparse.ArgumentParser(prog="lockstep plan-review", description="Render or check the proportional Human-Attention Review Packet.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_ren = sub.add_parser("render", help="Render docs/generated/plan-review.md for a triggered branch")
    p_ren.add_argument("--repo", type=Path, default=Path.cwd())
    p_ren.add_argument("--base", default="origin/main")
    p_chk = sub.add_parser("check", help="Verify packet freshness and two-tier committed provenance")
    p_chk.add_argument("--repo", type=Path, default=Path.cwd())
    p_chk.add_argument("--base", default="origin/main")
    p_chk.add_argument("--json", action="store_true", dest="as_json")
    try:
        ns = ap.parse_args(argv)
    except SystemExit as err:
        return int(err.code or 0) if isinstance(err.code, int) else 2
    try:
        return _cmd_render(ns.repo, ns.base) if ns.cmd == "render" else _cmd_check(ns.repo, ns.base, as_json=ns.as_json)
    except (ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
