"""Agent edit hook (Claude Code, Codex, OpenHands, and Antigravity PreToolUse): guard derived targets, spec-first new behaviors, and unplanned edits.

Guard mode order: `guard.<feature>`, then `guard.mode` in `lockstep.yaml` (no env-var overrides), then defaults (`derived_targets` blocks, `spec_first` defaults `off`, others warn unless matched by `fixed:`). Logs outside the checkout (`log_dir()`); `--would-block [--days 14]` summarizes counts.

Status: Active in PreToolUse hooks (Claude, Codex, Antigravity); blocks derived targets (including gitignored `docs/generated/*`, `.importlinter`, and shell writes to marked blocks), enforces opt-in `guard.spec_first` on new governed behaviors, warns on layout, and delegates opt-in briefs to `file_brief`.

Implements: edit-guard/a-refusal-lists-the-files-the-plan-allows
Implements: edit-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start
Implements: edit-guard/derived-projection-targets-are-read-only-at-edit-time
Implements: edit-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off
Implements: edit-guard/handing-over-text-never-approves-an-edit
Implements: edit-guard/only-lockstep-yaml-sets-whether-an-unplanned-file-is-refused-or-warned-about
Implements: edit-guard/opt-in-spec-first-guard-blocks-creating-new-governed-behaviors-before-an-approved-spec-exists
Implements: edit-guard/the-edit-guard-logs-outside-the-checkout
Implements: edit-guard/the-edit-hook-names-the-home-of-a-misplaced-document
"""

from __future__ import annotations

import argparse, fnmatch, json, os, shlex, sys, time
from collections.abc import Iterator
from pathlib import Path

from lockstep.checks_domain.check_layout import allowed_listing, unplanned_reason
from lockstep.checks_domain.check_sources import DEFAULT_HUMAN_PATTERN, _spec_items
from lockstep.guard_domain.file_brief import brief_for_edit
from lockstep.guard_domain.hook_telemetry import (
    LOG_DIR as LOG_DIR, LOG_DIR_ENV as LOG_DIR_ENV, OLD_LOG_DIR as OLD_LOG_DIR,
    append_event, log_dir as log_dir, main_checkout as _main_checkout,
    print_would_block_counts, would_block_counts as would_block_counts,
)
from lockstep.guard_domain.shell_targets import written_paths
from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.hook_io import (
    EDIT_TOOLS, FILE_EDITOR, PATCH_PATH, SHELL_TOOLS,
    derived_docstring_reason, derived_marker_reason, paths_from_call, shell_command, text_after,
)
from lockstep.plumbing.layout_io import artifact_for_path, find_root, is_generated_doc_path
from lockstep.plumbing.side_file import guard_feature_mode, load_side_file

# Prefixed to the refusal text when the hook only warns (decision D7).
WARN_PREFIX = "Lockstep would block this edit (warn mode): "
# Added to every refusal and warning, so an agent that is stopped knows where to look next.
_LAYOUT_POINTER = ("Run `uv run lockstep show <file>` to see a file's requirements and tests, "
                   "or inspect `openspec/specs/` and `lockstep.yaml`.")


_CALL_ID: str | None = None
_LAST: dict = {}
_PENDING: list = []


def log(root: Path, record: dict) -> None:
    """Queue the decision; main() writes it with the exact message the agent receives."""
    _PENDING.append((root, record))


def _write_log(root: Path, record: dict) -> None:
    """Append the record; a folder that cannot be written is reported on stderr and never stops the call."""
    append_event(root, {"tool_use_id": _CALL_ID, "event": "pre_tool", **record}, stderr_prefix="lockstep-hook")


def _guard_is_off(root: Path | None) -> bool:
    try:
        side = load_side_file(root) if root is not None else None
    except ValueError:
        return False
    if side is None or side.guard_mode != "off":
        return False
    return not any(mode != "off" for _, mode in side.guard_features)


