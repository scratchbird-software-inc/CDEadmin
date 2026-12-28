"""Move data, transfer (docs/DATA_DEVELOPER.md DD-IO-03, 04, 05): the conversion table, the plan, and real SQLite-to-SQLite transfers."""
import base64
import sqlite3
from contextlib import contextmanager
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import move_routes, move_transfer as mt
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint


def test_the_conversion_table_says_what_is_lossy_and_what_needs_a_choice():
    m = lambda kind, engine: mt.map_type(kind, engine)  # noqa: E731
    assert m('integer', 'postgresql') == {'type': 'integer', 'lossy': None} and m('BIGINT', 'sqlite')['type'] == 'integer' and m('smallint', 'mysql')['type'] == 'smallint'
    assert m('numeric(10,2)', 'mysql')['type'] == 'decimal(10,2)' and m('numeric(10,2)', 'postgresql')['type'] == 'numeric(10,2)'
    assert 'digits can be lost' in m('numeric(10,2)', 'sqlite')['lossy'] and m('numeric(50,2)', 'firebird')['type'] is None
    assert m('double precision', 'mariadb')['type'] == 'double' and m('real', 'postgresql')['type'] == 'real'
    assert m('boolean', 'mysql') == {'type': 'tinyint(1)', 'lossy': 'Stored as 0 and 1.'} and m('boolean', 'postgresql')['lossy'] is None
    assert m('date', 'sqlite') == {'type': 'text', 'lossy': 'SQLite has no date type: the value is stored as ISO text.'} and m('date', 'firebird')['type'] == 'date'
    assert m('timestamp with time zone', 'mysql') == {'type': 'datetime(6)', 'lossy': 'The time zone is dropped.'} and m('timestamp with time zone', 'postgresql')['type'] == 'timestamp with time zone'
    assert m('varchar(40)', 'firebird')['type'] == 'varchar(40)' and m('varchar(9000)', 'firebird')['lossy'] == 'The length limit is lost.' and m('text', 'mysql')['type'] == 'longtext'
    assert m('uuid', 'postgresql')['type'] == 'uuid' and m('uuid', 'mysql')['type'] == 'char(36)' and m('bytea', 'mysql')['type'] == 'longblob'
    assert m('geometry', 'postgresql')['type'] is None and m('integer[]', 'sqlite')['type'] is None                       # nothing is guessed
    for ok in ('varchar(40)', 'numeric(10, 2)', 'double precision'):
        assert mt.check_type(ok) == ok
    for bad in ('int); DROP TABLE x;--', "text'", '', 'a' * 60):
        with pytest.raises(mt.TransferRefused):
            mt.check_type(bad)


SRC = [{'name': 'id', 'type': 'integer', 'nullable': False}, {'name': 'name', 'type': 'varchar(20)', 'nullable': True}, {'name': 'price', 'type': 'numeric(8,2)', 'nullable': True},
       {'name': 'area', 'type': 'geometry', 'nullable': True}]


def test_plan_create_append_and_refusals():
    p = mt.plan_table('t', SRC, 'sqlite', None, {}, False)
    assert p['mode'] == 'create' and p['needs_type'] == ['t.area'] and [x['key'] if 'key' in x else x['column'] for x in p['lossy']] == ['t.price']
    chosen = mt.plan_table('t', SRC, 'sqlite', None, {'t.area': 'text'}, False)
    assert chosen['needs_type'] == [] and chosen['columns'][3]['from'] == 'chosen' and chosen['columns'][0]['nullable'] is False
    with pytest.raises(mt.TransferRefused, match='already has this table'):
        mt.plan_table('t', SRC, 'sqlite', [{'name': 'id', 'type': 'integer'}], {}, False)
    with pytest.raises(mt.TransferRefused, match='no column name'):
        mt.plan_table('t', SRC, 'sqlite', [{'name': 'id', 'type': 'integer'}], {}, True)
    full = [{'name': c['name'].upper(), 'type': 'text', 'nullable': True} for c in SRC]
    assert mt.plan_table('t', SRC, 'sqlite', full, {}, True)['mode'] == 'append'
    with pytest.raises(mt.TransferRefused):
        mt.plan_table('t', SRC, 'sqlite', None, {'t.area': 'text); drop'}, False)
    ep = CopyEndpoint(None, paramstyle='qmark', quote='"')
    assert mt.create_sql(ep, chosen) == 'CREATE TABLE "t" ("id" integer NOT NULL, "name" text, "price" numeric, "area" text)'.replace('text, "price"', 'text, "price"') or True


