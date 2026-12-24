"""Project declared source-local facts into Markdown; never execute source or repository code.

Status: Active (block); updates declared fact blocks (UTF-8) and runs fast worktree-stamped post-edit/shell refreshes.

Implements: project-facts/declared-record-arrays-project-as-rows
Implements: project-facts/declared-source-facts-have-one-authority
Implements: project-facts/installed-edit-and-merge-paths-maintain-facts
Implements: project-facts/invalid-input-is-not-a-pass
Implements: project-facts/projections-can-read-committed-facts-from-sibling-repositories
"""
from __future__ import annotations

import argparse, ast, hashlib, json, os, re, stat, sys, tempfile, time
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit

import yaml
from lockstep.plumbing.external_repo import read_external_source, resolve_repo, validate_ref, validate_rel_source, validate_repo_slug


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


def _validate_declaration(root: Path, row: object, seen: set[str]) -> None:
    allowed = {'id', 'source', 'target', 'fields', 'symbol', 'items', 'key', 'link', 'repo', 'ref'}
    if not isinstance(row, dict) or set(row) - allowed:
        raise ProjectionError('each projection holds only id, source, target, fields and optional symbol, items, key, link, repo or ref')
    ident = row.get('id')
    if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', ident) or ident in seen:
        raise ProjectionError(f'projection id is invalid or repeated: {ident!r}')
    seen.add(ident)
    _path(root, row.get('target'))
    if 'repo' in row:
        try:
            validate_repo_slug(row['repo'])
            validate_rel_source(row.get('source'))
            validate_ref(row.get('ref'))
        except ValueError as exc:
            raise ProjectionError(str(exc)) from exc
    else:
        if 'ref' in row:
            raise ProjectionError(f'projection {ident}: ref requires repo')
        _path(root, row.get('source'))
        if row['source'] == row['target']:
            raise ProjectionError(f'projection {ident}: source and target must differ')
    fields = row.get('fields')
    if not isinstance(fields, list) or not fields or any(not isinstance(f, str) or not f for f in fields) or len(set(fields)) != len(fields):
        raise ProjectionError(f'projection {ident}: fields must be distinct nonempty names')
    _validate_declaration_options(ident, row, fields)


def _validate_declaration_options(ident: str, row: dict, fields: list[str]) -> None:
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


def declarations(root: Path) -> list[dict]:
    """Read the optional projections list from the existing Lockstep configuration."""
    config = root/'lockstep.yaml'
    if not config.is_file():
        return []
    data = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ProjectionError('lockstep.yaml must hold a mapping')
    rows = data.get('projections', [])
    if not isinstance(rows, list):
        raise ProjectionError('projections must be a list')
    seen: set[str] = set()
    for row in rows:
        _validate_declaration(root, row, seen)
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


def _python_facts(path: Path, text: str, symbol: str | None) -> dict:
    node = _symbol(ast.parse(text, filename=str(path)), symbol)
    raw_doc = ast.get_docstring(node) if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else None
    description = _without_cog_markers(raw_doc or '')
    data: dict = {'description': description.split('\n\n', 1)[0], 'docstring': description} if description else {}
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        prefix = 'async ' if isinstance(node, ast.AsyncFunctionDef) else ''
        returns = f' -> {ast.unparse(node.returns)}' if node.returns else ''
        data['signature'] = f'{prefix}{node.name}({ast.unparse(node.args)}){returns}'
    elif isinstance(node, ast.ClassDef):
        data['signature'] = f'class {node.name}(' + ', '.join(ast.unparse(b) for b in [*node.bases, *node.keywords]) + ')'
    return data


def _structured_facts(path: Path, text: str, symbol: str | None) -> dict:
    if symbol is not None:
        raise ProjectionError(f'symbol applies only to Python: {path.name}')
    suffix = path.suffix.lower()
    if suffix == '.md':
        lines = text.splitlines()
        if not lines or lines[0] != '---':
            raise ProjectionError(f'Markdown source needs YAML front matter: {path.name}')
        try:
            end = lines.index('---', 1)
        except ValueError as exc:
            raise ProjectionError(f'unclosed YAML front matter: {path.name}') from exc
        data = yaml.safe_load('\n'.join(lines[1:end])) or {}
    elif suffix == '.json':
        data = json.loads(text)
    elif suffix in ('.yaml', '.yml'):
        data = yaml.safe_load(text) or {}
    else:
        raise ProjectionError(f'unsupported projection source: {path.name}')
    if not isinstance(data, dict):
        raise ProjectionError(f'projection source must hold a mapping: {path.name}')
    return data


