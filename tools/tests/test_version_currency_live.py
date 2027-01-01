"""Version currency (DM-VER-01) against the live demo engines: the version each server really reports, the version Studio stores for it,
and the support state the Versions and Backups list shows. Skipped for an engine that is not running."""
import re
import sqlite3
import subprocess
import sys
from datetime import date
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

from pgadmin.cdeadmin.estate.support import support_of  # noqa: E402

TODAY = date(2026, 12, 11)  # the day the dates in support.py were read


def container_env(name):
    try:
        text = subprocess.check_output(['docker', 'inspect', name, '--format', '{{range .Config.Env}}{{println .}}{{end}}'],
                                       text=True, timeout=20)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{name} is not available: {error}')
    return dict(line.split('=', 1) for line in text.splitlines() if '=' in line)


@pytest.mark.parametrize('engine,container,port,key', [('mariadb', 'cdeadmin-demo-mariadb', 53307, 'MARIADB_ROOT_PASSWORD'),
                                                       ('mysql', 'cdeadmin-demo-mysql', 53306, 'MYSQL_ROOT_PASSWORD')])
def test_the_stored_version_is_the_servers_own_and_its_series_is_looked_up(engine, container, port, key):
    from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_PROFILE, MYSQL_PROFILE, _create_client
    from tools.mysql_driver_gate_support import provider_access
    profile = MYSQL_PROFILE if engine == 'mysql' else MARIADB_PROFILE
    try:
        route, permissions = provider_access({'host': '127.0.0.1', 'port': port, 'user': 'root', 'database': 'cdeadmin_demo',
                                              'ssl': False, 'ssl_verify_cert': False}, password=container_env(container)[key])
        client = _create_client(profile, permissions, SimpleNamespace(pool_namespace='version-' + engine))
        identity = client.runtime_identity({'route': dict(route)}, None)
        client.close()
    except pytest.skip.Exception:
        raise
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'{engine} demo is not reachable: {error}')
    version = identity['version']
    assert re.match(r'\d+\.\d+\.\d+', version) and profile.accepts_runtime_version(version)
    shown = support_of(engine, version, TODAY)
    assert shown['series'] == '.'.join(version.split('.')[:2])
    # MariaDB 12.2 is admitted by the owner's exception to 28 May 2027; MySQL 9.7 is an LTS series with no calendar date on the project pages.
    expected = {'mariadb': ('ending', '2027-05-28'), 'mysql': ('supported', None)}[engine]
    assert (shown['state'], shown['end_date']) == expected


def test_postgresql_18_is_supported_and_older_majors_are_dated_by_the_project_policy():
    import psycopg
    values = container_env('cdeadmin-demo-postgresql')
    try:
        with psycopg.connect(host='127.0.0.1', port=55432, user=values.get('POSTGRES_USER', 'postgres'), password=values['POSTGRES_PASSWORD'],
                             dbname=values.get('POSTGRES_DB', 'postgres'), connect_timeout=5) as connection:
            number = connection.execute("SELECT current_setting('server_version_num')").fetchone()[0]
            shown_version = connection.execute("SHOW server_version").fetchone()[0].split(' ')[0]
    except Exception as error:  # noqa: BLE001
        pytest.skip(f'PostgreSQL demo is not reachable: {error}')
    from pgadmin.cdeadmin.estate.routes import pg_version_text
    assert support_of('postgresql', number, TODAY) == {'series': '18', 'state': 'supported', 'end_date': '2030-11-14'}
    assert pg_version_text(int(number)) == shown_version  # the demo server's own minor release, whatever it is
    assert support_of('postgresql', '14.12', TODAY)['state'] == 'ended'  # the final 14 release was 12 November 2026
    assert support_of('postgresql', '13.20', TODAY)['state'] == 'ended'


def test_sqlite_and_duckdb_report_versions_their_profiles_accept():
    from pgadmin.cdeadmin.providers.duckdb.provider import PROFILE as DUCKDB
    from pgadmin.cdeadmin.providers.sqlite.provider import PROFILE as SQLITE
    duckdb = pytest.importorskip('duckdb')
    assert SQLITE.accepts_runtime_version(sqlite3.sqlite_version)
    assert support_of('sqlite', sqlite3.sqlite_version, TODAY)['state'] == 'unknown'  # the project states no end date
    assert DUCKDB.accepts_runtime_version(duckdb.__version__)
    assert support_of('duckdb', duckdb.__version__, TODAY) == {'series': '1.5', 'state': 'ending', 'end_date': '2027-03-01'}  # 80 days left, inside the 180-day window


def test_admission_follows_what_each_project_still_supports():
    """11 December 2026: a version the originating project supports is admitted, one it has stopped supporting is not."""
    from pgadmin.cdeadmin.providers.duckdb.provider import PROFILE as DUCKDB
    from pgadmin.cdeadmin.providers.firebird.provider import PROFILE as FIREBIRD
    from pgadmin.cdeadmin.providers.mysql_family.provider import MARIADB_PROFILE, MYSQL_PROFILE
    for profile, admitted, refused in (
            (FIREBIRD, ('3.0.14', '4.0.7', '5.0.4', '5.0.5'), ('2.5.9', '6.0.0', '7.0.0')),
            (MYSQL_PROFILE, ('8.4.13', '9.7.0', '9.7.4'), ('8.0.46', '9.0.1', '9.6.0')),
            (MARIADB_PROFILE, ('10.11.14', '11.4.4', '11.8.9', '12.2.2', '12.3.3', '13.1.0'), ('10.6.28', '10.5.29', '11.2.6', '14.0.0')),
            (DUCKDB, ('1.5.2', '2.0.1'), ('1.3.2', '1.4.5', '3.0.0'))):
        assert [profile.accepts_runtime_version(v) for v in admitted] == [True] * len(admitted), profile.engine_id
        assert [profile.accepts_runtime_version(v) for v in refused] == [False] * len(refused), profile.engine_id
    assert FIREBIRD.version_support('3.0.14')['status'] == 'untested_in_range'
    assert FIREBIRD.version_support('5.0.4')['status'] == 'reference'


def test_the_estate_makes_no_network_request_of_its_own():
    """Dates are a table kept in the product (DM-D19): nothing is fetched at run time, by the server or the page."""
    sources = [*(ROOT / 'web/pgadmin/cdeadmin/estate').glob('*.py'),
               ROOT / 'web/pgadmin/static/js/cdeadmin_ui/modules/data_engine_manager/EstateSurface.jsx',
               ROOT / 'web/pgadmin/static/js/cdeadmin_ui/modules/data_engine_manager/estateClient.js']
    for path in sources:
        code = '\n'.join(line for line in path.read_text(encoding='utf-8').splitlines() if not line.lstrip().startswith(('#', '//', '*')))
        assert not re.search(r'urllib|requests\.|httpx|http\.client|socket|fetch\(|XMLHttpRequest|https?://', code.replace('"""', '')) or \
            path.suffix == '.py' and not re.search(r'urllib|requests\.|httpx|http\.client|socket', code), path.name
        assert not re.search(r'fetch\(|XMLHttpRequest|axios\.(get|post)\(\s*[\'"]https?:', code), path.name
