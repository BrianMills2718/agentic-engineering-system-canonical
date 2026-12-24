"""Sources check: every requirement and decision record says where it came from.

A `Source:` line is either `Source: Brian, <date>: "<quote>"` or `Source: inferred by agent (<basis>)`;
a decision record may give `Decider:` instead. Items an agent inferred stay visible as such until Brian
accepts or cuts them.

Status: Active in verify and pre-push; scans `openspec/specs/` and `docs/decisions/DECISIONS.md`.

Implements: check-sources/sources-every-normative-item-names-its-source
Implements: check-sources/sources-the-statement-comes-before-its-source-line

Requirement text (generated):
    check-sources/sources-every-normative-item-names-its-source: The sources check SHALL fail when
        an OpenSpec requirement (in `openspec/specs` or an active change delta) or a decision record
        in `docs/decisions/` (numbered `docs/decisions/[0-9]*.md` ADRs and entries in
        `docs/decisions/DECISIONS.md`, whether authored as `### <Title>` subsections with
        `Source:`/`Decider:` lines or rows in the `## Accepted Decisions` table with a `Source /
        Evidence` column) has no source attribution, so nobody mistakes an agent's guess for the
        owner's rule. A decision record may give a `Decider:` line instead, and
        `lockstep.decisions.read` SHALL also read `docs/decisions/DECISIONS.md` entries (including
        `Governs:` targets when present) alongside numbered ADRs.
    check-sources/sources-the-statement-comes-before-its-source-line: The sources check SHALL fail
        when an OpenSpec requirement's first paragraph is its `Source:` line, printing `source-first
        <id>` with the file, so every requirement reads statement first and the spec reader never
        takes an empty statement.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
import re

from lockstep.plumbing.openspec_io import slug

DEFAULT_HUMAN_PATTERN = "brian"
_REQ = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$")
_SOURCE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(Source|Decider)(?:\*\*)?:\s*(.+?)\s*$")
_GOVERNS_LINE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Governs(?:\*\*)?:\s*(.+?)\s*$")
_STATUS_LINE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Status(?:\*\*)?:\s*(.+?)\s*$", re.IGNORECASE)
_SUPERSEDED_LINE = re.compile(r"superseded by\s+(.+)", re.IGNORECASE)
_SKIPPED_SECTIONS = ("## REMOVED", "## RENAMED")


@dataclass(frozen=True)
class Item:
    """One normative item: its ID, title, file, source class (brian, inferred, other, missing), the
    source line's text, the item's first paragraph (what it requires or decides), and whether its `Source:`
    line came before that paragraph."""

    id: str
    title: str
    where: str
    source: str
    text: str
    statement: str = ""
    source_first: bool = False


def classify(text: str, human_pattern: str = DEFAULT_HUMAN_PATTERN) -> str:
    """Name the kind of source a `Source:` or `Decider:` value gives.

    Args:
        text: The value after the colon; empty when there is no line.
        human_pattern: Regex (case-insensitive, matched at the start) for a source that names the
            human owner; defaults to `brian`, what code2check hardcoded.

    Returns:
        `missing`, `inferred`, `brian` or `other`.
    """
    low = text.lower()
    if not low:
        return "missing"
    if low.startswith("inferred"):
        return "inferred"
    if re.match(human_pattern, text, re.IGNORECASE):
        return "brian"
    return "other"


def _spec_items(root: Path, spec: Path, pattern: str) -> list[Item]:
    """Read the requirements of one spec or change delta with their source lines."""
    items: list[Item] = []
    capability = spec.parent.name
    current: dict | None = None
    skipping = False

    def close() -> None:
        """Record the requirement being read, if any."""
        if current is not None:
            items.append(Item(current["id"], current["title"], spec.relative_to(root).as_posix(),
                              classify(current["text"], pattern), current["text"], " ".join(current["body"]),
                              current["source_first"]))

    for line in spec.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            close()
            current = None
            skipping = line.startswith(_SKIPPED_SECTIONS)
            continue
        m = _REQ.match(line)
        if m:
            close()
            current = None if skipping else {"id": f"{capability}/{slug(m.group(1))}", "title": m.group(1), "text": "", "body": [],
                                         "done": False, "source_first": False}
            continue
        s = _SOURCE.match(line)
        if s and current is not None and s.group(1) == "Source" and not current["text"]:
            current["text"] = s.group(2)
            current["source_first"] = not current["body"]
        elif current is not None and not current["done"] and not line.startswith("#"):
            if line.strip():
                current["body"].append(line.strip())
            elif current["body"]:
                current["done"] = True
    close()
    return items


def _decision_item(root: Path, record: Path, pattern: str) -> Item:
    """Read one decision record's title and its `Source:` or `Decider:` line."""
    title, text, body, section = record.stem, "", [], ""
    for line in record.read_text(encoding="utf-8").splitlines():
        if line.startswith("# ") and title == record.stem:
            title = line[2:].strip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        s = _SOURCE.match(line)
        if s and not text:
            text = s.group(2)
        elif section.startswith("decision"):
            if line.strip() and not line.startswith(("#", "|")):
                body.append(line.strip())
            elif body:
                section = "done"
    return Item(f"decision/{record.stem}", title, record.relative_to(root).as_posix(), classify(text, pattern), text, " ".join(body))