def _feature_mode(root: Path | None, feature: str) -> str:
    try: return guard_feature_mode(load_side_file(root) if root is not None else None, feature)
    except ValueError: return "block"


def _fixed_blocks(side, rel: str) -> bool:
    return side is not None and any(fnmatch.fnmatchcase(rel, glob) for glob in side.fixed)


def blocks(root: Path, rel: str, *, feature: str | None = None) -> bool:
    """True when the guard refuses an edit to `rel` rather than warning or skipping (lockstep.yaml alone decides)."""
    try: side = load_side_file(root)
    except ValueError: return True
    if feature is not None:
        fmode = guard_feature_mode(side, feature)
        return fmode == "block" if fmode != "warn" else _fixed_blocks(side, rel)
    mode = side.guard_mode if side is not None else None
    return mode == "block" or (mode != "off" and _fixed_blocks(side, rel))


def _with_allowed(root: Path, rel: str, reason: str) -> str:
    listing = allowed_listing(root, rel)
    return f"{reason}\n\n{listing}" if listing else reason


def _refuse_or_warn(root: Path, rel_files: list[str], record: dict, reason: str, *, feature: str | None = None) -> dict:
    reason = f"{reason}\n\n{_LAYOUT_POINTER}"
    if any(blocks(root, r, feature=feature) for r in rel_files):
        log(root, {**record, "decision": "deny"}); return _out("deny", reason)
    log(root, {**record, "decision": "would_block"}); return _out("allow", None, WARN_PREFIX + reason)


def _rel_in_root(root: Path, path: Path) -> str | None:
    try: return path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError): return None


def _ignored(root: Path, rel: str) -> bool:
    import subprocess
    try: return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError): return False


def _shell_write_targets(root: Path, cwd: Path, command: str) -> list[str]:
    hits: list[str] = []
    for path in written_paths(command, cwd):
        rel = _rel_in_root(root, path)
        if rel is not None and rel not in hits and rel != "." and not path.is_dir() and not _ignored(root, rel):
            hits.append(rel)
    return hits


def _fact_block(text: str, ident: str) -> str | None:
    start, end = f"<!-- lockstep facts: {ident} -->", f"<!-- /lockstep facts: {ident} -->"
    i = text.find(start)
    if i < 0: return None
    j = text.find(end, i + len(start))
    return text[i:j + len(end)] if j >= 0 else None


def _markdown_marker_reason(rel: str, call: dict, path: Path | None) -> str | None:
    if path is None or not path.is_file() or not rel.lower().endswith(".md"): return None
    after = text_after(call, path)
    return derived_marker_reason(rel, path.read_text(encoding="utf-8", errors="replace"), after) if after is not None else None


def _projected_block_reason(rel: str, rows: list[dict], call: dict, path: Path | None) -> str | None:
    if path is None or shell_command(call) is not None:
        sources = ", ".join(dict.fromkeys(str(r.get("source")) for r in rows if r.get("source")))
        return (f"{rel} holds projected fact block(s) owned by {sources}. Edit the owning source file instead "
                "and run `uv run lockstep refresh`.")
    before = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    after = text_after(call, path)
    if after is None:
        return None
    if marker_err := derived_marker_reason(rel, before, after):
        return marker_err
    for row in rows:
        ident, src = str(row.get("id") or ""), str(row.get("source") or "its owning source")
        if ident and _fact_block(before, ident) != _fact_block(after, ident):
            return (f"The `<!-- lockstep facts: {ident} -->` block in {rel} is projected from `{src}` "
                    f"(source of truth). Edit `{src}` instead, then run `uv run lockstep refresh`.")
    return None


def _shell_or_importlinter_reason(root: Path, rel: str, call: dict) -> str | None:
    if rel == ".importlinter" and (root / ".importlinter").is_file():
        if "Generated from docs/architecture/*.c4" in (root / ".importlinter").read_text(encoding="utf-8", errors="replace")[:200]:
            return ".importlinter is generated from docs/architecture/*.c4; edit the .c4 diagram instead, then run `uv run lockstep check arch gen`."
    if shell_command(call) is not None and (target := root / rel).is_file():
        body = target.read_text(encoding="utf-8", errors="replace")
        if "<!-- lockstep " in body or "Requirement text (generated):" in body:
            return f"{rel} contains Lockstep-generated block(s); edit the owning source instead of overwriting via shell."
    return None


