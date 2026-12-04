"""Agent edit hook (Claude Code and Codex PreToolUse): warn about, or refuse, edits outside the plan (behavior 5.1).

Reads the tool call on stdin. Hands over OpenSpec requirement text (via `Implements:`) or legacy `.aes/target.yaml`
plan context. Always refuses writes to append-only change-log entries or `.aes` (`lockstep.change_log`, behavior 4.2).
Refuses (or warns under `guard.mode: warn`, decision D7) on: unplanned governed files (`lockstep.unplanned_files`),
hand edits to `.aes/target.yaml` (`lockstep.plan_edit`), shell writes to unplanned/planned files (`lockstep.shell_targets`),
or stale projected docstrings (`lockstep.stale_edit`; `PCW_BLOCK_STALE=0` disables). Guard mode order: `PCW_MODE`,
then `guard.mode` in `lockstep.yaml`, then `warn` (always blocking `fixed:` globs). Appends every decision to
`hook-<date>.jsonl` outside the checkout (`log_dir()`); `--would-block [--days 14]` summarizes would-block counts.

Implements: lockstep-guard/the-edit-hook-names-the-home-of-a-misplaced-document, lockstep-guard/handing-over-text-never-approves-an-edit, lockstep-guard/the-edit-guard-logs-outside-the-checkout, lockstep-checks/lockstep-installs-from-aes-canonical, lockstep-guard/a-refusal-lists-the-files-the-plan-allows, lockstep-guard/an-unplanned-file-is-refused-where-the-plan-marks-it-fixed-and-warned-about-elsewhere, lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start, lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shlex
import sys
from collections.abc import Iterator
from pathlib import Path

from lockstep.aes_bridge import artifact_for_path, context, find_root, plan_name
from lockstep.change_log import entry_edit_reason
from lockstep.cogtext import render
from lockstep.layout_plan import has_layout
from lockstep.change_list import change_list
from lockstep.change_list import render as render_changes
from lockstep.decisions import packet as decision_packet
from lockstep.openspec_text import find_spec_root, requirement_packet
from lockstep.shell_targets import shell_write_words, written_paths
from lockstep.side_file import guard_feature_mode, load_side_file
from lockstep.stale_edit import projection_stale, stale_reason, stops_edits
from lockstep.unplanned_files import allowed_listing, unplanned_reason

# Prefixed to the refusal text when the hook only warns (behavior 5.1, decision D7).
WARN_PREFIX = "Lockstep would block this edit (warn mode): "
# Added to every refusal and warning, so an agent that is stopped knows where to look next (behavior 6.1, Q20).
_WIKI_POINTER = ("To see what the plan asks for and which files and tests do it, start from the project's wiki: "
                 "`python -m lockstep.wiki` prints it, each section a question linking down to the requirement, its files and its test.")
_LAYOUT_POINTER = ("To see what the plan asks for, read the `layout:` rows in lockstep.yaml; "
                   "`uv run lockstep show <file>` prints a file's requirements and the tests that check them.")

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "shell", "local_shell", "exec_command",
               "terminal"}  # OpenHands' shell tool; its input is {"command": ...}
# OpenHands' file tool: {"command": "view"|"create"|"str_replace"|"insert"|"undo_edit", "path": ...}.
FILE_EDITOR = "file_editor"
PATCH_PATH = re.compile(r"^\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+)$", re.M)
# Declared by the plan; the shell parser that judges commands is `lockstep.shell_targets` (behavior 5.1).
REDIRECT = re.compile(r"(?:^|\s)\d?>>?(?!&)\s*([^\s;&|]+)")
TEE = re.compile(r"\btee\s+(?:-a\s+)?([^\s;&|]+)")
IN_PLACE = re.compile(r"\bsed\s+-i|\bperl\s+-[a-z]*i|\bmv\b|\bcp\b|\brm\b|\btruncate\b|\btouch\b|"
                      r"\bpython3?\s+-(?:\s|$|c)|\bpython3?\s+-\s*<<|open\(|write_text|\.write\(")


def shell_writes(command: str, path: str) -> bool:
    """True when the command writes `path` (as written, or as the tail of a longer path), by `lockstep.shell_targets`."""
    want = os.path.normpath(path)
    return any((w := os.path.normpath(word)) == want or w.endswith("/" + want) for word in shell_write_words(command))


def paths_from_call(call: dict) -> list[str]:
    tool = call.get("tool_name", "")
    tin = call.get("tool_input") or {}
    if tool in EDIT_TOOLS and tin.get("file_path"):
        return [tin["file_path"]]
    if tool == FILE_EDITOR and tin.get("path") and tin.get("command") != "view":
        return [tin["path"]]
    if tool == "apply_patch":
        patch = tin.get("input") or tin.get("patch") or tin.get("command") or ""
        if isinstance(patch, list):
            patch = "\n".join(map(str, patch))
        return PATCH_PATH.findall(patch)
    return []


def shell_command(call: dict) -> str | None:
    if call.get("tool_name", "") not in SHELL_TOOLS:
        return None
    cmd = (call.get("tool_input") or {}).get("command") or ""
    return " ".join(map(str, cmd)) if isinstance(cmd, list) else str(cmd)


_CALL_ID: str | None = None
_LAST: dict = {}


_PENDING: list = []


LOG_DIR = ".lockstep"  # the guard's old in-checkout log folder (Q23); `--would-block` still counts what is there
OLD_LOG_DIR = ".pcw"  # where it logged before that; still counted
LOG_DIR_ENV = "LOCKSTEP_LOG_DIR"  # override: log exactly in this folder


def _main_checkout(root: Path) -> Path:
    """The repository's main checkout, the same for every worktree of it (issue #974).

    A worktree's `.git` is a file `gitdir: <main>/.git/worktrees/<name>` (or `<main>.git/worktrees/<name>`
    for a bare repository); the main checkout is read from that path without running git, so a log
    survives the worktree being removed after merge. Anything else is its own main checkout.
    """
    dot_git = root / ".git"
    if dot_git.is_file():
        line = dot_git.read_text(encoding="utf-8", errors="replace").strip()
        if line.startswith("gitdir:"):
            gitdir = Path(line.removeprefix("gitdir:").strip())
            if not gitdir.is_absolute():
                gitdir = (root / gitdir).resolve()
            common = gitdir.parent.parent
            if gitdir.parent.name == "worktrees":
                if common.name == ".git":
                    return common.parent
                if common.name.endswith(".git"):
                    return common.parent / common.name.removesuffix(".git")
    return root.resolve()


def log_dir(root: Path) -> Path:
    """Where the guard logs for project `root`: `$LOCKSTEP_LOG_DIR` when set (a relative value is read from
    `root`), else `${XDG_STATE_HOME:-~/.local/state}/lockstep/<main checkout's folder name>/`, outside the
    checkout (issue #974)."""
    override = os.environ.get(LOG_DIR_ENV, "").strip()
    if override:
        folder = Path(override).expanduser()
        return folder if folder.is_absolute() else root / folder
    state = os.environ.get("XDG_STATE_HOME", "").strip() or str(Path.home() / ".local" / "state")
    return Path(state).expanduser() / "lockstep" / _main_checkout(root).name


def log(root: Path, record: dict) -> None:
    """Queue the decision; main() writes it with the exact message the agent receives."""
    _PENDING.append((root, record))


def _write_log(root: Path, record: dict) -> None:
    """Append the record; a folder that cannot be written is reported on stderr and never stops the call."""
    record = {"at": dt.datetime.now(dt.timezone.utc).isoformat(), "tool_use_id": _CALL_ID,
              "project": str(root), "repository": str(_main_checkout(root)), **record}
    try:
        folder = log_dir(root)
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / f"hook-{dt.date.today().isoformat()}.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except (OSError, RuntimeError) as exc:
        print(f"lockstep-hook: could not write the guard log ({exc}); set {LOG_DIR_ENV} to a writable folder",
              file=sys.stderr)


def _guard_override() -> str:
    return os.environ.get("PCW_MODE", "").strip().lower()


def _guard_is_off(root: Path | None) -> bool:
    override = _guard_override()
    if override:
        return override == "off"
    if root is None:
        return False
    try:
        side = load_side_file(root)
    except ValueError:
        return False
    if side is None or side.guard_mode != "off":
        return False
    return not any(mode != "off" for _, mode in side.guard_features)


def _feature_mode(root: Path | None, feature: str) -> str:
    env = _guard_override()
    if root is None:
        return guard_feature_mode(None, feature, env_override=env)
    try:
        side = load_side_file(root)
    except ValueError:
        return "block"
    return guard_feature_mode(side, feature, env_override=env)


def _handover_on(root: Path | None) -> bool:
    return _feature_mode(root, "context_handover") != "off"


def _fixed_blocks(side, rel: str, feature: str | None) -> bool:
    if side is None:
        return False
    if feature is not None and feature in dict(side.guard_features):
        return False
    return any(fnmatch.fnmatchcase(rel, glob) for glob in side.fixed)


def blocks(root: Path, rel: str, *, feature: str | None = None) -> bool:
    """True when the guard refuses an edit to `rel` rather than warning or skipping."""
    env = _guard_override()
    if env not in ("", "block", "warn", "off"):
        print(f"lockstep-hook: invalid PCW_MODE {env!r}; expected block, warn or off; using block", file=sys.stderr)
        return True
    if env == "off":
        return False
    try:
        side = load_side_file(root)
    except ValueError:
        return True
    if feature is not None:
        fmode = guard_feature_mode(side, feature, env_override=env)
        return fmode == "block" if fmode != "warn" else _fixed_blocks(side, rel, feature)
    mode = env or (side.guard_mode if side is not None else None)
    return mode == "block" or (mode != "off" and _fixed_blocks(side, rel, None))


def _with_allowed(root: Path, rel: str, reason: str) -> str:
    """`reason` followed by the files the plan does allow, so the agent sees what it may write instead."""
    listing = allowed_listing(root, rel)
    return f"{reason}\n\n{listing}" if listing else reason


def _refuse_or_warn(root: Path, rel_files: list[str], record: dict, reason: str, extra: str | None = None,
                    *, feature: str | None = None) -> dict:
    """Deny when any of `rel_files` blocks; otherwise allow, hand the refusal over as a warning, log would_block."""
    reason = f"{reason}\n\n{_LAYOUT_POINTER if has_layout(root) else _WIKI_POINTER}"
    if any(blocks(root, r, feature=feature) for r in rel_files):
        log(root, {**record, "decision": "deny"})
        return _out("deny", reason, extra)
    log(root, {**record, "decision": "would_block"})
    return _out("allow", None, WARN_PREFIX + reason + (f"\n\n{extra}" if extra else ""))


def _rel_in_root(root: Path, path: Path) -> str | None:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return None


def _log_entry_writes(root: Path, cwd: Path, command: str) -> list[str]:
    """The change-log paths (relative to root) that `command` writes, by the paths `lockstep.shell_targets` finds.

    A command that only names an entry (`git add <entry> && git commit -m "... rm ..."`, `cat <entry>`)
    does not write it; `rm` and `git rm` of an entry count, since append-only history is never removed.
    """
    hits: list[str] = []
    for path in written_paths(command, cwd) + _removed_paths(command, cwd):
        rel = _rel_in_root(root, path)
        if rel and entry_edit_reason(root, rel) and rel not in hits:
            hits.append(rel)
    return hits


def _removed_paths(command: str, cwd: Path) -> list[Path]:
    """Paths named by `rm` and `git rm` simple commands, resolved against `cwd` and following `cd`/`pushd`."""
    from lockstep.shell_targets import _resolve_path, _step_cd, segments
    here, out = cwd, []
    for segment in segments(command):
        moved = _step_cd(segment, here)
        if moved is not None:
            here = moved
            continue
        try:
            words = shlex.split(segment.split("\n", 1)[0])
        except ValueError:
            continue
        while words and (words[0] in {"sudo", "command", "env"} or "=" in words[0]):
            words = words[1:]
        if words[:2] == ["git", "rm"]:
            words = words[1:]
        if words[:1] == ["rm"]:
            out += [_resolve_path(w, here) for w in words[1:] if not w.startswith("-")]
    return out


def _ignored(root: Path, rel: str) -> bool:
    import subprocess
    try:
        return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel],
                              capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _shell_write_targets(root: Path, cwd: Path, command: str) -> list[str]:
    """Files inside the project (relative to `root`) that `command` writes, following `cd`; git-ignored ones left out.

    Shell parsing, not meaning (`lockstep.shell_targets`, ported from code2check's guard): redirect and
    tee targets, what `mv`, `touch`, `cp` (destination only), `sed -i` and the like write, and the paths
    named by code in the command that calls something that writes.
    """
    hits: list[str] = []
    for path in written_paths(command, cwd):
        rel = _rel_in_root(root, path)
        if rel is None or rel in hits or rel == "." or path.is_dir() or _ignored(root, rel):
            continue
        hits.append(rel)
    return hits


