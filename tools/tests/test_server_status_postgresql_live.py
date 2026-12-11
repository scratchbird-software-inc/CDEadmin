"""PostgreSQL server status, run against the demo PostgreSQL (DM-ADM-03).

The provider's SERVER_STATUS_SQL is run as a superuser and as an ordinary role. A value PostgreSQL will not
describe to the ordinary role is NULL, never zero. Skipped when the container is not running.
"""
import re
import subprocess
import sys
import uuid
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package

CONTAINER, PORT = 'cdeadmin-demo-postgresql', 55432


def _superuser():
    try:
        env = subprocess.check_output(
            ['docker', 'inspect', CONTAINER, '--format', '{{range .Config.Env}}{{println .}}{{end}}'],
            text=True, timeout=20)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{CONTAINER} is not available: {error}')
    values = dict(line.split('=', 1) for line in env.splitlines() if '=' in line)
    if 'POSTGRES_PASSWORD' not in values:
        pytest.skip('the demo container does not expose a password')
    return values.get('POSTGRES_USER', 'postgres'), values['POSTGRES_PASSWORD'], values.get('POSTGRES_DB', 'postgres')


@pytest.fixture
def connect():
    import psycopg
    user, password, database = _superuser()
    opened = []

    def open_as(name, secret):
        try:
            connection = psycopg.connect(host='127.0.0.1', port=PORT, user=name, password=secret, dbname=database,
                                         autocommit=True, connect_timeout=5)
        except Exception as error:  # noqa: BLE001
            pytest.skip(f'PostgreSQL demo is not reachable: {error}')
        opened.append(connection)
        return connection

    admin = open_as(user, password)
    role = 'sr_status_' + uuid.uuid4().hex[:8]
    secret = uuid.uuid4().hex + 'Aa1'
    admin.execute(f'CREATE ROLE "{role}" LOGIN PASSWORD \'{secret}\'')
    try:
        yield SimpleOpen(admin, open_as, role, secret)
    finally:
        for connection in opened:
            connection.close()
        import psycopg as _pg
        cleanup = _pg.connect(host='127.0.0.1', port=PORT, user=user, password=password, dbname=database, autocommit=True)
        cleanup.execute(f'DROP ROLE IF EXISTS "{role}"')
        cleanup.close()


class SimpleOpen:
    def __init__(self, admin, open_as, role, secret):
        self.admin, self.open_as, self.role, self.secret = admin, open_as, role, secret


def _row(connection):
    from psycopg.rows import dict_row
    from pgadmin.cdeadmin.providers.postgresql.provider import SERVER_STATUS_SQL
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(SERVER_STATUS_SQL)
        return cursor.fetchone()


def test_a_superuser_sees_every_value(connect):
    row = _row(connect.admin)
    assert row['name'] == 'Server status' and re.match(r'\d+', row['version'])
    assert row['uptime_seconds'] >= 0 and row['connections'] >= 1
    assert row['max_connections'] >= row['connections']
    assert row['active_sessions'] is not None and row['active_sessions'] >= 1
    assert row['in_recovery'] is False and row['observed_at']


def test_an_ordinary_role_gets_no_active_session_count(connect):
    row = _row(connect.open_as(connect.role, connect.secret))
    assert row['active_sessions'] is None
    assert row['connections'] >= 1 and row['uptime_seconds'] >= 0