def _derived_target_reason(root: Path, rel: str, call: dict, path: Path | None = None) -> str | None:
    """Refusal reason when an edit/shell write touches a derived `generated/` file or `<!-- lockstep facts: -->` block."""
    from lockstep.plumbing.side_file import SIDE_FILE, _read
    try:
        raw = _read(root) or {}
    except ValueError as exc:
        if rel != SIDE_FILE:
            return f"{SIDE_FILE} is invalid ({exc}); fix it before editing other files."
        raw = {}
    raw_projs = raw.get("projections")
    projs = raw_projs if isinstance(raw_projs, list) else []
    rows = [r for r in projs if isinstance(r, dict) and str(r.get("target") or "").strip("/") == rel]
    if is_generated_doc_path(rel) and (rel.startswith("docs/generated/") or not _ignored(root, rel)):
        if rows:
            sources = ", ".join(dict.fromkeys(str(r.get("source")) for r in rows if r.get("source")))
            return (f"{rel} is generated from {sources}. Edit the owning source file instead, then run "
                    "`uv run lockstep refresh` (or `uv run lockstep check project`).")
        return (f"{rel} is generated output (never edit by hand). Edit the owning source in `openspec/specs/` or "
                "`lockstep.yaml`, then run `uv run lockstep check project`.")
    if not rows:
        return _shell_or_importlinter_reason(root, rel, call) or (
            None if shell_command(call) is not None else (_markdown_marker_reason(rel, call, path) or derived_docstring_reason(rel, call, path))
        )
    return _projected_block_reason(rel, rows, call, path)


def _side_root(start: Path) -> Path | None:
    """Nearest directory at or above `start` holding `lockstep.yaml` (with or without `layout:`)."""
    start = start.resolve()
    for candidate in [start, *start.parents]:
        if (candidate / "lockstep.yaml").is_file():
            return candidate
    return None


def _derived_outcome(root: Path, rel: str, reason: str, record: dict) -> dict | None:
    """Apply `guard.derived_targets` (honoring `fixed:` globs)."""
    if _feature_mode(root, "derived_targets") == "off":
        return None
    blocking = blocks(root, rel, feature="derived_targets")
    log(root, {**record, "decision": "deny" if blocking else "would_block"})
    return _out("deny", reason) if blocking else _out("allow", None, WARN_PREFIX + reason)


def _shell_derived_refusal(root: Path, targets: list[str], call: dict) -> dict | None:
    if _feature_mode(root, "derived_targets") == "off":
        return None
    return _first_deny((lambda r=rel: _derived_outcome(root, r, d, {"tool": call.get("tool_name"), "files": [r], "why": "derived_target"})
                        if (d := _derived_target_reason(root, r, call)) else None) for rel in targets)


def _first_deny(steps) -> dict | None:
    """Run check callables in order; return the first `deny` immediately, else the first warning (matching log state)."""
    base, warn = len(_PENDING), None
    for step in steps:
        before, res = len(_PENDING), step()
        if res and res.get("hookSpecificOutput", {}).get("permissionDecision") == "deny":
            _PENDING[base:] = _PENDING[before:]
            return res
        if res and warn is None:
            warn = (res, _LAST.get("message"), _PENDING[before:])
    if warn is None:
        return None
    _LAST["message"], _PENDING[base:] = warn[1], warn[2]
    return warn[0]


