"""Pure hook-payload parsing, read-only shell detection, marked-block guard helpers, and hook telemetry writers."""

from __future__ import annotations

import ast
import datetime as dt
import json
import os
from pathlib import Path
import re
import shlex
import sys
from typing import Any

LOG_DIR_ENV = "LOCKSTEP_LOG_DIR"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "shell", "local_shell", "exec_command", "terminal"}
FILE_EDITOR = "file_editor"
PATCH_PATH = re.compile(r"^\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+)$", re.M)

_READONLY_CMDS = frozenset({"cat", "ls", "head", "tail", "grep", "rg", "wc", "pwd", "which", "stat", "file",
                            "tree", "echo", "printf", "true", "false", "cut", "sort", "uniq", "tr"})
_READONLY_GIT = frozenset({"status", "log", "diff", "show", "rev-parse", "branch", "ls-files", "grep",
                           "describe", "remote", "tag", "blame", "check-ignore"})
_STDERR_REDIR = re.compile(r"(?:(?<=\s)|^)(?:2>/dev/null|2>&1|1>&2)(?=\s|[;&|]|$)")
_GIT_MUTATE = {
    "branch": frozenset({"-d", "-D", "-m", "-M", "-c", "-C", "-f", "--delete", "--move", "--copy", "--force"}),
    "tag": frozenset({"-d", "-f", "-a", "-s", "-m", "--delete", "--force"}),
}


def paths_from_call(call: dict) -> list[str]:
    """Return edited file paths referenced by an agent tool-call payload."""
    tool = call.get("tool_name", "")
    tin = call.get("tool_input") or {}
    if tool in EDIT_TOOLS:
        target = tin.get("file_path") or (tin.get("notebook_path") if tool == "NotebookEdit" else None)
        if target:
            return [target]
    if tool == FILE_EDITOR and tin.get("path") and tin.get("command") != "view":
        return [tin["path"]]
    if tool == "apply_patch":
        patch = tin.get("input") or tin.get("patch") or tin.get("command") or ""
        if isinstance(patch, list):
            patch = "\n".join(map(str, patch))
        return PATCH_PATH.findall(patch)
    return []


def shell_command(call: dict) -> str | None:
    """Return the shell command text from a shell tool-call payload, or None."""
    if call.get("tool_name", "") not in SHELL_TOOLS:
        return None
    cmd = (call.get("tool_input") or {}).get("command") or ""
    return " ".join(map(str, cmd)) if isinstance(cmd, list) else str(cmd)


def _split_shell_segments(command: str) -> list[list[str]] | None:
    """Split a shell command on unquoted `;`, `|`, `&&`, `||` into argv lists; return None on parse error."""
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lex.whitespace_split = True
    try:
        tokens = list(lex)
    except ValueError:
        return None
    segs: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in {";", "|", "&&", "||"}:
            if cur:
                segs.append(cur)
                cur = []
        elif tok in {"&", ";;", ";&", ";;&", "|&"}:
            return None
        else:
            cur.append(tok)
    if cur:
        segs.append(cur)
    return segs


def _is_readonly_git(rest: list[str]) -> bool:
    if "-C" in rest:
        idx = rest.index("-C")
        rest = rest[idx + 2:] if idx + 2 <= len(rest) else []
    sub_idx = next((i for i, w in enumerate(rest) if not w.startswith("-")), None)
    if sub_idx is None:
        return False
    sub = rest[sub_idx]
    if sub == "diff" and any(w == "--output" or w.startswith("--output=") for w in rest[sub_idx + 1:]):
        return False
    if sub in _GIT_MUTATE:
        return not any(w in _GIT_MUTATE[sub] for w in rest[sub_idx + 1:])
    return sub in _READONLY_GIT


