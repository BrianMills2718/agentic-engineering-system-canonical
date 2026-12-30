"""PostToolUse `lockstep refresh` CLI orchestrator: refreshes docstrings, facts, routing index, and file catalog."""

from __future__ import annotations

import argparse, hashlib, json, os, sys, time
from pathlib import Path

from aes_addons.semantic_spectrum.plan_workflow import addon_projections_enabled, refresh_addon_projections
from lockstep.checks_domain.project_docstrings import _refresh_docstrings
from lockstep.checks_domain.project_facts import (
    ProjectionError, _append_trace, _declared_inputs, _facts, _root, _trace_path, declarations, project_facts,
)
from lockstep.checks_domain.project_wiki import MARKER, _file_index_page, orphan_pages
from lockstep.checks_domain.routing_index import wiki_contents
from lockstep.checks_domain.status_report import report
from lockstep.plumbing.config_io import docstring_text_enabled, file_index_enabled, wiki_enabled
from lockstep.plumbing.git_io import worktree_stamp
from lockstep.plumbing.hook_clients import normalize_antigravity
from lockstep.plumbing.hook_io import is_readonly_shell, log_refresh, paths_from_call, shell_command
from lockstep.plumbing.layout_io import check_docs_index_case_collision, generated_paths


def _is_wiki_source_edit(root: Path, edited: set[Path], *, file_index: bool = False) -> bool:
    """True when an edited path can affect generated wiki/index/files (and is not itself generated output)."""
    for path in edited:
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if rel == "docs/INDEX.md" or rel.startswith(("generated/", "docs/generated/", ".lockstep/", ".code2check/", ".git/", ".venv/")):
            continue
        if file_index:
            return True
        if rel in ("lockstep.yaml", "docs/planning/open-questions.json") or rel.endswith((".py", ".md")) or rel.startswith(("openspec/", "tests/")):
            return True
    return False


def _refresh_wiki_and_index(root: Path) -> list[str]:
    """Refresh generated routing index and file catalog when enabled in lockstep.yaml; return relative paths rewritten."""
    has_wiki, has_index = wiki_enabled(root), file_index_enabled(root)
    if not has_wiki and not has_index:
        return []
    paths = generated_paths(root)
    pages = wiki_contents(root, report(root, use_results=False)) if has_wiki else {}
    if pages:
        check_docs_index_case_collision(root, paths.index_page, MARKER)
    staged = {**pages, **({root / paths.files_page: _file_index_page(root)} if has_index else {})}
    gone = orphan_pages(root, set(pages)) if has_wiki else []
    for path in staged:
        path.parent.mkdir(parents=True, exist_ok=True)
    changed = project_facts(root, check=False, rendered=staged)
    for old in gone:
        old.unlink()
        changed.append(old.relative_to(root).as_posix())
    return changed


def _refresh_targets(root: Path, rows: list[dict], edited: set[Path] | None) -> tuple[bool, bool, bool]:
    """Return `(run_facts, run_wiki, run_docstrings)` for a PostToolUse refresh call."""
    has_wiki, has_index = wiki_enabled(root), file_index_enabled(root)
    has_specs = (root / "openspec" / "specs").is_dir() or (root / "openspec" / "changes").is_dir()
    sync_docstrings = has_specs and docstring_text_enabled(root)
    if edited is None:
        return bool(rows), (has_wiki or has_index), sync_docstrings
    lockstep_edited = (root / "lockstep.yaml").resolve() in edited
    applicable = {(root / row[k]).resolve() for row in rows for k in ("source", "target") if not (k == "source" and "repo" in row)}
    run_facts = bool(rows) and (bool(edited.intersection(applicable)) or lockstep_edited)
    agents = root / "AGENTS.md"
    agents_sync = (agents.is_file() and "<!-- lockstep:specs:start -->" in agents.read_text(encoding="utf-8", errors="replace")
                   and any((p.relative_to(root).as_posix() == "AGENTS.md" or p.relative_to(root).as_posix().startswith("openspec/"))
                           for p in edited if p.is_relative_to(root)))
    run_docstrings = has_specs and (lockstep_edited or (sync_docstrings and _is_wiki_source_edit(root, edited, file_index=False)) or agents_sync)
    return run_facts, (has_wiki or has_index) and _is_wiki_source_edit(root, edited, file_index=has_index), run_docstrings


