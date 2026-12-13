"""UT-07 verification suite: native MySQL/MariaDB binary-log reader (docs/UT-07_MYSQL_MARIADB_NATIVE_BINLOG_READER.md).

Live tests read from sr-live-mysql (9.7.0) and sr-live-mariadb (12.2.2) and replay into two disposable targets:

    docker run -d --rm --name ut07-target-mysql -e MYSQL_ROOT_PASSWORD=ut07target -p 127.0.0.1:56010:3306 \
        mysql:9.7.0 --gtid-mode=ON --enforce-gtid-consistency=ON --log-bin=binlog --server-id=77
    docker run -d --rm --name ut07-target-mariadb -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 \
        -p 127.0.0.1:56011:3306 mariadb:12.2.2 --log-bin=binlog --server-id=78

A test whose server is not reachable is reported "not run". The server files and ``SHOW BINLOG EVENTS`` are the oracles;
no vendor binary-log tool is called.
"""
import functools
import struct
import subprocess
import threading
import time
import zlib

import pytest

from pgadmin.cdeadmin.providers.mysql_family import binlog_format as bf
from pgadmin.cdeadmin.providers.mysql_family import binlog_replay as br
from pgadmin.cdeadmin.providers.mysql_family import binlog_stream as bs

try:
    import mysql.connector  # noqa: F401
except ImportError:  # pragma: no cover
    pytest.skip('mysql-connector-python not installed: not run', allow_module_level=True)

SOURCES = {
    'mariadb': {'port': 56002, 'container': 'sr-live-mariadb', 'password': '', 'engine': 'mariadb'},
    'mysql': {'port': 56003, 'container': 'sr-live-mysql', 'password': None, 'engine': 'mysql'},
}
TARGETS = {
    'mariadb': {'port': 56011, 'password': ''},
    'mysql': {'port': 56010, 'password': 'ut07target'},
}
DATADIR = '/var/lib/mysql'
DB = 'ut07src'
SUM = ("SELECT COUNT(*),COALESCE(SUM(CRC32(CONCAT_WS('|',id,v,HEX(b),d,ts))),0) FROM " + DB + ".t")