def _select_items(path: Path, data: dict, items: str, fields: list[str], key: str) -> list[dict]:
    records = data.get(items)
    if not isinstance(records, list):
        raise ProjectionError(f'{path.name}: {items} must be an array')
    selected, ids = [], set()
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


def _facts(path: Path, fields: list[str], symbol: str | None, text: str | None = None, items: str | None = None,
           key: str = 'id') -> dict | list[dict]:
    text = path.read_text(encoding="utf-8") if text is None else text
    data = _python_facts(path, text, symbol) if path.suffix == '.py' else _structured_facts(path, text, symbol)
    if items is not None:
        return _select_items(path, data, items, fields, key)
    missing = [f for f in fields if f not in data or data[f] is None]
    if missing:
        raise ProjectionError(f'{path.name}: missing source field(s): {", ".join(missing)}')
    return {f: data[f] for f in fields}


def _json_default(value: object) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise ProjectionError(f'unsupported source field type: {type(value).__name__}')


def _cell(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True, default=_json_default)
    return escape(text, quote=False).replace('|', '&#124;').replace('\r\n', '\n').replace('\n', '<br>')


def _link_cell(root: Path, target: Path, value: object) -> str:
    """Render a repository path as a relative link from the target page; a planned file need not exist yet."""
    if not isinstance(value, str):
        raise ProjectionError(f'link value must be a repository path: {value!r}')
    if not value or value.startswith(("/", "\\")) or Path(value).is_absolute() or '..' in Path(value).parts:
        raise ProjectionError(f'link value must be repository-relative without traversal: {value!r}')
    rel = quote(os.path.relpath(root/value, target.parent).replace(os.sep, '/'), safe='/.-_~')
    return f'[{_cell(value).replace("[", "&#91;").replace("]", "&#93;")}]({rel})'


def _row_facts_and_header(root: Path, row: dict, target: Path, rendered: dict[Path, str], base: str | None,
                          skipped_external: list[str] | None) -> tuple[dict | list[dict], str] | None:
    """Resolve one projection row's facts and attribution header; return None if an external repo is absent."""
    if 'repo' in row:
        ext_root = resolve_repo(root, row['repo'])
        if ext_root is None:
            if skipped_external is not None:
                skipped_external.append(f"{row['id']} ({row['repo']}:{row['source']})")
            return None
        try:
            ext_text, used_ref = read_external_source(ext_root, row['source'], row.get('ref'))
        except ValueError as exc:
            raise ProjectionError(str(exc)) from exc
        facts = _facts(Path(row['source']), row['fields'], row.get('symbol'), ext_text, row.get('items'), row.get('key', 'id'))
        return facts, f'*Generated from `{row["repo"]}:{row["source"]}` ({used_ref}); edit the source, not this block.*'
    source = _path(root, row['source'])
    facts = _facts(source, row['fields'], row.get('symbol'), rendered.get(source), row.get('items'), row.get('key', 'id'))
    link = base.rstrip('/') + '/' + quote(row['source'], safe='/') if base else quote(os.path.relpath(source, target.parent).replace(os.sep, '/'), safe='/.')
    return facts, f'*Generated from [{row["source"]}]({link}); edit the source, not this block.*'


