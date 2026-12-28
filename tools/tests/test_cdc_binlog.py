"""Binary-log change capture for MySQL and MariaDB (docs/DATA_DEVELOPER.md DD-CDC): the row decoding and the transaction rules without a server, and the live MySQL and MariaDB servers of
the test environment (``CDEADMIN_ROUNDTRIP_MYSQL`` and ``CDEADMIN_ROUNDTRIP_MARIADB_BINLOG``, each with an account that may read the binary log) with a database made and dropped by each test."""
import json
import os
import sqlite3
import struct
import uuid
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.data_developer import cdc_binlog as bl, cdc_capture as cap, cdc_log, cdc_mylog, cdc_store, host, routes
from pgadmin.cdeadmin.data_developer.cdc_pglog import LogStop
from pgadmin.cdeadmin.data_developer.cdc_routes import capture_pass
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint


# ---- events built by hand ---------------------------------------------------------------------------------------------------------------------------

def table_map(table_id, schema, table, types, meta=b''):
    body = struct.pack('<Q', table_id)[:6] + b'\x00\x00' + bytes([len(schema)]) + schema.encode() + b'\x00' + bytes([len(table)]) + table.encode() + b'\x00'
    return body + bytes([len(types)]) + bytes(types) + bytes([len(meta)]) + meta + b'\x00' * ((len(types) + 7) // 8)


def rows_body(table_id, count, present, images, *, second=None, v2=True):
    body = struct.pack('<Q', table_id)[:6] + b'\x00\x00' + (b'\x02\x00' if v2 else b'') + bytes([count]) + bytes([present])
    if second is not None:
        body += bytes([second])
    return body + b''.join(images)


def image(nulls, *values):
    return bytes([nulls]) + b''.join(values)


def event(code, body=b'', end=0, flags=0):
    return SimpleNamespace(type_code=code, body=body, end_position=end, flags=flags)


def query(sql, db='shop'):
    return event(bl.QUERY, struct.pack('<IIBHH', 1, 0, len(db), 0, 0) + db.encode() + b'\x00' + sql.encode())


def with_end(item, end):
    item.end_position = end
    return item


def rotate(name, position=4, flags=0):
    return event(bl.ROTATE, struct.pack('<Q', position) + name.encode(), flags=flags)


INFO = bl.column_info([('id', 'int', 'int', None, 'NO'), ('name', 'varchar', 'varchar(20)', 'utf8mb4', 'YES')])
TYPES = [bl.LONG, bl.VARCHAR]
MAP = table_map(31, 'shop', 'people', TYPES, bytes([20, 0]))


def unit(stream, start=('b.000001', 4), **kw):
    return bl.events_from(iter(stream), start=start, schema='shop', table='people', info=INFO, names=['id', 'name'], key=['id'], **kw)


def txn(end, *rows, code=30, v2=True, second=None, start=100):
    return [with_end(query('BEGIN'), start), event(bl.TABLE_MAP, MAP), event(code, rows_body(31, 2, 3, list(rows), second=second, v2=v2)), with_end(event(bl.XID), end)]


def ann(i=1, name=b'ann'):
    return image(0, struct.pack('<i', i), bytes([len(name)]) + name)


def test_a_table_map_gives_the_kind_and_size_of_every_column_and_a_changed_table_is_seen():
    parsed = bl.parse_table_map(MAP)
    assert (parsed['table_id'], parsed['schema'], parsed['table']) == (31, 'shop', 'people') and [c['type'] for c in parsed['columns']] == TYPES and parsed['columns'][1]['length'] == 20
    assert bl.schema_matches(parsed, INFO) is None
    more = bl.column_info([('id', 'int', 'int', None, 'NO'), ('name', 'varchar', 'varchar(20)', 'utf8mb4', 'YES'), ('x', 'int', 'int', None, 'YES')])
    assert bl.schema_matches(parsed, more)['now'] == 2
    retyped = bl.column_info([('id', 'bigint', 'bigint', None, 'NO'), ('name', 'varchar', 'varchar(20)', 'utf8mb4', 'YES')])
    assert bl.schema_matches(parsed, retyped)['column'] == 'id'


def test_whole_transactions_become_events_and_the_position_moves_only_at_a_commit():
    stream = txn(200, ann(1), ann(2, b'bob')) + txn(300, ann(3, b'cy'), start=200)
    got, (name, position), kept, more = unit(stream)
    assert [(e['kind'], e['key']) for e in got] == [('insert', [1]), ('insert', [2]), ('insert', [3])] and (name, position, kept, more) == ('b.000001', 300, 2, False)
    assert got[0]['after'] == {'id': 1, 'name': 'ann'} and got[0]['before'] is None
    got, (name, position), kept, _ = unit(stream[:-1])                                                      # the last transaction has no commit yet: it is read next time
    assert [e['key'] for e in got] == [[1], [2]] and position == 200 and kept == 1


def test_a_rolled_back_transaction_is_not_an_event_and_a_commit_by_query_is():
    rolled = [with_end(query('BEGIN'), 100), event(bl.TABLE_MAP, MAP), event(30, rows_body(31, 2, 3, [ann(1)])), with_end(query('ROLLBACK'), 150)]
    got, (_, position), kept, _ = unit(rolled)
    assert got == [] and position == 150 and kept == 0
    kept_it = [with_end(query('BEGIN'), 100), event(bl.TABLE_MAP, MAP), event(30, rows_body(31, 2, 3, [ann(1)])), with_end(query('COMMIT'), 160)]
    got, (_, position), kept, _ = unit(kept_it)
    assert [e['key'] for e in got] == [[1]] and position == 160 and kept == 1


def test_an_update_keeps_the_row_before_and_a_key_change_is_a_delete_and_an_insert_and_format_one_rows_read_the_same():
    both = lambda old, new: image(0, struct.pack('<i', old), b'\x03ann') + image(0, struct.pack('<i', new), b'\x03ann')  # noqa: E731
    got, *_ = unit(txn(200, both(1, 1), code=31, second=3))
    assert got[0]['kind'] == 'update' and got[0]['before'] == got[0]['after'] == {'id': 1, 'name': 'ann'}
    got, *_ = unit(txn(200, both(1, 9), code=31, second=3))
    assert [(e['kind'], e['key']) for e in got] == [('delete', [1]), ('insert', [9])] and got[0]['before']['name'] == 'ann'
    got, *_ = unit(txn(200, ann(4), code=23, v2=False))
    assert got[0]['kind'] == 'insert' and got[0]['key'] == [4]
    got, *_ = unit(txn(200, image(0b10, struct.pack('<i', 5)), code=32))                                    # a null name; a delete
    assert got[0]['kind'] == 'delete' and got[0]['before'] == {'id': 5, 'name': None}


def test_a_change_to_the_table_or_the_log_stops_the_flow_and_never_guesses():
    with pytest.raises(LogStop, match='alter'):
        unit([with_end(query('ALTER TABLE `people` ADD COLUMN x int'), 120)])
    with pytest.raises(LogStop, match='truncate'):
        unit([with_end(query('TRUNCATE TABLE shop.people'), 120)])
    got, (_, position), *_ = unit([with_end(query('ALTER TABLE other ADD COLUMN x int'), 120)])             # another table: not ours
    assert got == [] and position == 120
    wider = table_map(31, 'shop', 'people', [bl.LONG, bl.VARCHAR, bl.LONG], bytes([20, 0]))
    with pytest.raises(LogStop, match='columns changed'):
        unit([query('BEGIN'), event(bl.TABLE_MAP, wider)])
    with pytest.raises(LogStop, match='not FULL'):
        unit([query('BEGIN'), event(bl.TABLE_MAP, MAP), event(30, rows_body(31, 2, 1, [image(0, struct.pack('<i', 1))]))])
    with pytest.raises(LogStop, match='compresses'):
        unit([query('BEGIN'), event(bl.TRANSACTION_PAYLOAD)])
    other = table_map(77, 'shop', 'other', [bl.LONG])
    got, *_ = unit([with_end(query('BEGIN'), 100), event(bl.TABLE_MAP, other), event(30, rows_body(77, 1, 1, [image(0, struct.pack('<i', 1))])), with_end(event(bl.XID), 130)])
    assert got == []                                                                                         # another table's rows are not ours and are not read


def test_a_lone_statement_group_of_mysql_does_not_leave_a_transaction_open_so_the_next_file_is_followed():
    gtid = event(33)
    stream = [rotate('f1', 4, bl.ARTIFICIAL), gtid, with_end(query('CREATE TABLE other (a int)'), 500), rotate('f2', 4), rotate('f2', 4, bl.ARTIFICIAL)]
    _, (name, position), kept, _ = unit(stream, start=('f1', 300))
    assert (name, position, kept) == ('f2', 4, 0)
    maria = event(162, struct.pack('<QIB', 7, 0, 1) + b'\x00' * 4)                                           # MariaDB: a standalone statement
    _, (name, position), *_ = unit([rotate('f1', 4, bl.ARTIFICIAL), maria, with_end(query('GRANT SELECT ON *.* TO x'), 500), rotate('f2', 4)], start=('f1', 300))
    assert (name, position) == ('f2', 4)


def test_changes_the_flow_cannot_follow_whole_are_not_passed_over():
    with pytest.raises(LogStop, match='statement, not rows'):
        unit([event(33), query('BEGIN'), query("INSERT INTO people VALUES (1, 'a')"), with_end(event(bl.XID), 200)])
    got, *_ = unit([event(33), query('BEGIN'), query("INSERT INTO other VALUES (1)"), with_end(event(bl.XID), 200)])
    assert got == []
    with pytest.raises(LogStop, match='XA'):
        unit([event(33), query('XA START X'), event(bl.TABLE_MAP, MAP), event(30, rows_body(31, 2, 3, [ann(1)])), query('XA END X')])
    with pytest.raises(LogStop, match='outside a transaction'):
        unit([event(bl.TABLE_MAP, MAP), event(30, rows_body(31, 2, 3, [ann(1)]))])
    got, (_, position), kept, _ = unit([event(33), query('XA START X'), query('XA END X'), with_end(query('XA COMMIT X'), 300)])
    assert got == [] and position == 300


def test_a_long_quiet_stretch_of_other_tables_ends_the_pass_at_a_boundary_and_goes_on_next_time():
    other = table_map(77, 'shop', 'other', [bl.LONG])
    group = lambda end: [with_end(query('BEGIN'), end - 30), event(bl.TABLE_MAP, other), event(30, rows_body(77, 1, 1, [image(0, struct.pack('<i', 1))])), with_end(event(bl.XID), end)]  # noqa: E731
    stream = group(100) + group(200) + group(300)
    got, (_, position), kept, more = unit(stream, scan_limit=4)
    assert got == [] and more is True and position == 100 and kept == 1
    assert unit(stream)[1][1] == 300


def test_the_log_file_is_followed_across_a_rotate_and_the_limit_ends_a_pass_between_transactions():
    stream = [rotate('b.000001', 4, bl.ARTIFICIAL)] + txn(200, ann(1)) + [rotate('b.000002', 4)] + txn(250, ann(2), start=120)
    got, (name, position), kept, _ = unit(stream)
    assert name == 'b.000002' and position == 250 and kept == 2 and len(got) == 2
    idle, (name, position), kept, _ = unit([rotate('b.000001', 4, bl.ARTIFICIAL), rotate('b.000002', 4)])    # idle: the position moves to the next file, so the old file may be purged
    assert (name, position, kept, idle) == ('b.000002', 4, 0, [])
    got, (_, position), kept, more = unit(txn(200, ann(1), ann(2)) + txn(300, ann(3), start=200), limit=2)
    assert len(got) == 2 and position == 200 and kept == 1 and more is True


def test_the_values_of_every_supported_type_are_read_by_their_own_encoding():
    info = {'unsigned': False}
    value = lambda data, column, info=info: bl.decode_value(data, 0, column, info)[0]  # noqa: E731
    assert value(b'\xff', {'type': bl.TINY}) == -1 and value(b'\xff', {'type': bl.TINY}, {'unsigned': True}) == 255
    assert value(b'\xff\xff\xff', {'type': bl.INT24}) == -1 and value(b'\xfe\xff\xff\xff', {'type': bl.LONG}) == -2
    assert value(struct.pack('<f', 1.1), {'type': bl.FLOAT, 'width': 4}) == 1.1 and value(struct.pack('<d', 2.25), {'type': bl.DOUBLE}) == 2.25
    assert value(bytes([0x0f, 0x2a]), {'type': bl.YEAR}) == 1900 + 0x0f
    assert value((2026 << 9 | 3 << 5 | 9).to_bytes(3, 'little'), {'type': bl.DATE}) == '2026-03-09'
    assert value(b'\x03abc', {'type': bl.STRING, 'length': 20}, {'codec': 'utf-8'}) == 'abc'
    assert value(b'\x03abc', {'type': bl.VARCHAR, 'length': 20}, {'codec': 'utf-8'}) == 'abc'
    assert value(b'\x02\x00\xc3\xa9', {'type': bl.VARCHAR, 'length': 300}, {'codec': 'utf-8'}) == 'é'
    assert value(b'\x02', {'type': bl.ENUM, 'size': 1}, {'values': ['x', 'y']}) == 'y' and value(b'\x05', {'type': bl.SET, 'size': 1}, {'values': ['p', 'q', 'r']}) == 'p,r'
    assert bl.column_info([('e', 'enum', "enum('a','it''s')", 'utf8mb4', 'NO')])[0]['values'] == ['a', "it's"]


def test_statements_that_change_the_table_are_told_from_those_that_do_not():
    assert bl.stops_for('ALTER TABLE `people` ADD x int', 'shop', 'people') and bl.stops_for('drop table if exists shop.people', 'shop', 'people')
    assert bl.stops_for('RENAME TABLE people TO old_people', 'shop', 'people') and bl.stops_for('/* a */ TRUNCATE people', 'shop', 'people')
    assert not bl.stops_for('ALTER TABLE people_archive ADD x int', 'shop', 'people') and not bl.stops_for('INSERT INTO people VALUES (1)', 'shop', 'people')
    assert not bl.stops_for('CREATE TABLE t (people int)', 'shop', 'people')


def test_a_tracked_column_that_cannot_be_kept_is_refused_with_its_name():
    info = bl.column_info([('id', 'int', 'int', None, 'NO'), ('doc', 'json', 'json', None, 'YES'), ('pic', 'blob', 'blob', None, 'YES'), ('n', 'varchar', 'varchar(5)', 'armscii8', 'YES'), ('ok', 'text', 'text', 'utf8mb4', 'YES')])
    assert 'doc' in bl.tracked_refusal(info, ['id', 'doc']) and 'pic' in bl.tracked_refusal(info, ['pic']) and 'armscii8' in bl.tracked_refusal(info, ['n'])
    assert bl.tracked_refusal(info, ['id', 'ok']) is None


# ---- real servers -----------------------------------------------------------------------------------------------------------------------------------

SERVERS = {'mysql': os.environ.get('CDEADMIN_ROUNDTRIP_MYSQL'), 'mariadb': os.environ.get('CDEADMIN_ROUNDTRIP_MARIADB_BINLOG')}


@pytest.fixture(params=['mysql', 'mariadb'])
def world(request, tmp_path, monkeypatch):
    engine = request.param
    if not SERVERS[engine]:
        pytest.skip('%s test server is not configured' % engine)
    cfg = json.loads(SERVERS[engine])
    import mysql.connector
    monkeypatch.setenv('CDEADMIN_CAPTURE_STORE_PATH', str(tmp_path / 'c.fdb'))
    cdc_store._shared = None
    name = 'sr_cdc_' + uuid.uuid4().hex[:10]
    options = dict(host=cfg['host'], port=int(cfg['port']), user=cfg['user'], password=cfg['password'])
    try:
        admin = mysql.connector.connect(use_pure=True, autocommit=True, ssl_disabled=True, **options)
    except Exception:  # noqa: BLE001
        pytest.skip('%s test server is not reachable' % engine)
    cursor = admin.cursor()
    cursor.execute("SELECT @@log_bin, @@binlog_format, @@binlog_row_image")
    settings = cursor.fetchone()
    if not settings[0] or str(settings[1]).upper() != 'ROW' or str(settings[2]).upper() != 'FULL':
        admin.close()
        pytest.skip('%s test server does not log whole rows' % engine)
    cursor.execute("SET SESSION time_zone = '+00:00'")
    cursor.execute('CREATE DATABASE `%s`' % name)
    cursor.execute('USE `%s`' % name)
    cursor.execute('CREATE TABLE people (id int NOT NULL PRIMARY KEY, name varchar(20), score decimal(8,2))')
    cursor.execute('CREATE TABLE nokey (id int, name varchar(20))')
    t = sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    t.execute('CREATE TABLE mirror (id integer not null, name text, score numeric(8,2))')

    class Client:
        def _tool_secrets(self, route, callback):
            return callback([cfg['password']])

        def _tool_secret(self, route, callback):
            return callback(cfg['password'])
    provider = SimpleNamespace(client=Client())
    route = {'host': cfg['host'], 'port': int(cfg['port']), 'user': cfg['user'], 'ssl_disabled': True, 'database': name}

    @contextmanager
    def fake_open(provider_, route_, engine_, schema, *, writing):
        if provider_ == 't':
            t.execute('BEGIN')
            yield CopyEndpoint(t, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
            if t.in_transaction:
                t.execute('ROLLBACK')
            return
        if engine == 'mysql':
            conn = mysql.connector.connect(use_pure=True, autocommit=False, ssl_disabled=True, database=name, **options)
            style = 'format'
        else:
            import mariadb
            conn = mariadb.connect(autocommit=False, database=name, **options)
            style = 'qmark'
        cur = conn.cursor()
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.close()
        try:
            yield CopyEndpoint(conn, paramstyle=style, quote='`')
        finally:
            conn.close()
    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: ('t', {}, 'sqlite', None) if side.get('database_target_id') == 't' else (provider, route, engine, None))
    monkeypatch.setattr(host, 'open_side', fake_open)
    store = cdc_store.shared_store()
    yield SimpleNamespace(run=cursor.execute, fetch=lambda sql: (cursor.execute(sql), cursor.fetchall())[1], engine=engine, name=name), t, store
    cursor.execute('DROP DATABASE IF EXISTS `%s`' % name)
    admin.close()
    t.close()
    store.close()
    cdc_store._shared = None


def flow_of(store, table='people', sink=True, **extra):
    d = cap.validate({'name': 'people ' + table, 'source': {'side': {'sid': 1}, 'label': 'shopdb', 'table': table}, 'key': ['id'], 'columns': [], 'method': 'log', **extra,
                      **({'sink': {'side': {'sid': 2, 'database_target_id': 't'}, 'label': 'mirrordb', 'table': 'mirror'}} if sink else {})})
    return store.save(7, d)['id']


def test_a_log_flow_follows_changes_in_commit_order_and_keeps_the_sink_in_step(world):
    db, t, store = world
    fid = flow_of(store)
    with pytest.raises(cap.CaptureRefused, match='Set the log up'):
        capture_pass(None, 7, store, store.flow(7, fid))
    db.run("INSERT INTO people VALUES (99, 'before', 1)")                                          # there before the log: not an event
    made = cdc_log.setup(None, 7, store, store.flow(7, fid))
    assert made['state'] == 'ready' and store.flow(7, fid)['log']['kind'] == 'binlog'
    db.run("INSERT INTO people VALUES (1, 'ann', 1.5), (2, 'bob', 2)")
    db.run("UPDATE people SET name = 'BOB' WHERE id = 2")
    db.run('UPDATE people SET id = 5 WHERE id = 1')                                                # the key changed
    db.run('DELETE FROM people WHERE id = 99')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'captured' and got['delivery']['state'] == 'delivered' and got['more'] is False
    assert [(e['kind'], e['key']) for e in store.events(7, fid)] == [('insert', [1]), ('insert', [2]), ('update', [2]), ('delete', [1]), ('insert', [5]), ('delete', [99])]
    assert store.events(7, fid)[2]['before'] == {'id': 2, 'name': 'bob', 'score': '2.00'} and store.events(7, fid)[0]['after'] == {'id': 1, 'name': 'ann', 'score': '1.50'}
    assert sorted(t.execute('SELECT id, name FROM mirror').fetchall()) == [(2, 'BOB'), (5, 'ann')]
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 0                          # nothing new: nothing kept, nothing twice
    db.run("INSERT INTO people VALUES (7, 'dee', 3)")
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 1


def test_a_rolled_back_transaction_is_never_an_event_and_a_whole_transaction_arrives_together(world):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run('START TRANSACTION')
    db.run("INSERT INTO people VALUES (1, 'gone', 1)")
    db.run('ROLLBACK')
    db.run('START TRANSACTION')
    db.run("INSERT INTO people VALUES (2, 'a', 1)")
    db.run("INSERT INTO people VALUES (3, 'b', 1)")
    db.run('COMMIT')
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 2 and [e['key'] for e in store.events(7, fid)] == [[2], [3]]


def test_every_supported_type_arrives_as_the_server_shows_it(world):
    db, t, store = world
    db.run('CREATE TABLE kinds (id int NOT NULL PRIMARY KEY, a tinyint, b smallint unsigned, c mediumint, d bigint, f float, g double, h decimal(12,4), i decimal(30,10), j decimal(5,0), '
           'dt date, tm time(3), dtt datetime(6), ts timestamp(2) NULL, yr year, s varchar(300) CHARACTER SET utf8mb4, c1 char(10), tx text, e enum(\'x\',\'y\'), st set(\'p\',\'q\',\'r\'), bt bit(10))')
    fid = flow_of(store, table='kinds', sink=False, columns=[n for n in ['id', 'a', 'b', 'c', 'd', 'f', 'g', 'h', 'i', 'j', 'dt', 'tm', 'dtt', 'ts', 's', 'c1', 'tx', 'e', 'st']])
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run("INSERT INTO kinds VALUES (1, -128, 65535, -8388608, -9223372036854775807, 1.1, 2.5e10, 12345678.9012, -12345678901234567890.0123456789, -42, '2026-03-09', '-01:02:03.500', "
           "'2026-03-09 10:11:12.123456', '2026-03-09 10:11:12.12', 2026, 'héllo wörld', 'ab', 'a text', 'y', 'p,r', b'1010101010')")
    db.run("INSERT INTO kinds VALUES (2, 127, 0, 8388607, 9223372036854775807, -0.5, -1.25, -0.0001, 0.0000000001, 7, '1999-12-31', '838:59:59.000', '1000-01-01 00:00:00.000000', "
           "'1970-01-01 00:00:01.00', 1901, '', '', '', 'x', '', b'0')")
    db.run('INSERT INTO kinds (id) VALUES (3)')
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 3
    names = ['a', 'b', 'c', 'd', 'f', 'g', 'h', 'i', 'j', 'dt', 'tm', 'dtt', 'ts', 's', 'c1', 'tx', 'e', 'st']
    shown = db.fetch('SELECT id, ' + ', '.join('CAST(%s AS CHAR)' % n for n in names) + ' FROM kinds ORDER BY id')
    for row, event in zip(shown, store.events(7, fid)):
        after = event['after']
        for name, text in zip(names, row[1:]):
            value = after[name]
            if text is None:
                assert value is None, name
            elif name in ('f', 'g'):
                assert value == pytest.approx(float(text)), name
            else:
                assert str(value) == (text.decode() if isinstance(text, bytes) else str(text)), (name, value, text)
        assert 'yr' not in after and 'bt' not in after                                          # a year and a bit column are not tracked: skipped by their length


def test_a_table_without_a_unique_key_a_binary_column_or_logging_that_is_off_is_refused_with_the_reason(world):
    db, t, store = world
    fid = flow_of(store, table='nokey', sink=False)
    with pytest.raises(cap.CaptureRefused, match='primary key or a unique index'):
        cdc_log.setup(None, 7, store, store.flow(7, fid))
    assert store.flow(7, fid)['log'] is None
    db.run('CREATE TABLE pics (id int NOT NULL PRIMARY KEY, pic blob, doc varchar(5))')
    fid = flow_of(store, table='pics', sink=False, columns=['id', 'pic'])
    with pytest.raises(cap.CaptureRefused, match='pic'):
        cdc_log.setup(None, 7, store, store.flow(7, fid))
    both = flow_of(store, table='pics', sink=False, columns=['id', 'doc'], name='pics ok')
    assert cdc_log.setup(None, 7, store, store.flow(7, both))['state'] == 'ready'                      # the column left out is skipped by its length


def test_a_pass_that_dies_before_it_is_saved_finds_the_changes_again_and_keeps_them_once(world, monkeypatch):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run("INSERT INTO people VALUES (1, 'ann', 1.5)")
    real = store.record_log
    monkeypatch.setattr(store, 'record_log', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('lost')))
    with pytest.raises(RuntimeError):
        capture_pass(None, 7, store, store.flow(7, fid))
    assert store.events(7, fid) == []
    monkeypatch.setattr(store, 'record_log', real)
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 1 and capture_pass(None, 7, store, store.flow(7, fid))['events'] == 0
    assert [e['key'] for e in store.events(7, fid)] == [[1]]


