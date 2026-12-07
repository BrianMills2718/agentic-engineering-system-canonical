"""Projection: write each requirement's text into the docstrings that implement it, and each plan's coverage into the plan.

Implements: lockstep-checks/requirement-text-is-written-into-the-implementing-docstring,
    lockstep-checks/status-flows-back-into-the-plan


Implements: lockstep-checks/status-flows-back-into-the-plan, lockstep-checks/a-fixed-planned-file-without-a-plan-copy-is-reported, lockstep-checks/a-layout-repository-generates-one-wiki-page-per-capability, lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages, lockstep-checks/a-generated-wiki-shows-test-results-at-this-checkout, lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers

Requirement text (generated):
    lockstep-checks/requirement-text-is-written-into-the-implementing-docstring: `lockstep check
        project` SHALL write the concise requirement statement of each requirement a docstring
        implements (handling single, consecutive, comma-continued, and multiple `Implements:` blocks
        in the same docstring), word for word from accepted specifications in `openspec/specs/`
        (`read_plan(root)`) only — never from unaccepted draft deltas in `openspec/changes/` — in
        one marked `Requirement text (generated):` block in every repository by default (including
        `layout:`, `generated_wiki: true`, and `file_index: true` repositories), unless
        `lockstep.yaml` explicitly sets `project: {docstring_text: false}` (in which case existing
        `Requirement text (generated):` blocks SHALL be stripped). Removal and line-budget counting
        of generated blocks SHALL stay strictly bounded to lines indented deeper than the
        `Requirement text (generated):` header, and a trailing blank line SHALL separate the block
        from any docstring content immediately following `Implements:` so authored sections
        (`Args:`, `Returns:`, notes) are never erased across repeated runs. `lockstep check project
        --check` SHALL fail when a block differs from the accepted spec, writing nothing,
        distinguishing stale `.py` requirement docstrings from other generated targets and naming
        both `lockstep check project` and the `project: {docstring_text: false}` opt-out when `.py`
        docstrings are stale. `PostToolUse` `lockstep refresh` SHALL also keep implementing `.py`
        docstrings current when `openspec/specs/`, `lockstep.yaml`, or implementing Python files are
        edited (ignoring unaccepted `openspec/changes/` drafts). It SHALL print one `rewrote <path>`
        line per file it rewrote, preserve unrelated Python source, and remain idempotent.
    lockstep-checks/status-flows-back-into-the-plan: `lockstep check project` SHALL write a
        generated status block into each plan that has a `Closes:` line, listing each ID with its
        implementers and tests, and `--check` SHALL fail when the block is stale. A block written by
        code2check SHALL be replaced, not left beside the new one.
    lockstep-checks/a-fixed-planned-file-without-a-plan-copy-is-reported: In a layout repository,
        `fixed:` planned Python files hold `Implements:` pointers rather than committed `[[[cog`
        plan copies, so `lockstep check project` SHALL NOT report `no-copy` for pointer-only files
        under `fixed:` globs.
    lockstep-checks/a-layout-repository-generates-one-wiki-page-per-capability: In a repository with
        `lockstep.yaml` whose `lockstep.yaml` says `generated_wiki: true` (with or without a
        `layout:` section), `lockstep check project` SHALL write `generated/wiki/index.md`, with one
        line per OpenSpec capability (its summary and a link to its page), a `## Pre-code contracts`
        section listing discovered pre-code contract files (architecture/UML diagrams such as
        `*.c4`/`*.puml`/`*.mmd`, `docs/GOAL.md`, `docs/architecture/GOAL.md`,
        `docs/architecture/arc42.md`, `docs/UI_MODEL.md`, `docs/REVIEW_BRIEF.md`, files under
        `docs/model/`, `schemas/`, `docs/schemas/`, `human-facing/`, semantic-spectrum/domain-model
        files under `docs/`, and non-normative `research/` synthesis pages excluding `research/raw/`
        and `README.md`, with one-line file-local summaries and relative links and zero duplicated
        prose), and `generated/wiki/<capability>.md` for each capability; when `file_index: true` is
        set, it SHALL also write `generated/files.md` from file-local metadata without requiring
        `layout:`. Each capability page SHALL be purely navigational: it SHALL link to `index.md`
        and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list
        a one-line summary (first sentence of the requirement text, without copying subsequent
        paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose
        docstrings implement it with their `file:line`, each scenario with the tests tagged with its
        ID, and the requirement's coverage state (unimplemented, untested, or implemented and
        tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the
        same in every checkout; `lockstep status` gives pass or fail. A page for a capability that
        no longer exists SHALL be removed.
    lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages: `lockstep check project
        --check` SHALL name each `generated/wiki/` page that differs from what would be written, and
        SHALL exit 1. It SHALL also report each generated page that is more than two links from the
        index or whose link has no summary beside it, and exit 1.
    lockstep-checks/a-generated-wiki-shows-test-results-at-this-checkout: In a layout repository
        whose `lockstep.yaml` says `generated_wiki: true` and whose git ignores
        `generated/wiki/results.md`, `lockstep check project` SHALL write that page with every
        requirement and scenario and the state `lockstep status` gives them (passing, failing,
        skipped, not run at this revision, untested, unimplemented), a line naming the commit the
        test results are from or why no results were used, and each plan or change whose `Closes:`
        IDs are not all passing with those IDs. `--check` SHALL NOT report the page and a run SHALL
        NOT remove it. When git does not ignore the path the page SHALL NOT be written. The
        committed index SHALL name the page on one line without linking to it.
    lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers: When a
        repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone
        pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside
        fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL
        write the sorted list of capabilities as `-
        [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `##
        Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers
        while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale
        AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or
        duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with
        `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no
        `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and
        `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!--
        lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.
"""

