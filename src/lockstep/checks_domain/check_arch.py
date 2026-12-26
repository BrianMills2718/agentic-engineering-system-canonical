"""Turn the LikeC4 diagram into import-linter contracts, and check the committed ones are current.

Status: Active in verify and ship; generates fine-grained nested `.importlinter` contracts and zoomed `arc42.md` Mermaid views.

Implements: check-arch/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure
Implements: check-arch/arch-a-likec4-run-ends-without-its-caller
Implements: check-arch/arch-code-imports-match-the-diagram
Implements: check-arch/arch-committed-contracts-match-the-diagram
Implements: check-arch/arch-diagram-becomes-import-contracts
Implements: check-arch/arch-mermaid-diagram-block-projects-from-model-c4-into-arc42-md
Implements: check-arch/arch-nested-elements-inherit-package-arrows-and-project-declared-views
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import ast
import configparser
import time

from lockstep.contracts import CONTRACTS as CONTRACTS, LIKEC4 as LIKEC4
from lockstep.plumbing.openspec_io import source_dirs

NPX_TIMEOUT_SECONDS = 600
DIAGRAM_DOC = Path("docs/architecture/arc42.md")
DIAGRAM_START = "<!-- lockstep arch-diagram -->"
DIAGRAM_END = "<!-- /lockstep arch-diagram -->"
HEADER = "# Generated from docs/architecture/*.c4 by `lockstep check arch gen`. Do not edit by hand.\n"


class ImportLinterMissing(RuntimeError):
    """import-linter is not installed, so the code's imports were not checked; the check must fail, not pass."""


class DiagramInvalid(RuntimeError):
    """LikeC4 could not parse the diagram; its report is the message."""


class DiagramToolUnavailable(RuntimeError):
    """LikeC4 could not be run, so the diagram was not checked; the check must fail, not pass, and the
    diagram must not be reported invalid."""


def _npx(args: list[str], likec4: str) -> subprocess.CompletedProcess:
    """Run pinned LikeC4 via npx with a timeout, routing output to temp files (GNU `timeout` on POSIX)."""
    if shutil.which("npx") is None:
        raise DiagramToolUnavailable(
            "npx is not installed in Lockstep's environment, so LikeC4 did not check the diagram; the "
            "diagram is not reported invalid. Install Node.js, which provides npx.")
    npx_bin = shutil.which("npx") or "npx"
    command = [npx_bin, "--yes", likec4, *args]
    limit = NPX_TIMEOUT_SECONDS
    bounded = shutil.which("timeout") is not None and os.name == "posix"
    late = (f"LikeC4 did not finish within {limit} seconds, so it did not check the diagram; the diagram is "
            "not reported invalid.")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        started = time.monotonic()
        try:
            done = subprocess.run(
                ["timeout", "--kill-after=10", str(limit), *command] if bounded else command,
                stdout=out, stderr=err, timeout=None if bounded else limit)
        except subprocess.TimeoutExpired as expired:
            raise DiagramToolUnavailable(late) from expired
        except OSError as problem:
            raise DiagramToolUnavailable(
                f"npx could not be started, so LikeC4 did not check the diagram: {problem}") from problem
        if done.returncode != 0 and time.monotonic() - started >= limit:
            raise DiagramToolUnavailable(late)
        printed = []
        for stream in (out, err):
            stream.seek(0)
            printed.append(stream.read().decode("utf-8", errors="replace"))
    return subprocess.CompletedProcess(command, done.returncode, done.stdout or printed[0], done.stderr or printed[1])


def _likec4_ran(likec4: str) -> bool:
    """True when `npx likec4 --version` exits 0 (distinguishes tool failures from invalid diagrams)."""
    return _npx(["--version"], likec4).returncode == 0


def export_model(root: Path, likec4: str = LIKEC4) -> dict:
    """Validate and export the LikeC4 model under `docs/architecture` as JSON."""
    arch = str(root / "docs/architecture")
    checked = _npx(["validate", arch], likec4)
    if checked.returncode != 0:
        report = f"{checked.stdout}{checked.stderr}"
        if not _likec4_ran(likec4):
            raise DiagramToolUnavailable(
                f"LikeC4 could not be run, so {arch} was not checked; it is not reported invalid:\n{report}")
        raise DiagramInvalid(f"LikeC4 reports {arch} Invalid:\n{report}")
    with tempfile.TemporaryDirectory() as out:
        exported = _npx(["export", "json", "-o", f"{out}/model.json", arch], likec4)
        if exported.returncode != 0:
            raise DiagramToolUnavailable(
                f"LikeC4 found {arch} valid but its JSON export failed, so no contracts were "
                f"generated:\n{exported.stdout}{exported.stderr}")
        return json.loads(Path(out, "model.json").read_text(encoding="utf-8"))


