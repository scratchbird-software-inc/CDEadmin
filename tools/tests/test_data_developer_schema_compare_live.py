"""Schema Comparison against live servers: two databases that differ are compared, the written statements are run on the target, and the two
then compare equal. Each engine is skipped when its ``CDEADMIN_*`` settings are not present."""
import json
import os
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
for place in (ROOT / 'web', ROOT / 'tools' / 'tests'):
    if str(place) not in sys.path:
        sys.path.insert(0, str(place))

from pgadmin.cdeadmin.data_developer import schema_compare as sc  # noqa: E402

BASE = ['CREATE TABLE parent (id bigint NOT NULL PRIMARY KEY, name varchar(20) NOT NULL)']
# What the first database has and the second does not.
MORE = ['ALTER TABLE parent ADD {column} extra integer', 'CREATE TABLE child (id bigint NOT NULL PRIMARY KEY, label varchar(30))',
        'CREATE INDEX ix_child ON child (label)']


def settings(name):
    value = os.environ.get(name)
    if not value:
        pytest.skip(name + ' is not set')
    return json.loads(value)


def postgresql_pair(settings_):
    import psycopg
    from dataclasses import replace
    from psycopg.conninfo import make_conninfo
    from pgadmin.cdeadmin.core import EndpointContext
    from pgadmin.cdeadmin.providers.postgresql.provider import PostgreSQLProvider
    from test_ui_descriptor_operations_postgresql import Driver, Permissions, LEGACY_DRIVER_TYPE
    admin = psycopg.connect(make_conninfo(**settings_), autocommit=True)
    names = ['sc_%s_%s' % (tag, uuid.uuid4().hex[:8]) for tag in 'ab']
    connections, providers = [], []
    for name in names:
        admin.execute('CREATE DATABASE "%s"' % name)
        dsn = make_conninfo(**{**settings_, 'dbname': name})
        connections.append(psycopg.connect(dsn, autocommit=True))
        oid = connections[-1].execute('SELECT oid FROM pg_database WHERE datname=current_database()').fetchone()[0]
        context = replace(EndpointContext(endpoint_id=str(uuid.uuid4()), mode='legacy_native', experience_family='postgresql',
            provider_id='org.pgadmin.postgresql', provider_version='9.17.0', profile_id='postgresql-native', profile_version='18.3',
            target_adapter_id='legacy-pgadmin-server', target_adapter_version='9.17.0', pool_namespace=str(uuid.uuid4()),
            session_namespace=str(uuid.uuid4()), cache_namespace=str(uuid.uuid4()), diagnostic_namespace=str(uuid.uuid4()),
            effective_permissions=frozenset({'network', 'secret_read', 'data_read', 'data_write', 'administer', 'execute'}),
            legacy_driver_type=LEGACY_DRIVER_TYPE), runtime_verification_state='verified')
        providers.append((PostgreSQLProvider(context, Permissions(), Driver(dsn), catalog_source=None), {'server_id': 1, 'database_id': oid}))

    def run(side, statement):
        connections[side].execute(statement)

    def capture(side):
        provider, route = providers[side]
        found = provider.capture_catalog(route, include_system=False)
        return 'postgresql', found['resources'], found.get('complete', True) is not False

    def close():
        for provider, _route in providers:
            provider.close()
        for connection in connections:
            connection.close()
        for name in names:
            admin.execute('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % name)
        admin.close()
    return run, capture, close, 'COLUMN'


def mysql_pair(s, engine='mysql'):
    driver = pytest.importorskip('mariadb' if engine == 'mariadb' else 'mysql.connector')
    from pgadmin.cdeadmin.providers.mysql_family import provider as family
    from pgadmin.cdeadmin.security.secrets import SecretLease
    admin = driver.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], autocommit=True)
    names = ['sc_%s_%s' % (tag, uuid.uuid4().hex[:8]) for tag in 'ab']
    connections = []
    for name in names:
        admin.cursor().execute('CREATE DATABASE `%s`' % name)
        connections.append(driver.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], database=name,
                                          autocommit=True))
    client = family._create_client(family.MARIADB_PROFILE if engine == 'mariadb' else family.MYSQL_PROFILE, SimpleNamespace(acquire_secret=lambda *a: SecretLease(s['password'])),
                                   SimpleNamespace(pool_namespace=names[0]))
    maker = family.MariaDBPilotProvider if engine == 'mariadb' else family.MySQLPilotProvider
    provider = maker(SimpleNamespace(endpoint_id='e', pool_namespace=names[0]), SimpleNamespace(require=Mock()), client)

    def run(side, statement):
        cursor = connections[side].cursor()
        cursor.execute(statement)
        cursor.close()

    def capture(side):
        found = provider.capture_catalog({'host': s['host'], 'port': int(s['port']), 'database': names[side], 'user': s['user'],
                                          'credential_reference_id': 'r', 'principal_reference': 'r'}, include_system=False)
        return engine, found['resources'], found.get('complete', True) is not False

    def close():
        for connection in connections:
            connection.close()
        for name in names:
            admin.cursor().execute('DROP DATABASE IF EXISTS `%s`' % name)
        admin.close()
    return run, capture, close, 'COLUMN'


