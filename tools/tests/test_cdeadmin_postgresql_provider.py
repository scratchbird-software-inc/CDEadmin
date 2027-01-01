##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""PostgreSQL preservation provider tests for CDE-PREP-050."""

from __future__ import annotations

import copy
import json
import sys
import unittest
import uuid
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

if 'pgadmin' not in sys.modules:
    pgadmin_package = ModuleType('pgadmin')
    pgadmin_package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = pgadmin_package

from pgadmin.cdeadmin.core import (  # noqa: E402
    EndpointContext,
    ProviderRegistry,
    endpoint_scope,
    route_query_tool_execute,
    route_query_tool_fetch,
    route_query_tool_manager,
    route_query_tool_poll,
)
from pgadmin.cdeadmin.providers.postgresql.provider import (  # noqa: E402
    LEGACY_DRIVER_TYPE,
    POSTGRESQL_ADMIN_OPERATIONS,
    PostgreSQLCatalogSource,
    PostgreSQLProvider,
    PostgreSQLProviderError,
    TABULAR_RENDER_CAPABILITY,
    TOOL_DISPOSITIONS,
)


MANIFEST_PATH = (
    WEB / 'pgadmin/cdeadmin/providers/postgresql/provider_manifest.json'
)
PROVIDER_ROOT = MANIFEST_PATH.parent


class PreparedTransactionTests(unittest.TestCase):
    def test_disabled_capacity_does_not_dispatch_prepare(self):
        from psycopg.pq import ExecStatus, TransactionStatus

        pgconn = Mock(transaction_status=TransactionStatus.INTRANS)
        pgconn.exec_.return_value = Mock(
            status=ExecStatus.TUPLES_OK, ntuples=1,
            get_value=Mock(return_value=b'0'),
        )
        state = SimpleNamespace(connection=SimpleNamespace(conn=SimpleNamespace(pgconn=pgconn)),
                                prepared_gid=None, uncertain=False)
        with self.assertRaisesRegex(PostgreSQLProviderError, 'disabled on this instance'):
            PostgreSQLProvider._control_prepared_transaction(state, 'prepare')
        pgconn.exec_.assert_called_once_with(b'SHOW max_prepared_transactions')
        self.assertIsNone(state.prepared_gid)
        self.assertFalse(state.uncertain)

    def test_unconfirmed_resolution_keeps_the_native_recovery_id(self):
        from psycopg.pq import TransactionStatus

        pgconn = Mock(transaction_status=TransactionStatus.IDLE)
        pgconn.exec_.side_effect = OSError('connection lost')
        state = SimpleNamespace(connection=SimpleNamespace(conn=SimpleNamespace(pgconn=pgconn)),
                                prepared_gid='scratchrobin_abc123', uncertain=False)
        with self.assertRaisesRegex(PostgreSQLProviderError, 'unknown for scratchrobin_abc123'):
            PostgreSQLProvider._control_prepared_transaction(state, 'commit')
        pgconn.exec_.assert_called_once_with(b"COMMIT PREPARED 'scratchrobin_abc123'")
        self.assertEqual(state.prepared_gid, 'scratchrobin_abc123')
        self.assertTrue(state.uncertain)


def endpoint(label='one'):
    endpoint_id = uuid.uuid5(uuid.NAMESPACE_URL, f'postgresql:{label}')

    def namespace(purpose):
        return str(uuid.uuid5(endpoint_id, f'namespace:{purpose}'))

    return EndpointContext(
        endpoint_id=str(endpoint_id),
        mode='legacy_native',
        experience_family='postgresql',
        provider_id='org.pgadmin.postgresql',
        provider_version='9.17.0',
        profile_id='postgresql-native',
        profile_version='18.3',
        target_adapter_id='legacy-pgadmin-server',
        target_adapter_version='9.17.0',
        pool_namespace=namespace('pool'),
        session_namespace=namespace('session'),
        cache_namespace=namespace('cache'),
        diagnostic_namespace=namespace('diagnostic'),
        effective_permissions=frozenset({
            'network', 'secret_read', 'data_read', 'data_write',
            'administer', 'execute',
        }),
        legacy_driver_type=LEGACY_DRIVER_TYPE,
    )


class FakePermissions:
    def __init__(self, allowed=None):
        self.allowed = set(allowed or {
            'network', 'data_read', 'execute',
        })
        self.calls = []

    def require(self, permission_id, scope='endpoint'):
        self.calls.append((permission_id, scope))
        if permission_id not in self.allowed:
            raise RuntimeError(f'denied: {permission_id}')

    def acquire_secret(self, reference_id, principal, purpose, expected_kind):
        self.calls.append((
            'secret', reference_id, principal, purpose, expected_kind,
        ))
        return FakeLease(b'delegated-password')


class FakeLease:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def use(self, callback):
        return callback(memoryview(self.value))


class FakeConnection:
    def __init__(self):
        self.executions = []
        self.cancelled = []
        self.connect_calls = []
        self.conn = self

    def connected(self):
        return True

    def connect(self, **values):
        self.connect_calls.append(values)
        return True, None

    def transaction_status(self):
        return 2

    def execute_async(self, source, parameters=None, **kwargs):
        self.executions.append((source, parameters, kwargs))
        return True, None

    def poll(self, **_kwargs):
        return 1, None

    def async_fetchmany_2darray(self, records):
        return True, [[1, 'row']]

    def get_column_info(self):
        return [{'name': 'id'}, {'name': 'value'}]

    def cancel_transaction(self, connection_id, database_id):
        self.cancelled.append((connection_id, database_id))
        return True, 'cancelled'

    def execute_void(self, source, **_kwargs):
        self.executions.append((source, None, {'mode': 'void'}))
        return True, 'executed'

    def execute_dict(self, source, **_kwargs):
        self.executions.append((source, None, {'mode': 'dict'}))
        return True, {'rows': [{'name': 'qualified'}]}


class FakeManager:
    version = 18.3
    server_type = 'pg'
    user = 'postgres'

    def __init__(self, connection=None):
        self._connection = connection or FakeConnection()
        self.connection_calls = []
        self.release_calls = []

    def release(self, **kwargs):
        self.release_calls.append(kwargs)

    def connection(self, **kwargs):
        self.connection_calls.append(kwargs)
        return self._connection


class FakeDriver:
    def __init__(self, manager=None):
        self.manager = manager or FakeManager()
        self.server_ids = []

    def connection_manager(self, server_id):
        self.server_ids.append(server_id)
        return self.manager

    def delegated_connection_manager(
        self, server_id, owner_id, source_kind='server'
    ):
        self.server_ids.append((server_id, owner_id, source_kind))
        return self.manager

    @staticmethod
    def version():
        return '3.3.4'


class FakeCatalog:
    def __init__(self):
        self.calls = []

    def read(self, kind, route, object_id=None):
        self.calls.append((kind, dict(route), object_id))
        rows = {
            'database': [{'did': 10, 'name': 'appdb'}],
            'schema': [{'oid': 20, 'name': 'public'}],
            'table': [{'oid': 30, 'name': 'orders'}],
        }
        return rows[kind]


