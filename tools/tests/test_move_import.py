"""Move data, import (docs/DATA_DEVELOPER.md DD-IO-01, DD-IO-05): reading, mapping, conversion, preview and a real SQLite write."""
import base64
import io
import json
import sqlite3
import zipfile
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import move_import as mi, move_routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint

COLUMNS = [{'name': 'id', 'type': 'INTEGER', 'nullable': False}, {'name': 'full_name', 'type': 'varchar(8)', 'nullable': True}, {'name': 'born', 'type': 'DATE', 'nullable': True},
           {'name': 'score', 'type': 'numeric(8,2)', 'nullable': True}, {'name': 'active', 'type': 'boolean', 'nullable': True}]


def b64(text):
    return base64.b64encode(text.encode()).decode()


def test_families_and_conversion():
    assert [mi.family(t)[0] for t in ('INTEGER', 'bigint', 'int(11) unsigned', 'numeric(8,2)', 'double precision', 'DATE', 'timestamp without time zone', 'datetime', 'time', 'boolean', 'varchar(8)', 'text', 'bytea', 'blob')] == \
        ['integer', 'integer', 'integer', 'decimal', 'decimal', 'date', 'timestamp', 'timestamp', 'time', 'boolean', 'text', 'text', 'other', 'other']
    assert mi.convert('42', 'integer', False) == (42, None) and mi.convert('4.0', 'integer', False) == (4, None)
    assert mi.convert('4.5', 'integer', False)[1] == 'Not a whole number.' and mi.convert('abc', 'numeric(8,2)', True)[1] == 'Not a number.'
    assert mi.convert('', 'integer', True) == (None, None) and mi.convert('', 'integer', False)[1] == 'The column does not accept an empty value.'
    assert mi.convert('', 'text', False) == ('', None) and mi.convert('', 'text', True, empty_text_null=True) == (None, None)
    assert mi.convert('Yes', 'boolean', True) == (True, None) and mi.convert('maybe', 'boolean', True)[1] == 'Not a yes or no value.'
    assert mi.convert('31.12.2026', 'date', True) == ('2026-12-31', None) and mi.convert('2026-12-31T10:00:00', 'timestamp', True) == ('2026-12-31 10:00:00', None)
    assert 'longer' in mi.convert('123456789', 'varchar(8)', True)[1] and 'binary' in mi.convert('x', 'bytea', True)[1]
    assert 'maybe' not in mi.convert('maybe', 'boolean', True)[1]                                  # the reason never repeats the value


def test_read_formats_and_refusals():
    csv = mi.read_file(b'id,Full Name\n1,Ann\n2\n', 'csv')
    assert csv['columns'] == ['id', 'Full Name'] and csv['rows'] == [['1', 'Ann'], ['2', None]]                                  # a short row is padded with nothing
    assert mi.read_file('id\tx\n1\t2\n'.encode(), 'tsv')['rows'] == [['1', '2']]
    js = mi.read_file(json.dumps([{'id': 1, 'a': 'x'}, {'id': 2, 'b': True}]).encode(), 'json')
    assert js['columns'] == ['id', 'a', 'b'] and js['rows'] == [[1, 'x', None], [2, None, True]]
    for bad, fmt, text in ((b'[1,2]', 'json', 'list of objects'), (b'not json', 'json', 'not valid JSON'), (b'a,a\n1,2', 'csv', 'different'), (b'\n1,2', 'csv', 'first row'), (b'x', 'pdf', 'format is one of')):
        with pytest.raises(mi.ImportRefused, match=text):
            mi.read_file(bad, fmt)
    with pytest.raises(mi.ImportRefused, match='empty'):
        mi.decode('')
    with pytest.raises(mi.ImportRefused, match='intact'):
        mi.decode('***')
    with pytest.raises(mi.ImportRefused, match='XLSX or ODS'):
        mi.read_file(b'plain', 'xlsx')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('mimetype', 'application/vnd.oasis.opendocument.spreadsheet')
    with pytest.raises(mi.ImportRefused):
        mi.read_file(buf.getvalue(), 'ods')


