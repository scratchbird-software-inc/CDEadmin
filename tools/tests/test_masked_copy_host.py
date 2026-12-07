"""The host side of a masked copy (DD-TD-03 to DD-TD-05) on real SQLite and DuckDB provider attachments, opened the way the reviewed
native data import opens them. PostgreSQL provider endpoints use the same code path and are covered by the live copier test."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.data_developer.host import (MaskedCopyRefused, MaskedCopyService, key_from_phrase)  # noqa: E402
from pgadmin.cdeadmin.data_developer.suggestions import fit_to_type  # noqa: E402

RULES = {'customers': {'id': {'rule': 'hash', 'as': 'integer', 'digits': 9, 'domain': 'c'}, 'email': {'rule': 'hash', 'domain': 'm'},
                       'name': {'rule': 'fixed', 'value': 'Customer'}},
         'orders': {'customer_id': {'rule': 'hash', 'as': 'integer', 'digits': 9, 'domain': 'c'}}}


class Place:
    """One registered database: a provider, its route and the native handle used to set the tables up."""

    def __init__(self, engine, tmp_path, name):
        self.engine = engine
        if engine == 'sqlite':
            import sqlite3
            from pgadmin.cdeadmin.providers.sqlite.provider import SQLiteProvider as Provider, _create_client
            self.file = tmp_path / (name + '.sqlite')
            self.native = sqlite3.connect(self.file)
            self.ints = ('INTEGER', 'TEXT')
        else:
            import duckdb
            from pgadmin.cdeadmin.providers.duckdb.provider import DuckDBPilotProvider as Provider, _create_client
            self.file = tmp_path / (name + '.duckdb')
            self.native = duckdb.connect(str(self.file))
            self.ints = ('INTEGER', 'VARCHAR')
        self.provider = Provider(SimpleNamespace(), SimpleNamespace(require=Mock()), _create_client())
        self.route = {'database': str(self.file), 'filesystem_root': str(tmp_path)}

    def sql(self, statement, params=()):
        out = self.native.execute(statement, params).fetchall() if params else self.native.execute(statement).fetchall()
        if self.engine == 'sqlite':
            self.native.commit()
        return out

    def close(self):
        self.provider.client.close()
        self.native.close()


@pytest.fixture(params=['sqlite', 'duckdb'])
def world(request, tmp_path):
    a, b = Place(request.param, tmp_path, 'a'), Place(request.param, tmp_path, 'b')
    integer, text = a.ints
    for place in (a, b):
        place.sql('CREATE TABLE customers (id %s, email %s, name %s NOT NULL)' % (integer, text, text))
        place.sql('CREATE TABLE orders (customer_id %s, total DOUBLE)' % integer if request.param == 'duckdb'
                  else 'CREATE TABLE orders (customer_id %s, total REAL)' % integer)
    for i in range(1, 6):
        a.sql('INSERT INTO customers VALUES (%d, \'user%d@example.test\', \'Name %d\')' % (i, i, i))
        a.sql('INSERT INTO orders VALUES (%d, %d.5)' % (i, i))
    places = {'a': a, 'b': b}
    journal = []
    service = MaskedCopyService(lambda side, writing: (places[side['sid']].provider, places[side['sid']].route, places[side['sid']].engine,
                                                        side.get('schema')), journal=lambda kind, outcome: journal.append((kind, outcome)))
    yield SimpleNamespace(service=service, a=a, b=b, journal=journal)
    a.close()
    b.close()


A, B = {'sid': 'a'}, {'sid': 'b'}


def test_the_tables_of_a_connected_database_come_with_their_columns_and_nullability(world):
    found = world.service.tables(A)
    assert [t['table'] for t in found['tables']] == ['customers', 'orders']
    columns = {c['name']: c for c in found['tables'][0]['columns']}
    assert set(columns) == {'id', 'email', 'name'} and columns['name']['nullable'] is False and columns['email']['nullable'] is True


def test_suggestions_come_from_names_and_content_fit_the_column_type_and_carry_no_sampled_value(world):
    got = world.service.suggest(A, ['customers'])
    by_column = {s['column']: s for s in got['suggestions']}
    assert by_column['email']['rule']['rule'] == 'hash' and by_column['email']['basis'] in ('name', 'content', 'name and content')
    assert by_column['name']['rule']['rule'] in ('fixed', 'fake', 'hash', 'partial', 'null')
    assert 'user1@example.test' not in json.dumps(got)
    with pytest.raises(MaskedCopyRefused, match='exist'):
        world.service.suggest(A, ['nope'])
    with pytest.raises(MaskedCopyRefused):
        world.service.suggest(A, [])


def test_check_writes_nothing_and_a_run_copies_masked_rows_all_or_nothing_and_notes_it_in_the_journal(world):
    request = {'source': A, 'target': B, 'tables': [{'source': 'customers'}, {'source': 'orders'}], 'rules': RULES}
    planned = world.service.check(request)
    assert planned['outcome'] == 'planned' and planned['rows'] == 10 and world.b.sql('SELECT COUNT(*) FROM customers') == [(0,)]
    result = world.service.run(request)
    assert result['outcome'] == 'ok' and result['committed'] is True and result['key_fingerprint']
    assert world.b.sql('SELECT COUNT(*) FROM customers') == [(5,)] and world.b.sql('SELECT COUNT(*) FROM orders') == [(5,)]
    rows = world.b.sql('SELECT email, name FROM customers ORDER BY id')
    assert all('example.test' not in r[0] and r[1] == 'Customer' for r in rows)
    joined = world.b.sql('SELECT COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id')
    assert joined == [(5,)]                                                                     # keys masked in one domain still join
    assert world.a.sql('SELECT COUNT(*) FROM customers') == [(5,)]
    assert 'user1@example.test' not in json.dumps(result) and world.journal == [('masked_copy', 'ok')]


def test_a_key_phrase_repeats_a_copy_and_no_phrase_does_not(world):
    base = {'source': A, 'target': B, 'tables': [{'source': 'customers'}], 'rules': {'customers': RULES['customers']}}
    first = world.service.run({**base, 'key_phrase': 'a long enough phrase'})
    emails = world.b.sql('SELECT email FROM customers ORDER BY id')
    world.b.sql('DELETE FROM customers')
    second = world.service.run({**base, 'key_phrase': 'a long enough phrase'})
    assert second['key_fingerprint'] == first['key_fingerprint'] and world.b.sql('SELECT email FROM customers ORDER BY id') == emails
    world.b.sql('DELETE FROM customers')
    third = world.service.run(base)
    assert third['key_fingerprint'] != first['key_fingerprint']
    assert 'a long enough phrase' not in json.dumps([first, second, third])
    with pytest.raises(MaskedCopyRefused, match='phrase'):
        key_from_phrase('short')
    assert len(key_from_phrase('a long enough phrase')) == 32


def test_refusals_say_why_before_anything_is_written(world):
    ok = {'source': A, 'target': B, 'tables': [{'source': 'customers'}], 'rules': {'customers': RULES['customers']}}
    cases = [
        ({**ok, 'target': A}, 'onto itself'),
        ({**ok, 'target': {'sid': 'b'}, 'source': {'sid': 'b'}}, 'onto itself'),
        ({**ok, 'rules': {}}, 'at least one rule'),
        ({**ok, 'tables': []}, 'Choose the tables'),
        ({**ok, 'source': None}, 'source and the target'),
        ({**ok, 'max_rows': 3}, 'limited to 3'),
        ({**ok, 'max_rows': 0}, 'row limit'),
        ({**ok, 'tables': [{'source': 'missing_table'}]}, 'cannot be read'),
        ({**ok, 'rules': {'customers': {'no_such': 'null'}}}, 'does not have'),
    ]
    for request, text in cases:
        with pytest.raises(MaskedCopyRefused, match=text):
            world.service.run(request)
    assert world.b.sql('SELECT COUNT(*) FROM customers') == [(0,)] and world.journal == []
    world.service.run(ok)
    with pytest.raises(MaskedCopyRefused, match='already has rows'):
        world.service.run(ok)
    assert world.service.run({**ok, 'append': True})['outcome'] == 'ok' and world.b.sql('SELECT COUNT(*) FROM customers') == [(10,)]


def test_a_failed_copy_is_rolled_back_and_reported_without_values(world):
    world.b.sql('DROP TABLE customers')
    world.b.sql('CREATE TABLE customers (id %s, email %s, name %s NOT NULL)' % (world.b.ints[0], world.b.ints[1], world.b.ints[1]))
    bad = {'source': A, 'target': B, 'tables': [{'source': 'customers'}], 'rules': {'customers': {'name': 'null'}}}
    result = world.service.run(bad)
    assert result['outcome'] == 'failed' and result['committed'] is False and 'user1@example.test' not in json.dumps(result)
    assert world.b.sql('SELECT COUNT(*) FROM customers') == [(0,)] and world.journal == [('masked_copy', 'failed')]


def test_an_engine_without_an_adapter_is_refused_with_the_reason(tmp_path):
    from pgadmin.cdeadmin.data_developer.host import open_side
    with pytest.raises(MaskedCopyRefused, match='not available for this engine'):
        with open_side(None, {}, 'oracle', None, writing=False):
            pass
    with pytest.raises(MaskedCopyRefused, match='schema'):
        with open_side(None, {}, 'postgresql', None, writing=False):
            pass


def test_a_rule_is_fitted_to_the_column_it_is_written_to():
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'integer') == {'rule': 'hash', 'as': 'integer', 'digits': 9}
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'BIGINT')['digits'] == 12
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'smallint')['digits'] == 4
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'varchar(8)')['length'] == 8
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'character varying(40)')['length'] == 16
    assert fit_to_type({'rule': 'hash', 'length': 16}, 'text') == {'rule': 'hash', 'length': 16}
    assert fit_to_type({'rule': 'hash', 'length': 16}, None) == {'rule': 'hash', 'length': 16}
    assert fit_to_type({'rule': 'keep'}, 'integer') == {'rule': 'keep'}


# -- PostgreSQL provider endpoint, live (CDEADMIN_POSTGRESQL_DROP_TEST holds the psycopg arguments) --------------------------------
def test_a_postgresql_provider_endpoint_copies_between_two_schemas_of_one_database(native_psycopg_types):
    import os
    import uuid
    from dataclasses import replace
    if not os.environ.get('CDEADMIN_POSTGRESQL_DROP_TEST'):
        pytest.skip('CDEADMIN_POSTGRESQL_DROP_TEST is not set')
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo
    sys.path.insert(0, str(ROOT / 'tools/tests'))
    from pgadmin.cdeadmin.core import EndpointContext
    from pgadmin.cdeadmin.providers.postgresql.provider import PostgreSQLProvider
    from test_ui_descriptor_operations_postgresql import Driver, Permissions, LEGACY_DRIVER_TYPE
    settings = json.loads(os.environ['CDEADMIN_POSTGRESQL_DROP_TEST'])
    dsn = make_conninfo(**settings)
    admin = psycopg.connect(dsn, autocommit=True)
    one, two = 'mc_s_' + uuid.uuid4().hex[:8], 'mc_t_' + uuid.uuid4().hex[:8]
    for schema in (one, two):
        admin.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        admin.execute(sql.SQL('CREATE TABLE {}.customers (id bigint, email text, name text NOT NULL)').format(sql.Identifier(schema)))
    for i in range(1, 6):
        admin.execute(sql.SQL('INSERT INTO {}.customers VALUES (%s, %s, %s)').format(sql.Identifier(one)), (i, 'user%d@example.test' % i, 'N%d' % i))
    dboid = admin.execute('SELECT oid FROM pg_catalog.pg_database WHERE datname=current_database()').fetchone()[0]
    context = replace(EndpointContext(endpoint_id=str(uuid.uuid4()), mode='legacy_native', experience_family='postgresql',
        provider_id='org.pgadmin.postgresql', provider_version='9.17.0', profile_id='postgresql-native', profile_version='18.3',
        target_adapter_id='legacy-pgadmin-server', target_adapter_version='9.17.0', pool_namespace=str(uuid.uuid4()),
        session_namespace=str(uuid.uuid4()), cache_namespace=str(uuid.uuid4()), diagnostic_namespace=str(uuid.uuid4()),
        effective_permissions=frozenset({'network', 'secret_read', 'data_read', 'data_write', 'administer', 'execute'}),
        legacy_driver_type=LEGACY_DRIVER_TYPE), runtime_verification_state='verified')
    provider = PostgreSQLProvider(context, Permissions(), Driver(dsn), catalog_source=object())
    route = {'server_id': 1, 'database_id': dboid}
    service = MaskedCopyService(lambda side, writing: (provider, route, 'postgresql', side['schema']))
    try:
        found = service.tables({'schema': one})
        assert [t['table'] for t in found['tables']] == ['customers'] and found['tables'][0]['columns'][0]['type'] == 'bigint'
        got = service.suggest({'schema': one}, ['customers'])
        assert next(s for s in got['suggestions'] if s['column'] == 'email')['rule']['rule'] == 'hash'
        request = {'source': {'schema': one}, 'target': {'schema': two}, 'tables': [{'source': 'customers'}],
                   'rules': {'customers': {'id': {'rule': 'hash', 'as': 'integer', 'digits': 12}, 'email': {'rule': 'hash'},
                                           'name': {'rule': 'fixed', 'value': 'Customer'}}}, 'key_phrase': 'a long enough phrase'}
        assert service.check(request)['rows'] == 5
        assert admin.execute(sql.SQL('SELECT count(*) FROM {}.customers').format(sql.Identifier(two))).fetchone()[0] == 0
        result = service.run(request)
        assert result['outcome'] == 'ok' and result['committed'] is True
        rows = admin.execute(sql.SQL('SELECT email, name FROM {}.customers').format(sql.Identifier(two))).fetchall()
        assert len(rows) == 5 and all('example.test' not in r[0] and r[1] == 'Customer' for r in rows)
        with pytest.raises(MaskedCopyRefused, match='onto itself'):
            service.run({**request, 'target': {'schema': one}})
        # a failure on the target is rolled back by the target's own transaction
        admin.execute(sql.SQL('DELETE FROM {}.customers').format(sql.Identifier(two)))
        admin.execute(sql.SQL('ALTER TABLE {}.customers ALTER COLUMN id TYPE smallint').format(sql.Identifier(two)))
        failed = service.run(request)
        assert failed['outcome'] == 'failed' and failed['committed'] is False and 'user1@example.test' not in json.dumps(failed)
        assert admin.execute(sql.SQL('SELECT count(*) FROM {}.customers').format(sql.Identifier(two))).fetchone()[0] == 0
    finally:
        provider.close()
        for schema in (one, two):
            admin.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
        admin.close()


# -- the routes ------------------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(world, monkeypatch):
    import types
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=7)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.data_developer import routes
    monkeypatch.setattr(routes, '_resolver', lambda app, user: world.service.resolver)
    from pgadmin.cdeadmin.workspace import activity_hooks
    written = []
    monkeypatch.setattr(activity_hooks, 'masked_copy_finished', lambda user, outcome, **kw: written.append((user, outcome)))
    app = Flask('masked-copy')
    routes.init_app(app)
    routes.init_app(app)                                                                                   # idempotent
    return types.SimpleNamespace(client=app.test_client(), written=written)


def test_the_routes_list_suggest_check_and_run_and_refuse_with_a_reason(api, world):
    c = api.client
    base = '/cdeadmin/data_developer/masked_copy/'
    assert [t['table'] for t in c.post(base + 'tables', json={'source': A}).get_json()['data']['tables']] == ['customers', 'orders']
    assert c.post(base + 'suggest', json={'source': A, 'tables': ['customers']}).get_json()['data']['suggestions']
    request = {'source': A, 'target': B, 'tables': [{'source': 'customers'}], 'rules': {'customers': RULES['customers']}}
    assert c.post(base + 'check', json=request).get_json()['data']['outcome'] == 'planned'
    ran = c.post(base + 'run', json=request)
    assert ran.status_code == 200 and ran.get_json()['data']['outcome'] == 'ok' and world.b.sql('SELECT COUNT(*) FROM customers') == [(5,)]
    refused = c.post(base + 'run', json={**request, 'target': A})
    assert refused.status_code == 400 and refused.get_json()['success'] == 0 and 'onto itself' in refused.get_json()['errormsg']
    assert c.post(base + 'run', json={}).status_code == 400


def test_the_resolver_keeps_to_the_users_servers_engines_and_permissions(world, monkeypatch):
    from pgadmin.cdeadmin.data_developer import routes
    from pgadmin.cdeadmin.workspace import security_authority, service as workspace
    place = world.a
    servers = {1: SimpleNamespace(user_id=7), 2: SimpleNamespace(user_id=9, shared=True), 3: SimpleNamespace(user_id=7)}
    monkeypatch.setattr(security_authority, '_resolve_server_record', lambda sid: servers.get(sid))
    denied = Mock(side_effect=PermissionError('no'))
    registry = SimpleNamespace(resolve=lambda context: SimpleNamespace(instance=place.provider if context != 'other' else object()))

    def workspace_of(server, database_target_id=None):
        if server is servers[3]:
            raise RuntimeError('endpoint is served by the inherited tree')
        return ('context' if database_target_id != 'other' else 'other'), {'route': place.route}, None
    monkeypatch.setattr(workspace, 'service_for_app', lambda app: SimpleNamespace(
        endpoint_service=SimpleNamespace(workspace=workspace_of, provider_registry=registry)))
    resolve = routes._resolver(object(), 7)
    provider, route, engine, schema = resolve({'sid': 1, 'schema': 'main'}, False)
    assert provider is place.provider and engine == place.engine and route == place.route and schema == 'main'
    for side, writing, text in (({'sid': 'x'}, False, 'registered server'), ({'sid': 99}, False, 'not found'),
                                ({'sid': 2}, True, 'owner'), ({'sid': 3}, False, 'not available for a masked copy'),
                                ({'sid': 1, 'database_target_id': 'other'}, False, 'not available for this engine')):
        with pytest.raises(MaskedCopyRefused, match=text):
            resolve(side, writing)
    assert resolve({'sid': 2}, False)[2] == place.engine                                      # a shared server may be read
    place.provider.permissions.require = denied
    with pytest.raises(MaskedCopyRefused, match='permission'):
        resolve({'sid': 1}, True)
    assert denied.call_args_list[0].args == ('data_write', 'resource')


# -- MySQL, MariaDB and Firebird, live -------------------------------------------------------------------------------------------------------------
def _live_world(engine):
    """Two databases of the live server of ``engine`` behind a provider-shaped object, so ``open_side`` runs its own acquisition code.

    MySQL and Firebird go through the real provider client (``client._connect``). MariaDB's provider client needs the rebuilt
    ScratchRobin MariaDB connector, which this environment does not have, so a stand-in client hands out plain connector connections: the
    adapter (autocommit, snapshot, quoting, catalog, InnoDB check, commit and rollback) is exercised, the provider's own connect is not."""
    import os
    import uuid
    from types import ModuleType
    suffix = uuid.uuid4().hex[:8]
    if engine == 'mysql':
        from pgadmin.cdeadmin.providers.mysql_family.provider import MYSQL_PROFILE, _create_client
        from pgadmin.cdeadmin.security.secrets import SecretLease
        s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_MYSQL'])
        import mysql.connector as driver
        admin = driver.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], autocommit=True)
        names = ('mc_a_' + suffix, 'mc_b_' + suffix)
        for name in names:
            admin.cursor().execute('CREATE DATABASE `%s`' % name)
        client = _create_client(MYSQL_PROFILE, SimpleNamespace(acquire_secret=lambda *a: SecretLease(s['password'])), SimpleNamespace(pool_namespace=suffix))
        routes = [{'host': s['host'], 'port': int(s['port']), 'database': n, 'user': s['user'], 'credential_reference_id': 'r',
                   'principal_reference': 'r'} for n in names]

        def sql(index, statement, params=()):
            conn = driver.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], database=names[index], autocommit=True)
            cur = conn.cursor()
            cur.execute(statement, params) if params else cur.execute(statement)
            out = cur.fetchall() if cur.description else []
            conn.close()
            return out
        ints = ('BIGINT', 'VARCHAR(80)', 'DOUBLE', '%s')
        drop = lambda: [admin.cursor().execute('DROP DATABASE IF EXISTS `%s`' % n) for n in names] and admin.close()  # noqa: E731
    elif engine == 'mariadb':
        import mariadb
        s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_MARIADB'])
        admin = mariadb.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], autocommit=True)
        names = ('mc_a_' + suffix, 'mc_b_' + suffix)
        for name in names:
            admin.cursor().execute('CREATE DATABASE `%s`' % name)
        client = SimpleNamespace(
            _connect=lambda request: mariadb.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'],
                                                     database=request['route']['database']),
            _forget_and_close=lambda handle: handle.close())
        routes = [{'database': n} for n in names]

        def sql(index, statement, params=()):
            conn = mariadb.connect(host=s['host'], port=int(s['port']), user=s['user'], password=s['password'], database=names[index], autocommit=True)
            cur = conn.cursor()
            cur.execute(statement, params) if params else cur.execute(statement)
            out = cur.fetchall() if cur.description else []
            conn.close()
            return out
        ints = ('BIGINT', 'VARCHAR(80)', 'DOUBLE', '?')
        drop = lambda: [admin.cursor().execute('DROP DATABASE IF EXISTS `%s`' % n) for n in names] and admin.close()  # noqa: E731
    else:
        from pgadmin.cdeadmin.providers.firebird.provider import _create_client
        from pgadmin.cdeadmin.security.secrets import SecretLease
        import firebird.driver as driver
        s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_FIREBIRD'])
        root = Path(s['database_root'])
        files = [str(root / ('mc_%s_%s.fdb' % (tag, suffix))) for tag in 'ab']
        dsn = lambda path: '%s/%s:%s' % (s['host'], s['port'], path)  # noqa: E731
        for path in files:
            driver.create_database(dsn(path), user=s['user'], password=s['password']).close()
        client = None
        routes = [{'database': path, 'user': s['user'], 'credential_reference_id': 'r', 'principal_reference': 'r',
                   'host': s['host'], 'port': int(s['port'])} for path in files]

        def sql(index, statement, params=()):
            conn = driver.connect(dsn(files[index]), user=s['user'], password=s['password'])
            cur = conn.cursor()
            cur.execute(statement, params) if params else cur.execute(statement)
            out = cur.fetchall() if cur.description else []
            conn.commit()
            conn.close()
            return out
        ints = ('BIGINT', 'VARCHAR(80)', 'DOUBLE PRECISION', '?')

        def drop():
            for path in files:
                try:
                    driver.connect(dsn(path), user=s['user'], password=s['password']).drop_database()
                except Exception:  # noqa: BLE001
                    pass
    return SimpleNamespace(client=client, routes=routes, sql=sql, ints=ints, drop=drop, engine=engine)


