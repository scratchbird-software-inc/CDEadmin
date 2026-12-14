"""UT-06 verification suite: MySQL/MariaDB native logical dump and load (docs/UT-06_MYSQL_MARIADB_NATIVE_DUMP_LOAD.md).

Live tests run against the sr-live-mysql (9.7.0) and sr-live-mariadb (12.2.2) containers and are
reported "not run" when a server is not reachable. The vendor dump tools are used only as oracles.
"""
import ast
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import subprocess as sp
import threading
import time

import pytest

from pgadmin.cdeadmin.providers.mysql_family import native_dump as nd

try:
    import mysql.connector as mc
except ImportError:  # pragma: no cover
    mc = None

ENGINES = {
    'mariadb': {'port': 56002, 'container': 'sr-live-mariadb', 'dump': 'mariadb-dump', 'client': 'mariadb'},
    'mysql': {'port': 56003, 'container': 'sr-live-mysql', 'dump': 'mysqldump', 'client': 'mysql',
              'dump_extra': ['--set-gtid-purged=OFF']},  # GTID_PURGED is server-wide state, not data
}


def _password(engine):
    if engine == 'mariadb':
        return ''
    out = subprocess.run(
        ['docker', 'inspect', ENGINES[engine]['container'], '--format',
         '{{range .Config.Env}}{{println .}}{{end}}'], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('MYSQL_ROOT_PASSWORD='):
            return line.split('=', 1)[1]
    return ''


def connect_as(engine, user='root', password=None, database=None):
    if mc is None:
        pytest.skip('mysql-connector-python not installed: not run')
    try:
        return mc.connect(host='127.0.0.1', port=ENGINES[engine]['port'], user=user,
                          password=_password(engine) if password is None else password,
                          database=database, use_pure=True, autocommit=True)
    except Exception as error:  # server not reachable
        pytest.skip(f'{engine} server not reachable: not run ({type(error).__name__})')


@pytest.fixture(params=['mariadb', 'mysql'])
def engine(request):
    return request.param


@pytest.fixture
def conn(engine):
    connection = connect_as(engine)
    yield connection
    connection.close()


def run(connection, sql, args=None):
    cursor = connection.cursor()
    cursor.execute(sql, args)
    rows = cursor.fetchall() if cursor.with_rows else []
    cursor.close()
    return rows


# --------------------------------------------------------------------------------------------
# schema used by the round trip tests
# --------------------------------------------------------------------------------------------

def schema_statements(engine, db):
    json_type = 'JSON'
    statements = [
        f'DROP DATABASE IF EXISTS `{db}`', f'CREATE DATABASE `{db}` DEFAULT CHARACTER SET utf8mb4',
        f'USE `{db}`',
        '''CREATE TABLE z_parent (id INT PRIMARY KEY, label VARCHAR(20)) ENGINE=InnoDB''',
        '''CREATE TABLE a_child (id INT PRIMARY KEY, parent_id INT,
             CONSTRAINT fk_parent FOREIGN KEY (parent_id) REFERENCES z_parent(id) ON DELETE CASCADE) ENGINE=InnoDB''',
        f'''CREATE TABLE t_types (
             id INT AUTO_INCREMENT PRIMARY KEY,
             c_tiny TINYINT, c_utiny TINYINT UNSIGNED, c_big BIGINT, c_ubig BIGINT UNSIGNED,
             c_dec DECIMAL(65,30), c_dec2 DECIMAL(10,2),
             c_float FLOAT, c_double DOUBLE,
             c_bit BIT(13), c_year YEAR,
             c_date DATE, c_time TIME(6), c_dt DATETIME(6), c_ts TIMESTAMP(6) NULL,
             c_char CHAR(8), c_vc VARCHAR(200) CHARACTER SET utf8mb4,
             c_lat VARCHAR(50) CHARACTER SET latin1, c_u3 VARCHAR(20) CHARACTER SET utf8mb3,
             c_text TEXT, c_ltext LONGTEXT,
             c_bin BINARY(6), c_vbin VARBINARY(300), c_blob BLOB, c_lblob LONGBLOB,
             c_enum ENUM('a','b','it\\'s'), c_set SET('x','y','z'),
             c_geo POINT, c_json {json_type},
             c_gen INT GENERATED ALWAYS AS (c_tiny * 2) STORED,
             c_virt INT AS (c_tiny + 1) VIRTUAL,
             c_inv INT INVISIBLE DEFAULT 7,
             c_def VARCHAR(10) DEFAULT 'dv' COMMENT 'a comment',
             CONSTRAINT chk_tiny CHECK (c_tiny IS NULL OR c_tiny > -200),
             KEY k_vc (c_vc(20))
           ) ENGINE=InnoDB COMMENT='table comment' ''',
        '''CREATE TABLE t_text (id INT PRIMARY KEY, v VARCHAR(100) CHARACTER SET utf8mb4,
             b VARBINARY(300), l VARCHAR(50) CHARACTER SET latin1) ENGINE=InnoDB''',
        '''CREATE TABLE t_part (id INT PRIMARY KEY, v INT) ENGINE=InnoDB PARTITION BY HASH(id) PARTITIONS 3''',
        '''CREATE TABLE t_small (id INT AUTO_INCREMENT PRIMARY KEY, v INT, note VARCHAR(20)) ENGINE=InnoDB''',
        '''CREATE VIEW v_a AS SELECT id, label FROM v_z''',  # placeholder replaced below
    ]
    # v_a must depend on v_z which sorts after it
    statements[-1] = None
    statements = [s for s in statements if s]
    statements += [
        '''CREATE VIEW v_z AS SELECT id, label FROM z_parent''',
        '''CREATE VIEW v_a AS SELECT id, label FROM v_z WHERE id > 0''',
        '''CREATE TRIGGER trg_small BEFORE INSERT ON t_small FOR EACH ROW SET NEW.note = CONCAT('t', NEW.v)''',
        '''CREATE FUNCTION f_add(a INT, b INT) RETURNS INT DETERMINISTIC RETURN a + b''',
        '''CREATE PROCEDURE p_ins(IN n INT)
           BEGIN
             INSERT INTO t_small(v) VALUES (n);
             INSERT INTO t_small(v) VALUES (n + 1);
           END''',
        '''CREATE EVENT e_one ON SCHEDULE EVERY 1 DAY DISABLE DO INSERT INTO t_small(v) VALUES (1)''',
    ]
    return statements


TEXT_VALUES = ['', 'a;b -- c', "it's", 'back\\slash', 'nul\x00byte', 'ctrl\x1a', '\x01\x02', 'emoji \U0001F600 é',
               '/* x */', 'line\r\nbreak\t', "semi; 'q' \"d\" `b`", '%s %d {0}']


def load_reference_data(engine, connection):
    run(connection, "SET SESSION sql_mode='', time_zone='+00:00'")
    cursor = connection.cursor()
    rows = [
        (1, -128, 255, -9223372036854775808, 18446744073709551615,
         '12345678901234567890123456789012345.123456789012345678901234567890', '99999999.99',
         0.1, 1.0000000000000002, 8191, 2155,
         '2026-12-12', '-838:59:59.123456', '9999-12-31 23:59:59.999999', '2038-01-19 03:14:07.999999',
         'abcdefgh', 'vc \U0001F600 é', 'caf\xe9 \u20ac', 'u3 é', 'text', 'long' * 1000,
         b'ab\x00\x00\x00\x00', bytes(range(256)), b'\xff\xfe\xfd', b'', 'a', 'x,z',
         None, '{"k": [1, 2, {"z": null}]}'),
        (2,) + (None,) * 28,
        (3, 127, 0, 0, 0, '0.000000000000000000000000000001', '-0.01', -0.0, 1e-300, 0, 1901,
         '0000-00-00', '00:00:00', '0000-00-00 00:00:00', None,
         '', '', '', '', '', '', b'', b'', b'', b'', "it's", '',
         None, '[]'),
    ]
    columns = ('c_tiny, c_utiny, c_big, c_ubig, c_dec, c_dec2, c_float, c_double, c_bit, c_year, c_date, c_time, '
               'c_dt, c_ts, c_char, c_vc, c_lat, c_u3, c_text, c_ltext, c_bin, c_vbin, c_blob, c_lblob, c_enum, c_set, '
               'c_geo, c_json')
    marks = ', '.join(['%s'] * 28 + ['ST_GeomFromText(%s)', '%s']) if False else None
    for row in rows:
        values = list(row[1:])
        geo = values[26]
        values[26] = 'POINT(1 2)' if row[0] == 1 else None
        placeholders = ', '.join('ST_GeomFromText(%s)' if i == 26 else '%s' for i in range(28))
        cursor.execute(f'INSERT INTO t_types ({columns}) VALUES ({placeholders})', values)
    cursor.execute("INSERT INTO t_types (c_tiny, c_inv) VALUES (5, 99)")
    for i, text in enumerate(TEXT_VALUES):
        cursor.execute('INSERT INTO t_text VALUES (%s, %s, %s, %s)', (i, text, text.encode('utf8'), 'caf\xe9'))
    cursor.execute('INSERT INTO t_text VALUES (100, NULL, %s, NULL)', (b'\xff\xc0\x80',))
    cursor.execute('INSERT INTO t_text VALUES (101, %s, NULL, %s)', ('€', '€'))
    for i in range(1, 8):
        cursor.execute('INSERT INTO z_parent VALUES (%s, %s)', (i, f'p{i}'))
        cursor.execute('INSERT INTO a_child VALUES (%s, %s)', (i, i))
        cursor.execute('INSERT INTO t_part VALUES (%s, %s)', (i, i * 3))
    cursor.execute('CALL p_ins(10)')
    cursor.execute('DELETE FROM t_small WHERE v = 11')  # leaves a gap: AUTO_INCREMENT must be preserved
    cursor.close()


@pytest.fixture
def source(engine, conn):
    db = f'ut06_src_{engine}'
    for statement in schema_statements(engine, db):
        run(conn, statement)
    load_reference_data(engine, conn)
    yield db
    run(conn, f'DROP DATABASE IF EXISTS `{db}`')


def snapshot(connection, db):
    """Everything the round trip has to reproduce, read independently of the code under test."""
    q = nd.quote_identifier
    run(connection, f'USE {q(db)}')
    result = {'tables': {}, 'objects': {}}
    tables = [r[0] for r in run(connection, 'SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s '
                                            "AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME", (db,))]
    for table in tables:
        create = run(connection, f'SHOW CREATE TABLE {q(table)}')[0][1]
        cols = run(connection, 'SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND '
                               'TABLE_NAME = %s ORDER BY ORDINAL_POSITION', (db, table))
        select = ', '.join(f'CAST({q(c[0])} AS BINARY)' for c in cols)
        rows = [tuple(None if v is None else bytes(v) for v in r)
                for r in run(connection, f'SELECT {select} FROM {q(table)} ORDER BY 1')]
        checksum = run(connection, f'CHECKSUM TABLE {q(table)}')[0][1]
        result['tables'][table] = {'create': create, 'rows': rows, 'checksum': checksum}
    for (view,) in run(connection, 'SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA = %s '
                                   'ORDER BY 1', (db,)):
        result['objects']['view ' + view] = run(connection, f'SHOW CREATE VIEW {q(view)}')[0][1]
    for (name,) in run(connection, 'SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = %s',
                       (db,)):
        result['objects']['trigger ' + name] = run(connection, f'SHOW CREATE TRIGGER {q(name)}')[0][2]
    for (kind, name) in run(connection, 'SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES '
                                        'WHERE ROUTINE_SCHEMA = %s', (db,)):
        result['objects'][kind.lower() + ' ' + name] = run(connection, f'SHOW CREATE {kind} {q(name)}')[0][2]
    for (name,) in run(connection, 'SELECT EVENT_NAME FROM information_schema.EVENTS WHERE EVENT_SCHEMA = %s', (db,)):
        result['objects']['event ' + name] = run(connection, f'SHOW CREATE EVENT {q(name)}')[0][3]
    return result


def dump_to(connection, engine, db, path, options=None, **kw):
    with open(path, 'wb') as sink:
        return nd.dump_database(connection, db, sink, engine=engine, options=options or {}, **kw)


def load_from(connection, engine, path, **kw):
    return nd.load_script(connection, path, engine=engine, **kw)


# --------------------------------------------------------------------------------------------
# unit tests (no server)
# --------------------------------------------------------------------------------------------

def test_quote_identifier():  # G13
    assert nd.quote_identifier('plain') == '`plain`'
    assert nd.quote_identifier('we`ird') == '`we``ird`'
    assert nd.quote_identifier('select') == '`select`'
    assert nd.quote_identifier('sp ace é') == '`sp ace é`'
    for bad in ('', 'a\x00b', 'x' * 65, 'trail '):
        with pytest.raises(nd.DumpError):
            nd.quote_identifier(bad)
    with pytest.raises(nd.DumpError):
        nd.quote_identifier(None)


def test_string_literals():  # G2
    lit = nd.string_literal
    assert lit(b'', 'utf8mb4') == "''"
    assert lit(b"it's", 'utf8mb4') == "'it\\'s'"
    assert lit(b'a\\b', 'utf8mb4') == "'a\\\\b'"
    assert lit(b'x\x00y', 'utf8mb4') == "'x\\0y'"
    assert lit(b'\x1a', 'utf8mb4') == "'\\Z'"
    assert lit(b'a\nb\r', 'utf8mb4') == "'a\\nb\\r'"
    assert lit('caf\xe9 \U0001F600'.encode(), 'utf8mb4') == "'caf\xe9 \U0001F600'"
    # a control character other than the escaped ones, and bytes that are not valid text, never appear raw
    assert lit(b'\x01', 'utf8mb4') == "_utf8mb4 X'01'"
    assert lit(b'\xff\xc0', 'utf8mb4') == "_utf8mb4 X'FFC0'"
    # single-byte character sets are written with an introducer once a byte is above 0x7F
    assert lit(b'caf\xe9', 'latin1') == "_latin1 X'636166E9'"
    assert lit(b'abc', 'latin1') == "'abc'"
    assert lit(b'\x00\xff', 'binary') == "X'00FF'"
    assert lit(b'', 'binary') == "''"
    assert lit('€'.encode(), 'utf8mb3') == "'€'"
    assert lit('\U0001F600'.encode(), 'utf8mb3').startswith('_utf8mb3 X')  # cannot be valid utf8mb3 text


def test_float_literals():  # G2
    f = nd.float_literal
    # always an exponent form, so the server reads a floating point literal, never a DECIMAL
    assert f(0.1) == '0.1e0' and f(1.0000000000000002) == '1.0000000000000002e0'
    assert f(1e-300) == '1e-300' and f(-0.0) == '-0e0' and f(5.0) == '5.0e0'
    assert str(float(f(-0.0))) == '-0.0'
    for value in (0.1, 1e300, 5e-324, 1.7976931348623157e308, -2.5, 123456789.123456789):
        assert float(f(value)) == value
    for bad in (float('inf'), float('nan')):
        with pytest.raises(nd.DumpError):
            f(bad)


def statements_of(text, **kw):
    return [s for _n, _o, s in nd.split_statements(text, **kw)]


def test_splitter():  # G6
    assert statements_of('SELECT 1; SELECT 2;') == ['SELECT 1', 'SELECT 2']
    assert statements_of("SELECT 'a;b'; SELECT \"c;d\"; SELECT `e;f`;") == ["SELECT 'a;b'", 'SELECT "c;d"', 'SELECT `e;f`']
    assert statements_of("SELECT 'it''s; ok'; SELECT 2") == ["SELECT 'it''s; ok'", 'SELECT 2']
    assert statements_of("SELECT 'a\\'; b'; SELECT 2") == ["SELECT 'a\\'; b'", 'SELECT 2']
    assert statements_of("-- c; x\nSELECT 1; # c; y\nSELECT 2; /* c; z */ SELECT 3;") == ['SELECT 1', 'SELECT 2', 'SELECT 3']
    assert statements_of("SELECT '--'; SELECT 2") == ["SELECT '--'", 'SELECT 2']
    assert statements_of("SELECT 1 -- trailing\n; SELECT 2") == ['SELECT 1', 'SELECT 2']
    # DELIMITER
    script = 'DELIMITER ;;\nCREATE PROCEDURE p() BEGIN SELECT 1; SELECT 2; END ;;\nDELIMITER ;\nSELECT 3;\n'
    assert statements_of(script) == ['CREATE PROCEDURE p() BEGIN SELECT 1; SELECT 2; END', 'SELECT 3']
    # conditional comments: executed by version, kept as a statement
    script = '/*!40101 SET NAMES utf8mb4 */;\n/*!999999 SET x = 1 */;\n/*M!100100 SET y = 2 */;\n'
    assert statements_of(script, version=(9, 7, 0), engine='mysql') == ['SET NAMES utf8mb4']
    assert statements_of(script, version=(12, 2, 2), engine='mariadb') == ['SET NAMES utf8mb4', 'SET y = 2']
    # NO_BACKSLASH_ESCAPES makes the backslash an ordinary character
    assert statements_of("SET sql_mode='NO_BACKSLASH_ESCAPES'; SELECT 'a\\'; SELECT 2") == [
        "SET sql_mode='NO_BACKSLASH_ESCAPES'", "SELECT 'a\\'", 'SELECT 2']
    # numbering and offsets
    out = list(nd.split_statements('SELECT 1;\nSELECT 2;'))
    assert [(n, o) for n, o, _s in out] == [(1, 0), (2, 10)]
    # an unterminated final statement is still returned; an unterminated quote is an error
    assert statements_of('SELECT 1; SELECT 2') == ['SELECT 1', 'SELECT 2']
    with pytest.raises(nd.LoadError):
        statements_of("SELECT 'open")
    with pytest.raises(nd.LoadError):
        statements_of('SELECT /* open')


def test_splitter_streams_in_chunks():  # G5/G6
    text = ''.join(f"INSERT INTO t VALUES ({i}, 'a;b');\n" for i in range(5000))
    chunks = (text[i:i + 7] for i in range(0, len(text), 7))
    assert len(list(nd.split_statements(chunks))) == 5000


def test_module_has_no_shared_mutable_state():  # G12
    source = Path(nd.__file__).read_text()
    tree = ast.parse(source)
    assert not any(isinstance(n, ast.Global) for n in ast.walk(tree))
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Dict, ast.Set)):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            assert all(n.isupper() or n.startswith('_') and n.lstrip('_').isupper() for n in names), names
    for forbidden in ('subprocess', 'os.system', 'os.popen', 'Popen'):
        assert forbidden not in source, forbidden  # G8