def test_mapping_is_proposed_by_name_and_conversion_rejects_with_row_and_reason():
    parsed = mi.read_file(b'ID,Full name,Born,Score,Active\n1,Ann,2000-01-02,3.5,yes\nx,Bob,nope,1,maybe\n3,Cy,,,\n', 'csv')
    mapping = mi.suggest_mapping(parsed['columns'], COLUMNS)
    assert mapping == {'id': 'ID', 'full_name': 'Full name', 'born': 'Born', 'score': 'Score', 'active': 'Active'}
    done = mi.prepare(parsed, COLUMNS, mapping)
    assert done['rows'] == [[1, 'Ann', '2000-01-02', mi.Decimal('3.5'), True], [3, 'Cy', None, None, None]] and done['numbers'] == [2, 4]
    assert done['rejected_count'] == 1 and [(r['row'], r['column']) for r in done['rejected']] == [(3, 'id'), (3, 'born'), (3, 'active')]
    assert all('Bob' not in r['reason'] for r in done['rejected'])
    partial = mi.prepare(parsed, COLUMNS, {'id': 'ID', 'full_name': None})
    assert partial['columns'] == ['id'] and partial['unmapped'] == []
    for mapping, text in (({'nope': 'ID'}, 'no column nope'), ({'id': 'zzz'}, 'no column zzz'), ({'id': None}, 'Map at least one'), ({'id': 'ID', 'score': 'ID'}, 'a')):
        if text == 'a':
            assert len(mi.prepare(parsed, COLUMNS, mapping)['columns']) == 2
        else:
            with pytest.raises(mi.ImportRefused, match=text):
                mi.prepare(parsed, COLUMNS, mapping)
    assert mi.prepare(parsed, COLUMNS, {'full_name': 'Full name'})['unmapped'] == ['id']                                       # a NOT NULL column with no source is said


