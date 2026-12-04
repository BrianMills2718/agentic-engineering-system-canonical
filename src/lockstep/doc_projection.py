"""Project declared source-local facts into Markdown; never execute source or repository code.

Implements: lockstep-checks/declared-source-facts-have-one-authority,
    lockstep-checks/invalid-input-is-not-a-pass,
    lockstep-checks/installed-edit-and-merge-paths-maintain-facts,
    lockstep-checks/declared-record-arrays-project-as-rows


Current assessment (agent-authored):
    Static source extraction, declared target fan-out, refresh traces and read-only
    comparison are implemented. AES declares this module as the source for its
    architecture and wiki assessment blocks. This narrative is an assessment,
    not a substitute for measured test or native-host evidence.

Gap G-NATIVE:
    Closed for the retained API-authenticated Claude path: one native Edit
    invoked the installed hook and refreshed both targets. Codex host execution
    and blanket default-session loading remain unobserved.

Plan P-NATIVE (addresses G-NATIVE):
    Completed for the retained Claude path: host transcript and trace identify
    one source Edit and both target writes; bypass refusal and recovery passed.

Gap G-CONCISE:
    The first adoption projects the full docstring; a compact wiki narrative and
    typed gap/plan relationship validation remain separate improvements.

Evidence:
    See evidence/runs/projection-worked-20261113.json for the earlier disposable
    CLI example. See evidence/runs/projection-self-adoption-20261113.json and
    evidence/runs/projection-native-20261113.jsonl for the bounded native run.

Native edit marker: observed-host-edit

Implements: lockstep-checks/invalid-input-is-not-a-pass, lockstep-checks/installed-edit-and-merge-paths-maintain-facts, lockstep-checks/declared-record-arrays-project-as-rows, lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start
"""
from __future__ import annotations

import argparse
import ast
from datetime import date, datetime, timezone
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from urllib.parse import quote, urlsplit

import yaml


class ProjectionError(ValueError):
    """A declared source or target cannot be projected; never silently skip it."""


def _path(root: Path, value: object) -> Path:
    if not isinstance(value, str) or not value or Path(value).is_absolute() or '..' in Path(value).parts:
        raise ProjectionError(f'projection path must be repository-relative without traversal: {value!r}')
    path = root/value
    if not path.resolve().is_relative_to(root.resolve()):
        raise ProjectionError(f'projection path escapes repository: {value}')
    if not path.is_file():
        raise ProjectionError(f'projection file does not exist: {value}')
    return path


def declarations(root: Path) -> list[dict]:
    """Read the optional projections list from the existing Lockstep configuration."""
    config = root/'lockstep.yaml'
    if not config.is_file():
        return []
    data = yaml.safe_load(config.read_text()) or {}
    if not isinstance(data, dict):
        raise ProjectionError('lockstep.yaml must hold a mapping')
    rows = data.get('projections', [])
    if not isinstance(rows, list):
        raise ProjectionError('projections must be a list')
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row)-{'id', 'source', 'target', 'fields', 'symbol', 'items', 'key', 'link'}:
            raise ProjectionError('each projection holds only id, source, target, fields and optional symbol, items, key or link')
        ident = row.get('id')
        if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', ident) or ident in seen:
            raise ProjectionError(f'projection id is invalid or repeated: {ident!r}')
        seen.add(ident)
        _path(root, row.get('source'))
        _path(root, row.get('target'))
        if row['source'] == row['target']:
            raise ProjectionError(f'projection {ident}: source and target must differ')
        fields = row.get('fields')
        if not isinstance(fields, list) or not fields or any(not isinstance(f, str) or not f for f in fields) or len(set(fields)) != len(fields):
            raise ProjectionError(f'projection {ident}: fields must be distinct nonempty names')
        items, key = row.get('items'), row.get('key', 'id')
        if 'key' in row and (not isinstance(key, str) or not key or 'items' not in row):
            raise ProjectionError(f'projection {ident}: key must be a nonempty field name and needs items')
        if 'items' in row and (not isinstance(items, str) or not items or key not in fields or row.get('symbol') is not None or Path(row['source']).suffix.lower() not in ('.json', '.yaml', '.yml')):
            raise ProjectionError(f'projection {ident}: items needs a JSON/YAML array field, its key among fields, and no symbol')
        if 'link' in row and ('items' not in row or row['link'] not in fields):
            raise ProjectionError(f'projection {ident}: link must name one of its fields and needs items')
        symbol = row.get('symbol')
        if symbol is not None and (not isinstance(symbol, str) or not symbol):
            raise ProjectionError(f'projection {ident}: symbol must be a nonempty name')
    return rows


