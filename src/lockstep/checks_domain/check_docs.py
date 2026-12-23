"""Documentation standards and relative Markdown link check (`lockstep check docs`).

Status: Active; enforces standard `docs/` files, clean `docs/architecture/` and `docs/decisions/`, no `wiki/` in software repos, working relative links, and code `Status:` lines.

Implements: check-docs/docs-check-enforces-standard-docs-layout-and-clean-architecture-folder
Implements: check-docs/docs-check-forbids-wiki-folder-in-software-repositories
Implements: check-docs/docs-check-blocks-broken-relative-markdown-links
Implements: check-docs/docs-check-requires-status-docstring-on-governed-behavior-modules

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
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from lockstep.checks_domain.routing_index import extract_docstring_status
from lockstep.contracts import outside_fences
from lockstep.plumbing.checks_config import DocsConfig
from lockstep.plumbing.layout_io import governed_roots, under_governed

_DIAGRAM_EXTS = frozenset({".c4", ".mmd", ".puml"})
_INLINE_CODE = re.compile(r"(`+)(?!`)(.*?)(?<!`)\1")
_MD_LINK = re.compile(r"!?\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
_REF_LINK = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*<?(\S+?)>?(?:[ \t]+.*)?$", re.MULTILINE)
_URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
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
    proc = subprocess.run(cmd, capture_output=True, text=True)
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


def check(root: Path, cfg: DocsConfig | None = None) -> Result:
    """Run all configured documentation-standards checks for `root` and return findings."""
    active = cfg or DocsConfig()
    findings = [
        *_check_required_and_architecture(root, active),
        *_check_software_wiki(root, active),
        *_check_markdown_links(root, active),
        *_check_governed_status(root, active),
    ]
    return Result(findings)