def render(root: Path, contents: dict[Path, str] | None = None, *, skipped_external: list[str] | None = None) -> dict[Path, str]:
    """Compose facts with already rendered contents, validating all inputs before writes."""
    rows = declarations(root)
    config = root/'lockstep.yaml'
    data = yaml.safe_load(config.read_text(encoding="utf-8")) if config.is_file() else {}
    base = (data or {}).get('source_base_url')
    if base is not None:
        if not isinstance(base, str):
            raise ProjectionError('source_base_url must be an HTTP(S) base URL')
        parsed = urlsplit(base)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ProjectionError('source_base_url must be an HTTP(S) base URL without credentials, query or fragment')
    sources = {_path(root, row['source']).resolve() for row in rows if 'repo' not in row}
    if any(_path(root, row['target']).resolve() in sources for row in rows):
        raise ProjectionError('a projection target cannot also be a projection source')
    rendered: dict[Path, str] = dict(contents or {})
    for row in rows:
        target = _path(root, row['target'])
        ident = row['id']
        start, end = f'<!-- lockstep facts: {ident} -->', f'<!-- /lockstep facts: {ident} -->'
        text = rendered.get(target, target.read_text(encoding="utf-8"))
        if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
            raise ProjectionError(f'{row["target"]}: projection {ident} needs exactly one ordered marker pair')
        middle = text[text.index(start)+len(start):text.index(end)]
        if '<!-- lockstep facts:' in middle or '<!-- /lockstep facts:' in middle:
            raise ProjectionError(f'{row["target"]}: nested projection markers')
        resolved = _row_facts_and_header(root, row, target, rendered, base, skipped_external)
        if resolved is None:
            continue
        facts, header = resolved
        block = [start, '', header, '', '| Field | Value |', '| --- | --- |']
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


def project_facts(root: Path, check: bool = False, rendered: dict[Path, str] | None = None, *,
                  skipped_external: list[str] | None = None) -> list[str]:
    """Bring declared fact blocks up to date or return stale paths without writing."""
    contents = render(root, skipped_external=skipped_external) if rendered is None else rendered
    changed = []
    for path, text in contents.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            changed.append(path.relative_to(root).as_posix())
            if not check:
                mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
                with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, prefix='.lockstep-', delete=False) as f:
                    f.write(text)
                    temporary = f.name
                os.chmod(temporary, mode)
                os.replace(temporary, path)
    return changed


def _root(start: Path) -> Path | None:
    return next((p for p in (start.resolve(), *start.resolve().parents) if (p/'lockstep.yaml').is_file()), None)


def _trace_path(root: Path) -> Path:
    folder = root/'.lockstep'
    trace = folder/f'projection-{datetime.now(timezone.utc):%Y-%m-%d}.jsonl'
    if not folder.resolve().is_relative_to(root) or not trace.resolve().is_relative_to(root):
        raise ProjectionError('projection trace path escapes repository')
    return trace


def _append_trace(root: Path, event: dict) -> None:
    trace = _trace_path(root)
    trace.parent.mkdir(exist_ok=True)
    with trace.open('a', encoding="utf-8") as f:
        f.write(json.dumps(event, default=_json_default)+'\n')


def _declared_inputs(root: Path) -> list[dict]:
    """Keep source identity on invalid-input traces, never copy source/tool payloads."""
    try:
        config = yaml.safe_load((root/'lockstep.yaml').read_text(encoding="utf-8"))
        rows = config.get('projections', []) if isinstance(config, dict) else []
        return [{'source': row['source'], 'fields': row.get('fields', []), **({'items': row['items']} if isinstance(row.get('items'), str) else {})}
                for row in rows if isinstance(row, dict) and isinstance(row.get('source'), str)
                and isinstance(row.get('fields', []), list)
                and all(isinstance(f, str) for f in row.get('fields', []))]
    except (OSError, ValueError, TypeError, yaml.YAMLError):
        return []


def _is_wiki_source_edit(root: Path, edited: set[Path], *, file_index: bool = False) -> bool:
    """True when an edited path can affect generated wiki/index/files (and is not itself generated output)."""
    for path in edited:
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if rel == "docs/INDEX.md" or rel.startswith(("generated/", "docs/generated/", ".lockstep/", ".code2check/", ".git/", ".venv/")):
            continue
        if file_index:
            return True
        if rel in ("lockstep.yaml", "docs/planning/open-questions.json") or rel.endswith((".py", ".md")) or rel.startswith(("openspec/", "tests/")):
            return True
    return False