@functools.cache
def _password(name):
    spec = SOURCES[name]
    if spec['password'] is not None:
        return spec['password']
    out = subprocess.run(['docker', 'inspect', spec['container'], '--format', '{{range .Config.Env}}{{println .}}{{end}}'],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('MYSQL_ROOT_PASSWORD='):
            return line.split('=', 1)[1]
    return ''


def open_source(name):
    try:
        return bs.connect(host='127.0.0.1', port=SOURCES[name]['port'], user='root', password=_password(name))
    except Exception as error:
        pytest.skip('%s source not reachable: not run (%s)' % (name, type(error).__name__))


def open_target(name):
    spec = TARGETS[name]
    try:
        return bs.connect(host='127.0.0.1', port=spec['port'], user='root', password=spec['password'])
    except Exception as error:
        pytest.skip('%s replay target not reachable: not run (%s)' % (name, type(error).__name__))


def q(connection, sql, args=None):
    cursor = connection.cursor()
    cursor.execute(sql, args)
    rows = cursor.fetchall() if cursor.with_rows else []
    cursor.close()
    return rows


@pytest.fixture(params=['mysql', 'mariadb'])
def name(request):
    return request.param


@pytest.fixture
def source(name):
    connection = open_source(name)
    yield connection
    connection.close()


def flush(connection):
    q(connection, 'FLUSH BINARY LOGS')


def current_log(connection, name):
    row = q(connection, 'SHOW BINARY LOG STATUS' if name == 'mysql' else 'SHOW BINLOG STATUS')[0]
    return row[0], int(row[1])


def fetch_closed(name, log, size, directory, *, server_id=4301):
    connection = open_source(name)
    try:
        bs.prepare_session(connection, name)
        destination = str(directory / log)
        bs.dump_closed_log(connection, name, log, destination, server_id=server_id, expected_size=size)
        return destination
    finally:
        connection.close()


def closed_after(connection, first):
    rows = [(row[0], int(row[1])) for row in q(connection, 'SHOW BINARY LOGS')]
    return [row for row in rows[:-1] if row[0] >= first]


def workload(connection, name, *, statement_format=False):
    """Create and fill a schema; return its checksum row and the pre-DDL position."""
    q(connection, 'DROP DATABASE IF EXISTS ' + DB)
    flush(connection)
    start = current_log(connection, name)
    if statement_format:
        q(connection, "SET SESSION binlog_format='STATEMENT'")
    steps = [
        'CREATE DATABASE ' + DB + ' DEFAULT CHARACTER SET utf8mb4',
        'CREATE TABLE ' + DB + '.t (id INT AUTO_INCREMENT PRIMARY KEY, v VARCHAR(50), b BLOB, d DOUBLE, ts DATETIME(6)) ENGINE=InnoDB',
        "INSERT INTO " + DB + ".t (v,b,d,ts) VALUES ('a\\'b',X'00ff10',1.5,'2026-01-02 03:04:05.123456'),('é日本',NULL,-0.0,NULL)",
        "UPDATE " + DB + ".t SET v=CONCAT(v,'x') WHERE id=1",
        'DELETE FROM ' + DB + '.t WHERE id=2',
        'SET @u:=5',
        "INSERT INTO " + DB + ".t (v,d) VALUES ('uv',@u+RAND()*0)",
        'CREATE PROCEDURE ' + DB + '.p() BEGIN SELECT 1; SELECT 2; END',
    ]
    for step in steps:
        q(connection, step)
    q(connection, 'START TRANSACTION')
    q(connection, 'INSERT INTO ' + DB + ".t (v) VALUES ('tx1'),('tx2')")
    q(connection, 'INSERT INTO ' + DB + ".t (v) VALUES ('tx3')")
    q(connection, 'COMMIT')
    checksum = q(connection, SUM)
    flush(connection)
    return start, checksum


def collations(target, name):
    return br.fetch_collations(target) if name == 'mariadb' else None


def reset_target(target, name):
    q(target, 'DROP DATABASE IF EXISTS ' + DB)
    q(target, 'RESET BINARY LOGS AND GTIDS' if name == 'mysql' else 'RESET MASTER')


def apply(target, statements):
    cursor = target.cursor()
    for item in statements:
        if item.sql:
            cursor.execute(item.sql)
            if cursor.with_rows:
                cursor.fetchall()
    cursor.close()


def make_event(kind, body, *, checksum=True, server_id=1, timestamp=1, position=0):
    size = bf.HEADER_LENGTH + len(body) + (4 if checksum else 0)
    head = struct.pack('<IBIIIH', timestamp, kind, server_id, size, position + size, 0)
    raw = head + body
    if checksum:
        raw += struct.pack('<I', zlib.crc32(raw) & 0xFFFFFFFF)
    return raw


def fake_format_description(version='9.7.0', checksum=True):
    lengths = bytes([56, 13, 0, 8, 0, 18, 0, 4, 4, 4, 4, 18, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    body = struct.pack('<H', 4) + version.encode().ljust(50, b'\0') + struct.pack('<IB', 1, 19) + lengths
    body += bytes([1 if checksum else 0])
    if not checksum:
        return make_event(15, body + b'\x11\x22\x33\x44', checksum=False)
    size = bf.HEADER_LENGTH + len(body) + 4
    head = struct.pack('<IBIIIH', 1, 15, 1, size, size, 0)
    raw = head + body
    return raw + struct.pack('<I', zlib.crc32(raw) & 0xFFFFFFFF)


# --------------------------------------------------------------------------------------------
# G1  Byte-exact retrieval of closed logs
# --------------------------------------------------------------------------------------------

def test_g1_closed_log_is_byte_identical_to_the_server_file(name, source, tmp_path):
    flush(source)
    q(source, 'CREATE DATABASE IF NOT EXISTS ut07g1')
    q(source, 'CREATE TABLE IF NOT EXISTS ut07g1.t (a INT)')
    q(source, 'INSERT INTO ut07g1.t VALUES (1)')
    q(source, 'DROP DATABASE ut07g1')
    flush(source)
    log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]
    path = fetch_closed(name, log, size, tmp_path)
    reference = subprocess.run(['docker', 'exec', SOURCES[name]['container'], 'cat', DATADIR + '/' + log],
                               capture_output=True).stdout
    assert open(path, 'rb').read() == reference
    with open(path, 'rb') as stream:
        summary = bf.verify_stream(stream)
    assert summary['checksum'] == 'crc32' and summary['events'] > 3


# --------------------------------------------------------------------------------------------
# G2  Events agree with SHOW BINLOG EVENTS
# --------------------------------------------------------------------------------------------

def test_g2_events_match_show_binlog_events(name, source, tmp_path):
    flush(source)
    q(source, 'CREATE DATABASE IF NOT EXISTS ut07g2')
    q(source, 'CREATE TABLE ut07g2.t (a INT PRIMARY KEY)')
    q(source, 'INSERT INTO ut07g2.t VALUES (1),(2)')
    q(source, 'DROP DATABASE ut07g2')
    flush(source)
    log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]
    path = fetch_closed(name, log, size, tmp_path)
    server = q(source, "SHOW BINLOG EVENTS IN '%s' LIMIT 1000" % log)
    with open(path, 'rb') as stream:
        mine = list(bf.read_events(stream))
    assert [(event.position, event.end_position) for event in mine] == [(int(row[1]), int(row[4])) for row in server]
    expected = {'Format_desc': 15, 'Previous_gtids': 35, 'Gtid': {'mysql': 33, 'mariadb': 162}[name], 'Query': 2,
                'Table_map': 19, 'Xid': 16, 'Rotate': 4, 'Binlog_checkpoint': 161, 'Gtid_list': 163,
                'Anonymous_Gtid': 34, 'Stop': 3, 'Annotate_rows': 160}
    for event, row in zip(mine, server):
        kind = row[2]
        if kind in expected:
            assert event.type_code == expected[kind], (kind, event.name)
        elif kind.endswith('_rows') or kind.startswith(('Write_rows', 'Update_rows', 'Delete_rows')):
            assert event.type_code in bf.ROWS_EVENTS


# --------------------------------------------------------------------------------------------
# G3  Integrity: checksum, truncation, framing
# --------------------------------------------------------------------------------------------

def _tiny_log(tmp_path, *, checksum=True):
    fde = fake_format_description(checksum=checksum)
    xid = make_event(16, struct.pack('<Q', 7), checksum=checksum, position=4 + len(fde))
    path = tmp_path / 'tiny.000001'
    path.write_bytes(bf.MAGIC + fde + xid)
    return path


def test_g3_synthetic_log_decodes_and_detects_both_checksum_modes(tmp_path):
    for checksum in (True, False):
        path = _tiny_log(tmp_path, checksum=checksum)
        with open(path, 'rb') as stream:
            events = list(bf.read_events(stream))
        assert [event.name for event in events] == ['FORMAT_DESCRIPTION', 'XID']
        assert bf.decode_xid(events[1]) == 7
        assert (events[1].checksum_ok is True) == checksum


def test_g3_corruption_and_truncation_are_refused(tmp_path):
    path = _tiny_log(tmp_path)
    data = bytearray(path.read_bytes())
    flipped = bytearray(data)
    flipped[-6] ^= 0x01
    (tmp_path / 'flip').write_bytes(bytes(flipped))
    with open(tmp_path / 'flip', 'rb') as stream, pytest.raises(bf.BinlogFormatError, match='checksum'):
        list(bf.read_events(stream))
    (tmp_path / 'cut').write_bytes(bytes(data[:-3]))
    with open(tmp_path / 'cut', 'rb') as stream, pytest.raises(bf.BinlogFormatError, match='truncated'):
        list(bf.read_events(stream))
    (tmp_path / 'magic').write_bytes(b'xxxx' + bytes(data[4:]))
    with open(tmp_path / 'magic', 'rb') as stream, pytest.raises(bf.BinlogFormatError, match='magic'):
        list(bf.read_events(stream))
    (tmp_path / 'nofde').write_bytes(bf.MAGIC + make_event(16, struct.pack('<Q', 1)))
    with open(tmp_path / 'nofde', 'rb') as stream, pytest.raises(bf.BinlogFormatError, match='format description'):
        list(bf.read_events(stream))


def test_g3_live_log_corruption_is_detected(name, source, tmp_path):
    flush(source)
    q(source, 'CREATE DATABASE IF NOT EXISTS ut07g3')
    q(source, 'DROP DATABASE ut07g3')
    flush(source)
    log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]
    path = fetch_closed(name, log, size, tmp_path)
    data = bytearray(open(path, 'rb').read())
    data[len(data) // 2] ^= 0x40
    broken = tmp_path / 'broken'
    broken.write_bytes(bytes(data))
    with open(broken, 'rb') as stream, pytest.raises(bf.BinlogFormatError):
        bf.verify_stream(stream)


# --------------------------------------------------------------------------------------------
# G4  Payload decoders
# --------------------------------------------------------------------------------------------

def test_g4_query_status_variables_and_gtid_sets():
    status = (b'\x00' + struct.pack('<I', 0) + b'\x01' + struct.pack('<Q', 5) + b'\x04' + struct.pack('<HHH', 255, 255, 255))
    body = struct.pack('<IIBHH', 9, 0, 3, 0, len(status)) + status + b'app\0' + b'SELECT 1'
    event = bf.Event(0, 2, 'QUERY', 1, 1, 0, 0, 0, body, b'')
    decoded = bf.decode_query(event)
    assert decoded['database'] == b'app' and decoded['sql'] == b'SELECT 1'
    assert decoded['sql_mode'] == 5 and decoded['charset'] == {'client': 255, 'connection': 255, 'server': 255}
    overflow = b'\x0c\xfe' + b'\x01' + struct.pack('<Q', 7)     # DROP DATABASE: 254 means "too many to list", no names follow
    body = struct.pack('<IIBHH', 9, 0, 3, 0, len(overflow)) + overflow + b'app\0' + b'DROP DATABASE x'
    decoded = bf.decode_query(bf.Event(0, 2, 'QUERY', 1, 1, 0, 0, 0, body, b''))
    assert decoded['status']['updated_db_names'] == [] and decoded['sql_mode'] == 7
    unknown = struct.pack('<IIBHH', 9, 0, 0, 0, 2) + b'\x63\x00' + b'\0' + b'x'
    with pytest.raises(bf.BinlogFormatError, match='Unknown query status'):
        bf.decode_query(bf.Event(0, 2, 'QUERY', 1, 1, 0, 0, 0, unknown, b''))
    gtids = bf.GtidSet.parse('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa:1-5:9,bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb:3')
    assert gtids.contains('AAAAAAAA-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 9) and not gtids.contains('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 6)
    with pytest.raises(bf.BinlogFormatError):
        bf.GtidSet.parse('not-a-uuid:1')


def test_g4_previous_gtids_and_gtid_events_match_the_server(source, name, tmp_path):
    flush(source)
    if name == 'mysql':
        q(source, 'CREATE DATABASE IF NOT EXISTS ut07g4')
        q(source, 'DROP DATABASE ut07g4')
        executed = q(source, 'SELECT @@global.gtid_executed')[0][0]
        flush(source)
        log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]
        path = fetch_closed(name, log, size, tmp_path)
        with open(path, 'rb') as stream:
            events = list(bf.read_events(stream))
        previous = [event for event in events if event.type_code == 35][0]
        got = bf.gtid_set_from_previous(bf.decode_previous_gtids(previous))
        gtid_events = [bf.decode_gtid(event) for event in events if event.type_code == 33]
        assert gtid_events and all(item['text'] for item in gtid_events)
        want = bf.GtidSet.parse(executed)
        last = gtid_events[-1]
        assert want.contains(last['uuid'], last['number'])
        assert got and all(want.contains(sid, ranges[-1][1]) for sid, ranges in got.ranges.items())
    else:
        q(source, 'CREATE DATABASE IF NOT EXISTS ut07g4')
        position = q(source, 'SELECT @@gtid_binlog_pos')[0][0]
        q(source, 'DROP DATABASE ut07g4')
        flush(source)
        log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]
        path = fetch_closed(name, log, size, tmp_path)
        with open(path, 'rb') as stream:
            events = list(bf.read_events(stream))
        texts = [bf.decode_gtid(event)['text'] for event in events if event.type_code == 162]
        assert texts and position in texts
        listed = [event for event in events if event.type_code == 163]
        assert listed and all('-' in text for text in bf.decode_mariadb_gtid_list(listed[0]))


