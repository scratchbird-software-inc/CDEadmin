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


def _bare(tmp_path):
    import subprocess
    remote = tmp_path / 'remote.git'
    subprocess.run(['git', 'init', '--bare', '--initial-branch', 'main', str(remote)], check=True, capture_output=True)
    return str(remote)


def test_push_pull_and_a_conflict_settled_by_a_person(tmp_path):
    remote = _bare(tmp_path)
    a, b = sc.repository(tmp_path / 'a', 'shop'), sc.repository(tmp_path / 'b', 'shop')
    for repo in (a, b):
        sc.set_remote(repo, remote)
    with pytest.raises(sc.SourceControlRefused, match='user or password'):
        sc.set_remote(a, 'https://ann:secret@git.example.com/x/y')
    with pytest.raises(sc.SourceControlRefused):
        sc.set_remote(a, 'ssh://git@example.com/x')
    sc.write_structure(a, sc.layout('postgresql', snapshot()))
    sc.commit(a, 'base', 'ann')
    assert sc.push(a, None)['state'] == 'pushed'
    assert sc.pull(b, None, 'bob')['state'] == 'updated'
    assert (b / 'structure' / 'public' / 'table' / 'orders.sql').exists()
    assert sc.pull(b, None, 'bob')['state'] == 'current'
    # both sides change the same table; the other side also changes an unrelated view
    def change(repo, ddl, who, view=None):
        value = snapshot()
        value['objects'][0]['native']['ddl'] = ddl
        if view:
            value['objects'][2]['native']['ddl'] = view
        sc.write_structure(repo, sc.layout('postgresql', value))
        sc.commit(repo, 'change', who)
    change(a, 'CREATE TABLE public.orders (id int, total int)', 'ann', view='CREATE VIEW public."Orders" AS SELECT 2;')
    sc.push(a, None)
    change(b, 'CREATE TABLE public.orders (id int, qty int)', 'bob')
    with pytest.raises(sc.SourceControlRefused, match='pull first'):
        sc.push(b, None)
    pulled = sc.pull(b, None, 'bob')
    assert pulled['state'] == 'conflict' and [c['path'] for c in pulled['conflicts']] == ['structure/public/table/orders.sql']
    mine, theirs = pulled['conflicts'][0]['mine'], pulled['conflicts'][0]['theirs']
    assert 'qty' in mine and 'total' in theirs and sc.merge_in_progress(b)
    # nothing is committed, pushed or switched while it is unsettled
    for action in (lambda: sc.finish_merge(b, 'bob'), lambda: sc.push(b, None), lambda: sc.pull(b, None, 'bob'), lambda: sc.switch_branch(b, 'main')):
        with pytest.raises(sc.SourceControlRefused):
            action()
    with pytest.raises(sc.SourceControlRefused, match='conflict markers'):
        sc.resolve(b, 'structure/public/table/orders.sql', 'edit', '<<<<<<< x\nstill\n')
    with pytest.raises(sc.SourceControlRefused):
        sc.resolve(b, '../x', 'mine')
    assert sc.resolve(b, 'structure/public/table/orders.sql', 'edit', 'CREATE TABLE public.orders (id int, total int, qty int);\n')['remaining'] == 0
    done = sc.finish_merge(b, 'bob')
    assert 'qty' in (b / 'structure' / 'public' / 'table' / 'orders.sql').read_text() and 'SELECT 2' in (b / 'structure' / 'public' / 'view' / 'Orders.sql').read_text()
    assert len(done['commit']) == 40 and sc.push(b, None)['state'] == 'pushed'
    assert sc.pull(a, None, 'ann')['state'] == 'updated'
    # cancel a merge: the repository returns to where it was
    change(a, 'CREATE TABLE public.orders (id int, one int)', 'ann')
    sc.push(a, None)
    change(b, 'CREATE TABLE public.orders (id int, two int)', 'bob')
    assert sc.pull(b, None, 'bob')['state'] == 'conflict'
    sc.abort_merge(b)
    assert not sc.merge_in_progress(b) and 'two' in (b / 'structure' / 'public' / 'table' / 'orders.sql').read_text() and sc.status(b)['changes_total'] == 0
    # keep mine / take theirs
    assert sc.pull(b, None, 'bob')['state'] == 'conflict'
    sc.resolve(b, 'structure/public/table/orders.sql', 'theirs')
    sc.finish_merge(b, 'bob')
    assert 'one' in (b / 'structure' / 'public' / 'table' / 'orders.sql').read_text()