def _symbol(tree: ast.AST, name: str | None) -> ast.AST:
    node = tree
    for part in name.split('.') if name else []:
        found = [n for n in getattr(node, 'body', [])
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == part]
        if len(found) != 1:
            raise ProjectionError(f'Python symbol is missing or ambiguous: {name}')
        node = found[0]
    return node


_COG_MARKERS = ('[[' + '[cog', '[[' + '[end]]' + ']')  # split so cog run over this source does not read them


def _without_cog_markers(text: str) -> str:
    """Drop cog's marker lines from a docstring: they are generation machinery, not prose, and a page
    that copies them reads to the plan check as a cog block of its own."""
    return '\n'.join(line for line in text.split('\n')
                     if not (line.strip().startswith(_COG_MARKERS) or line.strip() == ']]' + ']'))


def _facts(path: Path, fields: list[str], symbol: str | None, text: str | None = None, items: str | None = None,
           key: str = 'id') -> dict | list[dict]:
    text = path.read_text() if text is None else text
    if path.suffix == '.py':
        node = _symbol(ast.parse(text, filename=str(path)), symbol)
        description = ast.get_docstring(node) or ''  # type: ignore[arg-type]
        description = _without_cog_markers(description)
        data: dict = {'description': description.split('\n\n', 1)[0], 'docstring': description} if description else {}
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = 'async ' if isinstance(node, ast.AsyncFunctionDef) else ''
            returns = f' -> {ast.unparse(node.returns)}' if node.returns else ''
            data['signature'] = f'{prefix}{node.name}({ast.unparse(node.args)}){returns}'
        elif isinstance(node, ast.ClassDef):
            data['signature'] = f'class {node.name}(' + ', '.join(ast.unparse(b) for b in [*node.bases, *node.keywords]) + ')'
    else:
        if symbol is not None:
            raise ProjectionError(f'symbol applies only to Python: {path.name}')
        if path.suffix.lower() == '.md':
            lines = text.splitlines()
            if not lines or lines[0] != '---':
                raise ProjectionError(f'Markdown source needs YAML front matter: {path.name}')
            try:
                end = lines.index('---', 1)
            except ValueError as exc:
                raise ProjectionError(f'unclosed YAML front matter: {path.name}') from exc
            data = yaml.safe_load('\n'.join(lines[1:end])) or {}
        elif path.suffix.lower() == '.json':
            data = json.loads(text)
        elif path.suffix.lower() in ('.yaml', '.yml'):
            data = yaml.safe_load(text) or {}
        else:
            raise ProjectionError(f'unsupported projection source: {path.name}')
        if not isinstance(data, dict):
            raise ProjectionError(f'projection source must hold a mapping: {path.name}')
    if items is not None:
        records = data.get(items)
        if not isinstance(records, list):
            raise ProjectionError(f'{path.name}: {items} must be an array')
        selected = []
        ids = set()
        for record in records:
            if not isinstance(record, dict):
                raise ProjectionError(f'{path.name}: {items} records must be mappings')
            ident = record.get(key)
            if not isinstance(ident, str) or not ident.strip() or ident in ids:
                raise ProjectionError(f'{path.name}: {items} has invalid or duplicate {key}')
            ids.add(ident)
            if any(f not in record or record[f] is None or not isinstance(record[f], (str, int, float, bool, date)) for f in fields):
                raise ProjectionError(f'{path.name}: {items} records need non-null scalar selected fields')
            selected.append({f: record[f] for f in fields})
        return selected
    missing = [f for f in fields if f not in data or data[f] is None]
    if missing:
        raise ProjectionError(f'{path.name}: missing source field(s): {", ".join(missing)}')
    return {f: data[f] for f in fields}


