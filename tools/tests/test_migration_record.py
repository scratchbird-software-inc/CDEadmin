"""The applied-migration record and running numbered scripts (docs/DATA_DEVELOPER.md DD-GIT-04, 05): parsing, status, drift and real SQLite runs."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import migration_record as mr, source_control as sc, source_routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint

STEPS = [{'action': 'create', 'kind': 'table', 'name': 'public.users', 'path': 'p1', 'statement': 'CREATE TABLE users (id integer);', 'destructive': False, 'note': ''},
         {'action': 'drop', 'kind': 'table', 'name': 'public.old', 'path': 'p2', 'statement': 'DROP TABLE old;', 'destructive': True, 'note': 'Removes the object.'}]
MADE = {'steps': STEPS, 'creates': 1, 'drops': 1, 'review': 0, 'destructive': 1, 'not_written': 0}


def test_a_script_robin_wrote_is_read_back_step_by_step():
    text = sc.script('sqlite', 'first', MADE)
    got = mr.parse_script(text)
    assert [(s['n'], s['action'], s['kind'], s['name'], s['destructive']) for s in got] == [(1, 'create', 'table', 'public.users', False), (2, 'drop', 'table', 'public.old', True)]
    assert got[0]['statement'] == 'CREATE TABLE users (id integer);' and got[1]['statement'] == 'DROP TABLE old;'
    review = sc.script('sqlite', 'r', {**MADE, 'steps': [{**STEPS[0], 'action': 'review', 'statement': '-- decide\n-- +x'}], 'review': 1})
    assert mr.parse_script(review)[0]['action'] == 'review' and mr.parse_script('not a script') == []


def files(*items):
    return [{'number': n, 'file': '%04d_%s.sql' % (n, name), 'name': name, 'checksum': c, 'text': ''} for n, name, c in items]


def rec(n, c, outcome='applied'):
    return {'number': n, 'name': 'x', 'checksum': c, 'applied_at': '2026-12-27 10:00:00', 'applied_by': 'ann', 'outcome': outcome}


def test_status_names_every_difference():
    f = files((1, 'a', 'c1'), (2, 'b', 'c2'), (3, 'c', 'c3'), (4, 'd', 'c4'))
    got = mr.status(f, [rec(1, 'c1'), rec(2, 'OTHER'), rec(9, 'c9'), rec(4, 'c4')], [rec(1, 'c1'), rec(4, 'c4'), rec(7, 'c7')])
    states = {i['number']: i['state'] for i in got['items']}
    assert states == {1: 'applied', 2: 'changed', 3: 'out_of_order', 4: 'applied', 9: 'missing'} and got['next'] == 3 and got['record_exists']
    assert {d['number'] for d in got['drift']} == {2, 7, 9} and 'no matching record' in [d for d in got['drift'] if d['number'] == 2][0]['what']
    fresh = mr.status(f, None, [])
    assert fresh['record_exists'] is False and fresh['next'] == 1 and fresh['drift'] == []
    unknown = mr.status(f[:2], [], [rec(1, 'c1', 'unknown')])
    assert unknown['items'][0]['state'] == 'unknown' and unknown['next'] is None                       # nothing is offered until the person settles it


def make(tmp_path, monkeypatch, held):
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    db = str(tmp_path / 'target.db')
    conn = sqlite3.connect(db, isolation_level=None)
    conn.execute('CREATE TABLE old (a integer)')

    @contextmanager
    def opened(app, uid, side, writing):
        from pgadmin.cdeadmin.data_developer.host import catalog
        if conn.in_transaction:
            conn.execute('ROLLBACK')
        conn.execute('BEGIN')
        ep = CopyEndpoint(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        record = mr.read_record(ep) if any(t['table'] == mr.TABLE for t in catalog(ep, 'sqlite', None)) else None
        if not writing:
            ep.end('rollback')
            yield 'sqlite', ep, record
            return
        try:
            yield 'sqlite', ep, record
        finally:
            if conn.in_transaction:
                conn.execute('ROLLBACK')
    monkeypatch.setattr(source_routes, 'target_state', opened)
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    return post, conn, Path(tmp_path / 'repos' / 'user-1' / 'shop')


def test_run_record_refuse_and_drift_against_a_real_database(tmp_path, monkeypatch):
    held = {'dd.source.write', 'dd.deploy.production'}
    post, conn, repo = make(tmp_path, monkeypatch, held)
    sc.write_migration(repo, 'first', sc.script('sqlite', 'first', {**MADE, 'steps': [STEPS[0]], 'drops': 0, 'destructive': 0}))
    sc.write_migration(repo, 'second', sc.script('sqlite', 'second', {**MADE, 'steps': [{**STEPS[0], 'statement': 'CREATE TABLE pets (n integer);'}, STEPS[1]]}))
    side = {'sid': 1}
    ask = dict(repository='shop', side=side, label='Shop', typed='Shop')
    first = post('migrations/status', repository='shop', side=side).get_json()['data']
    assert first['record_exists'] is False and first['next'] == 1 and 'adds robin_migrations' in first['notes'][0]
    assert 'Type the name' in post('migrations/apply', **{**ask, 'typed': 'x'}).get_json()['errormsg']
    ran = post('migrations/apply', **ask).get_json()['data']
    assert ran['outcome'] == 'ok' and ran['recorded'] and ran['created_record_table'] and ran['number'] == 1 and [s['state'] for s in ran['steps']] == ['applied'] * 3
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('users', 'robin_migrations')").fetchone()[0] == 2
    assert conn.execute('SELECT number, outcome FROM robin_migrations').fetchall() == [(1, 'applied')]
    again = post('migrations/status', repository='shop', side=side).get_json()['data']
    assert [i['state'] for i in again['items']] == ['applied', 'pending'] and again['next'] == 2 and again['drift'] == []
    assert 'never run again' in post('migrations/apply', **ask, number=1).get_json()['errormsg']
    assert 'Acknowledge each destructive step' in post('migrations/apply', **ask).get_json()['errormsg']                          # script 2 drops a table
    held.discard('dd.deploy.production')
    assert post('migrations/apply', **ask, acknowledged=[2]).status_code == 403
    held.add('dd.deploy.production')
    second = post('migrations/apply', **ask, acknowledged=[2]).get_json()['data']
    assert second['outcome'] == 'ok' and not second['created_record_table'] and conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('pets', 'old')").fetchone()[0] == 1
    # drift: someone deletes a row from the target's record behind Studio's back
    conn.execute('DELETE FROM robin_migrations WHERE number = 1')
    drift = post('migrations/status', repository='shop', side=side).get_json()['data']
    assert [d['number'] for d in drift['drift']] == [1] and 'no longer lists it' in drift['drift'][0]['what'] and drift['items'][0]['state'] == 'out_of_order'
    synced = post('migrations/status', repository='shop', side=side, sync=True).get_json()['data']
    assert synced['drift'] == []
    # an edit after it was applied is shown, and the script is not run again
    (repo / 'migrations' / '0002_second.sql').write_text('-- edited\n', encoding='utf-8')
    assert [i['state'] for i in post('migrations/status', repository='shop', side=side).get_json()['data']['items']] == ['out_of_order', 'changed']


def test_a_failing_step_rolls_everything_back_and_a_review_step_is_refused(tmp_path, monkeypatch):
    held = {'dd.source.write', 'dd.deploy.production'}
    post, conn, repo = make(tmp_path, monkeypatch, held)
    sc.write_migration(repo, 'bad', sc.script('sqlite', 'bad', {**MADE, 'steps': [STEPS[0], {**STEPS[0], 'statement': 'CREATE TABLE users (id integer);', 'name': 'public.users2'}], 'drops': 0, 'destructive': 0}))
    ask = dict(repository='shop', side={'sid': 1}, label='Shop', typed='Shop')
    ran = post('migrations/apply', **ask).get_json()['data']
    assert ran['outcome'] == 'failed' and ran['recorded'] is False and 'rolled back' in ran['note']
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('users', 'robin_migrations')").fetchone()[0] == 0           # not even the record table
    again = post('migrations/status', repository='shop', side={'sid': 1}).get_json()['data']
    assert again['items'][0]['state'] == 'pending'
    sc.write_migration(repo, 'review', sc.script('sqlite', 'r', {**MADE, 'steps': [{**STEPS[0], 'action': 'review', 'statement': '-- decide'}], 'review': 1}))
    assert 'needs a decision from you' in post('migrations/apply', **ask, number=2).get_json()['errormsg']