def _ancestors(eid: str) -> tuple[str, ...]:
    parts = eid.split(".")
    return tuple(".".join(parts[:i]) for i in range(1, len(parts) + 1))


def _edge_allowed(a: str, b: str, anc: dict[str, tuple[str, ...]], allowed: set[tuple[str, str]]) -> bool:
    return any((sa, tb) in allowed for sa in anc[a] for tb in anc[b])


def contracts_from_model(model: dict) -> dict[str, list[str]]:
    """Map each Python-mapped element's module to the modules it may not import (inheriting package arrows)."""
    module = {
        eid: el["metadata"]["python"]
        for eid, el in model["elements"].items()
        if isinstance(el.get("metadata"), dict) and "python" in el["metadata"]
    }
    allowed = {(r["source"]["model"], r["target"]["model"]) for r in model["relations"].values()}
    anc = {eid: _ancestors(eid) for eid in module}
    out: dict[str, list[str]] = {}
    for a in sorted(module, key=lambda eid: module[eid]):
        raw = {
            module[b]
            for b in module
            if b != a
            and not _module_matches(module[a], module[b])
            and not _module_matches(module[b], module[a])
            and not _edge_allowed(a, b, anc, allowed)
        }
        out[module[a]] = sorted(m for m in raw if not any(p != m and _module_matches(m, p) for p in raw))
    return out


def render(forbidden: dict[str, list[str]], root: str | None = None) -> str:
    """Write forbidden contracts as an import-linter INI file."""
    roots = [root] if root else sorted({m.split(".")[0] for m in forbidden})
    lines = [HEADER, "[importlinter]", "root_packages =", *[f"    {r}" for r in roots], ""]
    for source, targets in forbidden.items():
        if not targets:
            continue
        lines += [
            f"[importlinter:contract:{source}]",
            f"name = {source} imports only what the diagram allows",
            "type = forbidden",
            f"source_modules = {source}",
            "forbidden_modules =",
            *[f"    {t}" for t in targets],
            "allow_indirect_imports = True",
            "",
        ]
    return "\n".join(lines)


def _declared_views(model: dict) -> list[tuple[str, dict]]:
    views = model.get("views")
    if not isinstance(views, dict):
        return []
    named = [(vid, v) for vid, v in views.items() if vid != "index" and isinstance(v, dict)]
    return sorted(named, key=lambda item: (0 if item[0] == "lockstep_packages" else 1, item[0]))


def _trim_label(raw: object) -> str:
    label = " ".join(str(raw or "").split())
    return label[:45].rstrip() + "..." if len(label) > 48 else label


def _mermaid_block(elements: dict, node_ids: list[str], edges: list[tuple[str, str, str]]) -> str:
    lines = ["flowchart TD"]
    for eid in sorted(set(node_ids)):
        el = elements.get(eid) or {}
        safe_id = re.sub(r"[^A-Za-z0-9_]", "_", eid)
        title = str(el.get("title") or eid).strip()
        raw_meta = el.get("metadata")
        meta = raw_meta if isinstance(raw_meta, dict) else {}
        py_mod = str(meta.get("python") or "").strip()
        label = f"{title} ({py_mod})" if py_mod else title
        lines.append(f'    {safe_id}["{label.replace(chr(34), chr(39))}"]')
    for src, tgt, title in sorted(set(edges)):
        src_id, tgt_id = re.sub(r"[^A-Za-z0-9_]", "_", src), re.sub(r"[^A-Za-z0-9_]", "_", tgt)
        lines.append(f'    {src_id} -->|"{title.replace(chr(34), chr(39))}"| {tgt_id}' if title else f"    {src_id} --> {tgt_id}")
    return "\n".join(lines)


def _view_mermaid(model: dict, view: dict) -> str:
    nodes = [str(n["id"]) for n in (view.get("nodes") or []) if isinstance(n, dict) and n.get("id")]
    edges = [
        (str(e.get("source") or ""), str(e.get("target") or ""), _trim_label(e.get("label")))
        for e in (view.get("edges") or []) if e.get("source") and e.get("target")
    ]
    return _mermaid_block(model.get("elements") or {}, nodes, edges)


def render_mermaid(model: dict, view_id: str | None = None) -> str:
    """Render a deterministic Mermaid flowchart for a declared LikeC4 view (or the full model when no views exist)."""
    views = model.get("views")
    if view_id and isinstance(views, dict) and isinstance(views.get(view_id), dict):
        return _view_mermaid(model, views[view_id])
    if declared := _declared_views(model):
        return _view_mermaid(model, declared[0][1])
    elements = model.get("elements") or {}
    edges = [
        (str((r.get("source") or {}).get("model") or ""), str((r.get("target") or {}).get("model") or ""), _trim_label(r.get("title")))
        for r in (model.get("relations") or {}).values()
        if (r.get("source") or {}).get("model") and (r.get("target") or {}).get("model")
    ]
    return _mermaid_block(elements, list(elements), edges)


