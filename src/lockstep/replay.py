"""`lockstep replay TRANSCRIPT`: one session stepped through in order, with hand-overs and read marks.

A local page (127.0.0.1 only) for judging a run by eye (plan "AES next steps", Milestone 1 step 9). It reads a
Claude Code transcript or `claude -p` stream, or a Codex rollout or `codex exec --json` stream, again on every
refresh, and shows the agent's notes, each tool call and its result, each edit hook hand-over as its own event, and
requirement reads. Each write carries the `lockstep reads` rows for its tool call, so page and report agree. File
versions come from a recorder's store (`--store`: `timeline.jsonl` plus `blobs/<sha256>`) when one ran.

Implements: lockstep-guard/a-session-replay-shows-each-hand-over-and-read-mark, lockstep-guard/the-replay-has-a-plan-code-and-wiki-view, lockstep-guard/the-replay-marks-writes-to-the-plan, lockstep-guard/the-replay-shows-each-write-s-plan-standing-requirement-progress-and-the-wiki-read
"""
import argparse
import importlib.resources
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from fnmatch import fnmatch
from urllib.parse import parse_qs, urlparse

import yaml

from lockstep.checks.markers import implementers
from lockstep.checks.spec import read_plan
from lockstep.checks.status import report as status_report

from lockstep.read_before_write import (_dict, _dicts, _epoch, _handed_paths, _rel, _text, _transcripts, _unwrap,
                                        _rows, records, shell_reads)

CAP = 60_000  # characters of tool text kept per event
_REQUIREMENT_DIRS = ("generated/wiki/", "openspec/specs/")
_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "Delete"}
_PLAN_DOCS = (".md", ".rst", ".txt", ".adoc", ".json", ".c4")  # authored documents: plan when outside the folders below
_SPEC_DOCS = _PLAN_DOCS + (".yaml", ".yml")  # what counts under openspec/
_NOT_PLAN_DIRS = {"wiki", "generated", "tests", "test", "__tests__", "fixtures", "node_modules", ".venv", "venv", "dist",
                  "build", "coverage", "__pycache__", ".claude", ".agents", ".codex", ".github", ".vscode", ".cursor",
                  "raw"}  # at any depth: navigation, tool output, tests, dependencies, source material, agent config
_NOT_PLAN_NAMES = ("package.json", "package-lock.json", "tsconfig*.json", "jsconfig.json", "composer.json",
                   "requirements*.txt", "constraints*.txt", "cmakelists.txt", "license*", "*.lock")  # lower case


def _show(root: Path, path: object, here: Path) -> str:
    """A path as the page shows it: relative to the repository when inside it, else as given."""
    if not isinstance(path, str) or not path:
        return ""
    rel = _rel(root, Path(path) if Path(path).is_absolute() else here / path)
    return rel if rel is not None else path


def _is_requirement(rel: str, root: Path) -> bool:
    return rel[len(checkout_of(root, rel)):].startswith(_REQUIREMENT_DIRS)


def checkout_of(root: Path, rel: str) -> str:
    """The folder (with a trailing `/`) of the deepest git checkout under `root` that holds `rel`, such as a worktree
    the agent made inside the repository; "" for the repository itself and for a path outside it."""
    if rel.startswith(("/", "../")):
        return ""
    parts = rel.split("/")[:-1]
    for n in range(len(parts), 0, -1):
        if (root / "/".join(parts[:n]) / ".git").exists():
            return "/".join(parts[:n]) + "/"
    return ""