def _spec_first_reason(root: Path, rel: str, path: Path) -> str | None:
    if path.is_file() or not rel.endswith(".py") or Path(rel).name in ("__init__.py", "__main__.py"):
        return None
    raw = load_lockstep_yaml(root) or {}
    governed = [str(g).rstrip("/") + "/" for g in (raw.get("governed") or []) if isinstance(g, str)]
    if not any(rel.startswith(g) for g in governed):
        return None
    kebab = Path(rel).stem.replace("_", "-")
    spec_path = root / "openspec" / "specs" / kebab / "spec.md"
    if not spec_path.is_file():
        return (f"Refused by guard.spec_first in lockstep.yaml: `{rel}` is a new governed behavior without an approved spec at "
                f"`openspec/specs/{kebab}/spec.md`. Run `uv run lockstep planning status`, write the spec with stakeholder `Source:`, "
                "and run `uv run lockstep planning check --render` before coding.")
    human_pat = str((raw.get("sources") or {}).get("human_pattern") or DEFAULT_HUMAN_PATTERN)
    items = _spec_items(root, spec_path, human_pat)
    if not items or not any(it.source == "brian" for it in items):
        return (f"Refused by guard.spec_first in lockstep.yaml: `openspec/specs/{kebab}/spec.md` has no stakeholder-approved `Source:` "
                f"line yet for new governed behavior `{rel}`. Align with the owner, add `Source:`, and run `uv run lockstep planning check --render`.")
    return None


def _spec_first_refusal(root: Path, rel: str, path: Path, record: dict) -> dict | None:
    if _feature_mode(root, "spec_first") != "off" and (why := _spec_first_reason(root, rel, path)):
        return _refuse_or_warn(root, [rel], record, why, feature="spec_first")
    return None


def _home_refusal(root: Path, rel: str, record: dict, *, has_layout: bool = False, check_ignored: bool = True) -> dict | None:
    if _feature_mode(root, "document_homes") != "off" and (not has_layout or artifact_for_path(root, rel) is None):
        from lockstep.plumbing.layout_io import misplaced_document
        if (not check_ignored or not _ignored(root, rel)) and (home := misplaced_document(root, rel)):
            return _refuse_or_warn(root, [rel], record, home, feature="document_homes")
    return None


def _shell_unplanned(call: dict, root: Path, targets: list[str]) -> dict | None:
    if _feature_mode(root, "unplanned_files") != "off":
        if unplanned := [(rel, why) for rel in targets for why in [unplanned_reason(root, rel)] if why]:
            rels = [rel for rel, _ in unplanned]
            reason = f"This command writes {', '.join(rels)} from the shell. {unplanned[0][1]}"
            return _refuse_or_warn(root, rels, {"tool": call.get("tool_name"), "files": rels, "why": "shell_unplanned"},
                                   _with_allowed(root, rels[0], reason), feature="unplanned_files")
    return None


def _shell_planned_outcome(call: dict, root: Path, named: list[tuple[str, str]], targets: list[str]) -> dict | None:
    written = [r for r, _ in named if r in targets]
    if written and _feature_mode(root, "unplanned_files") != "off":
        return _refuse_or_warn(root, written, {"tool": call.get("tool_name"), "files": [r for r, _ in named], "why": "shell_write"},
                               f"This command writes {', '.join(written)}, a planned file, from the shell, which skips the plan check. "
                               "Use the Edit tool for planned files so symbol and layout checks apply.",
                               feature="unplanned_files")
    return None