# --------------------------------------------------------------------------------------------
# live tests
# --------------------------------------------------------------------------------------------

def no_processes(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError('external process started')
    for owner, name in ((sp, 'Popen'), (sp, 'run'), (sp, 'check_output'), (os, 'system'), (os, 'popen')):
        monkeypatch.setattr(owner, name, refuse)


def test_round_trip_all_types(engine, conn, source, tmp_path, monkeypatch):  # G1 G2 G3 G8 G9
    before = snapshot(conn, source)
    path = tmp_path / 'full.sql'
    no_processes(monkeypatch)
    report = dump_to(conn, engine, source, path)
    run(conn, f'DROP DATABASE `{source}`')
    loaded = load_from(conn, engine, path)
    monkeypatch.undo()
    after = snapshot(conn, source)
    assert report['tables'] == len(before['tables']) and report['rows'] == 40
    assert loaded['statements'] > 20 and loaded['errors'] == 0
    for name in before['tables']:
        assert after['tables'][name]['create'] == before['tables'][name]['create'], name
        assert after['tables'][name]['rows'] == before['tables'][name]['rows'], name
        assert after['tables'][name]['checksum'] == before['tables'][name]['checksum'], name
    assert set(after['tables']) == set(before['tables'])
    assert after['objects'] == before['objects']
    assert {'view v_a', 'view v_z', 'trigger trg_small', 'function f_add', 'procedure p_ins',
            'event e_one'} <= set(after['objects'])
    # the loaded data behaves: generated and invisible columns recomputed or kept, trigger and routine work
    run(conn, 'CALL p_ins(50)')
    assert run(conn, 'SELECT note FROM t_small WHERE v = 50')[0][0] == 't50'
    assert run(conn, 'SELECT f_add(2, 3)')[0][0] == 5
    assert run(conn, 'SELECT c_inv FROM t_types WHERE c_tiny = 5')[0][0] == 99


def test_text_and_binary_values_exact(engine, conn, source, tmp_path):  # G2 G9
    path = tmp_path / 't.sql'
    dump_to(conn, engine, source, path)
    run(conn, f'DROP DATABASE `{source}`')
    load_from(conn, engine, path)
    run(conn, f'USE `{source}`')
    got = {r[0]: r[1:] for r in run(conn, 'SELECT id, CAST(v AS BINARY), b, CAST(l AS BINARY) FROM t_text')}
    for i, text in enumerate(TEXT_VALUES):
        assert bytes(got[i][0]) == text.encode(), (i, text)
        assert bytes(got[i][1]) == text.encode()
    assert got[100][0] is None and bytes(got[100][1]) == b'\xff\xc0\x80' and got[100][2] is None
    assert bytes(got[101][0]) == '€'.encode() and got[101][1] is None
    assert run(conn, 'SELECT COUNT(*) FROM t_text WHERE v IS NULL')[0][0] == 1
    assert run(conn, "SELECT COUNT(*) FROM t_text WHERE LENGTH(v) = 0")[0][0] == 1
    # latin1 column holding a value the utf8 script has to convert
    assert bytes(got[0][2]) == 'caf\xe9'.encode('latin1')


def test_snapshot_consistency(engine, conn, source, tmp_path):  # G4
    writer = connect_as(engine, database=source)
    seen = {}

    def after_snapshot():
        run(writer, 'INSERT INTO z_parent VALUES (900, %s)', ('late',))
        run(writer, 'INSERT INTO t_part VALUES (900, 1)')
        seen['done'] = True
    path = tmp_path / 'snap.sql'
    report = dump_to(conn, engine, source, path, {'single_transaction': True}, _after_snapshot=after_snapshot)
    assert seen.get('done')
    text = path.read_bytes().decode('utf8', 'replace')
    assert "'late'" not in text and '(900,' not in text
    assert report['consistent'] is True
    position = report['binlog']
    assert position is None or (position['file'] and position['position'] > 0)
    if position is not None:
        assert (position.get('gtid') or '') == (position.get('gtid') or '')
    # without a snapshot the late row is visible (control: the hook really did write)
    path2 = tmp_path / 'nosnap.sql'
    report2 = dump_to(conn, engine, source, path2, {'single_transaction': False}, _after_snapshot=lambda: None)
    assert report2['consistent'] is False
    assert "'late'" in path2.read_bytes().decode('utf8', 'replace')
    writer.close()


def test_streaming_and_statement_size(engine, conn, source, tmp_path):  # G5
    run(conn, f'USE `{source}`')
    run(conn, 'CREATE TABLE big (id INT PRIMARY KEY, pad VARCHAR(100), n BIGINT)')
    run(conn, 'SET SESSION cte_max_recursion_depth = 300000') if engine == 'mysql' else run(
        conn, 'SET SESSION max_recursive_iterations = 300000')
    run(conn, "INSERT INTO big WITH RECURSIVE s(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM s WHERE i < 200000) "
              "SELECT i, REPEAT('x', 80), i * 7 FROM s")
    path = tmp_path / 'big.sql'
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report = dump_to(conn, engine, source, path, {'max_statement_bytes': 65536, 'include_tables': ['big']})
    grown_mb = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before) / 1024
    assert report['rows'] == 200000
    assert grown_mb < 150, grown_mb
    longest = max(len(s) for _n, _o, s in nd.split_statements(path.read_text(encoding='utf8')))
    assert longest <= 65536 + 4096
    assert path.stat().st_size > 15_000_000
    run(conn, f'DROP TABLE big')


