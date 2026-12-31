"""Project declared source-local facts into Markdown; never execute source or repository code.

Status: Active (block); projects declared source-local fact blocks atomically with LF endings (UTF-8), orchestrated on post-edit by `lockstep.refresh_cli`.

Implements: project-facts/declared-record-arrays-project-as-rows
Implements: project-facts/declared-source-facts-have-one-authority
Implements: project-facts/installed-edit-and-merge-paths-maintain-facts
Implements: project-facts/invalid-input-is-not-a-pass
Implements: project-facts/projections-can-read-committed-facts-from-sibling-repositories
"""
from __future__ import annotations

import ast, json, os, re, stat, tempfile
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit

from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping
from lockstep.plumbing.external_repo import read_external_source, resolve_repo, validate_ref, validate_rel_source, validate_repo_slug
from lockstep.plumbing.markdown_io import parse_front_matter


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
    data = load_lockstep_yaml(root, error_cls=ProjectionError)
    if not data:
        return []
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
        try:
            data = parse_front_matter(text, strict=True, label=path.name) or {}
        except ValueError as exc:
            raise ProjectionError(str(exc)) from exc
    elif suffix == '.json':
        data = json.loads(text)
    elif suffix in ('.yaml', '.yml'):
        data = parse_yaml_mapping(text, path.name, error_cls=ProjectionError)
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
    data = load_lockstep_yaml(root, error_cls=ProjectionError) or {}
    base = data.get('source_base_url')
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
                with tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='\n', dir=path.parent, prefix='.lockstep-', delete=False) as f:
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
        config = load_lockstep_yaml(root, error_cls=ValueError) or {}
        rows = config.get('projections', [])
        return [{'source': row['source'], 'fields': row.get('fields', []), **({'items': row['items']} if isinstance(row.get('items'), str) else {})}
                for row in rows if isinstance(row, dict) and isinstance(row.get('source'), str)
                and isinstance(row.get('fields', []), list)
                and all(isinstance(f, str) for f in row.get('fields', []))]
    except (OSError, ValueError, TypeError):
        return []