def _json_default(value: object) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise ProjectionError(f'unsupported source field type: {type(value).__name__}')


def _cell(value: object) -> str:
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, default=_json_default)
    return escape(value, quote=False).replace('|', '&#124;').replace('\r\n', '\n').replace('\n', '<br>')


def _link_cell(root: Path, target: Path, value: object) -> str:
    """Render a repository path as a relative link from the target page; a planned file need not exist yet."""
    if not isinstance(value, str):
        raise ProjectionError(f'link value must be a repository path: {value!r}')
    if not value or Path(value).is_absolute() or '..' in Path(value).parts:
        raise ProjectionError(f'link value must be repository-relative without traversal: {value!r}')
    rel = quote(os.path.relpath(root/value, target.parent).replace(os.sep, '/'), safe='/.-_~')
    return f'[{_cell(value).replace("[", "&#91;").replace("]", "&#93;")}]({rel})'


def render(root: Path, contents: dict[Path, str] | None = None) -> dict[Path, str]:
    """Compose facts with already rendered contents, validating all inputs before writes."""
    rows = declarations(root)
    config = root/'lockstep.yaml'
    data = yaml.safe_load(config.read_text()) if config.is_file() else {}
    base = (data or {}).get('source_base_url')
    if base is not None:
        if not isinstance(base, str):
            raise ProjectionError('source_base_url must be an HTTP(S) base URL')
        parsed = urlsplit(base)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ProjectionError('source_base_url must be an HTTP(S) base URL without credentials, query or fragment')
    sources = {_path(root, row['source']).resolve() for row in rows}
    if any(_path(root, row['target']).resolve() in sources for row in rows):
        raise ProjectionError('a projection target cannot also be a projection source')
    rendered: dict[Path, str] = dict(contents or {})
    for row in rows:
        source, target = _path(root, row['source']), _path(root, row['target'])
        ident = row['id']
        start, end = f'<!-- lockstep facts: {ident} -->', f'<!-- /lockstep facts: {ident} -->'
        text = rendered.get(target, target.read_text())
        if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
            raise ProjectionError(f'{row["target"]}: projection {ident} needs exactly one ordered marker pair')
        # Markers are syntax, not prose interpretation. Nested generated blocks are invalid.
        middle = text[text.index(start)+len(start):text.index(end)]
        if '<!-- lockstep facts:' in middle or '<!-- /lockstep facts:' in middle:
            raise ProjectionError(f'{row["target"]}: nested projection markers')
        facts = _facts(source, row['fields'], row.get('symbol'), rendered.get(source), row.get('items'), row.get('key', 'id'))
        link = base.rstrip('/') + '/' + quote(row['source'], safe='/') if base else quote(os.path.relpath(source, target.parent).replace(os.sep, '/'), safe='/.')
        block = [start, '', f'Generated from [{row["source"]}]({link}); edit the source, not this block.', '',
                 '| Field | Value |', '| --- | --- |']
        if isinstance(facts, list):
            block[-2:] = ['| ' + ' | '.join(_cell(f) for f in row['fields']) + ' |',
                          '| ' + ' | '.join('---' for _ in row['fields']) + ' |']
            block += ['| ' + ' | '.join(_link_cell(root, target, record[f]) if f == row.get('link') else _cell(record[f])
                                        for f in row['fields']) + ' |' for record in facts]
        else:
            block += [f'| {_cell(f)} | {_cell(value)} |' for f, value in facts.items()]
        new = '\n'.join(block)+f'\n\n{end}'
        rendered[target] = text[:text.index(start)] + new + text[text.index(end)+len(end):]
    return rendered


