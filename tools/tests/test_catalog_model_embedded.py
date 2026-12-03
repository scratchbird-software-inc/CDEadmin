"""Neutral catalog model for SQLite and DuckDB, from real provider captures."""
import sqlite3
from contextlib import closing

import pytest

import test_cdeadmin_relational_providers  # noqa: F401
from pgadmin.cdeadmin.workspace import catalog_model
from pgadmin.cdeadmin.workspace.catalog_model_embedded import build_tables

PROV = {'endpoint_id': 'e', 'database_target_id': 't'}

SQLITE_SQL = '''
CREATE TABLE cust(id INTEGER PRIMARY KEY, email TEXT UNIQUE, n TEXT NOT NULL DEFAULT 'x y');
CREATE TABLE line(a INTEGER, b INTEGER, PRIMARY KEY(a,b));
CREATE TABLE ord(id INTEGER PRIMARY KEY,
  cid INTEGER REFERENCES cust(id) ON DELETE CASCADE ON UPDATE SET NULL,
  la INTEGER, lb INTEGER, d TEXT DEFAULT CURRENT_TIMESTAMP, ghost INTEGER,
  FOREIGN KEY(la,lb) REFERENCES line(a,b));
CREATE UNIQUE INDEX ux ON ord(d);
CREATE INDEX ix ON ord(cid,d);
CREATE VIEW v AS SELECT * FROM cust;
'''


def sqlite_items(tmp_path, extra=''):
    from pgadmin.cdeadmin.providers.sqlite.provider import _resources
    path = tmp_path / 'm.db'
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(SQLITE_SQL + extra)
        return _resources(connection, {})


def by_name(tables):
    return {t['name']: t for t in tables}


def test_sqlite_real_capture(tmp_path):
    tables, warnings = build_tables('sqlite', sqlite_items(tmp_path), PROV)
    t = by_name(tables)
    assert set(t) == {'cust', 'line', 'ord', 'v'} and warnings == []
    assert {x['schema'] for x in tables} == {'main'}
    assert t['v']['kind'] == 'view' and t['cust']['kind'] == 'table'
    cust = {f['name']: f for f in t['cust']['fields']}
    assert [f['name'] for f in t['cust']['fields']] == ['id', 'email', 'n']
    assert cust['id']['pk'] and not cust['email']['pk']
    assert cust['email']['unique'] and not cust['id']['unique']
    assert cust['n']['default'] == "'x y'" and cust['n']['nullable'] is False
    assert cust['n']['datatype'] == 'TEXT'
    assert [f['pk'] for f in t['line']['fields']] == [True, True]
    order = {f['name']: f for f in t['ord']['fields']}
    assert order['d']['default'] == 'CURRENT_TIMESTAMP' and order['d']['unique']
    assert order['cid']['references'] == 'cust.id' and order['la']['references'] == ''
    assert t['ord']['foreign_keys'] == [
        {'name': 'fk_ord_0', 'columns': ['la', 'lb'], 'ref_table': 'line',
         'ref_columns': ['a', 'b'], 'on_delete': 'NO ACTION', 'on_update': 'NO ACTION'},
        {'name': 'fk_ord_1', 'columns': ['cid'], 'ref_table': 'cust',
         'ref_columns': ['id'], 'on_delete': 'CASCADE', 'on_update': 'SET NULL'}]
    assert t['ord']['indexes'] == [{'name': 'ix', 'columns': ['cid', 'd'], 'unique': False},
                                   {'name': 'ux', 'columns': ['d'], 'unique': True}]
    assert t['v']['foreign_keys'] == [] and not any(f['pk'] for f in t['v']['fields'])


def test_sqlite_fk_target_outside_capture_warns(tmp_path):
    items = [r for r in sqlite_items(tmp_path) if r['display_path'][-2:-1] != ['cust']
             and r['display_path'] != ['main', 'cust']]
    tables, warnings = build_tables('sqlite', items, PROV)
    assert by_name(tables)['ord']['foreign_keys'][0]['name'] == 'fk_ord_0'
    assert len(by_name(tables)['ord']['foreign_keys']) == 1
    assert len(warnings) == 1 and 'fk_ord_1' in warnings[0]


