"""Documentation standards and relative Markdown link check (`lockstep check docs`).

Status: Active (block); enforces required `docs/` files, clean `architecture/` & `decisions/`, no software `wiki/`, links, and per-file `Status:` review.

Implements: check-docs/docs-check-enforces-standard-docs-layout-and-clean-architecture-folder
Implements: check-docs/docs-check-forbids-wiki-folder-in-software-repositories
Implements: check-docs/docs-check-blocks-broken-relative-markdown-links
Implements: check-docs/docs-check-requires-status-docstring-on-governed-behavior-modules
Implements: check-docs/docs-check-requires-status-review-when-governed-code-changes

Requirement text (generated):
    check-docs/docs-check-enforces-standard-docs-layout-and-clean-architecture-folder: When
        `checks.docs` is enabled in `lockstep.yaml` (`off` by default when absent; configurable as
        `block`, `warn`, or `off`), `lockstep check docs` SHALL verify that every path listed in
        `docs.required_files` (defaulting to `docs/GOAL.md`, `docs/architecture/arc42.md`,
        `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, and `docs/REVIEW_BRIEF.md`;
        setting `required_files: []` disables this sub-check) exists as a file, that all non-ignored
        files recursively under `docs/architecture/` (when present) are only `arc42.md`, diagram
        files (`*.c4`, `*.mmd`, `*.puml`), or relative paths inside `docs/architecture/` explicitly
        listed in `docs.architecture_allow_extra`, and that all non-ignored files recursively under
        `docs/decisions/` (when present) are only `DECISIONS.md` or relative paths inside
        `docs/decisions/` explicitly listed in `docs.decisions_allow_extra`. Every finding SHALL
        name the missing or unexpected file and the recovery action (`docs.required_files`,
        `docs.architecture_allow_extra`, `docs.decisions_allow_extra`, or consolidating into
        `docs/architecture/arc42.md` / `docs/decisions/DECISIONS.md`), and malformed `docs:`
        settings SHALL exit 2.
    check-docs/docs-check-forbids-wiki-folder-in-software-repositories: When `checks.docs` is
        enabled in `lockstep.yaml`, `lockstep check docs` SHALL read `docs.repo_kind` (`software` by
        default, or `research`; any other value SHALL exit 2). When `docs.repo_kind` is `software`,
        any tracked or non-ignored Markdown file under `wiki/` SHALL be reported as a blocking
        finding directing the author to remove `wiki/` (software repositories use auto-generated
        `docs/INDEX.md` and `docs/generated/files.md`) or explicitly set `docs: {repo_kind:
        research}` in `lockstep.yaml`. When `docs.repo_kind` is `research`, files under `wiki/`
        SHALL be allowed.
    check-docs/docs-check-blocks-broken-relative-markdown-links: When `checks.docs` is enabled and
        `docs.check_links` is `true` (the default; setting `check_links: false` disables link
        checking), `lockstep check docs` SHALL scan non-ignored Markdown files under
        `docs.link_roots` (defaulting to `["docs", "README.md", "AGENTS.md"]`) outside fenced code
        blocks and inline code spans, and SHALL report every relative Markdown link
        (`[text](target)`, image link `![alt](target)`, or reference definition `[label]: target` —
        stripping `#fragment` and `?query`, URL-decoding percent escapes, and ignoring URI schemes
        such as `http:`, `https:`, `mailto:`, `tel:`, `data:`, and pure `#anchor` links) whose
        target file or folder does not exist or escapes the repository root.
    check-docs/docs-check-requires-status-docstring-on-governed-behavior-modules: When `checks.docs`
        is enabled and `docs.require_status` is `true` (the default; setting `require_status: false`
        disables it), `lockstep check docs` SHALL verify that every non-ignored
        non-`__init__.py`/`__main__.py` Python module under `lockstep.yaml`'s `governed:` folders
        declares a non-empty `Status:` line in its module docstring, reporting each missing module
        with recovery guidance.
    check-docs/docs-check-requires-status-review-when-governed-code-changes: When `checks.docs` is
        enabled and `docs.require_status_review` is `true` in `lockstep.yaml` (`false` by default
        when absent), `lockstep check docs` SHALL compare every modified
        non-`__init__.py`/`__main__.py` Python module under `governed:` against the branch's merge
        base (`origin/HEAD`/`origin/main` or local `main`/`master` when on a feature branch),
        ignoring docstring-only or auto-synced `Requirement text (generated):` changes via
        docstring-stripped AST comparison. When a module's executable code changed while its
        `Status:` line stayed identical, `lockstep check docs` SHALL report `status_not_reviewed`
        and exit 1 unless the author either updated `Status:` in that module or recorded a per-file
        attestation `Status-unchanged: <path-or-filename-or-stem|all> — <reason>` (at least 3 words;
        also accepting `-` or `:` separator) in a branch commit message or a proposal modified on
        the current branch (unrelated unarchived proposals SHALL NOT exempt modified modules).
"""

from __future__ import annotations