def test_remote_routes_need_their_own_permission(tmp_path, monkeypatch):
    held = {'dd.source.write'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    monkeypatch.setattr(source_routes, 'credential_for', lambda *a: None, raising=False)
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    assert post('remote', repository='shop', url=_bare(tmp_path)).status_code == 403 and post('push', repository='shop').status_code == 403
    held.add('dd.git.remote')
    assert post('remote', repository='shop', url=_bare(tmp_path)).status_code == 200
    state = post('status', repository='shop').get_json()['data']
    assert state['remote']['url'].endswith('remote.git') and state['merging'] is False and state['can_remote'] is True
    assert post('push', repository='shop').status_code == 400                                  # nothing committed: Git says so in its own words
    assert post('resolve', repository='shop', path='structure/x.sql', choice='mine').get_json()['errormsg'] == 'There is no merge waiting.'


def test_a_migration_is_made_from_files_against_a_database_in_order_and_never_run(tmp_path, monkeypatch):
    held = {'dd.source.write'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    db = {'value': {'revision': 'x', 'objects': []}}
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('postgresql', db['value'], []))
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    # the files describe the desired state: a table, a view on it, an index
    desired = snapshot()
    db['value'] = desired
    post('export', repository='shop', side={}, commit=True, message='desired')
    # the database is empty but for an object the files do not have, and an old table definition
    old = {'revision': 'y', 'objects': [obj('table', ['public', 'orders'], 'CREATE TABLE public.orders (id bigint)'), obj('table', ['public', 'legacy'], 'CREATE TABLE public.legacy (a int)')]}
    db['value'] = old
    preview = post('migration', repository='shop', side={}, name='bring up').get_json()['data']
    assert [(s['action'], s['name']) for s in preview['steps'] if s['action'] != 'create'] == [('review', 'public.orders'), ('drop', 'public.legacy')]
    assert {s['name'] for s in preview['steps'] if s['action'] == 'create'} == {'a/b.../x', 'public.Orders', 'public.orders.orders_pk'}
    actions = [s['action'] for s in preview['steps']]
    assert actions == sorted(actions, key={'create': 0, 'review': 1, 'drop': 2}.get)                 # creates, then review, then drops
    kinds = [s['kind'] for s in preview['steps'] if s['action'] == 'create']
    assert kinds.index('table') < kinds.index('index') and kinds.index('table') < kinds.index('view')   # dependency order
    drop = next(s for s in preview['steps'] if s['action'] == 'drop')
    assert drop['destructive'] is True and drop['statement'].startswith('DROP TABLE') and preview['destructive'] == 1
    review = next(s for s in preview['steps'] if s['action'] == 'review')
    assert all(line.startswith('--') for line in review['statement'].splitlines()) and 'bigint' in review['statement']          # a comment only: no statement is guessed
    assert 'Studio does not run it' in preview['script'] and '[DESTRUCTIVE]' in preview['script']
    # writing: needs a name, makes the next number, never overwrites, and commits only the migrations folder
    assert post('migration', repository='shop', side={}, write=True, name='').status_code == 400
    first = post('migration', repository='shop', side={}, write=True, name='Bring up to date', commit=True).get_json()['data']
    assert first['path'] == 'migrations/0001_bring-up-to-date.sql' and first['commit']['state'] == 'committed'
    second = post('migration', repository='shop', side={}, write=True, name='again').get_json()['data']
    assert second['path'] == 'migrations/0002_again.sql'
    repo = tmp_path / 'repos' / 'user-1' / 'shop'
    assert 'DROP TABLE' in (repo / first['path']).read_text()
    # a database that already matches needs no migration; without the permission nothing is written
    db['value'] = desired
    assert 'nothing to migrate' in post('migration', repository='shop', side={}, write=True, name='x').get_json()['errormsg']
    db['value'] = old
    held.clear()
    assert post('migration', repository='shop', side={}, write=True, name='z').status_code == 400
    assert not (repo / 'migrations' / '0003_z.sql').exists()
    assert post('status', repository='shop').get_json()['data']['migrations'] == ['0001_bring-up-to-date.sql', '0002_again.sql']