def _is_plan(rel: str, root: Path) -> bool:
    """`lockstep.yaml`, an OpenSpec document or an authored document of the checkout holding the file, except under
    a wiki, generated, test, dependency, raw-source, run-evidence or config folder at any depth, a dependency or
    licence file, and any file outside the repository."""
    rel = rel.removeprefix("./")
    if rel.startswith(("/", "../")):
        return False
    rel = rel[len(checkout_of(root, rel)):]
    parts = rel.split("/")
    name = parts[-1].lower()
    if rel == "lockstep.yaml":
        return True
    if parts[0] == "openspec":
        return rel != "openspec/config.yaml" and name.endswith(_SPEC_DOCS)
    folders = [x.lower() for x in parts[:-1]]
    if _NOT_PLAN_DIRS.intersection(folders) or any(a == "evidence" and b == "runs" for a, b in zip(folders, folders[1:])):
        return False
    return name.endswith(_PLAN_DOCS) and not any(fnmatch(name, g) for g in _NOT_PLAN_NAMES)


class _Events:
    """Display events of one session file, in order; Claude and Codex records both."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.cwd = root
        self.t = 0.0
        self.out: list[dict] = []
        self.by_call: dict[str, dict] = {}
        self.codex_pending: list[dict] = []  # Codex hand-overs arrive before the call they came with completes

    def at(self, value: object) -> float:
        """The record's time, or a hair after the last one when the record has none (codex exec streams)."""
        t = _epoch(value)
        self.t = t if t is not None else self.t + 0.001
        return self.t

    def tool(self, t: float, tool: str, call: str, here: Path, **fields: object) -> dict:
        command = str(fields.get("command") or "")
        path = _show(self.root, fields.get("path"), here)
        reads = [_show(self.root, str(p), here) for p in shell_reads(command, here)] if command else []
        e = {"t": t, "kind": "tool", "tool": tool, "call": call, "path": path, "command": command,
             "description": str(fields.get("description") or ""), "content": str(fields.get("content") or "")[:CAP],
             "old": str(fields.get("old") or "")[:CAP], "new": str(fields.get("new") or "")[:CAP],
             "result": str(fields.get("result") or "")[:CAP], "think_ms": fields.get("think_ms") or 0,
             "reads": reads,
             "requirement_read": tool not in _WRITE_TOOLS and any(_is_requirement(p, self.root) for p in [path, *reads] if p)}
        self.out.append(e)
        self.by_call.setdefault(call, e)
        return e

    def hook(self, t: float, content: object, call: str, after: bool = False) -> None:
        """Hook text the client gave the agent: an edit hook hand-over when it names a file, else other hook context.
        Claude hook text goes just before the call it came with (just after it for a PostToolUse hook)."""
        text = _text(content)
        if not text.strip():
            return
        e = {"t": t, "kind": "handover" if _handed_paths(content) else "hook", "call": call, "text": text[:CAP]}
        target = self.by_call.get(call) if call else None
        at = self.out.index(target) + after if target in self.out else len(self.out)
        self.out.insert(at, e)
        if not call:
            self.codex_pending.append(e)

    def record(self, r: object) -> None:
        if not isinstance(r, dict):
            return
        kind = r.get("type")
        if kind in ("assistant", "user", "attachment", "result"):
            getattr(self, "claude_" + kind)(r, self.at(r.get("timestamp")))
        elif kind in ("session_meta", "response_item", "event_msg", "item.completed"):
            getattr(self, "codex_" + kind.replace(".", "_"))(r)

    # Claude Code transcripts and claude -p streams

    def claude_assistant(self, r: dict, t: float) -> None:
        here = Path(r["cwd"]) if isinstance(r.get("cwd"), str) else self.cwd
        think = r.get("thinking_duration_ms") or 0
        for c in _dicts(_dict(r.get("message")).get("content")):
            if c.get("type") == "text" and str(c.get("text", "")).strip():
                self.out.append({"t": t, "kind": "note", "text": str(c["text"]), "think_ms": think})
            elif c.get("type") == "tool_use":
                i = _dict(c.get("input"))
                self.tool(t, str(c.get("name", "")), str(c.get("id", "")), here,
                          path=i.get("file_path") or i.get("notebook_path"), command=i.get("command"),
                          description=i.get("description"), content=i.get("content"),
                          old=i.get("old_string") or "\n".join(str(x.get("old_string", "")) for x in _dicts(i.get("edits"))),
                          new=i.get("new_string") or i.get("new_source") or "\n".join(
                              str(x.get("new_string", "")) for x in _dicts(i.get("edits"))), think_ms=think)
                if not (i.get("command") or i.get("file_path") or i.get("notebook_path")):
                    self.out[-1]["command"] = json.dumps(i)[:400]

    def claude_user(self, r: dict, t: float) -> None:
        for c in _dicts(_dict(r.get("message")).get("content")):
            e = self.by_call.get(str(c.get("tool_use_id"))) if c.get("type") == "tool_result" else None
            if e is not None:
                e["result"] = _text(c.get("content"))[:CAP]
                e["error"] = bool(c.get("is_error"))
                if e["error"] and not (e["tool"] == "Bash" and e["result"].startswith("Exit code")):
                    e["refused"] = True  # did not run: lockstep reads counts it as neither read nor write
                    e["requirement_read"] = False

    def claude_attachment(self, r: dict, t: float) -> None:
        att = _dict(r.get("attachment"))
        if att.get("type") == "hook_additional_context":
            call = str(att.get("toolUseID", ""))
            after = str(att.get("hookName", "")).startswith("PostToolUse")
            self.hook(self.by_call[call]["t"] if call in self.by_call else t, att.get("content"), call, after)

    def claude_result(self, r: dict, t: float) -> None:
        self.out.append({"t": t, "kind": "end", "text": f"Session ended ({r.get('subtype')})",
                         "final": str(r.get("result") or "")[-400:]})

    # Codex rollouts and codex exec --json streams

    def codex_session_meta(self, r: dict) -> None:
        cwd = _dict(r.get("payload")).get("cwd")
        if isinstance(cwd, str):
            self.cwd = Path(cwd)

    def codex_response_item(self, r: dict) -> None:
        p = _dict(r.get("payload"))
        if p.get("type") != "message":
            return
        t = self.at(r.get("timestamp"))
        if p.get("role") == "assistant" and _text(p.get("content")).strip():
            self.out.append({"t": t, "kind": "note", "text": _text(p.get("content")), "think_ms": 0})
        elif p.get("role") == "developer" and _handed_paths(p.get("content")):
            self.hook(t, p.get("content"), "")

    def codex_event_msg(self, r: dict) -> None:
        p = _dict(r.get("payload"))
        if p.get("type") == "item_completed":
            it = _dict(p.get("item"))
            here = Path(str(it.get("cwd") or self.cwd).removeprefix("file://"))
            self.codex_item(it, self.at(p.get("started_at_ms") or r.get("timestamp")), here)

    def codex_item_completed(self, r: dict) -> None:
        self.codex_item(_dict(r.get("item")), self.at(None), self.cwd)

    def codex_item(self, it: dict, t: float, here: Path) -> None:
        kind, call = it.get("type"), str(it.get("id", ""))
        if kind in ("CommandExecution", "command_execution", "FileChange", "file_change"):
            for e in self.codex_pending:  # the hand-overs since the last call came with this one
                e["call"] = call
                e["t"] = min(e["t"], t)  # so the page, which orders by time, keeps it ahead of its call
            self.codex_pending = []
        if kind in ("CommandExecution", "command_execution"):
            cmd = it.get("command")
            command = _unwrap(cmd[-1] if isinstance(cmd, list) and cmd else str(cmd or ""))
            reads = [x for x in _dicts(it.get("parsed_cmd")) if x.get("type") == "read" and x.get("path")]
            self.tool(t, "Read" if reads and len(reads) == len(_dicts(it.get("parsed_cmd"))) else "Bash", call, here,
                      command=command, path=reads[0]["path"] if len(reads) == 1 else "",
                      result=it.get("aggregated_output"))
        elif kind in ("FileChange", "file_change"):
            self.codex_changes(it.get("changes"), t, call, here)
        elif kind == "agent_message" and str(it.get("text", "")).strip():
            self.out.append({"t": t, "kind": "note", "text": str(it["text"]), "think_ms": 0})
        elif "toolcall" in str(kind).lower().replace("_", ""):  # MCP and agent calls: shown, never read or write
            rest = {k: v for k, v in it.items() if k not in ("type", "id", "result", "output")}
            self.tool(t, str(kind), call, here, command=json.dumps(rest)[:400], result=json.dumps(it.get("result") or it.get("output") or "")[:CAP])

    def codex_changes(self, changes: object, t: float, call: str, here: Path) -> None:
        items = list(changes.items()) if isinstance(changes, dict) else [(c.get("path"), c) for c in _dicts(changes)]
        for path, ch in items:
            ch = _dict(ch)
            kind = ch.get("type") or ch.get("kind")
            e = self.tool(t, "Write" if kind == "add" else "Delete" if kind == "delete" else "Edit", call, here,
                          path=ch.get("move_path") or path, new=ch.get("unified_diff") or ch.get("content"))
            e["diff"] = bool(ch.get("unified_diff"))


