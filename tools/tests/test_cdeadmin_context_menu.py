##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provider-owned Object Explorer context menu tests."""

import sys
import unittest
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.context_menu import (  # noqa: E402
    CONTEXT_ACTION_SCHEMA,
    connector_context_actions,
    database_target_context_actions,
    endpoint_context_actions,
    resource_context_actions,
    resource_group_context_actions,
)


def declared_database_operations(engine_id):
    """operation_id -> menu category from ui_descriptors/<engine>/operations.json."""
    import json
    path = WEB / 'pgadmin' / 'cdeadmin' / 'ui_descriptors' / engine_id / 'operations.json'
    document = json.loads(path.read_text(encoding='utf-8'))
    return {item['operation_id']: item['menu']['category'] for item in document['operations']
            if item['resource_kind'] == 'database'}


def profile(engine_id, *, route_kind='network', multiple=False):
    database_forms = {
        operation_id: {
            'form_id': (
                f'cdeadmin.{engine_id}-native.database.{operation_id}.v1'
            ),
            'supported': True,
            'disabled_reason': None,
        }
        for operation_id in (
            'define', 'connect', 'create', 'edit', 'alter', 'drop', 'remove'
        )
    }
    return {
        'profile_id': f'{engine_id}-native',
        'display_name': engine_id.title(),
        'engine_id': engine_id,
        'engine_display_name': engine_id.title(),
        'interface_display_name': engine_id.title(),
        'route_kind': route_kind,
        'database_targeting': {
            'multiple': multiple,
            'create_and_activate': multiple,
        },
        'form_contract': {
            'server': {'forms': {
                operation_id: {'form_id': (
                    f'cdeadmin.{engine_id}-native.server.'
                    f'{operation_id}.v1'
                )}
                for operation_id in ('define', 'edit', 'remove')
            }},
            'database': {
                'noun': 'database', 'forms': database_forms,
            },
        },
    }