_PY_PATH = re.compile(r"[\w./-]+\.py\b")


def _shell_spec_text(call: dict, cwd: Path, command: str) -> dict | None:
    """With OpenSpec specs and no plan: hand over the requirement text of each implementing file the command names.

    Agents read and rewrite files from the shell (`cat`, `cat > f <<EOF`, `sed -i`) as often as with the edit tool,
    so the text must reach them on both routes. The named files are the shell parser's write targets plus each
    `.py` path in the command, resolved after its `cd`s; nothing is refused.

    Implements: lockstep-guard/agents-get-requirement-text-from-the-shell-too
    """
    spec_root = find_spec_root(cwd)
    if spec_root is None or not _handover_on(_side_root(cwd) or spec_root):
        return None
    names = set(_shell_write_targets(spec_root, cwd, command))
    dirs = [cwd] + [cwd / d for d in re.findall(r"\bcd\s+([\w./-]+)", command)]
    for token in _PY_PATH.findall(command):
        for base in dirs:
            path = (base / token).resolve()
            if path.is_file() and path.is_relative_to(spec_root.resolve()):
                rel = path.relative_to(spec_root.resolve()).as_posix()
                if not _ignored(spec_root, rel):
                    names.add(rel)
    ids: list[str] = []
    decisions: list[str] = []
    texts: list[str] = []
    for rel in sorted(names):
        found, text = requirement_packet(spec_root, spec_root / rel)
        governing, governed = decision_packet(spec_root, rel, found)
        ids += [i for i in found if i not in ids]
        decisions += [d for d in governing if d not in decisions]
        texts += [x for x in (text, governed) if x]
    if not texts:
        return None
    log(spec_root, {"tool": call.get("tool_name"), "files": sorted(names), "decision": "allow",
                    "why": "openspec_text", "requirements": ids, **({"decisions": decisions} if decisions else {})})
    return _out("allow", None, "\n\n".join(texts))


