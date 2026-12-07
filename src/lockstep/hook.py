"""Agent edit hook (Claude Code, Codex, OpenHands, and Antigravity PreToolUse): guard derived targets and warn or refuse unplanned edits.

Reads the tool call on stdin. Refuses (or warns under `guard.mode: warn`) on: direct edits to derived
`generated/` or `<!-- lockstep facts: -->` targets, unplanned governed files (`lockstep.unplanned_files`),
misplaced documents (`document_homes:`), shell writes to unplanned/planned files (`lockstep.shell_targets`),
or undeclared public symbols (`lockstep.symbol_gate`). Concise requirement statements live in synced `.py`
docstrings (`lockstep check project` / `PostToolUse` `lockstep refresh`), so normal edits receive no prose
injection at edit time. Guard mode order: `PCW_MODE`, then `guard.mode` / `guard.<feature>` in `lockstep.yaml`,
then defaults (`derived_targets` blocks, others warn unless matched by `fixed:` globs). Appends every decision
to `hook-<date>.jsonl` outside the checkout (`log_dir()`); `--would-block [--days 14]` summarizes would-block counts.

Implements: lockstep-guard/the-edit-hook-names-the-home-of-a-misplaced-document, lockstep-guard/handing-over-text-never-approves-an-edit, lockstep-guard/the-edit-guard-logs-outside-the-checkout, lockstep-checks/lockstep-installs-from-aes-canonical, lockstep-guard/a-refusal-lists-the-files-the-plan-allows, lockstep-guard/an-unplanned-file-is-refused-where-the-plan-marks-it-fixed-and-warned-about-elsewhere, lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start, lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off

Requirement text (generated):
    lockstep-guard/the-edit-hook-names-the-home-of-a-misplaced-document: When `lockstep.yaml`
        declares `document_homes:` and an agent writes a Markdown file (via Edit/Write tools or
        shell redirection/commands, in both layout-free and `layout:` repositories) that sits under
        no home (the same rule as the layout check, for a file no layout row names and git does not
        ignore), the edit hook SHALL let the write through with a warning that names each home and
        what belongs there, and log `would_block`, unless the guard mode is `block`, where it SHALL
        refuse the write.
    lockstep-guard/handing-over-text-never-approves-an-edit: When the edit hook lets a call through
        with only a warning (`warn`-mode guard warning for unplanned files, misplaced documents,
        symbols, or derived targets), its answer to Claude Code and to Codex SHALL carry that
        warning without a `permissionDecision`, so the agent's own permission settings still decide
        whether the edit runs; a refusal SHALL keep `permissionDecision: deny` and its reason.
    lockstep-guard/the-edit-guard-logs-outside-the-checkout: The edit guard SHALL append its
        decision log to `hook-<date>.jsonl` in the folder named by `LOCKSTEP_LOG_DIR` when that is
        set, and otherwise in `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repository name>/`, where
        the repository name is the main checkout's folder name for every worktree of it;
        `lockstep-hook --would-block` SHALL count records there and in the project's older
        `.lockstep/` and `.pcw/` folders.
    lockstep-checks/lockstep-installs-from-aes-canonical: Installing this repository SHALL provide
        the Python package `lockstep` and the commands `lockstep` and `lockstep-hook`, which run
        Lockstep's whole-tree check and its agent edit hook. Running `lockstep --help` or `lockstep
        -h` SHALL print the available subcommands and exit 0; an unknown subcommand or no arguments
        SHALL print the same usage to stderr and exit 2.
    lockstep-guard/a-refusal-lists-the-files-the-plan-allows: When the edit hook refuses (or warns
        about) a write to a file the plan does not name, its message SHALL also list the files the
        plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's
        folder first, at most 15, then "and N more".
    lockstep-guard/an-unplanned-file-is-refused-where-the-plan-marks-it-fixed-and-warned-about-elsewhere:
        The edit hook SHALL refuse a write to a file under a governed folder that no `layout:` row
        names when the guard mode is `block`, or when it is `warn` and the file matches a `fixed:`
        glob. In other `warn` cases it SHALL allow the write with warning context and log
        `would_block`. In `off` it SHALL skip edit and shell guard checks, including fixed-file
        checks. The guard mode SHALL come from nonblank `PCW_MODE`, then `guard.mode` in
        `lockstep.yaml`, then `warn`. Each accepts `block`, `warn` or `off`; bare YAML `true` means
        block and `false` means off. The hook SHALL use block on invalid input and name invalid
        `PCW_MODE`. The side-file check SHALL name an invalid `guard.mode`. In a fresh template copy
        (where `layout:` is opt-in and absent by default), the edit hook SHALL refuse direct writes
        to `generated/` and allow normal `.py` files without blocking mid-turn.
    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start:
        `lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL
        translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`,
        `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into
        Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout
        contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`).
        Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec
        prose at edit time (requirement statements live in synced docstrings). `lockstep init` and
        the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook
        entry (running from the repository root via `cd ..` because Antigravity runs commands in
        `.agents/`) while preserving other named hooks, and the template SHALL include a flat
        `SessionStart` handler returning `injectSteps` via `lockstep session-start --client
        antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).
    lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off:
        `guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for
        `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to
        `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and
        invalid values failing closed as `block` and reported by `side_file_problems`). Edit-time
        `context_handover` prose injection is retired because concise requirement statements are
        synced directly into implementing `.py` docstrings. A set `PCW_MODE` environment variable
        (`block`, `warn`, or `off`) MUST override `lockstep.yaml` `guard:` settings, and `fixed:`
        globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips
        `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.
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

from lockstep.aes_bridge import artifact_for_path, find_root
from lockstep.shell_targets import shell_write_words, written_paths
from lockstep.side_file import guard_feature_mode, load_side_file
from lockstep.unplanned_files import allowed_listing, unplanned_reason

# Prefixed to the refusal text when the hook only warns (decision D7).
WARN_PREFIX = "Lockstep would block this edit (warn mode): "
# Added to every refusal and warning, so an agent that is stopped knows where to look next.
_LAYOUT_POINTER = ("To see what the plan asks for, read the `layout:` rows in lockstep.yaml; "
                   "`uv run lockstep show <file>` prints a file's requirements and the tests that check them.")

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "shell", "local_shell", "exec_command",
               "terminal"}  # OpenHands' shell tool; its input is {"command": ...}
# OpenHands' file tool: {"command": "view"|"create"|"str_replace"|"insert"|"undo_edit", "path": ...}.
FILE_EDITOR = "file_editor"
PATCH_PATH = re.compile(r"^\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+)$", re.M)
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
    """The repository's main checkout, the same for every worktree of it (issue #974)."""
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
    """Where the guard logs for project `root`: `$LOCKSTEP_LOG_DIR` when set, else `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repo>/`."""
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


