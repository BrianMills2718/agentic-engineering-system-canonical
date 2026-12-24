"""Read Lockstep layout rows, `governed:` folders, `document_homes:`, committed git blobs, and 1-behavior OpenSpec convention."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import re
import subprocess

import yaml

from lockstep.contracts import ConfigError, GENERATED_DIRS, GeneratedPaths, outside_fences
from lockstep.plumbing.openspec_io import _comment_implementers, implementers
from lockstep.plumbing.openspec_io import read_requirements

SIDE_FILE = "lockstep.yaml"
SOURCE = "lockstep.yaml layout and OpenSpec"


@lru_cache(maxsize=8)
def _parse(text: str) -> object:
    # One edit-hook run asks for the plan many times, and a large lockstep.yaml takes seconds per parse with the
    # pure-Python loader. Keyed on the file's text, so an edited file is read again; callers must not change the result.
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def _data(root: Path) -> dict:
    path = root / SIDE_FILE
    if not path.is_file():
        return {}
    data = _parse(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def has_layout(root: Path) -> bool:
    """True when `root` has `lockstep.yaml` with a `layout:` list."""
    try:
        return isinstance(_data(root).get("layout"), list)
    except yaml.YAMLError:
        return False


def artifact_id(path: str) -> str:
    """A layout row's artifact ID: its path with `/` written as `:` (cog block IDs cannot hold `/`)."""
    return path.replace("/", ":")


