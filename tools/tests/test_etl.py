"""ETL pipelines (docs/DATA_DEVELOPER.md DD-ETL, DD-D25): the transformations, the definition checks, the store, and real SQLite-to-SQLite runs."""
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import etl, etl_routes, etl_store, host, routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint

SIDE = {'side': {'sid': 1, 'database_target_id': 'd', 'schema': None}, 'label': 'shopdb'}
COLS = ['id', 'name', 'qty', 'price']
ROWS = [[1, 'ann ', 2, '10.50'], [2, 'bob', 0, '3'], [3, None, 5, '2'], [4, 'cy', 1, 'x']]


def no_load(_spec):
    raise AssertionError('no other table here')


def test_filter_project_map_sort_and_what_a_bad_row_does():
    steps = [{'op': 'filter', 'match': 'all', 'conditions': [{'column': 'qty', 'cmp': '>', 'value': 0}]},
             {'op': 'map', 'outputs': [{'name': 'who', 'expr': {'fn': 'upper', 'args': [{'fn': 'trim', 'args': [{'fn': 'coalesce', 'args': [{'col': 'name'}, {'const': 'nobody'}]}]}]}},
                                       {'name': 'total', 'expr': {'fn': 'mul', 'args': [{'col': 'qty'}, {'col': 'price'}]}}]},
             {'op': 'project', 'columns': ['who', 'total']}, {'op': 'sort', 'by': [{'column': 'total', 'desc': True}]}]
    got = etl.apply_steps(COLS, ROWS, steps, no_load, 'skip')
    assert got['columns'] == ['who', 'total'] and got['rows'] == [['ANN', Decimal('21.00')], ['NOBODY', Decimal('10')]]
    assert got['rejected_count'] == 1 and got['rejected'][0]['row'] == 4 and got['rejected'][0]['step'] == 2 and 'x' not in got['rejected'][0]['reason'].replace('not a number', '')   # never the value
    assert got['counts'] == [3, 2, 2, 2]
    with pytest.raises(etl.PipelineRefused, match='Row 4 was rejected at step 2'):
        etl.apply_steps(COLS, ROWS, steps, no_load, 'stop')
    div = [{'op': 'map', 'outputs': [{'name': 'r', 'expr': {'fn': 'div', 'args': [{'col': 'price'}, {'col': 'qty'}]}}]}]
    assert etl.apply_steps(COLS, [ROWS[1]], div, no_load, 'skip')['rejected'][0]['reason'] == 'Division by zero.'


def test_filter_comparisons_follow_sql_for_nothing_and_any_all_in_and_text():
    f = lambda cond, match='all': etl.apply_steps(COLS, ROWS[:3], [{'op': 'filter', 'match': match, 'conditions': cond}], no_load, 'skip')['rows']  # noqa: E731
    assert [r[0] for r in f([{'column': 'name', 'cmp': '=', 'value': 'bob'}])] == [2] and f([{'column': 'name', 'cmp': '!=', 'value': 'bob'}]) == [ROWS[0]]       # nothing is not "not bob"
    assert [r[0] for r in f([{'column': 'name', 'cmp': 'is_null'}])] == [3] and [r[0] for r in f([{'column': 'id', 'cmp': 'in', 'value': [1, '3']}])] == [1, 3]
    assert [r[0] for r in f([{'column': 'id', 'cmp': '=', 'value': 1}, {'column': 'qty', 'cmp': '=', 'value': 0}], 'any')] == [1, 2] and f([{'column': 'id', 'cmp': '=', 'value': 1}, {'column': 'qty', 'cmp': '=', 'value': 0}]) == []
    assert [r[0] for r in f([{'column': 'name', 'cmp': 'starts_with', 'value': 'an'}])] == [1] and [r[0] for r in f([{'column': 'qty', 'cmp': '>=', 'value': '2'}])] == [1, 3] and [r[0] for r in f([{'column': 'price', 'cmp': '>=', 'value': '3'}])] == [2]        # text compares as text; numbers as numbers


