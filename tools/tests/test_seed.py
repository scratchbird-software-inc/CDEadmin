"""Seed and reference data as files (docs/DATA_DEVELOPER.md DD-GIT-09): the file format, the plan by key, and real SQLite round trips through the routes."""
import json
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import seed as sd, source_routes, host, routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint

COLS = [{'name': 'code', 'type': 'varchar(3)', 'nullable': False}, {'name': 'name', 'type': 'varchar(30)', 'nullable': True}, {'name': 'rate', 'type': 'numeric(6,2)', 'nullable': True}]
ENTRY = {'table': 'countries', 'schema': None, 'path': 'seed/_/countries.jsonl', 'key': ['code'], 'columns': [{'name': c['name'], 'type': c['type']} for c in COLS]}


def test_rows_are_sorted_by_key_and_a_key_must_identify_every_row():
    rows = sd.build_rows(['code', 'name', 'rate'], [['b', 'B', Decimal('1.50')], ['a', None, 2]], ['code'])
    assert [r['code'] for r in rows] == ['a', 'b'] and rows[1]['rate'] == '1.50' and rows[0]['name'] is None
    assert sd.render(rows).splitlines()[0] == '{"code": "a", "name": null, "rate": 2}'
    with pytest.raises(sd.SeedRefused, match='same key'):
        sd.build_rows(['code'], [['a'], ['a']], ['code'])
    with pytest.raises(sd.SeedRefused, match='no value in a key column'):
        sd.build_rows(['code'], [[None]], ['code'])
    with pytest.raises(sd.SeedRefused, match='binary'):
        sd.build_rows(['code', 'x'], [['a', b'1']], ['code'])
    nums = sd.build_rows(['n'], [[10], [9], [2]], ['n'])
    assert [r['n'] for r in nums] == [2, 9, 10]                                                  # numbers sort as numbers
    for bad in ({}, {'table': 't', 'key': []}, {'table': 't', 'key': ['a', 'a']}):
        with pytest.raises(sd.SeedRefused):
            sd.validate_entry(bad)


def test_a_file_is_read_against_its_manifest_and_refused_where_it_does_not_fit():
    good = '{"code": "a", "name": "A", "rate": "1.5"}\n\n{"code": "b", "name": null, "rate": null}\n'
    assert len(sd.parse_rows(ENTRY, good)) == 2
    for text, why in [('{"code": "a"}\n', 'exactly the columns'), ('nope\n', 'not valid JSON'), ('{"code": null, "name": "x", "rate": 1}\n', 'no value in a key column'),
                      ('{"code": "a", "name": "A", "rate": 1}\n{"code": "a", "name": "B", "rate": 2}\n', 'repeats a key'), (None, 'missing')]:
        with pytest.raises(sd.SeedRefused, match=why):
            sd.parse_rows(ENTRY, text)
    with pytest.raises(sd.SeedRefused, match='not valid'):
        sd.read_manifest('{')
    with pytest.raises(sd.SeedRefused, match='not inside'):
        sd._checked('../x.jsonl')


def test_the_plan_compares_by_key_and_treats_equal_numbers_as_equal():
    file_rows = [{'code': 'a', 'name': 'A', 'rate': '1.5'}, {'code': 'b', 'name': 'B2', 'rate': 2}, {'code': 'c', 'name': 'C', 'rate': None}]
    live = [['a', 'A', Decimal('1.50')], ['b', 'B', Decimal('2.00')], ['z', 'Z', None]]
    p = sd.plan(ENTRY, file_rows, COLS, ['code', 'name', 'rate'], live, 'upsert')
    assert [r['code'] for r in p['insert']] == ['c'] and p['same'] == 1 and p['update'] == [{'key': {'code': 'b'}, 'set': {'name': 'B2'}, 'was': {'name': 'B'}}]     # 1.5 is 1.50
    assert p['delete'] == [] and p['left_alone'] == 1
    s = sd.plan(ENTRY, file_rows, COLS, ['code', 'name', 'rate'], live, 'sync')
    assert s['delete'] == [{'code': 'z'}] and s['left_alone'] == 0
    bad = sd.plan(ENTRY, [{'code': 'toolong', 'name': 'x', 'rate': 1}], COLS, ['code', 'name', 'rate'], [], 'upsert')
    assert bad['rejected_count'] == 1 and 'code' in bad['rejected'][0]['reason'] and bad['insert'] == []
    with pytest.raises(sd.SeedRefused, match='no column'):
        sd.plan({**ENTRY, 'columns': ENTRY['columns'] + [{'name': 'zz', 'type': 'text'}]}, [], COLS, ['code'], [], 'upsert')
    with pytest.raises(sd.SeedRefused, match='upsert or sync'):
        sd.plan(ENTRY, [], COLS, ['code'], [], 'x')
    need = sd.plan(ENTRY, [], COLS + [{'name': 'must', 'type': 'text', 'nullable': False}], ['code', 'name', 'rate'], [], 'upsert')
    assert need['missing_required'] == ['must']