def project_facts(root: Path, check: bool = False, rendered: dict[Path, str] | None = None) -> list[str]:
    """Bring declared fact blocks up to date or return stale paths without writing."""
    contents = render(root) if rendered is None else rendered
    changed = []
    for path, text in contents.items():
        if not path.exists() or path.read_text() != text:
            changed.append(path.relative_to(root).as_posix())
            if not check:
                mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
                with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix='.lockstep-', delete=False) as f:
                    f.write(text)
                    temporary = f.name
                os.chmod(temporary, mode)
                os.replace(temporary, path)
    return changed


def _root(start: Path) -> Path | None:
    start = start.resolve()
    return next((p for p in (start, *start.parents) if (p/'lockstep.yaml').is_file()), None)


def _trace_path(root: Path) -> Path:
    folder = root/'.lockstep'
    trace = folder/f'projection-{datetime.now(timezone.utc):%Y-%m-%d}.jsonl'
    if not folder.resolve().is_relative_to(root) or not trace.resolve().is_relative_to(root):
        raise ProjectionError('projection trace path escapes repository')
    return trace


def _append_trace(root: Path, event: dict) -> None:
    trace = _trace_path(root)
    trace.parent.mkdir(exist_ok=True)
    with trace.open('a') as f:
        f.write(json.dumps(event, default=_json_default)+'\n')


def _declared_inputs(root: Path) -> list[dict]:
    """Keep source identity on invalid-input traces, never copy source/tool payloads."""
    try:
        config = yaml.safe_load((root/'lockstep.yaml').read_text())
        rows = config.get('projections', []) if isinstance(config, dict) else []
        return [{'source': row['source'], 'fields': row.get('fields', []), **({'items': row['items']} if isinstance(row.get('items'), str) else {})}
                for row in rows if isinstance(row, dict) and isinstance(row.get('source'), str)
                and isinstance(row.get('fields', []), list)
                and all(isinstance(f, str) for f in row.get('fields', []))]
    except (OSError, ValueError, TypeError, yaml.YAMLError):
        return []


def _is_wiki_source_edit(root: Path, edited: set[Path], *, file_index: bool = False) -> bool:
    """True when an edited path can affect generated/wiki/ or generated/files.md (and is not itself generated output)."""
    for path in edited:
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if rel.startswith(("generated/", ".lockstep/", ".code2check/", ".git/", ".venv/")):
            continue
        if file_index:
            return True
        if rel == "lockstep.yaml" or rel.endswith((".py", ".md")) or rel.startswith(("openspec/", "tests/")):
            return True
    return False


def _refresh_wiki_and_index(root: Path) -> list[str]:
    """Refresh generated/wiki/*.md and generated/files.md when enabled in lockstep.yaml; return relative paths rewritten."""
    from lockstep.checks.status import report
    from lockstep.layout_wiki import FILES_PAGE, _file_index_enabled, _file_index_page, enabled, orphan_pages, wiki_contents

    has_wiki, has_index = enabled(root), _file_index_enabled(root)
    if not has_wiki and not has_index:
        return []
    staged: dict[Path, str] = {}
    gone: list[Path] = []
    if has_wiki:
        coverage = report(root, use_results=False)
        pages = wiki_contents(root, coverage)
        staged.update(pages)
        gone = orphan_pages(root, set(pages))
    if has_index:
        staged[root / FILES_PAGE] = _file_index_page(root)
    for path in staged:
        path.parent.mkdir(parents=True, exist_ok=True)
    changed = project_facts(root, check=False, rendered=staged)
    for old in gone:
        old.unlink()
        changed.append(old.relative_to(root).as_posix())
    return changed