def test_insert_writes_chunks_with_bound_values(tmp_path):
    db = str(tmp_path / 'x.db')
    conn = sqlite3.connect(db, isolation_level=None)
    conn.execute('CREATE TABLE people (id integer not null, name text)')
    conn.execute('BEGIN')
    ep = CopyEndpoint(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
    rows = [[i, "o'brien; DROP TABLE people"] for i in range(1200)]
    assert mi.insert(ep, 'people', ['id', 'name'], rows) == 1200
    ep.end('commit')
    assert conn.execute('SELECT COUNT(*), MAX(name) FROM people').fetchone() == (1200, "o'brien; DROP TABLE people")
    conn.close()


def make_app(tmp_path, monkeypatch, held):
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    db = str(tmp_path / 'target.db')
    c = sqlite3.connect(db)
    c.execute('CREATE TABLE people (id integer not null, name varchar(8), born date)')
    c.commit()
    c.close()
    cols = [{'name': 'id', 'type': 'integer', 'nullable': False}, {'name': 'name', 'type': 'varchar(8)', 'nullable': True}, {'name': 'born', 'type': 'date', 'nullable': True}]
    monkeypatch.setattr(move_routes, 'table_columns', lambda app, uid, side, table: ('sqlite', cols))

    def write(app, uid, side, engine, table, columns, rows):
        conn = sqlite3.connect(db, isolation_level=None)
        conn.execute('BEGIN')
        ep = CopyEndpoint(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        try:
            n = mi.insert(ep, table, columns, rows)
            ep.end('commit')
            return {'outcome': 'ok', 'written': n, 'error': None}
        finally:
            conn.close()
    monkeypatch.setattr(move_routes, 'write_rows', write)
    app = Flask('t')
    move_routes.init_app(app)
    return app.test_client(), db


def test_preview_changes_nothing_and_a_run_writes_what_it_showed(tmp_path, monkeypatch):
    held = {'dd.move.write'}
    client, db = make_app(tmp_path, monkeypatch, held)
    post = lambda action, **body: client.post('/cdeadmin/data_developer/move/import/' + action, json=body)  # noqa: E731
    count = lambda: sqlite3.connect(db).execute('SELECT COUNT(*) FROM people').fetchone()[0]  # noqa: E731
    csv = b64('id,name,born\n1,Ann,2000-01-02\n2,Bob,not a date\n3,Cy,2001-02-03\n')
    ask = dict(side={'sid': 1}, table='people', format='csv', content=csv)
    shown = post('preview', **ask).get_json()['data']
    assert shown['will_write'] == 2 and shown['rejected_count'] == 1 and shown['rejected'][0]['row'] == 3 and shown['mapping'] == {'id': 'id', 'name': 'name', 'born': 'born'}
    assert count() == 0
    stop = post('run', **ask, label='Shop', typed='Shop').get_json()
    assert 'nothing was written' in stop['errormsg'] and count() == 0                              # stop is the default: one bad row writes none
    assert 'Type the name' in post('run', **ask, on_error='skip', label='Shop', typed='shop').get_json()['errormsg']
    held.clear()
    assert post('run', **ask, on_error='skip', label='Shop', typed='Shop').status_code == 403
    held.add('dd.move.write')
    done = post('run', **ask, on_error='skip', label='Shop', typed='Shop').get_json()['data']
    assert done['outcome'] == 'ok' and done['written'] == 2 and done['skipped'] == 1 and count() == 2
    again = post('run', **dict(ask, content=b64('id,name\n9,Zed\n')), label='Shop', typed='Shop').get_json()['data']
    assert again['written'] == 1 and count() == 3                                                    # rows are added, never replaced
    assert post('preview', **dict(ask, table='')).get_json()['errormsg'] == 'Choose the table to import into.'
    custom = post('preview', **ask, mapping={'id': 'id', 'name': None, 'born': None}).get_json()['data']
    assert custom['sample']['columns'] == ['id'] and custom['will_write'] == 3 and custom['rejected_count'] == 0


def test_a_workbook_is_read_through_the_shared_reader():
    from pgadmin.cdeadmin.spreadsheet.ods import write_ods
    data = write_ods([('People', ['id', 'name'], [['1', 'Ann'], ['2', 'Bob']])])
    got = mi.read_file(data, 'ods')
    assert got['columns'] == ['id', 'name'] and got['rows'] == [['1', 'Ann'], ['2', 'Bob']] and got['sheets'] == ['People']
    with pytest.raises(mi.ImportRefused, match='Choose a sheet'):
        mi.read_file(data, 'ods', 'Missing')


# ---- export -------------------------------------------------------------------------------------------------------------------------------

import datetime
from decimal import Decimal

from pgadmin.cdeadmin.data_developer import move_export as me


def test_values_and_literals():
    assert me.plain(Decimal('1.10')) == '1.10' and me.plain(datetime.date(2026, 12, 31)) == '2026-12-31' and me.plain(datetime.datetime(2026, 1, 2, 3, 4, 5)) == '2026-01-02 03:04:05'
    assert me.plain(b'\x01\xff') == '\\x01ff' and me.plain(None) is None
    assert me.literal("o'brien", 'postgresql') == "'o''brien'" and me.literal('a\\b', 'mysql') == "'a\\\\b'" and me.literal('a\\b', 'postgresql') == "'a\\b'"
    assert me.literal(True, 'sqlite') == '1' and me.literal(True, 'postgresql') == 'TRUE' and me.literal(None, 'duckdb') == 'NULL' and me.literal(Decimal('2.50'), 'sqlite') == '2.50'
    assert me.literal(b'\x01', 'postgresql') == "'\\x01'" and me.literal(b'\x01', 'sqlite') == "X'01'"
    for bad, engine in ((float('nan'), 'sqlite'), (b'x', 'duckdb')):
        with pytest.raises(me.ExportRefused):
            me.literal(bad, engine)


PARTS = [{'table': 'people', 'columns': ['id', 'name'], 'rows': [[1, "O'Brien"], [2, None]], 'truncated': False, 'definition': 'CREATE TABLE people (id integer, name text)'},
         {'table': 'pets', 'columns': ['n'], 'rows': [[Decimal('1.5')]], 'truncated': True}]


def test_each_format_holds_what_was_read():
    one = PARTS[:1]
    assert me.build('csv', 'sqlite', one)['content'] == b'id,name\r\n1,O\'Brien\r\n2,\r\n'
    assert me.build('tsv', 'sqlite', one)['content'].startswith(b'id\tname\r\n1\t')
    assert json.loads(me.build('json', 'sqlite', one)['content']) == [{'id': 1, 'name': "O'Brien"}, {'id': 2, 'name': None}]
    sql = me.build('sql', 'sqlite', PARTS)
    text = sql['content'].decode()
    assert 'CREATE TABLE people (id integer, name text);' in text and "INSERT INTO \"people\" (\"id\", \"name\") VALUES (1, 'O''Brien');" in text and 'VALUES (2, NULL);' in text
    assert 'INSERT INTO "pets" ("n") VALUES (1.5);' in text and 'pets stop at the row limit' in text and sql['truncated'] == ['pets'] and sql['rows'] == 3
    assert "`people`" in me.build('sql', 'mysql', one)['content'].decode()
    back = mi.read_file(me.build('xlsx', 'sqlite', one)['content'], 'xlsx')
    assert back['columns'] == ['id', 'name'] and back['rows'][0] == ['1', "O'Brien"] and back['rows'][1][0] == '2'
    book = mi.read_file(me.build('ods', 'sqlite', PARTS)['content'], 'ods', 'pets')
    assert book['columns'] == ['n'] and book['rows'] == [['1.5']] and book['sheets'] == ['people', 'pets']
    for fmt in ('csv', 'tsv', 'json', 'xlsx'):
        with pytest.raises(me.ExportRefused, match='one table'):
            me.build(fmt, 'sqlite', PARTS)
    with pytest.raises(me.ExportRefused):
        me.build('pdf', 'sqlite', one)


def test_a_file_exported_can_be_imported_again(tmp_path):
    db = str(tmp_path / 'r.db')
    c = sqlite3.connect(db, isolation_level=None)
    c.execute('CREATE TABLE t (id integer, name text, score numeric)')
    c.executemany('INSERT INTO t VALUES (?,?,?)', [(i, 'n,%d "q"\nline' % i, i / 4) for i in range(1, 2500)])
    ep = CopyEndpoint(c, paramstyle='qmark', quote='"')
    got = me.read_rows(ep, 't', None, 1000)
    assert len(got['rows']) == 1000 and got['truncated'] is True and got['columns'] == ['id', 'name', 'score']
    assert me.read_rows(ep, 't', ['name'], 5000)['truncated'] is False
    for fmt in ('csv', 'tsv', 'json', 'xlsx'):
        back = mi.read_file(me.build(fmt, 'sqlite', [{'table': 't', **got}])['content'], fmt)
        assert back['columns'] == ['id', 'name', 'score'] and len(back['rows']) == 1000 and 'line' in str(back['rows'][0][1])
    c.close()


def test_export_route(tmp_path, monkeypatch):
    held = {'dd.move.export'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    seen = {}

    def read(app, uid, side, wanted, limit, structure):
        seen.update(wanted=wanted, limit=limit, structure=structure)
        return 'sqlite', [dict(PARTS[0])]
    monkeypatch.setattr(move_routes, 'read_tables', read)
    app = Flask('t')
    move_routes.init_app(app)
    post = lambda **body: app.test_client().post('/cdeadmin/data_developer/move/export', json=body)  # noqa: E731
    ok = post(side={'sid': 1}, tables=[{'table': 'people'}], format='csv', max_rows=10).get_json()['data']
    assert ok['filename'] == 'people.csv' and base64.b64decode(ok['content']).startswith(b'id,name') and ok['rows'] == 2 and seen['limit'] == 10 and seen['structure'] is False
    assert post(side={}, tables=[{'table': 'a'}, {'table': 'b'}], format='csv').get_json()['errormsg'].startswith('CSV holds one table')
    assert 'row limit' in post(side={}, tables=[{'table': 'a'}], format='csv', max_rows=10**9).get_json()['errormsg']
    assert post(side={}, tables=[], format='csv').get_json()['errormsg'] == 'Choose at least one table.'
    post(side={}, tables=[{'table': 'a'}], format='sql', structure=True)
    assert seen['structure'] is True
    held.clear()
    assert post(side={}, tables=[{'table': 'a'}], format='csv').status_code == 403