def _split_governs(raw_text: str) -> list[str]:
    return [t.strip().rstrip(".").strip() for t in raw_text.split(",") if t.strip().rstrip(".").strip()]


def _parse_living_table(lines: list[str], start: int, rel: str, pattern: str) -> tuple[list[tuple[Item, str, str, list[str]]], int]:
    """Parse a Markdown table under `## Accepted Decisions` / `## Decisions`; return `(entries, next_index)`."""
    headers = [c.strip().lower() for c in lines[start].strip().strip("|").split("|")]
    src_col = next((i for i, h in enumerate(headers) if "source" in h or "decider" in h), None)
    gov_col = next((i for i, h in enumerate(headers) if "governs" in h), None)
    entries: list[tuple[Item, str, str, list[str]]] = []
    idx = start + 2  # skip separator row
    while idx < len(lines) and lines[idx].strip().startswith("|"):
        cells = [c.strip() for c in lines[idx].strip().strip("|").split("|")]
        idx += 1
        if not cells or not cells[0] or (cells[0].startswith("*(") and cells[0].endswith(")*")):
            continue
        title = cells[0]
        statement = cells[1] if len(cells) > 1 else ""
        src_text = cells[src_col] if (src_col is not None and src_col < len(cells)) else ""
        raw_gov = _split_governs(cells[gov_col]) if (gov_col is not None and gov_col < len(cells) and cells[gov_col]) else []
        item = Item(f"decision/decisions-{slug(title)}", title, rel, classify(src_text, pattern), src_text, statement)
        entries.append((item, "accepted", "", raw_gov))
    return entries, idx


def _flush_living_section(current: dict | None, rel: str, human_pattern: str) -> tuple[Item, str, str, list[str]] | None:
    if current is None:
        return None
    status_raw = current["status"] or "accepted"
    successor = current["successor"]
    if not successor and (m := _SUPERSEDED_LINE.search(status_raw)):
        successor = m.group(1).strip().rstrip(".")
    item = Item(f"decision/decisions-{slug(current['title'])}", current["title"], rel,
                classify(current["source"], human_pattern), current["source"], " ".join(current["body"]))
    return item, status_raw.split()[0].lower(), successor, current["governs"]


def _consume_living_line(current: dict, line: str) -> None:
    if not current["source"] and (sm := _SOURCE.match(line)):
        current["source"] = sm.group(2)
    elif not current["governs"] and (gm := _GOVERNS_LINE.match(line)):
        current["governs"] = _split_governs(gm.group(1))
    elif not current["status"] and (stm := _STATUS_LINE.match(line)):
        current["status"] = stm.group(1)
    elif line.strip() and not line.strip().startswith(("-", "*", "|", "#")):
        current["body"].append(line.strip())


def _append_flushed(entries: list[tuple[Item, str, str, list[str]]], current: dict | None, rel: str, human_pattern: str) -> None:
    flushed = _flush_living_section(current, rel, human_pattern)
    if flushed is not None:
        entries.append(flushed)


def _is_decision_table(h2: str, lines: list[str], idx: int) -> bool:
    return (
        h2.startswith(("accepted decision", "decision"))
        and lines[idx].strip().startswith("|")
        and idx + 1 < len(lines)
        and "---" in lines[idx + 1]
    )


def _living_decision_entries(root: Path, human_pattern: str = DEFAULT_HUMAN_PATTERN) -> list[tuple[Item, str, str, list[str]]]:
    """Parse `docs/decisions/DECISIONS.md` entries (`###` subsections and `## Accepted Decisions` table rows)."""
    path = root / "docs" / "decisions" / "DECISIONS.md"
    if not path.is_file():
        return []
    rel = path.relative_to(root).as_posix()
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    entries: list[tuple[Item, str, str, list[str]]] = []
    h2, current, idx = "", None, 0
    while idx < len(lines):
        line = lines[idx]
        if line.startswith("## "):
            _append_flushed(entries, current, rel, human_pattern)
            current, h2 = None, line[3:].strip().lower()
        elif h2.startswith("ruled out"):
            pass
        elif line.startswith("### "):
            _append_flushed(entries, current, rel, human_pattern)
            current = {"title": line[4:].strip(), "source": "", "status": "", "successor": "", "governs": [], "body": []}
        elif _is_decision_table(h2, lines, idx):
            _append_flushed(entries, current, rel, human_pattern)
            current = None
            table_entries, idx = _parse_living_table(lines, idx, rel, human_pattern)
            entries.extend(table_entries)
            continue
        elif current is not None:
            _consume_living_line(current, line)
        idx += 1
    _append_flushed(entries, current, rel, human_pattern)
    return entries