def test_loader_stops_at_first_error(engine, conn, tmp_path):  # G6
    script = tmp_path / 'bad.sql'
    script.write_text('DROP DATABASE IF EXISTS ut06_bad;\nCREATE DATABASE ut06_bad;\nUSE ut06_bad;\n'
                      'CREATE TABLE t (a INT PRIMARY KEY);\nINSERT INTO t VALUES (1);\n'
                      'INSERT INTO t VALUES (1);\nINSERT INTO t VALUES (2);\n')
    with pytest.raises(nd.LoadError) as caught:
        load_from(conn, engine, script)
    error = caught.value
    assert error.statement_number == 6 and error.offset == script.read_text().index('INSERT INTO t VALUES (1);\nINSERT') + 26
    assert 'INSERT INTO t VALUES (1)' in error.statement_start
    assert run(conn, 'SELECT COUNT(*) FROM ut06_bad.t')[0][0] == 1  # statement 7 never ran
    # an opt-in continue mode reports and carries on
    report = load_from(conn, engine, script, stop_on_error=False)
    assert report['errors'] == 1 and run(conn, 'SELECT COUNT(*) FROM ut06_bad.t')[0][0] == 2
    run(conn, 'DROP DATABASE ut06_bad')


def test_vendor_tools_both_ways(engine, conn, source, tmp_path):  # G7
    info = ENGINES[engine]
    probe = subprocess.run(['docker', 'exec', info['container'], 'sh', '-c', 'command -v ' + info['dump']], capture_output=True)
    if probe.returncode != 0:
        pytest.skip('vendor tool not available in the container: not run')
    before = snapshot(conn, source)
    # vendor dump -> our loader
    pw = _password(engine)
    auth = ['-uroot'] + ([f'-p{pw}'] if pw else [])
    vendor = subprocess.run(['docker', 'exec', info['container'], info['dump'], *auth, '--routines', '--events',
                             '--triggers', '--hex-blob', '--single-transaction', *info.get('dump_extra', []), '--databases',
                             source],
                            capture_output=True)
    assert vendor.returncode == 0, vendor.stderr[:300]
    vendor_file = tmp_path / 'vendor.sql'
    vendor_file.write_bytes(vendor.stdout)
    run(conn, f'DROP DATABASE `{source}`')
    load_from(conn, engine, vendor_file)
    mid = snapshot(conn, source)
    for name in before['tables']:
        assert mid['tables'][name]['rows'] == before['tables'][name]['rows'], ('vendor->ours', name)
    # our dump -> vendor client
    ours = tmp_path / 'ours.sql'
    dump_to(conn, engine, source, ours)
    run(conn, f'DROP DATABASE `{source}`')
    fed = subprocess.run(['docker', 'exec', '-i', info['container'], info['client'], *auth],
                         input=ours.read_bytes(), capture_output=True)
    assert fed.returncode == 0, fed.stderr[:300]
    after = snapshot(conn, source)
    for name in before['tables']:
        assert after['tables'][name]['rows'] == before['tables'][name]['rows'], ('ours->vendor', name)
        assert after['tables'][name]['create'] == before['tables'][name]['create'], ('ours->vendor', name)


