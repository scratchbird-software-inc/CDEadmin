"""UT-07 wiring: the archive and receiver jobs run on the native binary-log reader, verified live.

Same fixtures as ``test_mysql_binlog_reader.py`` (sr-live-mysql 9.7.0 on 56003, sr-live-mariadb 12.2.2 on 56002).
A job test whose server is not reachable is reported "not run".  No vendor binary-log program is started: a guard
on ``subprocess.Popen`` is active in every live test.
"""
import hashlib
import subprocess
import threading
import time
import uuid
from types import SimpleNamespace

import pytest

pytest.importorskip('mysql.connector')

from pgadmin.cdeadmin.providers.mysql_family import binlog_native as bn
from pgadmin.cdeadmin.providers.mysql_family import binlog_stream as bs
from pgadmin.cdeadmin.providers.mysql_family import continuous_binlog as receiver
from pgadmin.cdeadmin.providers.mysql_family import mariadb_binlog_archives as maria
from pgadmin.cdeadmin.providers.mysql_family import mysql_raw_binlog_archives as mysqlraw
from pgadmin.cdeadmin.security import SecretLease
from pgadmin.cdeadmin.workspace.mysql_binlog_jobs import MySQLBinlogJobs

from test_mysql_binlog_reader import DATADIR, SOURCES, _password, open_source, q

ADAPTERS = {'mysql': mysqlraw, 'mariadb': maria}


@pytest.fixture(params=['mysql', 'mariadb'])
def family(request):
    return request.param


@pytest.fixture(autouse=True)
def no_vendor_process(monkeypatch):
    calls = []
    real = subprocess.Popen

    def guard(*args, **kwargs):
        command = args[0] if args else kwargs.get('args')
        if not (isinstance(command, list) and command[:1] == ['docker']):      # the harness itself reads fixtures through docker
            calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(subprocess, 'Popen', guard)
    yield
    assert calls == []


def route_for(family):
    return {'host': '127.0.0.1', 'port': SOURCES[family]['port'], 'user': 'root'}


def lease_for(family):
    escaped = _password(family).replace('\\', '\\\\').replace('"', '\\"')
    return SecretLease(('[client]\npassword="%s"\n' % escaped).encode('utf8'))


def server_file(family, name):
    return subprocess.run(['docker', 'exec', SOURCES[family]['container'], 'cat', DATADIR + '/' + name],
                          capture_output=True).stdout


def flush(connection, times):
    for index in range(times):
        q(connection, 'CREATE DATABASE IF NOT EXISTS ut07wire')
        q(connection, 'CREATE TABLE IF NOT EXISTS ut07wire.t (id INT AUTO_INCREMENT PRIMARY KEY, v VARCHAR(40))')
        q(connection, "INSERT INTO ut07wire.t (v) VALUES ('wiring %d')" % index)
        q(connection, 'FLUSH BINARY LOGS')


def test_native_identity_replaces_the_vendor_program(family):
    identity = ADAPTERS[family].program_identity(None, route_for(family), '/nonexistent')
    assert identity['executable_sha256'] == bn.native_sha256() and identity['execution_host']['kind'] == 'application-host'
    assert identity['tool_version'] == bn.VERSIONS[family]