# --------------------------------------------------------------------------------------------
# G5/G6  Replay is exact, row and statement formats, transactions and session state
# --------------------------------------------------------------------------------------------

def test_g5_replay_rebuilds_the_schema_exactly(name, source, tmp_path):
    target = open_target(name)
    try:
        start, want = workload(source, name)
        logs = closed_after(source, start[0])
        paths = [fetch_closed(name, log, size, tmp_path) for log, size in logs]
        reset_target(target, name)
        replayer = br.Replayer(paths, start_position=start[1], collations=collations(target, name), unresolved_collations='target_default')
        apply(target, replayer.statements())
        assert q(target, SUM) == want
        assert replayer.groups >= 8
        procedures = q(target, "SELECT ROUTINE_NAME FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA='" + DB + "'")
        assert procedures == [('p',)]
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + DB)
        target.close()


def test_g6_statement_format_replay_is_exact(name, source, tmp_path):
    target = open_target(name)
    try:
        start, want = workload(source, name, statement_format=True)
        paths = [fetch_closed(name, log, size, tmp_path) for log, size in closed_after(source, start[0])]
        reset_target(target, name)
        apply(target, br.Replayer(paths, start_position=start[1], collations=collations(target, name), unresolved_collations='target_default').statements())
        assert q(target, SUM) == want
        text = br.render_script(br.Replayer(paths, start_position=start[1]).statements())
        assert 'SET @@session.character_set_client=' in text and 'DELIMITER' in text
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + DB)
        target.close()