def _fact_block(text: str, ident: str) -> str | None:
    """Return the exact `<!-- lockstep facts: ident -->...<!-- /lockstep facts: ident -->` span, or None."""
    start, end = f"<!-- lockstep facts: {ident} -->", f"<!-- /lockstep facts: {ident} -->"
    i = text.find(start)
    if i < 0:
        return None
    j = text.find(end, i + len(start))
    return text[i:j + len(end)] if j >= 0 else None


def _derived_target_reason(root: Path, rel: str, call: dict, path: Path | None = None) -> str | None:
    """Refusal reason when an edit/shell write touches a derived `generated/` file or `<!-- lockstep facts: -->` block.

    Implements: lockstep-guard/derived-projection-targets-are-read-only-at-edit-time
    """
    from lockstep.side_file import _read
    try:
        raw = _read(root) or {}
    except ValueError:
        raw = {}
    raw_projs = raw.get("projections")
    projs = raw_projs if isinstance(raw_projs, list) else []
    rows = [r for r in projs if isinstance(r, dict) and str(r.get("target") or "").strip("/") == rel]
    if rel.startswith("generated/") and not _ignored(root, rel):
        if rows:
            sources = ", ".join(dict.fromkeys(str(r.get("source")) for r in rows if r.get("source")))
            return (f"{rel} is generated from {sources}. Edit the owning source file instead, then run "
                    "`uv run lockstep refresh` (or `uv run lockstep check project`).")
        return (f"{rel} is generated output (never edit by hand). Edit the owning source in `openspec/specs/` or "
                "`lockstep.yaml`, then run `uv run lockstep check project`.")
    if not rows:
        return None
    if path is None or shell_command(call) is not None:
        sources = ", ".join(dict.fromkeys(str(r.get("source")) for r in rows if r.get("source")))
        return (f"{rel} holds projected fact block(s) owned by {sources}. Edit the owning source file instead "
                "and run `uv run lockstep refresh`.")
    from lockstep.symbol_gate import text_after
    before = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    after = text_after(call, path)
    if after is None:
        return None
    for row in rows:
        ident, src = str(row.get("id") or ""), str(row.get("source") or "its owning source")
        if ident and _fact_block(before, ident) != _fact_block(after, ident):
            return (f"The `<!-- lockstep facts: {ident} -->` block in {rel} is projected from `{src}` "
                    f"(source of truth). Edit `{src}` instead, then run `uv run lockstep refresh`.")
    return None


