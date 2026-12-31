"""Whole-repository plain-English Concept & Architecture page (`docs/generated/concept.md` + `concept.json`).

Status: Active opt-in add-on (`addons.concept-page`, default `off`, `block` on canonical); projects a single plain-English Concept & Architecture page plus `lockstep.concept.v1` JSON (including additive 11-rung `spectrum`, `model.c4`-projected `zones`, simultaneous workflow/pipeline views, dated and undated `DECISIONS.md` headings, `not_applicable` justifications for empty sections, typed grounded `authority_matrix`, and `typed-graph/v1` views) and blocks stale, missing, malformed, isolated-node, uncovered-C4, unjustified-empty-section, or ungrounded outputs in `pre-push`.

Implements: concept-page/render-a-plain-english-whole-repo-concept-and-architecture-page
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Any

from aes_addons.semantic_spectrum.semantic_spectrum import (
    load_addon_section, load_config as load_spectrum_config, load_glossary_raw,
)
from aes_addons.semantic_spectrum.spectrum_project import (
    check_concept_integrity, extract_spectrum, parse_c4_model, project_zones_from_c4,
    render_spectrum_markdown, stamp_authority_evidence,
)
from lockstep.contracts import first_sentence
from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.markdown_io import extract_purpose

_VIEW_RE = re.compile(r"^\s*view\s+([A-Za-z_]\w*)\s*\{")
_TITLE_RE = re.compile(r"^\s*title\s+['\"]([^'\"]+)['\"]")
_INCLUDE_RE = re.compile(r"^\s*include\s+(.+?)\s*$")
_LAYOUT_RE = re.compile(r"^\s*autoLayout\s+([A-Za-z]+)")
_DECISION_HEAD_RE = re.compile(r"^#{2,3}\s+(20\d{2}-\d{2}-\d{2}\s+—\s+.+?)\s*$")
_CONCEPT_YAML_KEYS = {"schema", "zones", "workflow", "pipeline", "authority_matrix", "not_applicable"}
_NOT_APPLICABLE_KEYS = frozenset({"non_goals", "glossary", "capabilities", "boundaries", "decisions"})
_C4_KINDS: dict[str, dict[str, Any]] = {
    "system": {"label": "External / Human", "color": "#b35c00", "dashed": True, "explain": "External system or human actor outside this repository."},
    "container": {"label": "Service / Container", "color": "#2f6fb5", "explain": "Deployable service or host subsystem owned by this repository."},
    "component": {"label": "Internal Component", "color": "#1d7a8a", "explain": "Internal component or runner nested inside a container."},
    "behavior": {"label": "Behavior Module", "color": "#1d7a8a", "explain": "Single-behavior governed module nested inside a domain layer."},
    "package": {"label": "Package / Layer", "color": "#2f6fb5", "explain": "Enforced architectural code layer or package."},
    "element": {"label": "Element", "color": "#5d6876", "explain": "Architecture element declared in model.c4."},
}


@dataclass(frozen=True)
class ConceptConfig:
    mode: str
    output: str
    require_grounded_authority: bool = True
    require_c4_zone_coverage: bool = True
    zone_exclude_kinds: tuple[str, ...] = ("system",)


def load_config(root: Path) -> ConceptConfig:
    """Load and validate `addons.concept-page` from `lockstep.yaml` (default `mode: off`)."""
    allowed = {"mode", "output", "require_grounded_authority", "require_c4_zone_coverage", "zone_exclude_kinds"}
    mode, sec = load_addon_section(root, "concept-page", "concept_page", allowed)
    if not sec:
        return ConceptConfig("off", "docs/generated/concept.md")
    out = str(sec.get("output") or "docs/generated/concept.md").strip()
    if not out:
        raise ValueError("addons.concept-page.output must be non-empty")
    req_auth = sec.get("require_grounded_authority", True)
    req_cov = sec.get("require_c4_zone_coverage", True)
    if not isinstance(req_auth, bool) or not isinstance(req_cov, bool):
        raise ValueError("addons.concept-page.require_grounded_authority and require_c4_zone_coverage must be booleans")
    raw_excl = sec.get("zone_exclude_kinds", ["system"])
    if not isinstance(raw_excl, list) or not all(isinstance(k, str) and k.strip() for k in raw_excl):
        raise ValueError("addons.concept-page.zone_exclude_kinds must be a list of strings")
    return ConceptConfig(mode, out, req_auth, req_cov, tuple(k.strip() for k in raw_excl))


def _json_output_rel(output_rel: str) -> str:
    return Path(output_rel).with_suffix(".json").as_posix()


def _plain_inline(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", text).strip()


def _extract_goal_sections(root: Path) -> tuple[str, list[str]]:
    goal = root / "docs" / "GOAL.md"
    if not goal.is_file():
        return "", []
    text = goal.read_text(encoding="utf-8", errors="replace")
    purpose = extract_purpose(text) or next((first_sentence(p.strip()) for p in re.split(r"\r?\n\r?\n", text) if p.strip() and not p.strip().startswith(("#", "---", ">", "|", "-"))), "")
    non_goals: list[str] = []
    in_ng = False
    for line in (raw.strip() for raw in text.splitlines()):
        if re.match(r"^#{1,3}\s+.*(?:Non-Goal|Out of Scope)", line, re.IGNORECASE):
            in_ng = True
        elif in_ng and line.startswith("#"):
            break
        elif in_ng and line.startswith(("- ", "* ")):
            non_goals.append(_plain_inline(line[2:].strip()))
    return _plain_inline(purpose), non_goals[:8]


def _update_view_from_line(view: dict[str, Any], clean: str) -> None:
    if m := _TITLE_RE.match(clean):
        view["title"] = m.group(1).strip()
    elif m := _INCLUDE_RE.match(clean):
        view["includes"].extend(tok.strip() for tok in m.group(1).split(",") if tok.strip())
    elif m := _LAYOUT_RE.match(clean):
        view["direction"] = "DOWN" if m.group(1).lower() == "topbottom" else "RIGHT"


def _parse_c4_views_block(lines: list[str]) -> list[dict[str, Any]]:
    views: list[dict[str, Any]] = []
    in_views, depth, cur_depth = False, 0, 0
    cur: dict[str, Any] | None = None
    for raw in lines:
        clean = raw.split("//", 1)[0]
        if not in_views:
            if clean.strip().startswith("views") and "{" in clean:
                in_views, depth = True, clean.count("{") - clean.count("}")
            continue
        opens, closes = clean.count("{"), clean.count("}")
        if cur is None and (m := _VIEW_RE.match(clean)):
            cur = {"id": m.group(1), "title": m.group(1).replace("_", " ").title(), "includes": [], "direction": "RIGHT"}
            cur_depth = depth + opens - closes
        elif cur is not None:
            _update_view_from_line(cur, clean)
        depth += opens - closes
        if cur is not None and depth < cur_depth:
            views.append(cur)
            cur = None
        if depth <= 0:
            in_views = False
    return views


def _resolve_node_in_view(nid: str, included: set[str]) -> str | None:
    cur = nid
    while cur:
        if cur in included:
            return cur
        if "." not in cur:
            return None
        cur = cur.rsplit(".", 1)[0]
    return None


def _expand_view_includes(includes: list[str], all_nodes: dict[str, dict[str, str]]) -> list[str]:
    top_ids = [nid for nid, nd in all_nodes.items() if not nd["parent"]]
    if not includes:
        return top_ids
    out: list[str] = []
    for tok in includes:
        if tok == "*":
            out.extend(top_ids)
        elif tok.endswith(".*"):
            out.extend(nid for nid, nd in all_nodes.items() if nd["parent"] == tok[:-2])
        elif tok in all_nodes:
            out.append(tok)
    return list(dict.fromkeys(out))


def _kind_style(kind: str) -> dict[str, Any]:
    return _C4_KINDS.get(kind) or {"label": kind.replace("_", " ").title(), "color": "#5d6876", "explain": f"Architecture {kind} declared in model.c4."}


def _build_single_typed_view(
    vid: str, title: str, direction: str, node_ids: list[str],
    all_nodes: dict[str, dict[str, str]], raw_edges: list[tuple[str, str, str]],
) -> dict[str, Any]:
    inc_list = _expand_view_includes(node_ids, all_nodes)
    inc_set = set(inc_list)
    v_nodes = [
        {"id": nid, "label": all_nodes[nid]["label"], "kind": all_nodes[nid]["kind"],
         "explain": all_nodes[nid]["explain"] or all_nodes[nid]["label"], "parent": all_nodes[nid]["parent"]}
        for nid in inc_list
    ]
    seen_edges: set[tuple[str, str, str]] = set()
    v_edges: list[dict[str, str]] = []
    for src, dst, label in raw_edges:
        eff_src, eff_dst = _resolve_node_in_view(src, inc_set), _resolve_node_in_view(dst, inc_set)
        if not eff_src or not eff_dst or eff_src == eff_dst or (eff_src, eff_dst, label) in seen_edges:
            continue
        seen_edges.add((eff_src, eff_dst, label))
        s_lbl, d_lbl = all_nodes[eff_src]["label"], all_nodes[eff_dst]["label"]
        v_edges.append({
            "id": f"e{len(v_edges) + 1}-{eff_src}--{eff_dst}", "source": eff_src, "target": eff_dst, "label": label,
            "explain": f"{s_lbl} → {d_lbl}: {label}" if label else f"{s_lbl} connects to {d_lbl}.",
        })
    return {
        "id": vid, "title": title,
        "graph": {
            "schema": "typed-graph/v1", "kinds": {k: _kind_style(k) for k in sorted({n["kind"] for n in v_nodes})},
            "layout": {"direction": direction, "algorithm": "layered"}, "nodes": v_nodes, "edges": v_edges,
        },
    }


def _extract_c4_views_and_nodes(root: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    c4_path = root / "docs" / "architecture" / "model.c4"
    if not c4_path.is_file():
        return [], {}
    lines = c4_path.read_text(encoding="utf-8", errors="replace").splitlines()
    all_nodes, raw_edges, _ = parse_c4_model(lines)
    if not all_nodes:
        return [], {}
    top_ids = [nid for nid, nd in all_nodes.items() if not nd["parent"]]
    built = [
        _build_single_typed_view(vw["id"], vw["title"], vw["direction"], vw["includes"] or top_ids, all_nodes, raw_edges)
        for vw in _parse_c4_views_block(lines)
    ] or [_build_single_typed_view("overview", "System Overview", "RIGHT", top_ids, all_nodes, raw_edges)]
    if any(nd["parent"] for nd in all_nodes.values()) and not any(v["id"] == "all_components" for v in built):
        built.append(_build_single_typed_view("all_components", "All Components (Full Detail)", "RIGHT", list(all_nodes), all_nodes, raw_edges))
    return built, all_nodes


def _load_concept_views(root: Path) -> dict[str, Any]:
    path = root / "docs" / "model" / "concept.yaml"
    if not path.is_file():
        return {}
    raw = parse_yaml_mapping(path.read_text(encoding="utf-8"), "docs/model/concept.yaml", error_cls=ValueError)
    unknown = sorted(set(raw) - _CONCEPT_YAML_KEYS)
    if unknown:
        raise ValueError(f"docs/model/concept.yaml has unknown keys: {', '.join(unknown)}")
    if "zones" in raw and not isinstance(raw["zones"], list):
        raise ValueError("docs/model/concept.yaml: zones must be a list")
    for key in ("workflow", "pipeline", "authority_matrix", "not_applicable"):
        if key in raw and raw[key] is not None and not isinstance(raw[key], dict):
            raise ValueError(f"docs/model/concept.yaml: {key} must be a mapping")
    if isinstance(raw.get("not_applicable"), dict):
        bad_na = sorted(set(raw["not_applicable"]) - _NOT_APPLICABLE_KEYS)
        if bad_na:
            raise ValueError(f"docs/model/concept.yaml: unknown not_applicable section(s): {', '.join(bad_na)}")
        for k, v in raw["not_applicable"].items():
            if not isinstance(v, str) or not v.strip():
                raise ValueError(f"docs/model/concept.yaml: not_applicable.{k} must be a non-empty string")
    return raw


def _default_zones(views: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not views or not views[0]["graph"]["nodes"]:
        return []
    g = views[0]["graph"]
    by_kind: dict[str, list[dict[str, Any]]] = {}
    for n in g["nodes"]:
        by_kind.setdefault(n["kind"], []).append(n)
    id_to_kind = {n["id"]: n["kind"] for n in g["nodes"]}
    out: list[dict[str, Any]] = []
    for kind, nodes in by_kind.items():
        st = _kind_style(kind)
        seen: set[tuple[str, str]] = set()
        links: list[dict[str, str]] = []
        for e in g["edges"]:
            sk, dk = id_to_kind.get(e["source"]), id_to_kind.get(e["target"])
            if sk == kind and dk and dk != kind and (dk, e["label"]) not in seen:
                seen.add((dk, e["label"]))
                links.append({"to": dk, "label": e["label"] or "connects to"})
        tone = "orange" if kind == "system" else ("blue" if kind in {"container", "package"} else "slate")
        out.append({"id": kind, "title": st["label"], "summary": st["explain"], "tone": tone,
                    "parts": [{"name": n["label"], "role": n["explain"]} for n in nodes], "links": links[:8]})
    return out


def _render_mermaid_from_views(views: list[dict[str, Any]]) -> list[str]:
    if not views or not views[0]["graph"]["nodes"]:
        return []
    g = views[0]["graph"]
    edges = [
        f'  {e["source"].replace(".", "_")} -->|"{e["label"].replace(chr(34), chr(39))}"| {e["target"].replace(".", "_")}'
        if e["label"] else f'  {e["source"].replace(".", "_")} --> {e["target"].replace(".", "_")}'
        for e in g["edges"]
    ]
    return ["```mermaid", "flowchart LR", *[f'  {n["id"].replace(".", "_")}["{n["label"].replace(chr(34), chr(39))}"]' for n in g["nodes"]], *edges, "```"]


def _extract_glossary_items(root: Path) -> list[dict[str, Any]]:
    gpath = root / "docs" / "model" / "glossary.yaml"
    if not gpath.is_file():
        return []
    try:
        terms = load_glossary_raw(gpath).get("terms")
    except (OSError, ValueError):
        return []
    pairs = list(terms.items()) if isinstance(terms, dict) else [(m.get("term"), m) for m in (terms if isinstance(terms, list) else []) if isinstance(m, dict)]
    return [
        {"term": str(name).strip(), "kind": str(meta.get("kind") or "concept").strip(),
         "definition": first_sentence(str(meta["definition"]).strip()), "links": [str(x) for x in (meta.get("links") or []) if isinstance(x, str)]}
        for name, meta in pairs[:30] if name and isinstance(meta, dict) and meta.get("definition")
    ]


def _extract_capabilities(root: Path) -> list[dict[str, str]]:
    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return []
    return [
        {"name": spec.parent.name, "summary": first_sentence(extract_purpose(spec.read_text(encoding="utf-8", errors="replace")) or "Governed behavior capability.")}
        for spec in sorted(specs_dir.glob("*/spec.md"))
    ]


def _extract_boundaries(root: Path) -> list[dict[str, Any]]:
    try:
        cfg = load_lockstep_yaml(root) or {}
    except (OSError, ValueError):
        return []
    sec = (cfg.get("addons") or {}).get("boundaries") if isinstance(cfg, dict) and isinstance(cfg.get("addons"), dict) else None
    rules = sec.get("rules") if isinstance(sec, dict) else None
    if not isinstance(rules, list):
        return []
    return [{"id": str(r["id"]), "description": str(r.get("description") or r.get("pattern") or ""), "allowed": [str(a) for a in (r.get("allowed") or [])]} for r in rules if isinstance(r, dict) and r.get("id")]


def _extract_decisions_and_questions(root: Path) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    dpath = root / "docs" / "decisions" / "DECISIONS.md"
    d_lines = dpath.read_text(encoding="utf-8", errors="replace").splitlines() if dpath.is_file() else []
    decisions = [m.group(1).strip() for ln in d_lines if (m := _DECISION_HEAD_RE.match(ln))]
    if not decisions and d_lines:
        decisions = [ln.lstrip("#").strip() for ln in d_lines if ln.startswith("### ") and ln[4:].strip()]
    your_calls: list[dict[str, Any]] = []
    agent_qs: list[dict[str, Any]] = []
    qpath = root / "docs" / "planning" / "open-questions.json"
    if qpath.is_file():
        try:
            for q in json.loads(qpath.read_text(encoding="utf-8")).get("questions") or []:
                if not isinstance(q, dict) or str(q.get("status") or "").lower() != "open":
                    continue
                owner = str(q.get("owner") or "?")
                entry: dict[str, Any] = {k: str(q.get(k) or "") for k in ("short", "question", "recommendation", "default", "blocks")}
                entry.update({"id": str(q.get("id") or "?"), "owner": owner, "touches": [str(t) for t in (q.get("touches") or []) if isinstance(t, str)]})
                (your_calls if owner.lower() == "brian" else agent_qs).append(entry)
        except (OSError, ValueError):
            pass
    return decisions[:10], your_calls, agent_qs


def _repo_display_name(root: Path) -> str:
    url = (git_read(root, "remote", "get-url", "origin") or "").strip().rstrip("/")
    if url:
        tail = url.rsplit("/", 1)[-1].rsplit(":", 1)[-1]
        tail = tail[:-4] if tail.endswith(".git") else tail
        if tail:
            return tail
    return root.resolve().name


def _extract_spectrum_payload(root: Path) -> dict[str, Any]:
    try: sp_cfg = load_spectrum_config(root)
    except ValueError: return {}
    return extract_spectrum(root, sp_cfg.mode, sp_cfg.glossary_path, sp_cfg.rungs)[0] if sp_cfg.rungs else {}


def _build_concept_bundle(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, str]], list[str], bool]:
    purpose, non_goals = _extract_goal_sections(root)
    decisions, your_calls, agent_qs = _extract_decisions_and_questions(root)
    views, all_nodes = _extract_c4_views_and_nodes(root)
    extra, boundaries = _load_concept_views(root), _extract_boundaries(root)
    has_custom_zones = bool(extra.get("zones"))
    zones = extra.get("zones") or _default_zones(views)
    zone_findings = project_zones_from_c4(zones, all_nodes) if has_custom_zones else []
    mat = extra.get("authority_matrix")
    stamp_authority_evidence(root, mat, {str(b["id"]) for b in boundaries if b.get("id")})
    na = {str(k): str(v).strip() for k, v in (extra.get("not_applicable") or {}).items()} if isinstance(extra.get("not_applicable"), dict) else {}
    data = {
        "schema": "lockstep.concept.v1", "repo": _repo_display_name(root), "purpose": purpose, "non_goals": non_goals,
        "views": views, "zones": zones, "workflow": extra.get("workflow"), "pipeline": extra.get("pipeline"),
        "authority_matrix": mat, "glossary": _extract_glossary_items(root), "capabilities": _extract_capabilities(root),
        "boundaries": boundaries, "decisions": decisions, "your_calls": your_calls, "agent_questions": agent_qs,
        "not_applicable": na,
    }
    if spec_payload := _extract_spectrum_payload(root): data["spectrum"] = spec_payload
    return data, all_nodes, zone_findings, has_custom_zones


def render_concept_data(root: Path) -> dict[str, Any]:
    """Build the complete structured Concept & Architecture payload (4-tab views, `spectrum`, and `typed-graph/v1`)."""
    return _build_concept_bundle(root)[0]


def _format_capabilities_section(caps: list[dict[str, str]], boundaries: list[dict[str, Any]], na: dict[str, str]) -> list[str]:
    lines = ["", "## 4. Capabilities & Hard Boundaries", ""]
    lines += ["**Governed capabilities (`openspec/specs/`):**", *[f"- **`{c['name']}`**: {c['summary']}" for c in caps]] if caps else [f"_Capabilities not applicable: {na['capabilities']}_" if na.get("capabilities") else "_No `openspec/specs/*/spec.md` capabilities declared yet._"]
    if boundaries:
        lines += ["", "**Enforced conceptual boundaries (`addons.boundaries`):**", *[
            f"- **`{b['id']}`**: {b['description']} (allowed only in: {', '.join(f'`{a}`' for a in b['allowed']) or 'none'})" for b in boundaries
        ]]
    elif na.get("boundaries"):
        lines += ["", f"_Conceptual boundaries not applicable: {na['boundaries']}_"]
    return lines


def _format_decisions_section(decisions: list[str], your_calls: list[dict[str, Any]], agent_qs: list[dict[str, Any]], na: dict[str, str]) -> list[str]:
    lines = ["", "## 5. Accepted Decisions & Open Questions", ""]
    lines += ["**Recent accepted decisions (`docs/decisions/DECISIONS.md`):**", *[f"- {d}" for d in decisions]] if decisions else [f"_Decisions not applicable: {na['decisions']}_" if na.get("decisions") else "_No dated decisions recorded in `docs/decisions/DECISIONS.md` yet._"]
    lines.append("")
    if your_calls:
        lines += [f"**Open calls for you ({len(your_calls)}):**", *[f"- **`{q['id']}`**: {q['short']}" for q in your_calls], ""]
    if agent_qs:
        lines += [f"**Agent housekeeping questions ({len(agent_qs)}):**", *[f"- **`{q['id']}`** *(owner: {q['owner']})*: {q['short']}" for q in agent_qs], ""]
    if not your_calls and not agent_qs:
        lines += ["**Open questions:** None.", ""]
    return lines


def render_markdown_from_data(data: dict[str, Any]) -> str:
    """Render deterministic Markdown from a structured concept payload."""
    raw_na = data.get("not_applicable")
    na: dict[str, str] = {str(k): str(v) for k, v in raw_na.items()} if isinstance(raw_na, dict) else {}
    ng_lines = ["", "**Explicit non-goals / out of scope:**", *[f"- {item}" for item in data["non_goals"]]] if data["non_goals"] else ([f"\n_Non-goals not applicable: {na['non_goals']}_"] if na.get("non_goals") else [])
    lines = [
        f"# Concept & Architecture — {data['repo']}", "", "<!-- generated by `lockstep concept render`; do not edit by hand -->", "",
        "A whole-repository conceptual view projected from normative files so you can review what this system is, what boundaries it enforces, and what decisions remain open in ~3 minutes.", "",
        "## 1. Purpose & Non-Goals", "", data["purpose"] or "_No `docs/GOAL.md` purpose recorded yet._", *ng_lines,
        "", "## 2. Conceptual Architecture", "", *(_render_mermaid_from_views(data["views"]) or ["_No `docs/architecture/model.c4` conceptual nodes found._"]),
    ]
    if data["glossary"]:
        lines += ["", "## 3. Key Domain Terms", "", "| Term | Meaning |", "|---|---|", *[f"| `{g['term']}` | {g['definition'].replace('|', '/')} |" for g in data["glossary"][:20]]]
    elif na.get("glossary"):
        lines += ["", "## 3. Key Domain Terms", "", f"_Glossary not applicable: {na['glossary']}_"]
    lines += _format_capabilities_section(data["capabilities"], data["boundaries"], na)
    lines += _format_decisions_section(data["decisions"], data["your_calls"], data["agent_questions"], na)
    if data.get("spectrum"):
        lines += render_spectrum_markdown(data["spectrum"])
    return "\n".join(lines)


def write_concept_page(root: Path, output_rel: str) -> Path:
    """Render and write both `concept.md` and companion `concept.json` cleanly with LF line endings."""
    data = render_concept_data(root)
    out_md, out_json = root / output_rel, root / _json_output_rel(output_rel)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown_from_data(data), encoding="utf-8", newline="\n")
    out_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out_md


def _isolated_node_findings(data: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    for view in (v for v in (data.get("views") or []) if isinstance(v, dict)):
        graph = view.get("graph") or {}
        nodes, edges = graph.get("nodes") or [], graph.get("edges") or []
        if len(nodes) <= 1: continue
        parents = {n.get("parent") for n in nodes if n.get("parent")}
        connected = {str(e.get(k) or "") for e in edges for k in ("source", "target")}
        vid = str(view.get("id") or view.get("title") or "view")
        findings.extend(
            f"isolated-concept-node    {vid}:{nid}  (0 connections in view; connect in docs/architecture/model.c4 or remove from view)"
            for n in nodes if (nid := str(n.get("id") or "")) and nid not in connected and nid not in parents
            and (not (parent := str(n.get("parent") or "")) or parent not in connected)
        )
    return findings


def check_concept_page(root: Path, output_rel: str, cfg: ConceptConfig | None = None) -> list[str]:
    """Return findings if `concept.md` or `concept.json` is missing, stale, isolated, uncovered, or ungrounded."""
    active = cfg or load_config(root)
    data, all_nodes, zone_findings, has_custom_zones = _build_concept_bundle(root)
    findings: list[str] = []
    for rel, expected in ((output_rel, render_markdown_from_data(data)), (_json_output_rel(output_rel), json.dumps(data, indent=2, ensure_ascii=False) + "\n")):
        if not (out := root / rel).is_file(): findings.append(f"missing-concept-page     {rel}  (run `lockstep concept render`)")
        elif out.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") != expected:
            findings.append(f"stale-concept-page       {rel}  (out of date with normative sources; run `lockstep concept render`)")
    findings.extend(_isolated_node_findings(data) + zone_findings + check_concept_integrity(
        root, data, all_nodes, require_grounded_authority=active.require_grounded_authority,
        require_c4_zone_coverage=active.require_c4_zone_coverage, zone_exclude_kinds=active.zone_exclude_kinds,
        has_custom_zones=has_custom_zones,
    ))
    return findings


def _run_concept_check(root: Path, cfg: ConceptConfig) -> int:
    findings = check_concept_page(root, cfg.output, cfg)
    for line in findings: print(line)
    rc = 1 if (findings and cfg.mode == "block") else 0
    print(f"RESULT concept findings={len(findings)} exit={rc}")
    return rc


def pre_push_check(root: Path) -> int:
    """Run `addons.concept-page` freshness check during `lockstep pre-push`."""
    try: cfg = load_config(root); return 0 if cfg.mode == "off" else _run_concept_check(root, cfg)
    except ValueError as err: print(f"error: {err}", file=sys.stderr); return 2


def main(argv: list[str]) -> int:
    """CLI entrypoint for `lockstep concept render|check [--repo PATH]`."""
    ap = argparse.ArgumentParser(prog="lockstep concept", description="Render or check Concept & Architecture page")
    ap.add_argument("action", choices=("render", "check"))
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    try:
        ns = ap.parse_args(argv)
        cfg = load_config(ns.repo)
        if ns.action == "render":
            write_concept_page(ns.repo, cfg.output)
            print(f"wrote {cfg.output} and {_json_output_rel(cfg.output)}\nRESULT concept-render output={cfg.output} exit=0")
            return 0
        if cfg.mode == "off": print("concept: skipped (off)"); return 0
        return _run_concept_check(ns.repo, cfg)
    except SystemExit as exc: return int(exc.code or 0) if isinstance(exc.code, int) else 2
    except ValueError as err: print(f"error: {err}", file=sys.stderr); return 2
