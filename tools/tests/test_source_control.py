"""Structure as files and local Git (docs/DATA_DEVELOPER.md DD-GIT-01, 06)."""
import json
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import source_control as sc, source_routes


def obj(kind, path, ddl=None, **native):
    return {'id': kind + '-' + '.'.join(path), 'kind': kind, 'qualifiedName': '.'.join(path), 'displayName': path[-1],
            'native': {'path': path, **({'ddl': ddl} if ddl else {}), **native}}


def snapshot(extra=()):
    return {'revision': 'r1', 'objects': [
        obj('table', ['public', 'orders'], 'CREATE TABLE public.orders (id int)'),
        obj('index', ['public', 'orders', 'orders_pk'], 'CREATE INDEX orders_pk ON public.orders (id)'),
        obj('view', ['public', 'Orders'], 'CREATE VIEW public."Orders" AS SELECT 1;'),
        obj('table', ['a/b', '../x'], 'CREATE TABLE t (i int)'),
        obj('column', ['public', 'orders', 'id'], None, stated_with_table=True),
        obj('function', ['public', 'f'], None), *extra]}


def test_layout_one_file_per_object_with_safe_names_and_an_honest_manifest():
    built = sc.layout('postgresql', snapshot())
    paths = {f['path'] for f in built['files']}
    assert 'structure/public/table/orders.sql' in paths and 'structure/public/index/orders.orders_pk.sql' in paths
    assert 'structure/a%2Fb/table/%2E.%2Fx.sql' in paths                        # no slash, no leading dot: nothing can leave the folder
    assert all('..' not in p.split('/') and p.startswith('structure/') for p in paths)
    view = next(f for f in built['files'] if f['kind'] == 'view')
    assert view['content'] == 'CREATE VIEW public."Orders" AS SELECT 1;\n'           # one terminator, engine's own SQL
    assert {s['name']: s['reason'] for s in built['skipped']} == {'public.orders.id': 'It is written with its table or column.', 'public.f': 'The catalog capture holds no definition for it.'}
    assert built['manifest']['not_written'] == built['skipped'] and built['manifest']['revision'] == 'r1'
    # case-only differences do not share a file
    pair = sc.layout('postgresql', {'objects': [obj('table', ['s', 'T'], 'a'), obj('table', ['s', 't'], 'b')]})['files']
    assert len({f['path'].lower() for f in pair}) == 2
    # the same input gives the same bytes (no timestamps), so Git shows only real change
    assert sc.layout('postgresql', snapshot())['files'] == built['files']


def test_write_replaces_only_the_structure_folder_and_git_keeps_history(tmp_path):
    repo = sc.repository(tmp_path, 'Shop DB')
    assert repo.name == 'shop-db'
    (repo / 'notes.md').write_text('mine\n')
    sc.write_structure(repo, sc.layout('postgresql', snapshot()))
    assert json.loads((repo / sc.MANIFEST).read_text())['engine'] == 'postgresql'
    assert sc.status(repo)['changes_total'] > 0
    assert sc.commit(repo, 'First capture', 'ann')['state'] == 'committed'
    assert sc.commit(repo, 'again', 'ann')['state'] == 'unchanged'
    # one object changes and one is dropped: the diff names them, the old file is gone, notes.md is untouched
    changed = snapshot()
    changed['objects'][0]['native']['ddl'] = 'CREATE TABLE public.orders (id int, total int)'
    changed['objects'].pop(2)
    sc.write_structure(repo, sc.layout('postgresql', changed))
    states = {c['path']: c['state'] for c in sc.diff(repo)['files']}
    assert states['structure/public/table/orders.sql'] == 'changed' and states['structure/public/view/Orders.sql'] == 'removed'
    assert 'total int' in sc.diff(repo)['text'] and (repo / 'notes.md').read_text() == 'mine\n'
    second = sc.commit(repo, 'Add total', 'ann')['commit']
    log = sc.history(repo)
    assert [h['subject'] for h in log] == ['Add total', 'First capture'] and log[0]['author'] == 'ann'
    assert sc.history(repo, 'structure/public/table/orders.sql')[0]['commit'] == second
    first = log[1]['commit']
    assert 'total' not in sc.file_at(repo, 'structure/public/table/orders.sql', first) and 'total' in sc.file_at(repo, 'structure/public/table/orders.sql', second)
    assert [f['path'] for f in sc.diff(repo, first, second)['files']].count('structure/public/view/Orders.sql') == 1
    # branches: create, switch (refused with uncommitted work), tag
    assert sc.create_branch(repo, 'feature/x')['branches'] == ['feature/x', 'main']
    sc.write_structure(repo, sc.layout('postgresql', snapshot()))
    with pytest.raises(sc.SourceControlRefused, match='not committed'):
        sc.switch_branch(repo, 'feature/x')
    sc.commit(repo, 'back', 'ann')
    assert sc.switch_branch(repo, 'feature/x')['current'] == 'feature/x'
    assert sc.tag(repo, 'v1') == ['v1']
    with pytest.raises(sc.SourceControlRefused):
        sc.tag(repo, 'v1')