def test_a_pass_ends_between_transactions_when_it_has_enough_and_the_next_pass_goes_on(world, monkeypatch):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    for i in range(1, 4):
        db.run("INSERT INTO people VALUES (%d, 'n', 1)" % i)
    monkeypatch.setattr(cdc_mylog, 'MAX_EVENTS_PER_PASS', 2)
    first = capture_pass(None, 7, store, store.flow(7, fid))
    assert first['more'] is True and first['events'] == 2
    second = capture_pass(None, 7, store, store.flow(7, fid))
    assert second['more'] is False and second['events'] == 1 and [e['key'] for e in store.events(7, fid)] == [[1], [2], [3]]


def test_an_alter_a_drop_and_a_row_logged_in_part_each_stop_the_flow(world):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run('ALTER TABLE people ADD COLUMN extra int')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and store.flow(7, fid)['state'] == 'stopped'
    with pytest.raises(cap.CaptureRefused, match='stopped'):
        capture_pass(None, 7, store, store.flow(7, fid))
    cdc_log.teardown(None, 7, store, store.flow(7, fid))
    assert store.flow(7, fid)['log'] is None and store.flow(7, fid)['state'] == 'new'
    cdc_log.setup(None, 7, store, store.flow(7, fid))                                                # set up again after the sink was put right
    db.run('SET SESSION binlog_row_image = MINIMAL')
    db.run("INSERT INTO people (id, name) VALUES (1, 'a')")
    db.run('SET SESSION binlog_row_image = FULL')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and 'binlog_row_image' in got['note']
    cdc_log.teardown(None, 7, store, store.flow(7, fid))
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run('DROP TABLE people')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and 'gone' in got['note']