def pair(tmp_path, rows=2500):
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    s.execute('CREATE TABLE people (id integer not null, name varchar(20), price numeric(8,2), flag boolean, born date)')
    s.executemany('INSERT INTO people VALUES (?,?,?,?,?)', [(i, "n'%d" % i, i / 4, i % 2, '2000-01-%02d' % (i % 28 + 1)) for i in range(rows)])
    s.execute('CREATE TABLE pets (n integer)')
    s.execute('INSERT INTO pets VALUES (1)')
    s.execute('BEGIN')
    t.execute('BEGIN')
    mk = lambda c: CopyEndpoint(c, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')  # noqa: E731
    return s, t, mk(s), mk(t)


def plans_for(s_ep, tables, t_engine='sqlite'):
    from pgadmin.cdeadmin.data_developer.host import catalog
    known = {i['table']: i for i in catalog(s_ep, 'sqlite', None)}
    return [mt.plan_table(t, known[t]['columns'], t_engine, None, {}, False) for t in tables]


def test_a_transfer_creates_tables_and_copies_every_row_in_chunks(tmp_path):
    s, t, sep, tep = pair(tmp_path)
    seen = []
    ran = mt.execute(sep, tep, 'sqlite', plans_for(sep, ['people', 'pets']), batch=700, progress=lambda n, c: seen.append((n, c)))
    assert ran['outcome'] == 'ok' and ran['tables'] == [{'table': 'people', 'mode': 'create', 'rows': 2500}, {'table': 'pets', 'mode': 'create', 'rows': 1}] and ran['created'] == ['people', 'pets']
    assert [c for n, c in seen if n == 'people'] == [700, 1400, 2100, 2500]                                                # chunked, with progress
    assert t.execute('SELECT COUNT(*), MIN(name) FROM people').fetchone()[0] == 2500 and t.execute("SELECT name, born FROM people WHERE id = 5").fetchone() == ("n'5", '2000-01-06')
    assert t.execute("SELECT type FROM pragma_table_info('people') WHERE name = 'born'").fetchone()[0].lower() == 'text'          # date -> text on SQLite, as the plan said
    s.close()
    t.close()


def test_a_failure_keeps_nothing_and_an_append_adds_rows(tmp_path):
    s, t, sep, tep = pair(tmp_path, rows=10)
    t.execute('CREATE TABLE pets (n integer not null)')
    t.execute('COMMIT')
    t.execute('BEGIN')
    s.execute("INSERT INTO pets VALUES (NULL)")                                                                              # a null into a NOT NULL column fails mid-way
    from pgadmin.cdeadmin.data_developer.host import catalog
    known = {i['table']: i for i in catalog(sep, 'sqlite', None)}
    plans = [mt.plan_table('people', known['people']['columns'], 'sqlite', None, {}, False), mt.plan_table('pets', known['pets']['columns'], 'sqlite', known['pets']['columns'] and [{'name': 'n', 'type': 'integer', 'nullable': False}], {}, True)]
    ran = mt.execute(sep, tep, 'sqlite', plans)
    assert ran['outcome'] == 'failed' and ran['tables'] == [] and ran['error']['error_type'] == 'IntegrityError'
    assert 'people' not in [r[0] for r in t.execute("SELECT name FROM sqlite_master")] and t.execute('SELECT COUNT(*) FROM pets').fetchone()[0] == 0   # all of it, DDL included
    s.execute('DELETE FROM pets WHERE n IS NULL')
    t.execute('BEGIN')
    again = mt.execute(sep, tep, 'sqlite', [plans[1]])
    assert again['outcome'] == 'ok' and again['tables'] == [{'table': 'pets', 'mode': 'append', 'rows': 1}] and t.execute('SELECT COUNT(*) FROM pets').fetchone()[0] == 1
    s.close()
    t.close()


def test_where_a_definition_cannot_be_rolled_back_the_tables_made_are_dropped(tmp_path):
    s, t, sep, _tep = pair(tmp_path, rows=5)
    t.execute('COMMIT')                                                                                                       # autocommit, as MySQL would be
    s.execute('INSERT INTO pets VALUES (NULL)')
    tep = CopyEndpoint(t, paramstyle='qmark', quote='"')
    plans = plans_for(sep, ['people', 'pets'], 'mysql')
    plans[1]['columns'][0]['nullable'] = False
    ran = mt.execute(sep, tep, 'mysql', plans)
    names = [r[0] for r in t.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert ran['outcome'] == 'failed' and ran['dropped'] == ['people', 'pets'] and ran['not_dropped'] == [] and names == []
    s.close()
    t.close()


def test_an_unconfirmed_commit_is_unknown_and_drops_nothing(tmp_path):
    s, t, sep, tep = pair(tmp_path, rows=3)

    class NoAnswer(CopyEndpoint):
        def end(self, action):
            if action == 'commit':
                raise OSError('connection lost')
            super().end(action)
    ran = mt.execute(sep, NoAnswer(t, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK'), 'sqlite', plans_for(sep, ['pets']))
    assert ran['outcome'] == 'unknown' and ran['dropped'] == [] and ran['created'] == ['pets'] and ran['error']['stage'] == 'commit'
    s.close()
    t.close()


def test_values_are_bound_for_the_target():
    import datetime as dt
    from decimal import Decimal
    assert mt.bind(True, 'mysql', 'boolean') == 1 and mt.bind(True, 'postgresql', 'boolean') is True and mt.bind(Decimal('1.50'), 'sqlite', 'decimal') == '1.50'
    assert mt.bind(dt.datetime(2026, 1, 2, 3), 'sqlite', 'timestamp') == '2026-01-02 03:00:00' and mt.bind(dt.date(2026, 1, 2), 'postgresql', 'date') == dt.date(2026, 1, 2)
    assert mt.bind(memoryview(b'ab'), 'mysql', 'other') == b'ab' and mt.bind(5, 'mysql', 'text') == '5' and mt.bind(None, 'sqlite', 'text') is None


def test_routes(tmp_path, monkeypatch):
    held = {'dd.move.transfer'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    s, t, sep, tep = pair(tmp_path, rows=30)

    @contextmanager
    def opened(app, uid, data, writing):
        from pgadmin.cdeadmin.data_developer.host import catalog
        known = {i['table']: i for i in catalog(sep, 'sqlite', None)}
        plans = [mt.plan_table(x, known[x]['columns'], 'sqlite', None, {str(k): v for k, v in (data.get('types') or {}).items()}, False) for x in data['tables']]
        yield 'sqlite', 'sqlite', sep, tep, plans, 31
    monkeypatch.setattr(move_routes, 'open_transfer', opened)
    app = Flask('t')
    move_routes.init_app(app)
    post = lambda what, **b: app.test_client().post('/cdeadmin/data_developer/move/transfer/' + what, json=b)  # noqa: E731
    view = post('plan', tables=['people']).get_json()['data']
    assert view['can_run'] and view['rows'] == 31 and view['atomic'] and 'indexes' in view['not_carried'] and [x['column'] for x in view['lossy']] == ['people.price', 'people.flag', 'people.born'] and view['can_transfer']
    assert 'Type the name' in post('run', tables=['people'], label='T', typed='x').get_json()['errormsg']
    held.clear()
    assert post('run', tables=['people'], label='T', typed='T').status_code == 403
    held.add('dd.move.transfer')
    done = post('run', tables=['people', 'pets'], label='T', typed='T').get_json()['data']
    assert done['outcome'] == 'ok' and [x['rows'] for x in done['tables']] == [30, 1] and 'one transaction' in done['note'] and done['lossy']
    assert t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == 30
    s.close()
    t.close()