def test_password_round_trip_and_connection_options():
    for password in ('plain', 'a"b\\c', 'line\nbreak', ''):
        lease = SecretLease(('[client]\npassword="%s"\n' % password.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')).encode())
        assert lease.use(bn.password_of) == password
    options = bn.connect_options({'host': 'h', 'port': 1, 'user': 'u', 'ssl_ca': '/ca', 'ssl_verify_identity': True, 'compress': True}, 'mysql', 'p')
    assert options['ssl_ca'] == '/ca' and options['ssl_verify_identity'] and options['compress'] and not options.get('ssl_disabled')
    assert bn.connect_options({'host': 'h', 'user': 'u'}, 'mariadb', 'p')['ssl_disabled'] is True
    assert bn.connect_options({'host': 'h', 'user': 'u', 'ssl_disabled': True}, 'mysql', 'p')['ssl_disabled'] is True


def test_archive_job_retrieves_verifies_and_seals_byte_identical_logs(family, tmp_path):
    adapter = ADAPTERS[family]
    source = open_source(family)
    flush(source, 3)
    captured = adapter.capture(source)
    closed = [row for row in captured['logs'] if row['closed']]
    names = [row['Log_name'] for row in closed[-2:]]
    options = {'log_names': names, 'timeout_seconds': 60}
    selected = adapter.selected_logs(captured, options)
    record = {'source': captured['identity'], 'program': adapter.program_identity(None, {}, tmp_path), 'options': options,
              'source_state': {'selected_logs': selected}}
    transport = adapter.ArchiveTransport(SimpleNamespace(_discard_failed_session=lambda _c: None), route_for(family),
                                         lease_for(family), open_source(family))
    try:
        result = transport.execute(record, tmp_path, threading.Event(), lambda _event: None)
    finally:
        transport.close()
    assert result['native_operation_returned'] and result['remote_database_mutation'] is False
    assert all(tool['process_observation']['cleanup_confirmed'] and tool['return_code'] == 0 for tool in result['tool_observations'])
    for name in names:
        kept = (tmp_path / 'archive' / name).read_bytes()
        assert kept == server_file(family, name), name
    verified = adapter.verify(tmp_path / 'archive', captured['identity'])
    assert verified['file_count'] == len(names) + 1 and result['artifact'] == verified


def test_archive_job_refuses_a_wrong_password_without_publishing(family, tmp_path):
    adapter = ADAPTERS[family]
    if not _password(family):
        pytest.skip('this source accepts an empty password: not run')
    source = open_source(family)
    flush(source, 2)
    captured = adapter.capture(source)
    names = [row['Log_name'] for row in captured['logs'] if row['closed']][-1:]
    options = {'log_names': names, 'timeout_seconds': 30}
    record = {'source': captured['identity'], 'program': adapter.program_identity(None, {}, tmp_path), 'options': options,
              'source_state': {'selected_logs': adapter.selected_logs(captured, options)}}
    wrong = SecretLease(b'[client]\npassword="not-the-password"\n')
    transport = adapter.ArchiveTransport(SimpleNamespace(_discard_failed_session=lambda _c: None), route_for(family), wrong, open_source(family))
    try:
        with pytest.raises(Exception) as failure:
            transport.execute(record, tmp_path, threading.Event(), lambda _event: None)
    finally:
        transport.close()
    assert not (tmp_path / 'archive').exists() and 'not-the-password' not in str(failure.value)


def test_receiver_job_publishes_closed_files_identical_to_the_server(family, tmp_path):
    adapter = ADAPTERS[family]
    source = open_source(family)
    captured = adapter.capture(source)
    start = [row for row in captured['logs'] if not row['closed']][-1]['Log_name'] if any(not r['closed'] for r in captured['logs']) else captured['logs'][-1]['Log_name']
    endpoint = str(uuid.uuid4())
    identity = captured['identity']
    program = {**adapter.program_identity(None, {}, tmp_path), }
    import socket
    import psutil
    program['execution_host'] = {**program['execution_host'], 'hostname': socket.gethostname()}
    archives = MySQLBinlogJobs(tmp_path / 'archives.json', tmp_path / 'archives')
    directory = tmp_path / 'receiver'
    directory.mkdir()
    record = {'job_id': str(uuid.uuid4()), 'owner': 1, 'endpoint_id': endpoint, 'configuration': 'owned', 'source': identity,
              'program': program, 'worker_identity': [psutil.Process().pid, psutil.Process().create_time()],
              'options': {'start_file': start, 'receiver_server_id': 4000000 + (1 if family == 'mysql' else 2), 'timeout_seconds': 120}}

    class Cancellation:
        signal = threading.Event()

        def is_set(self):
            return self.signal.is_set()

    cancellation = Cancellation()
    cancellation.signal = threading.Event()
    transport = receiver.ReceiverTransport(family, SimpleNamespace(_discard_failed_session=lambda _c: None), route_for(family),
                                           lease_for(family), open_source(family), archives)
    outcome = {}
    published = []      # the receiver's own progress reports: a batch counts once it is sealed and recorded

    def run():
        try:
            outcome['result'] = transport.execute(
                record, directory, cancellation,
                lambda event: published.append(event['published_batches']) if event.get('published_batches') else None)
        except BaseException as error:      # noqa: BLE001
            outcome['error'] = error

    thread = threading.Thread(target=run)
    thread.start()
    try:
        writer = open_source(family)
        time.sleep(1.5)
        flush(writer, 3)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline and not outcome and not published:   # cancelling while a batch is being sealed would abandon it
            time.sleep(0.5)
    finally:
        cancellation.signal.set()
        thread.join(timeout=60)
        transport.close()
    assert not thread.is_alive() and 'error' not in outcome, outcome.get('error')
    result = outcome['result']
    assert result['published_batches'] >= 1 and result['receiver_observation']['process_observation']['cleanup_confirmed'] is True
    assert result['automatic_restart'] is False and result['remote_database_mutation'] is False
    sealed = list((tmp_path / 'archives').glob('**/archive'))
    assert sealed
    for archive in sealed:
        for path in archive.iterdir():
            if path.name == 'archive.json':
                continue
            assert path.read_bytes() == server_file(family, path.name), path.name
    archives.close()


def test_verify_files_refuses_corruption_the_vendor_parser_refused(family, tmp_path):
    adapter = ADAPTERS[family]
    source = open_source(family)
    flush(source, 2)
    captured = adapter.capture(source)
    name = [row['Log_name'] for row in captured['logs'] if row['closed']][-1]
    good = tmp_path / 'good'
    good.write_bytes(server_file(family, name))
    assert bn.verify_files([good], family)['return_code'] == 0
    bad = tmp_path / 'bad'
    data = bytearray(good.read_bytes())
    data[len(data) // 2] ^= 0xFF
    bad.write_bytes(bytes(data))
    refused = bn.verify_files([bad], family)
    assert refused['return_code'] == 1 and refused['process_observation']['cleanup_confirmed'] is True
    assert bn.verify_files([tmp_path / 'missing'], family)['return_code'] == 1


# ------------------------------------------------------------------ replay jobs

from pgadmin.cdeadmin.providers.mysql_family import mariadb_binlog_replay as maria_replay
from pgadmin.cdeadmin.providers.mysql_family import mysql_raw_binlog_replay as mysql_replay
from test_mysql_binlog_reader import open_target, SUM as _SUM  # noqa: F401

REPLAYERS = {'mysql': mysql_replay, 'mariadb': maria_replay}
WIRE_DB = 'ut07wire_replay'
WIRE_SUM = ("SELECT COUNT(*),COALESCE(SUM(CRC32(CONCAT_WS('|',id,v,HEX(b)))),0) FROM " + WIRE_DB + ".t")


def target_lease(family):
    from test_mysql_binlog_reader import TARGETS
    escaped = TARGETS[family]['password'].replace('\\', '\\\\').replace('"', '\\"')
    text = '[client]\npassword1="%s"\npassword="%s"\n' % (escaped, escaped) if family == 'mysql' else '[client]\npassword="%s"\n' % escaped
    return SecretLease(text.encode('utf8'))


def archive_one_log(family, source, tmp_path):
    adapter = ADAPTERS[family]
    q(source, 'FLUSH BINARY LOGS')
    q(source, 'DROP DATABASE IF EXISTS ' + WIRE_DB)
    q(source, 'CREATE DATABASE ' + WIRE_DB + ' CHARACTER SET utf8mb4')
    q(source, 'CREATE TABLE ' + WIRE_DB + '.t (id INT AUTO_INCREMENT PRIMARY KEY, v VARCHAR(60), b VARBINARY(40))')
    q(source, 'INSERT INTO ' + WIRE_DB + ".t (v,b) VALUES ('plain',0x00ff10),('quote''s \\\\ slash',0x80),('雪 snow',NULL)")
    q(source, 'UPDATE ' + WIRE_DB + ".t SET v=CONCAT(v,'!') WHERE id<3")
    q(source, 'DELETE FROM ' + WIRE_DB + '.t WHERE id=3')
    expected = q(source, WIRE_SUM)
    q(source, 'FLUSH BINARY LOGS')
    captured = adapter.capture(source)
    names = [row['Log_name'] for row in captured['logs'] if row['closed']][-1:]
    options = {'log_names': names, 'timeout_seconds': 60}
    record = {'source': captured['identity'], 'program': adapter.program_identity(None, {}, tmp_path), 'options': options,
              'source_state': {'selected_logs': adapter.selected_logs(captured, options)}}
    transport = adapter.ArchiveTransport(SimpleNamespace(_discard_failed_session=lambda _c: None), route_for(family),
                                         lease_for(family), open_source(family))
    try:
        transport.execute(record, tmp_path, threading.Event(), lambda _event: None)
    finally:
        transport.close()
    q(source, 'DROP DATABASE ' + WIRE_DB)
    q(source, 'FLUSH BINARY LOGS')
    return captured, expected, tmp_path / 'archive'


def reset_replay_target(family, target):
    q(target, 'DROP DATABASE IF EXISTS ' + WIRE_DB)
    if family == 'mysql':
        q(target, 'RESET BINARY LOGS AND GTIDS')
    else:
        q(target, 'RESET MASTER')
        q(target, "SET GLOBAL gtid_slave_pos=''")


def target_route(family):
    from test_mysql_binlog_reader import TARGETS
    return {'host': '127.0.0.1', 'port': TARGETS[family]['port'], 'user': 'root'}


def run_replay(family, archive_dir, tmp_path, target, *, stop_mode='all'):
    replayer = REPLAYERS[family]
    selected = {'stop_mode': stop_mode, 'timeout_seconds': 60}
    program = replayer.program_identity(None, {}, tmp_path)
    captured_target = replayer.capture_target(target)
    if family == 'mysql':
        observed = replayer.inventory(archive_dir)
        return replayer.run_load(SimpleNamespace(), target_route(family), target_lease(family), archive_dir, captured_target['identity'],
                                 captured_target['state'], selected, observed, tmp_path, program, cancel=threading.Event()), captured_target
    from pgadmin.cdeadmin.providers.mysql_family.mysql_binlog_archives import _json
    observed = replayer.inventory(archive_dir, _json(archive_dir / 'archive.json'))
    return replayer.run_load(SimpleNamespace(), target_route(family), target_lease(family), archive_dir, captured_target['identity'],
                             captured_target['state'], selected, observed, tmp_path, program, cancel=threading.Event()), captured_target


def test_replay_job_applies_an_archived_range_to_a_disposable_target(family, tmp_path):
    source = open_source(family)
    target = open_target(family)
    reset_replay_target(family, target)
    try:
        _captured, expected, archive_dir = archive_one_log(family, source, tmp_path)
        result, before = run_replay(family, archive_dir, tmp_path, target)
        assert result['control'] == {'native_load_invoked': True, 'native_load_returned': True, 'stage': 'returned'}, result
        assert result['tool']['return_code'] == 0 and result['tool']['process_observation']['cleanup_confirmed'] is True
        assert result['native_diagnostics'] == []
        assert q(target, WIRE_SUM) == expected
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + WIRE_DB)


def test_replay_job_refuses_when_the_target_state_differs_from_the_reviewed_state(family, tmp_path):
    source = open_source(family)
    target = open_target(family)
    reset_replay_target(family, target)
    try:
        _captured, _expected, archive_dir = archive_one_log(family, source, tmp_path)
        replayer = REPLAYERS[family]
        captured_target = replayer.capture_target(target)
        state = dict(captured_target['state'])
        key = 'gtid_executed' if family == 'mysql' else 'gtid_current_pos'
        state[key] = 'stale-review-state'
        selected = {'stop_mode': 'all', 'timeout_seconds': 60}
        program = replayer.program_identity(None, {}, tmp_path)
        if family == 'mysql':
            observed = replayer.inventory(archive_dir)
            args = (SimpleNamespace(), target_route(family), target_lease(family), archive_dir, captured_target['identity'], state, selected,
                    observed, tmp_path, program)
        else:
            from pgadmin.cdeadmin.providers.mysql_family.mysql_binlog_archives import _json
            observed = replayer.inventory(archive_dir, _json(archive_dir / 'archive.json'))
            args = (SimpleNamespace(), target_route(family), target_lease(family), archive_dir, captured_target['identity'], state, selected,
                    observed, tmp_path, program)
        result = replayer.run_load(*args, cancel=threading.Event())
        assert result['control'] == {'native_load_invoked': False, 'native_load_returned': False, 'stage': 'checking_target'}
        assert result['tool']['return_code'] != 0
        assert q(target, "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='%s'" % WIRE_DB) == [(0,)]
        assert q(target, "SELECT IS_FREE_LOCK('x')") == [(1,)]
    finally:
        q(target, 'DROP DATABASE IF EXISTS ' + WIRE_DB)