def test_aggregate_join_lookup_and_union():
    orders = [['a', 1, 5], ['a', 2, 7], ['b', 1, 1], ['c', None, 4]]
    agg = etl.apply_steps(['cust', 'item', 'n'], orders, [{'op': 'aggregate', 'group_by': ['cust'], 'measures': [{'name': 'rows', 'fn': 'count'}, {'name': 'items', 'fn': 'count', 'column': 'item'}, {'name': 'sum', 'fn': 'sum', 'column': 'n'}, {'name': 'hi', 'fn': 'max', 'column': 'n'}, {'name': 'avg', 'fn': 'avg', 'column': 'n'}]}], no_load, 'stop')
    assert agg['rows'] == [['a', 2, 2, Decimal(12), 7, Decimal(6)], ['b', 1, 1, Decimal(1), 1, Decimal(1)], ['c', 1, 0, Decimal(4), 4, Decimal(4)]]
    other = SIDE | {'table': 'items'}
    load = lambda spec: (['item', 'title'], [[1, 'pen'], [2, 'ink']])  # noqa: E731
    inner = etl.apply_steps(['cust', 'item', 'n'], orders, [{'op': 'join', 'kind': 'inner', 'with_': other, 'on': [{'left': 'item', 'right': 'item'}], 'take': ['title']}], load, 'stop')
    assert inner['rows'] == [['a', 1, 5, 'pen'], ['a', 2, 7, 'ink'], ['b', 1, 1, 'pen']]                          # a missing key matches nothing
    left = etl.apply_steps(['cust', 'item', 'n'], orders, [{'op': 'join', 'kind': 'left', 'with_': other, 'on': [{'left': 'item', 'right': 'item'}], 'take': ['title']}], load, 'stop')
    assert left['rows'][-1] == ['c', None, 4, None] and len(left['rows']) == 4
    union = etl.apply_steps(['item', 'title'], [[9, 'z']], [{'op': 'union', 'with_': other}], load, 'stop')
    assert union['rows'] == [[9, 'z'], [1, 'pen'], [2, 'ink']]
    with pytest.raises(etl.PipelineRefused, match='same columns'):
        etl.apply_steps(['a'], [[1]], [{'op': 'union', 'with_': other}], load, 'stop')


def test_the_definition_is_checked_and_nothing_unknown_is_kept():
    good = {'name': 'p', 'source': SIDE | {'table': 's'}, 'target': SIDE | {'table': 't', 'mode': 'replace'}, 'steps': [{'op': 'sort', 'by': [{'column': 'a'}], 'junk': 1}], 'junk': 2}
    d = etl.validate(good)
    assert d['target']['mode'] == 'replace' and etl.idempotent(d) and 'junk' not in d and 'junk' not in d['steps'][0] and d['on_error'] == 'stop' and not etl.idempotent(etl.validate({**good, 'target': SIDE | {'table': 't'}}))
    for bad, why in [({**good, 'steps': [{'op': 'shell'}]}, 'Step 1'), ({**good, 'name': ''}, 'pipeline name'), ({**good, 'source': {'table': 's'}}, 'connected database'),
                     ({**good, 'steps': [{'op': 'map', 'outputs': [{'name': 'x', 'expr': {'fn': 'eval', 'args': []}}]}]}, 'functions'), ({**good, 'steps': [{'op': 'filter', 'conditions': [{'column': 'a', 'cmp': 'like'}]}]}, 'compares with'),
                     ({**good, 'steps': [{'op': 'sort', 'by': []}] * 21}, 'at most 20'), ({**good, 'steps': [{'op': 'map', 'outputs': [{'name': 'x', 'expr': {'fn': 'cast', 'args': [{'col': 'a'}], 'to': 'blob'}}]}]}, 'cast converts')]:
        with pytest.raises(etl.PipelineRefused, match=why):
            etl.validate(bad)


def test_the_output_is_fitted_to_the_target_and_refused_where_it_cannot_be():
    target = [{'name': 'ID', 'type': 'integer', 'nullable': False}, {'name': 'Label', 'type': 'varchar(5)', 'nullable': True}, {'name': 'extra', 'type': 'text', 'nullable': False}]
    got = etl.fit_target(['id', 'label'], [[1, 'ok'], [2, 'toolong'], ['x', 'a']], target, 'skip')
    assert got['columns'] == ['ID', 'Label'] and got['rows'] == [[1, 'ok']] and got['rejected_count'] == 2 and got['missing_required'] == ['extra']
    with pytest.raises(etl.PipelineRefused, match='no column nope'):
        etl.fit_target(['nope'], [], target, 'stop')
    with pytest.raises(etl.PipelineRefused, match='Output row 2'):
        etl.fit_target(['id', 'label'], [[1, 'ok'], [2, 'toolong']], target, 'stop')