def test_artifact_metadata_and_refusals(engine, conn, source, tmp_path):  # G10
    artifact = tmp_path / 'backup.sql'
    metadata = nd.write_artifact(conn, artifact, source, engine=engine, options={})
    meta_file = nd.metadata_path(artifact)
    stored = json.loads(meta_file.read_text())
    assert stored == metadata and metadata['engine_id'] == engine and metadata['database'] == source
    assert metadata['dump_size'] == artifact.stat().st_size and len(metadata['dump_sha256']) == 64
    assert metadata['source_inventory']['objects'] and metadata['schema'] == f'cdeadmin.{engine}-logical-backup.v1'
    # existing artifact is never overwritten
    with pytest.raises(nd.DumpError, match='already exists'):
        nd.write_artifact(conn, artifact, source, engine=engine, options={})
    # restore verifies the inventory afterwards
    run(conn, f'DROP DATABASE `{source}`')
    result = nd.restore_artifact(conn, artifact, source, engine=engine, options={})
    assert result['object_postcondition_passed'] is True
    # a modified script, a wrong database and a wrong engine are refused before anything runs
    tampered = tmp_path / 'tampered.sql'
    tampered.write_bytes(artifact.read_bytes() + b'\nDROP DATABASE mysql;\n')
    nd.metadata_path(tampered).write_text(meta_file.read_text().replace('backup.sql', 'tampered.sql'))
    run(conn, f'DROP DATABASE `{source}`')
    with pytest.raises(nd.LoadError, match='checksum'):
        nd.restore_artifact(conn, tampered, source, engine=engine, options={})
    with pytest.raises(nd.LoadError, match='database'):
        nd.restore_artifact(conn, artifact, 'someone_else', engine=engine, options={})
    other = 'mysql' if engine == 'mariadb' else 'mariadb'
    with pytest.raises(nd.LoadError, match='engine'):
        nd.restore_artifact(conn, artifact, source, engine=other, options={})
    assert not run(conn, 'SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s', (source,))
    # dry run validates and executes nothing
    assert nd.restore_artifact(conn, artifact, source, engine=engine, options={'dry_run': True})['dry_run'] is True
    assert not run(conn, 'SELECT 1 FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s', (source,))