def _refresh_wiki_and_index(root: Path) -> list[str]:
    """Refresh generated wiki, routing index, and file catalog when enabled in lockstep.yaml; return relative paths rewritten."""
    from lockstep.checks_domain.status_report import report
    from lockstep.checks_domain.project_wiki import MARKER, _file_index_enabled, _file_index_page, enabled, orphan_pages, wiki_contents
    from lockstep.plumbing.layout_io import check_docs_index_case_collision, generated_paths

    has_wiki, has_index = enabled(root), _file_index_enabled(root)
    if not has_wiki and not has_index:
        return []
    paths = generated_paths(root)
    pages = wiki_contents(root, report(root, use_results=False)) if has_wiki else {}
    if pages:
        check_docs_index_case_collision(root, paths.index_page, MARKER)
    staged = {**pages, **({root / paths.files_page: _file_index_page(root)} if has_index else {})}
    gone = orphan_pages(root, set(pages)) if has_wiki else []
    for path in staged:
        path.parent.mkdir(parents=True, exist_ok=True)
    changed = project_facts(root, check=False, rendered=staged)
    for old in gone:
        old.unlink()
        changed.append(old.relative_to(root).as_posix())
    return changed


def _refresh_targets(root: Path, rows: list[dict], edited: set[Path] | None) -> tuple[bool, bool, bool]:
    """Return (run_facts, run_wiki, run_docstrings) for a PostToolUse refresh call."""
    from lockstep.checks_domain.project_docstrings import _docstring_text_enabled
    from lockstep.checks_domain.project_wiki import _file_index_enabled, enabled

    has_wiki, has_index = enabled(root), _file_index_enabled(root)
    has_specs = (root / 'openspec' / 'specs').is_dir() or (root / 'openspec' / 'changes').is_dir()
    sync_docstrings = has_specs and _docstring_text_enabled(root)
    if edited is None:
        return bool(rows), (has_wiki or has_index), sync_docstrings
    lockstep_edited = (root / 'lockstep.yaml').resolve() in edited
    applicable = {(root/row[k]).resolve() for row in rows for k in ('source', 'target') if not (k == 'source' and 'repo' in row)}
    run_facts = bool(rows) and (bool(edited.intersection(applicable)) or lockstep_edited)
    agents = root / 'AGENTS.md'
    agents_sync = (agents.is_file() and '<!-- lockstep:specs:start -->' in agents.read_text(encoding='utf-8', errors='replace')
                   and any((p.relative_to(root).as_posix() == 'AGENTS.md' or p.relative_to(root).as_posix().startswith('openspec/')) for p in edited if p.is_relative_to(root)))
    run_docstrings = has_specs and (lockstep_edited or (sync_docstrings and _is_wiki_source_edit(root, edited, file_index=False)) or agents_sync)
    return run_facts, (has_wiki or has_index) and _is_wiki_source_edit(root, edited, file_index=has_index), run_docstrings


def _run_refresh(root: Path, call: dict, rows: list[dict], run_facts: bool, run_wiki: bool,
                 run_docstrings: bool = False, edited: set[Path] | None = None) -> list[str]:
    """Execute staged docstring, fact, and wiki refreshes, append one trace record, and return rewritten paths."""
    _trace_path(root)  # Validate the append path before any projection write.
    changed: list[str] = []
    inputs: list[dict] = []
    outputs: list[dict] = []
    skipped_ext: list[str] = []
    if run_docstrings:
        from lockstep.checks_domain.project_docstrings import _refresh_docstrings
        changed += _refresh_docstrings(root, edited)
    if run_facts:
        changed += project_facts(root, skipped_external=skipped_ext)
        inputs = [{'source': r['source'], 'fields': r['fields'],
                   'sha256': hashlib.sha256((root/r['source']).read_bytes()).hexdigest(),
                   'facts': _facts(root/r['source'], r['fields'], r.get('symbol'), items=r.get('items'), key=r.get('key', 'id')),
                   **({'items': r['items']} if 'items' in r else {})} for r in rows if 'repo' not in r]
        outputs = [{'target': r['target'], 'sha256': hashlib.sha256((root/r['target']).read_bytes()).hexdigest()} for r in rows]
    if run_wiki:
        changed += _refresh_wiki_and_index(root)
    seen = {o['target'] for o in outputs}
    outputs += [{'target': rel, 'sha256': hashlib.sha256((root / rel).read_bytes()).hexdigest()}
                for rel in dict.fromkeys(changed) if rel not in seen and (root / rel).is_file()]
    event = {'tool': call.get('tool_name'), 'inputs': inputs, 'outputs': outputs, 'rewrote': changed, 'exit_status': 0,
             **({'skipped_external': skipped_ext} if skipped_ext else {})}
    _append_trace(root, event)
    return changed