def _fixed_blocks(side, rel: str) -> bool:
    return side is not None and any(fnmatch.fnmatchcase(rel, glob) for glob in side.fixed)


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
        return fmode == "block" if fmode != "warn" else _fixed_blocks(side, rel)
    mode = env or (side.guard_mode if side is not None else None)
    return mode == "block" or (mode != "off" and _fixed_blocks(side, rel))


def _with_allowed(root: Path, rel: str, reason: str) -> str:
    """`reason` followed by the files the plan does allow, so the agent sees what it may write instead."""
    listing = allowed_listing(root, rel)
    return f"{reason}\n\n{listing}" if listing else reason


def _refuse_or_warn(root: Path, rel_files: list[str], record: dict, reason: str,
                    *, feature: str | None = None) -> dict:
    """Deny when any of `rel_files` blocks; otherwise allow, hand the refusal over as a warning, log would_block."""
    reason = f"{reason}\n\n{_LAYOUT_POINTER}"
    if any(blocks(root, r, feature=feature) for r in rel_files):
        log(root, {**record, "decision": "deny"})
        return _out("deny", reason)
    log(root, {**record, "decision": "would_block"})
    return _out("allow", None, WARN_PREFIX + reason)


def _rel_in_root(root: Path, path: Path) -> str | None:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return None