import ast
import json
from pathlib import Path
import re
import textwrap

from lockstep.doc_projection import ProjectionError, declarations, render, project_facts
from lockstep.checks.core_model import sync_agents_specs
from lockstep.checks.markers import source_dirs
from lockstep.checks.spec import read_plan
from lockstep.checks.status import CLOSES, LINKS_FILE, STATUS_PAGE, Report, links, markdown, plan_files, report

HEADER = "Requirement text (generated):"
START = "<!-- lockstep status: generated by `lockstep check project`; do not edit -->"
END = "<!-- /lockstep status -->"
# Only a block directly after the Closes paragraph is replaced; markers quoted in prose are left alone.
# A block written by code2check (the tool this replaces) is replaced too, not left beside the new one.
_BLOCK = re.compile(r"\A\n*<!-- (?:lockstep|code2check) status:[^\n]*-->\n.*?\n<!-- /(?:lockstep|code2check) status -->\n*", re.DOTALL)
_WIDTH = 100


def _docstring_spans(tree: ast.Module) -> list[tuple[int, int, int, int, str]]:
    """Return AST docstring line/byte-column spans and decoded values, last first."""
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                value = first.value
                assert value.end_lineno is not None and value.end_col_offset is not None
                spans.append((value.lineno - 1, value.end_lineno - 1,
                              value.col_offset, value.end_col_offset, str(value.value)))
    return sorted(spans, reverse=True)


def _docstring_text_enabled(root: Path | None) -> bool:
    """True unless `lockstep.yaml` explicitly sets `project: {docstring_text: false}`."""
    if root is None or not (root / "lockstep.yaml").is_file():
        return True
    from lockstep.layout_plan import _data
    section = _data(root).get("project")
    if section is None:
        return True
    if not isinstance(section, dict):
        raise ValueError(f"lockstep.yaml: project must be a mapping, not {type(section).__name__}")
    val = section.get("docstring_text", True)
    if not isinstance(val, bool):
        raise ValueError(f"lockstep.yaml: project.docstring_text must be true or false, not {val!r}")
    return val


def _collect_implements(lines: list[str], start: int, end: int) -> tuple[list[str], int, str]:
    """Return `(ordered_unique_ids, insert_after_index, indent)` across all `Implements:` lines in `[start, end)`."""
    ids: list[str] = []
    last_stop = -1
    last_indent = ""
    i = start
    while i < end:
        if lines[i].lstrip().startswith("Implements:"):
            indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
            parts = [lines[i].split("Implements:", 1)[1]]
            j = i + 1
            while j < end:
                stripped = lines[j].strip()
                if not stripped or stripped.startswith("Implements:") or stripped == HEADER:
                    break
                cur_indent = lines[j][: len(lines[j]) - len(lines[j].lstrip())]
                if len(cur_indent) > len(indent) or parts[-1].rstrip().endswith(","):
                    parts.append(stripped)
                    j += 1
                else:
                    break
            for ident in (p.strip() for p in " ".join(parts).split(",") if p.strip()):
                if ident not in ids:
                    ids.append(ident)
            last_stop, last_indent = j, indent
            i = j
        else:
            i += 1
    return ids, last_stop, last_indent


