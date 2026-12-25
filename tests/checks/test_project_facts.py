"""Source-owned facts reach wiki blocks; stale copies fail without executing source."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from lockstep.checks_domain import project_docstrings as project
from lockstep.checks_cli import run


def _repo(root: Path, source='docs/plan.md', fields=None, symbol=None):
    row = {'id': 'example', 'source': source, 'target': 'wiki/index.md',
           'fields': fields or ['description', 'status']}
    if symbol:
        row['symbol'] = symbol
    (root/'wiki').mkdir(parents=True)
    (root/'docs').mkdir(exist_ok=True)
    (root/'wiki/index.md').write_text('# Wiki\n\n<!-- lockstep facts: example -->\nold\n<!-- /lockstep facts: example -->\n\nKeep this narrative.\n')
    (root/'lockstep.yaml').write_text(yaml.safe_dump({'projections': [row]}))
    (root/'docs/plan.md').write_text('---\ndescription: Own description\nstatus: active\n---\n# Plan\n')
    return root


@pytest.mark.req('project-facts/markdown-facts-regenerate-and-stale-check-is-read-only', existing=True)
def test_markdown_facts_regenerate_and_stale_check_is_read_only(tmp_path):
    root = _repo(tmp_path)
    before = (root/'wiki/index.md').read_bytes()
    assert 'wiki/index.md' in project.project(root, check=True)
    assert (root/'wiki/index.md').read_bytes() == before
    assert 'wiki/index.md' in project.project(root)
    text = (root/'wiki/index.md').read_text()
    assert 'Own description' in text and '| status | active |' in text
    assert 'Keep this narrative.' in text
    assert project.project(root, check=True) == []
    (root/'docs/plan.md').write_text('---\ndescription: Edited description\nstatus: done\n---\n# Plan\n')
    assert run(['project', '--repo', str(root), '--check']) == 1
    project.project(root)
    assert '| status | done |' in (root/'wiki/index.md').read_text()


@pytest.mark.req('project-facts/python-description-and-interface-are-static', existing=True)
def test_python_description_and_interface_are_static(tmp_path):
    root = _repo(tmp_path, source='api.py', fields=['description', 'signature'], symbol='greet')
    p = root/'api.py'
    p.write_text('raise RuntimeError("must not execute")\ndef greet(name: str) -> str:\n    """Say hello."""\n    return name\n')
    project.project(root)
    text = (root/'wiki/index.md').read_text()
    assert 'Say hello.' in text and 'greet(name: str) -&gt; str' in text
    p.write_text(p.read_text().replace('name: str', 'name: str, loud: bool = False').replace('Say hello.', 'Say hello loudly.'))
    assert 'wiki/index.md' in project.project(root, check=True)
    project.project(root)
    assert 'loud: bool=False' in (root/'wiki/index.md').read_text()
    assert 'Say hello loudly.' in (root/'wiki/index.md').read_text()


@pytest.mark.req('project-facts/markdown-facts-regenerate-and-stale-check-is-read-only', existing=True)
def test_plan_target_composes_facts_and_coverage(tmp_path):
    root = _repo(tmp_path)
    spec = root/'openspec/specs/demo/spec.md'
    spec.parent.mkdir(parents=True)
    spec.write_text('### Requirement: Works\nIt SHALL work.\n')
    target = root/'wiki/index.md'
    plan = root/'docs/plans/test.md'
    plan.parent.mkdir()
    plan.write_text('# Plan\n\nCloses: demo/works\n\n'+target.read_text())
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0]['target'] = 'docs/plans/test.md'
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    project.project(root)
    assert project.START in plan.read_text()
    assert '| status | active |' in plan.read_text()
    assert project.project(root, check=True) == []
    assert project.project(root) == []


@pytest.mark.req('project-facts/python-description-and-interface-are-static', existing=True)
def test_python_docstring_fact_sees_generated_requirement_copy(tmp_path):
    root = _repo(tmp_path, source='src/api.py', fields=['docstring'])
    (root/'src').mkdir()
    source = root/'src/api.py'
    source.write_text('"""API description.\n\nImplements: demo/works\n"""\n')
    spec = root/'openspec/specs/demo/spec.md'
    spec.parent.mkdir(parents=True)
    spec.write_text('### Requirement: Works\nIt SHALL work.\n')
    project.project(root)
    assert 'It SHALL work.' in (root/'wiki/index.md').read_text()
    assert project.project(root, check=True) == []


@pytest.mark.req('project-facts/python-description-and-interface-are-static', existing=True)
def test_docstring_fact_drops_cog_marker_lines(tmp_path):
    root = _repo(tmp_path, source='src/api.py', fields=['docstring'])
    (root/'src').mkdir()
    opener, close, end = '[[' + '[cog', ']]' + ']', '[[' + '[end]]' + ']'
    (root/'src/api.py').write_text(f'"""API description.\n\n{opener} import x; x.y(){close}\nPlan text.\n{close}\n{end}\n"""\n')
    project.project(root)
    page = (root/'wiki/index.md').read_text()
    assert 'Plan text.' in page
    assert opener not in page and end not in page


@pytest.mark.req('project-facts/python-description-and-interface-are-static', existing=True)
def test_class_signature_preserves_creation_keywords(tmp_path):
    root = _repo(tmp_path, source='api.py', fields=['signature'], symbol='A')
    source = root/'api.py'
    source.write_text('class A(Base, metaclass=FirstMeta, category="public"):\n    pass\n')
    project.project(root)
    assert 'metaclass=FirstMeta' in (root/'wiki/index.md').read_text()
    assert "category='public'" in (root/'wiki/index.md').read_text()
    source.write_text(source.read_text().replace('FirstMeta', 'SecondMeta'))
    assert project.project(root, check=True) == ['wiki/index.md']


@pytest.mark.skip_ok("Windows requires symlink privilege for symlink tests")
@pytest.mark.req('project-facts/invalid-projection-input-fails-before-writing', existing=True)
def test_full_file_coverage_target_collision_refuses_before_any_write(tmp_path):
    root = _repo(tmp_path)
    spec = root/'openspec/specs/demo/spec.md'
    spec.parent.mkdir(parents=True)
    spec.write_text('### Requirement: Works\nIt SHALL work.\n')
    status = root/'docs/status.md'
    status.write_bytes((root/'wiki/index.md').read_bytes())
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0]['target'] = 'docs/status.md'
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    before = status.read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert status.read_bytes() == before


@pytest.mark.req('project-facts/evidence-fields-are-read-from-native-records', existing=True)
@pytest.mark.parametrize('name', ['evidence.json', 'evidence.yaml'])
def test_evidence_fields_are_read_from_native_records(tmp_path, name):
    root = _repo(tmp_path, source=name, fields=['result'])
    p = root/name
    p.write_text(json.dumps({'result': 'failed'}))
    project.project(root)
    assert '| result | failed |' in (root/'wiki/index.md').read_text()
    p.write_text(json.dumps({'result': 'passed'}))
    assert 'wiki/index.md' in project.project(root, check=True)


@pytest.mark.req('project-facts/evidence-fields-are-read-from-native-records', existing=True)
def test_yaml_date_scalar_is_stable(tmp_path):
    root = _repo(tmp_path, source='record.yaml', fields=['date'])
    (root/'record.yaml').write_text('date: 2026-11-12\n')
    project.project(root)
    assert '2026-11-12' in (root/'wiki/index.md').read_text()
    assert project.project(root, check=True) == []


@pytest.mark.req('project-facts/markdown-facts-regenerate-and-stale-check-is-read-only', existing=True)
def test_source_base_url_and_scalar_html_are_portable(tmp_path):
    root = _repo(tmp_path)
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['source_base_url'] = 'https://example.test/owner/repository/blob/main/'
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    (root/'docs/plan.md').write_text('---\ndescription: "<script>x()</script> | true"\nstatus: done\n---\n')
    project.project(root)
    page = (root/'wiki/index.md').read_text()
    assert '(https://example.test/owner/repository/blob/main/docs/plan.md)' in page
    assert '<script>' not in page and '&lt;script&gt;' in page and '&#124;' in page


@pytest.mark.skip_ok("Windows requires symlink privilege for symlink tests")
@pytest.mark.req('project-facts/invalid-projection-input-fails-before-writing', existing=True)
@pytest.mark.parametrize('url', ['javascript:alert(1)', 'https://user:password@example.test/', 12])
def test_invalid_source_base_url_refuses_generation(tmp_path, url):
    root = _repo(tmp_path)
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['source_base_url'] = url
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before


@pytest.mark.skip_ok("Windows requires symlink privilege for symlink tests")
@pytest.mark.req('project-facts/invalid-projection-input-fails-before-writing', existing=True)
@pytest.mark.parametrize('fault', ['missing_field', 'missing_source', 'missing_marker', 'duplicate_marker', 'traversal', 'symlink'])
def test_invalid_projection_input_fails_before_writing(tmp_path, fault):
    root = _repo(tmp_path)
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    if fault == 'missing_field':
        cfg['projections'][0]['fields'] = ['unknown']
    if fault == 'missing_source':
        (root/'docs/plan.md').unlink()
    if fault == 'missing_marker':
        (root/'wiki/index.md').write_text('# Wiki\n')
    if fault == 'duplicate_marker':
        p = root/'wiki/index.md'
        p.write_text(p.read_text()+p.read_text())
    if fault == 'traversal':
        cfg['projections'][0]['source'] = '../outside.md'
    if fault == 'symlink':
        outside = tmp_path.parent/'outside-facts.md'
        outside.write_text('---\nstatus: active\n---\n')
        (root/'docs/plan.md').unlink()
        try:
            (root/'docs/plan.md').symlink_to(outside)
        except OSError as exc:
            if getattr(exc, 'winerror', None) == 1314:
                pytest.skip('Windows requires symlink privilege')
            raise
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before
    assert not (root/'docs/status.md').exists()


@pytest.mark.req('project-facts/refresh-only-updates-declared-facts', existing=True)
def test_refresh_only_updates_declared_facts(tmp_path, monkeypatch):
    from lockstep.checks_domain.project_facts import refresh_cli
    root = _repo(tmp_path)
    monkeypatch.chdir(root)
    assert refresh_cli(['--repo', str(root)]) == 0
    assert not (root/'docs/status.md').exists()
    assert '| status | active |' in (root/'wiki/index.md').read_text()
    traces = list((root/'.lockstep').glob('projection-*.jsonl'))
    event = json.loads(traces[0].read_text().splitlines()[0])
    assert event['inputs'][0]['facts'] == {'description': 'Own description', 'status': 'active'}


@pytest.mark.req('project-facts/installed-post-edit-hook-refreshes-and-precommit-rejects-stale', existing=True)
def test_refresh_records_source_error_without_raw_tool_input(tmp_path, monkeypatch):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root = _repo(tmp_path)
    (root/'docs/plan.md').write_text('---\nstatus: active\n---\n')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Write', 'tool_input': {
            'file_path': str(root/'docs/plan.md'), 'content': 'private tool payload'}})))
    assert refresh_cli(['--client', 'claude']) == 2
    trace = next((root/'.lockstep').glob('projection-*.jsonl')).read_text()
    event = json.loads(trace)
    assert event['exit_status'] == 2 and event['tool'] == 'Write'
    assert 'missing source field(s): description' in event['error']
    assert event['inputs'][0]['source'] == 'docs/plan.md'
    assert 'private tool payload' not in trace


@pytest.mark.skip_ok("Windows requires symlink privilege for symlink tests")
@pytest.mark.req('project-facts/invalid-projection-input-fails-before-writing', existing=True)
def test_refresh_refuses_escaping_trace_symlink_before_writes(tmp_path):
    from datetime import datetime, timezone
    from lockstep.checks_domain.project_facts import refresh_cli
    root = _repo(tmp_path)
    (root/'.lockstep').mkdir()
    outside = tmp_path.parent/'outside-trace.jsonl'
    outside.write_text('preserve\n')
    trace = root/'.lockstep'/f'projection-{datetime.now(timezone.utc):%Y-%m-%d}.jsonl'
    try:
        trace.symlink_to(outside)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1314:
            pytest.skip('Windows requires symlink privilege')
        raise
    before = (root/'wiki/index.md').read_bytes()
    assert refresh_cli(['--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before
    assert outside.read_text() == 'preserve\n'


@pytest.mark.req('project-facts/refresh-only-updates-declared-facts', existing=True)
def test_empty_repository_does_not_invent_coverage(tmp_path):
    (tmp_path/'docs').mkdir()
    assert project.project(tmp_path, check=True) == []
    assert project.project(tmp_path) == []
    assert not (tmp_path/'docs/status.md').exists()


@pytest.mark.req('project-facts/refresh-only-updates-declared-facts', existing=True)
def test_refresh_ignores_unrelated_file_edit(tmp_path, monkeypatch):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root = _repo(tmp_path)
    monkeypatch.chdir(root)
    before = (root/'wiki/index.md').read_bytes()
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Write', 'tool_input': {'file_path': str(root/'other.md')}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert (root/'wiki/index.md').read_bytes() == before
    assert not (root/'.lockstep').exists()


@pytest.mark.req('project-facts/installed-post-edit-hook-refreshes-and-precommit-rejects-stale', existing=True)
@pytest.mark.parametrize('client', ['claude', 'codex'])
def test_installed_post_edit_hook_refreshes_and_precommit_rejects_stale(tmp_path, client):
    from lockstep.guard_domain.init_repo import init_repo
    root = _repo(tmp_path)
    init_repo(root, owner='Acme', source='git+https://example.invalid/tool')
    rel = '.claude/settings.json' if client == 'claude' else '.codex/hooks.json'
    hooks = json.loads((root/rel).read_text())['hooks']['PostToolUse']
    assert any('lockstep refresh' in h['command'] for row in hooks for h in row['hooks'])
    lefthook = yaml.safe_load((root/'lefthook.yml').read_text())
    assert 'pre-commit' not in lefthook
    pre_push = lefthook['pre-push']['commands']['lockstep']['run']
    assert 'project --check' in pre_push
    command = [sys.executable, '-c', 'from lockstep.checks_domain.check_layout import cli;raise SystemExit(cli())', 'refresh', '--client', client]
    env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[3]/'src')}
    result = subprocess.run(command, env=env, cwd=root, input=json.dumps({'cwd': str(root), 'tool_name': 'Write', 'tool_input': {'file_path': str(root/'docs/plan.md')}}), text=True, capture_output=True)
    assert result.returncode == 0, result.stdout+result.stderr
    assert '| status | active |' in (root/'wiki/index.md').read_text()
    (root/'docs/plan.md').write_text('---\ndescription: Edited\nstatus: done\n---\n')
    assert run(['project', '--repo', str(root), '--check']) == 1


def _array_repo(tmp_path, suffix='json'):
    root = _repo(tmp_path, source='units.' + suffix, fields=['id', 'status'])
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0]['items'] = 'units'
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    source = root/('units.' + suffix)
    source.write_text(json.dumps({'units': [{'id': 'A|<', 'status': 'ready'}, {'id': 'B', 'status': 'done'}]}))
    return root, source


@pytest.mark.req('project-facts/array-facts-remain-current', existing=True)
@pytest.mark.parametrize('suffix', ['json', 'yaml'])
def test_array_facts_remain_current(tmp_path, suffix):
    root, source = _array_repo(tmp_path, suffix)
    project.project(root)
    page = root/'wiki/index.md'
    text = page.read_text()
    assert '| id | status |' in text
    assert '| A&#124;&lt; | ready |' in text
    assert text.index('A&#124;&lt;') < text.index('| B | done |')
    before = page.read_bytes()
    source.write_text(source.read_text().replace('ready', 'accepted'))
    assert run(['project', '--repo', str(root), '--check']) == 1
    assert page.read_bytes() == before
    project.project(root)
    assert '| A&#124;&lt; | accepted |' in page.read_text()
    assert project.project(root, check=True) == []


@pytest.mark.req('project-facts/invalid-array-facts-fail-before-writing', existing=True)
@pytest.mark.parametrize('units', [None, {}, [None], [{'id':'A'}], [{'status':'done'}],
                                  [{'id':'', 'status':'done'}], [{'id':'A', 'status':None}],
                                  [{'id':'A','status':[]}], [{'id':'A','status':'ok'}, {'id':'A','status':'done'}]])
def test_invalid_array_facts_fail_before_writing(tmp_path, units):
    root, source = _array_repo(tmp_path)
    source.write_text(json.dumps({'units': units}))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before


@pytest.mark.req('project-facts/array-facts-remain-current', existing=True)
@pytest.mark.parametrize('client', ['claude', 'codex'])
def test_array_edit_through_native_refresh(tmp_path, monkeypatch, client):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root, source = _array_repo(tmp_path)
    monkeypatch.chdir(root)
    payload = {'cwd': str(root), 'tool_name': 'Write', 'tool_input': {'file_path': str(source)}}
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(payload)))
    assert refresh_cli(['--client', client]) == 0
    assert '| A&#124;&lt; | ready |' in (root/'wiki/index.md').read_text()
    event = json.loads(next((root/'.lockstep').glob('projection-*.jsonl')).read_text())
    assert event['inputs'][0]['items'] == 'units'
    assert event['inputs'][0]['facts'] == [{'id': 'A|<', 'status': 'ready'}, {'id': 'B', 'status': 'done'}]
    source.write_text(source.read_text().replace('ready', 'accepted'))
    assert run(['project', '--repo', str(root), '--check']) == 1
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(payload)))
    assert refresh_cli(['--client', client]) == 0
    assert '| A&#124;&lt; | accepted |' in (root/'wiki/index.md').read_text()


@pytest.mark.req('project-facts/invalid-array-facts-fail-before-writing', existing=True)
@pytest.mark.parametrize('items', [None, '', 1])
def test_invalid_array_declaration_refused(tmp_path, items):
    root, _ = _array_repo(tmp_path)
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0]['items'] = items
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before


@pytest.mark.req('project-facts/a-record-array-keyed-by-another-field-projects', existing=True)
def test_record_array_keyed_by_path_projects(tmp_path):
    root = _repo(tmp_path, source='plan.yaml', fields=['path', 'purpose'])
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0].update(items='layout', key='path')
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    source = root/'plan.yaml'
    source.write_text(yaml.safe_dump({'layout': [{'path': 'b.py', 'purpose': 'Second'}, {'path': 'a.py', 'purpose': 'First'}]}))
    project.project(root)
    text = (root/'wiki/index.md').read_text()
    assert '| path | purpose |' in text
    assert text.index('| b.py | Second |') < text.index('| a.py | First |')
    source.write_text(yaml.safe_dump({'layout': [{'path': 'a.py', 'purpose': 'One'}, {'path': 'a.py', 'purpose': 'Two'}]}))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before


@pytest.mark.req('project-facts/a-record-array-keyed-by-another-field-projects', existing=True)
@pytest.mark.parametrize('key', ['', 1, 'missing'])
def test_invalid_record_key_refused(tmp_path, key):
    root, _ = _array_repo(tmp_path)
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0]['key'] = key
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before


@pytest.mark.req('project-facts/a-record-array-keyed-by-another-field-projects', existing=True)
def test_link_field_renders_relative_links(tmp_path):
    root = _repo(tmp_path, source='plan.yaml', fields=['path', 'purpose'])
    cfg = yaml.safe_load((root/'lockstep.yaml').read_text())
    cfg['projections'][0].update(items='layout', key='path', link='path')
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    (root/'plan.yaml').write_text(yaml.safe_dump({'layout': [{'path': 'docs/plan.md', 'purpose': 'Plan'},
                                                            {'path': 'src/new file.py', 'purpose': 'Planned, not yet written'}]}))
    project.project(root)
    text = (root/'wiki/index.md').read_text()
    assert '| [docs/plan.md](../docs/plan.md) | Plan |' in text
    assert '| [src/new file.py](../src/new%20file.py) | Planned, not yet written |' in text
    (root/'plan.yaml').write_text(yaml.safe_dump({'layout': [{'path': '../outside.md', 'purpose': 'Escapes'}]}))
    before = (root/'wiki/index.md').read_bytes()
    assert run(['project', '--repo', str(root)]) == 2
    assert (root/'wiki/index.md').read_bytes() == before
    for bad in ('/etc/passwd', 7):
        (root/'plan.yaml').write_text(yaml.safe_dump({'layout': [{'path': bad, 'purpose': 'Bad'}]}))
        assert run(['project', '--repo', str(root)]) == 2
        assert (root/'wiki/index.md').read_bytes() == before
    cfg['projections'][0]['link'] = 'missing'
    (root/'lockstep.yaml').write_text(yaml.safe_dump(cfg))
    assert run(['project', '--repo', str(root)]) == 2


@pytest.mark.req('project-facts/installed-post-edit-hook-refreshes-and-precommit-rejects-stale')
def test_refresh_updates_generated_wiki_and_file_index_on_source_edit(tmp_path, monkeypatch):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root = tmp_path / 'reactive'
    (root / 'openspec/specs/core').mkdir(parents=True)
    (root / 'src/pkg').mkdir(parents=True)
    (root / 'openspec/specs/core/spec.md').write_text(
        '## Purpose\nCore capability.\n\n## Requirements\n### Requirement: Do thing\nThe tool SHALL do it.\n\n#### Scenario: Works\n- **THEN** ok\n')
    (root / 'lockstep.yaml').write_text('schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n')
    mod = root / 'src/pkg/mod.py'
    mod.write_text('"""Initial summary."""\n')
    project.project(root)
    assert 'unimplemented' in (root / 'docs/INDEX.md').read_text(encoding='utf-8')
    assert 'Initial summary.' in (root / 'docs/generated/files.md').read_text(encoding='utf-8')
    mod.write_text('"""Updated reactive summary.\n\nImplements: core/do-thing\n"""\n')
    monkeypatch.chdir(root)
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Edit', 'tool_input': {'file_path': str(mod)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'untested' in (root / 'docs/INDEX.md').read_text(encoding='utf-8')
    assert 'Updated reactive summary.' in (root / 'docs/generated/files.md').read_text(encoding='utf-8')
    trace = json.loads(next((root / '.lockstep').glob('projection-*.jsonl')).read_text(encoding='utf-8').splitlines()[-1])
    assert 'docs/INDEX.md' in trace['rewrote'] and 'docs/generated/files.md' in trace['rewrote']
    targets = {o['target']: o['sha256'] for o in trace['outputs']}
    assert 'docs/INDEX.md' in targets and len(targets['docs/INDEX.md']) == 64
    assert 'docs/generated/files.md' in targets and len(targets['docs/generated/files.md']) == 64
    # Editing a non-.py/.md file (e.g. pyproject.toml) also refreshes docs/generated/files.md when file_index: true.
    toml = root / 'pyproject.toml'
    toml.write_text('# Project metadata updated\n[project]\nname = "demo"\n')
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    subprocess.run(['git', '-C', str(root), 'add', 'pyproject.toml'], check=True)
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Edit', 'tool_input': {'file_path': str(toml)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'pyproject.toml' in (root / 'docs/generated/files.md').read_text(encoding='utf-8')
    # Newly created untracked (non-ignored) file is indexed into docs/generated/files.md before git add.
    (root / '.gitignore').write_text('ignored.tmp\n')
    (root / 'ignored.tmp').write_text('skip\n')
    fresh = root / 'src/pkg/fresh.py'
    fresh.write_text('"""Fresh untracked module."""\n')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Write', 'tool_input': {'file_path': str(fresh)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    files_md = (root / 'docs/generated/files.md').read_text(encoding='utf-8')
    assert 'src/pkg/fresh.py' in files_md and 'Fresh untracked module.' in files_md
    assert 'ignored.tmp' not in files_md
    # Read-only Bash commands (including 2>/dev/null, quoted | in grep, and rtk wrapper) skip refresh.
    trace_file = next((root / '.lockstep').glob('projection-*.jsonl'))
    before_lines = len(trace_file.read_text().splitlines())
    for ro_cmd in (
        'git status --short && sed -n 1,5p src/pkg/mod.py',
        'cat src/pkg/mod.py 2>/dev/null | head -20',
        'grep -n "Initial\\|Updated" src/pkg/mod.py | head -5; rtk git status --short',
    ):
        monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
            'cwd': str(root), 'tool_name': 'Bash', 'tool_input': {'command': ro_cmd}})))
        assert refresh_cli(['--client', 'claude']) == 0
    assert len(trace_file.read_text().splitlines()) == before_lines


@pytest.mark.req('edit-guard/antigravity-posttooluse-refreshes-generated-wiki-and-prints-valid-json', existing=True)
def test_antigravity_posttooluse_refreshes_generated_wiki_and_prints_valid_json(tmp_path, monkeypatch, capsys):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root = tmp_path / 'agy'
    (root / 'openspec/specs/core').mkdir(parents=True)
    (root / 'openspec/specs/core/spec.md').write_text('### Requirement: Do thing\n\nThe tool SHALL do the thing.\n')
    (root / 'src/pkg').mkdir(parents=True)
    mod = root / 'src/pkg/mod.py'
    mod.write_text('"""Initial module.\n\nImplements: core/do-thing\n"""\n')
    (root / 'lockstep.yaml').write_text('schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n')

    # 1. edit_file triggers generated/wiki/, generated/files.md, and docstring refresh and prints valid JSON `{}`.
    payload = {'cwd': str(root), 'hookEventName': 'PostToolUse',
               'toolCall': {'id': 'tc-1', 'name': 'edit_file', 'args': {'Path': str(mod)}}}
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(payload)))
    assert refresh_cli(['--client', 'antigravity']) == 0
    assert json.loads(capsys.readouterr().out) == {}
    assert (root / 'docs/INDEX.md').is_file()
    assert 'Initial module.' in (root / 'docs/generated/files.md').read_text(encoding='utf-8')
    assert 'Requirement text (generated):' in mod.read_text()
    assert 'core/do-thing: The tool SHALL do the thing.' in mod.read_text()

    # 2. Read-only run_command skips refresh and still emits valid JSON `{}`.
    trace_file = next((root / '.lockstep').glob('projection-*.jsonl'))
    before_lines = len(trace_file.read_text().splitlines())
    ro_payload = {'cwd': str(root), 'hookEventName': 'PostToolUse',
                  'toolCall': {'id': 'tc-2', 'name': 'run_command', 'args': {'CommandLine': 'git status --short'}}}
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(ro_payload)))
    assert refresh_cli(['--client', 'antigravity']) == 0
    assert json.loads(capsys.readouterr().out) == {}
    assert len(trace_file.read_text().splitlines()) == before_lines


@pytest.mark.req('project-docstrings/posttooluse-refresh-updates-implementing-docstrings-on-spec-or-code-edits')
def test_posttooluse_refresh_updates_implementing_docstrings_on_spec_or_code_edits(tmp_path, monkeypatch):
    import io
    from lockstep.checks_domain.project_facts import refresh_cli
    root = tmp_path / 'sync'
    spec = root / 'openspec/specs/core/spec.md'
    spec.parent.mkdir(parents=True)
    spec.write_text('### Requirement: Do thing\n\nThe tool SHALL do thing v1.\n')
    mod = root / 'src/pkg/mod.py'
    mod.parent.mkdir(parents=True)
    mod.write_text('"""Mod.\n\nImplements: core/do-thing\n"""\n')
    (root / 'lockstep.yaml').write_text('schema: lockstep.side.v1\ngenerated_wiki: true\n')

    # Editing the .py file syncs its docstring block.
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Edit', 'tool_input': {'file_path': str(mod)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'core/do-thing: The tool SHALL do thing v1.' in mod.read_text()

    # Editing the spec refreshes implementing .py docstrings too.
    spec.write_text('### Requirement: Do thing\n\nThe tool SHALL do thing v2.\n')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(root), 'tool_name': 'Edit', 'tool_input': {'file_path': str(spec)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'core/do-thing: The tool SHALL do thing v2.' in mod.read_text()
    assert 'v1' not in mod.read_text()

    # With `project.docstring_text: false` and no other projections, editing a .py file is a fast no-op (no trace written).
    opt_root = tmp_path / 'opt_out'
    (opt_root / 'openspec/specs/core').mkdir(parents=True)
    (opt_root / 'openspec/specs/core/spec.md').write_text('### Requirement: Do thing\n\nShall.\n')
    opt_mod = opt_root / 'src/pkg/mod.py'
    opt_mod.parent.mkdir(parents=True)
    opt_mod.write_text('"""Mod.\n\nImplements: core/do-thing\n"""\n')
    (opt_root / 'lockstep.yaml').write_text('schema: lockstep.side.v1\nproject:\n  docstring_text: false\n')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(opt_root), 'tool_name': 'Edit', 'tool_input': {'file_path': str(opt_mod)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert not (opt_root / '.lockstep').exists()

    # Editing a file inside a separate worktree/repo resolves that repo even when cwd points elsewhere.
    other = tmp_path / 'other_cwd'
    other.mkdir()
    (other / 'lockstep.yaml').write_text('schema: lockstep.side.v1\n')
    spec.write_text('### Requirement: Do thing\n\nThe tool SHALL do thing v3.\n')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({
        'cwd': str(other), 'tool_name': 'Edit', 'tool_input': {'file_path': str(spec)}})))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'core/do-thing: The tool SHALL do thing v3.' in mod.read_text()


def test_posttooluse_shell_refresh_skips_unchanged_git_worktree_and_retriggers_on_change(tmp_path, monkeypatch):
    import io, subprocess
    from lockstep.checks_domain.project_facts import refresh_cli

    repo = tmp_path / 'stamped'
    repo.mkdir()
    subprocess.run(['git', '-C', str(repo), 'init', '-q'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 't@example.com'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'T'], check=True)
    (repo / 'lockstep.yaml').write_text('schema: lockstep.side.v1\nfile_index: true\n', encoding='utf-8')
    (repo / 'a.py').write_text('"""First summary."""\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)

    payload = json.dumps({'cwd': str(repo), 'tool_name': 'Bash', 'tool_input': {'command': 'python -c "print(1)"'}})
    monkeypatch.setattr(sys, 'stdin', io.StringIO(payload))
    assert refresh_cli(['--client', 'claude']) == 0
    assert (repo / 'docs/generated/files.md').is_file()
    trace = next((repo / '.lockstep').glob('projection-*.jsonl'))
    first_lines = len(trace.read_text(encoding='utf-8').splitlines())

    # Second identical shell call with no repo changes skips full refresh (no new trace entry).
    monkeypatch.setattr(sys, 'stdin', io.StringIO(payload))
    assert refresh_cli(['--client', 'claude']) == 0
    assert len(trace.read_text(encoding='utf-8').splitlines()) == first_lines

    # Modifying a tracked file invalidates the stamp and refreshes docs/generated/files.md.
    (repo / 'a.py').write_text('"""Updated summary after shell write."""\n', encoding='utf-8')
    monkeypatch.setattr(sys, 'stdin', io.StringIO(payload))
    assert refresh_cli(['--client', 'claude']) == 0
    assert 'Updated summary after shell write.' in (repo / 'docs/generated/files.md').read_text(encoding='utf-8')
    assert len(trace.read_text(encoding='utf-8').splitlines()) == first_lines + 1

    # Spaces in filenames and edits inside untracked directories invalidate worktree_stamp.
    from lockstep.plumbing.git_io import worktree_stamp
    spaced = repo / 'my notes.md'
    spaced.write_text('# v1\n', encoding='utf-8')
    s1 = worktree_stamp(repo)
    spaced.write_text('# v2 longer content\n', encoding='utf-8')
    s2 = worktree_stamp(repo)
    assert s1 is not None and s2 is not None and s1[1] != s2[1]
    nested = repo / 'newpkg' / 'mod.py'
    nested.parent.mkdir()
    nested.write_text('x = 1\n', encoding='utf-8')
    s3 = worktree_stamp(repo)
    nested.write_text('x = 123456\n', encoding='utf-8')
    s4 = worktree_stamp(repo)
    assert s3 is not None and s4 is not None and s3[1] != s4[1]