def check(root: Path, human_pattern: str = DEFAULT_HUMAN_PATTERN) -> list[Item]:
    """List every requirement and decision record under root with its source.

    Args:
        root: Repository root.
        human_pattern: See `classify`.

    Returns:
        Items from `openspec/specs`, then active change deltas, then `docs/decisions/` (numbered ADRs and `DECISIONS.md`).
    """
    specs = sorted((root / "openspec" / "specs").glob("*/spec.md"))
    changes = sorted(f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive")
    items = [i for spec in specs + changes for i in _spec_items(root, spec, human_pattern)]
    items += [_decision_item(root, r, human_pattern) for r in sorted((root / "docs" / "decisions").glob("[0-9]*.md"))]
    items += [item for item, _, _, _ in _living_decision_entries(root, human_pattern)]
    return items


def as_dicts(items: list[Item]) -> list[dict]:
    """Turn items into plain dictionaries for JSON output.

    Args:
        items: Items from `check`.

    Returns:
        One dictionary per item.
    """
    return [asdict(i) for i in items]

# --- DECISIONS.md & ADR reader (formerly decisions.py) ---

from dataclasses import dataclass, field
from pathlib import Path
import re

from lockstep.checks_domain.check_sources import DEFAULT_HUMAN_PATTERN, _decision_item, _living_decision_entries

_GOVERNS = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Governs(?:\*\*)?:\s*(.+?)\s*$")
_STATUS = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Status(?:\*\*)?:\s*(.+?)\s*$", re.IGNORECASE)
_FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_SUPERSEDED_BY = re.compile(r"superseded by\s+(.+)", re.IGNORECASE)


@dataclass
class Decision:
    """One decision record: ID, title, file, status, successor, statement, source, and its `Governs:` targets.

    `paths` are repository paths the record governs (a folder ends in `/`), `ids` are requirement or capability
    IDs, and `raw` is every target as written.
    """

    id: str
    title: str
    file: str
    status: str
    superseded_by: str
    statement: str
    source: str
    source_kind: str
    raw: list[str] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)

    @property
    def superseded(self) -> bool:
        return self.status.lower().startswith("superseded") or bool(self.superseded_by)


def _front(text: str) -> dict[str, str]:
    m = _FRONT.match(text)
    if not m:
        return {}
    found = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith((" ", "\t", "-")):
            found[key.strip().lower()] = value.strip().strip("'\"")
    return found


def _attach_targets(root: Path, decision: Decision, known: set[str]) -> None:
    for target in decision.raw:
        plain = target.split("#", 1)[0].strip("`")
        path = root / plain
        if plain and path.exists() and path.resolve().is_relative_to(root.resolve()):
            decision.paths.append(plain.rstrip("/") + ("/" if path.is_dir() else ""))
        elif target in known:
            decision.ids.append(target)


def read_decisions(root: Path, known_ids: set[str] | None = None, human_pattern: str = DEFAULT_HUMAN_PATTERN) -> list[Decision]:
    """Read every `docs/decisions/[0-9]*.md` ADR and `docs/decisions/DECISIONS.md` entry under root.

    Args:
        root: Repository root.
        known_ids: Requirement and capability IDs the plan defines; a target that is not a path and is in this set
            goes in `ids`.
        human_pattern: See `sources.classify`.

    Returns:
        The records in file order; none when there is no `docs/decisions/` folder.
    """
    root = Path(root)
    known = known_ids or set()
    found = []
    for record in sorted((root / "docs" / "decisions").glob("[0-9]*.md")):
        text = record.read_text(errors="replace", encoding="utf-8")
        front = _front(text)
        opening = _FRONT.match(text)
        body = text[opening.end():] if opening else text
        status, successor = front.get("status", ""), front.get("superseded_by", "")
        raw: list[str] = []
        for line in body.splitlines():
            if not raw and (m := _GOVERNS.match(line)):
                raw = [t.strip().rstrip(".").strip() for t in m.group(1).split(",") if t.strip().rstrip(".").strip()]
            elif not status and (m := _STATUS.match(line)):
                status = m.group(1)
        if not successor and (m := _SUPERSEDED_BY.search(status)):
            successor = m.group(1).strip().rstrip(".")
        item = _decision_item(root, record, human_pattern)
        decision = Decision(item.id, item.title, item.where, status.split()[0].lower() if status else "",
                            successor, item.statement, item.text, item.source, raw)
        _attach_targets(root, decision, known)
        found.append(decision)
    for item, status, successor, raw in _living_decision_entries(root, human_pattern):
        decision = Decision(item.id, item.title, item.where, status, successor, item.statement, item.text, item.source, raw)
        _attach_targets(root, decision, known)
        found.append(decision)
    return found