def parent_resource(child_kind, **route):
    postgresql = {'child_kind': child_kind, 'server_id': 7}
    postgresql.update(route)
    return {
        'identity': {},
        'endpoint_id': endpoint().endpoint_id,
        'resource_id': 'postgresql:endpoint',
        'identity_kind': 'endpoint',
        'resource_kind': 'endpoint',
        'model_family': 'relational',
        'display_name': 'PostgreSQL',
        'authority_path': ['server', '7'],
        'display_path': ['PostgreSQL'],
        'is_virtual': False,
        'generation': 'generation-1',
        'capability_ids': [],
        'extensions': {'postgresql': postgresql},
    }


class PostgreSQLProviderContractTests(unittest.TestCase):

    def setUp(self):
        self.permissions = FakePermissions()
        self.driver = FakeDriver()
        self.catalog = FakeCatalog()

        def pages(connection, source, parameters):
            connection.executions.append((source, parameters or None, {}))
            yield {'rows': [[1, 'row']],
                   'columns': [{'name': 'id'}, {'name': 'value'}],
                   'has_page': True, 'result_set_index': 0,
                   'row_offset': 0, 'result_set_end': True}

        replacement = patch(
            'pgadmin.cdeadmin.providers.postgresql.execution.result_pages',
            side_effect=pages)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.provider = PostgreSQLProvider(
            endpoint(), self.permissions, self.driver, self.catalog
        )

    def test_autocommit_policy_preserves_pending_work(self):
        session = self.provider.open_session({
            'route': {'server_id': 7, 'database_id': 10},
        })
        connection = self.provider._sessions[session['session_id']].connection
        connection.autocommit = True
        connection.transaction_status = lambda: 0
        observed = self.provider.control_transaction({
            **session, 'action': 'autocommit_off'})
        self.assertIs(False, observed['provider_payload']['autocommit'])
        connection.transaction_status = lambda: 2
        with self.assertRaisesRegex(Exception, 'pending transaction'):
            self.provider.control_transaction({
                **session, 'action': 'autocommit_on'})
        self.assertIs(False, connection.autocommit)
        self.assertEqual([], connection.executions)
        observed = self.provider.control_transaction({
            **session, 'action': 'autocommit_off'})
        self.assertIs(False, observed['provider_payload']['autocommit'])
        connection.transaction_status = lambda: 0
        self.provider.control_transaction({
            **session, 'action': 'autocommit_on'})
        self.assertIs(True, connection.autocommit)
        state = self.provider._sessions[session['session_id']]
        state.uncertain = True
        self.assertIsNone(self.provider.describe_transaction(session)[
            'provider_payload']['autocommit'])
        with self.assertRaises(Exception):
            self.provider.control_transaction({
                **session, 'action': 'autocommit_off'})

    def test_production_manifest_matches_structural_provider(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
        schema = json.loads((
            WEB / 'pgadmin/cdeadmin/contracts/v1/contract.schema.json'
        ).read_text(encoding='utf-8'))
        interfaces = schema['x-cdeadmin-provider-interfaces']
        for contract_name in manifest['contracts']:
            for method_name in interfaces[contract_name]:
                self.assertTrue(callable(getattr(
                    self.provider, method_name, None
                )))

    def test_endpoint_adapter_reports_and_discovers_runtime(self):
        request = {'route': {'server_id': 7}}
        diagnostic = self.provider.validate_endpoint(request)
        discovered = self.provider.discover_endpoint(request)
        self.assertEqual('CDE_PG_ENDPOINT_VALID', diagnostic['code'])
        self.assertEqual(
            '18.3', discovered['verified_runtime']['server_version']
        )
        # The endpoint service records engine_id/version (survey B6).
        self.assertEqual('postgresql',
                         discovered['verified_runtime']['engine_id'])
        self.assertEqual('18.3', discovered['verified_runtime']['version'])
        self.assertEqual(
            LEGACY_DRIVER_TYPE, discovered['verified_runtime']['driver']
        )
        self.assertEqual(
            'verified', discovered['verified_runtime']['verification_state']
        )

    def test_endpoint_discovery_accepts_real_libpq_integer_version(self):
        self.driver.manager.version = 180003
        result = self.provider.discover_endpoint({'route': {'server_id': 7}})
        self.assertEqual('18.3',
                         result['verified_runtime']['server_version'])
        self.assertEqual(180003, self.driver.manager.version)
        # Owner decision 2026-11-08: every version the PostgreSQL project
        # supports is admitted, not only the tested profile version.
        self.driver.manager.version = 180004
        result = self.provider.discover_endpoint({'route': {'server_id': 7}})
        self.assertEqual('18.4',
                         result['verified_runtime']['server_version'])
        self.driver.manager.version = 160015
        result = self.provider.discover_endpoint({'route': {'server_id': 7}})
        self.assertEqual('16.15',
                         result['verified_runtime']['server_version'])

    def test_endpoint_discovery_rejects_unsupported_runtime_or_driver(self):
        # PostgreSQL 13's final release was 2025-11-13; the project no
        # longer supports it, so ScratchBird Studio refuses it with the reason.
        self.driver.manager.version = 130022
        with self.assertRaisesRegex(
            PostgreSQLProviderError, 'no longer supported'
        ):
            self.provider.discover_endpoint({'route': {'server_id': 7}})
        self.driver.manager.version = 'latest'
        with self.assertRaisesRegex(
            PostgreSQLProviderError, 'could not be read'
        ):
            self.provider.discover_endpoint({'route': {'server_id': 7}})

    def test_preserved_administration_declares_every_relational_concept(self):
        descriptor = self.provider.visual_admin_descriptor()
        coverage = descriptor['concept_coverage']
        self.assertTrue(coverage['declaration_ready'])
        self.assertFalse(coverage['activation_ready'])
        self.assertEqual(0, coverage['undeclared_count'])
        concepts = coverage['families'][0]['concepts']
        self.assertTrue(all(
            item['declared_status'] == 'supported' for item in concepts
        ))
        self.assertTrue(all(
            item['external_surface'] ==
            'pgadmin.preserved-postgresql-administration'
            for item in concepts
        ))
        self.assertTrue(all(
            item['operation_obligations'] for item in concepts
        ))
        self.driver.manager.version = 18.3
        self.driver.version = lambda: '3.2.10'
        with self.assertRaisesRegex(
            PostgreSQLProviderError, 'approved exact versions'
        ):
            self.provider.discover_endpoint({'route': {'server_id': 7}})

    def test_database_schema_table_resource_coverage_is_provider_owned(self):
        requests = (
            parent_resource('database'),
            parent_resource('schema', database_id=10),
            parent_resource('table', database_id=10, schema_id=20),
        )
        resources = [
            self.provider.list_resources(request)[0]
            for request in requests
        ]
        self.assertEqual(
            ['database', 'schema', 'table'],
            [item['resource_kind'] for item in resources],
        )
        self.assertEqual(
            ['appdb', 'public', 'orders'],
            [item['display_name'] for item in resources],
        )
        self.assertEqual(
            [('data_read', 'resource')] * 3, self.permissions.calls
        )

    def test_database_bound_workspace_uses_own_catalog_and_native_identity(self):
        capture = {'resources': [{'resource_id': 'postgresql:pg_opfamily:91',
            'resource_kind': 'operator-family', 'display_name': 'family',
            'display_path': ['appdb', 'public', 'family'], 'native': {
                'catalog': 'pg_opfamily', 'oid': 91, 'schema': 'public',
                'catalog_row': {'index_method_name': 'btree'}}}]}
        self.provider.capture_catalog = Mock(return_value=capture)
        parent = {**parent_resource('database'), 'resource_kind': 'server',
                  'route': {'server_id': 7, 'database_id': 10}}
        resource = self.provider.list_resources(parent)[0]
        self.assertEqual(resource['resource_id'], 'postgresql:pg_opfamily:91')
        self.assertEqual(resource['extensions']['postgresql']['native']['index_method'], 'btree')
        # The inherited route chain rides every captured resource (parity
        # matrix blocker 5); an operator family has no legacy node.
        self.assertEqual(
            {'sid': 7, 'did': 10, 'scid': None, 'tid': None, 'oid': 91,
             'node_type': None},
            resource['extensions']['postgresql']['legacy_route'])
        self.provider.capture_catalog.assert_called_once_with(parent['route'], include_system=False)
        # The provider tree follows the inherited "Show system objects"
        # preference (M3); a system object inspects from a capture that
        # includes system objects whatever the preference says.
        self.provider.capture_catalog = Mock(return_value=capture)
        with patch.object(type(self.provider), '_show_system_objects',
                          staticmethod(lambda: True)):
            self.provider.list_resources(parent)
        self.provider.capture_catalog.assert_called_once_with(parent['route'], include_system=True)
        # Inspect confirms the listed object with one catalog row instead
        # of re-capturing the database (M3 performance, 2026-11-11).
        self.provider.capture_catalog = Mock(return_value=capture)
        connection = self.driver.manager._connection
        with patch('flask.has_request_context', lambda: False):
            inspected = self.provider.inspect_resource(
                {**resource, 'route': {'server_id': 7, 'database_id': 10}})
        self.assertEqual(inspected['resource_id'], resource['resource_id'])
        self.assertNotIn('route', inspected)
        self.assertEqual(
            'SELECT 1 FROM pg_catalog.pg_opfamily WHERE oid = 91',
            connection.executions[-1][0])
        self.provider.capture_catalog.assert_not_called()
        # The private attachment is released again.
        self.assertTrue(self.driver.manager.release_calls)
        self.assertEqual({}, self.provider._sessions)
        with patch.object(connection, 'execute_dict',
                          return_value=(True, {'rows': []})), \
                self.assertRaisesRegex(PostgreSQLProviderError,
                                       'no longer exists'):
            self.provider.inspect_resource(resource)
        with patch.object(connection, 'execute_dict',
                          return_value=(False, 'boom')), \
                self.assertRaisesRegex(PostgreSQLProviderError,
                                       'lookup failed'):
            self.provider.inspect_resource(resource)

    def test_existence_query_admits_only_captured_catalogs(self):
        from pgadmin.cdeadmin.providers.postgresql.catalog_capture import (
            existence_query)
        self.assertEqual(
            'SELECT 1 FROM pg_catalog.pg_class WHERE oid = 16393',
            existence_query('pg_class', 16393))
        self.assertEqual(
            'SELECT 1 FROM pg_catalog.pg_attribute WHERE attrelid = 16393 '
            'AND attnum = 2 AND NOT attisdropped',
            existence_query('pg_attribute', 16393, 2))
        self.assertEqual(
            'SELECT 1 FROM pg_catalog.pg_largeobject_metadata WHERE oid = 5',
            existence_query('pg_largeobject', 5))
        for bad in (('pg_shadow', 1), ('pg_class; --', 1),
                    ('pg_class', '16393'), ('pg_class', True),
                    ('pg_attribute', 16393), ('pg_attribute', 16393, 0)):
            with self.assertRaises(ValueError):
                existence_query(*bad)

    def test_implicit_types_stay_hidden_as_on_the_inherited_tree(self):
        def typ(oid, name, typrelid=0):
            return {'resource_id': f'postgresql:pg_type:{oid}',
                    'resource_kind': 'type', 'display_name': name,
                    'display_path': ['appdb', 'service', name],
                    'native': {'catalog': 'pg_type', 'oid': oid,
                               'schema': 'service', 'catalog_row': {
                                   # OIDs arrive as text in captured rows.
                                   'typname': name,
                                   'typrelid': str(typrelid)}}}
        table = {'resource_id': 'postgresql:pg_class:16393',
                 'resource_kind': 'table', 'display_name': 'assets',
                 'display_path': ['appdb', 'service', 'assets'],
                 'native': {'catalog': 'pg_class', 'oid': 16393,
                            'schema': 'service',
                            'catalog_row': {'relkind': 'r'}}}
        composite = {**table, 'resource_id': 'postgresql:pg_class:16500',
                     'resource_kind': 'composite-type',
                     'native': {**table['native'], 'oid': 16500,
                                'catalog_row': {'relkind': 'c'}}}
        capture = {'resources': [
            table, composite, typ(16394, 'assets', 16393),
            typ(16395, '_assets'), typ(16501, 'address', 16500),
            typ(16502, '_address'), typ(16600, 'mood')]}
        self.provider.capture_catalog = Mock(return_value=capture)
        parent = {**parent_resource('database'), 'resource_kind': 'server',
                  'route': {'server_id': 7, 'database_id': 10}}
        names = [r['display_name'] for r in self.provider.list_resources(
            parent) if r['resource_kind'] == 'type']
        self.assertEqual(['address', 'mood'], names)
        # With system objects shown the inherited node lists row types too,
        # but never array types.
        with patch.object(type(self.provider), '_show_system_objects',
                          staticmethod(lambda: True)):
            names = [r['display_name'] for r in self.provider.list_resources(
                parent) if r['resource_kind'] == 'type']
        self.assertEqual(['assets', 'address', 'mood'], names)

    def test_relations_list_their_columns_as_children(self):
        table = {'resource_id': 'postgresql:pg_class:16393',
                 'resource_kind': 'table', 'display_name': 'assets',
                 'display_path': ['appdb', 'service', 'assets'],
                 'native': {'catalog': 'pg_class', 'oid': 16393,
                            'schema': 'service', 'catalog_row': {},
                            'children': {'pg_attribute': [
                                {'attname': 'asset_id', 'attnum': 1,
                                 'attnotnull': True,
                                 'formatted_type': 'integer'},
                                {'attname': 'tag', 'attnum': 2,
                                 'attnotnull': False,
                                 'formatted_type': 'character varying(40)',
                                 'comment': 'label'}]}}}
        schema = {'resource_id': 'postgresql:pg_namespace:16500',
                  'resource_kind': 'schema', 'display_name': 'service',
                  'display_path': ['appdb', 'service'],
                  'native': {'catalog': 'pg_namespace', 'oid': 16500,
                             'schema': None, 'catalog_row': {}}}
        self.provider.capture_catalog = Mock(
            return_value={'resources': [schema, table]})
        parent = {**parent_resource('database'), 'resource_kind': 'server',
                  'route': {'server_id': 7, 'database_id': 10}}
        listed = self.provider.list_resources(parent)
        self.assertEqual(['schema', 'table', 'column', 'column'],
                         [item['resource_kind'] for item in listed])
        tag = listed[3]
        self.assertEqual('postgresql:pg_class:16393:attnum:2',
                         tag['resource_id'])
        # Flat under the branch root like every captured resource; the
        # navigator nests it under the table.
        self.assertEqual(listed[1]['parent_resource_id'],
                         tag['parent_resource_id'])
        self.assertEqual(['appdb', 'service', 'assets', 'tag'],
                         tag['display_path'])
        extension = tag['extensions']['postgresql']
        self.assertEqual({'sid': 7, 'did': 10, 'scid': 16500, 'tid': 16393,
                          'oid': 2, 'node_type': 'column'},
                         extension['legacy_route'])
        self.assertEqual('character varying(40)',
                         extension['native']['data_type'])
        self.assertEqual('postgresql:pg_class:16393',
                         extension['native']['navigator_parent_resource_id'])
        # Inspecting a column finds it in the same listing.
        with patch('flask.has_request_context', lambda: False):
            inspected = self.provider.inspect_resource(tag)
        self.assertEqual(tag['resource_id'], inspected['resource_id'])

    def test_server_scope_lists_databases_roles_and_tablespaces(self):
        rows = {
            'database': [{'did': 10, 'name': 'appdb'}],
            'role': [{'oid': 16400, 'name': 'app_owner'}],
            'tablespace': [{'oid': 1663, 'name': 'pg_default'}],
            # Replica Nodes and pgAgent Jobs (M3): listed at server scope
            # too; none here.
            'replica-node': [], 'pgagent-job': [], 'server-status': [],
        }
        self.provider._catalog = SimpleNamespace(
            read=lambda kind, route, object_id=None: rows[kind])
        root = {**parent_resource('server'), 'resource_kind': 'server',
                'authority_path': ['postgresql', 'endpoint', 'e1'],
                'display_path': ['demo'],
                'extensions': {'postgresql': {
                    'child_kind': 'database', 'server_id': 7}}}
        listed = self.provider.list_resources(root)
        self.assertEqual(['database', 'role', 'tablespace'],
                         [item['resource_kind'] for item in listed])
        chains = [item['extensions']['postgresql']['legacy_route']
                  for item in listed]
        self.assertEqual({'sid': 7, 'did': 10, 'scid': None, 'tid': None,
                          'oid': 10, 'node_type': 'database'}, chains[0])
        self.assertEqual({'sid': 7, 'did': None, 'scid': None, 'tid': None,
                          'oid': 16400, 'node_type': 'role'}, chains[1])
        self.assertEqual('tablespace', chains[2]['node_type'])
        self.assertEqual(['app_owner'], listed[1]['display_path'])
        self.assertEqual(['demo', 'appdb'], listed[0]['display_path'])

    def test_server_scope_lists_replica_nodes_by_walsender_pid(self):
        rows = {'database': [], 'role': [], 'tablespace': [],
                'pgagent-job': [], 'server-status': [],
                'replica-node': [{'pid': 4242, 'name': 'Standby [10.0.0.9]',
                                  'state': 'streaming',
                                  'slot_name': 'standby_a'}]}
        reads = []

        def read(kind, route, object_id=None):
            reads.append((kind, object_id))
            return rows[kind]
        self.provider._catalog = SimpleNamespace(read=read)
        root = {**parent_resource('server'), 'resource_kind': 'server',
                'authority_path': ['postgresql', 'endpoint', 'e1'],
                'display_path': ['demo'], 'generation': 'g1',
                'extensions': {'postgresql': {
                    'child_kind': 'database', 'server_id': 7}}}
        listed = self.provider.list_resources(root)
        self.assertEqual(['replica-node'],
                         [item['resource_kind'] for item in listed])
        node = listed[0]
        self.assertEqual('postgresql:postgresql/endpoint/e1/replica-node/'
                         '4242', node['resource_id'])
        self.assertEqual(['Standby [10.0.0.9]'], node['display_path'])
        extension = node['extensions']['postgresql']
        self.assertEqual(4242, extension['object_id'])
        self.assertEqual({'sid': 7, 'did': None, 'scid': None, 'tid': None,
                          'oid': 4242, 'node_type': 'replica_nodes'},
                         extension['legacy_route'])
        self.assertEqual('streaming',
                         extension['native']['catalog_metadata']['state'])
        with patch('flask.has_request_context', lambda: False):
            inspected = self.provider.inspect_resource(node)
        self.assertEqual(('replica-node', 4242), reads[-1])
        for key in ('resource_id', 'display_path', 'authority_path'):
            self.assertEqual(node[key], inspected[key], key)

    def test_server_scope_lists_one_read_only_server_status(self):
        rows = {'database': [], 'role': [], 'tablespace': [], 'replica-node': [], 'pgagent-job': [],
                'server-status': [{'oid': 1, 'name': 'Server status', 'version': '18.3', 'uptime_seconds': 90,
                                   'connections': 4, 'max_connections': 100, 'active_sessions': None}]}
        self.provider._catalog = SimpleNamespace(read=lambda kind, route, object_id=None: rows[kind])
        root = {**parent_resource('server'), 'resource_kind': 'server',
                'authority_path': ['postgresql', 'endpoint', 'e1'], 'display_path': ['demo'], 'generation': 'g1',
                'extensions': {'postgresql': {'child_kind': 'database', 'server_id': 7}}}
        listed = self.provider.list_resources(root)
        self.assertEqual(['server-status'], [item['resource_kind'] for item in listed])
        native = listed[0]['extensions']['postgresql']['native']
        self.assertEqual(90, native['uptime_seconds'])
        # A value this role may not see stays empty; it is never turned into zero.
        self.assertIsNone(native['active_sessions'])
        self.assertEqual(['Server status'], listed[0]['display_path'])

    def test_server_scope_lists_pgagent_jobs_by_job_id(self):
        rows = {'database': [], 'role': [], 'tablespace': [],
                'replica-node': [], 'server-status': [],
                'pgagent-job': [{'jobid': 3, 'jobname': 'nightly vacuum',
                                 'jobenabled': True, 'jlgstatus': 's',
                                 'jobclass': 'Routine Maintenance',
                                 'name': 'nightly vacuum'}]}
        self.provider._catalog = SimpleNamespace(
            read=lambda kind, route, object_id=None: rows[kind])
        root = {**parent_resource('server'), 'resource_kind': 'server',
                'authority_path': ['postgresql', 'endpoint', 'e1'],
                'display_path': ['demo'], 'generation': 'g1',
                'extensions': {'postgresql': {
                    'child_kind': 'database', 'server_id': 7}}}
        job = self.provider.list_resources(root)[0]
        self.assertEqual('pgagent-job', job['resource_kind'])
        self.assertEqual('postgresql:postgresql/endpoint/e1/pgagent-job/3',
                         job['resource_id'])
        self.assertEqual(['nightly vacuum'], job['display_path'])
        extension = job['extensions']['postgresql']
        self.assertEqual({'sid': 7, 'did': None, 'scid': None, 'tid': None,
                          'oid': 3, 'node_type': 'pga_job'},
                         extension['legacy_route'])
        self.assertEqual('Routine Maintenance',
                         extension['native']['catalog_metadata']['jobclass'])

    def test_server_scope_inspect_keeps_the_listed_identity(self):
        rows = {'role': [{'oid': 16400, 'name': 'app_owner'}]}
        self.provider._catalog = SimpleNamespace(
            read=lambda kind, route, object_id=None: rows[kind])
        root = {**parent_resource('server'), 'resource_kind': 'server',
                'authority_path': ['postgresql', 'endpoint', 'e1'],
                'display_path': ['demo'], 'generation': 'g1',
                'extensions': {'postgresql': {
                    'child_kind': 'database', 'server_id': 7}}}
        self.provider._catalog.read = lambda kind, route, object_id=None: (
            rows['role'] if kind == 'role' else [])
        listed = [item for item in self.provider.list_resources(root)
                  if item['resource_kind'] == 'role'][0]
        with patch('flask.has_request_context', lambda: False):
            inspected = self.provider.inspect_resource(listed)
        for key in ('resource_id', 'authority_path', 'display_path',
                    'parent_resource_id', 'generation'):
            self.assertEqual(listed[key], inspected[key], key)

    def test_resource_contributions_are_postgresql_owned_and_read_only(self):
        contributions = self.provider.resource_contributions()
        inspector = contributions['inspectors'][0]
        command = contributions['commands'][0]
        self.assertEqual(
            'postgresql.catalog.inspector', inspector.inspector_id
        )
        self.assertEqual('postgresql.catalog.inspect', command.command_id)
        self.assertEqual('postgresql.catalog.read', command.capability_id)
        self.assertEqual('read', command.mutation_class)
        self.assertEqual('data_read', command.required_permission)

    def test_every_captured_kind_has_read_only_inspection(self):
        from pgadmin.cdeadmin.providers.postgresql.catalog_capture import (
            CAPTURE_RESOURCE_KINDS,
        )
        contributions = self.provider.resource_contributions()
        for contribution in (*contributions['inspectors'], *contributions['commands']):
            self.assertTrue(CAPTURE_RESOURCE_KINDS <= contribution.resource_kinds)
            self.assertIn('row-policy', contribution.resource_kinds)
        # Inspection does not invent mutation support for documentary kinds.
        self.assertFalse(self.provider.supports_admin_operation('composite-relation', 'drop'))

    def test_captured_policy_matches_form_without_rewriting_native_identity(self):
        item = {'resource_id': 'postgresql:pg_policy:92',
            'resource_kind': 'policy', 'display_name': 'visible rows',
            'display_path': ['appdb', 'public', 'visible rows'],
            'native': {'catalog': 'pg_policy', 'oid': 92, 'schema': 'public',
                       'catalog_row': {'polrelid': 81}}}
        self.provider.capture_catalog = Mock(return_value={'resources': [item]})
        parent = {**parent_resource('database'), 'resource_kind': 'server',
                  'route': {'server_id': 7, 'database_id': 10}}
        resource = self.provider.list_resources(parent)[0]
        self.assertEqual(resource['resource_kind'], 'row-policy')
        self.assertEqual(resource['resource_id'], item['resource_id'])
        extension = resource['extensions']['postgresql']
        self.assertEqual(extension['catalog_kind'], 'policy')
        self.assertEqual(extension['object_id'], 92)
        self.assertEqual(extension['native']['catalog_row']['polrelid'], 81)
        self.assertEqual(self.provider.inspect_resource(resource)['resource_kind'], 'row-policy')
        self.assertEqual(item['resource_kind'], 'policy')

    def test_session_execution_result_operation_and_diagnostic_adapters(self):
        session = self.provider.open_session({
            'route': {'server_id': 7, 'database_id': 10},
        })
        execution = {
            'execution_id': 'execution-1',
            'session_id': session['session_id'],
            'source': 'SELECT 1',
            'parameters': {},
        }
        operation = self.provider.execute(execution)
        self.provider._operations[
            operation['operation_id']].execution.worker.join(timeout=2)
        result = self.provider.describe_result(operation)
        current = self.provider.get_operation(operation)
        transaction = self.provider.describe_transaction(session)
        diagnostic = self.provider.translate_diagnostic({
            'code': '42601',
            'message': 'syntax error',
            'severity': 'error',
            'retryable': False,
            'details': {'position': 3},
        })
        self.assertTrue(result['complete'])
        self.assertEqual(
            [[1, 'row']], result['extensions']['postgresql']['rows']
        )
        self.assertTrue(current['terminal'])
        self.assertEqual(
            'PostgreSQL provider-owned opaque value',
            transaction['provider_payload']['interpretation'],
        )
        self.assertEqual('42601', diagnostic['code'])

    def test_delegated_session_uses_owner_bound_manager_and_secret_lease(self):
        session = self.provider.open_session({'route': {
            'server_id': 7, 'owner_id': 11,
            'principal_reference': 'worker:delegation-one',
            'credential_reference_id': str(uuid.uuid4()),
            'credential_kind': 'database_password',
        }})
        self.assertEqual([(7, 11, 'server')], self.driver.server_ids)
        self.assertEqual(
            'worker:delegation-one', session['principal_reference']
        )
        self.assertEqual([{
            'user': 'postgres',
            'password': 'delegated-password',
            'tunnel_password': '',
        }], self.driver.manager._connection.connect_calls)

    def test_semantic_query_uses_preserved_postgresql_execution(self):
        session = self.provider.open_session({
            'route': {'server_id': 7, 'database_id': 10},
        })
        model = {
            'contract_version': '1.0.0',
            'name': 'PostgreSQL provider model',
            'description': 'Provider execution qualification',
            'sources': [{
                'id': 'facts', 'resource_id': 'postgresql:facts',
                'relation': ['public', 'facts'], 'alias': 'facts',
            }],
            'joins': [], 'dimensions': [],
            'measures': [{
                'id': 'row_count', 'name': 'Row count',
                'aggregation': 'count', 'field': None, 'format': '0',
            }],
            'default_filters': [], 'materializations': [],
            'security': {}, 'annotations': {'qualification': True},
        }
        query = {
            'axes': {'rows': [], 'columns': [], 'pages': []},
            'measures': ['row_count'], 'filters': [],
            'totals': False, 'limit': 10,
        }
        descriptor = self.provider.semantic_model_descriptor()
        operation = self.provider.execute_analysis({
            'session_id': session['session_id'],
            'execution_id': 'semantic-execution-1',
            'semantic_model': model,
            'semantic_query': query,
        })
        self.provider._operations[
            operation['operation_id']].execution.worker.join(timeout=2)
        result = self.provider.describe_result(operation)
        source, parameters, _options = (
            self.driver.manager._connection.executions[-1]
        )
        self.assertTrue(descriptor['execution_available'])
        self.assertEqual('postgresql-sql', descriptor['language_profile'])
        self.assertIn(
            'period_comparison',
            descriptor['time_intelligence']['operations'],
        )
        self.assertIn(
            'running_sum', descriptor['analytical_windows']['operations']
        )
        self.assertIn('COUNT(*)', source)
        self.assertIn('"public"."facts" AS "facts"', source)
        self.assertIsNone(parameters)
        self.assertTrue(result['complete'])

    def test_cancel_uses_preserved_connection_authority(self):
        session = self.provider.open_session({
            'route': {
                'server_id': 7,
                'database_id': 10,
                'connection_id': 'query-tool-1',
            },
        })
        operation = self.provider.execute({
            'execution_id': 'execution-1',
            'session_id': session['session_id'],
            'source': 'SELECT pg_sleep(10)',
            'parameters': {},
        })
        token = self.provider._operations[operation['operation_id']].execution
        token.cancel = Mock(return_value=True)
        cancelled = self.provider.cancel(operation)
        self.assertTrue(
            cancelled['provider_receipt']['cancel_request_accepted']
        )
        self.assertEqual(
            'pending-provider-observation',
            cancelled['provider_receipt']['outcome'],
        )
        self.assertFalse(cancelled['terminal'])
        token.cancel.assert_called_once_with()
        self.assertNotEqual('query-tool-1',
                            session['provider_state']['connection_id'])

    def test_data_studio_contributions_are_postgresql_owned(self):
        contributions = self.provider.data_studio_contributions()
        language = contributions['languages'][0]
        completion = contributions['completions'][0]
        session = contributions['sessions'][0]
        execution = contributions['executions'][0]
        self.assertEqual('postgresql-sql', language.language_profile)
        self.assertEqual(
            'postgresql.query-tool.completion',
            completion.contribution_id,
        )
        self.assertEqual(
            'postgresql.query-tool.session', session.contribution_id
        )
        self.assertEqual(
            'postgresql.query-tool.execution', execution.contribution_id
        )

    def test_data_studio_completion_uses_session_bound_adapter(self):
        from contextlib import nullcontext
        from psycopg.pq import TransactionStatus
        session = self.provider.open_session({
            'route': {'server_id': 7, 'database_id': 10},
        })
        adapter = Mock()
        adapter.get_completions.return_value = [{'label': 'orders'}]
        self.provider._completion_adapters[session['session_id']] = adapter
        self.provider._sessions[session['session_id']].connection.info = SimpleNamespace(
            transaction_status=TransactionStatus.INTRANS)
        with patch('pgadmin.cdeadmin.providers.postgresql.editor_context.read_scope', return_value=nullcontext()):
            actual = self.provider.complete({
                'session_id': session['session_id'],
                'full_source': 'SELECT * FROM ord',
                'source_before_cursor': 'ord',
            })
        self.assertEqual([{'label': 'orders'}], actual)
        adapter.get_completions.assert_called_once_with(
            'SELECT * FROM ord', 'ord'
        )

    def test_result_contribution_normalizes_postgresql_tabular_rows(self):
        contribution = self.provider.result_contributions()['adapters'][0]
        provider_result = {
            'result_id': 'result-one',
            'execution_id': 'execution-one',
            'result_kind': 'tabular',
            'schema': {'columns': [{'name': 'id'}]},
            'complete': True,
            'continuation': None,
            'extensions': {
                'postgresql': {'rows': [[1], [2]]},
            },
        }
        descriptor = contribution.describe(None, provider_result)
        self.assertEqual(
            TABULAR_RENDER_CAPABILITY, contribution.required_capability
        )
        self.assertEqual([[1], [2]], descriptor['records'])
        self.assertEqual(
            'SchemaView/DataGridView',
            descriptor['component_reference'],
        )

    def test_result_renderer_selection_is_provider_owned(self):
        selected = self.provider.select_renderer({
            'result_kind': 'tabular',
        })
        self.assertEqual('result-renderer', selected['resource_kind'])
        self.assertEqual(
            [TABULAR_RENDER_CAPABILITY], selected['capability_ids']
        )
        self.assertEqual(
            'SchemaView/DataGridView',
            selected['extensions']['postgresql']['component_reference'],
        )

    def test_tool_dispositions_are_explicit_and_provider_local(self):
        tools = self.provider.list_tools({'route': {'server_id': 7}})
        self.assertEqual(set(TOOL_DISPOSITIONS), {
            item['display_name'] for item in tools
        })
        for item in tools:
            disposition = item['extensions']['postgresql']
            self.assertEqual('provider-local', disposition['ownership'])
            self.assertFalse(disposition['common_service'])

    def test_provider_instances_do_not_share_endpoint_state(self):
        second = PostgreSQLProvider(
            endpoint('two'), FakePermissions(), self.driver, self.catalog
        )
        self.provider.open_session({'route': {'server_id': 7}})
        self.assertTrue(self.provider._sessions)
        self.assertEqual({}, second._sessions)
        self.assertIsNot(self.provider._sessions, second._sessions)

    def test_non_operational_fixture_coexists_without_state(self):
        fixture = SimpleNamespace(
            validate_endpoint=Mock(), discover_endpoint=Mock()
        )
        self.provider.open_session({'route': {'server_id': 7}})
        self.assertFalse(hasattr(fixture, '_sessions'))
        self.assertNotIn(fixture, self.provider._sessions.values())

    def test_native_advanced_catalog_forms_are_structured_and_exact(self):
        descriptor = self.provider.visual_admin_descriptor()
        resources = {
            item['resource_kind']: item for item in descriptor['objects']
        }
        for kind in ('conversion', 'operator-class', 'operator-family'):
            self.assertEqual(
                {'create', 'alter', 'drop', 'inspect'},
                set(POSTGRESQL_ADMIN_OPERATIONS[kind]),
            )
            operations = {
                item['operation_id']: item
                for item in resources[kind]['operations']
            }
            self.assertEqual(
                set(POSTGRESQL_ADMIN_OPERATIONS[kind]), set(operations)
            )
            self.assertTrue(all(
                item['form']['form_id'].startswith(f'postgresql-{kind}-')
                for item in operations.values()
            ))

    def test_native_advanced_compiler_uses_structured_fields(self):
        route = {'server_id': 7, 'database_id': 10}
        family = self.provider.plan_admin_operation({
            'resource_kind': 'operator-family',
            'operation_id': 'create',
            'draft': {
                'schema': 'public', 'name': 'qualified_family',
                'index_method': 'btree',
            },
            '_provider_route': route,
        })
        self.assertEqual(
            'CREATE OPERATOR FAMILY "public"."qualified_family" '
            'USING btree',
            family['command_preview']['statement'],
        )
        conversion = self.provider.plan_admin_operation({
            'resource_kind': 'conversion',
            'operation_id': 'create',
            'draft': {
                'schema': 'public', 'name': 'qualified_conversion',
                'source_encoding': 'LATIN1', 'target_encoding': 'UTF8',
                'function': 'pg_catalog.latin1_to_utf8',
                'default': False,
            },
            '_provider_route': route,
        })
        self.assertIn(
            "FOR 'LATIN1' TO 'UTF8' FROM pg_catalog.latin1_to_utf8",
            conversion['command_preview']['statement'],
        )

    def test_native_advanced_compiler_rejects_source_fragments(self):
        with self.assertRaisesRegex(
            PostgreSQLProviderError, 'catalog reference'
        ):
            self.provider.plan_admin_operation({
                'resource_kind': 'operator-family',
                'operation_id': 'create',
                'draft': {
                    'schema': 'public', 'name': 'unsafe',
                    'index_method': 'btree; DROP DATABASE postgres',
                },
                '_provider_route': {'server_id': 7, 'database_id': 10},
            })

    def test_native_advanced_form_plans_and_executes_through_provider(self):
        permissions = FakePermissions({
            'network', 'data_read', 'data_write', 'administer', 'execute',
        })
        provider = PostgreSQLProvider(
            replace(
                endpoint('native-form'), runtime_verification_state='verified'
            ),
            permissions, self.driver, self.catalog,
        )
        request = {
            'resource_kind': 'operator-family',
            'operation_id': 'create',
            'draft': {
                'schema': 'public', 'name': 'qualified_family',
                'index_method': 'btree',
            },
            '_provider_route': {'server_id': 7, 'database_id': 10},
        }
        validation = provider.validate_visual_admin(request)
        plan = provider.plan_visual_admin(request)
        self.driver.manager._connection.transaction_status = Mock(return_value=0)
        self.driver.manager._connection.execute_dict = Mock(return_value=(True, {'rows': [{'oid': 10}]}))
        with patch('pgadmin.cdeadmin.providers.postgresql.provider.native_control',
                   side_effect=lambda _conn, command: (True, command.strip(';'))) as control:
            result = provider.apply_visual_admin({
                'plan_id': plan['plan_id'],
                'plan_digest': plan['plan_digest'],
                'confirmed': True,
            })
        self.assertTrue(any(call.args[1] == 'SET LOCAL standard_conforming_strings = on' for call in control.call_args_list))
        self.assertTrue(validation['valid'])
        self.assertEqual('ready', plan['state'])
        self.assertEqual(
            'observed', result['provider_result']['native_outcome']
        )
        self.assertIn(
            'CREATE OPERATOR FAMILY',
            self.driver.manager._connection.executions[-1][0],
        )

    def test_native_admin_literal_policy_failure_never_dispatches_ddl(self):
        permissions = FakePermissions({'network', 'data_read', 'data_write', 'administer', 'execute'})
        provider = PostgreSQLProvider(endpoint(), permissions, self.driver, self.catalog)
        connection = self.driver.manager._connection
        connection.transaction_status = Mock(return_value=0)
        connection.execute_void = Mock(return_value=(True, ''))
        plan = provider.plan_admin_operation({'resource_kind':'operator-family', 'operation_id':'create',
            'draft':{'schema':'public','name':'unexecuted','index_method':'btree'},
            '_provider_route':{'server_id':7,'database_id':10}})
        with patch('pgadmin.cdeadmin.providers.postgresql.provider.native_control',
                   side_effect=lambda _conn, command: (not command.startswith('SET LOCAL'), command)):
            with self.assertRaisesRegex(PostgreSQLProviderError, 'literal policy'):
                provider.apply_admin_operation({'provider_payload':plan['provider_payload']})
        connection.execute_void.assert_not_called()


class PostgreSQLCatalogOwnershipTests(unittest.TestCase):

    def test_catalog_source_uses_existing_templates_for_all_three_levels(self):
        manager = FakeManager()
        driver = FakeDriver(manager)
        renderer = Mock(return_value='SELECT preserved_catalog')
        source = PostgreSQLCatalogSource(driver, renderer)
        manager._connection.execute_dict = Mock(
            return_value=(True, {'rows': [{'did': 10, 'name': 'appdb'}]})
        )
        manager._connection.execute_2darray = Mock(
            side_effect=(
                (True, {'rows': [{'oid': 20, 'name': 'public'}]}),
                (True, {'rows': [{'oid': 30, 'name': 'orders'}]}),
            )
        )
        source.read('database', {'server_id': 7})
        source.read('schema', {'server_id': 7, 'database_id': 10})
        source.read('table', {
            'server_id': 7, 'database_id': 10, 'schema_id': 20,
        })
        templates = [call.args[0] for call in renderer.call_args_list]
        self.assertEqual('databases/sql/#18.3#/nodes.sql', templates[0])
        self.assertEqual('schemas/pg/#18.3#/sql/nodes.sql', templates[1])
        self.assertEqual('tables/sql/#18.3#/nodes.sql', templates[2])

    def test_provider_does_not_copy_postgresql_sql_templates(self):
        self.assertEqual([], list(PROVIDER_ROOT.rglob('*.sql')))
        preserved = (
            WEB / 'pgadmin/browser/server_groups/servers/databases'
        )
        self.assertTrue(any(preserved.rglob('nodes.sql')))

    def test_catalog_source_lists_roles_and_tablespaces_from_templates(self):
        manager = FakeManager()
        driver = FakeDriver(manager)
        renderer = Mock(return_value='SELECT preserved_catalog')
        source = PostgreSQLCatalogSource(driver, renderer)
        # Answer by statement, not call order: role rows are enriched from
        # pg_roles / pg_auth_members, which this test leaves empty.
        catalog = {
            'roles/sql': (True, {'rows': [{
                'oid': 10, 'rolname': 'app_owner', 'rolcanlogin': True}]}),
            'tablespaces/sql': (True, {'rows': [
                {'oid': 1663, 'name': 'pg_default'}]}),
        }
        renderer.side_effect = (
            lambda template, **_kw: 'catalog:' + template.split('/#')[0])

        def execute_dict(sql, *_args):
            for prefix, answer in catalog.items():
                if sql.startswith('catalog:' + prefix):
                    return answer
            return (True, {'rows': []})

        manager._connection.execute_dict = Mock(side_effect=execute_dict)
        roles = source.read('role', {'server_id': 7})
        spaces = source.read('tablespace', {'server_id': 7})
        templates = [call.args[0] for call in renderer.call_args_list]
        self.assertEqual(['roles/sql/#18.3#/nodes.sql',
                          'tablespaces/sql/#18.3#/nodes.sql'], templates)
        self.assertEqual('rid', [k for k in renderer.call_args_list[0].kwargs
                                 if k.endswith('id')][0])
        # The inherited role template names the role rolname.
        self.assertEqual('app_owner', roles[0]['name'])
        self.assertEqual('pg_default', spaces[0]['name'])

    def test_catalog_source_lists_pgagent_jobs_from_the_properties_template(
            self):
        manager = FakeManager()
        renderer = Mock(return_value='SELECT preserved_catalog')
        source = PostgreSQLCatalogSource(FakeDriver(manager), renderer)
        manager._connection.execute_dict = Mock(side_effect=(
            (True, {'rows': [{'installed': True}]}),
            (True, {'rows': [{'jobid': 3, 'jobname': 'nightly vacuum'}]}),
            (True, {'rows': [{'has_connstr': True}]}),
            (True, {'rows': [{'jstid': 9, 'jstname': 'vac'}]}),
            (True, {'rows': [{'jscid': 4, 'jscname': 'daily'}]}),
        ))
        rows = source.read('pgagent-job', {'server_id': 7}, 3)
        # The inherited job template names the job jobname.
        self.assertEqual('nightly vacuum', rows[0]['name'])
        # One job also carries its steps and schedules for the editor (M6).
        templates = [call.args[0] for call in renderer.call_args_list]
        self.assertEqual(['pga_job/sql/pre3.4/properties.sql',
                          'pga_job/sql/pre3.4/steps.sql',
                          'pga_job/sql/pre3.4/schedules.sql'], templates)
        self.assertEqual(3, renderer.call_args_list[0].kwargs['jid'])
        self.assertEqual(True, rows[0]['has_connstr'])
        self.assertEqual('vac', rows[0]['steps'][0]['jstname'])
        self.assertEqual('daily', rows[0]['schedules'][0]['jscname'])

    def test_catalog_source_lists_replica_nodes_from_the_properties_template(
            self):
        manager = FakeManager()
        renderer = Mock(return_value='SELECT preserved_catalog')
        source = PostgreSQLCatalogSource(FakeDriver(manager), renderer)
        manager._connection.execute_dict = Mock(return_value=(
            True, {'rows': [{'pid': 4242, 'name': 'Standby [10.0.0.9]'}]}))
        rows = source.read('replica-node', {'server_id': 7})
        self.assertEqual('Standby [10.0.0.9]', rows[0]['name'])
        self.assertEqual('replica_nodes/sql/#18.3#/properties.sql',
                         renderer.call_args.args[0])
        self.assertIsNone(renderer.call_args.kwargs['pid'])
        source.read('replica-node', {'server_id': 7}, 4242)
        self.assertEqual(4242, renderer.call_args.kwargs['pid'])

    def test_advanced_catalog_binds_native_scope_and_retains_identity(self):
        manager = FakeManager()
        source = PostgreSQLCatalogSource(FakeDriver(manager), Mock())
        connection = manager._connection
        connection.connected = Mock(return_value=True)
        connection.execute_dict = Mock(return_value=(True, {'rows': [
            {'oid': 42, 'name': 'family', 'schema': 'public', 'index_method': 'hash'}]}))
        rows = source.read('operator-family', {'server_id': 7, 'database_id': 10, 'schema_id': 20}, 42)
        self.assertEqual(rows[0]['index_method'], 'hash')
        statement, parameters = connection.execute_dict.call_args.args
        self.assertIn('n.oid=%s AND c.oid=%s', statement)
        self.assertEqual(parameters, [20, 42])
        connection.connected.return_value = False
        with self.assertRaisesRegex(PostgreSQLProviderError, 'Connect to the selected'):
            source.read('access-method', {'server_id': 7, 'database_id': 10})

    def test_operator_and_aggregate_direct_catalogs_preserve_qualified_identity(self):
        manager = FakeManager()
        source = PostgreSQLCatalogSource(FakeDriver(manager), Mock())
        connection = manager._connection
        connection.connected = Mock(return_value=True)
        connection.execute_dict = Mock(return_value=(True, {'rows': []}))
        for kind in ('operator', 'aggregate'):
            self.assertEqual([], source.read(kind, {'server_id':7,'database_id':10,'schema_id':20},42))
            statement, parameters = connection.execute_dict.call_args.args
            self.assertIn('pg_catalog.pg_identify_object', statement)
            self.assertIn('n.oid=%s AND c.oid=%s', statement)
            self.assertEqual(parameters,[20,42])

    def test_unknown_resource_family_is_refused(self):
        source = PostgreSQLCatalogSource(FakeDriver(), Mock())
        with self.assertRaises(PostgreSQLProviderError):
            source.read('future-catalog', {'server_id': 7})


class PostgreSQLQueryToolRoutingTests(unittest.TestCase):

    def test_legacy_query_tool_manager_is_unchanged_without_context(self):
        manager = object()
        app = SimpleNamespace(extensions={})
        self.assertIs(manager, route_query_tool_manager(app, 7, manager))

    def test_verified_endpoint_routes_query_tool_through_provider_port(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
        registry = ProviderRegistry()
        driver = FakeDriver()
        with patch(
            'pgadmin.cdeadmin.providers.postgresql.provider.'
            'DriverRegistry.get',
            return_value=driver,
        ):
            registry.register_package(
                manifest,
                'pgadmin.cdeadmin.providers.postgresql.provider',
            )
            app = SimpleNamespace(extensions={
                'cdeadmin_provider_registry': registry,
            })
            with endpoint_scope(endpoint()):
                actual = route_query_tool_manager(
                    app, 7, driver.manager
                )
                execution = route_query_tool_execute(
                    app,
                    driver.manager._connection,
                    'SELECT 1',
                )
                polled = route_query_tool_poll(
                    app, driver.manager._connection, no_result=True
                )
                fetched = route_query_tool_fetch(
                    app, driver.manager._connection, 100
                )
        self.assertIs(driver.manager, actual)
        self.assertEqual([], driver.server_ids)
        self.assertEqual((True, None), execution)
        self.assertEqual((1, None), polled)
        self.assertEqual((True, [[1, 'row']]), fetched)

    def test_query_tool_source_keeps_postgresql_transactions_local(self):
        source = (
            WEB / 'pgadmin/tools/sqleditor/utils/start_running_query.py'
        ).read_text(encoding='utf-8')
        self.assertIn('route_query_tool_execute(', source)
        self.assertIn('conn.execute_void("BEGIN;")', source)
        self.assertIn('conn.execute_void("ROLLBACK;")', source)
        result_source = (
            WEB / 'pgadmin/tools/sqleditor/__init__.py'
        ).read_text(encoding='utf-8')
        self.assertIn('route_query_tool_poll(', result_source)
        self.assertIn('route_query_tool_fetch(', result_source)
        core_source = ' '.join(
            path.read_text(encoding='utf-8')
            for path in (WEB / 'pgadmin/cdeadmin/core').glob('*.py')
        )
        self.assertNotIn('execute_void("BEGIN;")', core_source)
        self.assertNotIn('execute_void("ROLLBACK;")', core_source)


if __name__ == '__main__':
    unittest.main()