def _strip_generated_blocks(lines: list[str], start: int, end: int, stop: int) -> tuple[int, int]:
    """Remove any `Requirement text (generated):` blocks in `[start, end)` bounded strictly by deeper indent."""
    k = start
    while k < end:
        if lines[k].strip() == HEADER:
            header_indent = len(lines[k]) - len(lines[k].lstrip())
            last = k + 1
            while last < end and lines[last].strip() and (len(lines[last]) - len(lines[last].lstrip()) > header_indent):
                last += 1
            del_start = k
            while del_start > start and not lines[del_start - 1].strip():
                del_start -= 1
            removed = last - del_start
            del lines[del_start:last]
            end -= removed
            stop = stop - removed if stop >= last else (del_start if stop > del_start else stop)
            k = del_start
        else:
            k += 1
    return end, stop


def _escape_doc_text(entry: str, raw: bool, quote: str) -> str:
    """Escape backslashes (when non-raw) and any run of 3+ matching quotes so docstring syntax stays valid."""
    safe = entry if raw else entry.replace("\\", "\\\\")
    if quote in safe:
        escaped = "\\" + quote[0]
        safe = re.sub(re.escape(quote[0]) + "{3,}", lambda m: escaped * len(m.group(0)), safe)
    return safe


def _project_docstring(lines: list[str], start: int, end: int, text: dict[str, str], raw: bool = False,
                       *, write_text: bool = True, quote: str = '"""') -> bool:
    """Rewrite (or strip, when write_text is False) the generated block after `Implements:` in one docstring; return whether anything changed."""
    ids, stop, indent = _collect_implements(lines, start, end)
    if not ids:
        return False
    old_end = end
    end, stop = _strip_generated_blocks(lines, start, end, stop)
    known = [i for i in ids if i in text] if write_text else []
    if not known:
        return end != old_end
    block = ["", indent + HEADER]
    for ident in known:
        safe = _escape_doc_text(f"{ident}: {text[ident]}", raw, quote)
        block += textwrap.wrap(
            safe,
            width=_WIDTH,
            initial_indent=indent + "    ",
            subsequent_indent=indent + "        ",
            break_long_words=False,
            break_on_hyphens=False,
        )
    if stop < end and lines[stop].strip():
        block.append("")
    lines[stop:stop] = block
    return True


def _source_text(path: Path, text: dict[str, str], root: Path | None = None,
                 *, write_text: bool | None = None) -> str:
    """Return the file's content with every generated docstring block rewritten (or stripped when opted out)."""
    original = path.read_text(encoding="utf-8")
    enabled = _docstring_text_enabled(root) if write_text is None else write_text
    lines = original.split("\n")
    for start, end, column, end_column, value in _docstring_spans(ast.parse(original, filename=str(path))):
        token = lines[start].encode("utf-8")[column:].decode("utf-8")
        prefix_flags = token[: len(token) - len(token.lstrip("rRbBuUfF"))]
        raw = "r" in prefix_flags.lower()
        quote = "'''" if token[len(prefix_flags):].startswith("'''") else '"""'
        orig_span = lines[start:end + 1]
        if value.split("\n", 1)[0].lstrip().startswith("Implements:") and (enabled or HEADER in value):
            raw, quote = False, '"""'  # rewritten below as a plain `"""` literal, its backslashes doubled
            # Decode through the AST, then move opening-line content onto physical
            # lines the existing renderer handles. Preserve code/comments outside
            # the literal and preserve raw-string/backslash values without executing it.
            prefix = lines[start].encode("utf-8")[:column].decode("utf-8")
            suffix = lines[end].encode("utf-8")[end_column:].decode("utf-8")
            indent = " " * column
            body = _escape_doc_text(value, False, '"""').split("\n")
            if len(body) > 1 and not body[-1].strip():
                body.pop()
            replacement = [prefix + '"""', indent + body[0], *body[1:], indent + '"""' + suffix]
            lines[start:end + 1] = replacement
            end = start + len(replacement) - 1
        elif start < end and ((enabled and "Implements:" in value) or HEADER in value):
            before_close = lines[end].encode("utf-8")[:end_column].decode("utf-8")
            if before_close.endswith(quote) and before_close[:-len(quote)].strip():
                suffix = lines[end].encode("utf-8")[end_column:].decode("utf-8")
                lines[end:end + 1] = [before_close[:-len(quote)], " " * column + quote + suffix]
                end += 1
        if not _project_docstring(lines, start, end, text, raw, write_text=enabled, quote=quote):
            lines[start:end + 1] = orig_span
    result = "\n".join(lines)
    if result != original:
        ast.parse(result, filename=str(path))
    return result