def decide_shell(call: dict, command: str) -> dict | None:
    """Guard shell writes: derived targets, unplanned files, planned shell writes, and document_homes (deny beats warn)."""
    from lockstep.plumbing.layout_io import target

    cwd = Path(call.get("cwd") or os.getcwd())
    root = find_root(cwd)
    active = root or _side_root(cwd)
    if active is None or _guard_is_off(active):
        return None
    targets = _shell_write_targets(active, cwd, command)
    def _homes() -> dict | None:
        return _first_deny(
            (lambda r=rel: _home_refusal(active, r, {"tool": call.get("tool_name"), "files": [r], "why": "document_home"},
                                         has_layout=root is not None, check_ignored=False)) for rel in targets
        )
    def _spec_first() -> dict | None:
        return _first_deny(
            (lambda r=rel: _spec_first_refusal(active, r, active / r, {"tool": call.get("tool_name"), "files": [r], "why": "spec_first"}))
            for rel in targets
        )
    if root is None:
        return _first_deny([
            lambda: _shell_derived_refusal(active, targets, call),
            _spec_first,
            lambda: _shell_unplanned(call, active, targets),
            _homes,
        ])
    named = [(a["locator"]["exact_path"], a["id"]) for a in target(root).get("planned_artifacts") or []
             if a.get("locator", {}).get("exact_path")
             and (a["locator"]["exact_path"] in command or a["locator"]["exact_path"] in targets)]
    outcome = _first_deny([lambda: _shell_derived_refusal(root, targets, call), _spec_first,
                           lambda: _shell_unplanned(call, root, targets),
                           lambda: _shell_planned_outcome(call, root, named, targets), _homes])
    if outcome is None and not named and targets:
        log(root, {"tool": call.get("tool_name"), "files": targets, "decision": "pass", "why": "shell_write_unruled"})
    return outcome


def _enabled_edit_paths(call: dict) -> Iterator[tuple[Path, Path, Path | None]]:
    """Yield each edit path and its roots where the guard is enabled."""
    cwd = Path(call.get("cwd") or os.getcwd())
    for raw in paths_from_call(call):
        path = Path(raw) if Path(raw).is_absolute() else cwd / raw
        start = path.parent if path.parent.exists() else cwd
        root = find_root(start)
        if not _guard_is_off(root or _side_root(start)):
            yield path, start, root


def _edit_one(call: dict, path: Path, start: Path, root: Path | None) -> dict | None:
    active = root or _side_root(start)
    if active is None or not (rel := _rel_in_root(active, path)):
        return None
    def _derived() -> dict | None:
        if _feature_mode(active, "derived_targets") != "off" and (d := _derived_target_reason(active, rel, call, path)):
            return _derived_outcome(active, rel, d, {"file": rel, "why": "derived_target"})
        return None
    def _spec_first() -> dict | None:
        return _spec_first_refusal(active, rel, path, {"file": rel, "why": "spec_first"})
    if root is None:
        return _first_deny([_derived, _spec_first, lambda: _out_of_place(active, rel, has_layout=False)])
    def _symbols() -> dict | None:
        if (art := artifact_for_path(root, rel)) is not None and _feature_mode(root, "symbols") != "off":
            if added := _added_symbols(call, root, rel, path):
                return _refuse_or_warn(root, [rel], {"file": rel, "artifact": art, "why": "symbols"}, " ".join(added), feature="symbols")
        return None
    return _first_deny([_derived, _spec_first, lambda: _out_of_place(root, rel, has_layout=True), _symbols])


def _maybe_file_brief(call: dict, paths: list[tuple[Path, Path, Path | None]]) -> dict | None:
    """Emit an opt-in once-per-session file brief only after every edited path is allowed with no deny or warning."""
    for path, start, root in paths:
        active = root or _side_root(start)
        if active is None or not (rel := _rel_in_root(active, path)):
            continue
        try:
            side = load_side_file(active)
        except ValueError:
            continue
        if side is None or not side.file_brief:
            continue
        if brief := brief_for_edit(active, path, rel, session_id=call.get("session_id")):
            log(active, {"tool": call.get("tool_name"), "files": [rel], "decision": "allow", "why": "file_brief"})
            return _out("allow", None, brief)
    return None


def decide(call: dict) -> dict | None:
    if (command := shell_command(call)) is not None:
        return decide_shell(call, command)
    paths = list(_enabled_edit_paths(call))
    if outcome := _first_deny((lambda p=p, s=s, r=r: _edit_one(call, p, s, r)) for p, s, r in paths):
        return outcome
    return _maybe_file_brief(call, paths)


