"""Check newly tracked files and the evidence their consumers supply.

Status: Checks additions, moves, exceptions and lost readers against the comparison commit and identifies the exact target and cause of each finding.

Implements: file-purpose/new-files-need-a-purpose-and-a-consumer
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
import posixpath
import re

from aes_addons.system_map.system_graph import module_paths, references
from lockstep.checks_domain.project_wiki import _first_sentence
from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.layout_io import is_generated_doc_path
from lockstep.plumbing.openspec_io import slug

_DOCUMENTS = (".md", ".rst", ".txt")


def _regular(root: Path, rel: str) -> bool:
    """Only read regular files inside this checkout, without following symlinks."""
    path = root / rel
    try:
        return path.is_relative_to(root) and path.resolve(strict=True) == path and path.is_file()
    except (OSError, RuntimeError, ValueError):
        return False


def _catalog(path: str) -> bool:
    return is_generated_doc_path(path) or path in {"docs/status.md", "docs/links.json"}


@dataclass(frozen=True)
class Finding:
    """Preserve the exact target, even for paths containing colons or spaces."""

    target: str
    code: str
    detail: str

    def __str__(self) -> str:
        return f"{self.target}: {self.detail}"


@dataclass
class _Evidence:
    known: set[str]
    purposes: dict[str, str]
    explained: set[str] = field(default_factory=set)
    readers: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    mentions: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    produced: set[str] = field(default_factory=set)


def _record_link(evidence: _Evidence, source: dict, relation: str, target: dict) -> None:
    origin, destination = source["file"], target["file"]
    if relation == "generated-from":
        evidence.produced.add(origin)
        evidence.readers[destination].add(origin)
    elif relation == "governs":
        if str(source.get("status")).lower() == "accepted":
            evidence.readers[destination].add(origin)
    elif relation == "references" and not _catalog(origin):
        evidence.mentions[destination].add(origin)
        if destination.lower().endswith(_DOCUMENTS):
            evidence.readers[destination].add(origin)
    elif relation in {"imports", "reads", "registers", "targets-test", "includes", "invokes", "declares", "renders"}:
        if not _catalog(origin):
            evidence.readers[destination].add(origin)
    elif relation in {"implements", "tests"} or (relation == "closes" and source.get("state") == "active"):
        # A validated spec/test link already names a responsibility and its consumer.
        evidence.explained.add(origin)
        evidence.readers[origin].add(destination)
        evidence.readers[destination].add(origin)


def _evidence(graph: dict, changes: dict[str, str]) -> _Evidence:
    nodes = {n["key"]: n for n in graph["nodes"]}
    files = {n["file"]: n for n in nodes.values() if n["type"] == "file" and n.get("tracked")
             and changes.get(n["file"]) != "D"}
    result = _Evidence(set(files), {p: n["purpose"] for p, n in files.items() if n.get("purpose")})
    for edge in graph["edges"]:
        src, dest = nodes[edge["source"]], nodes[edge["target"]]
        if src.get("file") in files and dest.get("file") in files and src["file"] != dest["file"]:
            _record_link(result, src, edge["relation"], dest)
    return result


def _section(text: str, anchor: str) -> str:
    """Resolve a unique Markdown heading. A reference in a different section is insufficient."""
    headings = list(re.finditer(r"^(#{1,6})[ \t]+(.+)$", text, re.MULTILINE))
    matches = [h for h in headings if slug(h[2]) == anchor]
    if len(matches) != 1:
        return ""
    start = matches[0]
    end = next((h.start() for h in headings if h.start() > start.start() and len(h[1]) <= len(start[1])), len(text))
    return text[start.end():end]


def _used(root: Path, path: str, ref: str, evidence: _Evidence) -> bool:
    consumer, sep, anchor = ref.partition("#")
    if consumer in {path, "lockstep.yaml"} or _catalog(consumer) or consumer not in evidence.known:
        return False
    if not _regular(root, consumer):
        return False
    if not sep and consumer in evidence.readers[path]:
        return True
    if not consumer.lower().endswith(_DOCUMENTS):
        return False
    if not sep and consumer in evidence.mentions[path]:
        return True
    text = (root / consumer).read_text(encoding="utf-8", errors="replace")
    if sep:
        text = _section(text, anchor)
    names = (path, posixpath.relpath(path, posixpath.dirname(consumer) or "."))
    return any(re.search(r"(?<![\w./-])" + re.escape(name) + r"(?![\w./-])", text) for name in names)


def _invalid(row: dict, evidence: _Evidence) -> tuple[str, str]:
    owner = evidence.purposes.get(row["path"])
    if not owner or ("purpose" in row and (not isinstance(row["purpose"], str) or not row["purpose"].strip())):
        return "incomplete-exception", "supply a purpose in the file, layout or exception"
    if "purpose" in row and _first_sentence(row["purpose"]) != owner:
        return "conflicting-purpose", "remove the exception purpose and inherit the file or layout summary"
    fields = ("used_by", "separate_because")
    if any(not isinstance(row.get(name), str) or not row[name].strip() for name in fields):
        return "incomplete-exception", "supply used_by and separate_because"
    if row.get("lifetime") not in ("lasting", "record", "generated", "temporary"):
        return "invalid-lifetime", "choose lifetime lasting, record, generated or temporary"
    if row["lifetime"] == "generated" and row["path"] not in evidence.produced:
        return "unverified-generator", "declare the generator and inputs"
    if row["lifetime"] == "temporary":
        try:
            end = date.fromisoformat(str(row.get("end_condition")))
        except ValueError:
            return "missing-end-date", "supply a temporary end_condition date (YYYY-MM-DD)"
        if end <= datetime.now(timezone.utc).date():
            return "expired", "temporary end_condition reached; review for retirement or promotion"
    return "", ""


def _check_rows(root: Path, rows: list, evidence: _Evidence, changed: set[str]) -> tuple[set[str], list[Finding]]:
    findings: list[Finding] = []
    declared: set[str] = set()
    for row in rows:
        path = row.get("path") if isinstance(row, dict) else None
        if not isinstance(path, str) or not path or Path(path).is_absolute() or ".." in Path(path).parts:
            findings.append(Finding("lockstep.yaml", "missing-exception-path", "file_exceptions needs an exact path per entry"))
            continue
        if path in declared:
            findings.append(Finding(path, "duplicate-exception", "remove the duplicate file_exceptions entry"))
            continue
        declared.add(path)
        if not changed.intersection({path, str(row.get("used_by")).split("#")[0], "lockstep.yaml"}):
            continue
        code, reason = _invalid(row, evidence)
        if path not in evidence.known or not _regular(root, path):
            code, reason = "invalid-path", "select an exact tracked regular file or retire the exception"
        elif not reason and not _used(root, path, row["used_by"], evidence):
            code, reason = "unresolved-reader", "point used_by to a tracked reader or a runbook section referencing this file"
        if reason:
            findings.append(Finding(path, code, f"file_exceptions: {reason}"))
        else:
            evidence.readers[path].add(row["used_by"].partition("#")[0])
    return declared, findings


def _removed_links(root: Path, commit: str, changes: dict[str, str], evidence: _Evidence) -> list[Finding]:
    """A retained data link cannot hide the loss of an actual reader."""
    removed = {p for p, mode in changes.items() if mode == "D"}
    before = removed | {p for p in evidence.known if changes.get(p) != "A"}
    modules = module_paths(root, before)
    findings: list[Finding] = []
    lost: set[str] = set()
    unlinked: set[str] = set()
    for path in sorted(before | evidence.known):
        if not path.endswith((".md", ".py")) or _catalog(path):
            continue
        if path in before and path in changes:
            old = git_read(root, "show", f"{commit}:{path}")
            if old is None:
                raise ValueError(f"cannot read base consumer {path}; restore access to {commit}")
            targets = unlinked if path.endswith(".md") else lost
            targets.update(references(path, old, before, modules))
        if removed and path in evidence.known and _regular(root, path):
            text = (root / path).read_text(encoding="utf-8", errors="replace")
            for target in sorted(removed & references(path, text, before, modules)):
                findings.append(Finding(target, "dangling-reader", f"update remaining reference in {path} or restore the file"))
    for path in sorted(lost & evidence.known):
        if not evidence.readers[path]:
            findings.append(Finding(path, "lost-consumer", "last known consumer lost; check continued use or restore the reference"))
    findings.extend(Finding(path, "lost-reference", "last link lost; check continued use or restore the reference")
                    for path in sorted((unlinked - lost) & evidence.known)
                    if not evidence.readers[path] and not evidence.mentions[path])
    return findings


def _delta(raw: str) -> tuple[dict[str, str], dict[str, str]]:
    """Normalize moves to remove + add. A copy must justify a separate deliverable."""
    fields = iter(raw.rstrip("\0").split("\0") if raw else [])
    changes, copies = {}, {}
    for code in fields:
        path = next(fields)
        if code.startswith("R"):
            changes[path] = "D"
            changes[next(fields)] = "A"
        elif code.startswith("C"):
            copy = next(fields)
            copies[copy] = path
            changes[copy] = "A"
        else:
            changes[path] = code
    return changes, copies


def _new_path(path: str, evidence: _Evidence) -> Finding | None:
    missing = []
    if path not in evidence.purposes and path not in evidence.explained and path not in evidence.produced:
        missing.append("purpose")
    if not evidence.readers[path]:
        missing.append("consumer")
    if not missing:
        return None
    note = "Linked but no reader established. " if evidence.mentions[path] and not evidence.readers[path] else ""
    return Finding(path, "missing-" + "-".join(missing),
                   f"{note}Document {' and '.join(missing)} or add an exact lockstep.yaml file_exceptions entry")


def check(root: Path, base: str, graph: dict) -> list[str]:
    """Retain the original public messages and change-review JSON shape."""
    issues, _ = inspect_change(root, base, graph)
    return [str(issue) for issue in issues]


def inspect_change(root: Path, base: str, graph: dict) -> tuple[list[Finding], set[str]]:
    findings, added, _ = review(root, base, graph)
    return findings, added


def review(root: Path, base: str, graph: dict) -> tuple[list[Finding], set[str], _Evidence]:
    """Compare the tracked working tree with base, independent of commit structure and rename detection."""
    root = root.resolve()
    commit = (git_read(root, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}") or "").strip()
    if not commit:
        raise ValueError(f"Cannot resolve comparison base {base!r}. Fetch it or provide a local commit.")
    raw = git_read(root, "diff", "--find-copies=100%", "--find-copies-harder", "--name-status", "-z", commit, "--")
    if raw is None:
        raise ValueError(f"Cannot compare with base {commit}. Check the repository and index.")
    changes, copies = _delta(raw)
    evidence = _evidence(graph, changes)
    rows = (load_lockstep_yaml(root) or {}).get("file_exceptions", [])
    declared, findings = _check_rows(root, rows if isinstance(rows, list) else [], evidence, set(changes))
    if not isinstance(rows, list):
        findings.append(Finding("lockstep.yaml", "invalid-exceptions", "file_exceptions must be a list of exact file declarations"))
    new_paths = {path for path, status in changes.items() if status == "A"}
    additions = new_paths | {path for path, status in changes.items() if status == "T"}
    if "lockstep.yaml" in changes:
        old_rows = (load_lockstep_yaml(root, ref=commit) or {}).get("file_exceptions", [])
        if isinstance(old_rows, list):
            additions.update(r["path"] for r in old_rows if isinstance(r, dict) and isinstance(r.get("path"), str)
                             and r["path"] in evidence.known)
    for path in sorted(additions - declared):
        if path in copies:
            findings.append(Finding(path, "copy", f"copy of {copies[path]}; reuse it or justify the separate copy in file_exceptions"))
        elif problem := _new_path(path, evidence):
            findings.append(problem)
    return findings + _removed_links(root, commit, changes, evidence), new_paths, evidence