def _marks(events: list[dict], rows: list[dict], root: Path) -> None:
    """Give each tool event the lockstep reads rows of its call: a shell call gets all of them, a file tool its file's."""
    by_call: dict[str, list[dict]] = {}
    for row in rows:
        by_call.setdefault(row["call"], []).append(row)
    for e in events:
        if e["kind"] == "tool":
            mine = by_call.get(e["call"], [])
            e["marks"] = mine if e["tool"] in ("Bash", "Read") else [m for m in mine if m["file"] == e["path"]]
            e["writes"] = [m["file"] for m in e["marks"]]  # a shell call names no path; its writes are these
            wrote = ([e["path"]] if e["tool"] in _WRITE_TOOLS else []) + e["writes"]
            e["plan_write"] = not e.get("refused") and any(_is_plan(f, root) for f in wrote if f)
            e["plan_file"] = bool(e.get("path")) and _is_plan(e["path"], root)  # the page marks a read of it


_WORST = ["unplanned", "row added later", "planned", "outside"]


def _plan_data(root: Path) -> dict:
    """`lockstep.yaml` of a checkout as a mapping; empty when it is missing or unreadable."""
    side = root / "lockstep.yaml"
    try:
        data = yaml.safe_load(side.read_text()) if side.is_file() else None
    except (OSError, yaml.YAMLError):
        data = None
    return data if isinstance(data, dict) else {}