def firebird_pair(s):
    driver = pytest.importorskip('firebird.driver')
    from pgadmin.cdeadmin.providers.firebird.provider import FirebirdProvider, _create_client
    from pgadmin.cdeadmin.security.secrets import SecretLease
    files = [str(Path(s['database_root']) / ('sc_%s_%s.fdb' % (tag, uuid.uuid4().hex[:8]))) for tag in 'ab']
    dsn = ['%s/%s:%s' % (s['host'], s['port'], path) for path in files]
    try:
        for item in dsn:
            driver.create_database(item, user=s['user'], password=s['password']).close()
    except Exception as error:  # noqa: BLE001
        pytest.skip('no usable Firebird client library: %s' % type(error).__name__)
    client = _create_client(SimpleNamespace(acquire_secret=lambda *a: SecretLease(s['password'])))
    context = SimpleNamespace(endpoint_id='e', pool_namespace='x', mode='native', profile_id='firebird-native', target_adapter_id='firebird-driver')
    providers = [FirebirdProvider(context, SimpleNamespace(require=Mock()), client)]

    def run(side, statement):
        connection = driver.connect(dsn[side], user=s['user'], password=s['password'])
        cursor = connection.cursor()
        cursor.execute(statement)
        connection.commit()
        connection.close()

    def capture(side):
        route = {'database': files[side], 'user': s['user'], 'credential_reference_id': 'r', 'principal_reference': 'r', 'host': s['host'],
                 'port': int(s['port'])}
        return 'firebird', providers[0].list_resources({'route': route}), True

    def close():
        providers[0].close()                    # releases the pooled catalog attachments that would hold the files
        for item in dsn:
            driver.connect(item, user=s['user'], password=s['password']).drop_database()
        assert not [path for path in files if Path(path).exists()]
    return run, capture, close, ''


PAIRS = {'postgresql': (postgresql_pair, 'CDEADMIN_POSTGRESQL_DROP_TEST'), 'mysql': (mysql_pair, 'CDEADMIN_ROUNDTRIP_MYSQL'),
         'mariadb': (lambda s: mysql_pair(s, 'mariadb'), 'CDEADMIN_ROUNDTRIP_MARIADB'),
         'firebird': (firebird_pair, 'CDEADMIN_ROUNDTRIP_FIREBIRD')}


@pytest.fixture(params=sorted(PAIRS))
def pair(request, native_psycopg_types):
    build, variable = PAIRS[request.param]
    run, capture, close, column = build(settings(variable))
    try:
        for statement in BASE:
            run(0, statement)
            run(1, statement)
        for statement in MORE:
            run(0, statement.format(column=column))
        yield request.param, run, sc.SchemaCompare(capture)
    finally:
        close()


def keyed(answer):
    return {(o['kind'], o['qualifiedName'].lower()): o for o in answer['value']['objects']}


ORDER = ('schema', 'table', 'column', 'constraint', 'index', 'view')


def test_two_databases_compare_and_the_written_statements_make_them_equal(pair):
    engine, run, host = pair
    left, right = keyed(host.capture(0)), keyed(host.capture(1))
    missing = sorted(set(left) - set(right), key=lambda key: (ORDER.index(key[0]) if key[0] in ORDER else 99, key[1]))
    assert any(kind == 'table' and name.endswith('child') for kind, name in missing), missing
    assert not set(right) - set(left), set(right) - set(left)
    # Equal declarations compare equal across two databases of different names.
    same = [key for key in left if key in right and key[0] == 'column' and key[1].endswith(('parent.id', 'parent.name'))]
    assert same and all(left[key]['normalized'] == right[key]['normalized'] for key in same), same
    new_tables = {name for kind, name in missing if kind == 'table'}
    for kind, name in missing:
        source = left[(kind, name)]
        parent = next((o for o in left.values() if o['id'] == source['parentId']), None)
        there = bool(parent) and (parent['kind'], parent['qualifiedName'].lower()) in right
        written = sc.render(engine, {'action': 'create', 'kind': kind, 'qualifiedName': source['qualifiedName']}, source,
                            parent_in_target=there, source_engine=engine)
        if kind == 'column' and name.rsplit('.', 1)[0] in new_tables:
            assert written['executable'] is False
        if written['executable']:
            run(1, written['nativeStatement'].rstrip(';'))
    after = keyed(host.capture(1))
    assert not set(left) - set(after), set(left) - set(after)
    different = {key: (left[key]['normalized'], after[key]['normalized']) for key in left
                 if left[key]['normalized'] != after[key]['normalized']}
    assert not set(after) - set(left), set(after) - set(left)
    assert not different, different