def _side_root(start: Path) -> Path | None:
    """Nearest directory at or above `start` holding `lockstep.yaml` (with or without `layout:`)."""
    start = start.resolve()
    for candidate in [start, *start.parents]:
        if (candidate / "lockstep.yaml").is_file():
            return candidate
    return None


def _derived_outcome(root: Path, reason: str, record: dict) -> dict | None:
    """Apply `guard.derived_targets` (`block`, `warn`, or `off`) to a derived-target violation."""
    mode = _feature_mode(root, "derived_targets")
    if mode == "off":
        return None
    if mode == "warn":
        log(root, {**record, "decision": "would_block"})
        return _out("allow", None, WARN_PREFIX + reason)
    log(root, {**record, "decision": "deny"})
    return _out("deny", reason)


def _shell_derived_refusal(root: Path, targets: list[str], call: dict) -> dict | None:
    """Refuse or warn when a shell write targets a derived file or projected fact block."""
    if _feature_mode(root, "derived_targets") == "off":
        return None
    for rel in targets:
        if derived := _derived_target_reason(root, rel, call):
            return _derived_outcome(root, derived, {"tool": call.get("tool_name"), "files": [rel], "why": "derived_target"})
    return None


def _edit_prechecks(call: dict, root: Path, rel: str, path: Path) -> dict | None:
    """Refuse or warn for log-entry, derived-target, or hand plan-file edits."""
    if entry := entry_edit_reason(root, rel):
        log(root, {"file": rel, "decision": "deny", "why": "log_entry"})
        return _out("deny", entry)
    if _feature_mode(root, "derived_targets") != "off" and (derived := _derived_target_reason(root, rel, call, path)):
        return _derived_outcome(root, derived, {"file": rel, "why": "derived_target"})
    if hand := _plan_edit(call, root, rel, path):
        return _refuse_or_warn(root, [rel], {"file": rel, "why": "plan_edit"}, hand)
    return None