def _layout(root: Path) -> tuple[set[str], list[str]]:
    """The paths the layout rows of `lockstep.yaml` name now, and its governed folders."""
    data = _plan_data(root)
    rows = {str(r.get("path")) for r in data.get("layout") or [] if isinstance(r, dict)}
    return rows, [str(g) for g in data.get("governed") or []]


def _adds(e: dict, f: str) -> bool:
    """Whether an edit of `lockstep.yaml` added a line naming `f`: its new text holds it and its old text does not
    (a diff: an added line holds it). A whole rewrite (or MultiEdit lacking old text) adds nothing."""
    if e.get("diff"):
        return any(line.startswith("+") and f in line for line in e["new"].splitlines())
    if e["tool"] == "Write" or (e["tool"] == "MultiEdit" and not e["old"]):
        return False
    return f in e["new"] and f not in e["old"]


def _standing(events: list[dict], root: Path) -> None:
    """Give each write other than a plan write its `planned` standing against the layout rows as they are now: a row
    counts from a plan write before it naming the file, and is `row added later` only when a later edit of
    `lockstep.yaml` added it; a later document or a whole rewrite never downgrades a write."""
    layouts: dict[str, tuple[set[str], list[str]]] = {}
    tools = [e for e in events if e["kind"] == "tool" and not e.get("refused")]
    plan_text = [(i, e["content"] + e["new"]) for i, e in enumerate(tools) if e["plan_write"]]
    adds = [(i, e) for i, e in enumerate(tools) if e["plan_write"] and e["tool"] in _WRITE_TOOLS and e["path"]
            and e["path"][len(checkout_of(root, e["path"])):] == "lockstep.yaml"]
    for i, e in enumerate(tools):
        wrote = ([e["path"]] if e["tool"] in _WRITE_TOOLS and e["path"] else []) + e["writes"]
        if e["plan_write"] or not wrote:
            continue
        found = []
        for f in wrote:
            prefix = checkout_of(root, f)
            if prefix not in layouts:
                layouts[prefix] = _layout(root / prefix)
            rows, governed = layouts[prefix]
            f = f[len(prefix):]
            if f not in rows:
                found.append("unplanned" if any(f.startswith(g) for g in governed) else "outside")
            elif any(j < i and f in text for j, text in plan_text):
                found.append("planned")
            else:
                added = any(j > i and checkout_of(root, a["path"]) == prefix and _adds(a, f) for j, a in adds)
                found.append("row added later" if added else "planned")
        e["planned"] = min(found, key=_WORST.index)


