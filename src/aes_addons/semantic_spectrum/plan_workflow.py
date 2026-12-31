"""Unified AES planning entrypoint (`lockstep planning status|check`) across spectrum, plan-fidelity, and plan-review.

Status: Active opt-in add-on CLI (`lockstep planning status|check`, emitting clean JSON on `--json` errors) and automatic add-on projection refresher (`refresh_addon_projections` resolving `default_merge_base` cleanly instead of hardcoding `origin/main` so local-only repos never emit `PostToolUse` errors); evaluates offline `require_plan_lines` even when LLM `plan-fidelity` is `off`.

Implements: plan-workflow/unified-planning-entrypoint-reports-ordered-next-steps-and-runs-active-planning-gates-offline
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from aes_addons.plan_fidelity.plan_contract import (
    FidelityError,
    authored_added_lines,
    branch_changed_files,
    find_active_plans,
    is_excluded,
    load_config as load_fidelity_config,
    validate_plan_text,
)
from aes_addons.semantic_spectrum.concept_page import (
    _json_output_rel,
    load_config as load_concept_config,
    render_concept_data,
    render_markdown_from_data,
)
from aes_addons.semantic_spectrum.plan_review import (
    _evaluate as eval_plan_review,
    _resolve_base,
    load_config as load_review_config,
)
from aes_addons.semantic_spectrum.semantic_spectrum import (
    _check_glossary,
    _check_rungs,
    load_config as load_spectrum_config,
)
from lockstep.plumbing.git_io import default_merge_base
from lockstep.plumbing.side_file import guard_feature_mode, load_side_file


def _inspect_normative(root: Path, glossary_rel: str) -> dict[str, dict[str, Any]]:
    has_goal = (root / "docs" / "GOAL.md").is_file()
    legacy_goal = "docs/architecture/GOAL.md" if not has_goal and (root / "docs" / "architecture" / "GOAL.md").is_file() else None
    has_dec = (root / "docs" / "decisions" / "DECISIONS.md").is_file()
    legacy_adrs = sorted((root / "docs" / "decisions").glob("[0-9]*.md")) if not has_dec and (root / "docs" / "decisions").is_dir() else []
    specs_dir = root / "openspec" / "specs"
    has_specs = specs_dir.is_dir() and any(specs_dir.glob("*/spec.md"))
    return {
        "goal": {"path": "docs/GOAL.md", "present": has_goal, "legacy": legacy_goal},
        "architecture": {"path": "docs/architecture/model.c4", "present": (root / "docs" / "architecture" / "model.c4").is_file(), "legacy": None},
        "glossary": {"path": glossary_rel, "present": (root / glossary_rel).is_file(), "legacy": None},
        "decisions": {"path": "docs/decisions/DECISIONS.md", "present": has_dec, "legacy": f"{len(legacy_adrs)} numbered ADR(s)" if legacy_adrs else None},
        "specs": {"path": "openspec/specs/", "present": has_specs, "legacy": None},
    }


def _eval_spectrum(root: Path) -> dict[str, Any]:
    cfg = load_spectrum_config(root)
    if cfg.mode == "off":
        return {"mode": "off", "glossary": cfg.glossary_path, "findings": []}
    findings = [*_check_rungs(root, cfg), *_check_glossary(root, cfg)[0]]
    return {
        "mode": cfg.mode,
        "glossary": cfg.glossary_path,
        "findings": [{"gate": "semantic-spectrum", "mode": cfg.mode, "rule": f.rule, "target": f.target, "reason": f.reason} for f in findings],
    }


def _eval_fidelity(root: Path, resolved_base: str) -> dict[str, Any]:
    cfg = load_fidelity_config(root)
    if cfg.mode == "off" and not cfg.require_plan and cfg.require_plan_lines <= 0:
        return {"mode": "off", "triggered": False, "findings": []}
    changed = branch_changed_files(root, resolved_base)
    authored = [p for p in changed if not is_excluded(p, cfg.exclude_globs)]
    added = authored_added_lines(root, resolved_base, authored)
    triggered = cfg.require_plan or (cfg.require_plan_lines > 0 and added >= cfg.require_plan_lines)
    if not triggered:
        return {"mode": cfg.mode, "triggered": False, "added_lines": added, "findings": []}
    eff_mode = "block" if cfg.mode == "off" else cfg.mode
    active = find_active_plans(root, changed, cfg)
    findings: list[dict[str, str]] = []
    if not active:
        findings.append({
            "gate": "plan-fidelity", "mode": eff_mode, "rule": "missing-plan", "target": cfg.plan_file,
            "reason": f"no active branch plan ({cfg.plan_file} or openspec/changes/*/proposal.md); run `uv run lockstep plan-fidelity init --ask \"...\"`",
        })
    else:
        for rel in active:
            for err in validate_plan_text(rel, (root / rel).read_text(encoding="utf-8", errors="replace"), require_failure_modes=cfg.require_failure_modes):
                findings.append({"gate": "plan-fidelity", "mode": eff_mode, "rule": "invalid-plan", "target": rel, "reason": err})
    return {"mode": eff_mode, "triggered": True, "added_lines": added, "findings": findings}


def _build_next_steps(
    norm: dict[str, dict[str, Any]], active_gates: list[str], blocking: list[dict[str, str]],
    warnings: list[dict[str, str]], review_ev: dict[str, Any],
) -> list[str]:
    steps: list[str] = []
    if not active_gates:
        steps.append("Enable planning gates in lockstep.yaml (`addons.semantic-spectrum: {mode: block}`, `addons.plan-review: {mode: block}`).")
    for key in ("goal", "glossary", "architecture", "decisions", "specs"):
        info = norm[key]
        if not info["present"]:
            note = f" (found legacy {info['legacy']})" if info["legacy"] else ""
            steps.append(f"Add missing normative home `{info['path']}`{note}.")
    seen_rules: set[str] = set()
    for item in (*blocking, *warnings):
        rule = item["rule"]
        if rule in seen_rules:
            continue
        seen_rules.add(rule)
        if rule == "stale-review-packet":
            steps.append(f"Refresh `{review_ev.get('output', 'docs/generated/plan-review.md')}` via `uv run lockstep planning check --render`.")
        elif rule == "missing-human-approval":
            steps.append("Get stakeholder sign-off and record `Source: <owner>, <date>: ...` in the changed spec or `docs/decisions/DECISIONS.md`.")
        elif rule == "missing-agent-call":
            steps.append("Record a reversible `Agent call:` (`confidence`, `reversible: true`, `reason`) in `docs/planning/task-plan.md` or `docs/decisions/DECISIONS.md`.")
        else:
            steps.append(f"[{item['gate']}/{item['mode']}] Fix `{rule}` on `{item['target']}`: {item['reason']}")
    return steps


def evaluate_planning(root: Path, base_ref: str, *, render: bool = False) -> dict[str, Any]:
    """Evaluate normative readiness and all enabled planning gates offline; fail closed on invalid config/base."""
    root = root.resolve()
    resolved_base = _resolve_base(root, base_ref)
    side = load_side_file(root)
    spec_first_mode = guard_feature_mode(side, "spec_first")
    sp_ev = _eval_spectrum(root)
    fi_ev = _eval_fidelity(root, resolved_base)
    rv_cfg = load_review_config(root)
    rv_ev = eval_plan_review(root, base_ref)
    rendered = False
    if render and rv_ev.get("triggered") and not rv_ev.get("skipped"):
        out_path = root / rv_ev["output"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rv_ev["packet"], encoding="utf-8", newline="\n")
        rendered = True
        rv_ev = eval_plan_review(root, base_ref)
    rv_findings = [
        {"gate": "plan-review", "mode": rv_cfg.mode, "rule": f["rule"], "target": f["target"], "reason": f["reason"]}
        for f in rv_ev.get("findings", [])
    ]
    all_findings = [*sp_ev["findings"], *fi_ev["findings"], *rv_findings]
    blocking = [f for f in all_findings if f["mode"] == "block"]
    warnings = [f for f in all_findings if f["mode"] == "warn"]
    active_gates = [
        name for name, mode in (
            ("semantic-spectrum", sp_ev["mode"]),
            ("plan-fidelity", fi_ev["mode"]),
            ("plan-review", rv_cfg.mode),
            ("guard.spec_first", spec_first_mode),
        ) if mode != "off"
    ]
    norm = _inspect_normative(root, sp_ev["glossary"])
    next_steps = _build_next_steps(norm, active_gates, blocking, warnings, rv_ev)
    return {
        "base": base_ref,
        "resolved_base": resolved_base,
        "tier": int(rv_ev.get("tier", 0)),
        "triggered": bool(rv_ev.get("triggered", False)),
        "authority": rv_ev.get("authority", "Tier 0 — no review required"),
        "rendered": rendered,
        "output": rv_ev.get("output", rv_cfg.output),
        "active_gates": active_gates,
        "normative": norm,
        "blocking": blocking,
        "warnings": warnings,
        "next_steps": next_steps,
    }


def _cmd_status(root: Path, base_ref: str, *, as_json: bool) -> int:
    ev = evaluate_planning(root, base_ref, render=False)
    if as_json:
        print(json.dumps(ev | {"exit": 0}, indent=2))
        return 0
    gates_str = ", ".join(ev["active_gates"]) if ev["active_gates"] else "none"
    print(f"AES planning status (tier={ev['tier']}; authority: {ev['authority']}; active gates: {gates_str})")
    if ev["next_steps"]:
        print("Next steps:")
        for idx, step in enumerate(ev["next_steps"], 1):
            print(f"  {idx}. {step}")
    else:
        print("Ready to code: Tier 0 small change or all active planning gates satisfied.")
    print(f"RESULT planning-status tier={ev['tier']} active_gates={len(ev['active_gates'])} next_steps={len(ev['next_steps'])} exit=0")
    return 0


def _cmd_check(root: Path, base_ref: str, *, render: bool, as_json: bool) -> int:
    ev = evaluate_planning(root, base_ref, render=render)
    rc = 1 if ev["blocking"] else 0
    if as_json:
        print(json.dumps(ev | {"exit": rc}, indent=2))
        return rc
    if ev["rendered"]:
        print(f"rendered {ev['output']}")
    for item in ev["blocking"]:
        print(f"BLOCK [{item['gate']}] {item['rule']:22s} {item['target']}  ({item['reason']})")
    for item in ev["warnings"]:
        print(f"WARN  [{item['gate']}] {item['rule']:22s} {item['target']}  ({item['reason']})")
    print(f"RESULT planning-check tier={ev['tier']} blocking={len(ev['blocking'])} warnings={len(ev['warnings'])} rendered={int(ev['rendered'])} exit={rc}")
    return rc


def addon_projections_enabled(root: Path) -> bool:
    """True when `addons.concept-page` or `addons.plan-review` is enabled (`warn` or `block`) in `lockstep.yaml`."""
    for loader in (load_concept_config, load_review_config):
        try:
            if loader(root).mode != "off":
                return True
        except (OSError, ValueError):
            continue
    return False


def refresh_addon_projections(root: Path) -> tuple[list[str], list[str]]:
    """Regenerate enabled `concept-page` and `plan-review` projections when stale; return `(rewritten, errors)`."""
    rewritten: list[str] = []
    errors: list[str] = []
    try:
        c_cfg = load_concept_config(root)
        if c_cfg.mode != "off":
            data = render_concept_data(root)
            targets = [
                (c_cfg.output, render_markdown_from_data(data)),
                (_json_output_rel(c_cfg.output), json.dumps(data, indent=2, ensure_ascii=False) + "\n"),
            ]
            for rel, expected in targets:
                out = root / rel
                cur = out.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") if out.is_file() else None
                if cur != expected:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(expected, encoding="utf-8", newline="\n")
                    rewritten.append(rel)
    except (OSError, ValueError) as err:
        errors.append(f"concept-page: {err}")
    try:
        rv_cfg = load_review_config(root)
        if rv_cfg.mode != "off" and (root / ".git").exists() and (base := default_merge_base(root, "HEAD")):
            ev = eval_plan_review(root, base)
            if ev.get("triggered") and ev.get("stale") and ev.get("packet"):
                out = root / ev["output"]
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(ev["packet"], encoding="utf-8", newline="\n")
                rewritten.append(str(ev["output"]))
    except (OSError, ValueError) as err:
        errors.append(f"plan-review: {err}")
    return rewritten, errors


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `lockstep planning <status|check>`."""
    ap = argparse.ArgumentParser(prog="lockstep planning", description="Inspect AES planning readiness and run active planning gates.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_st = sub.add_parser("status", help="Show active planning gates, missing normative homes, and ordered next steps")
    p_st.add_argument("--repo", type=Path, default=Path.cwd())
    p_st.add_argument("--base", default="origin/main")
    p_st.add_argument("--json", action="store_true", dest="as_json")
    p_ck = sub.add_parser("check", help="Run all active planning gates (spectrum, offline plan-fidelity, plan-review)")
    p_ck.add_argument("--repo", type=Path, default=Path.cwd())
    p_ck.add_argument("--base", default="origin/main")
    p_ck.add_argument("--render", action="store_true", help="Refresh docs/generated/plan-review.md before checking")
    p_ck.add_argument("--json", action="store_true", dest="as_json")
    try:
        ns = ap.parse_args(argv)
    except SystemExit as err:
        return int(err.code or 0) if isinstance(err.code, int) else 2
    try:
        return _cmd_status(ns.repo, ns.base, as_json=ns.as_json) if ns.cmd == "status" else _cmd_check(ns.repo, ns.base, render=ns.render, as_json=ns.as_json)
    except (ValueError, FidelityError, OSError) as err:
        if ns.as_json:
            print(json.dumps({"error": str(err), "exit": 2}, indent=2))
        else:
            print(f"error: {err}", file=sys.stderr)
        return 2