def has_arch_diagram_markers(root: Path) -> bool:
    """True when `docs/architecture/arc42.md` holds an ordered `<!-- lockstep arch-diagram -->` marker pair."""
    doc = root / DIAGRAM_DOC
    if not doc.is_file():
        return False
    text = doc.read_text(encoding="utf-8")
    return DIAGRAM_START in text and DIAGRAM_END in text and text.index(DIAGRAM_START) < text.index(DIAGRAM_END)


def sync_arch_diagram(root: Path, model: dict, *, check: bool = False) -> bool:
    """Update or check the `<!-- lockstep arch-diagram -->` Mermaid block(s) in `docs/architecture/arc42.md`."""
    if not has_arch_diagram_markers(root):
        return False
    doc = root / DIAGRAM_DOC
    text = doc.read_text(encoding="utf-8")
    c4_files = sorted((root / "docs/architecture").glob("*.c4")) if (root / "docs/architecture").is_dir() else []
    src_name = c4_files[0].name if c4_files else "model.c4"
    declared = _declared_views(model)
    if len(declared) > 1:
        body = "\n\n".join(
            f"#### {' '.join(str(v.get('title') or vid).split())}\n\n```mermaid\n{_view_mermaid(model, v)}\n```"
            for vid, v in declared
        )
    else:
        body = f"```mermaid\n{render_mermaid(model)}\n```"
    block = (
        f"{DIAGRAM_START}\n\n"
        f"*Generated from [{src_name}]({src_name}) by `lockstep check arch gen`; edit `{src_name}`, not this block.*\n\n"
        f"{body}\n\n"
        f"{DIAGRAM_END}"
    )
    updated = text[: text.index(DIAGRAM_START)] + block + text[text.index(DIAGRAM_END) + len(DIAGRAM_END) :]
    if updated == text:
        return False
    if not check:
        doc.write_text(updated, encoding="utf-8")
    return True


def run_arch_action(root: Path, action: str, likec4: str = LIKEC4) -> int:
    """Run `arch gen` or `arch check`, updating/verifying `.importlinter` and optional `arc42.md` Mermaid block."""
    has_diagram = has_arch_diagram_markers(root)
    model: dict | None = None
    try:
        if has_diagram:
            model = export_model(root, likec4)
            text = render(contracts_from_model(model))
        else:
            text = generate(root, likec4)
    except DiagramToolUnavailable as err:
        print(err)
        print(f"RESULT arch-{action} tool_unavailable=1 exit=1")
        return 1
    except DiagramInvalid as err:
        print(err)
        print(f"RESULT arch-{action} invalid_diagram=1 exit=1")
        return 1
    path = root / CONTRACTS
    if action == "gen":
        path.write_text(text, encoding="utf-8")
        if model is not None:
            sync_arch_diagram(root, model, check=False)
        if "[importlinter:contract:" not in text:
            print("hint: no import-linter contracts generated; add `metadata { python '<pkg.module>' }` to each LikeC4 component in docs/architecture/*.c4")
        print(f"RESULT arch-gen wrote={path.name} exit=0")
        return 0
    return _finish_arch_check(root, path, text, model)


def _finish_arch_check(root: Path, path: Path, text: str, model: dict | None) -> int:
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    stale_contracts = current != text
    stale_diagram = sync_arch_diagram(root, model, check=True) if model is not None else False
    if stale_contracts or stale_diagram:
        if stale_contracts:
            print(f"{path.name} does not match the diagram; run: lockstep check arch gen")
        if stale_diagram:
            print(f"{DIAGRAM_DOC.as_posix()} does not match the diagram; run: lockstep check arch gen")
        print("RESULT arch-check stale=1 exit=1")
        return 1
    try:
        broken, report = lint_imports(root)
    except ImportLinterMissing as err:
        print(err)
        print("RESULT arch-check stale=0 import_linter_missing=1 exit=1")
        return 1
    if broken:
        print(report)
    print(f"RESULT arch-check stale=0 broken_contracts={broken} exit={int(bool(broken))}")
    return int(bool(broken))


def generate(root: Path, likec4: str = LIKEC4) -> str:
    """Build the contracts file text from the repository's current diagram."""
    return render(contracts_from_model(export_model(root, likec4)))


def lint_imports_command() -> list[str] | None:
    """The `lint-imports` command in Lockstep's own environment, or None when import-linter is not installed."""
    found = shutil.which("lint-imports", path=str(Path(sys.executable).parent)) or shutil.which("lint-imports")
    return [found] if found else None