def session_events(transcript: Path, root: Path, agent: str = "main") -> list[dict]:
    """The display events of one session file (`agent` names a Claude subagent file), each write with its marks.
    Raises OSError or ValueError on an unreadable file."""
    root = Path(os.path.realpath(root))
    files = dict(_transcripts(transcript))
    walk = _Events(root)
    for record in records(files[agent]):
        walk.record(record)
    _marks(walk.out, _rows(agent, files[agent], root), root)  # the rows lockstep reads gives this agent
    _standing(walk.out, root)
    return walk.out


def _changes(store: Path | None, prefix: str = "") -> list[dict]:
    """The recorder's file versions under `prefix` (the repository's path inside the watched folder), with paths
    relative to the repository so they match the session's."""
    tl = store / "timeline.jsonl" if store else None
    if tl is None or not tl.exists():
        return []
    out = []
    for line in tl.read_text(encoding="utf-8").split("\n"):
        try:
            c = json.loads(line)
        except ValueError:
            continue
        if isinstance(c, dict) and isinstance(c.get("path"), str) and c["path"].startswith(prefix):
            out.append({**c, "path": c["path"][len(prefix):]})
    return out


def _signature(transcript: Path) -> tuple:
    """What changes when a session file or a subagent's grows: each file's size and modification time."""
    return tuple((p, p.stat().st_size, p.stat().st_mtime_ns) for _, p in _transcripts(transcript))


def _main_checkout(events: list[dict], root: Path) -> str:
    """The checkout most of the session's writes went to, so status and wiki are read where the work was."""
    counts: dict[str, int] = {}
    for e in events:
        for f in ([e["path"]] if e.get("tool") in _WRITE_TOOLS and e.get("path") else []) + e.get("writes", []):
            if not f.startswith("/"):
                counts[checkout_of(root, f)] = counts.get(checkout_of(root, f), 0) + 1
    return max(counts, key=lambda k: counts[k]) if counts else ""


def _stat_tag(path: Path) -> tuple[str, int, int]:
    """(path, size, mtime_ns) for cache invalidation, or (-1, -1) when absent."""
    try:
        st = path.stat()
        return (str(path), st.st_size, st.st_mtime_ns)
    except OSError:
        return (str(path), -1, -1)