def _refresh_targets(root: Path, rows: list[dict], edited: set[Path] | None) -> tuple[bool, bool]:
    """Return (run_facts, run_wiki) for a PostToolUse refresh call."""
    from lockstep.layout_wiki import _file_index_enabled, enabled

    has_wiki, has_index = enabled(root), _file_index_enabled(root)
    want_wiki = has_wiki or has_index
    if edited is None:
        return bool(rows), want_wiki
    applicable = {(root/row[k]).resolve() for row in rows for k in ('source', 'target')}
    run_facts = bool(rows) and (bool(edited.intersection(applicable)) or (root/'lockstep.yaml').resolve() in edited)
    run_wiki = want_wiki and _is_wiki_source_edit(root, edited, file_index=has_index)
    return run_facts, run_wiki


def _run_refresh(root: Path, call: dict, rows: list[dict], run_facts: bool, run_wiki: bool) -> list[str]:
    """Execute staged fact and wiki refreshes, append one trace record, and return rewritten paths."""
    _trace_path(root)  # Validate the append path before any projection write.
    changed: list[str] = []
    inputs: list[dict] = []
    outputs: list[dict] = []
    if run_facts:
        changed += project_facts(root)
        inputs = [{'source': row['source'], 'fields': row['fields'],
                   'sha256': hashlib.sha256((root/row['source']).read_bytes()).hexdigest(),
                   'facts': _facts(root/row['source'], row['fields'], row.get('symbol'), items=row.get('items'), key=row.get('key', 'id')),
                   **({'items': row['items']} if 'items' in row else {})} for row in rows]
        outputs = [{'target': row['target'], 'sha256': hashlib.sha256((root/row['target']).read_bytes()).hexdigest()} for row in rows]
    if run_wiki:
        wiki_changed = _refresh_wiki_and_index(root)
        changed += wiki_changed
        seen = {o['target'] for o in outputs}
        for rel in wiki_changed:
            if rel not in seen and (root / rel).is_file():
                outputs.append({'target': rel, 'sha256': hashlib.sha256((root / rel).read_bytes()).hexdigest()})
                seen.add(rel)
    event = {'tool': call.get('tool_name'), 'inputs': inputs, 'outputs': outputs, 'rewrote': changed, 'exit_status': 0}
    _append_trace(root, event)
    return changed


_READONLY_CMDS = frozenset({
    "cat", "ls", "head", "tail", "grep", "rg", "wc", "pwd", "which", "stat", "file",
    "tree", "echo", "printf", "true", "false", "cut", "sort", "uniq", "tr", "awk",
})
_READONLY_GIT = frozenset({
    "status", "log", "diff", "show", "rev-parse", "branch", "ls-files", "grep",
    "describe", "remote", "tag", "blame", "check-ignore",
})


_STDERR_REDIR = re.compile(r"(?:(?<=\s)|^)(?:2>/dev/null|2>&1|1>&2)(?=\s|[;&|]|$)")


def _split_shell_segments(command: str) -> list[list[str]] | None:
    """Split a shell command on unquoted `;`, `|`, `&&`, `||` into argv lists; return None on parse error."""
    import shlex
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lex.whitespace_split = True
    try:
        tokens = list(lex)
    except ValueError:
        return None
    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in {";", "|", "&&", "||"}:
            if cur:
                segments.append(cur)
                cur = []
        elif tok in {"&", ";;", ";&", ";;&", "|&"}:
            return None
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _is_readonly_words(words: list[str]) -> bool:
    """True when one shell pipeline segment's argv is unambiguously read-only."""
    while words and (words[0] in {"env", "command", "rtk"} or "=" in words[0]):
        words = words[1:]
    if not words:
        return True
    cmd, rest = words[0], words[1:]
    if cmd == "cd":
        return True
    if cmd in _READONLY_CMDS:
        return True
    if cmd == "sed":
        return not any(w == "-i" or w.startswith("-i") or w == "--in-place" for w in rest)
    if cmd == "find":
        return not any(w in {"-delete", "-exec", "-execdir", "-ok", "-okdir"} for w in rest)
    if cmd == "git":
        sub = next((w for w in rest if not w.startswith("-") and w not in {"-C"}), "")
        if "-C" in rest:
            idx = rest.index("-C")
            after = rest[idx + 2:] if idx + 2 <= len(rest) else []
            sub = next((w for w in after if not w.startswith("-")), "")
        return sub in _READONLY_GIT
    return False