def _layout_free_shell(call: dict, cwd: Path, command: str) -> dict | None:
    """Narrow PreToolUse shell handling when no `.aes/` or `layout:` plan exists: guard derived targets and document_homes, hand over OpenSpec text."""
    if (side_root := _side_root(cwd)) is not None and not _guard_is_off(side_root):
        targets = _shell_write_targets(side_root, cwd, command)
        if denied := _shell_derived_refusal(side_root, targets, call):
            return denied
        if _feature_mode(side_root, "document_homes") != "off":
            from lockstep.layout_plan import misplaced_document
            for rel in targets:
                if not _ignored(side_root, rel) and (home := misplaced_document(side_root, rel)):
                    return _refuse_or_warn(side_root, [rel], {"tool": call.get("tool_name"), "files": [rel], "why": "document_home"},
                                           home, feature="document_homes")
    return _shell_spec_text(call, cwd, command)


def _layout_free_edit(call: dict, start: Path, path: Path, spec_root: Path | None, spec_ids: list[str], spec_text: str) -> tuple[dict | None, str | None]:
    """Narrow PreToolUse edit handling when no `.aes/` or `layout:` plan exists: guard derived targets and document_homes, allow normal edits."""
    side_root = _side_root(start)
    if side_root is not None and not _guard_is_off(side_root):
        if (rel := _rel_in_root(side_root, path)):
            if _feature_mode(side_root, "derived_targets") != "off" and (derived := _derived_target_reason(side_root, rel, call, path)):
                return _derived_outcome(side_root, derived, {"file": rel, "why": "derived_target"}), None
            if _feature_mode(side_root, "document_homes") != "off":
                from lockstep.layout_plan import misplaced_document
                if not _ignored(side_root, rel) and (home := misplaced_document(side_root, rel)):
                    extra = spec_text if _handover_on(side_root) else None
                    return _refuse_or_warn(side_root, [rel], {"file": rel, "why": "document_home"}, home, extra or None,
                                           feature="document_homes"), None
    if spec_root is None or not _handover_on(side_root or spec_root):
        return None, None
    rel = _rel_in_root(spec_root, path)
    if rel is None:
        return None, None
    governing, governed = decision_packet(spec_root, rel, spec_ids)
    if not spec_ids and not governing:
        return None, None
    log(spec_root, {"file": rel, "decision": "allow", "why": "openspec_text", "requirements": spec_ids,
                    **({"decisions": governing} if governing else {})})
    return None, "\n\n".join(x for x in (spec_text, governed) if x)


def _shell_planned_outcome(call: dict, root: Path, named: list[tuple[str, str]], targets: list[str]) -> dict | None:
    written = [r for r, _ in named if r in targets]
    if written and _feature_mode(root, "unplanned_files") != "off":
        names = ", ".join(written)
        return _refuse_or_warn(root, written, {"tool": call.get("tool_name"), "files": [r for r, _ in named], "why": "shell_write"},
                               f"This command writes {names}, a planned file, from the shell, which skips the plan check. "
                               "Use the Edit tool for planned files so you are handed their requirement first.",
                               feature="unplanned_files")
    if not _handover_on(root):
        return None
    texts = [_spec_packet(root, root / rel)[2] or f"Plan for {rel} ({art}), from {plan_name(root)}:\n" + "\n".join(render(context(root, art))[2:])
             for rel, art in named]
    log(root, {"tool": call.get("tool_name"), "files": [r for r, _ in named], "decision": "allow", "why": "shell_read"})
    return _out("allow", None, "\n\n".join(texts))