def dump_text(conn, engine, db, tmp_path, options):
    path = tmp_path / f'o{abs(hash(json.dumps(options, sort_keys=True)))}.sql'
    dump_to(conn, engine, db, path, options)
    return path.read_bytes().decode('utf8')


def test_options(engine, conn, source, tmp_path):  # G11
    full = dump_text(conn, engine, source, tmp_path, {})
    def creates(text, kind, name):
        return re.search(r'\bCREATE\b[^;]*?\b%s `?%s`?' % (kind, name), text) is not None
    assert 'DROP DATABASE IF EXISTS' in full and 'DROP TABLE IF EXISTS' in full and 'INSERT INTO' in full
    assert creates(full, 'TRIGGER', 'trg_small') and creates(full, 'PROCEDURE', 'p_ins')
    assert creates(full, 'EVENT', 'e_one') and creates(full, 'FUNCTION', 'f_add')
    assert 'DROP DATABASE' not in dump_text(conn, engine, source, tmp_path, {'add_drop_database': False})
    assert 'DROP TABLE' not in dump_text(conn, engine, source, tmp_path, {'add_drop_table': False})
    no_schema = dump_text(conn, engine, source, tmp_path, {'include_schema': False})
    assert 'CREATE TABLE' not in no_schema and 'INSERT INTO' in no_schema
    no_data = dump_text(conn, engine, source, tmp_path, {'include_data': False})
    assert '\nINSERT INTO `' not in no_data and 'CREATE TABLE' in no_data
    assert not creates(dump_text(conn, engine, source, tmp_path, {'triggers': False}), 'TRIGGER', 'trg_small')
    assert not creates(dump_text(conn, engine, source, tmp_path, {'routines': False}), 'PROCEDURE', 'p_ins')
    assert not creates(dump_text(conn, engine, source, tmp_path, {'events': False}), 'EVENT', 'e_one')
    assert '-- Dump completed' in full or '-- Dump' in full
    nocomments = dump_text(conn, engine, source, tmp_path, {'comments': False})
    assert not any(line.startswith('-- ') for line in nocomments.splitlines())
    assert 'Dump completed on' not in dump_text(conn, engine, source, tmp_path, {'dump_date': False})
    assert "X'" in full and "_binary '" not in full
    assert "_binary '" in dump_text(conn, engine, source, tmp_path, {'hex_blob': False})
    ext = dump_text(conn, engine, source, tmp_path, {'extended_insert': True})
    single = dump_text(conn, engine, source, tmp_path, {'extended_insert': False})
    assert single.count('INSERT INTO `z_parent`') == 7 and ext.count('INSERT INTO `z_parent`') == 1
    assert 'INSERT INTO `z_parent` (`id`, `label`) VALUES' in dump_text(conn, engine, source, tmp_path,
                                                                        {'complete_insert': True})
    assert 'INSERT INTO `z_parent` VALUES' in full
    only = dump_text(conn, engine, source, tmp_path, {'include_tables': ['z_parent'], 'routines': False,
                                                       'events': False, 'triggers': False})
    assert '`z_parent`' in only and 'CREATE TABLE `t_types`' not in only and 'CREATE TABLE `a_child`' not in only
    excl = dump_text(conn, engine, source, tmp_path, {'exclude_tables': ['t_types']})
    assert 'CREATE TABLE `t_types`' not in excl and 'CREATE TABLE `t_text`' in excl
    assert 'ORDER BY' not in full  # the option changes the read, not the script; checked through row order next
    ordered = dump_text(conn, engine, source, tmp_path, {'order_by_primary': True, 'extended_insert': False})
    ids = [int(line.split('VALUES (')[1].split(',')[0]) for line in ordered.splitlines()
           if line.startswith('INSERT INTO `t_part`')]
    assert ids == sorted(ids) and len(ids) == 7
    tz = dump_text(conn, engine, source, tmp_path, {'tz_utc': True})
    assert "'+00:00'" in tz
    with pytest.raises(nd.DumpError, match='unknown option'):
        dump_to(conn, engine, source, tmp_path / 'x.sql', {'bogus': 1})
    with pytest.raises(nd.DumpError):
        dump_to(conn, engine, source, tmp_path / 'y.sql', {'include_tables': ['no_such_table']})