@pytest.fixture
def world(tmp_path, monkeypatch):
    held = {'dd.source.write', 'dd.move.write'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    for c in (s, t):
        c.execute('CREATE TABLE countries (code varchar(3) not null, name varchar(30), rate numeric(6,2))')
    s.executemany('INSERT INTO countries VALUES (?,?,?)', [('CA', 'Canada', '1.25'), ('US', 'United States', '1'), ('MX', "México 'x'", None)])
    t.executemany('INSERT INTO countries VALUES (?,?,?)', [('CA', 'Canada', '1.25'), ('US', 'USA', '1'), ('ZZ', 'Old', None)])
    conns = {'s': s, 't': t}

    @contextmanager
    def fake_open(provider, route, engine, schema, *, writing):
        c = conns[provider]
        c.execute('BEGIN')
        yield CopyEndpoint(c, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        if c.in_transaction:
            c.execute('ROLLBACK')
    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: (side['database_target_id'], {}, 'sqlite', None))
    monkeypatch.setattr(host, 'open_side', fake_open)
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body).get_json()  # noqa: E731
    post('create', repository='shop')
    yield post, held, s, t, tmp_path / 'repos' / 'user-1' / 'shop'
    s.close()
    t.close()


SRC = {'sid': 1, 'database_target_id': 's'}
DST = {'sid': 2, 'database_target_id': 't'}


def test_the_rows_are_written_sorted_committed_and_read_back_with_their_counts(world):
    post, held, s, _t, repo = world
    done = post('seed/export', repository='shop', side=SRC, label='shopdb', tables=[{'table': 'countries', 'key': ['code']}], commit=True, message='seed')['data']
    assert done['written'] == [{'table': 'countries', 'path': 'seed/_/countries.jsonl', 'rows': 3}] and done['commit']['state'] == 'committed'
    lines = (repo / 'seed/_/countries.jsonl').read_text(encoding='utf-8').splitlines()
    assert [json.loads(l)['code'] for l in lines] == ['CA', 'MX', 'US'] and json.loads(lines[1])['name'] == "México 'x'" and json.loads(lines[1])['rate'] is None
    assert post('seed/list', repository='shop')['data']['items'] == [{'table': 'countries', 'schema': None, 'path': 'seed/_/countries.jsonl', 'key': ['code'], 'columns': ['code', 'name', 'rate'], 'rows': 3, 'problem': None}]
    assert 'main' in post('status', repository='shop')['data']['branch'] and post('status', repository='shop')['data']['changes'] == []
    held.clear()
    assert 'permission' in str(post('seed/export', repository='shop', side=SRC, tables=[{'table': 'countries', 'key': ['code']}]))
    held.add('dd.source.write')
    assert 'no column nope' in post('seed/export', repository='shop', side=SRC, tables=[{'table': 'countries', 'key': ['nope']}])['errormsg']
    assert 'Choose the key' in post('seed/export', repository='shop', side=SRC, tables=[{'table': 'countries', 'key': []}])['errormsg']
    assert 'Choose each table once' in post('seed/export', repository='shop', side=SRC, tables=[{'table': 'countries', 'key': ['code']}] * 2)['errormsg']


