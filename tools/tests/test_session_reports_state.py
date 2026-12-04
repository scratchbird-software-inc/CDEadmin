"""The Data Studio session layer reports opens, drops, recoveries and closes."""
import threading
import types

from pgadmin.cdeadmin.connection_state import runtime
from pgadmin.cdeadmin.data_studio import studio


def setup_function(_):
    runtime.reset_for_tests()
    runtime.service().define('c1', 'firebird', 'Main', verification_state='verified')


def _state():
    return runtime.service().state('c1')['state']


def test_unknown_connection_is_ignored():
    runtime.report_session('nobody', 'opened')   # must not raise


def test_open_drop_recover_close():
    runtime.report_session('c1', 'opened')
    assert _state() == 'connected'
    runtime.report_session('c1', 'dropped', 'gone')
    assert _state() == 'dropped'
    runtime.report_session('c1', 'recovered')
    assert _state() == 'connected'
    runtime.report_session('c1', 'closed')
    assert _state() == 'not_connected'
    assert runtime.service().summary()['sessions_reported'] is True


def test_connection_lost_detection():
    lost = studio._connection_lost
    assert lost({'payload': {'reconnect_required': True}})
    assert lost({'payload': {'error': {'code': 'TRANSACTION_CONNECTION_LOST'}}})
    assert not lost({'payload': {'rows': []}})
    assert not lost({})


def test_close_reports_only_when_last_session_closes():
    svc = types.SimpleNamespace(_lock=threading.RLock(), _sessions={
        'b': types.SimpleNamespace(endpoint_id='c1')})
    runtime.report_session('c1', 'opened')
    session = types.SimpleNamespace(endpoint_id='c1')
    studio.DataStudioService._report_if_last(svc, session, 'closed')
    assert _state() == 'connected'            # another session remains
    svc._sessions.clear()
    studio.DataStudioService._report_if_last(svc, session, 'closed')
    assert _state() == 'not_connected'


def test_event_before_definition_is_replayed():
    runtime.reset_for_tests()
    runtime.report_session('late', 'opened')            # not defined yet
    runtime.service().define('late', 'sqlite', 'Late', verification_state='verified')
    assert runtime.service().state('late')['state'] == 'not_connected'
    runtime.apply_pending()
    assert runtime.service().state('late')['state'] == 'connected'