def _is_readonly_shell(command: str) -> bool:
    """Conservative fast-path: True only when a Bash command has no writes/substitutions and every segment is read-only."""
    cleaned = _STDERR_REDIR.sub("", command)
    if any(tok in cleaned for tok in (">", "<<", "`", "$(", "\n")):
        return False
    segments = _split_shell_segments(cleaned)
    return bool(segments) and all(_is_readonly_words(seg) for seg in (segments or []))


def _client_edited_paths(call: dict) -> tuple[set[Path] | None, bool]:
    """Return `(edited_paths, skip)` for a client PostToolUse payload; read-only Bash calls set `skip=True`."""
    from lockstep.hook import paths_from_call, shell_command
    paths = paths_from_call(call)
    if paths:
        cwd = Path(call.get('cwd') or os.getcwd())
        return {(Path(p) if Path(p).is_absolute() else cwd/p).resolve() for p in paths}, False
    cmd = shell_command(call)
    return None, bool(cmd and _is_readonly_shell(cmd))


def _read_client_call(client: str | None) -> dict:
    """Read and normalize stdin hook JSON for `client`, or return `{}` for direct CLI runs."""
    if not client:
        return {}
    call = json.load(sys.stdin)
    if not isinstance(call, dict):
        raise ProjectionError('hook input must be a JSON object')
    if client == 'antigravity':
        from lockstep.hook import _normalize_antigravity
        return _normalize_antigravity(call)
    return call


def _finish_refresh(client: str | None, changed: list[str] | None = None) -> int:
    """Emit PostToolUse stdout for `client` (JSON `{}` for Antigravity; summary lines otherwise) and return 0."""
    if client == 'antigravity':
        print('{}')
    elif changed is not None:
        for rel in changed:
            print(f'rewrote {rel}')
        print(f'RESULT refresh rewrote={len(changed)} exit=0')
    return 0


def refresh_cli(argv: list[str]) -> int:
    """PostToolUse refresh of declared facts plus generated/wiki/ and generated/files.md; no enabled target is a fast no-op."""
    parser = argparse.ArgumentParser(prog='lockstep refresh')
    parser.add_argument('--repo', type=Path)
    parser.add_argument('--client', choices=('claude', 'codex', 'antigravity'))
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    call: dict = {}
    root = None
    try:
        call = _read_client_call(args.client)
        root = args.repo or _root(Path(call.get('cwd') or os.getcwd()))
        if root is None:
            return _finish_refresh(args.client)
        root = root.resolve()
        rows = declarations(root)
        edited, skip = _client_edited_paths(call) if args.client else (None, False)
        run_facts, run_wiki = (False, False) if skip else _refresh_targets(root, rows, edited)
        if not run_facts and not run_wiki:
            return _finish_refresh(args.client)
        return _finish_refresh(args.client, _run_refresh(root, call, rows, run_facts, run_wiki))
    except (OSError, ValueError, TypeError, SyntaxError, yaml.YAMLError) as exc:
        # YAML/SyntaxError formatting can include the source line; keep the actual
        # error message without embedding source or raw tool content in the log.
        message = getattr(exc, 'problem', None) or getattr(exc, 'msg', None) or str(exc)
        print(f'error: {message}', file=sys.stderr)
        print('RESULT refresh errors=1 exit=2', file=sys.stderr)
        if root is not None:
            try:
                _append_trace(root, {'tool': call.get('tool_name'), 'inputs': _declared_inputs(root),
                                     'error': message, 'exit_status': 2})
            except (OSError, ValueError, TypeError):
                # A missing/uncontained/unwritable trace location cannot become an escape.
                pass
        return 2