@pytest.mark.parametrize('bad', ['-x', '--force', 'a..b', 'a b', '', 'x/', 'a@{1}', 'x.lock', '../x'])
def test_names_that_could_act_as_options_or_escape_are_refused(bad, tmp_path):
    repo = sc.repository(tmp_path, 'r')
    sc.write_structure(repo, sc.layout('postgresql', snapshot()))
    sc.commit(repo, 'x', 'a')
    with pytest.raises(sc.SourceControlRefused):
        sc.create_branch(repo, bad)
    with pytest.raises(sc.SourceControlRefused):
        sc.git(repo, 'push')                                  # not a permitted operation here
    with pytest.raises(sc.SourceControlRefused):
        sc.file_at(repo, '../.git/config', 'abcdef1')
    with pytest.raises(sc.SourceControlRefused):
        sc.history(repo, 'notes.md')


def test_routes_export_commit_and_keep_each_person_in_their_own_folder(tmp_path, monkeypatch):
    held = {'dd.source.write'}
    user = SimpleNamespace(username='ann', id=7, has_permission=lambda p: p in held)
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', user)
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('postgresql', snapshot(), ['careful']))
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda path, **body: client.post('/cdeadmin/data_developer/source/' + path, json=body)  # noqa: E731
    assert post('export', repository='shop', side={}).get_json()['errormsg'].startswith('There is no such repository')
    assert post('create', repository='shop').status_code == 200
    made = post('export', repository='shop', side={'sid': 1}, commit=True, message='Capture').get_json()['data']
    assert made['files'] == 4 and made['not_written_total'] == 2 and made['commit']['state'] == 'committed' and made['warnings'] == ['careful'] and made['changes_total'] == 0
    assert (tmp_path / 'repos' / 'user-7' / 'shop' / 'structure' / 'public' / 'table' / 'orders.sql').exists()
    assert client.get('/cdeadmin/data_developer/source/repositories').get_json()['data']['repositories'] == ['shop']
    state = post('status', repository='shop').get_json()['data']
    assert state['branch'] == 'main' and state['branches'] == ['main'] and state['changes'] == []
    assert post('history', repository='shop').get_json()['data']['items'][0]['subject'] == 'Capture'
    assert post('branch', repository='shop', name='--force').status_code == 400
    # reading needs only the sign-in; changing needs the permission
    held.clear()
    assert post('status', repository='shop').status_code == 200
    assert post('export', repository='shop', side={}).status_code == 403 and post('create', repository='x').status_code == 403
    # another person does not see this repository
    user.id = 8
    held.add('dd.source.write')
    assert client.get('/cdeadmin/data_developer/source/repositories').get_json()['data']['repositories'] == []
    assert post('status', repository='shop').status_code == 400


def test_compare_files_with_a_database_finds_what_differs_and_writes_nothing(tmp_path, monkeypatch):
    held = {'dd.source.write'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    live = {'value': snapshot()}
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('postgresql', live['value'], []))
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    assert post('compare', repository='shop', side={}).status_code == 400                      # no files yet: says so
    post('export', repository='shop', side={}, commit=True, message='base')
    same = post('compare', repository='shop', side={}).get_json()['data']
    assert same['drifted'] is False and same['same'] == 4 and same['not_written_total'] == 2
    # the database moves on: one definition changes, one object is dropped, one is new
    moved = snapshot([obj('sequence', ['public', 'seq'], 'CREATE SEQUENCE public.seq')])
    moved['objects'][0]['native']['ddl'] = 'CREATE TABLE public.orders (id int, total int)'
    moved['objects'].pop(2)
    live['value'] = moved
    found = post('compare', repository='shop', side={}, path='structure/public/table/orders.sql').get_json()['data']
    assert found['drifted'] is True
    assert [c['path'] for c in found['changed']] == ['structure/public/table/orders.sql'] and found['changed'][0]['formatting_only'] is False
    assert [o['path'] for o in found['only_in_files']] == ['structure/public/view/Orders.sql']
    assert [o['name'] for o in found['only_in_database']] == ['public.seq']
    assert '+CREATE TABLE public.orders (id int, total int);' in found['difference'] and '-CREATE TABLE public.orders (id int);' in found['difference']
    # nothing was written: the repository still has no uncommitted change
    assert post('status', repository='shop').get_json()['data']['changes_total'] == 0
    # a file reformatted by a person is not drift; compared at an earlier commit, the files are those of that commit
    repo = tmp_path / 'repos' / 'user-1' / 'shop'
    target = repo / 'structure' / 'public' / 'table' / 'orders.sql'
    live['value'] = snapshot()
    target.write_text('-- reviewed\nCREATE TABLE public.orders   (id int)\n;\n')
    noisy = post('compare', repository='shop', side={}).get_json()['data']
    assert noisy['drifted'] is False and noisy['changed'][0]['formatting_only'] is True
    first = post('history', repository='shop').get_json()['data']['items'][0]['commit']
    assert post('compare', repository='shop', side={}, commit=first).get_json()['data']['changed'] == []
    assert post('compare', repository='shop', side={}, commit='zz').status_code == 400
