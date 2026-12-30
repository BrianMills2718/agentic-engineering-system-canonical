"""Whole-repository plain-English Concept & Architecture page (`docs/generated/concept.md`).

Status: Active opt-in add-on (`addons.concept-page`, default `off`, `block` on canonical); projects a single plain-English Concept & Architecture page from `GOAL.md`, top-level `model.c4`, `glossary.yaml`, `openspec/specs/`, `addons.boundaries`, `DECISIONS.md`, and `open-questions.json`, and blocks stale or missing pages in `pre-push`.

Implements: concept-page/render-a-plain-english-whole-repo-concept-and-architecture-page
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

from aes_addons.semantic_spectrum.semantic_spectrum import load_addon_section, load_glossary_raw
from lockstep.contracts import first_sentence
from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.markdown_io import extract_purpose

_TOP_ELEM_RE = re.compile(r"^  ([A-Za-z_]\w*)\s*=\s*(?:package|component|container|system|element)\s+['\"]([^'\"]+)['\"]")
_REL_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*->\s*([A-Za-z_]\w*)(?:\s+['\"]([^'\"]*)['\"])?")
_DECISION_HEAD_RE = re.compile(r"^#{2,3}\s+(20\d{2}-\d{2}-\d{2}\s+—\s+.+?)\s*$")


@dataclass(frozen=True)
class ConceptConfig:
    mode: str
    output: str


def load_config(root: Path) -> ConceptConfig:
    """Load and validate `addons.concept-page` from `lockstep.yaml` (default `mode: off`)."""
    mode, sec = load_addon_section(root, "concept-page", "concept_page", {"mode", "output"})
    if not sec:
        return ConceptConfig("off", "docs/generated/concept.md")
    out = str(sec.get("output") or "docs/generated/concept.md").strip()
    if not out:
        raise ValueError("addons.concept-page.output must be non-empty")
    return ConceptConfig(mode, out)


def _plain_inline(text: str) -> str:
    """Unwrap relative Markdown links `[label](path)` to plain text so relocated summaries never emit broken links."""
    return re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", text).strip()


def _extract_goal_sections(root: Path) -> tuple[str, list[str]]:
    goal = root / "docs" / "GOAL.md"
    if not goal.is_file():
        return "", []
    text = goal.read_text(encoding="utf-8", errors="replace")
    purpose = extract_purpose(text)
    if not purpose:
        for para in re.split(r"\r?\n\r?\n", text):
            cleaned = para.strip()
            if cleaned and not cleaned.startswith(("#", "---", ">", "|", "-")):
                purpose = first_sentence(cleaned)
                break
    non_goals: list[str] = []
    in_ng = False
    for raw in text.splitlines():
        line = raw.strip()
        if re.match(r"^#{1,3}\s+.*(?:Non-Goal|Out of Scope)", line, re.IGNORECASE):
            in_ng = True
            continue
        if in_ng and line.startswith("#"):
            break
        if in_ng and line.startswith(("- ", "* ")):
            non_goals.append(_plain_inline(line[2:].strip()))
    return _plain_inline(purpose), non_goals[:8]


def _format_c4_edge(src: str, dst: str, label: str) -> str:
    safe_lbl = label.replace('"', "'")
    return f'  {src} -->|"{safe_lbl}"| {dst}' if safe_lbl else f"  {src} --> {dst}"


def _render_top_level_c4_mermaid(root: Path) -> list[str]:
    c4_path = root / "docs" / "architecture" / "model.c4"
    if not c4_path.is_file():
        return []
    nodes: dict[str, str] = {}
    edges: list[tuple[str, str, str]] = []
    for raw in c4_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if m := _TOP_ELEM_RE.match(raw):
            nodes[m.group(1)] = m.group(2)
        elif m := _REL_RE.match(raw):
            src, dst, label = m.group(1), m.group(2), (m.group(3) or "").strip()
            if src in nodes and dst in nodes and src != dst:
                edges.append((src, dst, label))
    if not nodes:
        return []
    unique_edges = list(dict.fromkeys(edges))
    return [
        "```mermaid",
        "flowchart LR",
        *[f'  {nid}["{label.replace(chr(34), chr(39))}"]' for nid, label in nodes.items()],
        *[_format_c4_edge(src, dst, label) for src, dst, label in unique_edges],
        "```",
    ]


def _extract_glossary_rows(root: Path) -> list[tuple[str, str]]:
    gpath = root / "docs" / "model" / "glossary.yaml"
    if not gpath.is_file():
        return []
    try:
        raw = load_glossary_raw(gpath)
    except (OSError, ValueError):
        return []
    terms = raw.get("terms")
    if not isinstance(terms, list):
        return []
    rows: list[tuple[str, str]] = []
    for item in terms[:20]:
        if isinstance(item, dict) and item.get("term") and item.get("definition"):
            rows.append((str(item["term"]).strip(), first_sentence(str(item["definition"]).strip())))
    return rows


def _extract_capabilities(root: Path) -> list[tuple[str, str]]:
    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return []
    items: list[tuple[str, str]] = []
    for spec in sorted(specs_dir.glob("*/spec.md")):
        cap = spec.parent.name
        text = spec.read_text(encoding="utf-8", errors="replace")
        purpose = extract_purpose(text) or "Governed behavior capability."
        items.append((cap, first_sentence(purpose)))
    return items


def _extract_boundaries(root: Path) -> list[tuple[str, str, list[str]]]:
    try:
        cfg = load_lockstep_yaml(root) or {}
    except (OSError, ValueError):
        return []
    addons = cfg.get("addons") if isinstance(cfg, dict) else None
    sec = addons.get("boundaries") if isinstance(addons, dict) else None
    rules = sec.get("rules") if isinstance(sec, dict) else None
    if not isinstance(rules, list):
        return []
    out: list[tuple[str, str, list[str]]] = []
    for r in rules:
        if isinstance(r, dict) and r.get("id"):
            allowed = [str(a) for a in (r.get("allowed") or [])]
            out.append((str(r["id"]), str(r.get("description") or r.get("pattern") or ""), allowed))
    return out


def _extract_decisions_and_questions(root: Path) -> tuple[list[str], list[tuple[str, str, str]]]:
    decisions: list[str] = []
    dpath = root / "docs" / "decisions" / "DECISIONS.md"
    if dpath.is_file():
        for line in dpath.read_text(encoding="utf-8", errors="replace").splitlines():
            if m := _DECISION_HEAD_RE.match(line):
                decisions.append(m.group(1).strip())
    questions: list[tuple[str, str, str]] = []
    qpath = root / "docs" / "planning" / "open-questions.json"
    if qpath.is_file():
        try:
            data = json.loads(qpath.read_text(encoding="utf-8"))
            for q in data.get("questions") or []:
                if isinstance(q, dict) and str(q.get("status") or "").lower() == "open":
                    questions.append((str(q.get("id") or "?"), str(q.get("owner") or "?"), str(q.get("short") or "")))
        except (OSError, ValueError):
            pass
    return decisions[:10], questions


def _format_capabilities_section(caps: list[tuple[str, str]], boundaries: list[tuple[str, str, list[str]]]) -> list[str]:
    lines = ["", "## 4. Capabilities & Hard Boundaries", ""]
    if caps:
        lines += ["**Governed capabilities (`openspec/specs/`):**", *[f"- **`{c}`**: {d}" for c, d in caps]]
    else:
        lines.append("_No `openspec/specs/*/spec.md` capabilities declared yet._")
    if boundaries:
        lines += [
            "",
            "**Enforced conceptual boundaries (`addons.boundaries`):**",
            *[f"- **`{bid}`**: {desc} (allowed only in: {', '.join(f'`{a}`' for a in allowed) or 'none'})"
              for bid, desc, allowed in boundaries],
        ]
    return lines


def _format_decisions_section(decisions: list[str], questions: list[tuple[str, str, str]]) -> list[str]:
    lines = ["", "## 5. Accepted Decisions & Open Questions", ""]
    lines += (
        ["**Recent accepted decisions (`docs/decisions/DECISIONS.md`):**", *[f"- {d}" for d in decisions]]
        if decisions else ["_No dated decisions recorded in `docs/decisions/DECISIONS.md` yet._"]
    )
    lines.append("")
    lines += (
        [f"**Open questions ({len(questions)}):**", *[f"- **`{qid}`** *(owner: {owner})*: {short}" for qid, owner, short in questions]]
        if questions else ["**Open questions:** None."]
    )
    lines.append("")
    return lines


def _repo_display_name(root: Path) -> str:
    """Resolve a worktree-invariant repository name from `origin` URL when available, else folder name."""
    url = (git_read(root, "remote", "get-url", "origin") or "").strip().rstrip("/")
    if url:
        tail = url.rsplit("/", 1)[-1].rsplit(":", 1)[-1]
        if tail.endswith(".git"):
            tail = tail[:-4]
        if tail:
            return tail
    return root.resolve().name


def render_markdown(root: Path) -> str:
    """Build the deterministic whole-repo Concept & Architecture Markdown document."""
    purpose, non_goals = _extract_goal_sections(root)
    mermaid = _render_top_level_c4_mermaid(root)
    glossary = _extract_glossary_rows(root)
    lines = [
        f"# Concept & Architecture — {_repo_display_name(root)}",
        "",
        "<!-- generated by `lockstep concept render`; do not edit by hand -->",
        "",
        "A whole-repository conceptual view projected from normative files so you can review what this system is, "
        "what boundaries it enforces, and what decisions remain open in ~3 minutes.",
        "",
        "## 1. Purpose & Non-Goals",
        "",
        purpose or "_No `docs/GOAL.md` purpose recorded yet._",
        *(["", "**Explicit non-goals / out of scope:**", *[f"- {item}" for item in non_goals]] if non_goals else []),
        "",
        "## 2. Conceptual Architecture",
        "",
        *(mermaid or ["_No top-level `docs/architecture/model.c4` conceptual nodes found._"]),
    ]
    if glossary:
        lines += ["", "## 3. Key Domain Terms", "", "| Term | Meaning |", "|---|---|",
                  *[f"| `{t}` | {d.replace('|', '/')} |" for t, d in glossary]]
    lines += _format_capabilities_section(_extract_capabilities(root), _extract_boundaries(root))
    lines += _format_decisions_section(*_extract_decisions_and_questions(root))
    return "\n".join(lines)


def write_concept_page(root: Path, output_rel: str) -> Path:
    """Render and write `output_rel` cleanly with LF line endings."""
    out = root / output_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(root), encoding="utf-8", newline="\n")
    return out


def check_concept_page(root: Path, output_rel: str) -> list[str]:
    """Return findings if `output_rel` is missing or differs from freshly rendered output."""
    out = root / output_rel
    expected = render_markdown(root)
    if not out.is_file():
        return [f"missing-concept-page     {output_rel}  (run `lockstep concept render`)"]
    actual = out.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    return [] if actual == expected else [
        f"stale-concept-page       {output_rel}  (out of date with normative sources; run `lockstep concept render`)"
    ]


def _run_concept_check(root: Path, cfg: ConceptConfig) -> int:
    findings = check_concept_page(root, cfg.output)
    for line in findings:
        print(line)
    rc = 1 if (findings and cfg.mode == "block") else 0
    print(f"RESULT concept findings={len(findings)} exit={rc}")
    return rc


def pre_push_check(root: Path) -> int:
    """Run `addons.concept-page` freshness check during `lockstep pre-push`."""
    try:
        cfg = load_config(root)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr); return 2
    return 0 if cfg.mode == "off" else _run_concept_check(root, cfg)


def main(argv: list[str]) -> int:
    """CLI entrypoint for `lockstep concept render|check [--repo PATH]`."""
    ap = argparse.ArgumentParser(prog="lockstep concept", description="Render or check Concept & Architecture page")
    ap.add_argument("action", choices=("render", "check"))
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    try:
        ns = ap.parse_args(argv)
        cfg = load_config(ns.repo)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr); return 2
    if ns.action == "render":
        write_concept_page(ns.repo, cfg.output)
        print(f"wrote {cfg.output}\nRESULT concept-render output={cfg.output} exit=0")
        return 0
    if cfg.mode == "off":
        print("concept: skipped (off)"); return 0
    return _run_concept_check(ns.repo, cfg)