def _ignored(root: Path, rel: str) -> bool:
    import subprocess
    try:
        return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", rel],
                              capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _shell_write_targets(root: Path, cwd: Path, command: str) -> list[str]:
    """Files inside the project (relative to `root`) that `command` writes, following `cd`; git-ignored ones left out."""
    hits: list[str] = []
    for path in written_paths(command, cwd):
        rel = _rel_in_root(root, path)
        if rel is None or rel in hits or rel == "." or path.is_dir() or _ignored(root, rel):
            continue
        hits.append(rel)
    return hits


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

    Requirement text (generated):
        lockstep-guard/derived-projection-targets-are-read-only-at-edit-time: In a repository with
            `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write
            targets a tracked/non-ignored file under `generated/` or modifies lines inside a `<!--
            lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared
            as a `target:` in `projections:`, the edit hook SHALL refuse (naming the owning source
            file and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard
            is explicitly turned off (`guard.mode: off` or `PCW_MODE=off`). Editing lines outside
            every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning
            source file itself, or creating/editing normal `.py` files in a layout-free
            `lockstep.yaml` repository SHALL NOT be refused by the edit hook.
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
    log(root, {**record, "decision": "would_block" if mode == "warn" else "deny"})
    return _out("allow", None, WARN_PREFIX + reason) if mode == "warn" else _out("deny", reason)


def _shell_derived_refusal(root: Path, targets: list[str], call: dict) -> dict | None:
    """Refuse or warn when a shell write targets a derived file or projected fact block."""
    if _feature_mode(root, "derived_targets") == "off":
        return None
    for rel in targets:
        if derived := _derived_target_reason(root, rel, call):
            return _derived_outcome(root, derived, {"tool": call.get("tool_name"), "files": [rel], "why": "derived_target"})
    return None


def _edit_prechecks(call: dict, root: Path, rel: str, path: Path) -> dict | None:
    """Refuse or warn for derived-target edits."""
    if _feature_mode(root, "derived_targets") != "off" and (derived := _derived_target_reason(root, rel, call, path)):
        return _derived_outcome(root, derived, {"file": rel, "why": "derived_target"})
    return None


def _shell_home_refusal(root: Path, targets: list[str], call: dict, *, has_layout: bool = False) -> dict | None:
    """Warn or refuse when a shell command writes a Markdown file outside every declared `document_homes:`."""
    if _feature_mode(root, "document_homes") != "off":
        from lockstep.layout_plan import misplaced_document
        for rel in targets:
            if (not has_layout or artifact_for_path(root, rel) is None) and not _ignored(root, rel) and (home := misplaced_document(root, rel)):
                return _refuse_or_warn(root, [rel], {"tool": call.get("tool_name"), "files": [rel], "why": "document_home"},
                                       home, feature="document_homes")
    return None


def _layout_free_shell(call: dict, cwd: Path, command: str) -> dict | None:
    """Narrow PreToolUse shell handling when no `layout:` plan exists: guard derived targets and document_homes."""
    if (side_root := _side_root(cwd)) is None or _guard_is_off(side_root):
        return None
    targets = _shell_write_targets(side_root, cwd, command)
    return _shell_derived_refusal(side_root, targets, call) or _shell_home_refusal(side_root, targets, call)


def _layout_free_edit(call: dict, start: Path, path: Path) -> dict | None:
    """Narrow PreToolUse edit handling when no `layout:` plan exists: guard derived targets and document_homes."""
    if (side_root := _side_root(start)) is None or _guard_is_off(side_root) or not (rel := _rel_in_root(side_root, path)):
        return None
    if denied := _edit_prechecks(call, side_root, rel, path):
        return denied
    if _feature_mode(side_root, "document_homes") != "off" and not _ignored(side_root, rel):
        from lockstep.layout_plan import misplaced_document
        if home := misplaced_document(side_root, rel):
            return _refuse_or_warn(side_root, [rel], {"file": rel, "why": "document_home"}, home, feature="document_homes")
    return None


def _shell_planned_outcome(call: dict, root: Path, named: list[tuple[str, str]], targets: list[str]) -> dict | None:
    written = [r for r, _ in named if r in targets]
    if written and _feature_mode(root, "unplanned_files") != "off":
        names = ", ".join(written)
        return _refuse_or_warn(root, written, {"tool": call.get("tool_name"), "files": [r for r, _ in named], "why": "shell_write"},
                               f"This command writes {names}, a planned file, from the shell, which skips the plan check. "
                               "Use the Edit tool for planned files so symbol and layout checks apply.",
                               feature="unplanned_files")
    return None


def decide_shell(call: dict, command: str) -> dict | None:
    """A shell command touching a layout repository: guard derived targets, unplanned files, and shell writes to planned files."""
    from lockstep.aes_bridge import target

    cwd = Path(call.get("cwd") or os.getcwd())
    root = find_root(cwd)
    if _guard_is_off(root or _side_root(cwd)):
        return None
    if root is None:
        return _layout_free_shell(call, cwd, command)
    targets = _shell_write_targets(root, cwd, command)
    if denied := _shell_derived_refusal(root, targets, call) or _shell_home_refusal(root, targets, call, has_layout=True):
        return denied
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


def _enabled_edit_paths(call: dict) -> Iterator[tuple[Path, Path, Path | None]]:
    """Yield each edit path and its roots where the guard is enabled."""
    cwd = Path(call.get("cwd") or os.getcwd())
    for raw in paths_from_call(call):
        path = Path(raw) if Path(raw).is_absolute() else cwd / raw
        start = path.parent if path.parent.exists() else cwd
        root = find_root(start)
        if not _guard_is_off(root or _side_root(start)):
            yield path, start, root


def decide(call: dict) -> dict | None:
    if (command := shell_command(call)) is not None:
        return decide_shell(call, command)
    for path, start, root in _enabled_edit_paths(call):
        if root is None:
            if denied := _layout_free_edit(call, start, path):
                return denied
            continue
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        if precheck := _edit_prechecks(call, root, rel, path) or _out_of_place(root, rel):
            return precheck
        if (art := artifact_for_path(root, rel)) is None:
            continue
        added = _added_symbols(call, root, rel, path) if _feature_mode(root, "symbols") != "off" else []
        if added:
            return _refuse_or_warn(root, [rel], {"file": rel, "artifact": art, "why": "symbols"}, " ".join(added),
                                   feature="symbols")
    return None


def _out_of_place(root: Path, rel: str) -> dict | None:
    """The answer for a file the plan does not declare, or a document outside every home (warn or refuse); else None."""
    from lockstep.layout_plan import misplaced_document
    if _feature_mode(root, "unplanned_files") != "off" and (unplanned := unplanned_reason(root, rel)):
        return _refuse_or_warn(root, [rel], {"file": rel, "why": "unplanned"}, _with_allowed(root, rel, unplanned),
                               feature="unplanned_files")
    if _feature_mode(root, "document_homes") == "off":
        return None
    home = misplaced_document(root, rel) if artifact_for_path(root, rel) is None else None
    return _refuse_or_warn(root, [rel], {"file": rel, "why": "document_home"}, home,
                           feature="document_homes") if home and not _ignored(root, rel) else None


def _added_symbols(call: dict, root: Path, rel: str, path: Path) -> list[str]:
    """What this edit adds against the plan's exports and declared signatures."""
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
                if rec.get("decision") == "would_block" and rec.get("repository", repository) == repository:
                    counts[day] = counts.get(day, 0) + 1
            except (ValueError, AttributeError):
                continue
    return counts


def _print_counts(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="lockstep-hook --would-block",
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


from lockstep.hook_clients import format_client_result as _format_client_result
from lockstep.hook_clients import normalize_antigravity as _normalize_antigravity


def main() -> int:
    if "--would-block" in sys.argv[1:]:
        return _print_counts(sys.argv[1:])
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
        if (command := shell_command(call)) is not None:
            record.setdefault("command", command[:_COMMAND_CHARS])
        _write_log(root, record)
    if (formatted := _format_client_result(args.client, result)) is not None:
        print(json.dumps(formatted))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