def test_a_hand_edited_file_is_planned_then_applied_by_key_in_one_transaction(world):
    post, held, _s, t, repo = world
    post('seed/export', repository='shop', side=SRC, label='shopdb', tables=[{'table': 'countries', 'key': ['code']}], commit=True, message='seed')
    path = repo / 'seed/_/countries.jsonl'
    rows = [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines()]
    rows = [r for r in rows if r['code'] != 'MX'] + [{'code': 'FR', 'name': 'France', 'rate': '0.9'}]
    path.write_text(sd.render(sorted(rows, key=lambda r: r['code'])), encoding='utf-8')                         # a person edits the file
    plan = post('seed/plan', repository='shop', side=DST, label='mirrordb')['data']['tables'][0]
    assert (plan['insert'], plan['update'], plan['delete'], plan['same'], plan['left_alone']) == (1, 1, 0, 1, 1) and plan['sample_update'][0]['now'] == {'name': 'United States'}
    assert t.execute('SELECT COUNT(*) FROM countries').fetchone()[0] == 3                                         # a plan writes nothing
    assert 'Type the name' in post('seed/apply', repository='shop', side=DST, label='mirrordb')['errormsg']
    held.discard('dd.move.write')
    assert 'permission' in post('seed/apply', repository='shop', side=DST, label='mirrordb', typed='mirrordb')['errormsg']
    held.add('dd.move.write')
    got = post('seed/apply', repository='shop', side=DST, label='mirrordb', typed='mirrordb')['data']
    assert got['outcome'] == 'ok' and got['counts'] == [{'table': 'countries', 'inserted': 1, 'updated': 1, 'deleted': 0}]
    assert sorted(t.execute('SELECT code, name, rate FROM countries').fetchall()) == [('CA', 'Canada', 1.25), ('FR', 'France', 0.9), ('US', 'United States', 1), ('ZZ', 'Old', None)]
    again = post('seed/apply', repository='shop', side=DST, label='mirrordb', typed='mirrordb')['data']
    assert again['counts'] == [] and 'already holds' in again['note']                                              # applying twice changes nothing


def test_sync_deletes_only_after_it_is_confirmed_and_a_bad_file_or_state_is_refused(world, monkeypatch):
    post, _held, _s, t, repo = world
    post('seed/export', repository='shop', side=SRC, label='shopdb', tables=[{'table': 'countries', 'key': ['code']}], commit=True, message='seed')
    want = dict(repository='shop', side=DST, label='mirrordb', typed='mirrordb', mode='sync')
    assert 'delete 1 row' in post('seed/apply', **want)['errormsg'] and t.execute('SELECT COUNT(*) FROM countries').fetchone()[0] == 3
    done = post('seed/apply', **want, confirm_delete=True)['data']
    assert done['counts'][0]['deleted'] == 1 and sorted(r[0] for r in t.execute('SELECT code FROM countries').fetchall()) == ['CA', 'MX', 'US']
    path = repo / 'seed/_/countries.jsonl'
    path.write_text(path.read_text(encoding='utf-8') + '{"code": "TOOLONG", "name": "x", "rate": 1}\n', encoding='utf-8')
    assert 'do not fit the table' in post('seed/apply', **want, confirm_delete=True)['errormsg']
    path.write_text('garbage\n', encoding='utf-8')
    assert 'not valid JSON' in post('seed/plan', repository='shop', side=DST)['errormsg']
    assert post('seed/list', repository='shop')['data']['items'][0]['problem']
    assert 'is not a branch' in post('seed/plan', repository='shop', side=DST, state='nope')['errormsg']
    good = post('seed/plan', repository='shop', side=DST, state='main', mode='upsert')['data']['tables'][0]                  # the committed state, not the edited working copy
    assert good['insert'] == 0 and good['left_alone'] == 0


def test_a_commit_that_is_not_confirmed_is_unknown_and_not_retried(world, monkeypatch):
    post, _held, s, t, _repo = world
    post('seed/export', repository='shop', side=SRC, label='shopdb', tables=[{'table': 'countries', 'key': ['code']}], commit=True, message='seed')
    real = CopyEndpoint.end

    def end(self, action):
        if action == 'commit' and self.connection is t:
            raise RuntimeError('link lost')
        return real(self, action)
    monkeypatch.setattr(CopyEndpoint, 'end', end)
    got = post('seed/apply', repository='shop', side=DST, label='mirrordb', typed='mirrordb', mode='sync', confirm_delete=True)['data']
    assert got['outcome'] == 'unknown' and 'will not' in got['note']