def _sync_docstrings(root: Path, only: list[Path] | None = None) -> list[str]:
    """Sync `Requirement text (generated):` docstring blocks from accepted `openspec/specs/` only; return relative paths rewritten."""
    text = read_plan(root).text
    write_text = _docstring_text_enabled(root)
    dirs = [d.resolve() for d in source_dirs(root)]
    targets = ([p.resolve() for p in only if p.suffix == ".py" and p.is_file() and any(p.resolve().is_relative_to(d) for d in dirs)]
               if only is not None else sorted(p for d in source_dirs(root) for p in d.rglob("*.py")))
    rewritten: list[str] = []
    for path in targets:
        try:
            updated = _source_text(path, text, root, write_text=write_text)
        except (SyntaxError, OSError):
            continue
        if updated != path.read_text(encoding="utf-8"):
            path.write_text(updated, encoding="utf-8")
            rewritten.append(path.resolve().relative_to(root.resolve()).as_posix())
    return rewritten


def _refresh_agents_specs(root: Path, edited: set[Path] | None) -> list[str]:
    """Refresh `AGENTS.md` `lockstep:specs` block when accepted specs or `AGENTS.md` changed."""
    if edited is not None:
        relevant = False
        for path in edited:
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                continue
            if rel in ("AGENTS.md", "lockstep.yaml") or rel.startswith("openspec/specs/"):
                relevant = True
                break
        if not relevant:
            return []
    updated = sync_agents_specs(root)
    if updated is None:
        return []
    return project_facts(root, check=False, rendered={root / "AGENTS.md": updated})


def _refresh_docstrings(root: Path, edited: set[Path] | None) -> list[str]:
    """Refresh `Requirement text (generated):` docstring blocks and `AGENTS.md` spec index affected by `edited`."""
    if not (root / "openspec" / "specs").is_dir():
        return []
    agents_rewritten = _refresh_agents_specs(root, edited)
    if edited is None:
        return _sync_docstrings(root) + agents_rewritten
    py_only: list[Path] = []
    for path in edited:
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if rel.startswith("openspec/specs/") or rel == "lockstep.yaml":
            return _sync_docstrings(root) + agents_rewritten
        if rel.endswith(".py") and not rel.startswith(("tests/", ".venv/")):
            py_only.append(path)
    return (_sync_docstrings(root, only=py_only) if py_only else []) + agents_rewritten


def stale_copy(root: Path, path: Path) -> bool:
    """Say whether a source file's generated requirement text differs from what `project` would write.

    Args:
        root: Repository root.
        path: The file, absolute.

    Returns:
        True for an existing Python file under a source folder whose generated block is stale or missing.
    """
    root, path = root.resolve(), path.resolve()
    if path.suffix != ".py" or not path.is_file():
        return False
    if not any(path.is_relative_to(d.resolve()) for d in source_dirs(root)):
        return False
    text = read_plan(root).text
    try:
        return _source_text(path, text, root) != path.read_text(encoding="utf-8")
    except SyntaxError:
        return False


def _coverage(ident: str, status: Report) -> str:
    """Return one plan block line: the ID's implementers and tests, from the status report."""
    if ident in status.requirements:
        impl = status.requirements[ident].links
        tests = [t for s in status.scenarios.values() if s.requirement == ident for t in s.links]
        parts = ["implemented by " + ", ".join(f"`{x}`" for x in impl) if impl else "not implemented"]
    elif ident in status.scenarios:
        tests, parts = status.scenarios[ident].links, []
    else:
        return f"- `{ident}`: unknown ID"
    tests = list(dict.fromkeys(tests))
    parts.append("tests " + ", ".join(f"`{t}`" for t in tests) if tests else "no tests")
    return f"- `{ident}`: " + "; ".join(parts)


def _plan_text(path: Path, ids: list[str], status: Report) -> str:
    """Return the plan's content with its status block rewritten after the `Closes:` paragraph."""
    original = path.read_text()
    m = CLOSES.search(original)
    assert m is not None  # plan_files listed only files with a Closes: line
    head, tail = original[: m.end()], _BLOCK.sub("", original[m.end() :], count=1).lstrip("\n")
    block = "\n".join([START, "", *(_coverage(i, status) for i in ids), "", END])
    return f"{head}\n\n{block}\n\n{tail}" if tail else f"{head}\n\n{block}\n"


