"""Documentation standards and relative Markdown link check (`lockstep check docs`).

Status: Checks file-specific review against the executable version it covered. Enforces `docs/` structure (including configurable `docs.clean_folders` anti-proliferation rules), links, grounded `Human Follow-Ups` items, silent `trace: off` opt-out guards when `openspec/specs/` exists, glossary coverage of `model.c4` modules, and per-file `Status:` review (including hyphenated paths).

Implements: check-docs/docs-check-enforces-standard-docs-layout-and-clean-architecture-folder
Implements: check-docs/docs-check-forbids-wiki-folder-in-software-repositories
Implements: check-docs/docs-check-blocks-broken-relative-markdown-links
Implements: check-docs/docs-check-requires-status-docstring-on-governed-behavior-modules
Implements: check-docs/docs-check-requires-status-review-when-governed-code-changes
Implements: check-docs/docs-check-requires-grounded-human-follow-ups
Implements: check-docs/docs-check-refuses-silent-trace-off-when-specs-exist
Implements: check-docs/docs-check-enforces-glossary-coverage-of-architecture-modules
"""

from __future__ import annotations

from dataclasses import dataclass
import ast
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from lockstep.checks_domain.routing_index import extract_docstring_status
from lockstep.contracts import SIDE_FILE, outside_fences
from lockstep.plumbing.checks_config import DocsConfig, silent_trace_off_issue
from lockstep.plumbing.git_io import git_read, review_base_ref
from lockstep.plumbing.layout_io import governed_roots, under_governed