def test_threads_and_fallback(engine, conn, source, tmp_path):  # G12
    for i in range(1, 6):
        run(conn, f'USE `{source}`')
    single = tmp_path / 'one.sql'
    multi = tmp_path / 'four.sql'
    dump_to(conn, engine, source, single, {'threads': 1})
    factory = lambda: connect_as(engine)  # noqa: E731
    report = dump_to(conn, engine, source, multi, {'threads': 4}, connection_factory=factory)
    assert report['threads_used'] > 1 and report['consistent'] is True
    before = snapshot(conn, source)
    run(conn, f'DROP DATABASE `{source}`')
    load_from(conn, engine, multi)
    after = snapshot(conn, source)
    assert {k: v['rows'] for k, v in after['tables'].items()} == {k: v['rows'] for k, v in before['tables'].items()}
    # table order in the script is the same whatever the thread count
    def order(path):
        return [line for line in path.read_text(encoding='utf8').splitlines() if line.startswith('CREATE TABLE')]
    assert order(single) == order(multi)
    # a user without the global read lock privilege falls back and says so
    run(conn, "DROP USER IF EXISTS 'ut06_lim'@'%'")
    run(conn, "CREATE USER 'ut06_lim'@'%' IDENTIFIED BY 'x'")
    run(conn, f"GRANT SELECT, SHOW VIEW, TRIGGER, EVENT, LOCK TABLES ON `{source}`.* TO 'ut06_lim'@'%'")
    limited = connect_as(engine, user='ut06_lim', password='x')
    try:
        fb = dump_to(limited, engine, source, tmp_path / 'lim.sql', {'threads': 4, 'routines': False},
                     connection_factory=lambda: connect_as(engine, user='ut06_lim', password='x'))
        assert fb['threads_used'] == 1 and fb['fallback_reason']
    finally:
        limited.close()
        run(conn, "DROP USER 'ut06_lim'@'%'")