def _live_service(live, engine):
    from pgadmin.cdeadmin.security.secrets import SecretLease
    provider = SimpleNamespace(client=live.client)
    if engine == 'firebird':
        from pgadmin.cdeadmin.providers.firebird.provider import _create_client
        import os
        s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_FIREBIRD'])
        provider.client = _create_client(SimpleNamespace(acquire_secret=lambda *_args: SecretLease(s['password'])))
    sides = {'a': (provider, live.routes[0], engine, None), 'b': (provider, live.routes[1], engine, None)}
    return MaskedCopyService(lambda side, writing: sides[side['sid']]), provider


@pytest.fixture(params=['mysql', 'mariadb', 'firebird'])
def live_world(request):
    import os
    engine = request.param
    if not os.environ.get('CDEADMIN_ROUNDTRIP_' + engine.upper()):
        pytest.skip('CDEADMIN_ROUNDTRIP_%s is not set' % engine.upper())
    pytest.importorskip({'mysql': 'mysql.connector', 'mariadb': 'mariadb', 'firebird': 'firebird.driver'}[engine])
    live = _live_world(engine)
    service, provider = _live_service(live, engine)
    big, text, real, mark = live.ints
    cust = 'CUSTOMERS' if engine == 'firebird' else 'customers'
    orders = 'ORDERS' if engine == 'firebird' else 'orders'
    storage = ' ENGINE=InnoDB' if engine != 'firebird' else ''
    for index in (0, 1):
        live.sql(index, 'CREATE TABLE %s (id %s, email %s, name %s NOT NULL)%s' % (cust, big, text, text, storage))
        live.sql(index, 'CREATE TABLE %s (customer_id %s, total %s)%s' % (orders, big, real, storage))
    for i in range(1, 6):
        live.sql(0, 'INSERT INTO %s VALUES (%s, %s, %s)' % (cust, mark, mark, mark), (i, 'user%d@example.test' % i, 'N%d' % i))
        live.sql(0, 'INSERT INTO %s VALUES (%s, %s)' % (orders, mark, mark), (i, i + 0.5))
    yield SimpleNamespace(service=service, live=live, cust=cust, orders=orders, engine=engine, provider=provider)
    try:
        provider.client.close()
    except Exception:  # noqa: BLE001
        pass
    live.drop()