_DIAGRAM_EXTS = frozenset({".c4", ".mmd", ".puml"})
_INLINE_CODE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1")
_MD_LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
_REF_LINK = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*<?(\S+?)>?(?:[ \t]+.*)?$", re.MULTILINE)
_URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_STATUS_UNCHANGED = re.compile(r"(?im)^[ \t]*status-unchanged:[ \t]*(.+?)[ \t]*$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FOLLOWUP_HEADING_RE = re.compile(r"(?i)^human\s+follow[- ]?ups?\b")
_LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(.+)$")
_REF_USE_RE = re.compile(r"\[[^\]\n]+\]\[[^\]\n]+\]")
_HTTP_URL_RE = re.compile(r"https?://\S+")
_RUNTIME_ACTION_RE = re.compile(r"(?i)\[runtime-action\]")
_NONE_ITEM_RE = re.compile(r"(?i)^none\b")
_C4_PYTHON_META_RE = re.compile(r"\bmetadata\s*\{[^{}]*\bpython\s+['\"]([^'\"]+)['\"]", re.DOTALL)
_DEFAULT_GLOSSARY = "docs/reference/glossary.md"
_SKIP_DIRS = frozenset({".git", ".venv", "__pycache__", ".pytest_cache", ".lockstep", ".code2check", "node_modules"})


@dataclass(frozen=True)
class Finding:
    """One documentation standards finding: kind, repository-relative path, and plain-English reason."""

    kind: str
    where: str
    reason: str


@dataclass(frozen=True)
class Result:
    """Structured result for `lockstep check docs`."""

    findings: list[Finding]

    @property
    def ok(self) -> bool:
        return not self.findings


def _non_ignored_files(root: Path, *paths: str) -> list[str]:
    """Return sorted repository-relative non-ignored existing files under `paths` (or whole repo if empty)."""
    cmd = ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    if paths:
        cmd.extend(["--", *paths])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode == 0:
        return sorted({rel for rel in proc.stdout.split("\0") if rel and (root / rel).is_file()})
    targets = [root / p for p in paths] if paths else [root]
    found: set[str] = set()
    for target in targets:
        if target.is_file():
            found.add(target.resolve().relative_to(root.resolve()).as_posix())
        elif target.is_dir():
            for child in target.rglob("*"):
                if child.is_file() and not _SKIP_DIRS.intersection(child.relative_to(root).parts):
                    found.add(child.relative_to(root).as_posix())
    return sorted(found)


def _check_clean_folder(root: Path, folder: str, allowed_exact: set[str], allowed_exts: set[str], kind: str, hint: str) -> list[Finding]:
    if not (root / folder).is_dir(): return []
    prefix = f"{folder}/"
    return [Finding(kind, rel, f"unexpected file inside `{prefix}` ({hint}); allow `{sub}` in lockstep.yaml or consolidate it")
            for rel in _non_ignored_files(root, folder) if (sub := rel.removeprefix(prefix)) not in allowed_exact and Path(sub).suffix.lower() not in allowed_exts]


def _check_required_and_architecture(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Check required standard `docs/` files, single-owner `architecture/` & `decisions/`, and `docs.clean_folders`."""
    findings = [Finding("missing_required_doc", rel, f"required standard document `{rel}` is missing; create it or customize `docs.required_files` in lockstep.yaml")
                for rel in cfg.required_files if not (root / rel).is_file()]
    findings += _check_clean_folder(root, "docs/architecture", {"arc42.md", *cfg.architecture_allow_extra}, set(_DIAGRAM_EXTS), "extra_architecture_doc", "only `arc42.md` and diagrams belong here; see `docs.architecture_allow_extra`")
    findings += _check_clean_folder(root, "docs/decisions", {"DECISIONS.md", *cfg.decisions_allow_extra}, set(), "extra_decision_doc", "keep one uniform living `DECISIONS.md`; see `docs.decisions_allow_extra`")
    for folder, pats in sorted(cfg.clean_folders.items()):
        findings += _check_clean_folder(root, folder, {p for p in pats if not p.startswith("*.")}, {p[1:].lower() for p in pats if p.startswith("*.")}, "extra_folder_doc", f"governed by `docs.clean_folders[{folder!r}]`")
    return findings


def _check_software_wiki(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Block hand-maintained `wiki/` Markdown files in software repositories."""
    if cfg.repo_kind != "software" or not (root / "wiki").is_dir():
        return []
    msg = "software repositories use auto-generated `docs/INDEX.md` and `docs/generated/files.md`, not a hand-maintained `wiki/`; remove `wiki/` or explicitly set `docs: {repo_kind: research}` in lockstep.yaml"
    return [Finding("wiki_in_software_repo", rel, msg) for rel in _non_ignored_files(root, "wiki") if rel.lower().endswith(".md")]


def _extract_relative_targets(markdown_text: str) -> list[str]:
    """Return raw relative link targets outside fenced code blocks and inline code spans."""
    plain = _INLINE_CODE.sub(" ", outside_fences(markdown_text))
    return [m.group(1) for pat in (_MD_LINK, _REF_LINK) for m in pat.finditer(plain)]


def _check_markdown_links(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Check that every relative Markdown link under `cfg.link_roots` resolves inside the repository."""
    if not cfg.check_links or not cfg.link_roots:
        return []
    root_res = root.resolve()
    findings: list[Finding] = []
    for rel in (r for r in _non_ignored_files(root, *cfg.link_roots) if r.lower().endswith(".md")):
        path, seen = root / rel, set()
        for raw_target in _extract_relative_targets(path.read_text(encoding="utf-8", errors="replace")):
            if raw_target in seen or "{{" in raw_target or "}}" in raw_target:
                continue
            seen.add(raw_target)
            cleaned = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
            if not cleaned or _URI_SCHEME.match(cleaned):
                continue
            decoded = unquote(cleaned)
            dest = (root_res / decoded.lstrip("/")).resolve() if decoded.startswith("/") else (path.parent / decoded).resolve()
            if not dest.is_relative_to(root_res):
                findings.append(Finding("broken_link", rel, f"relative link `{raw_target}` escapes the repository root; point to a valid repo-relative path or disable `docs.check_links`"))
            elif not dest.exists():
                findings.append(Finding("broken_link", rel, f"broken relative link `{raw_target}` (target does not exist); fix or remove the link, or set `docs.check_links: false`"))
    return findings


def _check_governed_status(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require a non-empty `Status:` line in every non-ignored 1-behavior Python module under `governed:`."""
    roots = governed_roots(root) if cfg.require_status else []
    if not roots:
        return []
    return [
        Finding("missing_status", rel, f"governed behavior module `{rel}` has no `Status:` line in its module docstring; add a plain-English `Status:` line or set `docs.require_status: false` in lockstep.yaml")
        for rel in _non_ignored_files(root)
        if rel.endswith(".py") and Path(rel).name not in ("__init__.py", "__main__.py")
        and any(under_governed(rel, g) for g in roots) and not extract_docstring_status(root / rel)
    ]


def _strip_docstrings_ast(source: str) -> str | None:
    """Return a canonical AST dump with module/class/function docstrings removed, or None on syntax error."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                node.body = node.body[1:]
    return ast.dump(tree, include_attributes=False)


def _status_from_source(source: str) -> str:
    """Extract the `Status:` line from raw Python source text without reading from disk."""
    try: doc = ast.get_docstring(ast.parse(source)) or ""
    except SyntaxError: return ""
    for line in doc.splitlines():
        if (s := line.strip()).lower().startswith("status:"):
            return " ".join(s.split(":", 1)[1].split())
    return ""


def _attestations(text: str) -> set[str]:
    """Return valid targets, keeping hyphens within filenames."""
    sep = re.compile(r"^([^\s—:]+?)\s*(?:—|--|:| - )\s*(.+)$")
    return {match[1].strip("`'\"").replace("\\", "/") for line in _STATUS_UNCHANGED.finditer(outside_fences(text))
            if (match := sep.match(line[1].strip())) and len(match[2].split()) >= 3}


def _blamed_lines(blame: str) -> list[tuple[str, str]]:
    """Read the hash and tab-prefixed source line in each git line-porcelain block."""
    reviews = []
    rev = ""
    for line in blame.split("\n"):
        if line.startswith("\t"):
            reviews.append(("" if not rev.strip("0") else rev, line[1:]))
            rev = ""
        elif not rev:
            rev = line.partition(" ")[0]
    # Mask fences in the whole proposal, preserving the revision for each source line.
    visible = outside_fences("\n".join(text for _, text in reviews)).splitlines()
    return [(rev, text) for (rev, _), text in zip(reviews, visible) if text]


def _proposal_reviews(root: Path, base: str) -> list[tuple[str, str]]:
    """Use the revision of the explanation itself, even if another line changed later."""
    folder = "openspec/changes"
    tracked = (git_read(root, "diff", "--name-only", base, "--", folder) or "").splitlines()
    new = (git_read(root, "ls-files", "--others", "--exclude-standard", "--", folder) or "").splitlines()
    reviews = []
    for rel in tracked + new:
        if not rel.endswith("/proposal.md") or "/archive/" in rel or not (root / rel).is_file():
            continue
        # Blame uses zero for a line in the working copy. New files have no history.
        if rel in new:
            reviews.append(("", (root / rel).read_text(encoding="utf-8", errors="replace")))
        else:
            blame = git_read(root, "blame", "--line-porcelain", "--", rel) or ""
            reviews.extend(_blamed_lines(blame))
    return reviews


def _review_targets(root: Path, base: str, modules: set[str]) -> dict[str, set[str]]:
    """Bind a commit or proposal explanation to one unambiguous module and revision."""
    history = (git_read(root, "log", "-z", "--format=%H%x00%B", f"{base}..HEAD") or "").split("\0")
    commits = dict(zip(history[::2], history[1::2]))
    found: dict[str, set[str]] = {}
    for rev, text in [*commits.items(), *_proposal_reviews(root, base)]:
        if rev and rev not in commits:
            continue
        for name in _attestations(text):
            matches = [p for p in modules if name in (p, Path(p).name, Path(p).stem)]
            if len(matches) == 1:
                found.setdefault(matches[0], set()).add(rev)
    return found


def _fresh_status(root: Path, base: str, rel: str, status: str, body: str | None) -> bool:
    """An updated status covers the code at that edit and subsequent doc-only changes."""
    revisions = git_read(root, "log", "--format=%H", f"{base}..HEAD", "--", rel)
    if revisions is None:
        return False
    for rev in revisions.splitlines():
        previous = git_read(root, "show", f"{rev}:{rel}") or ""
        if _status_from_source(previous) != status:
            return True
        if _strip_docstrings_ast(previous) != body:
            return False
    return True


def _needs_review(root: Path, base: str, rel: str, reviews: set[str]) -> bool:
    original = git_read(root, "show", f"{base}:{rel}")
    if not original or not (prior := _status_from_source(original)):
        return False
    current = (root / rel).read_text(encoding="utf-8", errors="replace")
    body = _strip_docstrings_ast(current)
    if body == _strip_docstrings_ast(original):
        return False
    status = _status_from_source(current)
    if status and status != prior and _fresh_status(root, base, rel, status, body):
        return False
    return not any(not rev or _strip_docstrings_ast(git_read(root, "show", f"{rev}:{rel}") or "") == body
                   for rev in reviews)


def _check_status_review(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require a status update or explanation for the current executable code."""
    roots = governed_roots(root) if cfg.require_status_review else []
    if not roots or not (base := review_base_ref(root)):
        return []
    changed = set((git_read(root, "diff", "--name-only", "-z", base) or "").split("\0"))
    modules = {p for p in _non_ignored_files(root) if p.endswith(".py") and Path(p).name not in ("__init__.py", "__main__.py")
               and any(under_governed(p, g) for g in roots)}
    if not changed & modules:
        return []
    reviews = _review_targets(root, base, modules)
    return [Finding("status_not_reviewed", rel,
                    f"review the current code in `{rel}`. Update its `Status:` or add "
                    f"`Status-unchanged: {rel} — <reason>` (3+ words) to this commit or proposal")
            for rel in sorted(changed & modules) if _needs_review(root, base, rel, reviews.get(rel, set()))]


def _iter_human_followup_items(text: str) -> list[tuple[int, str]]:
    """Return `(1-based line, joined item text)` for list items under `Human Follow-Up(s)` headings outside fences."""
    items: list[tuple[int, str]] = []
    level: int | None = None
    cur_line = 0
    cur_parts: list[str] = []
    for lineno, raw in enumerate(outside_fences(text).splitlines(), 1):
        if m := _HEADING_RE.match(raw):
            if cur_parts: items.append((cur_line, " ".join(cur_parts))); cur_parts = []
            lvl = len(m.group(1))
            level = lvl if _FOLLOWUP_HEADING_RE.match(m.group(2)) else (None if level is not None and lvl <= level else level)
        elif level is None:
            continue
        elif m := _LIST_ITEM_RE.match(raw):
            if cur_parts: items.append((cur_line, " ".join(cur_parts)))
            cur_line, cur_parts = lineno, [m.group(1).strip()]
        elif cur_parts and raw[:1] in (" ", "\t") and raw.strip():
            cur_parts.append(raw.strip())
        elif cur_parts:
            items.append((cur_line, " ".join(cur_parts))); cur_parts = []
    if cur_parts:
        items.append((cur_line, " ".join(cur_parts)))
    return items


def _check_human_followups(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require every `Human Follow-Ups` list item to carry a Markdown link, URL, or `[runtime-action]` marker."""
    if not cfg.check_human_followups or not cfg.link_roots:
        return []
    msg = "human follow-up item has no verified artifact link or `[runtime-action]` tag; link a real committed file/external authority (verified by `docs.check_links`), add `[runtime-action]`, or set `docs.check_human_followups: false` in lockstep.yaml"
    findings: list[Finding] = []
    for rel in (r for r in _non_ignored_files(root, *cfg.link_roots) if r.lower().endswith(".md")):
        for lineno, item in _iter_human_followup_items((root / rel).read_text(encoding="utf-8", errors="replace")):
            plain = _INLINE_CODE.sub(" ", item)
            if not (_NONE_ITEM_RE.match(item) or _RUNTIME_ACTION_RE.search(item) or _MD_LINK.search(plain) or _REF_USE_RE.search(plain) or _HTTP_URL_RE.search(plain)):
                findings.append(Finding("ungrounded_human_followup", f"{rel}:{lineno}", msg))
    return findings


def _check_spec_trace_active(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Refuse silent `checks.trace: off` when `openspec/specs/*/spec.md` exists and no `trace.off_reason` is recorded."""
    msg = silent_trace_off_issue(root) if cfg.check_spec_trace_active else None
    return [Finding("silent_trace_off", SIDE_FILE, f"{msg} (or set `docs.check_spec_trace_active: false`)")] if msg else []


def _module_covered_in_glossary(mod: str, text_low: str) -> bool:
    """True when `mod` (full dotted name, `<stem>.py`, stem token, or space/hyphen words) appears in `text_low`."""
    stem = mod.rsplit(".", 1)[-1].lower()
    words = "[ _-]+".join(re.escape(p) for p in stem.split("_") if p)
    return mod.lower() in text_low or f"{stem}.py" in text_low or bool(words and re.search(rf"(?<![a-z0-9_]){words}(?![a-z0-9_])", text_low))


def _check_glossary_coverage(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require `docs/architecture/*.c4` Python modules to be covered in the repo glossary when present."""
    if not cfg.check_glossary_coverage:
        return []
    grel = cfg.glossary_path or _DEFAULT_GLOSSARY
    gpath = root / grel
    if not gpath.is_file():
        return [Finding("missing_glossary", grel, f"configured `docs.glossary_path` (`{grel}`) does not exist; create it or update `docs.glossary_path` / `docs.check_glossary_coverage: false` in {SIDE_FILE}")] if cfg.glossary_path else []
    c4_files = [r for r in _non_ignored_files(root, "docs/architecture") if r.lower().endswith(".c4")]
    if not c4_files:
        return []
    text_low, excl, findings, seen = gpath.read_text(encoding="utf-8", errors="replace").lower(), {e.lower() for e in cfg.glossary_exclude}, [], set()
    for c4_rel in c4_files:
        for mod in _C4_PYTHON_META_RE.findall((root / c4_rel).read_text(encoding="utf-8", errors="replace")):
            if mod in seen or mod.lower() in excl or mod.rsplit(".", 1)[-1].lower() in excl:
                continue
            seen.add(mod)
            if not _module_covered_in_glossary(mod, text_low):
                findings.append(Finding("undocumented_glossary_module", grel, f"architecture module `{mod}` from `{c4_rel}` is not covered in `{grel}`; document its domain terms in `{grel}`, exclude it via `docs.glossary_exclude`, or set `docs.check_glossary_coverage: false` in {SIDE_FILE}"))
    return findings


def check(root: Path, cfg: DocsConfig | None = None) -> Result:
    """Run all configured documentation-standards checks for `root` and return findings."""
    active = cfg or DocsConfig()
    return Result([
        *_check_required_and_architecture(root, active), *_check_software_wiki(root, active),
        *_check_markdown_links(root, active), *_check_human_followups(root, active),
        *_check_governed_status(root, active), *_check_status_review(root, active),
        *_check_spec_trace_active(root, active), *_check_glossary_coverage(root, active),
    ])