def test_the_store_keeps_runs_blocks_a_second_and_an_unknown_one(tmp_path):
    s = etl_store.PipelineStore(tmp_path / 'p.fdb')
    d = etl.validate({'name': 'p', 'source': SIDE | {'table': 's'}, 'target': SIDE | {'table': 't'}, 'steps': []})
    made = s.save(7, d)
    assert made['version'] == 1 and s.save(7, d, made['id'])['version'] == 2 and s.pipeline(7, made['id'])['definition']['name'] == 'p' and s.pipeline(8, made['id']) is None
    with pytest.raises(etl_store.StoreRefused, match='already have'):
        s.save(7, d)
    lin = {'sources': [], 'target': {}}
    run = s.start_run(7, made['id'], 2, False, lin)
    with pytest.raises(etl_store.StoreRefused, match='already has a run going'):
        s.start_run(7, made['id'], 2, False, lin)
    with pytest.raises(etl_store.StoreRefused, match='cannot be deleted'):
        s.delete(7, made['id'])
    assert s.settle_stale(7, now=1e12) == 1 and s.runs(7, made['id'])[0]['state'] == 'unknown'                      # the process went away: unknown, not failed
    with pytest.raises(etl_store.StoreRefused, match='unknown outcome'):
        s.start_run(7, made['id'], 2, False, lin)
    assert s.acknowledge_unknown(8, run, 'x') is False and s.acknowledge_unknown(7, run, 'ann') and s.runs(7, made['id'])[0]['detail']['settled_by'] == 'ann'
    ok = s.start_run(7, made['id'], 2, True, lin)
    s.finish_run(7, ok, 'done', 3, 3, 0, {})
    assert [r['state'] for r in s.runs(7, made['id'])] == ['done', 'failed'] and s.pipelines(7)[0]['last_state'] == 'done' and s.delete(7, made['id']) and s.pipelines(7) == []
    s.close()