class _Site:
    """What the page asks for, answered from one session file; refreshes when transcript or plan files change."""

    def __init__(self, transcript: Path, root: Path, store: Path | None, store_prefix: str) -> None:
        self.transcript, self.root, self.store, self.store_prefix = transcript, root, store, store_prefix
        self.page = importlib.resources.files("lockstep").joinpath("replay.html").read_bytes()
        self.cache: dict[str, tuple[tuple, list[Path], bytes]] = {}

    def _sig(self, watched: list[Path]) -> tuple:
        extra = [self.root / "lockstep.yaml", *watched]
        if self.store:
            extra.append(self.store / "timeline.jsonl")
        return (_signature(self.transcript), tuple(_stat_tag(p) for p in dict.fromkeys(extra)))

    def data(self, agent: str) -> bytes:
        cached = self.cache.get(agent)
        if cached is not None and cached[0] == self._sig(cached[1]):
            return cached[2]
        events = session_events(self.transcript, self.root, agent)
        prefixes = {checkout_of(self.root, f) for e in events
                    for f in ([e["path"]] if e.get("tool") in _WRITE_TOOLS and e.get("path") else []) + e.get("writes", [])
                    if not f.startswith("/")}
        watched = sorted((self.root / p / "lockstep.yaml" for p in prefixes), key=str)
        body = {"session": agent, "events": events, "checkout": _main_checkout(events, self.root),
                "changes": _changes(self.store, self.store_prefix)}
        payload = json.dumps(body).encode()
        self.cache[agent] = (self._sig(watched), watched, payload)
        return payload

    def blob(self, sha: str) -> bytes | None:
        if not self.store or len(sha) != 64 or not sha.isalnum():
            return None
        path = self.store / "blobs" / sha
        return path.read_bytes() if path.is_file() else None

    def _base(self, checkout: str) -> Path | None:
        """The root of a checkout the session worked in: the repository, or a git checkout inside it."""
        base = (self.root / checkout).resolve()
        ok = checkout == "" or (checkout_of(self.root, checkout + "x") == checkout and base.is_relative_to(self.root.resolve()))
        return base if ok else None

    def plan(self, shown: str) -> dict:
        """The plan for one file: its layout row (or None), whether a governed folder and a fixed glob cover it,
        and the id and text of each requirement its row or its docstring says it implements, read from the
        checkout that holds the file."""
        resolved_root = self.root.resolve()
        candidate = (self.root / shown).resolve() if shown and not Path(shown).is_absolute() else None
        if candidate is None or not candidate.is_relative_to(resolved_root):
            return {"file": shown, "row": None, "governed": False, "fixed": False, "requirements": []}
        safe = candidate.relative_to(resolved_root).as_posix()
        prefix = checkout_of(self.root, safe)
        root, rel = self.root / prefix, safe[len(prefix):]
        data = _plan_data(root)
        rows = [r for r in data.get("layout") or [] if isinstance(r, dict) and r.get("path") == rel]
        row = rows[0] if rows else None
        governed = any(rel.startswith(str(g)) for g in data.get("governed") or [])
        fixed = any(fnmatch(rel, str(g)) for g in data.get("fixed") or [])
        ids = [str(i) for i in (row or {}).get("implements") or []]
        path = root / rel
        if path.is_file() and path.resolve().is_relative_to(root.resolve()):
            try:
                ids += [i for i, _, _ in implementers(root, only=path.resolve()) if i not in ids]
            except (OSError, SyntaxError):
                pass
        text = read_plan(root).text if ids else {}
        return {"file": shown, "row": row, "governed": governed, "fixed": fixed,
                "requirements": [{"id": i, "text": text.get(i, "")} for i in ids]}

    def status(self, checkout: str) -> dict | None:
        """Each requirement's state from `lockstep status` now in one checkout, with its implementing and test files
        as the session's paths name them."""
        root = self._base(checkout)
        if root is None:
            return None
        result = status_report(root)

        def files(where: list[str]) -> list[str]:
            return sorted({checkout + f.rsplit(":", 1)[0] for f in where})

        tests: dict[str, list[str]] = {}
        for row in result.scenarios.values():
            tests.setdefault(row.requirement, []).extend(row.files)
        return {"note": result.results_note, "checkout": checkout, "requirements": {
            i: {"state": r.state, "code": files(r.files), "tests": files(tests.get(i, []))}
            for i, r in result.requirements.items()}}

    def wiki(self, checkout: str) -> list[str] | None:
        """The generated wiki pages of one checkout, index first, as the session's paths name them."""
        root = self._base(checkout)
        if root is None:
            return None
        base = root / "generated/wiki"
        pages = sorted(checkout + p.relative_to(root).as_posix() for p in base.rglob("*.md")) if base.is_dir() else []
        return sorted(pages, key=lambda p: p != checkout + "generated/wiki/index.md")

    def answer(self, raw_path: str) -> tuple[bytes, str, int]:
        url = urlparse(raw_path)
        names = [name for name, _ in _transcripts(self.transcript)]
        if url.path in ("/", "/index.html"):
            return self.page, "text/html; charset=utf-8", 200
        if url.path == "/api/sessions":
            return json.dumps(names).encode(), "application/json", 200
        if url.path == "/api/plan":
            rel = (parse_qs(url.query).get("file") or [""])[0]
            return json.dumps(self.plan(rel)).encode(), "application/json", 200
        if url.path in ("/api/status", "/api/wiki"):
            checkout = (parse_qs(url.query).get("checkout") or [""])[0]
            found = self.status(checkout) if url.path == "/api/status" else self.wiki(checkout)
            if found is None:
                return b"unknown checkout", "text/plain", 404
            return json.dumps(found).encode(), "application/json", 200
        if url.path == "/api/data":
            agent = (parse_qs(url.query).get("session") or [""])[0]
            if agent not in names:
                return b"unknown session", "text/plain", 404
            return self.data(agent), "application/json", 200
        blob = self.blob(url.path.removeprefix("/api/blob/"))
        if blob is not None:
            return blob, "text/plain; charset=utf-8", 200
        return b"not found", "text/plain", 404