def decide_shell(call: dict, command: str) -> dict | None:
    """A shell command that names a planned file: hand over its plan; refuse writes (they would skip this hook)."""
    from lockstep.aes_bridge import target

    cwd = Path(call.get("cwd") or os.getcwd())
    root = find_root(cwd)
    if _guard_is_off(root or _side_root(cwd)):
        return None
    if root is None:
        return _layout_free_shell(call, cwd, command)
    if entries := _log_entry_writes(root, cwd, command):
        log(root, {"tool": call.get("tool_name"), "files": entries, "decision": "deny", "why": "log_entry"})
        return _out("deny", entry_edit_reason(root, entries[0]))
    targets = _shell_write_targets(root, cwd, command)
    if derived_out := _shell_derived_refusal(root, targets, call):
        return derived_out
    if _feature_mode(root, "unplanned_files") != "off":
        if unplanned := [(rel, why) for rel in targets for why in [unplanned_reason(root, rel)] if why]:
            rels = [rel for rel, _ in unplanned]
            reason = f"This command writes {', '.join(rels)} from the shell. {unplanned[0][1]}"
            return _refuse_or_warn(root, rels, {"tool": call.get("tool_name"), "files": rels, "why": "shell_unplanned"},
                                   _with_allowed(root, rels[0], reason), feature="unplanned_files")
    named = [(a["locator"]["exact_path"], a["id"]) for a in target(root).get("planned_artifacts") or []
             if a.get("locator", {}).get("exact_path")
             and (a["locator"]["exact_path"] in command or a["locator"]["exact_path"] in targets)]
    if not named:
        if targets:
            log(root, {"tool": call.get("tool_name"), "files": targets, "decision": "pass", "why": "shell_write_unruled"})
        return None
    return _shell_planned_outcome(call, root, named, targets)


def _spec_packet(start: Path, path: Path) -> tuple[Path | None, list[str], str]:
    """(spec root, IDs, text) of the OpenSpec requirements `path` implements (behavior 3.7); no root, [] and "" without specs."""
    spec_root = find_spec_root(start)
    if spec_root is None:
        return None, [], ""
    return (spec_root, *requirement_packet(spec_root, path))


def _changes(root: Path) -> str:
    """Behavior 3.5's list of every file the plan change touches; the refusal still goes out if it fails."""
    try:
        return render_changes(change_list(root))
    except Exception as exc:  # noqa: BLE001 - the stale refusal must reach the agent either way
        return f"(The list of files this plan change touches could not be built: {exc})"


def _enabled_edit_paths(call: dict) -> Iterator[tuple[Path, Path, Path | None]]:
    """Yield each edit path and its roots where the guard is enabled."""
    cwd = Path(call.get("cwd") or os.getcwd())
    for raw in paths_from_call(call):
        path = Path(raw) if Path(raw).is_absolute() else cwd / raw
        start = path.parent if path.parent.exists() else cwd
        root = find_root(start)
        if not _guard_is_off(root or _side_root(start)):
            yield path, start, root


def _planned_edit_outcome(call: dict, root: Path, rel: str, path: Path, art: str,
                          spec_ids: list[str], spec_text: str, governing: list[str], governed: str) -> tuple[dict | None, str | None]:
    ctx, layout = context(root, art), has_layout(root)
    after = ("After editing: `uv run lockstep check project` (regenerate docstrings)" if layout else
             "After editing: `make project` (regenerate docstrings) and "
             + " ".join(f"`aes evidence record {vs['id']}`" for vs in ctx.get("verification_subjects", [])))
    packet = "\n".join([spec_text or f"Plan for {rel} ({art}), from {plan_name(root)}:\n" + "\n".join(render(ctx)[2:]),
                        *(["", governed] if governed else []), "", after])
    stale = projection_stale(root, rel)
    if stale and stops_edits():
        reason = (f"The generated requirement text in {rel} is out of date with the plan ({stale}). Run "
                  f"`uv run lockstep check project` to regenerate it, then retry.\n\n{packet}" if layout
                  else stale_reason(rel, stale, packet) + "\n\n" + _changes(root))
        return _refuse_or_warn(root, [rel], {"file": rel, "artifact": art, "why": "stale_projection"}, reason), None
    added = _added_symbols(call, root, rel, path) if _feature_mode(root, "symbols") != "off" else []
    if added:
        return _refuse_or_warn(root, [rel], {"file": rel, "artifact": art, "why": "symbols"}, " ".join(added),
                               packet if _handover_on(root) else None, feature="symbols"), None
    if not _handover_on(root):
        return None, None
    log(root, {"file": rel, "artifact": art, "decision": "allow", "stale": bool(stale),
               "text_from": "openspec" if spec_ids else "aes", **({"requirements": spec_ids} if spec_ids else {}),
               **({"decisions": governing} if governing else {})})
    return None, packet