def _rules(cust, orders):
    # Firebird keeps unquoted names in upper case and a rule names the column exactly as the catalog lists it.
    case = str.upper if cust.isupper() else str.lower
    return {cust: {case('id'): {'rule': 'hash', 'as': 'integer', 'digits': 9, 'domain': 'c'}, case('email'): {'rule': 'hash'},
                   case('name'): {'rule': 'fixed', 'value': 'Customer'}},
            orders: {case('customer_id'): {'rule': 'hash', 'as': 'integer', 'digits': 9, 'domain': 'c'}}}


def test_mysql_mariadb_and_firebird_are_listed_suggested_checked_and_copied_all_or_nothing(live_world):
    w = live_world
    service, live, cust, orders = w.service, w.live, w.cust, w.orders
    found = service.tables({'sid': 'a'})
    assert sorted(t['table'] for t in found['tables']) == sorted([cust, orders])
    columns = {c['name'].lower(): c for t in found['tables'] if t['table'] == cust for c in t['columns']}
    assert columns['name']['nullable'] is False and columns['email']['nullable'] is True
    got = service.suggest({'sid': 'a'}, [cust])
    assert any(s['column'].lower() == 'email' and s['rule']['rule'] == 'hash' for s in got['suggestions'])
    assert 'user1@example.test' not in json.dumps(got)
    request = {'source': {'sid': 'a'}, 'target': {'sid': 'b'}, 'tables': [{'source': cust}, {'source': orders}], 'rules': _rules(cust, orders),
               'key_phrase': 'a long enough phrase'}
    planned = service.check(request)
    assert planned['outcome'] == 'planned' and planned['rows'] == 10 and live.sql(1, 'SELECT COUNT(*) FROM ' + cust)[0][0] == 0
    result = service.run(request)
    assert result['outcome'] == 'ok' and result['committed'] is True, result
    assert live.sql(1, 'SELECT COUNT(*) FROM ' + cust)[0][0] == 5 and live.sql(1, 'SELECT COUNT(*) FROM ' + orders)[0][0] == 5
    rows = live.sql(1, 'SELECT email, name FROM ' + cust)
    assert all('example.test' not in str(r[0]) and r[1] == 'Customer' for r in rows)
    assert live.sql(1, 'SELECT COUNT(*) FROM %s o JOIN %s c ON c.id = o.customer_id' % (orders, cust))[0][0] == 5
    assert live.sql(0, 'SELECT COUNT(*) FROM ' + cust)[0][0] == 5 and 'user1@example.test' not in json.dumps(result)