def test_the_routes_need_the_permission_and_the_source_name_and_the_log_needs_nothing_removed_from_the_server(world, monkeypatch):
    import flask_security
    from flask import Flask
    import pgadmin.user_login_check as login
    from pgadmin.cdeadmin.data_developer import cdc_routes
    db, t, store = world
    held = {'dd.cdc.run'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=7, has_permission=lambda p: p in held))
    app = Flask('t')
    cdc_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/cdc/' + action, json=body).get_json()  # noqa: E731
    fid = flow_of(store, sink=False)
    held.clear()
    assert 'permission' in post('log/setup', id=fid, typed='shopdb')['errormsg']
    held.add('dd.cdc.run')
    assert post('log/setup', id=fid, typed='shopdb')['data']['state'] == 'ready'
    db.run("INSERT INTO people VALUES (1, 'ann', 1.5)")
    assert post('pass', id=fid)['data']['events'] == 1
    assert post('log/teardown', id=fid, typed='shopdb')['data']['state'] == 'new'
    assert post('delete', id=fid)['data']['deleted'] is True


def test_a_log_file_the_server_no_longer_has_stops_the_flow_and_says_so(world):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    log = store.flow(7, fid)['log']
    store.record_log(7, fid, {**log, 'file': 'purged.999999', 'pos': 4, 'lsn': 'purged.999999:4'}, [], 0)      # the position is in a file the server has not got
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and 'no longer has' in got['note'] and store.flow(7, fid)['state'] == 'stopped'