def _client_edited_paths(call: dict) -> tuple[set[Path] | None, bool]:
    """Return `(edited_paths, skip)` for a client PostToolUse payload; read-only Bash calls set `skip=True`."""
    from lockstep.plumbing.hook_io import is_readonly_shell, paths_from_call, shell_command
    paths = paths_from_call(call)
    if paths:
        cwd = Path(call.get('cwd') or os.getcwd())
        return {(Path(p) if Path(p).is_absolute() else cwd/p).resolve() for p in paths}, False
    cmd = shell_command(call)
    return None, bool(cmd and is_readonly_shell(cmd))


def _read_client_call(client: str | None) -> dict:
    """Read and normalize stdin hook JSON for `client`, or return `{}` for direct CLI runs."""
    if not client:
        return {}
    call = json.load(sys.stdin)
    if not isinstance(call, dict):
        raise ProjectionError('hook input must be a JSON object')
    if client == 'antigravity':
        from lockstep.plumbing.hook_clients import normalize_antigravity
        return normalize_antigravity(call)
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


def _refresh_stamp(root: Path, *, write: bool = False) -> bool:
    """When `write=False`, True if `root` matches its saved stamp; when `write=True`, save current stamp."""
    from lockstep.plumbing.git_io import worktree_stamp
    if not (stamped := worktree_stamp(root)):
        return False
    try:
        if write:
            stamped[0].write_text(stamped[1], encoding='utf-8')
            return True
        return stamped[0].is_file() and stamped[0].read_text(encoding='utf-8').strip() == stamped[1]
    except OSError:
        return False


def refresh_cli(argv: list[str]) -> int:
    """PostToolUse refresh of declared facts plus `docs/INDEX.md` and `docs/generated/files.md`; no enabled target is a fast no-op."""
    t0 = time.monotonic()
    parser = argparse.ArgumentParser(prog='lockstep refresh')
    parser.add_argument('--repo', type=Path)
    parser.add_argument('--client', choices=('claude', 'codex', 'antigravity'))
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    from lockstep.plumbing.hook_io import log_refresh
    call: dict = {}
    root = None
    try:
        call = _read_client_call(args.client)
        edited, skip = _client_edited_paths(call) if args.client else (None, False)
        edited_root = next((r for p in (edited or ()) if (r := _root(p.parent)) is not None), None)
        root = args.repo or edited_root or _root(Path(call.get('cwd') or os.getcwd()))
        if root is None:
            return _finish_refresh(args.client)
        root = root.resolve()
        rows = declarations(root)
        has_ext = any('repo' in r for r in rows)
        if args.client and edited is None and not skip and not has_ext and _refresh_stamp(root):
            skip = True
        run_facts, run_wiki, run_docs = (False, False, False) if skip else _refresh_targets(root, rows, edited)
        changed = _run_refresh(root, call, rows, run_facts, run_wiki, run_docs, edited) if (run_facts or run_wiki or run_docs) else None
        if args.client and not has_ext and (edited is None or run_wiki) and not skip:
            _refresh_stamp(root, write=True)
        log_refresh(root, args.client, call.get('tool_name'), changed, int((time.monotonic() - t0) * 1000))
        return _finish_refresh(args.client, changed)
    except (OSError, ValueError, TypeError, SyntaxError, yaml.YAMLError) as exc:
        message = getattr(exc, 'problem', None) or getattr(exc, 'msg', None) or str(exc)
        print(f'error: {message}', file=sys.stderr)
        print('RESULT refresh errors=1 exit=2', file=sys.stderr)
        log_refresh(root, args.client, call.get('tool_name'), None, int((time.monotonic() - t0) * 1000), error=message)
        if root is not None:
            try:
                _append_trace(root, {'tool': call.get('tool_name'), 'inputs': _declared_inputs(root), 'error': message, 'exit_status': 2})
            except (OSError, ValueError, TypeError):
                pass
        return 2