def _kind(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    return "test" if path.startswith("tests/") or name.startswith("test_") else "source"


def _list(value: object) -> list[str]:
    return [str(v).strip() for v in value if str(v).strip()] if isinstance(value, list) else []


def layout_rows(root: Path) -> list[dict]:
    """The `layout:` rows, each as {path, purpose, implements, tests, exports}; rows without a path are skipped."""
    rows = []
    for row in _data(root).get("layout") or []:
        if isinstance(row, dict) and str(row.get("path") or "").strip():
            rows.append({"path": str(row["path"]).strip(), "purpose": str(row.get("purpose") or "").strip(),
                         "implements": _list(row.get("implements")), "tests": _list(row.get("tests")),
                         "exports": _list(row.get("exports"))})
    return rows


def governed(root: Path) -> list[str]:
    """The `governed:` folders: every file under one must be a layout row."""
    return _list(_data(root).get("governed"))


def layout_problems(root: Path) -> list[str]:
    """Each way the layout fails to be a plan: a row with no purpose, a repeated path, an unknown requirement, a row
    that leaves out a requirement its own file names in an `Implements:` line, or a document outside every home."""
    problems: list[str] = []
    known = read_requirements(root)
    raw = _data(root).get("layout")
    if not isinstance(raw, list):
        return [f"{SIDE_FILE} has no `layout:` list"]
    seen: set[str] = set()
    for n, row in enumerate(raw, 1):
        path = str(row.get("path") or "").strip() if isinstance(row, dict) else ""
        if not path:
            problems.append(f"{SIDE_FILE} layout row {n} has no path")
            continue
        if path in seen:
            problems.append(f"{SIDE_FILE} lists {path} twice")
        seen.add(path)
        if not str(row.get("purpose") or "").strip():
            problems.append(f"{SIDE_FILE} layout row for {path} has no purpose: say why the file exists")
        for ident in _list(row.get("implements")):
            if ident not in known:
                problems.append(f"{SIDE_FILE} layout row for {path} implements {ident}, which no OpenSpec spec or "
                                "active change defines (openspec/specs/<capability>/spec.md)")
    problems += _rows_missing_their_code(root, raw)
    problems += misplaced_documents(root)
    problems += research_promotion_problems(root)
    return problems


def _planned_implementers(root: Path, raw: list) -> list[tuple[str, str, str]]:
    """`Implements:` lines in the planned files only. A file with no row cannot contradict one, and a planned file that
    does not parse has no readable line; its tests and linters report the syntax, so neither stops the layout check."""
    found = _comment_implementers(root)
    for row in raw:
        path = str(row.get("path") or "").strip() if isinstance(row, dict) else ""
        if path.endswith(".py") and (root / path).is_file():
            try:
                found += implementers(root, only=root / path)
            except (SyntaxError, UnicodeDecodeError, ValueError):
                continue
    return found


def _rows_missing_their_code(root: Path, raw: list) -> list[str]:
    """Rows whose file's `Implements:` lines name a requirement the row's `implements` leaves out."""
    named: dict[str, set[str]] = {}
    for ident, where, *_ in _planned_implementers(root, raw):
        named.setdefault(where.rsplit(":", 1)[0], set()).add(ident)
    problems = []
    for row in raw:
        path = str(row.get("path") or "").strip() if isinstance(row, dict) else ""
        missing = sorted(named.get(path, set()) - set(_list(row.get("implements")) if path else []))
        if path and missing:
            problems.append(f"{SIDE_FILE} layout row for {path} leaves out {', '.join(missing)}, which the file says "
                            "it implements: add them to the row's `implements`, or drop the `Implements:` line")
    return problems


NOT_DOCUMENTS = ("README.MD", "AGENTS.MD", "CLAUDE.MD")  # instruction and front files live where their tools look
_NORMATIVE_REQ = re.compile(r"^ {0,3}#{3,4}[ \t]+Requirement:[ \t]*\S+", re.MULTILINE)
_IMPLEMENTS_LINE = re.compile(r"^[ \t]*Implements:[ \t]*\S+", re.MULTILINE)
_STANDARD_HOMES: dict[str, str] = {
    "wiki/": "Navigational build wiki (research/knowledge repositories only)",
    "docs/INDEX.md": "Auto-generated routing front door (never edit; rebuilt by lockstep check project)",
    "docs/generated/": "Auto-generated file catalog and capability pages (never edit; rebuilt by lockstep check project)",
    "docs/GUIDE.md": "Workflow guide and reading notes",
    "docs/index.md": "Legacy reading order front page (prefer docs/GUIDE.md to avoid Windows/macOS collision with docs/INDEX.md)",
    "docs/GOAL.md": "What this repository is for (1-page forward-intent contract)",
    "docs/REVIEW_BRIEF.md": "Self-contained current-state briefing (deliverable, domain bar, methodology, verified evidence, known limits)",
    "docs/UI_MODEL.md": "UI Object Model contract for frontend repositories (alias alongside human-facing/)",
    "docs/architecture/": "Design: what the system should be (arc42, LikeC4 or UML diagrams)",
    "docs/decisions/": "Decision records: one accepted choice each, with its reason",
    "docs/model/": "Domain models, semantic spectra, and system model traces",
    "docs/planning/": "Planning ledgers and open questions",
    "docs/reference/": "The API reference page built from docstrings",
    "docs/specs/": "Generated: the documentation site's copy of openspec/specs (make docs-specs); never edit",
    "openspec/": "Normative requirements (openspec/specs/) and change proposals (openspec/changes/)",
    "generated/": "Legacy generator output, rebuilt from its inputs; never edit",
    "research/": "Non-normative research: immutable research/raw/ inputs and synthesis (human promotion required for openspec/specs/)",
    "proposals/": "Design and architecture proposals before promotion into openspec/",
    "experiments/": "Bounded scratchpads and empirical experiments",
    "evidence/": "Retained observations: what a run or check showed, at which commit",
    "evals/": "Evaluation suites, golden sets, and scoring rubrics",
    "human-facing/": "Human-facing UX contracts, UI Object Models, and stakeholder briefs",
    "deployment/": "Deployment topology, environments, and release runbooks",
    "operations/": "Operational procedures, monitoring, and incident runbooks",
    "datasets/": "Dataset manifests, schemas, and provenance notes",
}


def _has_exact_docs_index(root: Path) -> bool:
    docs_dir = root / "docs"
    return docs_dir.is_dir() and "INDEX.md" in {p.name for p in docs_dir.iterdir()}


def generated_paths(root: Path) -> GeneratedPaths:
    """Resolve repo-relative generated-doc paths (`docs/INDEX.md` + `docs/generated/` by default, or legacy `generated/`)."""
    raw = _data(root).get("generated_dir")
    if raw is not None:
        cleaned = raw.strip().strip("/") if isinstance(raw, str) else ""
        if cleaned not in GENERATED_DIRS:
            raise ConfigError(f"{SIDE_FILE}: generated_dir must be one of {', '.join(GENERATED_DIRS)}, got {raw!r}")
        chosen = cleaned
    elif (root / "generated").is_dir() and not (root / "docs/generated").is_dir() and not _has_exact_docs_index(root):
        chosen = "generated"
    else:
        chosen = "docs/generated"
    base = Path(chosen)
    index_page = Path("docs/INDEX.md") if chosen == "docs/generated" else base / "INDEX.md"
    wiki_dir = base / "wiki"
    return GeneratedPaths(base, index_page, base / "files.md", wiki_dir, wiki_dir / "results.md")


def is_generated_doc_path(rel: str) -> bool:
    """True when `rel` is a Lockstep-generated doc target (`docs/INDEX.md`, `docs/generated/...`, or legacy `generated/...`)."""
    norm = rel.strip("/")
    return norm == "docs/INDEX.md" or norm.startswith(("docs/generated/", "generated/"))


def is_generated_wiki_exempt(rel: str) -> bool:
    """True for generated wiki/index/catalog outputs exempt from layout rows (while still flagging stray files like `generated/other.md`)."""
    from pathlib import PurePosixPath

    p = PurePosixPath(rel)
    if rel in ("docs/INDEX.md", "docs/generated/files.md", "generated/INDEX.md", "generated/files.md"):
        return True
    return p.parent in (PurePosixPath("docs/generated/wiki"), PurePosixPath("generated/wiki")) and rel.endswith(".md")


def check_docs_index_case_collision(root: Path, index_page: Path, marker: str) -> None:
    """Fail closed if writing `docs/INDEX.md` would overwrite a hand-written lowercase `docs/index.md` on NTFS/APFS."""
    if index_page != Path("docs/INDEX.md"):
        return
    docs_dir = root / "docs"
    if not docs_dir.is_dir():
        return
    names = {p.name for p in docs_dir.iterdir()}
    if "index.md" in names:
        text = (docs_dir / "index.md").read_text(encoding="utf-8", errors="replace")
        if marker not in text:
            raise ValueError(
                "docs/index.md exists without the Lockstep generated marker and collides with docs/INDEX.md on "
                "case-insensitive filesystems; rename docs/index.md (e.g. to docs/GUIDE.md) or set `generated_dir: generated` in lockstep.yaml"
            )


def standard_document_homes() -> dict[str, str]:
    """Return a fresh copy of the standard `wiki_methodology` concern-root `document_homes:` mapping."""
    return dict(_STANDARD_HOMES)


def _research_markdown_files(root: Path) -> list[str]:
    """Tracked (or disk, outside git) Markdown files under `research/` excluding `research/raw/`."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "research"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if listed.returncode == 0:
        rels = [r for r in listed.stdout.split("\0") if r]
    elif (root / "research").is_dir():
        rels = sorted(p.relative_to(root).as_posix() for p in (root / "research").rglob("*") if p.is_file())
    else:
        rels = []
    return [r for r in rels if r.lower().endswith(".md") and not r.startswith("research/raw/")]


def research_promotion_problems(root: Path) -> list[str]:
    """Deterministic promotion-wall check: refuse `### Requirement:` or `Implements:` under non-normative `research/`."""
    problems: list[str] = []
    for rel in _research_markdown_files(root):
        path = root / rel
        if not path.is_file():
            continue
        plain = outside_fences(path.read_text(encoding="utf-8-sig", errors="replace"))
        found = ([m for m, pat in (("`### Requirement:`", _NORMATIVE_REQ), ("`Implements:`", _IMPLEMENTS_LINE)) if pat.search(plain)])
        if found:
            problems.append(
                f"{rel} sits under non-normative `research/` but declares {' and '.join(found)}: "
                "promote accepted requirements explicitly into `openspec/specs/` instead of declaring them in `research/`"
            )
    return problems


def document_homes(root: Path) -> dict[str, str]:
    """`document_homes:` from lockstep.yaml: each home (a folder ending in `/`, or a file) and what belongs there."""
    raw = _data(root).get("document_homes")
    if not isinstance(raw, dict):
        return {}
    homes = {}
    for key, what in raw.items():
        home = str(key).strip().removeprefix("./").lstrip("/")
        if home and not home.endswith("/") and (root / home).is_dir():
            home += "/"  # a folder written without its trailing slash still holds its files
        homes[home] = str(what or "").strip()
    return homes


def misplaced_document(root: Path, rel: str) -> str | None:
    """Why the Markdown file `rel` sits under no declared document home, or None (also None with no homes)."""
    homes = document_homes(root)
    parts = rel.split("/")
    if (not homes or not rel.lower().endswith(".md") or parts[-1].upper() in NOT_DOCUMENTS or "tests" in parts[:-1]
            or any(part.startswith(".") for part in parts[:-1])):
        return None
    if any(rel == home or (home.endswith("/") and rel.startswith(home)) for home in homes):
        return None
    if any(isinstance(row, dict) and str(row.get("path") or "").strip() == rel for row in _data(root).get("layout") or []):
        return None  # a file the plan declares is in its place
    listed = "\n".join(f"- `{home}`: {what}" if what else f"- `{home}`" for home, what in homes.items())
    return (f"{rel} sits outside every document home declared in {SIDE_FILE} `document_homes:`. "
            f"Each kind of document has one home; move it to the one that fits, or declare a new home:\n{listed}")


def misplaced_documents(root: Path) -> list[str]:
    """One layout problem per tracked Markdown file outside every declared document home."""
    if not document_homes(root):
        return []
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.md", "*.MD"], capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if listed.returncode != 0:
        return [f"{SIDE_FILE} declares document_homes, but `git ls-files` failed in {root}, so no document was checked: "
                + listed.stderr.strip()[:200]]
    return [reason for rel in listed.stdout.split("\0") if rel and (reason := misplaced_document(root, rel))]


def target_from_layout(root: Path) -> dict:
    """The layout as the plan dict the rest of Lockstep reads (the `planned_artifacts` shape of an AES target)."""
    return {"governed_roots": governed(root),
            "planned_artifacts": [{"id": artifact_id(r["path"]), "locator": {"exact_path": r["path"]},
                                   "kind": _kind(r["path"]), "purpose": r["purpose"],
                                   "semantic_justification_refs": r["implements"], "exports": r["exports"],
                                   "tests": r["tests"]}
                                  for r in layout_rows(root)]}


def layout_context(root: Path, subject: str) -> dict:
    """What a planned file's docstring copies: its requirements word for word, its tests and its signatures.

    Raises RuntimeError for an ID no row has, as `aes context` does for an unknown ID.
    """
    row = next((r for r in layout_rows(root) if artifact_id(r["path"]) == subject), None)
    if row is None:
        raise RuntimeError(f"no layout row in {SIDE_FILE} has the artifact ID {subject}")
    known = read_requirements(root)
    return {"source": SOURCE, "subject": {"id": subject, "exports": row["exports"]},
            "implements": row["implements"],
            "requirements": [(ident, known.get(ident, f"{ident}: no OpenSpec requirement has this ID"))
                             for ident in row["implements"]],
            "tests": row["tests"]}


# --- Root discovery, governed folders, and git blob access (formerly aes_bridge.py) ---

import subprocess
from pathlib import Path



def find_root(start: Path) -> Path | None:
    """Nearest directory at or above `start` holding a `lockstep.yaml` whose `layout:` is the plan."""
    start = start.resolve()
    for candidate in [start, *start.parents]:
        if has_layout(candidate):
            return candidate
    return None


def context(root: Path, subject: str) -> dict:
    """The layout row's context; fails loudly on an unknown ID."""
    return layout_context(root, subject)


def target(root: Path) -> dict:
    """The layout plan in `planned_artifacts` dict shape."""
    return target_from_layout(root)


def governed_roots(root: Path) -> list[str]:
    """Folders under which every file must be planned."""
    return governed(root)


def under_governed(relpath: str, entry: str) -> bool:
    """Whether one `governed:` entry covers `relpath`: an entry ending in `/` covers every path under it, `.` covers
    the whole repository, and any other entry covers that file or a folder of that name (so `Makefile` does not
    cover `Makefile.bak`)."""
    if entry in (".", "./"):
        return True
    if entry.endswith("/"):
        return relpath.startswith(entry)
    return relpath == entry or relpath.startswith(entry + "/")


def artifact_for_path(root: Path, relpath: str) -> str | None:
    """Artifact ID for a planned path, or None."""
    for art in target(root).get("planned_artifacts") or []:
        if (art.get("locator") or {}).get("exact_path") == relpath:
            return art["id"]
    return None


def committed_text(root: Path, ref: str, relpath: str) -> str | None:
    """The text of `relpath` as committed at `ref`, or None when no file is there.

    Read from the object store, never the working tree, so a change cannot rewrite what is read (issue #67).
    """
    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    if git("cat-file", "-t", f"{ref}:{relpath}").stdout.strip() != "blob":
        return None
    shown = git("show", f"{ref}:{relpath}")
    if shown.returncode != 0:
        raise RuntimeError(f"git show {ref}:{relpath} failed: {shown.stderr.strip()[:300]}")
    return shown.stdout


def _governed_at(root: Path, base: str | None = None) -> list[str]:
    """`governed:` folders at `base` (when committed there), else from the working tree."""
    if base is not None and (text := committed_text(root, base, SIDE_FILE)) is not None:
        import yaml
        data = yaml.safe_load(text) or {}
        if isinstance(data, dict) and isinstance(data.get("governed"), list):
            if not has_layout(root) and isinstance(data.get("layout"), list) and data.get("layout") and governed_roots(root):
                return governed_roots(root)  # one-time migration retiring `layout:` into convention-governed domain folders
            return [g.strip() for g in data["governed"] if isinstance(g, str) and g.strip()]
    return governed_roots(root)


def is_governed(root: Path, relpath: str, base: str | None = None) -> bool:
    """True when `relpath` sits under any configured `governed:` folder (read at `base` when given)."""
    return any(under_governed(relpath, g) for g in _governed_at(root, base))


def convention_capability(root: Path, relpath: str) -> str | None:
    """Return matching OpenSpec capability slug when `relpath` is a 1-behavior Python module, `"__init__"` for package markers, else None."""
    from pathlib import PurePosixPath

    p = PurePosixPath(relpath)
    if p.suffix != ".py":
        return None
    if p.name in ("__init__.py", "__main__.py"):
        return p.stem
    kebab = p.stem.replace("_", "-")
    if (root / "openspec" / "specs" / kebab / "spec.md").is_file():
        return kebab
    changes_dir = root / "openspec" / "changes"
    if changes_dir.is_dir():
        for child in changes_dir.iterdir():
            if child.is_dir() and child.name != "archive" and (child / "specs" / kebab / "spec.md").is_file():
                return kebab
    return None