def _out_of_place(root: Path, rel: str, *, has_layout: bool = True) -> dict | None:
    """The answer for a file the plan does not declare, or a document outside every home (warn or refuse); else None."""
    def _unplanned() -> dict | None:
        if _feature_mode(root, "unplanned_files") != "off" and (u := unplanned_reason(root, rel)):
            return _refuse_or_warn(root, [rel], {"file": rel, "why": "unplanned"}, _with_allowed(root, rel, u), feature="unplanned_files")
        return None
    return _first_deny([_unplanned, lambda: _home_refusal(root, rel, {"file": rel, "why": "document_home"}, has_layout=has_layout)])


def _added_symbols(call: dict, root: Path, rel: str, path: Path) -> list[str]:
    """What this edit adds against the plan's exports and declared signatures."""
    from lockstep.plumbing.symbol_io import added_symbol_problems

    after = text_after(call, path)
    if after is None:
        return []
    try:
        before = path.read_text(encoding="utf-8")
    except OSError:
        before = None
    return added_symbol_problems(root, rel, after, before)


def _out(decision: str, reason: str | None, extra: str | None = None) -> dict:
    _LAST["message"] = reason or extra
    hso: dict = {"hookEventName": "PreToolUse", "permissionDecision": decision}
    if reason:
        hso["permissionDecisionReason"] = reason
    if extra:
        hso["additionalContext"] = extra
    return {"hookSpecificOutput": hso}


_COMMAND_CHARS = 500


def _log_pass(call: dict) -> None:
    """Log a call the hook let through with nothing to say (`"decision": "pass"`), in the project it touches; none outside a project."""
    cwd = Path(call.get("cwd") or os.getcwd())
    paths = [Path(raw) if Path(raw).is_absolute() else cwd / raw for raw in paths_from_call(call)]
    start = next((p.parent for p in paths if p.parent.exists()), cwd)
    root = find_root(start) or _side_root(start)
    if root is None or _guard_is_off(root):
        return
    files = []
    for path in paths:
        try:
            files.append(path.resolve().relative_to(root.resolve()).as_posix())
        except (ValueError, OSError):
            files.append(str(path))
    log(root, {"tool": call.get("tool_name"), "files": files, "decision": "pass", "why": "no_rule"})


from lockstep.plumbing.hook_clients import format_client_result as _format_client_result, normalize_antigravity as _normalize_antigravity


def main() -> int:
    if "--would-block" in sys.argv[1:]:
        return print_would_block_counts(sys.argv[1:], find_root(Path.cwd()) or Path.cwd())
    t0 = time.monotonic()
    parser = argparse.ArgumentParser(prog="lockstep-hook")
    parser.add_argument("--client", choices=("claude", "codex", "openhands", "antigravity"), default="claude")
    args = parser.parse_args()
    call = json.load(sys.stdin)
    if args.client == "antigravity":
        call = _normalize_antigravity(call)
    elif args.client == "openhands" and not call.get("cwd"):
        call["cwd"] = call.get("working_dir") or os.getcwd()
    global _CALL_ID
    _CALL_ID = call.get("tool_use_id")
    _PENDING.clear()
    tool_input = call.get("tool_input") or {}
    if (args.client == "openhands" and call.get("tool_name") == FILE_EDITOR
            and tool_input.get("command") == "view" and tool_input.get("path")):
        result = decide_shell(call, "cat -- " + shlex.quote(str(tool_input["path"])))
    else:
        result = decide(call)
    if not _PENDING:
        _log_pass(call)
    if _PENDING:
        root, record = _PENDING.pop()
        record["message"] = _LAST.get("message")
        record["client"] = args.client
        record["elapsed_ms"] = max(0, int((time.monotonic() - t0) * 1000))
        if (command := shell_command(call)) is not None:
            record.setdefault("command", command[:_COMMAND_CHARS])
        _write_log(root, record)
    if (formatted := _format_client_result(args.client, result)) is not None:
        print(json.dumps(formatted))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
