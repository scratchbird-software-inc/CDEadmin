"""G-4: the PSQL panel's server handlers, driven over Socket.IO the way the panel drives them.

The panel opens a socket on /pty, emits ``start_process``, then sends the terminal's output to xterm.js from ``pty-output`` events and
the typed keys as ``socket_input`` events. This runs the real handlers in ``pgadmin.tools.psql`` (their login/permission wrappers are
the only part stubbed: they need a signed-in pgAdmin session) with a Socket.IO test client, a live PostgreSQL, and the native
terminal started through ``native_cli_arguments('psql')`` exactly as the panel starts it. Needs CDEADMIN_ROUNDTRIP_POSTGRESQL.
"""
import json
import os
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

RAW = os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL')
pytestmark = pytest.mark.skipif(RAW is None or os.name != 'posix', reason='needs CDEADMIN_ROUNDTRIP_POSTGRESQL on POSIX')


@pytest.fixture
def panel(monkeypatch):
    from flask import Flask, request
    from flask_socketio import SocketIO

    import config
    from pgadmin.tools import psql as module

    settings = json.loads(RAW)
    dsn = 'host=%s port=%s dbname=%s user=%s' % (settings['host'], settings['port'], settings.get('database', 'postgres'),
                                                  settings['user'])

    flask_app = Flask('psql-panel-test')
    flask_app.config['sessions'] = {}
    flask_app.config['sid_soid_mapping'] = {}
    test_io = SocketIO(flask_app, async_mode='threading')

    class Manager:
        user = settings['user']

        def export_password_env(self, name):
            if settings.get('password'):
                os.environ[name] = settings['password']

        def create_connection_string(self, database, user):
            return dsn

    monkeypatch.setattr(module, 'sio', test_io)
    monkeypatch.setattr(module, 'app', flask_app)
    monkeypatch.setattr(module, 'current_user', types.SimpleNamespace(is_authenticated=True, username='tester'))
    monkeypatch.setattr(module, '_get_connection', lambda sid, data: (None, Manager()))
    monkeypatch.setattr(config, 'ENABLE_PSQL', True, raising=False)
    monkeypatch.setattr(config, 'SERVER_MODE', False, raising=False)
    monkeypatch.setattr(module, 'get_user_env', lambda: dict(os.environ, TERM='xterm'))

    def raw(handler):
        while hasattr(handler, '__wrapped__'):
            handler = handler.__wrapped__
        return handler

    @test_io.on('connect', namespace='/pty')
    def connect():
        return True

    for name in ('start_process', 'socket_input', 'resize', 'socket_set_role'):
        test_io.on(name, namespace='/pty')(raw(getattr(module, name)))

    client = test_io.test_client(flask_app, namespace='/pty')
    assert client.is_connected('/pty')
    state = types.SimpleNamespace(client=client, module=module, app=flask_app, output='', errors=[])

    def pump(wanted, seconds=20):
        """Collect what the panel would receive until ``wanted`` is in the terminal text (or time runs out)."""
        end = time.time() + seconds
        while time.time() < end:
            for event in client.get_received('/pty'):
                if event['name'] == 'pty-output':
                    state.output += event['args'][0]['result']
                elif event['name'] == 'conn_error':
                    state.errors.append(event['args'][0]['error'])
            if wanted in state.output or state.errors:
                break
            time.sleep(0.1)
        return state.output

    state.pump = pump
    yield state
    for sid, fd in list(flask_app.config['sessions'].items()):
        try:
            os.write(fd, b'\\q\n')
        except OSError:
            pass
    for process in list(module.pdata.values()):
        try:
            process.terminate()
        except Exception:      # noqa: BLE001
            pass
    client.disconnect('/pty')


def test_the_panel_receives_the_banner_and_a_prompt(panel):
    panel.client.emit('start_process', {'sid': 1, 'db': 'postgres', 'stype': 'pg'}, namespace='/pty')
    text = panel.pump('=')
    assert not panel.errors, panel.errors
    assert 'Native SQL terminal' in text, repr(text)
    assert text.rstrip().endswith(('# ', '> ', '#', '>')) or '=#' in text or '=>' in text, repr(text)


def type_line(panel, line):
    """What the panel sends: one ``socket_input`` per key (``input`` is the key, ``key_name`` the DOM code), Enter last."""
    for character in line:
        panel.client.emit('socket_input', {'input': character, 'key_name': 'Key'}, namespace='/pty')
    panel.client.emit('socket_input', {'input': '\r', 'key_name': 'Enter'}, namespace='/pty')


def test_typed_keys_run_a_query_and_the_result_reaches_the_panel(panel):
    panel.client.emit('start_process', {'sid': 1, 'db': 'postgres', 'stype': 'pg'}, namespace='/pty')
    panel.pump('=#')
    assert not panel.errors, panel.errors
    type_line(panel, 'SELECT 40 + 2 AS answer;')
    text = panel.pump('(1 row)')
    assert 'answer' in text and ' 42' in text and '(1 row)' in text, repr(text)


def test_a_catalog_command_and_an_error_reach_the_panel(panel):
    panel.client.emit('start_process', {'sid': 1, 'db': 'postgres', 'stype': 'pg'}, namespace='/pty')
    panel.pump('=#')
    type_line(panel, '\\dn')
    assert 'List of schemas' in panel.pump('List of schemas')
    type_line(panel, 'SELEC 1;')
    assert 'syntax error' in panel.pump('syntax error')


def test_quit_ends_the_terminal_process(panel):
    panel.client.emit('start_process', {'sid': 1, 'db': 'postgres', 'stype': 'pg'}, namespace='/pty')
    panel.pump('=#')
    process = list(panel.module.pdata.values())[-1]      # pdata is module-wide: take this test's process
    type_line(panel, '\\q')
    end = time.time() + 15
    while time.time() < end and process.poll() is None:
        time.sleep(0.1)
    assert process.poll() == 0