def _has_contracts(path: Path) -> bool:
    """Whether the contracts file names at least one root package and one contract.

    A diagram that maps no Python packages generates `root_packages =` with nothing under it, which
    import-linter cannot even load; there is nothing to check, so the caller skips running it.
    """
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    has_contract = re.search(r"^\[importlinter:contract:", text, re.MULTILINE) is not None
    roots = re.search(r"^root_packages\s*=\s*\n((?:[ \t]+\S.*\n?)+)", text, re.MULTILINE)
    return has_contract and roots is not None


def _module_matches(mod: str, prefix: str) -> bool:
    return mod == prefix or mod.startswith(prefix + ".")


def _resolve_relative(cur_mod: str, is_pkg: bool, level: int, target: str | None) -> str:
    parts = cur_mod.split(".")
    base = parts if is_pkg else parts[:-1]
    keep = len(base) - (level - 1)
    prefix = base[:max(0, keep)]
    return ".".join([*prefix, *([target] if target else [])])


def _file_imports(path: Path, cur_mod: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
    is_pkg = path.name == "__init__.py"
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_relative(cur_mod, is_pkg, node.level, node.module) if node.level else (node.module or "")
            if base:
                found.add(base)
                found.update(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")
    return found


def _iter_module_files(root: Path, root_pkgs: list[str]) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for base in [*source_dirs(root), root]:
        for pkg in root_pkgs:
            pkg_dir = base / pkg
            if not pkg_dir.is_dir():
                continue
            for py in sorted(pkg_dir.rglob("*.py")):
                rel = py.relative_to(base).with_suffix("")
                parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
                found.append((".".join(parts), py))
    return found


def _check_forbidden_contracts_ast(root: Path) -> tuple[int, str]:
    """Pure-Python AST verifier for `.importlinter` forbidden contracts when `_rustgrimp` DLL is blocked on Windows."""
    cfg = configparser.ConfigParser()
    cfg.read(root / CONTRACTS, encoding="utf-8")
    root_pkgs = [p.strip() for p in cfg.get("importlinter", "root_packages", fallback="").splitlines() if p.strip()]
    modules = _iter_module_files(root, root_pkgs)
    lines: list[str] = []
    broken = 0
    for sec in cfg.sections():
        if not sec.startswith("importlinter:contract:"):
            continue
        name = cfg.get(sec, "name", fallback=sec)
        sources = [s.strip() for s in cfg.get(sec, "source_modules", fallback="").splitlines() if s.strip()]
        forbidden = [f.strip() for f in cfg.get(sec, "forbidden_modules", fallback="").splitlines() if f.strip()]
        hits = [
            f"  {mod} imports {imp}"
            for mod, path in modules if any(_module_matches(mod, s) for s in sources)
            for imp in sorted(_file_imports(path, mod)) if any(_module_matches(imp, f) for f in forbidden)
        ]
        if hits:
            broken += 1
            lines.extend([f"{name} BROKEN", *hits])
        else:
            lines.append(f"{name} KEPT")
    return broken, "\n".join(lines)


def _is_win_dll_policy_block(report: str) -> bool:
    return sys.platform == "win32" and ("_rustgrimp" in report or "Application Control policy" in report or "WinError 4551" in report)


def lint_imports(root: Path) -> tuple[int, str]:
    """Run committed `.importlinter` contracts against the code (falling back to pure-Python AST on Windows DLL blocks)."""
    if not _has_contracts(root / CONTRACTS):
        return 0, "no contracts: the diagram maps no Python packages, so there are no imports to check"
    command = lint_imports_command()
    if command is None:
        raise ImportLinterMissing("import-linter is not installed in Lockstep's environment, so the code's imports "
                                  "were not checked against the diagram. Install it: pip install import-linter")
    paths = [str(p) for p in [*source_dirs(root), root]]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([*paths, os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
    try:
        ran = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        if _is_win_dll_policy_block(str(exc)):
            broken_ast, ast_report = _check_forbidden_contracts_ast(root)
            return broken_ast, f"note: import-linter blocked by Windows DLL policy; verified via AST fallback\n{ast_report}"
        raise
    report = ran.stdout + ran.stderr
    if ran.returncode != 0 and _is_win_dll_policy_block(report):
        broken_ast, ast_report = _check_forbidden_contracts_ast(root)
        return broken_ast, f"note: import-linter blocked by Windows DLL policy; verified via AST fallback\n{ast_report}"
    broken = len(re.findall(r"^\S.* BROKEN$", report, re.MULTILINE))
    if ran.returncode != 0 and not broken:  # import-linter itself failed (bad config, unimportable package)
        broken = 1
        report = f"lint-imports failed (exit {ran.returncode}):\n{report}"
    return broken, report.strip()