def test_a_failed_copy_to_mysql_mariadb_or_firebird_leaves_the_target_untouched(live_world):
    w = live_world
    live, cust = w.live, w.cust
    live.sql(1, 'DROP TABLE ' + cust)
    storage = ' ENGINE=InnoDB' if w.engine != 'firebird' else ''
    live.sql(1, 'CREATE TABLE %s (id %s, email %s, name %s NOT NULL)%s' % (cust, live.ints[0], live.ints[1], live.ints[1], storage))
    result = w.service.run({'source': {'sid': 'a'}, 'target': {'sid': 'b'}, 'tables': [{'source': cust}], 'rules': {cust: {('NAME' if w.engine == 'firebird' else 'name'): 'null'}}})
    assert result['outcome'] == 'failed' and result['committed'] is False and 'user1@example.test' not in json.dumps(result)
    assert live.sql(1, 'SELECT COUNT(*) FROM ' + cust)[0][0] == 0


def test_a_mysql_or_mariadb_target_that_cannot_roll_back_is_refused(live_world):
    w = live_world
    if w.engine == 'firebird':
        pytest.skip('every Firebird table is transactional')
    w.live.sql(1, 'DROP TABLE ' + w.cust)
    w.live.sql(1, 'CREATE TABLE %s (id %s, email %s, name %s NOT NULL) ENGINE=MyISAM' % (w.cust, w.live.ints[0], w.live.ints[1], w.live.ints[1]))
    with pytest.raises(MaskedCopyRefused, match='cannot roll back'):
        w.service.run({'source': {'sid': 'a'}, 'target': {'sid': 'b'}, 'tables': [{'source': w.cust}], 'rules': {w.cust: {'name': 'null'}}})
    assert w.live.sql(1, 'SELECT COUNT(*) FROM ' + w.cust)[0][0] == 0


