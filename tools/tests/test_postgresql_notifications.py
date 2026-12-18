"""SQL Editor notifications (docs/en_US/sql_editor_notifications.rst NTF-01 to NTF-13).

Pure parts (buffer, statement building, descriptor admission, host actions over a stub workspace) always run. The live
tests need CDEADMIN_ROUNDTRIP_POSTGRESQL (see tools/development/live_engines.sh) and use the real provider, its retained
session and a second ordinary connection as the sending session; a stub workspace proves the panel host path only.
"""
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))
sys.path.insert(0, str(Path(__file__).parent))

from pgadmin.cdeadmin.providers.postgresql import notifications as ntf  # noqa: E402
from pgadmin.cdeadmin.workspace import sql_notifications_host as host  # noqa: E402

SETTINGS = json.loads(os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL') or 'null')
live_only = pytest.mark.skipif(SETTINGS is None, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set')
DESCRIPTORS = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors'


# -- NTF-06 the buffer ---------------------------------------------------------------------------------------
def note(channel='c', payload='p', pid=1):
    return SimpleNamespace(channel=channel, payload=payload, pid=pid)


def test_buffer_orders_by_sequence_and_reads_after_a_sequence():
    buffer = ntf.NotificationBuffer()
    for index in range(3):
        buffer(note(payload=str(index)))
    entries, last, dropped = buffer.read(0)
    assert [e['sequence'] for e in entries] == [1, 2, 3] and last == 3 and dropped == 0
    assert [e['payload'] for e in buffer.read(2)[0]] == ['2']
    assert set(entries[0]) == {'sequence', 'received_at', 'channel', 'payload', 'sender_pid'}


def test_overflow_drops_the_oldest_and_counts_them():
    buffer = ntf.NotificationBuffer()
    for index in range(ntf.MAX_ENTRIES + 7):
        buffer(note(payload=str(index)))
    entries, last, dropped = buffer.read(0)
    assert len(entries) == ntf.MAX_ENTRIES and dropped == 7 and last == ntf.MAX_ENTRIES + 7
    assert entries[0]['sequence'] == 8 and entries[0]['payload'] == '7'


def test_clear_keeps_sequences_unique_and_the_dropped_total():
    buffer = ntf.NotificationBuffer(limit=2)
    for _ in range(3):
        buffer(note())
    buffer.clear()
    buffer(note())
    entries, last, dropped = buffer.read(0)
    assert [e['sequence'] for e in entries] == [4] and dropped == 1


def test_payload_is_stored_exactly_as_received():
    buffer = ntf.NotificationBuffer()
    text = '<b>x</b> é中\n"q"'
    buffer(note(payload=text))
    assert buffer.read(0)[0][0]['payload'] == text


# -- NTF-08 the commands ---------------------------------------------------------------------------------------
def test_commands_quote_the_channel_and_bind_the_payload():
    assert host.statement('listen', 'My "Chan"', None) == ('LISTEN "My ""Chan"""', [])
    assert host.statement('unlisten', 'c', None) == ('UNLISTEN "c"', [])
    sql, parameters = host.statement('send', 'c', "x'); DROP TABLE t; --")
    assert sql == 'SELECT pg_notify(%s, %s)' and parameters == ['c', "x'); DROP TABLE t; --"]
    assert 'DROP' not in sql


@pytest.mark.parametrize('kind,channel,payload', [
    ('listen', '', None), ('listen', 'a\x00b', None), ('listen', 'x' * 64, None),
    ('send', 'c', 'x' * 8000), ('send', 'c', 'é' * 4000), ('send', 'c', 'a\x00'), ('send', 'c', 5),
    ('nope', 'c', None)])
def test_commands_refuse_what_postgresql_would_truncate_or_refuse(kind, channel, payload):
    with pytest.raises(ValueError):
        host.statement(kind, channel, payload)


def test_the_longest_admitted_payload_and_channel_are_accepted():
    assert host.statement('send', 'x' * 63, 'x' * 7999)[1][1] == 'x' * 7999
    assert host.statement('send', 'c', 'é' * 3999)[1][1] == 'é' * 3999


# -- NTF-01 / NTF-13 capability ---------------------------------------------------------------------------------
def test_only_postgresql_declares_the_capability():
    engines = sorted(p.parent.name for p in DESCRIPTORS.glob('*/capabilities.json'))
    assert 'postgresql' in engines and len(engines) > 5
    declaring = [e for e in engines if host.declared(e)]
    assert declaring == ['postgresql']
    assert host.declared('no-such-engine') is False and host.declared('') is False and host.declared(None) is False


def test_the_validator_refuses_another_engine_declaring_it():
    import importlib.util
    spec = importlib.util.spec_from_file_location('validate_ui_descriptors', ROOT / 'tools/validate_ui_descriptors.py')
    text = (ROOT / 'tools/validate_ui_descriptors.py').read_text()
    assert 'sql_notifications is declared by PostgreSQL only' in text and spec is not None
    schema = json.loads((DESCRIPTORS / 'schema/capabilities.schema.json').read_text())
    assert schema['properties']['sql_notifications']['required'] == ['available']


# -- NTF-11 host actions over a stub workspace ---------------------------------------------------------------------
class Workspace:
    def __init__(self, error=None):
        self.calls, self.error = [], error
        self.state = {'provider_payload': {'transaction_status': 0}}

    def language_tool_action(self, server, action, data):
        self.calls.append((action, data))
        return {'entries': [], 'last_sequence': 0, 'dropped': 0, 'channels': [], 'channels_known': False,
                'session_state': 'idle'}

    def execute(self, server, session_id, source, parameters=None, database_target_id=None):
        self.calls.append(('execute', source, parameters))
        return {'occurrence_id': 'o1'}

    def poll(self, server, occurrence_id, buffer_rows=None, database_target_id=None):
        extensions = {'postgresql': {'payload': {'error': self.error}}} if self.error else {'postgresql': {'payload': {}}}
        return {'occurrence': {'operation': {'terminal': True}, 'result': {'extensions': extensions}}}

    def transaction(self, server, session_id, database_target_id=None):
        return self.state


class Host:
    def _ensure_session(self, workspace, server, surface):
        surface.session_id = surface.session_id or 's1'
        return surface.session_id


def surface(engine='postgresql', session=None):
    return SimpleNamespace(engine_id=engine, session_id=session, database_target_id=None, transaction={},
                           tx_dirty_since_boundary=False)


def test_read_without_a_session_opens_none():
    result = host.serve(Host(), Workspace(), None, surface(), 'notifications_read', {})
    assert result['session_state'] == 'none' and result['entries'] == []


def test_read_and_clear_go_to_the_session_and_report_which_session_answered():
    work = Workspace()
    answer = host.serve(Host(), work, None, surface(session='s1'), 'notifications_read', {'after_sequence': 4})
    assert answer['session_id'] == 's1'
    assert work.calls[0] == ('session_notifications', {
        'session_id': 's1', 'database_target_id': None, 'notification_action': 'read', 'after_sequence': 4})
    host.serve(Host(), work, None, surface(session='s1'), 'notifications_clear', {})
    assert work.calls[1][1]['notification_action'] == 'clear'


def test_another_engine_is_refused_by_capability_not_by_name():
    with pytest.raises(ValueError, match='unavailable for this engine'):
        host.serve(Host(), Workspace(), None, surface('mysql'), 'notifications_read', {})


def test_send_binds_the_payload_and_never_puts_it_in_the_sql_text():
    work = Workspace()
    outcome = host.serve(Host(), work, None, surface(), 'notifications_command',
                         {'command': 'send', 'channel': 'jobs', 'payload': 'TOP-SECRET'})
    assert outcome['outcome'] == 'done'
    kind, source, parameters = work.calls[0]
    assert 'TOP-SECRET' not in source and parameters == ['jobs', 'TOP-SECRET']


def test_a_server_error_is_shown_and_a_lost_connection_is_unknown_and_not_retried():
    with pytest.raises(ValueError, match='permission denied'):
        host.serve(Host(), Workspace({'sqlstate': '42501', 'message_primary': 'permission denied'}), None, surface(),
                   'notifications_command', {'command': 'listen', 'channel': 'c'})
    work = Workspace({'type': 'OperationalError', 'sqlstate': None})
    outcome = host.serve(Host(), work, None, surface(), 'notifications_command', {'command': 'listen', 'channel': 'c'})
    assert outcome['outcome'] == 'unknown' and len([c for c in work.calls if c[0] == 'execute']) == 1


def test_a_prepared_transaction_blocks_the_command():
    blocked = surface()
    blocked.transaction = {'provider_payload': {'prepare_state': 'prepared'}}
    with pytest.raises(ValueError, match='prepared transaction'):
        host.serve(Host(), Workspace(), None, blocked, 'notifications_command', {'command': 'listen', 'channel': 'c'})


def test_the_uncommitted_marker_follows_the_session_transaction():
    work = Workspace()
    work.state = {'provider_payload': {'transaction_status': 2}}
    target = surface()
    host.serve(Host(), work, None, target, 'notifications_command', {'command': 'listen', 'channel': 'c'})
    assert target.tx_dirty_since_boundary is True


# -- live: the real provider session ---------------------------------------------------------------------------------
def _dsn():
    from test_ui_descriptor_operations_postgresql import dsn
    return dsn(SETTINGS.get('database', 'postgres'))


@pytest.fixture
def provider():
    from dataclasses import replace
    import uuid
    from pgadmin.cdeadmin.core import EndpointContext
    from pgadmin.cdeadmin.providers.postgresql.provider import PostgreSQLProvider
    from test_ui_descriptor_operations_postgresql import Driver, Permissions, LEGACY_DRIVER_TYPE
    context = replace(
        EndpointContext(
            endpoint_id=str(uuid.uuid4()), mode='legacy_native', experience_family='postgresql',
            provider_id='org.pgadmin.postgresql', provider_version='9.17.0', profile_id='postgresql-native',
            profile_version='18.3', target_adapter_id='legacy-pgadmin-server', target_adapter_version='9.17.0',
            pool_namespace=str(uuid.uuid4()), session_namespace=str(uuid.uuid4()), cache_namespace=str(uuid.uuid4()),
            diagnostic_namespace=str(uuid.uuid4()),
            effective_permissions=frozenset({'network', 'secret_read', 'data_read', 'data_write', 'administer', 'execute'}),
            legacy_driver_type=LEGACY_DRIVER_TYPE),
        runtime_verification_state='verified')
    instance = PostgreSQLProvider(context, Permissions(), Driver(_dsn()), catalog_source=object())
    opened = []
    instance.open = lambda: opened.append(instance.open_session({'route': {'server_id': 1}})['session_id']) or opened[-1]
    try:
        yield instance
    finally:
        for session_id in opened:
            try:
                instance.close_session({'session_id': session_id})
            except Exception:
                pass


@pytest.fixture
def sender():
    import psycopg
    connection = psycopg.connect(_dsn(), autocommit=True)
    try:
        yield connection
    finally:
        connection.close()


def run(provider, session_id, source, parameters=None):
    operation = provider.execute({'session_id': session_id, 'source': source, 'parameters': parameters})
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        result = provider.describe_result({'operation_id': operation['operation_id']})
        if result['complete']:
            return result
    raise AssertionError('statement did not finish')


def read(provider, session_id, after=0):
    return provider.notifications_read({'session_id': session_id, 'after_sequence': after})


def wait_for(provider, session_id, count, after=0):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        answer = read(provider, session_id, after)
        if len(answer['entries']) >= count:
            return answer
        time.sleep(0.05)
    return answer


@live_only
def test_two_sessions_idle_listener_receives_after_commit_and_not_before(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "orders"')
    pid = sender.execute('SELECT pg_backend_pid()').fetchone()[0]
    sender.autocommit = False
    sender.execute("SELECT pg_notify('orders', 'one')")
    time.sleep(0.3)
    assert read(provider, session)['entries'] == []          # not delivered before the commit
    sender.commit()
    answer = wait_for(provider, session, 1)                   # the listening session ran no statement
    (entry,) = answer['entries']
    assert (entry['channel'], entry['payload'], entry['sender_pid']) == ('orders', 'one', pid)
    assert answer['session_state'] == 'idle' and answer['drained'] is True and 'orders' in answer['channels']
    assert read(provider, session, entry['sequence'])['entries'] == []


@live_only
def test_the_same_session_hears_itself_only_when_it_listens(provider):
    session = provider.open()
    run(provider, session, 'SELECT pg_notify(%s, %s)', ['selfchan', 'unheard'])
    time.sleep(0.2)
    assert read(provider, session)['entries'] == []
    run(provider, session, 'LISTEN "selfchan"')
    run(provider, session, 'SELECT pg_notify(%s, %s)', ['selfchan', 'heard'])
    (entry,) = wait_for(provider, session, 1)['entries']
    assert entry['payload'] == 'heard'


@live_only
def test_the_largest_payload_and_a_multibyte_payload_arrive_intact(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "big"')
    big, multi = 'x' * 7999, 'é中\U0001f600' * 600
    assert len(multi.encode()) < 8000
    sender.execute('SELECT pg_notify(%s, %s)', ['big', big])
    sender.execute('SELECT pg_notify(%s, %s)', ['big', multi])
    entries = wait_for(provider, session, 2)['entries']
    assert [e['payload'] for e in entries] == [big, multi]


@live_only
def test_overflow_over_a_real_connection_drops_the_oldest(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "flood"')
    sender.execute("SELECT pg_notify('flood', n::text) FROM generate_series(1, %s) n", [ntf.MAX_ENTRIES + 20])
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        answer = read(provider, session)
        if answer['last_sequence'] >= ntf.MAX_ENTRIES + 20:
            break
        time.sleep(0.1)
    assert len(answer['entries']) == ntf.MAX_ENTRIES and answer['dropped'] == 20
    assert answer['entries'][0]['payload'] == '21' and answer['entries'][-1]['payload'] == str(ntf.MAX_ENTRIES + 20)


@live_only
def test_notifications_arriving_during_a_statement_are_buffered_and_a_read_does_not_wait(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "busy"')
    operation = provider.execute({'session_id': session, 'source': 'SELECT pg_sleep(4)'})
    time.sleep(0.3)
    sender.execute("SELECT pg_notify('busy', 'during')")
    started = time.monotonic()
    answer = read(provider, session)
    assert time.monotonic() - started < 1.0 and answer['session_state'] == 'executing' and answer['drained'] is False
    started = time.monotonic()
    provider.cancel({'operation_id': operation['operation_id']})   # cancellation still works while reads happen
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if provider.describe_result({'operation_id': operation['operation_id']})['complete']:
            break
    assert time.monotonic() - started < 5            # cancelled, not run to the 4 second end
    (entry,) = wait_for(provider, session, 1)['entries']
    assert entry['payload'] == 'during'


@live_only
def test_an_uncommitted_listen_is_not_reported_and_a_rollback_undoes_it(provider):
    session = provider.open()
    provider.control_transaction({'session_id': session, 'action': 'autocommit_off'})
    run(provider, session, 'LISTEN "later"')
    answer = read(provider, session)
    assert 'later' not in answer['channels']
    provider.control_transaction({'session_id': session, 'action': 'rollback'})
    run(provider, session, 'SELECT 1')
    assert 'later' not in read(provider, session)['channels']


@live_only
def test_clear_empties_only_the_buffer(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "keep"')
    sender.execute("SELECT pg_notify('keep', 'a')")
    assert wait_for(provider, session, 1)['entries']
    assert provider.notifications_clear({'session_id': session})['cleared'] is True
    answer = read(provider, session)
    assert answer['entries'] == [] and 'keep' in answer['channels'] and answer['last_sequence'] == 1


@live_only
def test_a_lost_session_clears_the_buffer_and_says_so(provider, sender):
    session = provider.open()
    run(provider, session, 'LISTEN "gone"')
    sender.execute("SELECT pg_notify('gone', 'a')")
    assert wait_for(provider, session, 1)['entries']
    state = provider._sessions[session]
    state.connection.conn.close()
    answer = read(provider, session)
    assert answer['session_state'] == 'lost' and answer['entries'] == [] and answer['channels'] == []
    assert read(provider, session, 0)['entries'] == []


@live_only
def test_a_failed_read_reports_and_leaves_the_buffer(provider, sender, monkeypatch):
    session = provider.open()
    run(provider, session, 'LISTEN "keepme"')
    sender.execute("SELECT pg_notify('keepme', 'a')")
    assert wait_for(provider, session, 1)['entries']
    monkeypatch.setattr(ntf, 'drain', lambda _connection: (_ for _ in ()).throw(OSError('private native detail')))
    with pytest.raises(Exception, match='could not be read') as error:
        read(provider, session)
    assert 'private' not in str(error.value)
    monkeypatch.undo()
    assert [e['payload'] for e in read(provider, session)['entries']] == ['a']


@live_only
def test_the_payload_appears_in_no_log_line(provider, sender, caplog):
    session = provider.open()
    run(provider, session, 'LISTEN "quiet"')
    with caplog.at_level(logging.DEBUG):
        sender.execute("SELECT pg_notify('quiet', 'PAYLOAD-MARKER-7f3a')")
        assert wait_for(provider, session, 1)['entries'][0]['payload'] == 'PAYLOAD-MARKER-7f3a'
    assert 'PAYLOAD-MARKER-7f3a' not in caplog.text