def test_dispatcher_orders_and_is_deterministic(tmp_path):
    items = sqlite_items(tmp_path)
    one = catalog_model.build_model('sqlite', items, PROV)
    two = catalog_model.build_model('sqlite', list(reversed(items)), PROV)
    assert one == two and one['engine'] == 'sqlite'
    assert [t['name'] for t in one['tables']] == ['cust', 'line', 'ord', 'v']


def test_duckdb_real_capture():
    duckdb = pytest.importorskip('duckdb')
    from pgadmin.cdeadmin.providers.duckdb.catalog import capture
    c = duckdb.connect(':memory:')
    c.execute("CREATE TABLE cust(id INTEGER PRIMARY KEY, email VARCHAR UNIQUE, n VARCHAR NOT NULL DEFAULT 'x y')")
    c.execute('CREATE TABLE line(a INTEGER, b INTEGER, PRIMARY KEY(a,b))')
    c.execute('CREATE TABLE ord(id INTEGER PRIMARY KEY, cid INTEGER REFERENCES cust(id), la INTEGER, '
              'lb INTEGER, d TIMESTAMP DEFAULT now(), FOREIGN KEY(la,lb) REFERENCES line(a,b))')
    c.execute('CREATE UNIQUE INDEX ux ON ord(d)')
    c.execute('CREATE INDEX ix ON ord(cid,d)')
    c.execute('CREATE VIEW v AS SELECT * FROM cust')
    items = capture(c)['resources']
    result = catalog_model.build_model('duckdb', items, PROV)
    assert result['warnings'] == []
    t = by_name(result['tables'])
    assert set(t) == {'cust', 'line', 'ord', 'v'}
    assert {x['schema'] for x in result['tables']} == {'main'}
    assert t['v']['kind'] == 'view'
    cust = {f['name']: f for f in t['cust']['fields']}
    assert cust['id']['pk'] and cust['email']['unique'] and cust['n']['default'] == "'x y'"
    assert cust['n']['nullable'] is False and cust['n']['datatype'] == 'VARCHAR'
    assert [f['pk'] for f in t['line']['fields']] == [True, True]
    assert [(k['columns'], k['ref_table'], k['ref_columns'], k['on_delete']) for k in t['ord']['foreign_keys']] == [
        (['cid'], 'cust', ['id'], 'NO ACTION'), (['la', 'lb'], 'line', ['a', 'b'], 'NO ACTION')]
    assert {f['name']: f['references'] for f in t['ord']['fields']}['cid'] == ''  # foreign keys are carried only in foreign_keys (catalog_model.build_model)
    assert t['ord']['indexes'] == [{'name': 'ix', 'columns': ['cid', 'd'], 'unique': False},
                                   {'name': 'ux', 'columns': ['d'], 'unique': True}]
    assert {f['name']: f for f in t['ord']['fields']}['d']['unique']


def test_duckdb_attached_catalogs_and_missing_target():
    duckdb = pytest.importorskip('duckdb')
    from pgadmin.cdeadmin.providers.duckdb.catalog import capture
    c = duckdb.connect(':memory:')
    c.execute('CREATE SCHEMA s')
    c.execute('CREATE TABLE s.p(id INTEGER PRIMARY KEY)')
    c.execute('CREATE TABLE s.c(id INTEGER, pid INTEGER REFERENCES s.p(id))')
    items = capture(c)['resources']
    tables, warnings = build_tables('duckdb', items, PROV)
    assert {(t['schema'], t['name']) for t in tables} == {('s', 'p'), ('s', 'c')}
    tables, warnings = build_tables('duckdb', [r for r in items if r['display_path'][-1] != 'p'], PROV)
    assert by_name(tables)['c']['foreign_keys'] == [] and len(warnings) == 1


def test_rejects_other_engine():
    with pytest.raises(ValueError):
        build_tables('mysql', [], PROV)