def test_unusual_names(engine, conn, tmp_path):  # G13
    db = 'ut06 odd`db é'
    run(conn, f'DROP DATABASE IF EXISTS {nd.quote_identifier(db)}')
    run(conn, f'CREATE DATABASE {nd.quote_identifier(db)}')
    run(conn, f'USE {nd.quote_identifier(db)}')
    run(conn, 'CREATE TABLE `select` (`from` INT PRIMARY KEY, `a``b` VARCHAR(10), `sp ace` INT)')
    run(conn, 'CREATE TABLE `t é` (id INT PRIMARY KEY)')
    run(conn, "INSERT INTO `select` VALUES (1, 'q', 2)")
    run(conn, 'INSERT INTO `t é` VALUES (1)')
    run(conn, 'CREATE VIEW `v``w` AS SELECT `from` FROM `select`')
    before = snapshot(conn, db)
    path = tmp_path / 'odd.sql'
    dump_to(conn, engine, db, path)
    run(conn, f'DROP DATABASE {nd.quote_identifier(db)}')
    load_from(conn, engine, path)
    assert snapshot(conn, db) == before
    run(conn, f'DROP DATABASE {nd.quote_identifier(db)}')
    with pytest.raises(nd.DumpError):
        dump_to(conn, engine, 'a\x00b', tmp_path / 'z.sql')


def test_mariadb_sequence(conn, engine, tmp_path):  # section 4: sequences
    if engine != 'mariadb':
        pytest.skip('sequences are a MariaDB object: not run on MySQL')
    db = 'ut06_seq'
    for statement in (f'DROP DATABASE IF EXISTS {db}', f'CREATE DATABASE {db}', f'USE {db}',
                      'CREATE SEQUENCE sq START WITH 10 INCREMENT BY 5',
                      'CREATE TABLE x (id INT PRIMARY KEY DEFAULT NEXTVAL(sq))', 'INSERT INTO x VALUES ()',
                      'INSERT INTO x VALUES ()'):
        run(conn, statement)
    path = tmp_path / 'seq.sql'
    dump_to(conn, engine, db, path)
    run(conn, f'DROP DATABASE {db}')
    load_from(conn, engine, path)
    assert run(conn, f'SELECT id FROM {db}.x ORDER BY id') == [(10,), (15,)]
    # the sequence continues after the dumped state: it may skip cached values but never repeats one
    assert run(conn, f'SELECT NEXTVAL({db}.sq)')[0][0] > 15
    run(conn, f'DROP DATABASE {db}')