def _ignored(root: Path, rel: Path) -> bool:
    """Whether git ignores rel in root: an ignored status page is build output, so --check does not report it."""
    import subprocess

    try:
        done = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", str(rel)], capture_output=True)
    except OSError:
        return False
    return done.returncode == 0


def missing_copies(root: Path) -> list[str]:
    """Layout repos keep pointer-only `Implements:` docstrings and do not require cog plan copies."""
    return []


def project(root: Path, check: bool = False, *, skipped_external: list[str] | None = None) -> list[str]:
    """Bring every generated block up to date, or with check, only list the files that are stale.

    A rewritten docstring moves the lines below it, so when a source file was rewritten the status page and the
    link file are rendered once more from the new lines.

    Args:
        root: Repository root.
        check: Report stale files without writing them.

    Returns:
        Paths relative to root of the files rewritten (or stale), source files first, then plans, then `docs/status.md` and `docs/links.json`.
    """
    changed = _project_once(root, check, skipped_external=skipped_external)
    if not check and any(p.endswith(".py") for p in changed):
        changed += [p for p in _project_once(root, check) if p not in changed]
    return changed


def _project_facts_only(root: Path, check: bool, updated_agents: str | None, skipped_external: list[str] | None) -> list[str]:
    """Project declared facts when no plan, layout or wiki applies, including a synced `AGENTS.md` index."""
    if updated_agents is None:
        return project_facts(root, check=check, skipped_external=skipped_external)
    rendered = render(root, {root / "AGENTS.md": updated_agents}, skipped_external=skipped_external)
    return project_facts(root, check=check, rendered=rendered)


def _project_once(root: Path, check: bool = False, *, skipped_external: list[str] | None = None) -> list[str]:
    """Bring every generated block up to date, or with check, only list the files that are stale.

    Args:
        root: Repository root.
        check: Report stale files without writing them.

    Returns:
        Paths relative to root of the files rewritten (or stale), source files first, then plans, then `docs/status.md` and `docs/links.json`.
    """
    from lockstep.layout_plan import has_layout
    from lockstep.layout_wiki import _file_index_enabled, enabled as wiki_enabled

    text = read_plan(root).text
    updated_agents = sync_agents_specs(root)
    if not text and not has_layout(root) and not wiki_enabled(root) and not _file_index_enabled(root):
        return _project_facts_only(root, check, updated_agents, skipped_external)
    page = root / STATUS_PAGE
    if any((root / row['target']).resolve() == page.resolve() for row in declarations(root)):
        raise ProjectionError(f'{STATUS_PAGE} is a full-file coverage projection; choose another fact target')
    # Stage every renderer's output before writing so shared plan targets compose,
    # source docstring facts see the new requirement copy, and errors leave no partial output.
    contents: dict[Path, str] = {}
    if updated_agents is not None:
        contents[root / "AGENTS.md"] = updated_agents
    write_text = _docstring_text_enabled(root)
    for path in sorted(p for d in source_dirs(root) for p in d.rglob("*.py")):
        contents[path] = _source_text(path, text, root, write_text=write_text)
    status = report(root)
    for rel, ids in plan_files(root):
        path = root / rel
        contents[path] = _plan_text(path, ids, status)
    coverage = report(root, use_results=False)
    if page.parent.is_dir() and not (check and _ignored(root, STATUS_PAGE)):
        contents[page] = markdown(coverage)
    if page.parent.is_dir() and not (check and _ignored(root, LINKS_FILE)):
        contents[root / LINKS_FILE] = json.dumps(links(coverage, root), indent=1) + "\n"
    gone = _wiki(root, coverage, contents, check)
    _results_page(root, status, contents, check)
    facts = project_facts(root, check=check, rendered=render(root, contents, skipped_external=skipped_external))
    if not check:  # remove old pages only once every output rendered and was written
        for rel in gone:
            (root / rel).unlink()
    return facts + gone


