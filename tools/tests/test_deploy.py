"""Deploy (docs/DATA_DEVELOPER.md DD-DEP-01 to 05): safeguards, receipts, rollback and unknown outcomes. The execution is real SQLite."""
import sqlite3
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import deploy, source_control as sc, source_routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint


def endpoint(path):
    conn = sqlite3.connect(path, isolation_level=None)
    conn.execute('BEGIN')
    return CopyEndpoint(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK'), conn


def step(sql, action='create', name='t', destructive=False):
    return {'action': action, 'kind': 'table', 'name': name, 'path': 'structure/_/table/%s.sql' % name, 'statement': sql, 'destructive': destructive}


def tables(path):
    c = sqlite3.connect(path)
    try:
        return sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
    finally:
        c.close()


def test_all_steps_run_in_one_transaction_and_a_failure_rolls_everything_back(tmp_path):
    path = str(tmp_path / 'a.db')
    ep, conn = endpoint(path)
    ran = deploy.execute(ep, [step('CREATE TABLE a (i int)', name='a'), step('CREATE TABLE b (i int)', name='b')], True)
    assert ran['outcome'] == 'ok' and [s['state'] for s in ran['steps']] == ['applied', 'applied'] and tables(path) == ['a', 'b']
    conn.close()
    ep, conn = endpoint(path)
    ran = deploy.execute(ep, [step('CREATE TABLE c (i int)', name='c'), step('CREATE TABLE a (i int)', name='a'), step('CREATE TABLE d (i int)', name='d')], True)
    assert ran['outcome'] == 'failed' and [s['state'] for s in ran['steps']] == ['rolled_back', 'failed', 'not_run'] and 'already exists' in ran['steps'][1]['error']
    conn.close()
    assert tables(path) == ['a', 'b']                                                   # c was rolled back: nothing half-done


def test_without_a_transaction_a_failure_stops_and_says_what_stays_applied(tmp_path):
    path = str(tmp_path / 'b.db')
    conn = sqlite3.connect(path, isolation_level=None)
    ran = deploy.execute(CopyEndpoint(conn, paramstyle='qmark', quote='"'), [step('CREATE TABLE a (i int)', name='a'), step('NOT SQL', name='x'), step('CREATE TABLE z (i int)', name='z')], False)
    conn.close()
    assert ran['outcome'] == 'failed' and [s['state'] for s in ran['steps']] == ['applied', 'failed', 'not_run'] and tables(path) == ['a']


class Lost:
    """A connection that goes away: what happened to the statement, or the commit, cannot be known."""
    def __init__(self, when):
        self.when, self.n = when, 0

    def cursor(self):
        return self

    def execute(self, sql):
        self.n += 1
        if self.when == 'statement' and self.n == 2:
            err = type('OperationalError', (Exception,), {})
            raise err('Lost connection to server during query')

    def close(self):
        pass

    def commit(self):
        if self.when == 'commit':
            err = type('OperationalError', (Exception,), {})
            raise err('server closed the connection unexpectedly')

    def rollback(self):
        pass


def test_an_outcome_that_cannot_be_confirmed_is_unknown_and_nothing_retries():
    first = CopyEndpoint(Lost('statement'), paramstyle='qmark', quote='"')
    ran = deploy.execute(first, [step('A', name='a'), step('B', name='b'), step('C', name='c')], False)
    assert ran['outcome'] == 'unknown' and [s['state'] for s in ran['steps']] == ['applied', 'unknown', 'not_run'] and first.connection.n == 2     # no third attempt, no retry
    second = CopyEndpoint(Lost('commit'), paramstyle='qmark', quote='"')
    ran = deploy.execute(second, [step('A', name='a'), step('B', name='b')], True)
    assert ran['outcome'] == 'unknown' and {s['state'] for s in ran['steps']} == {'unknown'}
    note = deploy.receipt('postgresql', 't', [step('A')], {'outcome': 'unknown', 'steps': [{'n': 1, 'state': 'unknown', 'error': ''}]}, [], {}, 0, 'ann')['note']
    assert 'has not retried and will not' in note


def test_the_plan_is_checked_before_anything_runs():
    drop = {**step('DROP TABLE old', 'drop', 'old', True)}
    made = {'review': 0, 'steps': [step('CREATE TABLE n (i int)', name='n'), drop]}
    assert [s['name'] for s in deploy.check_plan(made, False, [], 'prod', 'prod')] == ['n']                    # drops only when asked
    with pytest.raises(deploy.DeployRefused, match='Type the name'):
        deploy.check_plan(made, False, [], 'prd', 'prod')
    with pytest.raises(deploy.DeployRefused, match='Acknowledge each destructive'):
        deploy.check_plan(made, True, [], 'prod', 'prod')
    assert len(deploy.check_plan(made, True, [drop['path']], 'prod', 'prod')) == 2
    with pytest.raises(deploy.DeployRefused, match='need a decision'):
        deploy.check_plan({**made, 'review': 1}, False, [], 'prod', 'prod')
    with pytest.raises(deploy.DeployRefused, match='nothing to run'):
        deploy.check_plan({'review': 0, 'steps': []}, False, [], 'prod', 'prod')


def obj(kind, path, ddl):
    return {'id': kind + '-' + '.'.join(path), 'kind': kind, 'qualifiedName': '.'.join(path), 'displayName': path[-1], 'native': {'path': path, 'ddl': ddl}}


def test_the_route_runs_safeguards_deploys_for_real_and_keeps_a_receipt(tmp_path, monkeypatch):
    held = {'dd.source.write', 'dd.deploy.production'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_STRUCTURE_REPOSITORIES', str(tmp_path / 'repos'))
    db = str(tmp_path / 'target.db')
    sqlite3.connect(db).close()
    desired = {'revision': 'want', 'objects': [obj('table', ['users'], 'CREATE TABLE users (id integer)'), obj('table', ['orders'], 'CREATE TABLE orders (id integer)')]}
    state = {'value': desired}
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('sqlite', state['value'], []))

    def real_run(app, uid, side, engine, steps):
        ep, conn = endpoint(db)
        try:
            return deploy.execute(ep, steps, True)
        finally:
            conn.close()
    monkeypatch.setattr(source_routes, 'run_on_target', real_run)
    app = Flask('t')
    source_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/source/' + action, json=body)  # noqa: E731
    post('create', repository='shop')
    post('export', repository='shop', side={}, commit=True, message='desired')
    state['value'] = {'revision': 'now', 'objects': [obj('table', ['legacy'], 'CREATE TABLE legacy (a int)'), obj('table', ['users'], 'CREATE TABLE users (id integer)')]}
    preview = post('migration', repository='shop', side={}, name='p').get_json()['data']
    assert preview['revision'] == 'now' and preview['creates'] == 1 and preview['drops'] == 1
    ask = dict(repository='shop', side={}, label='Shop DB', typed='Shop DB', expected_revision='now')
    assert post('deploy', **{**ask, 'expected_revision': 'old'}).get_json()['errormsg'].startswith('Stopped at step 3')            # the database moved on
    assert 'Type the name' in post('deploy', **{**ask, 'typed': 'shop'}).get_json()['errormsg']
    assert 'Acknowledge' in post('deploy', **ask, include_drops=True).get_json()['errormsg']
    held.discard('dd.deploy.production')
    assert post('deploy', **ask).status_code == 403
    held.add('dd.deploy.production')
    assert tables(db) == []                                                                                                     # nothing ran so far
    done = post('deploy', **ask, reason='after hours').get_json()['data']
    receipt = done['receipt']
    assert receipt['outcome'] == 'ok' and [s['state'] for s in receipt['steps']] == ['applied'] and tables(db) == ['orders']      # creates only: drops were not asked for
    assert [g['state'] for g in receipt['safeguards']] == ['not_checked', 'ok', 'ok'] and 'after hours' in receipt['safeguards'][0]['detail']
    assert receipt['snapshot'] == {} and receipt['transactional'] is True
    listed = post('deploys', repository='shop').get_json()['data']['items']
    assert listed[0]['outcome'] == 'ok' and post('deploys', repository='shop', id=receipt['id']).get_json()['data']['steps'][0]['statement'].startswith('CREATE TABLE orders')
    # a destructive step runs only when asked and acknowledged; it is in the receipt with the structure it removed
    state['value'] = {'revision': 'now2', 'objects': [obj('table', ['legacy'], 'CREATE TABLE legacy (a int)'), obj('table', ['users'], 'CREATE TABLE users (id integer)'), obj('table', ['orders'], 'CREATE TABLE orders (id integer)')]}
    sqlite3.connect(db).execute('CREATE TABLE legacy (a int)').connection.close()
    path = post('migration', repository='shop', side={}, name='q').get_json()['data']['steps'][0]['path']
    second = post('deploy', repository='shop', side={}, label='Shop DB', typed='Shop DB', expected_revision='now2', include_drops=True, acknowledged=[path]).get_json()['data']['receipt']
    assert second['outcome'] == 'ok' and second['steps'][0]['destructive'] is True and 'legacy' in second['snapshot'][path] and 'legacy' not in tables(db)