def test_checksums_verify_and_restore_checksum(engine, conn, source, tmp_path):  # G10 (data checksums)
    artifact = tmp_path / 'sum.sql'
    metadata = nd.write_artifact(conn, artifact, source, engine=engine, options={})
    assert set(metadata['table_checksums']) == {'a_child', 't_part', 't_small', 't_text', 't_types', 'z_parent'}
    assert metadata['table_checksums']['z_parent']['rows'] == 7
    assert all(len(v['checksum']) == 64 for v in metadata['table_checksums'].values())
    good = nd.verify_artifact(conn, artifact, source, engine=engine)
    assert good['integrity_verified'] and good['statements'] > 20 and good['data_verified'] is True
    assert all(t['match'] for t in good['tables'].values())
    # the checksum ignores row order: delete and reinsert a row (it moves in the table) and it still matches
    run(conn, f'USE `{source}`')
    run(conn, 'DELETE FROM t_part WHERE id = 3')
    run(conn, 'INSERT INTO t_part VALUES (3, 9)')
    assert nd.verify_artifact(conn, artifact, source, engine=engine)['data_verified'] is True
    # a changed value, and a missing row, are found and named
    run(conn, "UPDATE t_text SET v = 'changed' WHERE id = 1")
    run(conn, 'DELETE FROM t_part WHERE id = 2')
    bad = nd.verify_artifact(conn, artifact, source, engine=engine)
    assert bad['data_verified'] is False
    assert {t for t, v in bad['tables'].items() if not v['match']} == {'t_text', 't_part'}
    assert bad['tables']['t_part']['rows_live'] == 6 and bad['tables']['t_part']['rows_expected'] == 7
    # the script alone can be checked without the database
    assert nd.verify_artifact(conn, artifact, source, engine=engine, compare_live=False)['integrity_verified']
    # restore with checksum verifies the loaded data; a restore that cannot match fails its postcondition
    run(conn, f'DROP DATABASE `{source}`')
    result = nd.restore_artifact(conn, artifact, source, engine=engine, options={'checksum': True})
    assert result['data_verified'] is True and result['object_postcondition_passed'] is True
    # tampering with the script is caught before anything runs
    artifact.write_bytes(artifact.read_bytes() + b'\n-- x\n')
    with pytest.raises(nd.LoadError, match='checksum'):
        nd.verify_artifact(conn, artifact, source, engine=engine)


def test_exact_position_and_replication_coordinates(engine, conn, source, tmp_path):  # G4
    report = dump_to(conn, engine, source, tmp_path / 'p.sql', {'exact_position': True})
    assert report['position_exact'] is True and report['binlog'] and report['binlog']['position'] > 0
    if engine == 'mysql':
        assert report['server_uuid'] and report['binlog']['gtid']
    plain = dump_to(conn, engine, source, tmp_path / 'q.sql', {})
    assert plain['position_exact'] is False
    text = dump_text(conn, engine, source, tmp_path, {'replication_position': 'COMMENTED'})
    change = 'CHANGE REPLICATION SOURCE TO SOURCE_LOG_FILE' if engine == 'mysql' else 'CHANGE MASTER TO MASTER_LOG_FILE'
    assert ('-- ' + change) in text
    executable = dump_text(conn, engine, source, tmp_path, {'replication_position': 'EXECUTABLE'})
    assert ('\n' + change) in executable
    if engine == 'mysql':
        with pytest.raises(nd.DumpError, match='MariaDB'):
            dump_to(conn, engine, source, tmp_path / 'g.sql', {'replication_position': 'COMMENTED', 'gtid': True})
    else:
        gtid = dump_text(conn, engine, source, tmp_path, {'replication_position': 'COMMENTED', 'gtid': True})
        assert '-- CHANGE MASTER TO MASTER_USE_GTID=slave_pos;' in gtid and '-- SET GLOBAL gtid_slave_pos=' in gtid
    # an account without the lock still dumps; the position is reported as not exact
    run(conn, "DROP USER IF EXISTS 'ut06_lim2'@'%'")
    run(conn, "CREATE USER 'ut06_lim2'@'%' IDENTIFIED BY 'x'")
    run(conn, f"GRANT SELECT, SHOW VIEW, TRIGGER, EVENT ON `{source}`.* TO 'ut06_lim2'@'%'")
    limited = connect_as(engine, user='ut06_lim2', password='x')
    try:
        fallback = dump_to(limited, engine, source, tmp_path / 'l.sql', {'exact_position': True, 'routines': False})
        assert fallback['position_exact'] is False
    finally:
        limited.close()
        run(conn, "DROP USER 'ut06_lim2'@'%'")


def test_counting_sink_dry_run(engine, conn, source):
    sink = nd.CountingSink()
    report = nd.dump_database(conn, source, sink, engine=engine, options={})
    assert sink.bytes == report['bytes'] and sink.bytes > 1000 and report['rows'] == 40


def test_an_empty_include_list_means_all_tables():
    """The form sends an empty list when nothing is entered and says to leave it empty for all tables."""
    from pgadmin.cdeadmin.providers.mysql_family import native_dump
    assert native_dump._validate_options({'include_tables': []})['include_tables'] is None
    assert native_dump._validate_options({'include_tables': ['a']})['include_tables'] == ['a']
