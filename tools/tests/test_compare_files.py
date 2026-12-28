"""Files against files (docs/DATA_DEVELOPER.md DD-CMP-01 files to files, DD-CMP-04, 05): two states of the structure repository compared and planned."""
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import source_control as sc, source_routes


def obj(kind, path, ddl):
    return {'id': kind + '-' + '.'.join(path), 'kind': kind, 'qualifiedName': '.'.join(path), 'displayName': path[-1], 'native': {'path': path, 'ddl': ddl}}


V1 = [obj('table', ['users'], 'CREATE TABLE users (id integer, name text)'), obj('table', ['pets'], 'CREATE TABLE pets (n integer)'), obj('table', ['gone'], 'CREATE TABLE gone (legacy_code varchar(10), retired_on date, reason text, audit_ref text)')]
V2 = [obj('table', ['people'], 'CREATE TABLE people (id integer, name text)'), obj('table', ['pets'], 'CREATE TABLE pets (n integer, color text)'), obj('table', ['brand_new'], 'CREATE TABLE brand_new (y integer)')]


@pytest.fixture
def setup(tmp_path, monkeypatch):
    held = {'dd.source.write'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    state = {'objects': V1, 'rev': 'a'}
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('sqlite', {'revision': state['rev'], 'objects': state['objects']}, []))
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    first = post('export', repository='shop', side={}, commit=True, message='v1').get_json()['data']
    state.update(objects=V2, rev='b')
    post('export', repository='shop', side={}, commit=True, message='v2')
    return post, held, tmp_path / 'repos' / 'user-1' / 'shop'


def test_two_commits_compared_object_by_object(setup):
    post, _held, repo = setup
    log = post('history', repository='shop').get_json()['data']['items']
    new, old = log[0]['commit'], log[1]['commit']
    got = post('compare_files', repository='shop', left=old, right=new, path='structure/_/table/pets.sql').get_json()['data']
    assert got['engine'] == 'sqlite' and got['different'] is True and got['same'] == 0
    assert [c['name'] for c in got['changed']] == ['pets'] and [a['path'] for a in got['added']] == ['structure/_/table/brand_new.sql', 'structure/_/table/people.sql']
    assert sorted(r['name'] for r in got['removed']) == ['gone', 'users'] and '-CREATE TABLE pets (n integer);' in got['difference'] and '+CREATE TABLE pets (n integer, color text);' in got['difference']
    assert [(p['from_name'], p['to_name'], p['identical']) for p in got['proposals']] == [('users', 'people', True)]                      # the rename is proposed, not assumed
    assert got['left'] == old and got['right'] == new


def test_branches_tags_the_working_copy_and_refusals(setup):
    post, _held, repo = setup
    log = post('history', repository='shop').get_json()['data']['items']
    post('tag', repository='shop', name='v2')
    post('branch', repository='shop', name='dev')
    same = post('compare_files', repository='shop', left='dev', right='v2').get_json()['data']
    assert same['different'] is False and same['added'] == [] and same['removed'] == [] and same['changed'] == []
    (repo / 'structure' / '_' / 'table' / 'pets.sql').write_text('CREATE TABLE pets (n integer, color text, size integer);\n', encoding='utf-8')
    work = post('compare_files', repository='shop', right='working', left='v2').get_json()['data']
    assert [c['name'] for c in work['changed']] == ['pets'] and work['right'] is None
    assert '"nope" is not a branch' in post('compare_files', repository='shop', left='nope', right='v2').get_json()['errormsg']
    assert 'not valid' in post('compare_files', repository='shop', left='v2; rm -rf /', right='v2').get_json()['errormsg']
    assert 'not in the structure folder' in post('compare_files', repository='shop', left='v2', right='dev', path='../../x').get_json()['errormsg']
    assert log


def test_the_plan_between_two_states_confirms_a_rename_and_writes_a_numbered_script(setup):
    post, held, repo = setup
    log = post('history', repository='shop').get_json()['data']['items']
    new, old = log[0]['commit'], log[1]['commit']
    plain = post('plan_files', repository='shop', left=old, right=new, name='v1 to v2').get_json()['data']
    assert plain['engine'] == 'sqlite' and plain['review'] == 1 and plain['creates'] == 2 and plain['drops'] == 2 and plain['renames'] == 0 and len(plain['proposals']) == 1
    pair = {'from': plain['proposals'][0]['from'], 'to': plain['proposals'][0]['to']}
    got = post('plan_files', repository='shop', left=old, right=new, name='v1 to v2', renames=[pair]).get_json()['data']
    assert got['renames'] == 1 and got['creates'] == 1 and got['drops'] == 1 and '-- Step 1: RENAME table users to people' in got['script'] and 'ALTER TABLE "users" RENAME TO "people";' in got['script']
    assert 'color text' in got['script'] and got['steps'][-1]['action'] == 'drop'
    held.clear()
    assert 'permission' in post('plan_files', repository='shop', left=old, right=new, name='x', write=True).get_json()['errormsg']
    held.add('dd.source.write')
    done = post('plan_files', repository='shop', left=old, right=new, name='v1 to v2', renames=[pair], write=True, commit=True).get_json()['data']
    assert done['path'] == 'migrations/0001_v1-to-v2.sql' and done['commit'] and (repo / done['path']).read_text().count('-- Step') == len(done['steps'])
    same = post('plan_files', repository='shop', left=new, right=new, name='n', write=True).get_json()
    assert 'nothing to migrate' in same['errormsg']
    from pgadmin.cdeadmin.data_developer import migration_record as mr
    assert [s['action'] for s in mr.parse_script((repo / done['path']).read_text())] == [s['action'] for s in done['steps']]        # the file reads back for running