def _run_refresh(root: Path, call: dict, rows: list[dict], run_facts: bool, run_wiki: bool,
                 run_docstrings: bool = False, edited: set[Path] | None = None, run_addons: bool = False) -> tuple[list[str], list[str]]:
    """Execute staged docstring, fact, add-on, and wiki refreshes; return `(rewritten, addon_errors)`."""
    _trace_path(root)  # Validate the append path before any projection write.
    changed: list[str] = []
    addon_errors: list[str] = []
    inputs: list[dict] = []
    outputs: list[dict] = []
    skipped_ext: list[str] = []
    if run_docstrings:
        changed += _refresh_docstrings(root, edited)
    if run_facts:
        changed += project_facts(root, skipped_external=skipped_ext)
        inputs = [{
            "source": r["source"], "fields": r["fields"], "sha256": hashlib.sha256((root / r["source"]).read_bytes()).hexdigest(),
            "facts": _facts(root / r["source"], r["fields"], r.get("symbol"), items=r.get("items"), key=r.get("key", "id")),
            **({"items": r["items"]} if "items" in r else {}),
        } for r in rows if "repo" not in r]
        outputs = [{"target": r["target"], "sha256": hashlib.sha256((root / r["target"]).read_bytes()).hexdigest()} for r in rows]
    if run_addons:
        a_changed, addon_errors = refresh_addon_projections(root)
        changed += a_changed
    if run_wiki:
        changed += _refresh_wiki_and_index(root)
    seen = {o["target"] for o in outputs}
    outputs += [{"target": rel, "sha256": hashlib.sha256((root / rel).read_bytes()).hexdigest()}
                for rel in dict.fromkeys(changed) if rel not in seen and (root / rel).is_file()]
    event = {"tool": call.get("tool_name"), "inputs": inputs, "outputs": outputs, "rewrote": changed, "exit_status": 0,
             **({"skipped_external": skipped_ext} if skipped_ext else {}), **({"addon_errors": addon_errors} if addon_errors else {})}
    _append_trace(root, event)
    return changed, addon_errors


def _client_edited_paths(call: dict) -> tuple[set[Path] | None, bool]:
    """Return `(edited_paths, skip)` for a client PostToolUse payload; read-only Bash calls set `skip=True`."""
    paths = paths_from_call(call)
    if paths:
        cwd = Path(call.get("cwd") or os.getcwd())
        return {(Path(p) if Path(p).is_absolute() else cwd / p).resolve() for p in paths}, False
    cmd = shell_command(call)
    return None, bool(cmd and is_readonly_shell(cmd))


def _read_client_call(client: str | None) -> dict:
    """Read and normalize stdin hook JSON for `client`, or return `{}` for direct CLI runs."""
    if not client:
        return {}
    call = json.load(sys.stdin)
    if not isinstance(call, dict):
        raise ProjectionError("hook input must be a JSON object")
    return normalize_antigravity(call) if client == "antigravity" else call


def _finish_refresh(client: str | None, changed: list[str] | None = None) -> int:
    """Emit PostToolUse stdout for `client` (JSON `{}` for Antigravity; summary lines otherwise) and return 0."""
    if client == "antigravity": print("{}")
    elif changed is not None:
        for rel in changed: print(f"rewrote {rel}")
        print(f"RESULT refresh rewrote={len(changed)} exit=0")
    return 0


def _refresh_stamp(root: Path, *, write: bool = False) -> bool:
    """When `write=False`, True if `root` matches its saved stamp; when `write=True`, save current stamp."""
    if not (stamped := worktree_stamp(root)): return False
    try:
        if write: stamped[0].write_text(stamped[1], encoding="utf-8"); return True
        return stamped[0].is_file() and stamped[0].read_text(encoding="utf-8").strip() == stamped[1]
    except OSError: return False


def refresh_cli(argv: list[str]) -> int:
    """PostToolUse refresh of declared facts plus `docs/INDEX.md` and `docs/generated/files.md`; no enabled target is a fast no-op."""
    t0 = time.monotonic()
    parser = argparse.ArgumentParser(prog="lockstep refresh")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--client", choices=("claude", "codex", "antigravity"))
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    call: dict = {}
    root = None
    try:
        call = _read_client_call(args.client)
        edited, skip = _client_edited_paths(call) if args.client else (None, False)
        edited_root = next((r for p in (edited or ()) if (r := _root(p.parent)) is not None), None)
        root = args.repo or edited_root or _root(Path(call.get("cwd") or os.getcwd()))
        if root is None:
            return _finish_refresh(args.client)
        root = root.resolve()
        rows = declarations(root)
        has_ext = any("repo" in r for r in rows)
        if args.client and edited is None and not skip and not has_ext and _refresh_stamp(root):
            skip = True
        run_facts, run_wiki, run_docs = (False, False, False) if skip else _refresh_targets(root, rows, edited)
        run_addons = (not skip) and addon_projections_enabled(root) and (edited is None or _is_wiki_source_edit(root, edited, file_index=True))
        changed, addon_errors = _run_refresh(root, call, rows, run_facts, run_wiki, run_docs, edited, run_addons) if (run_facts or run_wiki or run_docs or run_addons) else (None, [])
        if args.client and not has_ext and (edited is None or run_wiki or run_addons) and not skip and not addon_errors:
            _refresh_stamp(root, write=True)
        err_note = "; ".join(addon_errors) or None
        if err_note and args.client != "antigravity":
            print(f"warning: addon refresh skipped: {err_note}", file=sys.stderr)
        log_refresh(root, args.client, call.get("tool_name"), changed, int((time.monotonic() - t0) * 1000), error=err_note)
        return _finish_refresh(args.client, changed)
    except (OSError, ValueError, TypeError, SyntaxError) as exc:
        message = getattr(exc, "problem", None) or getattr(exc, "msg", None) or str(exc)
        print(f"error: {message}", file=sys.stderr)
        print("RESULT refresh errors=1 exit=2", file=sys.stderr)
        log_refresh(root, args.client, call.get("tool_name"), None, int((time.monotonic() - t0) * 1000), error=message)
        if root is not None:
            try:
                _append_trace(root, {"tool": call.get("tool_name"), "inputs": _declared_inputs(root), "error": message, "exit_status": 2})
            except (OSError, ValueError, TypeError):
                pass
        return 2