@pytest.fixture
def world(tmp_path, monkeypatch):
    held = {'dd.etl.run'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_ETL_STORE_PATH', str(tmp_path / 'p.fdb'))
    etl_store._shared = None
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    s.execute('CREATE TABLE sales (id integer not null, who varchar(20), qty integer, price numeric(8,2))')
    s.executemany('INSERT INTO sales VALUES (?,?,?,?)', [(1, ' ann', 2, '10.5'), (2, 'bob', 0, '3'), (3, 'cy', 4, '2'), (4, 'dee', 1, 'x')])
    t.execute('CREATE TABLE report (who varchar(20) not null, total decimal(10,2))')
    t.execute('INSERT INTO report VALUES (?, ?)', ('old', 1))
    conns = {'s': s, 't': t}
    log = []

    @contextmanager
    def fake_open(provider, route, engine, schema, *, writing):
        c = conns[provider]
        c.execute('BEGIN')
        ep = CopyEndpoint(c, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        log.append(('open', provider, writing))
        yield ep
        if c.in_transaction:
            c.execute('ROLLBACK')

    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: (side['database_target_id'], {}, 'sqlite', None))
    monkeypatch.setattr(host, 'open_side', fake_open)
    app = Flask('t')
    etl_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/etl/' + action, json=body).get_json()  # noqa: E731
    yield post, held, s, t
    if etl_store._shared is not None:
        etl_store._shared.close()                                                    # the Firebird file is closed before its folder goes
        etl_store._shared = None
    s.close()
    t.close()


def definition(mode='replace', on_error='skip'):
    return {'name': 'sales to report', 'on_error': on_error,
            'source': {'side': {'sid': 1, 'database_target_id': 's'}, 'label': 'shopdb', 'table': 'sales'},
            'steps': [{'op': 'filter', 'match': 'all', 'conditions': [{'column': 'qty', 'cmp': '>', 'value': 0}]},
                      {'op': 'map', 'outputs': [{'name': 'who2', 'expr': {'fn': 'trim', 'args': [{'col': 'who'}]}}, {'name': 'total', 'expr': {'fn': 'mul', 'args': [{'col': 'qty'}, {'col': 'price'}]}}]},
                      {'op': 'project', 'columns': ['who2', 'total']}, {'op': 'map', 'outputs': [{'name': 'who', 'expr': {'col': 'who2'}}]}, {'op': 'project', 'columns': ['who', 'total']}],
            'target': {'side': {'sid': 1, 'database_target_id': 't'}, 'label': 'reportdb', 'table': 'report', 'mode': mode}}


def test_preview_shows_rows_and_rejections_and_writes_nothing(world):
    post, _held, _s, t = world
    got = post('preview', definition=definition(on_error='stop'))['data']                       # a preview skips so every rejection shows
    assert got['columns'] == ['who', 'total'] and got['rows'] == [['ann', '21.0'], ['cy', '8']] and got['rows_read'] == 4 and got['rejected_count'] == 1 and got['idempotent'] is True
    assert t.execute('SELECT COUNT(*) FROM report').fetchone()[0] == 1


def test_a_run_replaces_records_lineage_and_is_safe_to_repeat(world):
    post, held, _s, t = world
    saved = post('save', definition=definition())['data']
    one = lambda **kw: post('run', id=saved['id'], typed='reportdb', confirm_replace=True, **kw)  # noqa: E731
    assert 'permission' not in str(post('pipelines')) and post('pipelines')['data']['can_run'] is True
    assert 'Type the name' in post('run', id=saved['id'], typed='nope', confirm_replace=True)['errormsg'] and 'replaces every row' in post('run', id=saved['id'], typed='reportdb')['errormsg']
    held.clear()
    assert 'permission' in one()['errormsg']
    held.add('dd.etl.run')
    got = one()['data']
    assert got['state'] == 'done' and got['rows_read'] == 4 and got['rows_written'] == 2 and got['rows_rejected'] == 1 and got['idempotent'] is True
    assert got['lineage'] == {'sources': [{'database': 'shopdb', 'table': 'sales'}], 'target': {'database': 'reportdb', 'table': 'report'}, 'mode': 'replace'}
    assert sorted(t.execute('SELECT who, total FROM report').fetchall()) == [('ann', 21), ('cy', 8)]
    again = one()['data']                                                            # a rerun gives the same table
    assert again['state'] == 'done' and sorted(t.execute('SELECT who FROM report').fetchall()) == [('ann',), ('cy',)]
    runs = post('runs', id=saved['id'])['data']['items']
    assert [r['state'] for r in runs] == ['done', 'done'] and runs[0]['rows_written'] == 2


def test_an_append_says_it_is_not_safe_to_repeat_and_a_failed_run_changes_nothing(world):
    post, _held, _s, t = world
    saved = post('save', definition=definition('append', 'stop'))['data']
    stop = post('run', id=saved['id'], typed='reportdb')
    assert 'Row 4 was rejected' in stop['errormsg'] and t.execute('SELECT COUNT(*) FROM report').fetchone()[0] == 1 and post('runs', id=saved['id'])['data']['items'] == []        # nothing known was refused before a record
    saved2 = post('save', definition={**definition('append', 'skip'), 'name': 'second'})['data']
    t.execute('CREATE UNIQUE INDEX one ON report(who)')
    got = post('run', id=saved2['id'], typed='reportdb')['data']
    assert got['state'] == 'done' and 'running it again adds the rows again' in got['note'] and t.execute('SELECT COUNT(*) FROM report').fetchone()[0] == 3
    bad = post('run', id=saved2['id'], typed='reportdb')['data']                      # the unique index now refuses the repeat
    assert bad['state'] == 'failed' and t.execute('SELECT COUNT(*) FROM report').fetchone()[0] == 3 and post('runs', id=saved2['id'])['data']['items'][0]['state'] == 'failed'


def test_a_commit_that_is_not_confirmed_is_unknown_and_blocks_the_next_run(world, monkeypatch):
    post, _held, _s, t = world
    saved = post('save', definition=definition())['data']
    real = CopyEndpoint.end

    def end(self, action):
        if action == 'commit':
            raise RuntimeError('link lost')
        return real(self, action)
    monkeypatch.setattr(CopyEndpoint, 'end', end)
    got = post('run', id=saved['id'], typed='reportdb', confirm_replace=True)['data']
    assert got['state'] == 'unknown' and 'will not' in got['note'] and got['rows_written'] is None
    monkeypatch.setattr(CopyEndpoint, 'end', real)
    refused = post('run', id=saved['id'], typed='reportdb', confirm_replace=True)['errormsg']
    assert 'unknown outcome' in refused
    run = post('runs', id=saved['id'])['data']['items'][0]['id']
    assert post('settle', run=run)['data']['settled'] is True
    assert post('run', id=saved['id'], typed='reportdb', confirm_replace=True)['data']['state'] == 'done'