def make_server(transcript: Path, root: Path, store: Path | None, port: int, store_prefix: str = "") -> ThreadingHTTPServer:
    """A server on 127.0.0.1:`port` (0 picks a free one) for one session file; call serve_forever() on it.
    It answers only requests addressed to 127.0.0.1 or localhost, so a web page cannot reach it by renaming a host
    (DNS rebinding), and it reads a session file again only when the file changed."""
    site = _Site(transcript, root, store, store_prefix)

    class Handler(BaseHTTPRequestHandler):
        def send(self, body: bytes, ctype: str = "application/json", code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            port_now = getattr(self.server, "server_port", 0)
            if self.headers.get("Host") not in (f"127.0.0.1:{port_now}", f"localhost:{port_now}"):
                return self.send(b"wrong host", "text/plain", 403)
            try:
                return self.send(*site.answer(self.path))
            except (OSError, ValueError, SyntaxError) as exc:  # rewriting transcript, invalid data, or unparseable .py
                return self.send(json.dumps({"error": str(exc)}).encode(), code=500)

        def log_message(self, *args: object) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv: list[str] | None = None) -> int:
    """Serve the page until interrupted; 2 when the session file cannot be read."""
    parser = argparse.ArgumentParser(prog="lockstep replay", description="Step through one session on a local page.")
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--store", type=Path, default=None, help="a recorder's store: timeline.jsonl and blobs/")
    parser.add_argument("--store-prefix", default="", help="the repository's path inside the folder the recorder watched, e.g. on-1/repo/")
    parser.add_argument("--port", type=int, default=8791)
    args = parser.parse_args(argv)
    try:
        session_events(args.transcript, args.repo)
    except (OSError, ValueError) as exc:
        print(f"lockstep replay: cannot read {args.transcript}: {exc}", file=sys.stderr)
        return 2
    server = make_server(args.transcript, args.repo, args.store, args.port, args.store_prefix)
    print(f"Session replay: http://127.0.0.1:{server.server_address[1]}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