def _is_readonly_words(words: list[str]) -> bool:
    """True when one shell pipeline segment's argv is unambiguously read-only."""
    while words and (words[0] in {"env", "command", "rtk"} or "=" in words[0]):
        words = words[1:]
    if not words or words[0] == "cd":
        return True
    cmd, rest = words[0], words[1:]
    if cmd == "sort": return not any(w.startswith(("-o", "--output")) for w in rest)
    if cmd == "awk": return not any(w in {"-i", "--inplace"} or w.startswith(("-i", "--inplace=")) for w in rest)
    if cmd in _READONLY_CMDS: return True
    if cmd == "sed": return not any(w.startswith(("-i", "--in-place")) for w in rest) and not re.search(r"(?:^|[;\s])[wW]\s+\S", " ".join(rest))
    if cmd == "find": return not any(w in {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf"} for w in rest)
    return _is_readonly_git(rest) if cmd == "git" else False


def is_readonly_shell(command: str) -> bool:
    """Conservative fast-path: True only when a Bash command has no writes/substitutions and every segment is read-only."""
    cleaned = _STDERR_REDIR.sub("", command)
    if any(tok in cleaned for tok in (">", "<<", "<(", "`", "$(", "\n")):
        return False
    segs = _split_shell_segments(cleaned)
    return bool(segs) and all(_is_readonly_words(seg) for seg in (segs or []))


def main_checkout(root: Path) -> Path:
    """Return the repository's primary checkout path, shared across all linked worktrees."""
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


def _default_state_dir() -> Path:
    state = os.environ.get("XDG_STATE_HOME", "").strip() or str(Path.home() / ".local" / "state")
    return Path(state).expanduser() / "lockstep"


def log_dir(root: Path) -> Path:
    """Return the hook log directory for `root` (`$LOCKSTEP_LOG_DIR`, else `$XDG_STATE_HOME/lockstep/<repo>`)."""
    override = os.environ.get(LOG_DIR_ENV, "").strip()
    if override:
        folder = Path(override).expanduser()
        return folder if folder.is_absolute() else root / folder
    return _default_state_dir() / main_checkout(root).name


def append_event(root: Path, record: dict[str, Any], *, stderr_prefix: str = "lockstep-hook") -> None:
    """Append one JSONL telemetry event for `root`; I/O errors warn on stderr and never fail the hook."""
    payload = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "project": str(root),
        "repository": str(main_checkout(root)),
        **({"task_id": task} if (task := os.getenv("LOCKSTEP_TASK_ID", "").strip()) else {}),
        **record,
    }
    try:
        folder = log_dir(root)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f"hook-{dt.date.today().isoformat()}.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")
    except (OSError, RuntimeError) as exc:
        print(f"{stderr_prefix}: could not write the guard log ({exc}); set {LOG_DIR_ENV} to a writable folder",
              file=sys.stderr)


def log_refresh(
    root: Path | None,
    client: str | None,
    tool: str | None,
    changed: list[str] | None,
    elapsed_ms: int,
    *,
    error: str | None = None,
) -> None:
    """Append one `post_refresh` telemetry event when invoked via a client hook inside a repository."""
    if not client or root is None:
        return
    rewrote = list(changed or [])
    outcome = "error" if error else ("rewrote" if rewrote else "noop")
    record: dict[str, Any] = {
        "event": "post_refresh",
        "client": client,
        "tool": tool,
        "outcome": outcome,
        "rewrote": rewrote,
        "rewrote_count": len(rewrote),
        "elapsed_ms": max(0, elapsed_ms),
    }
    if error:
        record["error"] = error
    append_event(root, record, stderr_prefix="lockstep refresh")


def log_check_run(
    root: Path, check_name: str, mode: str, exit_code: int, effective_exit: int, elapsed_ms: int,
    *, detail: str | None = None, **context: Any,
) -> None:
    """Append one `check_run` telemetry event when `root` is a repository."""
    if not ((root / "lockstep.yaml").is_file() or (root / ".git").exists()):
        return
    outcome = "pass" if exit_code == 0 else ("warn" if exit_code == 1 and effective_exit == 0 else ("block" if exit_code == 1 else "error"))
    record: dict[str, Any] = {
        **context, "event": "check_run", "client": "cli", "check": check_name, "mode": mode, "outcome": outcome,
        "exit_code": exit_code, "effective_exit": effective_exit, "elapsed_ms": max(0, elapsed_ms),
    }
    if detail:
        record["detail"] = detail[:200]
    append_event(root, record, stderr_prefix="lockstep check")


def _marked_span(text: str, start: str, end: str) -> str | None:
    i = text.find(start)
    if i < 0:
        return None
    j = text.find(end, i + len(start))
    return text[i : j + len(end)] if j >= 0 else None