def decide(call: dict) -> dict | None:
    if (command := shell_command(call)) is not None:
        return decide_shell(call, command)
    allowed: list[str] = []  # each allowed path's text; a later path in the same call can still be refused
    for path, start, root in _enabled_edit_paths(call):
        spec_root, spec_ids, spec_text = _spec_packet(start, path)
        if root is None:
            denied, packet = _layout_free_edit(call, start, path, spec_root, spec_ids, spec_text)
            if denied is not None:
                return denied
            if packet:
                allowed.append(packet)
            continue
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        governing, governed = decision_packet(spec_root, rel, spec_ids) if spec_root is not None else ([], "")
        if precheck := _edit_prechecks(call, root, rel, path) or _out_of_place(root, rel, spec_text, governed):
            return precheck
        if (art := artifact_for_path(root, rel)) is None:
            if _handover_on(root) and (spec_ids or governing):
                log(root, {"file": rel, "decision": "allow", "why": "openspec_text", "requirements": spec_ids,
                           **({"decisions": governing} if governing else {})})
                allowed.append("\n\n".join(x for x in (spec_text, governed) if x))
            continue
        denied, packet = _planned_edit_outcome(call, root, rel, path, art, spec_ids, spec_text, governing, governed)
        if denied is not None:
            return denied
        if packet:
            allowed.append(packet)
    return _out("allow", None, "\n\n".join(x for x in allowed if x)) if allowed else None


def _out_of_place(root: Path, rel: str, spec_text: str, governed: str) -> dict | None:
    """The answer for a file the plan does not declare, or a document outside every home (warn or refuse); else None."""
    from lockstep.layout_plan import misplaced_document
    extra_spec = spec_text if _handover_on(root) else None
    if _feature_mode(root, "unplanned_files") != "off" and (unplanned := unplanned_reason(root, rel)):
        return _refuse_or_warn(root, [rel], {"file": rel, "why": "unplanned"}, _with_allowed(root, rel, unplanned),
                               extra_spec or None, feature="unplanned_files")
    if _feature_mode(root, "document_homes") == "off":
        return None
    home = misplaced_document(root, rel) if has_layout(root) and artifact_for_path(root, rel) is None else None
    text = ("\n\n".join(x for x in (spec_text, governed) if x) or None) if _handover_on(root) else None
    return _refuse_or_warn(root, [rel], {"file": rel, "why": "document_home"}, home, text,
                           feature="document_homes") if home and not _ignored(root, rel) else None


def _plan_edit(call: dict, root: Path, rel: str, path: Path) -> str | None:
    """Behavior 3.8: an edit by hand to the plan file, with every file and symbol linked to what it changes."""
    from lockstep.plan_edit import plan_edit_reason
    from lockstep.symbol_gate import text_after

    after = text_after(call, path) if rel == ".aes/target.yaml" else None
    return plan_edit_reason(root, rel, after) if after is not None else None


def _added_symbols(call: dict, root: Path, rel: str, path: Path) -> list[str]:
    """Behavior 5.5: what this edit adds against the plan's exports and declared signatures."""
    from lockstep.symbol_gate import added_symbol_problems, text_after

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


def would_block_counts(root: Path, days: int = 14) -> dict[str, int]:
    """Per day (ISO date), how many hook decisions in the last `days` days were would_block; days with none are left out."""
    since = dt.date.today() - dt.timedelta(days=days - 1)
    counts: dict[str, int] = {}
    repository = str(_main_checkout(root))
    folders = dict.fromkeys(f.resolve() for f in (log_dir(root), root / LOG_DIR, root / OLD_LOG_DIR))
    for path in sorted(p for folder in folders for p in folder.glob("hook-*.jsonl")):
        day = path.stem.removeprefix("hook-")
        try:
            if dt.date.fromisoformat(day) < since:
                continue
        except ValueError:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
                # a shared folder holds every worktree and any same-named repository; count this one only
                if rec.get("decision") == "would_block" and rec.get("repository", repository) == repository:
                    counts[day] = counts.get(day, 0) + 1
            except (ValueError, AttributeError):
                continue
    return counts