def test_g7_gtid_exclusion_and_stop_position(name, source, tmp_path):
    target = open_target(name)
    start_code = 33 if name == 'mysql' else 162
    try:
        start, want = workload(source, name)
        paths = [fetch_closed(name, log, size, tmp_path) for log, size in closed_after(source, start[0])]
        groups = [event for event in _events(paths[0]) if event.type_code == start_code and event.position >= start[1]]
        kwargs = {'collations': collations(target, name), 'unresolved_collations': 'target_default'}
        # stop before the third group: only CREATE DATABASE and CREATE TABLE run
        reset_target(target, name)
        applied = br.Replayer(paths, start_position=start[1], stop_position=groups[2].position, **kwargs)
        apply(target, applied.statements())
        assert applied.groups == 2
        assert q(target, 'SHOW DATABASES LIKE %s', (DB,)) == [(DB,)]
        assert q(target, "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='" + DB + "'") == [(1,)]
        assert q(target, 'SELECT COUNT(*) FROM ' + DB + '.t') == [(0,)]
        # exclude the second group (CREATE TABLE): the table never appears
        reset_target(target, name)
        second = bf.decode_gtid(groups[1])['text']
        extra = {'exclude_gtids': second} if name == 'mysql' else {'exclude_mariadb': [second]}
        excluding = br.Replayer(paths, start_position=start[1], stop_position=groups[2].position, **extra, **kwargs)
        apply(target, excluding.statements())
        assert excluding.skipped_groups == 1
        assert q(target, "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='" + DB + "'") == [(0,)]
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + DB)
        target.close()


