"""Server status for MariaDB and MySQL, read from the demo containers (DM-ADM-03).

The provider returns one read-only ``server-status`` resource. Every value is something the server reports; a
value it does not report is None, never zero. Skipped when a container is not running.
"""
import json
import subprocess
import sys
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

ENGINES = {
    'mariadb': ('cdeadmin-demo-mariadb', 53307, 'MARIADB_ROOT_PASSWORD='),
    'mysql': ('cdeadmin-demo-mysql', 53306, 'MYSQL_ROOT_PASSWORD='),
}
DESCRIPTORS = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors'


def _password(container, prefix):
    try:
        env = subprocess.check_output(
            ['docker', 'inspect', container, '--format', '{{range .Config.Env}}{{println .}}{{end}}'],
            text=True, timeout=20)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{container} is not available: {error}')
    for line in env.splitlines():
        if line.startswith(prefix):
            return line.split('=', 1)[1]
    pytest.skip(f'{container} does not expose a root password')


@pytest.fixture(params=sorted(ENGINES))
def status(request):
    from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_PROFILE, MYSQL_PROFILE, _create_client
    from tools.mysql_driver_gate_support import provider_access
    engine = request.param
    container, port, prefix = ENGINES[engine]
    password = _password(container, prefix)
    settings = {'host': '127.0.0.1', 'port': port, 'user': 'root', 'database': 'cdeadmin_demo'}
    try:
        route, permissions = provider_access({**settings, 'ssl': False, 'ssl_verify_cert': False}, password=password)
        client = _create_client(MYSQL_PROFILE if engine == 'mysql' else MARIADB_PROFILE, permissions,
                                SimpleNamespace(pool_namespace='status-' + engine))
        rows = [r for r in client.list_resources({'route': dict(route)}) if r['resource_kind'] == 'server-status']
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{engine} demo is not reachable: {error}')
    yield engine, rows
    client.close()


def test_one_status_resource_with_real_values(status):
    engine, rows = status
    assert len(rows) == 1
    native = rows[0]['native']
    assert native['version'] and native['uptime_seconds'] > 0
    assert native['threads_connected'] >= 1 and native['max_connections'] >= native['threads_connected']
    assert native['connections_total'] >= native['max_used_connections'] >= 1
    assert native['observed_at'].endswith('+00:00')
    assert rows[0]['native']['navigator_scope'] == 'server'


def test_the_status_is_read_only(status):
    _, rows = status
    assert rows[0]['native']['administration']['allowed_operations'] == ['inspect']


def test_the_descriptor_form_shows_only_fields_the_resource_carries(status):
    engine, rows = status
    form = json.loads((DESCRIPTORS / engine / 'forms/server-status.form.json').read_text(encoding='utf-8'))
    native = rows[0]['native']
    for field in form['fields']:
        assert field['readonly'] is True
        path = field['initial_value_path']
        if path[0] == 'native':
            assert path[1] in native, f'{engine}: {path[1]} is not carried by the resource'