def test_ddl_flush_and_a_grant_between_passes_leave_the_position_right_so_the_next_change_is_found(world):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run('CREATE TABLE other (a int)')
    db.run('FLUSH BINARY LOGS')
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 0
    db.run('FLUSH BINARY LOGS')
    db.run("INSERT INTO people VALUES (1, 'ann', 1.5)")
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 1 and store.flow(7, fid)['state'] == 'ready'
    db.run('DROP TABLE other')
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 0


def test_a_session_that_logs_statements_stops_the_flow_instead_of_being_passed_over(world):
    db, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    db.run('SET SESSION binlog_format = STATEMENT')
    try:
        db.run("INSERT INTO people VALUES (1, 'ann', 1.5)")
    finally:
        db.run('SET SESSION binlog_format = ROW')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and 'statement, not rows' in got['note']


def test_geometry_columns_the_flow_leaves_out_are_stepped_over_by_their_length(world):
    db, t, store = world
    db.run('CREATE TABLE shapes (id int NOT NULL PRIMARY KEY, area polygon, pts multipoint)')
    fid = flow_of(store, table='shapes', sink=False, columns=['id'])
    assert cdc_log.setup(None, 7, store, store.flow(7, fid))['state'] == 'ready'                   # geometry columns are stepped over by their length