def _events(path):
    with open(path, 'rb') as stream:
        return list(bf.read_events(stream))


# --------------------------------------------------------------------------------------------
# G8  Events that cannot be replayed exactly are refused, never skipped
# --------------------------------------------------------------------------------------------

@pytest.mark.parametrize('kind', [26, 38, 9, 18, 165, 166])
def test_g8_unsupported_events_raise(tmp_path, kind):
    fde = fake_format_description()
    odd = make_event(kind, b'\0' * 8, position=4 + len(fde))
    path = tmp_path / 'odd.000001'
    path.write_bytes(bf.MAGIC + fde + odd)
    with pytest.raises(br.ReplayUnsupported):
        list(br.Replayer([str(path)]).statements())


def test_g8_row_events_without_statement_end_are_refused(tmp_path):
    fde = fake_format_description()
    table_map = make_event(19, b'\x01\0\0\0\0\0' + b'\0\0' + b'\x01a\0' + b'\x01t\0' + b'\x01\x03\x00', position=4 + len(fde))
    path = tmp_path / 'rows.000001'
    path.write_bytes(bf.MAGIC + fde + table_map)
    # a lone table map is pending state: ending the log there is a format error
    with pytest.raises(bf.BinlogFormatError):
        list(br.Replayer([str(path)]).statements())


def test_g8_tagged_gtid_is_refused_not_guessed(tmp_path):
    fde = fake_format_description()
    tagged = make_event(42, b'\0' * 30, position=4 + len(fde))
    path = tmp_path / 'tag.000001'
    path.write_bytes(bf.MAGIC + fde + tagged)
    with pytest.raises(br.ReplayUnsupported, match='tagged GTID'):
        list(br.Replayer([str(path)]).statements())