from dataclasses import dataclass
import ast
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from lockstep.checks_domain.routing_index import extract_docstring_status
from lockstep.contracts import outside_fences
from lockstep.plumbing.checks_config import DocsConfig
from lockstep.plumbing.git_io import default_merge_base, git_read
from lockstep.plumbing.layout_io import governed_roots, under_governed

_DIAGRAM_EXTS = frozenset({".c4", ".mmd", ".puml"})
_INLINE_CODE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1")
_MD_LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
_REF_LINK = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*<?(\S+?)>?(?:[ \t]+.*)?$", re.MULTILINE)
_URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_STATUS_UNCHANGED = re.compile(r"(?im)^[ \t]*status-unchanged:[ \t]*(.+?)[ \t]*$")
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


def _check_required_and_architecture(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Check required standard `docs/` files and ensure `docs/architecture/` stays clean."""
    findings: list[Finding] = []
    for rel in cfg.required_files:
        if not (root / rel).is_file():
            findings.append(Finding(
                "missing_required_doc",
                rel,
                f"required standard document `{rel}` is missing; create it or customize `docs.required_files` in lockstep.yaml",
            ))
    arch_dir = root / "docs" / "architecture"
    if arch_dir.is_dir():
        allowed_extra = set(cfg.architecture_allow_extra)
        for rel in _non_ignored_files(root, "docs/architecture"):
            sub = rel.removeprefix("docs/architecture/")
            if sub == "arc42.md" or Path(sub).suffix.lower() in _DIAGRAM_EXTS or sub in allowed_extra:
                continue
            findings.append(Finding(
                "extra_architecture_doc",
                rel,
                f"unexpected file inside `docs/architecture/` (only `arc42.md` and diagrams `*.c4`/`*.mmd`/`*.puml` belong here); "
                f"consolidate into `docs/architecture/arc42.md` or allow `{sub}` in `docs.architecture_allow_extra` in lockstep.yaml",
            ))
    decisions_dir = root / "docs" / "decisions"
    if decisions_dir.is_dir():
        allowed_dec = set(cfg.decisions_allow_extra)
        for rel in _non_ignored_files(root, "docs/decisions"):
            sub = rel.removeprefix("docs/decisions/")
            if sub == "DECISIONS.md" or sub in allowed_dec:
                continue
            findings.append(Finding(
                "extra_decision_doc",
                rel,
                f"unexpected file inside `docs/decisions/` (keep one uniform living `DECISIONS.md`); "
                f"fold into `docs/decisions/DECISIONS.md` or allow `{sub}` in `docs.decisions_allow_extra` in lockstep.yaml",
            ))
    return findings


def _check_software_wiki(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Block hand-maintained `wiki/` Markdown files in software repositories."""
    if cfg.repo_kind != "software" or not (root / "wiki").is_dir():
        return []
    findings: list[Finding] = []
    for rel in _non_ignored_files(root, "wiki"):
        if rel.lower().endswith(".md"):
            findings.append(Finding(
                "wiki_in_software_repo",
                rel,
                "software repositories use auto-generated `docs/INDEX.md` and `docs/generated/files.md`, not a hand-maintained `wiki/`; "
                "remove `wiki/` or explicitly set `docs: {repo_kind: research}` in lockstep.yaml",
            ))
    return findings


def _strip_inline_code(text: str) -> str:
    """Replace inline code spans with spaces while preserving line structure."""
    return _INLINE_CODE.sub(" ", text)


def _extract_relative_targets(markdown_text: str) -> list[str]:
    """Return raw relative link targets outside fenced code blocks and inline code spans."""
    plain = _strip_inline_code(outside_fences(markdown_text))
    targets: list[str] = []
    for m in _MD_LINK.finditer(plain):
        targets.append(m.group(1))
    for m in _REF_LINK.finditer(plain):
        targets.append(m.group(1))
    return targets


def _check_markdown_links(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Check that every relative Markdown link under `cfg.link_roots` resolves inside the repository."""
    if not cfg.check_links or not cfg.link_roots:
        return []
    root_res = root.resolve()
    md_files = [rel for rel in _non_ignored_files(root, *cfg.link_roots) if rel.lower().endswith(".md")]
    findings: list[Finding] = []
    for rel in md_files:
        path = root / rel
        text = path.read_text(encoding="utf-8", errors="replace")
        seen: set[str] = set()
        for raw_target in _extract_relative_targets(text):
            if raw_target in seen or "{{" in raw_target or "}}" in raw_target:
                continue
            seen.add(raw_target)
            cleaned = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
            if not cleaned or _URI_SCHEME.match(cleaned):
                continue
            decoded = unquote(cleaned)
            dest = (root_res / decoded.lstrip("/")).resolve() if decoded.startswith("/") else (path.parent / decoded).resolve()
            if not dest.is_relative_to(root_res):
                findings.append(Finding(
                    "broken_link",
                    rel,
                    f"relative link `{raw_target}` escapes the repository root; point to a valid repo-relative path or disable `docs.check_links`",
                ))
            elif not dest.exists():
                findings.append(Finding(
                    "broken_link",
                    rel,
                    f"broken relative link `{raw_target}` (target does not exist); fix or remove the link, or set `docs.check_links: false`",
                ))
    return findings


def _check_governed_status(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require a non-empty `Status:` line in every non-ignored 1-behavior Python module under `governed:`."""
    if not cfg.require_status:
        return []
    roots = governed_roots(root)
    if not roots:
        return []
    findings: list[Finding] = []
    for rel in _non_ignored_files(root):
        if not rel.endswith(".py") or Path(rel).name in ("__init__.py", "__main__.py"):
            continue
        if not any(under_governed(rel, g) for g in roots):
            continue
        if not extract_docstring_status(root / rel):
            findings.append(Finding(
                "missing_status",
                rel,
                f"governed behavior module `{rel}` has no `Status:` line in its module docstring; "
                "add a plain-English `Status:` line or set `docs.require_status: false` in lockstep.yaml",
            ))
    return findings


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
    try:
        doc = ast.get_docstring(ast.parse(source))
    except SyntaxError:
        return ""
    if not doc:
        return ""
    for line in doc.splitlines():
        s = line.strip()
        if s.lower().startswith("status:"):
            return " ".join(s.split(":", 1)[1].split())
    return ""


def _review_base_ref(root: Path) -> str | None:
    """Return merge base against origin default branch, or local `main`/`master` when on a feature branch."""
    if base := default_merge_base(root, "HEAD"):
        return base
    branch = (git_read(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    for ref in ("main", "master"):
        if branch and branch != ref:
            if mb := git_read(root, "merge-base", ref, "HEAD"):
                return mb.strip()
    return None


def _status_unchanged_targets(root: Path, base: str) -> set[str]:
    """Return attested targets (`rel`, filename, stem, or `'all'`) from branch commits or branch-modified proposals.

    Each attestation line must take the form `Status-unchanged: <target> — <3+ word reason>` (or `:` / `-` separator).
    Unrelated unarchived proposals untouched by this branch are ignored.
    """
    texts = [git_read(root, "log", f"{base}..HEAD", "--format=%B") or ""]
    branch_files = (git_read(root, "diff", "--name-only", base, "--", "openspec/changes") or "").splitlines()
    branch_files += (git_read(root, "ls-files", "--others", "--exclude-standard", "--", "openspec/changes") or "").splitlines()
    for rel in sorted({f.strip() for f in branch_files if f.strip().endswith("/proposal.md") and "/archive/" not in f}):
        prop = root / rel
        if prop.is_file():
            texts.append(prop.read_text(encoding="utf-8", errors="replace"))
    targets: set[str] = set()
    sep_re = re.compile(r"^\s*([^\s—:-]+)\s*(?:—|--|-|:)\s*(.+)$")
    for text in texts:
        for match in _STATUS_UNCHANGED.finditer(text):
            parsed = sep_re.match(match.group(1).strip())
            if not parsed:
                continue
            target_token = parsed.group(1).strip().strip("`'\"").replace("\\", "/")
            reason_words = parsed.group(2).split()
            if target_token and len(reason_words) >= 3:
                targets.add(target_token)
    return targets


def _is_attested(rel: str, attested: set[str]) -> bool:
    p = Path(rel)
    return "all" in attested or rel in attested or p.name in attested or p.stem in attested


def _check_status_review(root: Path, cfg: DocsConfig) -> list[Finding]:
    """Require `Status:` update or per-file `Status-unchanged: <file> — <reason>` when governed Python code changes."""
    if not cfg.require_status_review:
        return []
    roots = governed_roots(root)
    base = _review_base_ref(root) if roots else None
    if not roots or not base:
        return []
    attested = _status_unchanged_targets(root, base)
    changed = (git_read(root, "diff", "--name-only", base) or "").splitlines()
    findings: list[Finding] = []
    for rel in sorted({c.strip() for c in changed if c.strip()}):
        if not rel.endswith(".py") or Path(rel).name in ("__init__.py", "__main__.py"):
            continue
        if not any(under_governed(rel, g) for g in roots) or not (root / rel).is_file():
            continue
        if _is_attested(rel, attested):
            continue
        base_src = git_read(root, "show", f"{base}:{rel}")
        if base_src is None:
            continue
        cur_src = (root / rel).read_text(encoding="utf-8", errors="replace")
        if _strip_docstrings_ast(base_src) == _strip_docstrings_ast(cur_src):
            continue
        base_status, cur_status = _status_from_source(base_src), _status_from_source(cur_src)
        if base_status and base_status == cur_status:
            findings.append(Finding(
                "status_not_reviewed",
                rel,
                f"governed module `{rel}` changed code since base while its `Status:` line stayed identical; "
                f"update `Status:` in its module docstring, or if behavior did not change add "
                f"`Status-unchanged: {Path(rel).name} — <reason>` (3+ words) to your commit message or branch proposal",
            ))
    return findings


def check(root: Path, cfg: DocsConfig | None = None) -> Result:
    """Run all configured documentation-standards checks for `root` and return findings."""
    active = cfg or DocsConfig()
    findings = [
        *_check_required_and_architecture(root, active),
        *_check_software_wiki(root, active),
        *_check_markdown_links(root, active),
        *_check_governed_status(root, active),
        *_check_status_review(root, active),
    ]
    return Result(findings)