def derived_marker_reason(rel: str, before: str, after: str) -> str | None:
    """Refusal reason when an edit alters a generated `arch-diagram` or `lockstep:specs` block in `rel`."""
    guards = (
        ("<!-- lockstep arch-diagram -->", "<!-- /lockstep arch-diagram -->",
         "docs/architecture/model.c4", "`uv run lockstep check arch gen`"),
        ("<!-- lockstep:specs:start -->", "<!-- lockstep:specs:end -->",
         "openspec/specs/", "`uv run lockstep check project`"),
    )
    for start, end, src, cmd in guards:
        b_span, a_span = _marked_span(before, start, end), _marked_span(after, start, end)
        if b_span is not None and b_span != a_span:
            return (f"The `{start}` block in {rel} is auto-generated from `{src}` (source of truth). "
                    f"Edit `{src}` instead, then run {cmd}.")
    return None


def text_after(call: dict, path: Path) -> str | None:
    """The file's text once an Edit, MultiEdit or Write call is applied; None when unknown."""
    tin = call.get("tool_input") or {}
    name = call.get("tool_name")
    if name == "Write" and isinstance(tin.get("content"), str):
        return tin["content"]
    if name in ("file_editor", "str_replace_editor"):
        if tin.get("command") == "create" and isinstance(tin.get("file_text"), str):
            return tin["file_text"]
        if tin.get("command") == "str_replace":
            name, tin = "Edit", {"old_string": tin.get("old_str"), "new_string": tin.get("new_str") or ""}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    edits = tin.get("edits") if name == "MultiEdit" else [tin] if name == "Edit" else None
    if not isinstance(edits, list):
        return None
    for e in edits:
        old, new = e.get("old_string"), e.get("new_string")
        if not isinstance(old, str) or not isinstance(new, str) or old not in text:
            return None
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


_GEN_REQ_HEADER = "Requirement text (generated):"


def _extract_gen_block(doc: str) -> str | None:
    lines = doc.split("\n")
    for i, line in enumerate(lines):
        if line.strip() == _GEN_REQ_HEADER:
            indent = len(line) - len(line.lstrip(" "))
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or (len(lines[j]) - len(lines[j].lstrip(" "))) > indent):
                j += 1
            return "\n".join(lines[i:j]).rstrip()
    return None


def _generated_docstring_blocks(source: str) -> tuple[set[str], dict[str, str]] | None:
    """Return `(symbol_names, {symbol_name: generated_block})` for Python docstrings, or None on SyntaxError."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    names: set[str] = set()
    blocks: dict[str, str] = {}

    def walk(node: ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, prefix: str) -> None:
        key = "<module>" if isinstance(node, ast.Module) else f"{prefix}.{node.name}" if prefix else node.name
        names.add(key)
        doc = ast.get_docstring(node, clean=False)
        if doc and (block := _extract_gen_block(doc)) is not None:
            blocks[key] = block
        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                walk(child, "" if key == "<module>" else key)

    walk(tree, "")
    return names, blocks


def derived_docstring_reason(rel: str, call: dict, path: Path | None) -> str | None:
    """Refusal reason when an edit call modifies lines inside an existing `Requirement text (generated):` docstring block."""
    if not rel.endswith(".py") or path is None or not path.is_file():
        return None
    before = path.read_text(encoding="utf-8", errors="replace")
    if _GEN_REQ_HEADER not in before:
        return None
    after = text_after(call, path)
    if after is None:
        return (f"The `{_GEN_REQ_HEADER}` docstring block in {rel} is generated from `openspec/specs/`; "
                "`apply_patch` cannot be verified safely here — use Edit/Write or edit `openspec/specs/` and run `uv run lockstep check project`.") if call.get("tool_name") == "apply_patch" else None
    before_parsed = _generated_docstring_blocks(before)
    if before_parsed is None or not before_parsed[1]:
        return None
    after_parsed = _generated_docstring_blocks(after)
    edited = (any(block not in after for block in before_parsed[1].values()) if after_parsed is None
              else any(name in after_parsed[0] and after_parsed[1].get(name) != block for name, block in before_parsed[1].items()))
    if not edited:
        return None
    return (f"The `{_GEN_REQ_HEADER}` docstring block in {rel} is generated from `openspec/specs/`. "
            "Edit the owning spec in `openspec/specs/` instead, then run `uv run lockstep check project`.")