def _wiki(root: Path, coverage: Report, contents: dict[Path, str], check: bool) -> list[str]:
    """Add the generated wiki pages to `contents`; return the old pages it no longer writes (the caller removes them).

    Implements: lockstep-checks/a-layout-repository-generates-one-wiki-page-per-capability

    Requirement text (generated):
        lockstep-checks/a-layout-repository-generates-one-wiki-page-per-capability: In a repository
            with `lockstep.yaml` whose `lockstep.yaml` says `generated_wiki: true` (with or without
            a `layout:` section), `lockstep check project` SHALL write `generated/wiki/index.md`,
            with one line per OpenSpec capability (its summary and a link to its page), a `##
            Pre-code contracts` section listing discovered pre-code contract files (architecture/UML
            diagrams such as `*.c4`/`*.puml`/`*.mmd`, `docs/GOAL.md`, `docs/architecture/GOAL.md`,
            `docs/architecture/arc42.md`, `docs/UI_MODEL.md`, `docs/REVIEW_BRIEF.md`, files under
            `docs/model/`, `schemas/`, `docs/schemas/`, `human-facing/`,
            semantic-spectrum/domain-model files under `docs/`, and non-normative `research/`
            synthesis pages excluding `research/raw/` and `README.md`, with one-line file-local
            summaries and relative links and zero duplicated prose), and
            `generated/wiki/<capability>.md` for each capability; when `file_index: true` is set, it
            SHALL also write `generated/files.md` from file-local metadata without requiring
            `layout:`. Each capability page SHALL be purely navigational: it SHALL link to
            `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each
            requirement SHALL list a one-line summary (first sentence of the requirement text,
            without copying subsequent paragraphs or full normative prose) linking to the spec, the
            deduplicated symbols whose docstrings implement it with their `file:line`, each scenario
            with the tests tagged with its ID, and the requirement's coverage state (unimplemented,
            untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or
            fail result, so they are the same in every checkout; `lockstep status` gives pass or
            fail. A page for a capability that no longer exists SHALL be removed.

    Args:
        root: Repository root.
        coverage: The coverage-only report the pages are rendered from.
        contents: The staged outputs, extended in place.
        check: Report without writing or removing.

    Returns:
        Paths relative to root of the pages for capabilities that are gone (removed by `project` unless check).
    """
    from lockstep.layout_wiki import FILES_PAGE, _file_index_enabled, _file_index_page, orphan_pages, wiki_contents

    pages = wiki_contents(root, coverage)
    contents.update(pages)
    if pages and not check:
        next(iter(pages)).parent.mkdir(parents=True, exist_ok=True)
    if _file_index_enabled(root):
        if not check:
            (root / FILES_PAGE).parent.mkdir(parents=True, exist_ok=True)
        contents[root / FILES_PAGE] = _file_index_page(root)
    gone = orphan_pages(root, set(pages))
    return [p.relative_to(root).as_posix() for p in gone]


def _results_page(root: Path, status: Report, contents: dict[Path, str], check: bool) -> None:
    """Stage `generated/wiki/results.md` when the wiki is on and git ignores the page; never under --check.

    Implements: lockstep-checks/a-generated-wiki-shows-test-results-at-this-checkout

    Requirement text (generated):
        lockstep-checks/a-generated-wiki-shows-test-results-at-this-checkout: In a layout repository
            whose `lockstep.yaml` says `generated_wiki: true` and whose git ignores
            `generated/wiki/results.md`, `lockstep check project` SHALL write that page with every
            requirement and scenario and the state `lockstep status` gives them (passing, failing,
            skipped, not run at this revision, untested, unimplemented), a line naming the commit
            the test results are from or why no results were used, and each plan or change whose
            `Closes:` IDs are not all passing with those IDs. `--check` SHALL NOT report the page
            and a run SHALL NOT remove it. When git does not ignore the path the page SHALL NOT be
            written. The committed index SHALL name the page on one line without linking to it.

    Args:
        root: Repository root.
        status: The status report read with test results.
        contents: The staged outputs, extended in place.
        check: Report only; the page is build output, so nothing is staged.
    """
    from lockstep.layout_wiki import RESULTS_PAGE, enabled, results_page

    if not check and enabled(root) and _ignored(root, RESULTS_PAGE):
        (root / RESULTS_PAGE).parent.mkdir(parents=True, exist_ok=True)
        contents[root / RESULTS_PAGE] = results_page(status)


def wiki_problems(root: Path) -> list[str]:
    """List the ways the generated wiki breaks the two-link and summary rule.

    Implements: lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages

    Requirement text (generated):
        lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages: `lockstep check
            project --check` SHALL name each `generated/wiki/` page that differs from what would be
            written, and SHALL exit 1. It SHALL also report each generated page that is more than
            two links from the index or whose link has no summary beside it, and exit 1.

    Args:
        root: Repository root.

    Returns:
        Plain-words problems; empty when the repository has no generated wiki or it is sound.
    """
    from lockstep.layout_wiki import wiki_problems as problems

    return problems(root, report(root, use_results=False))