def test_g8_database_ddl_gets_no_use_statement():
    assert br._DATABASE_DDL.match(b'CREATE DATABASE x')
    assert br._DATABASE_DDL.match(b'  /* c */ drop schema if exists x')
    assert not br._DATABASE_DDL.match(b'CREATE TABLE x.t (a INT)')
    assert not br._DATABASE_DDL.match(b'ALTER DATABASE x CHARACTER SET utf8mb4')


# --------------------------------------------------------------------------------------------
# G9  Continuous receiver: a real thread, files equal the server files
# --------------------------------------------------------------------------------------------

def test_g9_receiver_thread_writes_server_identical_files(name, source, tmp_path):
    flush(source)
    q(source, 'CREATE DATABASE IF NOT EXISTS ut07g9')
    first = current_log(source, name)[0]
    connection = open_source(name)
    bs.prepare_session(connection, name)
    seen = []
    receiver = bs.BinlogReceiver(connection, name, first, str(tmp_path), server_id=4302, on_event=lambda e, f: seen.append(e))
    receiver.start()
    try:
        q(source, 'CREATE TABLE IF NOT EXISTS ut07g9.t (a INT)')
        q(source, 'INSERT INTO ut07g9.t VALUES (1)')
        flush(source)
        q(source, 'INSERT INTO ut07g9.t VALUES (2)')
        flush(source)
        deadline = time.time() + 20
        while time.time() < deadline and len(receiver.published()) < 3:
            time.sleep(0.2)
        assert receiver.is_alive() and receiver.error is None
        files = receiver.published()
        assert files[0] == first and len(files) >= 3
    finally:
        receiver.stop()
        receiver.join(10)
        q(source, 'DROP DATABASE IF EXISTS ut07g9')
    assert not receiver.is_alive() and receiver.error is None
    closed = {row[0]: int(row[1]) for row in q(source, 'SHOW BINARY LOGS')}
    for log in files[:2]:
        reference = subprocess.run(['docker', 'exec', SOURCES[name]['container'], 'cat', DATADIR + '/' + log],
                                   capture_output=True).stdout
        assert (tmp_path / log).read_bytes() == reference
        assert len(reference) == closed[log]


# --------------------------------------------------------------------------------------------
# G10  Refusals and hygiene
# --------------------------------------------------------------------------------------------

def test_g10_server_errors_surface_with_native_codes(name, source):
    stream = bs.BinlogStream(source, name, 'no-such-log.999999', 4, server_id=4303)
    with pytest.raises(bs.BinlogStreamError) as caught:
        list(stream.raw_events())
    assert caught.value.code is not None


def test_g10_no_external_process_in_the_product_path(name, source, tmp_path, monkeypatch):
    flush(source)
    q(source, 'CREATE DATABASE IF NOT EXISTS ut07g10')
    q(source, 'DROP DATABASE ut07g10')
    flush(source)
    log, size = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][-2]

    _password(name)     # the test setup may use docker; the product path may not

    def forbidden(*args, **kwargs):
        raise AssertionError('external process started')
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    path = fetch_closed(name, log, size, tmp_path)
    monkeypatch.undo()
    with open(path, 'rb') as stream:
        bf.verify_stream(stream)


def test_g10_source_has_no_vendor_tool_or_subprocess_use():
    import inspect
    for module in (bf, br, bs):
        text = inspect.getsource(module)
        assert 'subprocess' not in text and 'mysqlbinlog' not in text.replace('``mysqlbinlog``', '')
        assert 'mariadb-binlog' not in text


def test_g10_receiver_uses_a_real_thread_and_guards_shared_state():
    import inspect
    text = inspect.getsource(bs.BinlogReceiver)
    assert 'threading.Thread' in text and 'self._lock' in text and 'asyncio' not in text


# --------------------------------------------------------------------------------------------
# G11  Whole-file corpus and the checksum-off format
# --------------------------------------------------------------------------------------------

def test_g11_every_query_gtid_and_table_map_in_a_live_log_decodes(name, source, tmp_path):
    closed = [(row[0], int(row[1])) for row in q(source, 'SHOW BINARY LOGS')][:-1]
    log, size = max((row for row in closed if row[1] < 20_000_000), key=lambda row: row[1])
    path = fetch_closed(name, log, size, tmp_path)
    kinds = {}
    for event in _events(path):
        kinds[event.name] = kinds.get(event.name, 0) + 1
        if event.type_code == 2:
            decoded = bf.decode_query(event)
            assert isinstance(decoded['sql'], bytes)
        elif event.type_code in (33, 34, 162):
            bf.decode_gtid(event)
        elif event.type_code == 19:
            assert bf.decode_table_map(event)['table']
        elif event.type_code in bf.ROWS_EVENTS:
            bf.rows_table_id(event)
    assert sum(kinds.values()) > 30, kinds