def _print_counts(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pcw-hook --would-block",
                                     description="Per-day count of edits the hook would have refused (warn mode).")
    parser.add_argument("--would-block", action="store_true")
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args(argv)
    root = find_root(Path.cwd()) or Path.cwd()
    counts = would_block_counts(root, args.days)
    today = dt.date.today()
    for back in range(args.days - 1, -1, -1):
        day = (today - dt.timedelta(days=back)).isoformat()
        print(f"{day} {counts.get(day, 0)}")
    print(f"total {sum(counts.values())} would_block in {args.days} days ({log_dir(root)})")
    return 0


_COMMAND_CHARS = 500  # how much of a shell command a log line keeps: enough to read what the call did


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


_ANTIGRAVITY_WRITE_TOOLS = {"write_file", "write_to_file"}
_ANTIGRAVITY_EDIT_TOOLS = {"edit_file", "replace_file_content", "multi_replace_file_content"}


def _normalize_antigravity(payload: dict) -> dict:
    """Translate Antigravity camelCase PreToolUse/PostToolUse payloads into Lockstep's tool_name/tool_input shape."""
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return payload
    name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        args = {}
    base = {"cwd": payload.get("cwd") or os.getcwd(), "tool_use_id": tool_call.get("id") or payload.get("tool_use_id")}
    if name == "run_command":
        return {**base, "tool_name": "Bash", "tool_input": {"command": args.get("CommandLine") or args.get("command") or ""}}
    if name in _ANTIGRAVITY_WRITE_TOOLS or name in _ANTIGRAVITY_EDIT_TOOLS:
        path = args.get("Path") or args.get("TargetFile") or args.get("file_path") or args.get("path") or ""
        return {**base, "tool_name": "Write" if name in _ANTIGRAVITY_WRITE_TOOLS else "Edit",
                "tool_input": {"file_path": path}}
    return {**base, "tool_name": name, "tool_input": args}


def _format_client_result(client: str, result: dict | None) -> dict | None:
    """Format an internal PreToolUse verdict for `client` (`claude`, `codex`, `openhands`, `antigravity`)."""
    if result is None:
        return {"decision": "allow"} if client in ("openhands", "antigravity") else None
    output = result["hookSpecificOutput"]
    if client == "antigravity":
        ans = {"decision": output.get("permissionDecision", "allow")}
        if msg := output.get("permissionDecisionReason") or output.get("additionalContext"):
            ans["reason"] = msg
        return ans
    if client == "openhands":
        ans = {"decision": output.get("permissionDecision", "allow")}
        for src, dst in (("permissionDecisionReason", "reason"), ("additionalContext", "additionalContext")):
            if output.get(src):
                ans[dst] = output[src]
        return ans
    # Codex rejects permissionDecision:allow without updatedInput and drops its context; Claude Code reads allow as
    # bypassing the user's permission prompt. Emit context-only on allow while keeping deny/reason intact.
    trimmed = dict(output)
    if trimmed.get("permissionDecision") == "allow":
        trimmed.pop("permissionDecision")
        trimmed.pop("permissionDecisionReason", None)
    return {**result, "hookSpecificOutput": trimmed}


def main() -> int:
    if "--would-block" in sys.argv[1:]:
        return _print_counts(sys.argv[1:])
    parser = argparse.ArgumentParser(prog="pcw-hook")
    parser.add_argument("--client", choices=("claude", "codex", "openhands", "antigravity"), default="claude")
    args = parser.parse_args()
    call = json.load(sys.stdin)
    if args.client == "antigravity":
        call = _normalize_antigravity(call)
    elif args.client == "openhands" and not call.get("cwd"):
        call["cwd"] = call.get("working_dir") or os.getcwd()
    global _CALL_ID
    _CALL_ID = call.get("tool_use_id")
    _PENDING.clear()  # one call per run; a decision queued outside main() (a direct decide()) is not this call's
    tool_input = call.get("tool_input") or {}
    if (args.client == "openhands" and call.get("tool_name") == FILE_EDITOR
            and tool_input.get("command") == "view" and tool_input.get("path")):
        result = decide_shell(call, "cat -- " + shlex.quote(str(tool_input["path"])))
    else:
        result = decide(call)
    if not _PENDING:  # Q21: a call let through with nothing to say is logged too, so the log holds every call seen
        _log_pass(call)
    if _PENDING:  # a decision, or a call let through with no rule for it (Q22, Q21: every pass is logged)
        root, record = _PENDING.pop()
        record["message"] = _LAST.get("message")
        if (command := shell_command(call)) is not None:
            record.setdefault("command", command[:_COMMAND_CHARS])
        _write_log(root, record)
    if (formatted := _format_client_result(args.client, result)) is not None:
        print(json.dumps(formatted))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
