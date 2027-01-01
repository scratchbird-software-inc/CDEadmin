"""Admitted older server versions run through Studio's own identity and listing path (11 December 2026).

Starts a throwaway container per image (random root password, never printed) and removes it afterwards. Skipped when Docker or the image is
absent: the images are the official ones, pulled with the owner's approval (mysql:8.4, mariadb:10.11/11.4/11.8/12.3, firebirdsql/firebird:3/4).
"""
import secrets
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package


def _have(image):
    try:
        return subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, timeout=30).returncode == 0
    except Exception:  # noqa: BLE001
        return False


def _wait(port, seconds=120):
    end = time.time() + seconds
    while time.time() < end:
        try:
            socket.create_connection(('127.0.0.1', port), 2).close()
            return True
        except OSError:
            time.sleep(2)
    return False


@pytest.fixture
def container(request):
    image, port, inner, env_name = request.param
    if not _have(image):
        pytest.skip(f'{image} is not pulled')
    password, name = secrets.token_hex(12), f'older-{port}'
    subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
    started = subprocess.run(['docker', 'run', '-d', '--name', name, '-p', f'127.0.0.1:{port}:{inner}', '-e', f'{env_name}={password}', image],
                             capture_output=True, text=True)
    if started.returncode:
        pytest.skip(f'{image} did not start: {started.stderr[-200:]}')
    try:
        assert _wait(port), f'{image} did not listen'
        yield image, port, password, name
    finally:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)


MYSQL_FAMILY = [('mysql:8.4', 54401, 3306, 'MYSQL_ROOT_PASSWORD', 'mysql', '8.4'),
                ('mariadb:10.11', 54402, 3306, 'MARIADB_ROOT_PASSWORD', 'mariadb', '10.11'),
                ('mariadb:11.4', 54403, 3306, 'MARIADB_ROOT_PASSWORD', 'mariadb', '11.4'),
                ('mariadb:11.8', 54404, 3306, 'MARIADB_ROOT_PASSWORD', 'mariadb', '11.8'),
                ('mariadb:12.3', 54405, 3306, 'MARIADB_ROOT_PASSWORD', 'mariadb', '12.3')]


@pytest.mark.parametrize('container,engine,series', [(m[:4], m[4], m[5]) for m in MYSQL_FAMILY], indirect=['container'],
                         ids=[m[0] for m in MYSQL_FAMILY])
def test_an_older_mysql_family_server_is_admitted_and_listed(container, engine, series):
    from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_PROFILE, MYSQL_PROFILE, _create_client
    from tools.mysql_driver_gate_support import provider_access
    image, port, password, name = container
    profile = MYSQL_PROFILE if engine == 'mysql' else MARIADB_PROFILE
    end = time.time() + 180
    while time.time() < end:  # the image restarts once while it initialises
        probe = subprocess.run(['docker', 'exec', name, 'sh', '-c', f'mysqladmin ping -uroot -p{password} 2>&1 || mariadb-admin ping -uroot -p{password} 2>&1'],
                               capture_output=True, text=True)
        if 'alive' in probe.stdout:
            break
        time.sleep(3)
    route, permissions = provider_access({'host': '127.0.0.1', 'port': port, 'user': 'root', 'database': 'mysql', 'ssl': False,
                                          'ssl_verify_cert': False}, password=password)
    client = _create_client(profile, permissions, SimpleNamespace(pool_namespace='older-' + name))
    try:
        identity = client.runtime_identity({'route': dict(route)}, None)
        assert identity['version'].startswith(series) and profile.accepts_runtime_version(identity['version'])
        assert profile.version_support(identity['version'])['status'] == 'untested_in_range'  # admitted, not qualified
        rows = client.list_resources({'route': dict(route)})
        kinds = {row['resource_kind'] for row in rows}
        assert {'server', 'database', 'table', 'column', 'server-status'} <= kinds
        assert [row for row in rows if row['resource_kind'] == 'server-status'][0]['native']['uptime_seconds'] is not None
    finally:
        client.close()


FIREBIRD = [('firebirdsql/firebird:3', 54411, 3050, 'FIREBIRD_ROOT_PASSWORD', '3'),
            ('firebirdsql/firebird:4', 54412, 3050, 'FIREBIRD_ROOT_PASSWORD', '4')]


@pytest.mark.parametrize('container,major', [(f[:4], f[4]) for f in FIREBIRD], indirect=['container'], ids=[f[0] for f in FIREBIRD])
def test_an_older_firebird_server_is_admitted_and_listed(container, major):
    firebird = pytest.importorskip('firebird.driver')
    from pgadmin.cdeadmin.providers.firebird.provider import PROFILE, _create_client, _resources
    from pgadmin.cdeadmin.security.secrets import SecretLease
    image, port, password, _name = container
    time.sleep(8)  # the port opens before the server accepts attachments
    path = f'/var/lib/firebird/data/older_{uuid.uuid4().hex[:6]}.fdb'
    try:
        database = firebird.create_database(f'127.0.0.1/{port}:{path}', user='SYSDBA', password=password)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'the Firebird client library cannot reach {image}: {error}')
    database.execute_immediate('CREATE TABLE T(ID INTEGER NOT NULL PRIMARY KEY, N VARCHAR(20))')
    database.commit()
    database.execute_immediate('CREATE VIEW V AS SELECT * FROM T')
    database.commit()
    database.close()
    client = _create_client(SimpleNamespace(acquire_secret=lambda *_args: SecretLease(password)))
    route = {'database': path, 'user': 'SYSDBA', 'credential_reference_id': 'older', 'principal_reference': 'older', 'host': '127.0.0.1',
             'port': port}
    identity = client.runtime_identity({'route': dict(route)}, None)
    assert identity['version'].startswith(major + '.') and PROFILE.accepts_runtime_version(identity['version'])
    connection = client._connect({'route': dict(route)})
    try:
        rows = _resources(connection, {})
    finally:
        client._forget_and_close(connection)
    kinds = {row['resource_kind'] for row in rows}
    assert {'server', 'database', 'table', 'view', 'column', 'index', 'constraint', 'server-status'} <= kinds
    # Publications and effective configuration are Firebird 4 features: present from 4, absent on 3, never an error.
    assert ('publication' in kinds) == (major != '3')
