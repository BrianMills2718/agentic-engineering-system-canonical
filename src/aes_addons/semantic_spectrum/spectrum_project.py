"""Upward Semantic Spectrum extractor/verifier and Concept grounding/C4-zone projector (strict leaf module).

Status: Active opt-in add-on leaf (`src/aes_addons/semantic_spectrum/spectrum_project.py`); provides the unified quote- and brace-aware LikeC4 parser (`parse_c4`), extracts and verifies all 11 Semantic Spectrum rungs from formal Lockstep artifacts plus explicit repo-declared `sources:` (failing closed on empty explicit sources, scanning SQL only in non-docstring Python literals), renders the Concept Semantic Spectrum ladder, auto-projects `model.c4`-linked zones, enforces `not_applicable` justifications for empty structural Concept sections, and verifies typed authority grounding.

Implements: spectrum-project/extract-and-verify-all-eleven-semantic-spectrum-rungs-from-authoritative-sources
Implements: spectrum-project/ground-concept-authority-matrix-cells-and-project-model-c4-linked-zones-without-drift
"""

from __future__ import annotations

import ast
from pathlib import Path
import re
import tomllib
from typing import Any

from lockstep.contracts import first_sentence
from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.openspec_io import implementers, read_plan, scenario_examples

RUNG_TITLES: dict[str, str] = {
    "glossary": "Glossary", "kinds": "Kinds", "domain_model": "Domain Model", "schema": "Schema",
    "rules": "Rules & Policies", "instances": "Concrete Instances", "architecture": "Architecture",
    "behavior_models": "Behavior Models", "interface_contracts": "Interface Contracts",
    "executable_specs": "Executable Specs", "simulation": "Simulation / Evals",
}
_SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build", "worktrees"})
_ELEM_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s+(['\"])(.*?)\3")
_SPEC_ELEM_RE = re.compile(r"\belement\s+([A-Za-z_]\w*)\b")
_DESC_RE = re.compile(r"^\s*description\s+(['\"])(.*?)\1")
_REL_RE = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*->\s*([A-Za-z_][\w.]*)(?:\s+(['\"])(.*?)\3)?")
_VIEW_RE = re.compile(r"^\s*view\s+([A-Za-z_]\w*)\b")
_TITLE_RE = re.compile(r"\btitle\s+(['\"])(.*?)\1")
_INCLUDE_RE = re.compile(r"\binclude\s+(.+?)(?=\s+(?:title|autoLayout|style|description)\b|$)")
_LAYOUT_RE = re.compile(r"\bautoLayout\s+([A-Za-z]+)")
_SQL_TABLE_RE = re.compile(r"(?i)\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?([A-Za-z_][\w.]*)[`\"']?")
_SQL_TRIGGER_RE = re.compile(r"(?i)\bCREATE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?([A-Za-z_][\w.]*)[`\"']?")
_MMD_BEHAVIOR_RE = re.compile(r"(?im)^\s*(stateDiagram(?:-v2)?|sequenceDiagram)\b")
_AUTH_LEVELS = frozenset({"allowed", "conditional", "needs_brian", "blocked"})


def _normalize_c4(text: str) -> list[str]:
    """Strip `//` and `/* ... */` comments outside quotes and split `{`/`}` onto clean statement boundaries."""
    out: list[str] = []
    i, n, q = 0, len(text), ""
    while i < n:
        ch, nxt = text[i], text[i : i + 2]
        if q:
            if ch == "\\" and i + 1 < n: out.append(text[i : i + 2]); i += 2; continue
            if ch == q: q = ""
            out.append(ch); i += 1; continue
        if ch in "'\"": q = ch; out.append(ch); i += 1
        elif nxt == "//": i = text.find("\n", i); i = n if i < 0 else i
        elif nxt == "/*": end = text.find("*/", i + 2); i = n if end < 0 else end + 2
        elif ch == "{": out.append(" {\n"); i += 1
        elif ch == "}": out.append("\n}\n"); i += 1
        else: out.append(ch); i += 1
    return [ln.strip() for ln in "".join(out).splitlines() if ln.strip()]


def _c4_step_model(ln: str, opens: int, depth: int, stack: list[tuple[str, int]],
                   nodes: dict[str, dict[str, str]], edges: list[tuple[str, str, str]]) -> None:
    if m := _ELEM_RE.match(ln):
        parent = stack[-1][0] if stack else ""
        qid = f"{parent}.{m.group(1)}" if parent else m.group(1)
        nodes[qid] = {"id": qid, "label": m.group(4).strip(), "kind": m.group(2), "explain": "", "parent": parent}
        if opens: stack.append((qid, depth + opens))
    elif (m := _DESC_RE.match(ln)) and stack: nodes[stack[-1][0]]["explain"] = m.group(2).strip()
    elif m := _REL_RE.match(ln): edges.append((m.group(1), m.group(2), (m.group(4) or "").strip()))


def _c4_step_views(ln: str, opens: int, depth: int, cur: dict[str, Any] | None, cur_depth: int,
                   views: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, int]:
    if cur is None and (m := _VIEW_RE.match(ln)):
        return {"id": m.group(1), "title": m.group(1).replace("_", " ").title(), "includes": [], "direction": "RIGHT"}, depth + opens
    if cur is not None:
        if m := _TITLE_RE.search(ln): cur["title"] = m.group(2).strip()
        if m := _INCLUDE_RE.search(ln): cur["includes"].extend(tok.strip() for tok in m.group(1).split(",") if tok.strip())
        if m := _LAYOUT_RE.search(ln): cur["direction"] = "DOWN" if m.group(1).lower() == "topbottom" else "RIGHT"
    return cur, cur_depth


def _c4_step_block(mode: str, ln: str, opens: int, depth: int, stack: list[tuple[str, int]],
                   nodes: dict[str, dict[str, str]], edges: list[tuple[str, str, str]], spec_kinds: list[str],
                   cur_view: dict[str, Any] | None, cur_vdepth: int, views: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, int]:
    if mode == "specification":
        spec_kinds.extend(k for k in _SPEC_ELEM_RE.findall(ln) if k not in spec_kinds)
    elif mode == "model": _c4_step_model(ln, opens, depth, stack, nodes, edges)
    elif mode == "views": return _c4_step_views(ln, opens, depth, cur_view, cur_vdepth, views)
    return cur_view, cur_vdepth


def parse_c4(text: str) -> tuple[dict[str, dict[str, str]], list[tuple[str, str, str]], list[str], list[dict[str, Any]]]:
    """Unified quote- and brace-aware LikeC4 parser returning `(nodes, edges, spec_kinds, views)`."""
    nodes: dict[str, dict[str, str]] = {}; edges: list[tuple[str, str, str]] = []; spec_kinds: list[str] = []
    views: list[dict[str, Any]] = []; stack: list[tuple[str, int]] = []
    mode, depth, cur_view, cur_vdepth = "", 0, None, 0
    for ln in _normalize_c4(text):
        opens, closes = int(ln.endswith("{")), int(ln == "}")
        if not mode:
            head = ln[:-1].strip() if opens else ln
            if opens and head in ("specification", "model", "views"): mode, depth = head, 1
            continue
        cur_view, cur_vdepth = _c4_step_block(mode, ln, opens, depth, stack, nodes, edges, spec_kinds, cur_view, cur_vdepth, views)
        depth += opens - closes
        while stack and depth < stack[-1][1]: stack.pop()
        if cur_view is not None and depth < cur_vdepth: views.append(cur_view); cur_view = None
        if depth <= 0: mode, stack, cur_view = "", [], None
    return nodes, edges, spec_kinds, views


def parse_c4_model(lines: list[str]) -> tuple[dict[str, dict[str, str]], list[tuple[str, str, str]], list[str]]:
    """Parse LikeC4 `specification { element ... }` kinds plus nested `model {}` nodes and edges."""
    return parse_c4("\n".join(lines))[:3]

def _iter_files(root: Path, globs: tuple[str, ...]) -> list[Path]:
    seen, out = set(), []
    for pat in globs:
        for p in sorted(root.glob(pat)):
            if not p.is_file(): continue
            rel = p.relative_to(root).as_posix()
            if rel not in seen and not _SKIP_DIRS.intersection(p.relative_to(root).parts[:-1]): seen.add(rel); out.append(p)
    return out
def _resolve_explicit_sources(root: Path, patterns: tuple[str, ...]) -> tuple[list[Path], list[str]]:
    found, missing, seen = [], [], set()
    for pat in patterns:
        matches = sorted(root.glob(pat)) if any(c in pat for c in "*?[") else ([root / pat] if (root / pat).exists() else [])
        files = [fp for m in matches for fp in ([m] if m.is_file() else (sorted(p for p in m.rglob("*") if p.is_file() and not _SKIP_DIRS.intersection(p.relative_to(root).parts[:-1])) if m.is_dir() else []))]
        if not files: missing.append(pat)
        for fp in files:
            rel = fp.relative_to(root).as_posix()
            if rel not in seen: seen.add(rel); found.append(fp)
    return found, missing
def _parse_py_ast(path: Path) -> ast.Module | None:
    try: return ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError): return None
def _node_name(expr: ast.expr) -> str:
    return _node_name(expr.func) if isinstance(expr, ast.Call) else (expr.id if isinstance(expr, ast.Name) else (expr.attr if isinstance(expr, ast.Attribute) else ""))
def _model_kind(node: ast.ClassDef) -> str | None:
    return "dataclass" if any(_node_name(d) == "dataclass" for d in node.decorator_list) else next((b for b in (_node_name(x) for x in node.bases) if b in {"TypedDict", "NamedTuple", "BaseModel"}), None)
def _toml_key_paths(data: dict[str, Any], prefix: str = "") -> list[str]:
    """Return section/key paths only (NEVER raw values, preventing secret leaks into committed docs)."""
    return [k for key, v in sorted(data.items()) for k in (_toml_key_paths(v, f"{prefix}.{key}" if prefix else str(key)) if isinstance(v, dict) and v else [f"{prefix}.{key}" if prefix else str(key)])]

def _extract_glossary(root: Path, glossary_rel: str, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs: list[str] = []
    for fp in (explicit or ([root / glossary_rel] if (root / glossary_rel).is_file() else [])):
        rel = fp.relative_to(root).as_posix()
        try: terms = parse_yaml_mapping(fp.read_text(encoding="utf-8"), rel, error_cls=ValueError).get("terms")
        except (OSError, ValueError): continue
        if isinstance(terms, dict) and terms:
            srcs.append(rel)
            items.extend({"name": str(n), "kind": str(m.get("kind") or "concept"), "detail": first_sentence(str(m.get("definition") or "")), "source": rel} for n, m in terms.items() if isinstance(m, dict))
    return srcs, items, f"{len(items)} project term(s)" if items else "no terms"

def _extract_kinds(root: Path, glossary_rel: str, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs: list[str] = []
    for fp in ([p for p in explicit if p.suffix == ".c4"] if explicit else _iter_files(root, ("docs/architecture/*.c4",))):
        rel = fp.relative_to(root).as_posix()
        _, _, sk = parse_c4_model(fp.read_text(encoding="utf-8", errors="replace").splitlines())
        if sk: srcs.append(rel); items.extend({"name": k, "kind": "c4_element", "source": rel} for k in sk)
    if not explicit and (gpath := root / glossary_rel).is_file():
        try:
            terms = parse_yaml_mapping(gpath.read_text(encoding="utf-8"), glossary_rel, error_cls=ValueError).get("terms")
            if isinstance(terms, dict) and (gk := sorted({str(m.get("kind")).strip() for m in terms.values() if isinstance(m, dict) and m.get("kind")})):
                srcs.append(glossary_rel); items.extend({"name": k, "kind": "glossary_kind", "source": glossary_rel} for k in gk)
        except (OSError, ValueError): pass
    for fp in [p for p in explicit if p.suffix == ".py"]:
        if (tree := _parse_py_ast(fp)) is None: continue
        rel = fp.relative_to(root).as_posix()
        found = [n.name for n in tree.body if isinstance(n, ast.ClassDef) and any(_node_name(b) in {"Enum", "StrEnum", "IntEnum"} for b in n.bases)] + [n.target.id for n in tree.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and "Literal" in ast.dump(n.annotation)]
        if found: srcs.append(rel); items.extend({"name": nm, "kind": "code_enum", "source": rel} for nm in found)
    return list(dict.fromkeys(srcs)), items, f"{len(items)} kind(s)" if items else "no kinds"

def _py_non_doc_text(tree: ast.Module) -> str:
    doc_nodes = {n.body[0].value for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str)}
    return "\n".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n not in doc_nodes)


def _add_sql_tables(text: str, rel: str, seen: set[str], srcs: list[str], items: list[dict[str, Any]]) -> None:
    for tbl in _SQL_TABLE_RE.findall(text):
        if tbl not in seen: seen.add(tbl); srcs.append(rel); items.append({"name": tbl, "kind": "table", "fields": [], "source": rel})


def _extract_domain_model(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs, seen = [], set()
    for fp in [p for p in explicit if p.suffix == ".py"]:
        if (tree := _parse_py_ast(fp)) is None: continue
        rel = fp.relative_to(root).as_posix()
        for n in tree.body:
            if isinstance(n, ast.ClassDef) and (mk := _model_kind(n)) and n.name not in seen:
                seen.add(n.name); srcs.append(rel); items.append({"name": n.name, "kind": mk, "fields": [s.target.id for s in n.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)], "source": rel})
        _add_sql_tables(_py_non_doc_text(tree), rel, seen, srcs, items)
    for fp in [p for p in explicit if p.suffix == ".sql"]:
        _add_sql_tables(fp.read_text(encoding="utf-8", errors="replace"), fp.relative_to(root).as_posix(), seen, srcs, items)
    return list(dict.fromkeys(srcs)), items, f"{len(items)} entity model(s)" if items else "no entities (declare rungs.domain_model.sources)"

def _schema_item_for_file(fp: Path, rel: str) -> dict[str, Any] | None:
    text = fp.read_text(encoding="utf-8", errors="replace")
    if fp.name.endswith(".schema.json"): return {"name": fp.name, "kind": "json_schema", "detail": "JSON Schema", "source": rel}
    if fp.suffix == ".toml":
        try: keys = _toml_key_paths(tomllib.loads(text))
        except tomllib.TOMLDecodeError: keys = []
        return {"name": fp.name, "kind": "toml_config", "detail": f"keys: {', '.join(keys)}", "source": rel} if keys else None
    if fp.suffix in {".sql", ".py"} and (tbls := sorted(set(_SQL_TABLE_RE.findall(text)))): return {"name": fp.name, "kind": "sql_ddl", "detail": f"tables: {', '.join(tbls)}", "source": rel}
    if fp.suffix in {".yaml", ".yml", ".json"} and (m := re.search(r'"?(schema(?:_version)?)"?\s*:\s*"?([A-Za-z0-9._-]+)"?', text)): return {"name": fp.name, "kind": m.group(1), "detail": m.group(2), "source": rel}
    return None

def _extract_schema(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    files = explicit or [*_iter_files(root, ("**/*.schema.json",)), *[p for p in (root / "lockstep.yaml", root / "docs/planning/open-questions.json") if p.is_file()]]
    items, srcs = [], []
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        if it := _schema_item_for_file(fp, rel): srcs.append(rel); items.append(it)
    return list(dict.fromkeys(srcs)), items, f"{len(items)} schema artifact(s)" if items else "no schemas"

def _rules_from_lockstep(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    b_rules = ((cfg.get("addons") or {}).get("boundaries") or {}).get("rules") if isinstance(cfg.get("addons"), dict) else None
    if isinstance(b_rules, list): items.extend({"name": str(r["id"]), "kind": "boundary", "detail": str(r.get("description") or ""), "source": "lockstep.yaml"} for r in b_rules if isinstance(r, dict) and r.get("id"))
    for sk in ("checks", "guard"):
        if isinstance(sec := cfg.get(sk), dict): items.extend({"name": f"{sk}.{k}", "kind": "blocking_gate", "detail": "block", "source": "lockstep.yaml"} for k, v in sorted(sec.items()) if v in ("block", True))
    if isinstance(maint := cfg.get("maintainability"), dict) and maint.get("max_prod_lines"): items.append({"name": "maintainability.max_prod_lines", "kind": "budget", "detail": str(maint["max_prod_lines"]), "source": "lockstep.yaml"})
    if not items and str(cfg.get("profile") or "") in ("lean", "full"): items.append({"name": f"profile:{cfg['profile']}", "kind": "blocking_gate", "detail": f"default {cfg['profile']} checks", "source": "lockstep.yaml"})
    return items

def _extract_rules(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items, srcs = [], []
    if not explicit and isinstance(cfg := load_lockstep_yaml(root) or {}, dict) and (ls_items := _rules_from_lockstep(cfg)): srcs.append("lockstep.yaml"); items.extend(ls_items)
    for fp in [p for p in explicit if p.suffix in {".sql", ".py"}]:
        rel = fp.relative_to(root).as_posix()
        for trig in sorted(set(_SQL_TRIGGER_RE.findall(fp.read_text(encoding="utf-8", errors="replace")))): srcs.append(rel); items.append({"name": trig, "kind": "sql_trigger", "detail": "SQL trigger", "source": rel})
    return list(dict.fromkeys(srcs)), items, f"{len(items)} enforced rule(s)" if items else "no rules"

def _extract_instances(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs: list[str] = []
    if not explicit:
        for sid, rows in sorted(scenario_examples(root).items()):
            rel = f"openspec/specs/{sid.split('/', 1)[0]}/spec.md"; srcs.append(rel)
            items.extend({"name": f"{sid}:{ex.case}", "kind": "spec_example", "detail": f"{ex.input} -> {ex.expected}", "source": rel} for ex in rows)
    for fp in explicit:
        if fp.name.lower() not in {"readme.md", ".gitkeep"} and fp.stat().st_size > 0: rel = fp.relative_to(root).as_posix(); srcs.append(rel); items.append({"name": fp.name, "kind": "fixture", "detail": rel, "source": rel})
    return list(dict.fromkeys(srcs)), items, f"{len(items)} concrete example(s)" if items else "no instances"

def _extract_architecture(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs: list[str] = []
    edge_n = 0
    for fp in ([p for p in explicit if p.suffix == ".c4"] if explicit else _iter_files(root, ("docs/architecture/*.c4",))):
        rel = fp.relative_to(root).as_posix()
        nodes, edges, _ = parse_c4_model(fp.read_text(encoding="utf-8", errors="replace").splitlines())
        if nodes: srcs.append(rel); edge_n += len(edges); items.extend({"name": nd["label"], "kind": nd["kind"], "detail": nd["explain"] or nd["id"], "source": rel} for nd in nodes.values() if not nd["parent"])
    return list(dict.fromkeys(srcs)), items, f"{len(items)} top component(s), {edge_n} edge(s)" if items else "no model nodes"

def _extract_behavior_models(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items: list[dict[str, Any]] = []
    srcs: list[str] = []
    if not explicit and (cpath := root / "docs/model/concept.yaml").is_file():
        try:
            raw = parse_yaml_mapping(cpath.read_text(encoding="utf-8"), "docs/model/concept.yaml", error_cls=ValueError)
            for key in ("workflow", "pipeline"):
                if isinstance(sec := raw.get(key), dict) and sec: srcs.append("docs/model/concept.yaml"); items.append({"name": str(sec.get("title") or key), "kind": key, "detail": str(sec.get("subtitle") or key), "source": "docs/model/concept.yaml"})
        except (OSError, ValueError): pass
    for fp in ([p for p in explicit if p.suffix == ".mmd"] if explicit else _iter_files(root, ("docs/architecture/*.mmd",))):
        if m := _MMD_BEHAVIOR_RE.search(fp.read_text(encoding="utf-8", errors="replace")): rel = fp.relative_to(root).as_posix(); srcs.append(rel); items.append({"name": fp.stem, "kind": m.group(1), "detail": rel, "source": rel})
    return list(dict.fromkeys(srcs)), items, f"{len(items)} behavior model(s)" if items else "no behavior models"

def _seam_py_files(root: Path, cfg: dict[str, Any]) -> tuple[list[Path], list[dict[str, Any]], list[str]]:
    seams, py_files, items, srcs = cfg.get("seams"), [], [], []
    if isinstance(seams, list): py_files = [mp for m in seams if (mp := root / "src" / Path(*str(m).split(".")).with_suffix(".py")).is_file()]
    elif isinstance(seams, str) and seams.strip().lower() == "arch" and (root / "docs/architecture/model.c4").is_file():
        srcs.append("docs/architecture/model.c4"); items.append({"name": "seams: arch", "kind": "arch_seams", "detail": "Enforced via model.c4", "source": "lockstep.yaml"})
    return py_files, items, srcs

def _extract_interface_contracts(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    py_files, items, srcs = ([p for p in explicit if p.suffix == ".py"], [], []) if explicit else _seam_py_files(root, load_lockstep_yaml(root) or {})
    for fp in py_files:
        if (tree := _parse_py_ast(fp)) is None: continue
        if exports := [n.name for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_")]:
            rel = fp.relative_to(root).as_posix(); srcs.append(rel); items.append({"name": fp.stem, "kind": "python_seam", "detail": f"exports: {', '.join(exports)}", "source": rel})
    if not explicit and (pyproj := root / "pyproject.toml").is_file():
        try: scripts = (tomllib.loads(pyproj.read_text(encoding="utf-8", errors="replace")).get("project") or {}).get("scripts") or {}
        except (OSError, tomllib.TOMLDecodeError): scripts = {}
        if isinstance(scripts, dict) and scripts: srcs.append("pyproject.toml"); items.extend({"name": str(k), "kind": "cli_script", "detail": str(v), "source": "pyproject.toml"} for k, v in sorted(scripts.items()))
    return list(dict.fromkeys(srcs)), items, f"{len(items)} interface contract(s)" if items else "no contracts"

def _extract_executable_specs(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    specs = [p for p in explicit if p.suffix == ".md"] if explicit else _iter_files(root, ("openspec/specs/*/spec.md",))
    if not specs: return [], [], "no specs"
    plan = read_plan(root)
    if not plan.requirements or not plan.scenarios: return [], [], f"{len(plan.requirements)} req(s), {len(plan.scenarios)} scenario(s) (needs >=1 each)"
    ex_n, impl_n = sum(len(v) for v in scenario_examples(root).values()), len(implementers(root))
    return ["openspec/specs/"], [{"name": p.parent.name, "kind": "spec", "detail": p.relative_to(root).as_posix(), "source": p.relative_to(root).as_posix()} for p in specs], f"{len(specs)} spec(s), {len(plan.requirements)} req(s), {len(plan.scenarios)} scenario(s), {ex_n} example(s), {impl_n} link(s)"

def _extract_simulation(root: Path, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    items = [{"name": fp.name, "kind": "eval", "detail": fp.relative_to(root).as_posix(), "source": fp.relative_to(root).as_posix()} for fp in explicit if fp.name.lower() not in {"readme.md", ".gitkeep"} and fp.stat().st_size > 0]
    return list(dict.fromkeys(it["source"] for it in items)), items, f"{len(items)} eval/sim file(s)" if items else "no simulation files (declare rungs.simulation.sources)"


def _extract_one_rung(root: Path, rname: str, glossary_rel: str, explicit: list[Path]) -> tuple[list[str], list[dict[str, Any]], str]:
    handlers = {
        "glossary": lambda: _extract_glossary(root, glossary_rel, explicit), "kinds": lambda: _extract_kinds(root, glossary_rel, explicit),
        "domain_model": lambda: _extract_domain_model(root, explicit), "schema": lambda: _extract_schema(root, explicit),
        "rules": lambda: _extract_rules(root, explicit), "instances": lambda: _extract_instances(root, explicit),
        "architecture": lambda: _extract_architecture(root, explicit), "behavior_models": lambda: _extract_behavior_models(root, explicit),
        "interface_contracts": lambda: _extract_interface_contracts(root, explicit), "executable_specs": lambda: _extract_executable_specs(root, explicit),
        "simulation": lambda: _extract_simulation(root, explicit),
    }
    return handlers[rname]()


def extract_spectrum(root: Path, mode: str, glossary_rel: str, rungs_cfg: dict[str, tuple[bool, str, tuple[str, ...]]]) -> tuple[dict[str, Any], list[tuple[str, str, str]]]:
    """Extract all 11 Semantic Spectrum rungs and return `(spectrum_payload, [(rule, target, reason)])`."""
    rung_rows, findings, active_n, skipped_n = [], [], 0, 0
    for rname, title in RUNG_TITLES.items():
        enabled, reason, decl_srcs = rungs_cfg.get(rname, (False, "not declared in lockstep.yaml", ()))
        if not enabled:
            skipped_n += 1
            if rname in rungs_cfg and not reason: findings.append(("rung-no-reason", rname, "skipped rung must declare a one-line reason"))
            rung_rows.append({"id": rname, "title": title, "enabled": False, "reason": reason, "sources": [], "count": 0, "summary": f"Off: {reason}" if reason else "Off", "items": []})
            continue
        active_n += 1
        explicit, missing = _resolve_explicit_sources(root, decl_srcs) if decl_srcs else ([], [])
        findings.extend(("rung-missing-source", rname, f"declared source `{m}` does not exist") for m in missing)
        srcs, items, summary = _extract_one_rung(root, rname, glossary_rel, explicit)
        if not items and not missing: findings.append(("rung-empty-artifact", rname, f"active `{rname}` rung resolved 0 artifacts ({summary}); add a real source artifact, declare `sources:`, or mark `off: <reason>`"))
        rung_rows.append({"id": rname, "title": title, "enabled": True, "reason": "", "sources": srcs, "count": len(items), "summary": summary, "items": items})
    return {"mode": mode, "active_count": active_n, "skipped_count": skipped_n, "rungs": rung_rows}, findings


def render_spectrum_markdown(spectrum: dict[str, Any]) -> list[str]:
    """Render deterministic `## 6. Semantic Spectrum (Source-Projected)` Markdown lines."""
    rungs = spectrum.get("rungs") or []
    if not rungs: return []
    lines = ["", "## 6. Semantic Spectrum (Source-Projected)", "", "| Rung | State | Authoritative Sources | Summary |", "| --- | --- | --- | --- |"]
    for r in rungs:
        srcs = ", ".join(f"`{s}`" for s in (r.get("sources") or [])) or "—"
        lines.append(f"| **{r['title']}** (`{r['id']}`) | {'Active' if r.get('enabled') else 'Off'} | {srcs} | {str(r.get('summary') or '').replace('|', '/')} |")
    for r in rungs:
        if r.get("enabled") and r["id"] not in {"glossary", "architecture"} and r.get("items"):
            lines += ["", f"**{r['title']}** (`{r['id']}`):"]
            for it in r["items"][:10]:
                det = f" — {it['detail']}" if it.get("detail") else (f" ({', '.join(it['fields'][:6])})" if it.get("fields") else "")
                lines.append(f"- `{it['name']}`{det} *(`{it['source']}`)*")
            if len(r["items"]) > 10: lines.append(f"- *+{len(r['items']) - 10} more in `concept.json`*")
    return [*lines, ""]


def project_zones_from_c4(zones: list[dict[str, Any]], all_nodes: dict[str, dict[str, str]]) -> list[str]:
    """Populate zone `parts` directly from `model.c4` when `nodes:` or `part.node:` is declared; return broken-ref findings."""
    findings: list[str] = []
    for z in (x for x in zones if isinstance(x, dict)):
        zid, parts = str(z.get("id") or "?"), list(z.get("parts") or [])
        seen = {str(p.get("node") or "") for p in parts if isinstance(p, dict) and p.get("node")}
        for p in (x for x in parts if isinstance(x, dict) and str(x.get("node") or "").strip()):
            nid = str(p["node"]).strip()
            if nid not in all_nodes: findings.append(f"broken-concept-ref       zone:{zid}:{nid}  (unknown model.c4 node id)")
            else: p.setdefault("name", all_nodes[nid]["label"]); p.setdefault("role", all_nodes[nid]["explain"] or all_nodes[nid]["label"])
        for nid in (str(x).strip() for x in (z.get("nodes") or []) if str(x).strip()):
            if nid not in all_nodes: findings.append(f"broken-concept-ref       zone:{zid}:{nid}  (unknown model.c4 node id)")
            elif nid not in seen: parts.append({"node": nid, "name": all_nodes[nid]["label"], "role": all_nodes[nid]["explain"] or all_nodes[nid]["label"]}); seen.add(nid)
        z["parts"] = parts
    return findings


def _is_enforcing_path(rel: str) -> bool:
    """Any existing non-Markdown repo artifact outside `docs/` and `openspec/` counts as enforcing."""
    return not (rel.startswith(("docs/", "openspec/")) or Path(rel).suffix.lower() in {".md", ".txt"})


def _check_anchor(root: Path, fp: Path, rel: str, anchor: str, valid_specs: set[str]) -> bool:
    if fp.suffix == ".toml":
        try: cur: Any = tomllib.loads(fp.read_text(encoding="utf-8", errors="replace"))
        except (OSError, tomllib.TOMLDecodeError): return False
        for part in anchor.split("."):
            if not isinstance(cur, dict) or part not in cur: return False
            cur = cur[part]
        return True
    return (f"{Path(rel).parent.name}/{anchor}" in valid_specs) if (rel.startswith("openspec/specs/") and rel.endswith("/spec.md")) else (anchor in fp.read_text(encoding="utf-8", errors="replace"))


def _extract_path_tokens(root: Path, cell: dict[str, Any]) -> list[str]:
    out: list[str] = []
    tref = cell.get("test_ref")
    if isinstance(tref, list): out.extend(str(x).strip() for x in tref if str(x).strip())
    elif isinstance(tref, str) and tref.strip(): out.append(tref.strip())
    raw = " ".join(str(cell.get(k) or "") for k in ("test", "evidence"))
    for piece in re.split(r"[\s+,;()]+", raw):
        tok = piece.strip("`'\"").rstrip(".,;:")
        base = tok.split("#", 1)[0]
        if tok and "://" not in tok and not tok.startswith(("http:", "https:")) and ("/" in base or ".." in Path(base).parts or (base and (root / base).is_file())):
            out.append(tok)
    return list(dict.fromkeys(out))


def _eval_cell_paths(root: Path, aname: str, idx: int, cell: dict[str, Any], valid_specs: set[str]) -> tuple[list[str], bool, bool, bool]:
    findings, broken, has_enf, has_pol = [], False, False, False
    for tok in _extract_path_tokens(root, cell):
        rel, _, anchor = tok.partition("#")
        p_rel, fp = Path(rel), root / rel
        if p_rel.is_absolute() or ".." in p_rel.parts or not fp.exists():
            broken = True; findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (referenced path {rel!r} does not exist)")
        elif anchor and not _check_anchor(root, fp, rel, anchor, valid_specs):
            broken = True; findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (anchor #{anchor} not found in {rel!r})")
        elif _is_enforcing_path(rel): has_enf = True
        else: has_pol = True
    return findings, broken, has_enf, has_pol


def _eval_authority_cell(root: Path, aname: str, idx: int, cell: dict[str, Any], active_bnds: set[str], valid_specs: set[str], require_grounded: bool) -> list[str]:
    findings, lv, broken, has_enf, has_pol = [], str(cell.get("level") or ""), False, False, False
    if lv not in _AUTH_LEVELS: findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (invalid level {lv!r})")
    if bref := str(cell.get("boundary_ref") or "").strip():
        if bref in active_bnds: has_enf = True
        else: broken = True; findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (boundary_ref {bref!r} not in lockstep.yaml addons.boundaries)")
    if sref := str(cell.get("spec_ref") or "").strip():
        if sref in valid_specs: has_pol = True
        else: broken = True; findings.append(f"broken-concept-ref       authority_matrix:{aname}[{idx}]  (spec_ref {sref!r} not found in openspec/specs/)")
    pf, p_brk, p_enf, p_pol = _eval_cell_paths(root, aname, idx, cell, valid_specs)
    findings.extend(pf); broken |= p_brk; has_enf |= p_enf; has_pol |= p_pol
    status = "verified_ref" if (has_enf and not broken) else ("policy_ref" if (has_pol and not broken) else "illustrative")
    cell["evidence_status"] = status
    if require_grounded and not broken:
        if status == "illustrative": findings.append(f"ungrounded-authority-cell authority_matrix:{aname}[{idx}]  (cell has no verified boundary_ref, spec_ref, or repo path; ground it or set require_grounded_authority: false)")
        elif lv == "blocked" and status != "verified_ref": findings.append(f"unenforced-block-claim   authority_matrix:{aname}[{idx}]  (`blocked` claim cites policy doc only; cite a boundary_ref or non-doc enforcing artifact)")
    return findings


def stamp_authority_evidence(root: Path, mat: Any, active_bnds: set[str], *, require_grounded: bool = False) -> list[str]:
    """Validate typed authority_matrix grounding and stamp `verified_ref` / `policy_ref` / `illustrative`."""
    if not isinstance(mat, dict): return []
    actions, actors, findings, plan = mat.get("actions") or [], mat.get("actors") or [], [], read_plan(root)
    valid_specs = set(plan.requirements) | set(plan.scenarios)
    for actor in (a for a in actors if isinstance(a, dict)):
        aname, cells = str(actor.get("name") or "?"), actor.get("cells") or []
        if len(cells) != len(actions): findings.append(f"broken-concept-ref       authority_matrix:{aname}  ({len(cells)} cells != {len(actions)} actions)")
        for idx, cell in enumerate(cells):
            if isinstance(cell, dict): findings.extend(_eval_authority_cell(root, aname, idx, cell, active_bnds, valid_specs, require_grounded))
    return findings


def _check_zone_coverage(zones: list[dict[str, Any]], all_nodes: dict[str, dict[str, str]], exclude_kinds: set[str]) -> list[str]:
    covered = {str(nid).split(".", 1)[0] for z in zones if isinstance(z, dict) for nid in (z.get("nodes") or [])}
    covered |= {str(p["node"]).split(".", 1)[0] for z in zones if isinstance(z, dict) for p in (z.get("parts") or []) if isinstance(p, dict) and p.get("node")}
    blobs = " | ".join(f"{z.get('id', '')} {z.get('title', '')} {' '.join(str(p.get('name') or '') for p in (z.get('parts') or []) if isinstance(p, dict))}".lower() for z in zones if isinstance(z, dict))
    return [f"uncovered-c4-node        zone:{nid}  (model.c4 `{nd['kind']}` `{nd['label']}` is not covered by any zone in docs/model/concept.yaml; map via `nodes:` or set require_c4_zone_coverage: false)"
            for nid, nd in all_nodes.items() if not nd["parent"] and nd["kind"] not in exclude_kinds and nid not in covered and nid.lower() not in blobs and nd["label"].lower() not in blobs]


def _check_flow_refs(sec_key: str, sec: Any, nodes: dict[str, dict[str, str]], valid_specs: set[str]) -> list[str]:
    if not isinstance(sec, dict): return []
    l_ids = {str(ln.get("id") or "") for ln in (sec.get("lanes") or []) if isinstance(ln, dict) and ln.get("id")}
    entries = [(str(m.get("id") or "?"), st) for m in (sec.get("modes") or []) if isinstance(m, dict) for st in (m.get("steps") or [])] if sec_key == "workflow" else [(str(st.get("id") or "?"), st) for st in (sec.get("stages") or []) if isinstance(st, dict)]
    findings: list[str] = []
    for ctx, st in ((c, e) for c, e in entries if isinstance(e, dict)):
        if (lane := str(st.get("lane") or "")) and l_ids and lane not in l_ids: findings.append(f"broken-concept-ref       {sec_key}:{ctx}:{lane}  (unknown lane id)")
        if (sref := str(st.get("spec_ref") or "").strip()) and sref not in valid_specs: findings.append(f"broken-concept-ref       {sec_key}:{ctx}:{sref}  (spec_ref not found in openspec/specs/)")
        if (nid := str(st.get("node") or "").strip()) and nodes and nid not in nodes: findings.append(f"broken-concept-ref       {sec_key}:{ctx}:{nid}  (unknown model.c4 node id)")
    return findings


_CONCEPT_STRUCTURAL_SECTIONS = ("non_goals", "glossary", "capabilities", "boundaries", "decisions")


def _check_empty_sections(data: dict[str, Any]) -> list[str]:
    raw_na = data.get("not_applicable")
    na: dict[str, Any] = raw_na if isinstance(raw_na, dict) else {}
    findings: list[str] = []
    for key in _CONCEPT_STRUCTURAL_SECTIONS:
        has_items = bool(data.get(key))
        reason = str(na.get(key) or "").strip()
        if not has_items and not reason:
            findings.append(f"empty-concept-section    {key}  (populate `{key}` or justify in docs/model/concept.yaml `not_applicable.{key}`)")
        elif has_items and reason:
            findings.append(f"stale-not-applicable     {key}  (section now has items; remove `not_applicable.{key}` from docs/model/concept.yaml)")
    return findings


def check_concept_integrity(
    root: Path, data: dict[str, Any], all_nodes: dict[str, dict[str, str]] | None = None,
    *, require_grounded_authority: bool = False, require_c4_zone_coverage: bool = False,
    zone_exclude_kinds: tuple[str, ...] = ("system",), has_custom_zones: bool = False,
) -> list[str]:
    """Verify zone cross-links, C4 coverage, workflow/pipeline refs, empty-section justifications, and authority grounding."""
    nodes, zones = all_nodes or {}, data.get("zones") or []
    z_ids = {str(z.get("id") or "") for z in zones if isinstance(z, dict) and z.get("id")}
    findings = [f"broken-concept-ref       zone:{z.get('id')}->{tgt}  (unknown target zone id)"
                for z in zones if isinstance(z, dict) for lk in (z.get("links") or []) if isinstance(lk, dict) and (tgt := str(lk.get("to") or "")) and z_ids and tgt not in z_ids]
    if require_c4_zone_coverage and has_custom_zones and nodes: findings.extend(_check_zone_coverage(zones, nodes, set(zone_exclude_kinds)))
    plan = read_plan(root)
    valid_specs = set(plan.requirements) | set(plan.scenarios)
    findings.extend(_check_flow_refs("workflow", data.get("workflow"), nodes, valid_specs) + _check_flow_refs("pipeline", data.get("pipeline"), nodes, valid_specs))
    findings.extend(_check_empty_sections(data))
    active_bnds = {str(b.get("id") or "") for b in (data.get("boundaries") or []) if isinstance(b, dict) and b.get("id")}
    return findings + stamp_authority_evidence(root, data.get("authority_matrix"), active_bnds, require_grounded=require_grounded_authority)
