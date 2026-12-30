"""Semantic Spectrum rung and two-layer glossary checker (`lockstep spectrum check|terms`).

Status: Active opt-in add-on (`addons.semantic-spectrum`, default `off`, `block` on canonical); validates declared spectrum rungs, shares add-on config loading and spec-example/output-check rendering with `plan_review`, enforces deterministic glossary rules against the shared AES vocabulary, and validates `docs/model/concept.yaml` referential integrity and `evidence_status` provenance.

Implements: semantic-spectrum/semantic-spectrum-validates-declared-project-rungs-and-enforces-two-layer-glossary-integrity
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Any

from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.openspec_io import scenario_examples, scenario_examples_from_text

VALID_MODES = ("off", "warn", "block")
VALID_KINDS = frozenset({"direction", "ask", "test", "risk", "means", "artifact", "concept", "mechanism"})
SPECTRUM_RUNGS = (
    "glossary", "kinds", "domain_model", "schema", "rules", "instances",
    "architecture", "behavior_models", "interface_contracts", "executable_specs", "simulation",
)
_NORM_RE = re.compile(r"[^a-z0-9]+")

# Shared AES base vocabulary (term, kind, definition, aliases) inherited by every project glossary.
_SHARED_BASE: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("north star", "direction", "Top-level outcome goal the repository exists to achieve.", ("outcome goal",)),
    ("spec", "artifact", "Authoritative behavior specification under openspec/specs/<behavior>/spec.md.", ("specification",)),
    ("requirement", "ask", "Single testable obligation inside an OpenSpec capability specification.", ("req",)),
    ("scenario", "test", "Concrete GIVEN/WHEN/THEN example proving a requirement.", ("behavior scenario",)),
    ("behavior", "means", "Single cohesive capability mapped 1-to-1 to one spec, one code file, and tests.", ("capability",)),
    ("contract", "artifact", "Shared typed data structure or boundary interface in contracts.py.", ("interface contract",)),
    ("decision", "direction", "Settled durable choice recorded in docs/decisions/DECISIONS.md with provenance.", ("adr",)),
    ("semantic spectrum", "concept", "Progressive ladder of meaning from glossary terms up to executable specs and running software.", ("meaning ladder",)),
    ("enforced", "mechanism", "A blocking check in pre-push/ship with a negative-control test refusing known-bad input.", ("blocking gate",)),
    ("status", "concept", "Plain-English implementation-state docstring projected upward into docs/INDEX.md.", ("module status",)),
    ("projection", "mechanism", "Deterministic build-time copy from an editable source of truth into a read-only derived target.", ("doc projection",)),
    ("plumbing", "means", "Shared low-level mechanical IO/parsing helpers in plumbing/ with zero domain imports.", ("shared plumbing",)),
    ("agent call", "direction", "Explicit committed record (confidence, reversible, reason, veto) for a confident reversible agent decision.", ("agent decision",)),
)


@dataclass(frozen=True)
class SpectrumConfig:
    mode: str
    glossary_path: str
    rungs: dict[str, tuple[bool, str]]


@dataclass(frozen=True)
class Finding:
    rule: str
    target: str
    reason: str


def _norm_key(name: str) -> str:
    return _NORM_RE.sub("", name.lower())


def _shared_terms() -> dict[str, dict[str, Any]]:
    return {
        term: {"term": term, "kind": kind, "definition": defn, "aliases": list(aliases),
               "links": [], "source": "AES shared base vocabulary", "layer": "shared"}
        for term, kind, defn, aliases in _SHARED_BASE
    }


def _parse_mode(raw: object) -> str:
    if raw is None or raw is False:
        return "off"
    if raw is True:
        return "block"
    if isinstance(raw, str) and raw.strip().lower() in VALID_MODES:
        return raw.strip().lower()
    raise ValueError(f"addons.semantic-spectrum.mode must be off, warn, or block (got {raw!r})")


def _parse_rung_entry(name: str, val: object) -> tuple[bool, str]:
    if val is True or (isinstance(val, str) and val.strip().lower() == "on"):
        return True, ""
    if val is False or (isinstance(val, str) and val.strip().lower() == "off"):
        return False, ""
    if isinstance(val, str):
        low = val.strip().lower()
        if low.startswith("off:"):
            return False, val.strip()[4:].strip()
        if low.startswith("on:"):
            return True, val.strip()[3:].strip()
    if isinstance(val, dict):
        en = val.get("enabled")
        if isinstance(en, bool):
            return en, str(val.get("reason") or "").strip()
    raise ValueError(f"addons.semantic-spectrum.rungs.{name} must be on, 'off: <reason>', or {{enabled: bool, reason: str}}")


def _parse_rungs(raw_rungs: Any) -> dict[str, tuple[bool, str]]:
    if raw_rungs is None:
        return {}
    if not isinstance(raw_rungs, dict):
        raise ValueError("lockstep.yaml: addons.semantic-spectrum.rungs must be a mapping")
    rungs: dict[str, tuple[bool, str]] = {}
    for rname, rval in raw_rungs.items():
        if str(rname) not in SPECTRUM_RUNGS:
            raise ValueError(f"lockstep.yaml: unknown spectrum rung {rname!r}; allowed: {', '.join(SPECTRUM_RUNGS)}")
        rungs[str(rname)] = _parse_rung_entry(str(rname), rval)
    return rungs


def load_addon_section(root: Path, key: str, typo_key: str, allowed_keys: set[str]) -> tuple[str, dict[str, Any]]:
    """Read and validate a standard `addons.<key>` mapping from `lockstep.yaml`, returning `(mode, section)`."""
    raw = load_lockstep_yaml(root, error_cls=ValueError) or {}
    addons = raw.get("addons")
    if addons is None:
        return "off", {}
    if not isinstance(addons, dict):
        raise ValueError("lockstep.yaml: addons must be a mapping")
    if typo_key in addons:
        raise ValueError(f"lockstep.yaml: use `addons.{key}` (hyphen), not `{typo_key}`")
    sec = addons.get(key)
    if sec is None:
        return "off", {}
    if not isinstance(sec, dict):
        raise ValueError(f"lockstep.yaml: addons.{key} must be a mapping")
    if extra := sorted(set(sec) - allowed_keys, key=str):
        raise ValueError(f"lockstep.yaml: addons.{key} has unknown key(s): {', '.join(extra)}")
    return _parse_mode(sec.get("mode")), sec


def load_config(root: Path) -> SpectrumConfig:
    """Load and validate `addons.semantic-spectrum` from `lockstep.yaml` (default `mode: off`)."""
    mode, sec = load_addon_section(root, "semantic-spectrum", "semantic_spectrum", {"mode", "glossary", "rungs"})
    if not sec:
        return SpectrumConfig("off", "docs/model/glossary.yaml", {})
    glossary = str(sec.get("glossary") or "docs/model/glossary.yaml").strip()
    if not glossary:
        raise ValueError("lockstep.yaml: addons.semantic-spectrum.glossary must be non-empty")
    return SpectrumConfig(mode, glossary, _parse_rungs(sec.get("rungs")))


def _check_rungs(root: Path, cfg: SpectrumConfig) -> list[Finding]:
    findings: list[Finding] = []
    for rname, (enabled, reason) in sorted(cfg.rungs.items()):
        if not enabled:
            if not reason:
                findings.append(Finding("rung-no-reason", rname, "skipped rung must declare a one-line reason"))
            continue
        if rname == "glossary" and not (root / cfg.glossary_path).is_file():
            findings.append(Finding("rung-missing-artifact", rname, f"active glossary rung missing {cfg.glossary_path}"))
        elif rname == "architecture" and not list((root / "docs" / "architecture").glob("*.c4")):
            findings.append(Finding("rung-missing-artifact", rname, "active architecture rung missing docs/architecture/*.c4"))
        elif rname == "executable_specs" and not (root / "openspec" / "specs").is_dir():
            findings.append(Finding("rung-missing-artifact", rname, "active executable_specs rung missing openspec/specs/"))
    return findings


def load_glossary_raw(path: Path) -> dict[str, Any]:
    """Parse a project glossary YAML file via shared plumbing (`config_io.parse_yaml_mapping`)."""
    text = path.read_text(encoding="utf-8")
    return parse_yaml_mapping(text, str(path), error_cls=ValueError)


def _validate_term_fields(term: str, body: Any, findings: list[Finding]) -> dict[str, Any] | None:
    if not isinstance(body, dict):
        findings.append(Finding("bad-term", term, "term entry must be a YAML mapping"))
        return None
    if not str(body.get("definition") or "").strip():
        findings.append(Finding("missing-definition", term, "term must declare a non-empty definition"))
    kind = str(body.get("kind") or "").strip()
    if kind not in VALID_KINDS:
        findings.append(Finding("invalid-kind", term, f"kind {kind!r} must be one of {', '.join(sorted(VALID_KINDS))}"))
    if not str(body.get("source") or "").strip():
        findings.append(Finding("missing-source", term, "term must declare a non-empty `source:` provenance line"))
    return body


def _check_term_aliases(
    term: str, aliases: Any, shared_norms: dict[str, str], proj_norms: dict[str, str],
    alias_owner: dict[str, str], findings: list[Finding],
) -> None:
    if not isinstance(aliases, list):
        findings.append(Finding("bad-aliases", term, "`aliases` must be a list of strings"))
        return
    for al in aliases:
        ak = _norm_key(str(al))
        if not ak:
            continue
        if ak in shared_norms:
            findings.append(Finding("alias-collision", str(al), f"alias `{al}` collides with shared AES term `{shared_norms[ak]}`"))
        elif ak in proj_norms and proj_norms[ak] != term:
            findings.append(Finding("alias-collision", str(al), f"alias `{al}` collides with project term `{proj_norms[ak]}`"))
        elif (prev := alias_owner.get(ak)) is not None and prev != term:
            findings.append(Finding("alias-collision", str(al), f"alias `{al}` maps to both `{prev}` and `{term}`"))
        else:
            alias_owner[ak] = term


def _check_collisions(
    proj_terms: dict[str, dict[str, Any]], shared: dict[str, dict[str, Any]], findings: list[Finding],
) -> None:
    shared_norms = {_norm_key(t): t for t in shared}
    proj_norms: dict[str, str] = {}
    for term in proj_terms:
        proj_norms.setdefault(_norm_key(term), term)
    seen_norms: dict[str, str] = {}
    alias_owner: dict[str, str] = {}
    for sterm, sbody in shared.items():
        for al in sbody.get("aliases") or []:
            alias_owner[_norm_key(str(al))] = sterm
    for term, body in proj_terms.items():
        nk = _norm_key(term)
        if nk in shared_norms:
            findings.append(Finding("redefines-shared", term, f"cannot redefine shared AES term `{shared_norms[nk]}`"))
        elif nk in alias_owner:
            findings.append(Finding("redefines-shared", term, f"collides with shared AES alias of `{alias_owner[nk]}`"))
        elif nk in seen_norms:
            findings.append(Finding("near-duplicate", term, f"near-duplicate of project term `{seen_norms[nk]}`"))
        else:
            seen_norms[nk] = term
        _check_term_aliases(term, body.get("aliases") or [], shared_norms, proj_norms, alias_owner, findings)


def _check_ambiguous(raw_ambig: Any, all_norms: set[str], findings: list[Finding]) -> None:
    if raw_ambig is None:
        return
    if not isinstance(raw_ambig, dict):
        findings.append(Finding("bad-ambiguous", "ambiguous_words", "`ambiguous_words` must be a mapping"))
        return
    for word, entry in raw_ambig.items():
        targets = entry.get("terms") if isinstance(entry, dict) else None
        if not isinstance(targets, list) or len(targets) < 2:
            findings.append(Finding("ambiguous-underdefined", str(word), "ambiguous word must list at least two real terms"))
            continue
        for t in targets:
            if _norm_key(str(t)) not in all_norms:
                findings.append(Finding("ambiguous-unknown-term", str(word), f"ambiguous word references undefined term `{t}`"))


def _check_links_and_ambiguous(
    proj_terms: dict[str, dict[str, Any]], raw_ambig: Any, shared: dict[str, dict[str, Any]], findings: list[Finding],
) -> None:
    all_norms = {_norm_key(t) for t in shared} | {_norm_key(t) for t in proj_terms}
    for term, body in proj_terms.items():
        links = body.get("links") or []
        if not isinstance(links, list):
            findings.append(Finding("bad-links", term, "`links` must be a list of term names"))
            continue
        for target in links:
            if _norm_key(str(target)) not in all_norms:
                findings.append(Finding("broken-link", term, f"link target `{target}` is not a defined term"))
    _check_ambiguous(raw_ambig, all_norms, findings)


def _check_glossary(root: Path, cfg: SpectrumConfig) -> tuple[list[Finding], dict[str, dict[str, Any]]]:
    shared = _shared_terms()
    gpath = root / cfg.glossary_path
    if not gpath.is_file():
        return [Finding("missing-glossary", cfg.glossary_path, "glossary file not found")], shared
    data = load_glossary_raw(gpath)
    raw_terms = data.get("terms")
    if not isinstance(raw_terms, dict):
        return [Finding("bad-glossary", cfg.glossary_path, "`terms` must be a mapping")], shared
    findings: list[Finding] = []
    valid_proj: dict[str, dict[str, Any]] = {}
    for term, body in raw_terms.items():
        if parsed := _validate_term_fields(str(term), body, findings):
            valid_proj[str(term)] = parsed
    _check_collisions(valid_proj, shared, findings)
    _check_links_and_ambiguous(valid_proj, data.get("ambiguous_words"), shared, findings)
    combined = dict(shared)
    for term, body in valid_proj.items():
        combined[term] = {
            "term": term, "kind": str(body.get("kind") or ""), "definition": str(body.get("definition") or ""),
            "aliases": [str(a) for a in (body.get("aliases") or []) if isinstance(a, str)],
            "links": [str(a) for a in (body.get("links") or []) if isinstance(a, str)],
            "source": str(body.get("source") or ""), "layer": "project",
        }
    return findings, combined


def _run_check(root: Path, *, as_json: bool = False) -> int:
    cfg = load_config(root)
    if cfg.mode == "off":
        if as_json:
            print(json.dumps({"mode": "off", "skipped": True, "findings": []}, indent=2))
        else:
            print("spectrum: skipped (off)")
        return 0
    findings = _check_rungs(root, cfg)
    g_findings, combined = _check_glossary(root, cfg)
    findings.extend(g_findings)
    failed = bool(findings)
    rc = 1 if (failed and cfg.mode == "block") else 0
    if as_json:
        print(json.dumps({
            "mode": cfg.mode, "terms": len(combined),
            "findings": [{"rule": f.rule, "target": f.target, "reason": f.reason} for f in findings],
            "exit": rc,
        }, indent=2))
        return rc
    for f in findings:
        print(f"{f.rule:22s} {f.target}  ({f.reason})")
    if failed and cfg.mode == "warn":
        print("warning: semantic-spectrum found issue(s) (mode warn in lockstep.yaml); not blocking")
    print(f"RESULT spectrum findings={len(findings)} terms={len(combined)} exit={rc}")
    return rc


def _run_terms(root: Path, *, as_json: bool = False) -> int:
    cfg = load_config(root)
    _, combined = _check_glossary(root, cfg) if (root / cfg.glossary_path).is_file() else ([], _shared_terms())
    rows = [combined[k] for k in sorted(combined)]
    if as_json:
        print(json.dumps({"terms": rows}, indent=2))
        return 0
    for row in rows:
        print(f"[{row['layer']:7s}] {row['term']} ({row['kind']}): {row['definition']}")
    print(f"RESULT spectrum-terms count={len(rows)} exit=0")
    return 0


def pre_push_check(root: Path) -> int:
    """Entrypoint called by `lockstep pre-push` when `addons.semantic-spectrum` is enabled."""
    try:
        return _run_check(root, as_json=False)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


_AUTH_LEVELS = frozenset({"allowed", "conditional", "needs_brian", "blocked"})
_REPO_PATH_RE = re.compile(r"(?<![A-Za-z0-9_./-])(?:src|tests|apps|host|scripts|template|openspec|docs)/[A-Za-z0-9_./-]+")


def stamp_authority_evidence(root: Path, mat: Any, active_bnds: set[str]) -> list[str]:
    """Validate authority_matrix columns/levels/references and stamp `evidence_status` on each cell."""
    if not isinstance(mat, dict):
        return []
    actions, actors, findings = mat.get("actions") or [], mat.get("actors") or [], []
    for actor in actors:
        if not isinstance(actor, dict):
            continue
        aname, cells = str(actor.get("name") or "?"), actor.get("cells") or []
        if len(cells) != len(actions):
            findings.append(f"broken-concept-ref       authority_matrix:{aname}  ({len(cells)} cells != {len(actions)} actions)")
        for idx, cell in enumerate(cells):
            if not isinstance(cell, dict):
                continue
            lv = str(cell.get("level") or "")
            if lv not in _AUTH_LEVELS:
                findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (invalid level {lv!r})")
            bref = str(cell.get("boundary_ref") or "").strip()
            refs = _REPO_PATH_RE.findall(str(cell.get("test") or ""))
            missing = [p for p in refs if not (root / p.rstrip(".,;:)")).exists()]
            if bref and bref not in active_bnds:
                findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (boundary_ref {bref!r} not in lockstep.yaml addons.boundaries)")
            for p in missing:
                findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (referenced path {p!r} does not exist)")
            cell["evidence_status"] = "verified_ref" if ((refs or bref) and not missing and (not bref or bref in active_bnds)) else "illustrative"
    return findings


def check_concept_integrity(root: Path, data: dict[str, Any]) -> list[str]:
    """Verify referential integrity of `docs/model/concept.yaml` links, workflow lanes, and authority references."""
    findings: list[str] = []
    z_ids = {str(z.get("id") or "") for z in (data.get("zones") or []) if isinstance(z, dict) and z.get("id")}
    for z in data.get("zones") or []:
        if isinstance(z, dict):
            for lk in z.get("links") or []:
                tgt = str(lk.get("to") or "") if isinstance(lk, dict) else ""
                if tgt and z_ids and tgt not in z_ids:
                    findings.append(f"broken-concept-ref       zone:{z.get('id')}->{tgt}  (unknown target zone id)")
    wf = data.get("workflow")
    if isinstance(wf, dict):
        l_ids = {str(ln.get("id") or "") for ln in (wf.get("lanes") or []) if isinstance(ln, dict) and ln.get("id")}
        for mode in wf.get("modes") or []:
            for st in (mode.get("steps") or []) if isinstance(mode, dict) else []:
                lane = str(st.get("lane") or "") if isinstance(st, dict) else ""
                if lane and l_ids and lane not in l_ids:
                    findings.append(f"broken-concept-ref       workflow:{mode.get('id')}:{lane}  (unknown lane id)")
    active_bnds = {str(b.get("id") or "") for b in (data.get("boundaries") or []) if isinstance(b, dict) and b.get("id")}
    findings.extend(stamp_authority_evidence(root, data.get("authority_matrix"), active_bnds))
    return findings


def spec_example_diff(root: Path, base: str, statuses: dict[str, str]) -> tuple[list[dict[str, str]], int, bool]:
    """Compare base vs HEAD spec Example Tables; return `(changed_rows, unchanged_scenarios, tier1_modified_or_removed)`."""
    changed_rows: list[dict[str, str]] = []
    tier1_locked = False
    for rel in sorted(p for p in statuses if p.startswith("openspec/specs/") and p.endswith("/spec.md")):
        cap = Path(rel).parent.name
        b_map = scenario_examples_from_text(cap, git_read(root, "show", f"{base}:{rel}") or "")
        h_text = (root / rel).read_text(encoding="utf-8", errors="replace") if (root / rel).is_file() else ""
        h_map = scenario_examples_from_text(cap, h_text)
        for sid in sorted(set(b_map) | set(h_map)):
            b_by_case = {ex.case: ex for ex in b_map.get(sid, [])}
            h_by_case = {ex.case: ex for ex in h_map.get(sid, [])}
            for ex in h_map.get(sid, []):
                if ex.case not in b_by_case:
                    changed_rows.append({"status": "ADDED", "scenario": sid, "case": ex.case, "input": ex.input, "expected": ex.expected})
                elif b_by_case[ex.case] != ex:
                    tier1_locked = True
                    changed_rows.append({"status": "CHANGED", "scenario": sid, "case": ex.case, "input": ex.input, "expected": ex.expected})
            for case, ex in b_by_case.items():
                if case not in h_by_case:
                    tier1_locked = True
                    changed_rows.append({"status": "REMOVED", "scenario": sid, "case": ex.case, "input": ex.input, "expected": ex.expected})
    changed_sids = {r["scenario"] for r in changed_rows}
    return changed_rows, len(set(scenario_examples(root)) - changed_sids), tier1_locked


def _active_output_scale_check(root: Path, statuses: dict[str, str]) -> str:
    """Extract non-placeholder `## Output & Scale Check` from changed proposal.md or task-plan.md."""
    from aes_addons.plan_fidelity.plan_contract import _extract_sections, _has_meaningful_body
    cands = [p for p in sorted(statuses) if p.startswith("openspec/changes/") and not p.startswith("openspec/changes/archive/") and p.endswith("/proposal.md")]
    if "docs/planning/task-plan.md" in statuses:
        cands.append("docs/planning/task-plan.md")
    for rel in cands:
        if not (fp := root / rel).is_file(): continue
        body = _extract_sections(fp.read_text(encoding="utf-8", errors="replace")).get("output & scale check", "")
        if _has_meaningful_body(body):
            return body
    return ""


def render_examples_and_output_sections(
    root: Path, statuses: dict[str, str], rows: list[dict[str, str]], unchanged: int,
) -> tuple[list[str], str]:
    """Render deterministic `## Approved Spec Examples` and `## Output & Scale Check` Markdown sections + summary bullet."""
    lines, bullet = [], ""
    if rows or unchanged:
        lines += ["## Approved Spec Examples", ""]
        if rows:
            esc = lambda s: s.replace("|", "\\|")
            lines += ["| Change | Scenario | Case | Input | Approved Expected |", "| --- | --- | --- | --- | --- |"]
            lines += [f"| {r['status']} | `{r['scenario']}` | {esc(r['case'])} | `{esc(r['input'])}` | `{esc(r['expected'])}` |" for r in rows]
            parts = [f"{n} {k.lower()}" for k in ("ADDED", "CHANGED", "REMOVED") if (n := sum(1 for r in rows if r["status"] == k))]
            bullet = f"{', '.join(parts)} literal spec example row(s) — verify exact input/output expectations below."
        if unchanged:
            lines += ([""] if rows else []) + [f"*{unchanged} existing example scenario(s) unchanged.*"]
        lines.append("")
    if scale_body := _active_output_scale_check(root, statuses):
        lines += ["## Output & Scale Check", "", scale_body, ""]
    return lines, bullet


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `lockstep spectrum <check|terms>`."""
    ap = argparse.ArgumentParser(prog="lockstep spectrum", description="Validate declared Semantic Spectrum rungs and two-layer glossary.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cname, help_txt in (("check", "Validate declared spectrum rungs and project glossary"),
                            ("terms", "List combined shared AES and project glossary terms")):
        p = sub.add_parser(cname, help=help_txt)
        p.add_argument("--repo", type=Path, default=Path.cwd())
        p.add_argument("--json", action="store_true", dest="as_json")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    try:
        return _run_check(args.repo, as_json=args.as_json) if args.cmd == "check" else _run_terms(args.repo, as_json=args.as_json)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