def test_g11_checksum_off_logs_decode_on_a_live_server(name, tmp_path):
    target = open_target(name)
    variable = 'binlog_checksum'
    try:
        q(target, 'SET GLOBAL %s=NONE' % variable)
        q(target, 'FLUSH BINARY LOGS')
        q(target, 'CREATE DATABASE IF NOT EXISTS ut07g11')
        q(target, 'DROP DATABASE ut07g11')
        q(target, 'FLUSH BINARY LOGS')
        log, size = [(row[0], int(row[1])) for row in q(target, 'SHOW BINARY LOGS')][-2]
        stream = bs.BinlogStream(target, name, log, 4, server_id=4310)
        assert stream.checksum == bf.CHECKSUM_NONE
        bs.prepare_session(target, name)
        destination = str(tmp_path / log)
        bs.dump_closed_log(target, name, log, destination, server_id=4310, expected_size=size)
        with open(destination, 'rb') as handle:
            summary = bf.verify_stream(handle)
        assert summary['checksum'] == 'none' and summary['events'] > 3
    finally:
        connection = open_target(name)
        q(connection, 'SET GLOBAL %s=CRC32' % variable)
        connection.close()


def test_g11_mariadb_collations_without_ids_are_counted_not_hidden(tmp_path):
    source = open_source('mariadb')
    target = open_target('mariadb')
    try:
        start, want = workload(source, 'mariadb')
        paths = [fetch_closed('mariadb', log, size, tmp_path) for log, size in closed_after(source, start[0])]
        strict = br.Replayer(paths, start_position=start[1], collations=br.fetch_collations(target))
        with pytest.raises(br.ReplayUnsupported, match='cannot be named'):
            list(strict.statements())
        lenient = br.Replayer(paths, start_position=start[1], collations=br.fetch_collations(target),
                              unresolved_collations='target_default')
        list(lenient.statements())
        assert lenient.unresolved_collation_ids
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + DB)
        source.close()
        target.close()


def test_g11_compressed_transaction_payloads_expand_to_their_events(tmp_path):
    target = open_target('mysql')
    try:
        q(target, 'SET GLOBAL binlog_transaction_compression=ON')
        target.close()
        target = open_target('mysql')      # the global applies to sessions opened afterwards
        q(target, 'FLUSH BINARY LOGS')
        q(target, 'DROP DATABASE IF EXISTS ut07g12')
        q(target, 'CREATE DATABASE ut07g12')
        q(target, 'CREATE TABLE ut07g12.t (a INT PRIMARY KEY, b VARCHAR(20))')
        q(target, 'START TRANSACTION')
        q(target, "INSERT INTO ut07g12.t VALUES (1,'x'),(2,'y')")
        q(target, "UPDATE ut07g12.t SET b='z' WHERE a=1")
        q(target, 'COMMIT')
        q(target, 'FLUSH BINARY LOGS')
        log, size = [(row[0], int(row[1])) for row in q(target, 'SHOW BINARY LOGS')][-2]
        bs.prepare_session(target, 'mysql')
        destination = str(tmp_path / log)
        bs.dump_closed_log(target, 'mysql', log, destination, server_id=4311, expected_size=size)
        events = _events(destination)
        payloads = [event for event in events if event.type_code == 40]
        assert payloads, [event.name for event in events]
        inner = list(br._payload_events(payloads[-1]))
        kinds = [raw[4] for raw in inner]
        assert kinds.count(19) == 2 and kinds.count(30) == 1 and kinds.count(31) == 1 and kinds[-1] == 16
        statements = list(br.Replayer([destination]).statements())
        assert sum(1 for item in statements if item.kind == 'rows') == 2
    finally:
        cleanup = open_target('mysql')
        q(cleanup, 'SET GLOBAL binlog_transaction_compression=OFF')
        q(cleanup, 'DROP DATABASE IF EXISTS ut07g12')
        cleanup.close()