class ContextMenuTests(unittest.TestCase):

    def test_firebird_interfaces_have_distinct_registration_commands(self):
        network = profile('firebird', multiple=True)
        embedded = profile('firebird', route_kind='embedded_file', multiple=True)
        embedded['profile_id'] = 'firebird-embedded'
        actions = connector_context_actions('firebird', [network, embedded])
        ids = [item['command_id'] for item in actions]
        self.assertEqual(len(ids), len(set(ids)))
        action = next(item for item in actions if item['command_id'] ==
                      'connector.firebird.register_database.firebird-embedded')
        self.assertEqual('firebird-embedded', action['arguments']['profile_id'])
        self.assertEqual('register_existing',
                         action['arguments']['registration_intent'])

    def test_firebird_shadow_recovery_is_an_explicit_server_service_task(self):
        for state, can_manage in (('verified', True), ('unverified', True),
                                  ('verified', False)):
            actions = endpoint_context_actions(
                profile('firebird'), state, can_manage=can_manage)
            action = next(item for item in actions if item['command_id'] ==
                          'endpoint.firebird.activate_shadow')
            self.assertEqual(state == 'verified' and can_manage,
                             action['enabled'])
            self.assertTrue(action['requires_confirmation'])
            self.assertFalse(action['macro_callable'])
            self.assertIsNone(action['arguments']['database_target_id'])
            self.assertEqual('activate_shadow',
                             action['arguments']['operation_id'])

    def test_embedded_firebird_menus_omit_services_but_keep_native_sql(self):
        from pgadmin.cdeadmin.providers.relational_admin import (
            _FIREBIRD_SERVICE_OPERATIONS,
        )
        embedded = profile('firebird', route_kind='embedded_file', multiple=True)
        embedded['profile_id'] = 'firebird-embedded'
        server_actions = endpoint_context_actions(embedded, 'verified')
        self.assertNotIn('endpoint.firebird.activate_shadow', {
            item['command_id'] for item in server_actions})
        commands = {item['command_id'] for item in server_actions}
        self.assertIn('endpoint.firebird.monitoring', commands)
        self.assertIn('endpoint.firebird.dashboard_editor', commands)
        self.assertNotIn('endpoint.firebird.monitoring_policy', commands)
        actions = database_target_context_actions(embedded, {
            'target_id': 'owned', 'database': '/owned/example.fdb',
            'display_name': 'owned',
        })
        operations = {item['arguments'].get('operation_id') for item in actions}
        self.assertFalse(operations & _FIREBIRD_SERVICE_OPERATIONS)
        commands = {item['command_id'] for item in actions}
        for name in ('monitoring', 'monitoring_policy', 'dashboard_editor'):
            self.assertIn('database.firebird.' + name, commands)
        self.assertIn('add_files', operations)
        self.assertIn('inspect_limbo', operations)

    def test_group_create_retains_scope_without_fabricating_target(self):
        catalog = {'objects': [{'resource_kind': 'table', 'title': 'Table',
                                'operations': [{
                                    'operation_id': 'create',
                                    'native_supported': True,
                                    'execution_available': True,
                                }]}]}
        actions = resource_group_context_actions(
            profile('firebird'), 'table', catalog,
            database_target_id='db1',
            parent_resource={'resource_id': 'schema1'})
        self.assertEqual('New Table', actions[0]['label'])
        self.assertEqual('common', actions[0]['menu_group'])
        self.assertEqual('db1', actions[0]['arguments']['database_target_id'])
        self.assertEqual('schema1',
                         actions[0]['arguments']['parent_resource_id'])
        self.assertNotIn('resource_id', actions[0]['arguments'])
        self.assertEqual([], resource_group_context_actions(
            profile('firebird'), 'table', catalog, system=True))
        catalog['objects'][0]['operations'][0]['native_supported'] = False
        # Without creation the group still offers Refresh, which reloads the server's cached listing.
        remaining = resource_group_context_actions(
            profile('firebird'), 'table', catalog, database_target_id='db1')
        self.assertEqual(['refresh_listing'], [a['handler'] for a in remaining])
        self.assertEqual({'database_target_id': 'db1'}, remaining[0]['arguments'])

    def test_object_labels_identify_target_and_create_stays_on_group(self):
        catalog = {'objects': [{'resource_kind': 'table', 'title': 'Table',
                               'operations': [{
                                   'operation_id': action,
                                   'execution_available': True,
                               } for action in (
                                   'create', 'inspect', 'alter', 'drop')]}]}
        actions = resource_context_actions(profile('firebird'), {
            'resource_id': 'table:T', 'resource_kind': 'table',
            'display_name': 'T'}, catalog, database_target_id='db1')
        labels = [item['label'] for item in actions]
        self.assertIn('Alter Table T', labels)
        self.assertIn('Drop Table T', labels)
        self.assertFalse(any(item['command_id'].endswith('.create')
                             for item in actions))
        browser = next(item for item in actions
                       if item['command_id'].endswith('.browse'))
        self.assertEqual('object', browser['arguments']['tab'])

    def test_firebird_connector_separates_endpoint_create_and_register(self):
        actions = connector_context_actions(
            'firebird', [profile('firebird', multiple=True)],
            status={'available': False, 'listening_ports': []},
        )
        by_id = {item['command_id']: item for item in actions}
        self.assertIn('connector.firebird.create_database', by_id)
        self.assertIn('connector.firebird.register_database', by_id)
        self.assertTrue(by_id['connector.firebird.create_database']['enabled'])
        self.assertTrue(by_id['connector.firebird.register_database']['enabled'])
        self.assertEqual(
            by_id['connector.firebird.create_database']['arguments'][
                'registration_intent'
            ],
            'create_database',
        )
        self.assertEqual(
            by_id['connector.firebird.register_database']['arguments'][
                'registration_intent'
            ],
            'register_existing',
        )

    def test_unavailable_local_network_endpoint_is_disabled(self):
        actions = connector_context_actions(
            'mysql', [profile('mysql')],
            status={'available': False, 'ports': [3306]},
            localhost_placeholder=True,
        )
        registration = next(item for item in actions if item[
            'handler'
        ] == 'register_endpoint')
        self.assertFalse(registration['enabled'])
        self.assertTrue(registration['disabled_reason'])
        custom_port = next(
            item for item in actions
            if item['command_id'].startswith(
                'connector.mysql.register_custom_endpoint.'
            )
        )
        self.assertTrue(custom_port['enabled'])
        self.assertEqual(custom_port['handler'], 'register_endpoint')

    def test_provider_endpoint_actions_never_contain_postgresql_commands(self):
        actions = endpoint_context_actions(
            profile('firebird', multiple=True), 'verified',
            is_password_saved=True,
        )
        labels = ' '.join(item['label'].lower() for item in actions)
        self.assertNotIn('wal', labels)
        self.assertNotIn('psql', labels)
        self.assertNotIn('reload configuration', labels)
        self.assertTrue(all(
            item['schema'] == CONTEXT_ACTION_SCHEMA for item in actions
        ))
        self.assertFalse(any(
            item['command_id'].startswith('endpoint.firebird.workspace.')
            for item in actions
        ))

    def test_mysql_workload_is_an_authorized_native_diagnostic_workspace(self):
        actions = endpoint_context_actions(profile('mysql', multiple=True), 'verified')
        action = next(row for row in actions if row['command_id'] == 'endpoint.mysql.workload')
        self.assertEqual(action['handler'], 'open_workspace')
        self.assertEqual(action['arguments'], {'tab': 'mysql-workload', 'database_target_id': None})
        self.assertEqual(action['menu_group'], 'diagnostics')
        self.assertTrue(action['enabled'])
        self.assertFalse(any(row['command_id'] == 'endpoint.mysql.workload'
            for row in endpoint_context_actions(profile('mariadb'), 'verified')))

    def test_unverified_endpoint_keeps_verification_available(self):
        actions = endpoint_context_actions(
            profile('mysql', multiple=True), 'unverified'
        )
        verify = next(item for item in actions if item[
            'handler'
        ] == 'verify_endpoint')
        workspace = [item for item in actions if item[
            'handler'
        ] == 'open_workspace']
        self.assertTrue(verify['enabled'])
        self.assertTrue(workspace)
        properties = next(item for item in workspace if item[
            'command_id'
        ] == 'endpoint.mysql.properties')
        remove = next(item for item in workspace if item[
            'command_id'
        ] == 'endpoint.mysql.forget')
        self.assertTrue(properties['enabled'])
        self.assertTrue(remove['enabled'])
        self.assertTrue(all(
            not item['enabled'] for item in workspace
            if item not in (properties, remove)
        ))

    def test_endpoint_remove_uses_exact_provider_form(self):
        actions = endpoint_context_actions(
            profile('sqlite', route_kind='embedded_file'), 'verified'
        )
        remove = next(item for item in actions if item[
            'command_id'
        ] == 'endpoint.sqlite.forget')
        self.assertEqual('open_workspace', remove['handler'])
        self.assertEqual('connections', remove['arguments']['tab'])
        self.assertEqual('remove', remove['arguments']['server_mode'])
        self.assertEqual(
            'cdeadmin.sqlite-native.server.remove.v1',
            remove['arguments']['form_id'],
        )
        self.assertFalse(remove['requires_confirmation'])
        self.assertFalse(any(
            item['command_id'] == 'endpoint.sqlite.routes'
            for item in actions
        ))

    def test_mariadb_endpoint_exposes_exact_server_upgrade_check(self):
        actions = endpoint_context_actions(
            profile('mariadb', multiple=True), 'verified'
        )
        action = next(
            item for item in actions if item['command_id'] ==
            'endpoint.mariadb.check_upgrade_required'
        )
        self.assertTrue(action['enabled'])
        self.assertEqual('maintenance', action['menu_group'])
        self.assertEqual('administration', action['arguments']['tab'])
        self.assertEqual('server', action['arguments']['resource_kind'])
        self.assertEqual(
            'check_upgrade_required', action['arguments']['operation_id']
        )

    def test_resource_operations_come_from_provider_catalog(self):
        catalog = {'objects': [{
            'resource_kind': 'table',
            'editor': {'sections': ['properties', 'data']},
            'operations': [{
                'operation_id': 'inspect', 'title': 'Inspect table',
                'mutation_class': 'read', 'execution_available': True,
                'native_supported': True,
            }, {
                'operation_id': 'alter', 'title': 'Alter table',
                'mutation_class': 'admin', 'execution_available': True,
                'native_supported': True,
            }, {
                'operation_id': 'drop', 'title': 'Drop table',
                'mutation_class': 'destructive',
                'execution_available': False,
                'native_supported': True,
                'blockers': ['provider denied drop'],
                'confirmation_required': True,
            }, {
                'operation_id': 'vacuum', 'title': 'Vacuum table',
                'mutation_class': 'admin',
                'execution_available': False,
                'native_supported': False,
                'blockers': ['provider_operation_unavailable'],
            }],
        }]}
        actions = resource_context_actions(
            profile('mysql'),
            {'resource_id': 'table:app.customer',
             'resource_kind': 'table'},
            catalog,
            database_target_id='database-one',
        )
        by_id = {item['command_id']: item for item in actions}
        inspect = by_id['resource.mysql.table.inspect']
        self.assertEqual('administration', inspect['arguments']['tab'])
        self.assertEqual('inspect', inspect['arguments']['operation_id'])
        self.assertEqual('table', inspect['arguments']['resource_kind'])
        self.assertEqual(
            'table:app.customer', inspect['arguments']['resource_id']
        )
        self.assertEqual(
            'database-one', inspect['arguments']['database_target_id']
        )
        self.assertTrue(by_id['resource.mysql.table.alter']['enabled'])
        self.assertFalse(by_id['resource.mysql.table.drop']['enabled'])
        self.assertEqual(
            by_id['resource.mysql.table.drop']['disabled_reason'],
            'provider denied drop',
        )
        self.assertFalse(by_id['resource.mysql.table.drop'][
            'macro_callable'
        ])
        self.assertNotIn('resource.mysql.table.vacuum', by_id)

    def test_database_resource_opens_provider_query_workspace(self):
        catalog = {'objects': [{
            'resource_kind': 'table',
            'editor': {'sections': ['properties', 'data']},
            'operations': [],
        }]}
        actions = resource_context_actions(
            profile('firebird'),
            {
                'resource_id': 'table:WORK_ORDERS',
                'resource_kind': 'table',
            },
            catalog,
            database_target_id='firebird-database-one',
        )
        query = next(item for item in actions if item['command_id'] ==
                     'resource.firebird.table.query')
        self.assertEqual('Open Firebird SQL editor...', query['label'])
        self.assertEqual('open_workspace', query['handler'])
        self.assertEqual('studio', query['arguments']['tab'])
        self.assertEqual(
            'firebird-database-one',
            query['arguments']['database_target_id'],
        )
        self.assertEqual(
            'table:WORK_ORDERS', query['arguments']['resource_id']
        )

    def test_server_scoped_resource_does_not_invent_query_workspace(self):
        catalog = {'objects': [{
            'resource_kind': 'metric',
            'editor': {'sections': ['properties', 'statistics']},
            'operations': [],
        }]}
        actions = resource_context_actions(
            profile('firebird'),
            {'resource_id': 'metric:connections',
             'resource_kind': 'metric'},
            catalog,
        )
        self.assertFalse(any(
            item['command_id'].endswith('.query') for item in actions
        ))

    def test_database_metric_can_open_query_without_object_editor(self):
        actions = resource_context_actions(
            profile('firebird'),
            {
                'resource_id': 'metric:monitoring:MON$DATABASE',
                'resource_kind': 'metric',
            },
            {'objects': []},
            database_target_id='database-one',
        )
        self.assertEqual(1, len(actions))
        self.assertEqual(
            'resource.firebird.metric.query', actions[0]['command_id']
        )
        self.assertEqual('studio', actions[0]['arguments']['tab'])

    def test_resource_menu_does_not_manufacture_common_actions(self):
        catalog = {'objects': [{
            'resource_kind': 'index',
            'editor': {'sections': ['properties']},
            'operations': [{
                'operation_id': 'create', 'title': 'Create index',
                'mutation_class': 'admin', 'execution_available': False,
                'native_supported': False, 'target_required': False,
            }],
        }]}
        actions = resource_context_actions(
            profile('xtdb'),
            {'resource_id': 'index:example', 'resource_kind': 'index'},
            catalog,
        )
        self.assertEqual([], actions)

    def test_mysql_database_has_one_verified_connect_and_explicit_server_disconnect(self):
        actions = database_target_context_actions(profile('mysql', multiple=True), {
            'target_id': 'mysql-one', 'display_name': 'demo', 'database': 'demo',
        })
        ids = [item['command_id'] for item in actions]
        self.assertEqual(len(ids), len(set(ids)))
        connect = next(item for item in actions if item['command_id'] == 'database.mysql.connect')
        self.assertEqual(connect['handler'], 'verify_endpoint')
        self.assertEqual(connect['arguments']['database_target_id'], 'mysql-one')
        disconnect = next(item for item in actions if item['command_id'] == 'database.mysql.disconnect')
        self.assertEqual(disconnect['handler'], 'disconnect_endpoint')
        self.assertIn('all databases', disconnect['label'])

    def test_database_target_actions_open_exact_provider_forms(self):
        actions = database_target_context_actions(
            profile('firebird'), {
                'target_id': 'database-one', 'display_name': 'Example',
            }
        )
        by_id = {item['command_id']: item for item in actions}
        properties = by_id['database.firebird.properties']
        self.assertEqual('properties', properties['arguments']['tab'])
        self.assertEqual('open_workspace', properties['handler'])
        edit = by_id['database.firebird.edit']
        self.assertIn('database.firebird.drop', by_id)
        self.assertNotIn('database.firebird.remove', by_id)
        recreate = by_id['database.firebird.recreate_empty']
        self.assertEqual('recreate_empty', recreate['arguments']['database_mode'])
        self.assertEqual('database-one', recreate['arguments']['resource_id'])
        self.assertEqual('edit', edit['arguments']['database_mode'])
        self.assertEqual(
            'cdeadmin.firebird-native.database.edit.v1',
            edit['arguments']['form_id'],
        )
        self.assertEqual('open_workspace', edit['handler'])
        self.assertNotIn('database.firebird.administration', by_id)
        self.assertNotIn('database.firebird.operations', by_id)
        self.assertNotIn('database.firebird.movement', by_id)
        # Users are server-wide in Firebird, so their manager opens from the
        # endpoint (endpoint.firebird.security.user); the database menu only
        # offers the database-scoped role and grant managers, which open the
        # shared security.manager surface.
        self.assertNotIn('database.firebird.security.user', by_id)
        for resource_kind in ('role', 'privilege'):
            security = by_id[
                f'database.firebird.security.{resource_kind}'
            ]
            self.assertEqual('open_tool', security['handler'])
            self.assertEqual(
                'security.manager', security['arguments']['surface']
            )
            self.assertEqual('database', security['arguments']['scope'])
            self.assertEqual('role', security['arguments']['initial_kind'])
            self.assertNotIn('resource_id', security['arguments'])
            self.assertEqual('database-one', security['arguments']['database_target_id'])
        self.assertNotIn('database.firebird.resources', by_id)
        self.assertNotIn('database.firebird.data', by_id)
        self.assertEqual('export', by_id[
            'database.firebird.export']['arguments']['tab'])
        server_actions = {item['command_id']: item for item in
                          endpoint_context_actions(profile('firebird'),
                                                   'verified')}
        for restore in ('restore_logical', 'restore_physical'):
            self.assertNotIn(f'database.firebird.{restore}', by_id)
            action = server_actions[f'endpoint.firebird.{restore}']
            self.assertIsNone(action['arguments']['database_target_id'])
            self.assertEqual(restore, action['arguments']['operation_id'])
            self.assertTrue(action['requires_confirmation'])
        expected_services = {
            'backup_logical', 'backup_physical', 'database_statistics',
            'validate_database', 'repair_database', 'sweep_database',
            'shutdown_database', 'bring_online',
            'set_page_cache_size', 'set_sweep_interval',
            'set_space_reservation', 'set_write_mode', 'set_access_mode',
            'set_sql_dialect', 'activate_shadow', 'remove_linger',
            'fixup_database', 'set_replica_mode', 'upgrade_database',
            'add_files', 'add_difference_file', 'drop_difference_file',
            'begin_backup', 'end_backup',
        }
        self.assertTrue(all(
            f'database.firebird.{operation}' in by_id
            for operation in expected_services
        ))
        for operation in expected_services:
            action = by_id[f'database.firebird.{operation}']
            self.assertEqual('administration', action['arguments']['tab'])
            self.assertEqual('database', action['arguments']['resource_kind'])
            self.assertEqual(operation, action['arguments']['operation_id'])

    def test_mariadb_database_actions_expose_native_maintenance_forms(self):
        actions = database_target_context_actions(
            profile('mariadb'), {
                'target_id': 'mariadb-one',
                'display_name': 'inventory',
            }
        )
        by_id = {item['command_id']: item for item in actions}
        stages = by_id['database.mariadb.backup_stages']
        self.assertEqual('backup', stages['menu_group'])
        self.assertEqual('operations', stages['arguments']['tab'])
        self.assertEqual('mariadb-one', stages['arguments']['database_target_id'])
        self.assertEqual('open_workspace', stages['handler'])
        self.assertFalse(stages['requires_confirmation'])
        expected = {
            'analyze_tables', 'check_objects', 'optimize_tables',
            'repair_objects', 'checksum_tables', 'backup_logical',
            'restore_logical',
        }
        self.assertTrue(all(
            f'database.mariadb.{operation}' in by_id
            for operation in expected
        ))
        for operation in expected:
            action = by_id[f'database.mariadb.{operation}']
            self.assertEqual('administration', action['arguments']['tab'])
            self.assertEqual('database', action['arguments']['resource_kind'])
            self.assertEqual(operation, action['arguments']['operation_id'])
            if operation == 'restore_logical':
                self.assertEqual('destructive', action['mutation_class'])
                self.assertTrue(action['requires_confirmation'])
                self.assertFalse(action['macro_callable'])
            else:
                self.assertTrue(action['macro_callable'])

    def test_sqlite_database_actions_name_native_file_operations(self):
        sqlite = profile('sqlite', route_kind='embedded_file', multiple=True)
        sqlite['form_contract']['database']['noun'] = 'database file'
        actions = database_target_context_actions(sqlite, {
            'target_id': 'sqlite-one', 'display_name': 'example.sqlite',
        })
        by_id = {item['command_id']: item for item in actions}
        self.assertEqual(
            'Configure SQLite database file...',
            by_id['database.sqlite.alter']['label'],
        )
        self.assertEqual(
            'Delete SQLite database file...',
            by_id['database.sqlite.drop']['label'],
        )
        self.assertEqual(
            'destructive',
            by_id['database.sqlite.drop']['mutation_class'],
        )
        self.assertNotIn('database.sqlite.remove', by_id)
        # Database tasks are served from ui_descriptors/sqlite/operations.json
        # through the OperationDialog; the legacy menu list is gone.
        declared = declared_database_operations('sqlite')
        self.assertTrue({'backup', 'restore', 'integrity_check', 'vacuum', 'wal_checkpoint'} <= set(declared))
        for operation, category in declared.items():
            self.assertNotIn(f'database.sqlite.{operation}', byid := by_id)
            self.assertIn(category, {'backup_restore', 'diagnostics', 'maintenance', 'security'})

    def test_duckdb_database_actions_expose_native_file_operations(self):
        duckdb = profile('duckdb', route_kind='embedded_file', multiple=True)
        server_actions = {item['command_id']: item for item in
            endpoint_context_actions(duckdb, 'verified')}
        server_catalog = server_actions['endpoint.duckdb.catalog_ddn']
        self.assertEqual({'tab': 'export', 'server_catalog': True},
                         server_catalog['arguments'])
        self.assertTrue(server_catalog['enabled'])
        actions = database_target_context_actions(duckdb, {
            'target_id': 'duckdb-one', 'display_name': 'example.duckdb',
        })
        by_id = {item['command_id']: item for item in actions}
        catalog = by_id['database.duckdb.catalog_ddn']
        self.assertIn('database.duckdb.drop', by_id)
        self.assertNotIn('database.duckdb.remove', by_id)
        self.assertEqual('export', catalog['arguments']['tab'])
        self.assertEqual('duckdb-one', catalog['arguments']['database_target_id'])
        declared = declared_database_operations('duckdb')
        self.assertTrue({'checkpoint', 'force_checkpoint', 'vacuum', 'analyze', 'export_database', 'import_database'} <= set(declared))
        for operation in declared:
            self.assertNotIn(f'database.duckdb.{operation}', by_id)


def test_postgresql_engine_dashboard_is_native_and_read_only():
    actions = connector_context_actions('postgresql', [])
    action = next(item for item in actions if item['handler'] == 'open_postgresql_fleet')
    assert action['mutation_class'] == 'read'
    assert not any(item['handler'] == 'open_postgresql_fleet'
                   for item in connector_context_actions('mysql', []))


if __name__ == '__main__':
    unittest.main()