def test_the_test_data_tool_comes_from_each_engines_descriptor():
    from pgadmin.cdeadmin.data_developer.routes import test_data_tool_of
    assert {e: test_data_tool_of(e)['tab'] for e in ('postgresql', 'mysql', 'mariadb', 'sqlite', 'duckdb', 'firebird')} == {
        'postgresql': 'postgresql-test-data', 'mysql': 'mysql-test-data', 'mariadb': 'mariadb-test-data', 'sqlite': 'sqlite-test-data',
        'duckdb': 'duckdb-test-data', 'firebird': 'firebird-test-data'}
    assert test_data_tool_of('mariadb')['label'] == 'Test data'
    assert test_data_tool_of('not_an_engine') is None and test_data_tool_of(None) is None


def test_the_test_data_tool_route_keeps_to_the_users_servers(api, monkeypatch):
    from pgadmin.cdeadmin.workspace import security_authority
    from pgadmin.cdeadmin.data_developer import routes
    servers = {1: SimpleNamespace(user_id=7)}
    monkeypatch.setattr(security_authority, '_resolve_server_record', lambda sid: servers.get(sid))
    monkeypatch.setattr(routes, '_engine_of', lambda server: 'sqlite')
    c = api.client
    ok = c.post('/cdeadmin/data_developer/test_data_tool', json={'sid': 1})
    assert ok.status_code == 200 and ok.get_json()['data'] == {'engine': 'sqlite', 'tab': 'sqlite-test-data', 'label': 'Generate SQLite test data'}
    assert c.post('/cdeadmin/data_developer/test_data_tool', json={'sid': 99}).status_code == 400
    assert c.post('/cdeadmin/data_developer/test_data_tool', json={'sid': 'x'}).status_code == 400
    monkeypatch.setattr(routes, '_engine_of', lambda server: 'redis')
    assert c.post('/cdeadmin/data_developer/test_data_tool', json={'sid': 1}).status_code == 400
