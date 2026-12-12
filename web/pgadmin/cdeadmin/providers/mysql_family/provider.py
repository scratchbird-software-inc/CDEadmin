"""Shared MySQL wire, distinct MySQL and MariaDB semantic profiles."""

import copy
import datetime
import hashlib
import json
import os
import re
from contextlib import contextmanager, nullcontext
from pathlib import Path
from importlib import resources as package_resources

from ..catalog_presentation import annotate_relation_ownership
from ..native_editor import NativeEditorProvider

from pgadmin.cdeadmin.sdk import (
    ActualEnginePilotProvider,
    PilotProfile,
    RelationalClientConfig,
    RelationalDBAPIClient,
    RelationalClientError,
    RelationalCredentialError,
    ProviderToolError,
    ProviderToolGrant,
    ProviderToolRunner,
)
from ..relational_admin import (
    RelationalAdministration,
    RelationalAdminDialect,
)
from ..distributed_sql import mysql_route
from ..form_contracts import provider_form_contract
from .mariadb_connections import Connector as _MariaDBConnectorFacade
from .administration import MySQLAdministration, HANDLERS
from .mariadb_administration import MariaDBAdministration
from . import surface_row_read, surface_xa
from .. import browse_builders
from ...sdk import sql_dialects


MYSQL_PROFILE = PilotProfile(
    'org.cdeadmin.mysql', 'mysql-native', 'mysql', 'MySQL', '9.7.0',
    'mysql_wire', 'relational', 'mysql-sql', 'MySQL SQL',
    'mysql-session-autocommit', 'tabular',
    ('server', 'database', 'table', 'column', 'view', 'materialized-view',
     'index', 'constraint', 'trigger', 'event', 'procedure', 'function',
     'partition', 'tablespace', 'logfile-group', 'ndb-node', 'x-collection',
     'user', 'role', 'privilege', 'plugin', 'component', 'library', 'loadable-function',
     'replication-channel', 'group-replication', 'group-replication-member', 'resource-group', 'system-variable', 'session', 'metric',
     'character-set', 'collation', 'storage-engine', 'spatial-reference-system', 'server-link',
     'server-status'),
    ('mysql-shell', 'backup', 'replication', 'account-administration'),
    semantic_sql_dialect={
        'contract_complete': True,
        'language_profile': 'mysql-sql', 'quote_open': '`',
        'quote_close': '`', 'supports_rollup': True,
        'rollup_style': 'with_rollup', 'rollup_allows_order_by': False,
        'limit_style': 'limit',
        'true_literal': 'TRUE', 'false_literal': 'FALSE',
        'time_operations': (
            'as_of', 'range', 'period_to_date', 'period_comparison',
        ),
        'window_operations': (
            'running_sum', 'moving_sum', 'moving_average', 'lag', 'delta',
            'percent_change', 'rank', 'dense_rank',
        ),
    },
    dialect_contract_id='mysql.dialect.9.7.0.v1',
    dialect_evidence=(
        'mysql-9.7.0-source-and-runtime-inventory',
        'mysql-9.7.0-task-live-execution',
    ),
    dialect_contract_file='mysql_dialect_9_7_0.json',
    metrics_contract_file='mysql_metrics_9_7_0.json',
    parameter_shape='object-or-array',
    parameter_hint=(
        'Use a JSON object for %(name)s placeholders or an ordered array '
        'for %s placeholders. Exact numeric values use '
        '{"encoding":"integer","data":"9007199254740993"} or '
        '{"encoding":"decimal","data":"1.2300"}; binary values use '
        '{"encoding":"base64","data":"/wA="}.'
        ' Native temporal envelopes use encoding date (YYYY-MM-DD), '
        'datetime (YYYY-MM-DD HH:MM:SS.ffffff), or time (signed HHH:MM:SS.ffffff).'
    ),
    query_plan_templates=(
        ('MySQL JSON query plan', 'EXPLAIN FORMAT=JSON {source}'),
        ('MySQL TREE query plan', 'EXPLAIN FORMAT=TREE {source}'),
        ('MySQL execution plan (executes query)', 'EXPLAIN ANALYZE FORMAT=TREE {source}'),
        ('MySQL JSON execution plan (executes query)', 'EXPLAIN ANALYZE FORMAT=JSON {source}'),
    ),
    support_policy=True,
)
MARIADB_PROFILE = PilotProfile(
    'org.cdeadmin.mariadb', 'mariadb-native', 'mariadb', 'MariaDB', '12.2.2',
    'mysql_wire', 'relational', 'mariadb-sql', 'MariaDB SQL',
    'mariadb-session-transaction', 'tabular',
    ('server', 'database', 'table', 'column', 'view', 'index', 'constraint',
     'sequence', 'trigger', 'event', 'procedure', 'function', 'package',
     'partition', 'tablespace', 'user', 'role', 'privilege',
     'plugin', 'available-plugin', 'replication-channel', 'server-link', 'loadable-function', 'metric', 'session',
     'system-variable', 'lock', 'lock-wait', 'table-storage', 'binary-log',
     'binary-log-event', 'binary-log-status', 'log-configuration',
     'general-log-entry', 'slow-query', 'tls-configuration', 'server-status',
     'character-set', 'collation', 'storage-engine'),
    ('mariadb-client', 'mariadb-dump', 'mariadb-upgrade', 'replication',
     'user-administration'),
    semantic_sql_dialect={
        'contract_complete': True,
        'language_profile': 'mariadb-sql', 'quote_open': '`',
        'quote_close': '`', 'supports_rollup': True,
        'rollup_style': 'with_rollup', 'rollup_allows_order_by': False,
        'limit_style': 'limit',
        'true_literal': 'TRUE', 'false_literal': 'FALSE',
        'time_operations': (
            'as_of', 'range', 'period_to_date', 'period_comparison',
        ),
        'window_operations': (
            'running_sum', 'moving_sum', 'moving_average', 'lag', 'delta',
            'percent_change', 'rank', 'dense_rank',
        ),
    },
    dialect_contract_id='mariadb.dialect.12.2.2.v1',
    dialect_evidence=(
        'mariadb-12.2.2-source-and-runtime-inventory',
        'mariadb-12.2.2-task-live-execution',
    ),
    dialect_contract_file='mariadb_dialect_12_2_2.json',
    metrics_contract_file='mariadb_metrics_12_2_2.json',
    parameter_shape='object-or-array',
    parameter_hint=(
        'Use an ordered JSON array for ? or %s parameters, or a JSON object '
        'for %(name)s parameters. Exact numbers use integer/decimal encoding '
        'envelopes; binary parameters use base64 encoding and data.'
    ),
    starter_source=(
        'SELECT id, value, event_date\n'
        'FROM qualification\n'
        'ORDER BY id\n'
        'LIMIT 100'
    ),
    source_presets=(
        ('Server identity',
         'SELECT VERSION() AS version, @@hostname AS hostname, '
         'CURRENT_USER() AS current_user'),
        ('Current database',
         'SELECT DATABASE() AS current_database, '
         '@@transaction_isolation AS transaction_isolation'),
        ('Qualification rows',
         'SELECT id, value, event_date FROM qualification '
         'ORDER BY id LIMIT 100'),
    ),
    query_plan_templates=(
        ('MariaDB JSON query plan', 'EXPLAIN FORMAT=JSON {source}'),
        ('MariaDB JSON execution analysis',
         'ANALYZE FORMAT=JSON {source}'),
    ),
    support_policy=True,
)


def _administration(profile):
    common = {
        'server': frozenset({'inspect'}),
        'partition': frozenset({'inspect'}),
        'tablespace': frozenset({'inspect'}),
        'replication-channel': frozenset({'inspect'}),
        'resource-group': frozenset({'inspect'}),
        'server-link': frozenset({'inspect'}),
        'database': frozenset({
            'inspect', 'create', 'alter', 'drop',
        }),
        'table': frozenset({
            'inspect', 'create', 'alter', 'rename', 'drop',
            'insert', 'update', 'delete',
        }),
        'view': frozenset({'inspect', 'create', 'drop'}),
        'materialized-view': frozenset({
            'inspect', 'create', 'alter', 'drop',
        }),
        'column': frozenset({'inspect', 'create', 'rename', 'drop'}),
        'constraint': frozenset({'inspect', 'create', 'drop'}),
        'index': frozenset({'inspect', 'create', 'drop'}),
        'trigger': frozenset({'inspect', 'create', 'drop'}),
        'procedure': frozenset({'inspect', 'create', 'drop'}),
        'function': frozenset({'inspect', 'create', 'drop'}),
        'event': frozenset({'inspect', 'create', 'alter', 'drop'}),
        'sequence': frozenset({
            'inspect', 'create', 'alter', 'rename', 'drop',
        }),
        'role': frozenset({
            'inspect', 'create', 'drop',
        }),
        'user': frozenset({
            'inspect', 'create', 'alter', 'rename', 'drop',
        }),
        'privilege': frozenset({'inspect', 'grant', 'revoke'}),
        'plugin': frozenset({'inspect', 'create', 'drop'}),
        'metric': frozenset({'inspect'}),
        'server-status': frozenset({'inspect'}),
    }
    if profile is MYSQL_PROFILE:
        common['server'] |= frozenset({'refresh_session_metadata'})
        common['table'] |= frozenset({'drop_temporary'})
        from .column_masking import OPERATIONS as column_masking_operations
        common['column'] = common['column'] | column_masking_operations
        from .mysql_key_cache import OPERATIONS as key_cache_operations
        common['table'] = common['table'] | key_cache_operations
        from .mysql_server_control import OPERATIONS as server_control_operations
        common['server'] = common['server'] | frozenset(server_control_operations)
        from .mysql_xa import OPERATIONS as xa_operations
        common['server'] = common['server'] | frozenset(xa_operations)
        common['prepared-transaction'] = frozenset({'inspect'})
        from .mysql_instance import OPERATIONS as instance_operations
        from .mysql_user_keys import OPERATIONS as user_key_operations
        common['server'] = common['server'] | user_key_operations
        common['server'] = common['server'] | frozenset(instance_operations)
        from .mysql_page_tracking import OPERATIONS as page_tracking_operations
        common['server'] = common['server'] | frozenset(page_tracking_operations)
        from .mysql_engine_diagnostics import OPERATIONS as engine_diagnostic_operations
        common['server'] = common['server'] | frozenset(engine_diagnostic_operations)
        from .mysql_utilities import OPERATIONS as mysql_utility_operations
        common['server'] = common['server'] | frozenset(mysql_utility_operations)
        from .mysql_rewriter import OPERATIONS as rewriter_operations
        common['server'] = common['server'] | frozenset(rewriter_operations)
        from .mysql_key_cache_lifecycle import OPERATIONS as cache_lifecycle_operations
        common['server'] = common['server'] | frozenset(cache_lifecycle_operations)
        common['spatial-reference-system'] = frozenset({'inspect', 'create', 'alter', 'drop'})
        common['server-link'] = frozenset({'inspect', 'create', 'alter', 'drop'})
        for kind in ('character-set', 'collation', 'storage-engine'):
            common[kind] = frozenset({'inspect'})
        from ..mysql_events import OPERATIONS as event_operations
        common['event']=event_operations | frozenset({'inspect'})
        from ..mysql_program_objects import OPERATIONS as program_operations
        for kind,operations in program_operations.items():common[kind]=operations | frozenset({'inspect'})
        from ..mysql_group_replication import OPERATIONS as group_operations
        common['group-replication']=group_operations | frozenset({'inspect'})
        common['group-replication-member']=frozenset({'inspect'})
        common['component'] = frozenset({'inspect','create','drop'})
        common['constraint'] = common['constraint'] | frozenset({'enforcement'})
        common['view'] = common['view'] | frozenset({'alter'})
        from ..mysql_object_changes import OPERATIONS as object_changes
        for kind, operations in object_changes.items():
            common[kind] = common[kind] | operations
        from ..mysql_replication import OPERATIONS as replication_operations
        from .mysql_failover import OPERATIONS as failover_operations
        common['server'] |= {'reset_failover_sources'}
        common['replication-channel'] |= replication_operations | (failover_operations.keys()-{'reset_failover_sources'})
        from ..mysql_partitions import OPERATIONS as partition_operations
        for kind, operations in partition_operations.items():
            common[kind] = common[kind] | operations
        common['tablespace'] = frozenset({'inspect', 'create', 'alter', 'rename', 'drop'})
        common['system-variable'] = frozenset({'inspect', 'set_global', 'set_persist', 'set_persist_only', 'reset_persist'})
        common['session'] = frozenset({'inspect', 'terminate_query', 'terminate_connection'})
        from .mysql_flush import SERVER_OPERATIONS as flush_server_ops, TABLE_OPERATIONS as flush_table_ops
        from .mysql_live_plans import OPERATIONS as live_plan_ops, SESSION_OPERATIONS as live_plan_session_ops
        from .mysql_xcollections import OPERATIONS as xcollection_ops
        from .mysql_ndb import (
            SERVER_OPERATIONS as ndb_server_ops,
            LOGFILE_GROUP_OPERATIONS as ndb_lg_ops,
            NODE_OPERATIONS as ndb_node_ops,
        )
        common['server'] |= frozenset(flush_server_ops) | frozenset(live_plan_ops) | frozenset(ndb_server_ops)
        common['table'] |= frozenset(flush_table_ops)
        common['session'] |= frozenset(live_plan_session_ops)
        common['x-collection'] = frozenset({'inspect', *xcollection_ops})
        common['logfile-group'] = frozenset({'inspect', *ndb_lg_ops})
        common['ndb-node'] = frozenset({'inspect', *ndb_node_ops})
        common['resource-group'] = frozenset({'inspect', 'create', 'alter', 'assign', 'drop'})
        common['role'] = common['role'] | frozenset({'grant', 'revoke', 'set_default'})
        common.pop('sequence')
        common['database'] = common['database'] | frozenset({
            'analyze_tables', 'check_tables', 'optimize_tables',
            'repair_tables', 'checksum_tables', 'backup_logical',
            'restore_logical', 'verify_logical',
        })
    else:
        common.pop('materialized-view')
        for kind in ('character-set', 'collation', 'storage-engine', 'available-plugin'):
            common[kind] = frozenset({'inspect'})
        common['server'] = frozenset({'inspect', 'check_upgrade_required'})
        common['table'] |= frozenset({'drop_temporary'})
        common['index'] |= frozenset({'alter', 'rename', 'visibility'})
        for obj_kind in ('view', 'procedure', 'function', 'trigger'):
            common[obj_kind] |= frozenset({'alter', 'create_or_replace'})
        for resource_kind in (
                'session', 'system-variable', 'lock', 'lock-wait',
                'table-storage', 'binary-log', 'binary-log-status',
                'binary-log-event', 'log-configuration',
                'general-log-entry', 'slow-query', 'tls-configuration', 'server-status'):
            common[resource_kind] = frozenset({'inspect'})
        common['system-variable'] = frozenset({'inspect', 'set_global'})
        common['session'] = frozenset({
            'inspect', 'terminate_query', 'terminate_connection',
        })
        common['binary-log'] = frozenset({'inspect', 'purge_before'})
        common['binary-log-status'] = frozenset({'inspect', 'rotate'})
        common['role'] = frozenset({
            'inspect', 'create', 'grant', 'revoke', 'set_default', 'drop',
        })
        common['replication-channel'] = frozenset({
            'inspect', 'create', 'alter', 'start', 'stop', 'reset',
        })
        common['database'] = common['database'] | frozenset({
            'analyze_tables', 'check_objects', 'optimize_tables',
            'repair_objects', 'checksum_tables', 'backup_logical',
            'restore_logical',
        })
        from ..mariadb_server_objects import OPERATIONS as server_operations
        for kind, operations in server_operations.items():
            common[kind] = frozenset({'inspect'}) | operations
        from ..mariadb_packages import OPERATIONS as package_operations
        common['package'] = frozenset({'inspect', 'create', 'alter', 'drop'}) | package_operations
        from ..mariadb_partitions import OPERATIONS as partition_operations
        for kind, operations in partition_operations.items():
            common[kind] = common[kind] | operations
    if profile is MARIADB_PROFILE:
        from .mariadb_administration import OPERATIONS as maria_diagnostics, TABLE_OPERATIONS as maria_table_ops
        common['server'] |= frozenset(maria_diagnostics)
        common['table'] |= frozenset(maria_table_ops)
    adapter = (MySQLAdministration if profile is MYSQL_PROFILE else
               MariaDBAdministration if profile is MARIADB_PROFILE else RelationalAdministration)
    return adapter(RelationalAdminDialect(
        engine_id=profile.engine_id,
        quote_open='`',
        quote_close='`',
        parameter='%s',
        error_code_attribute='errno',
        supported=common,
        supports_cascade=profile is not MARIADB_PROFILE,
        not_applicable_concepts=frozenset({
            'domains', 'types',
            *(
                {'sequences'} if profile is MYSQL_PROFILE
                else {'materialized_views'}
            ),
        }),
        concept_resource_kinds={'schemas': ('database',)},
        # MySQL routines compile in mysql_routines; with binary logging on,
        # MariaDB refuses a function that declares none of DETERMINISTIC,
        # NO SQL or READS SQL DATA (error 1418).
        routine_characteristics={
            'deterministic': ('Determinism', '', ('NOT DETERMINISTIC', 'DETERMINISTIC')),
            'data_access': ('SQL data access', '', ('CONTAINS SQL', 'NO SQL', 'READS SQL DATA', 'MODIFIES SQL DATA')),
            'sql_security': ('SQL security', 'SQL SECURITY ', ('DEFINER', 'INVOKER')),
        } if profile is MARIADB_PROFILE else {},
        database_forms=provider_form_contract({
            'profile_id': profile.profile_id,
            'engine_id': profile.engine_id,
            'display_name': profile.engine_name,
            'route_kind': 'network',
            'connection_fields': [],
            'secret_fields': [],
        })['database']['forms'],
    ))


MYSQL_ADMINISTRATION = _administration(MYSQL_PROFILE)
MARIADB_ADMINISTRATION = _administration(MARIADB_PROFILE)


def _metric_records(profile):
    """Load only the metrics admitted by the exact provider contract."""
    artifact = package_resources.files(__package__).joinpath(
        profile.metrics_contract_file
    )
    document = json.loads(artifact.read_text(encoding='utf-8'))
    observations = {
        item['observation_id']: item
        for item in document['native_observations']
    }
    return [{
        **observations[item['observation_id']], **item,
    } for item in document['metrics']]


class MariaDBDBAPIClient(RelationalDBAPIClient):
    """Native MariaDB sessions with private pools and ordered result streams."""

    transaction_actions = ('commit', 'rollback', 'autocommit_on',
                           'autocommit_off', 'start_xa', 'prepare')

    def admin_operation_field_contract(self, request):
        from .mariadb_administration import field_contract
        return field_contract(request)

    def plan_admin_operation(self, request):
        from .mariadb_administration import MODULES
        plan_req = (
            {k: v for k, v in request.items() if k != '_provider_session_handle'}
            if isinstance(request, dict) and '_provider_session_handle' in request
            else request
        )
        planned = super().plan_admin_operation(plan_req)
        compiled = planned.get('provider_payload', {}).get('compiled', {})
        if compiled.get('destructive_identity_required'):
            if request.get('session_id') is not None:
                raise RelationalClientError('Reviewed MariaDB table DROP owns a dedicated administrative connection')
            from . import destructive_identity
            return destructive_identity.bind_review(self, planned, 'mariadb')
        if 'mariadb_flush' in compiled and compiled['mariadb_flush'].get('retained_session_required'):
            if not request.get('session_id'):
                raise RelationalClientError('Select a retained session before reviewing MariaDB table FLUSH lock/unlock')
            compiled['mariadb_flush']['mariadb_session_id'] = request['session_id']
            from . import mariadb_flush
            return mariadb_flush.bind_review(self, planned)
        if 'mariadb_temporary_table' in compiled and compiled['mariadb_temporary_table'].get('retained_session_required'):
            if not request.get('session_id'):
                raise RelationalClientError('Select a retained MariaDB session before reviewing temporary table DDL')
            compiled['mariadb_temporary_table']['mariadb_session_id'] = request['session_id']
            from . import mariadb_temporary_tables
            return mariadb_temporary_tables.bind_review(self, planned)
        for module in MODULES:
            if module.KEY in compiled:
                if request.get('session_id') is not None:
                    raise RelationalClientError('This native MariaDB operation owns an independent administrative connection')
                return module.bind_review(self, planned)
        return planned

    def list_resources(self, request):
        handle = request.get('_provider_session_handle')
        if handle is None or self._uses_server_scope(request):
            return super().list_resources(request)
        peer_ddl = {}
        try:
            cur = handle.cursor()
            try:
                cur.execute(
                    "SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys')"
                )
                rel_rows = cur.fetchall()
            finally:
                cur.close()
            temps = {(str(s), str(n)) for s, n, t in rel_rows if str(t).upper() == 'TEMPORARY'}
            bases = {(str(s), str(n)) for s, n, t in rel_rows if str(t).upper() == 'BASE TABLE'}
            shadowed = temps & bases
            if temps:
                self._temporary_session_handles.add(id(handle))
            if shadowed and isinstance(request.get('route'), dict):
                from .mysql_engine_diagnostics import observer_route, release
                peer = self._connect({'route': observer_route(request)})
                pcur = None
                try:
                    peer.autocommit = True
                    pcur = peer.cursor()
                    for s_name, t_name in sorted(shadowed):
                        esc_s = s_name.replace('`', '``')
                        esc_t = t_name.replace('`', '``')
                        try:
                            pcur.execute(f'SHOW CREATE TABLE `{esc_s}`.`{esc_t}`')
                            prow = pcur.fetchone()
                            if prow and len(prow) >= 2 and isinstance(prow[1], str):
                                peer_ddl[(s_name, t_name)] = prow[1]
                        except Exception:
                            pass
                finally:
                    release(self, peer, pcur)
        except Exception:
            pass
        enriched_request = {**request, '_committed_peer_ddl': peer_ddl} if peer_ddl else request
        return super().list_resources(enriched_request)

    def __init__(self, config, pool_namespace, module=None, tool_runner=None):
        super().__init__(config, module)
        self._mariadb_connector = _MariaDBConnectorFacade(
            self.module, pool_namespace
        )
        self._connector = self._mariadb_connector
        self._uncertain_sessions = set()
        self._surface_xa = {}
        from .mariadb_execution import Executions
        self._executions = Executions(self)
        self._session_requests = {}
        self._completion_identities = {}
        self._source_revisions = {}
        self._editor_context_snapshots = {}
        self._backup_stage_reviews = {}
        self._backup_stage_handles = set()
        self._temporary_session_handles = set()
        self._tool_runner = tool_runner or ProviderToolRunner({
            'mariadb-binlog': os.environ.get('CDEADMIN_MARIADB_BINLOG_BINARY', 'mariadb-binlog'),
            'mariadb-backup': os.environ.get(
                'CDEADMIN_MARIADB_BACKUP_BINARY', 'mariadb-backup'
            ),
            'mariadb-dump': os.environ.get(
                'CDEADMIN_MARIADB_DUMP_BINARY', 'mariadb-dump'
            ),
            'mariadb-client': os.environ.get(
                'CDEADMIN_MARIADB_CLIENT_BINARY', 'mariadb'
            ),
            'mariadb-upgrade': os.environ.get(
                'CDEADMIN_MARIADB_UPGRADE_BINARY', 'mariadb-upgrade'
            ),
            'aria_chk': os.environ.get('CDEADMIN_MARIADB_ARIA_CHK_BINARY', 'aria_chk'),
            'aria_pack': os.environ.get('CDEADMIN_MARIADB_ARIA_PACK_BINARY', 'aria_pack'),
            'myisamchk': os.environ.get('CDEADMIN_MARIADB_MYISAMCHK_BINARY', 'myisamchk'),
            'myisampack': os.environ.get('CDEADMIN_MARIADB_MYISAMPACK_BINARY', 'myisampack'),
            'innochecksum': os.environ.get('CDEADMIN_MARIADB_INNOCHECKSUM_BINARY', 'innochecksum'),
            'mariadb-slap': os.environ.get('CDEADMIN_MARIADB_SLAP_BINARY', 'mariadb-slap'),
        })

    def open_session(self, request):
        with self._executions.lock:
            if self._executions.closing:
                raise RelationalClientError('MariaDB client is closing')
            connection = super().open_session(request)
            try:
                self._executions.sessions.register(connection)
                from .mariadb_completion import admit
                admit(self, connection)
            except BaseException:
                self._executions.sessions.forget(connection)
                self._discard_failed_session(connection)
                raise
            self._session_requests[id(connection)] = copy.deepcopy(dict(request))
            self._source_revisions[id(connection)] = 0
            self._editor_context_snapshots.pop(id(connection), None)
            return connection

    def _invalidate_editor_context(self, handle):
        self._source_revisions[id(handle)] = self._source_revisions.get(id(handle), 0) + 1
        self._editor_context_snapshots.pop(id(handle), None)

    def execute(self, handle, request):
        session_request = self._session_requests.get(id(handle))
        if session_request is None:
            raise RelationalClientError('MariaDB session route is unavailable')
        if 'TEMPORARY' in str(request.get('source') or '').upper():
            self._temporary_session_handles.add(id(handle))
        self._invalidate_editor_context(handle)
        return self._executions.execute(handle, request, session_request)

    def describe_result(self, token):
        return self._executions.describe(token)

    def cancel(self, token):
        return self._executions.cancel(token)

    def _discard_failed_session(self, connection):
        from .mariadb_connections import discard
        self._backup_stage_handles.discard(id(connection))
        self._temporary_session_handles.discard(id(connection))
        self._completion_identities.pop(id(connection), None)
        self._source_revisions.pop(id(connection), None)
        self._editor_context_snapshots.pop(id(connection), None)
        self._forget_connection(connection)
        discard(connection)

    def _require_usable_session(self, handle):
        if id(handle) in self._uncertain_sessions:
            raise RelationalClientError(
                'MariaDB session outcome is unknown; close it before '
                'opening a separate session. Do not replay the operation.')

    def describe_transaction(self, handle):
        with self._executions.lock:
            if self._executions.active(handle):
                return {'state': 'executing', 'connection_usable': False,
                        'driver_observation_only': True,
                        'finality_interpreted_by_common_code': False}
            return self._describe_idle_transaction(handle)

    def _describe_idle_transaction(self, handle):
        from .session_state import transaction_observation
        return surface_xa.describe(self, handle, transaction_observation(
            handle, 'MariaDB', self._executions.sessions, self._uncertain_sessions,
        ))

    def control_transaction(self, handle, action):
        with self._executions.lock:
            self._executions.require_idle(handle)
            self._invalidate_editor_context(handle)
            return self._control_idle_transaction(handle, action)

    def _control_idle_transaction(self, handle, action):
        self._require_usable_session(handle)
        if surface_xa.control(self, handle, action, 'MariaDB'):
            return self._describe_idle_transaction(handle)
        if action not in self.transaction_actions:
            return super().control_transaction(handle, action)
        if action in {'autocommit_on', 'autocommit_off'}:
            observation = self._describe_idle_transaction(handle)
            if not observation.get('connection_usable') or not observation.get('status_current'):
                raise RelationalClientError('MariaDB session outcome is unknown')
            enabled = action == 'autocommit_on'
            if observation['autocommit'] == enabled:
                return observation
            if observation['in_transaction']:
                raise RelationalClientError(
                    'Commit or roll back the MariaDB transaction before '
                    'changing autocommit')
            try:
                handle.autocommit = enabled
                self._executions.sessions.status_unknown.discard(id(handle))
                observed = self._describe_idle_transaction(handle)
                if (not observed.get('connection_usable') or
                        observed.get('autocommit') != enabled):
                    raise RelationalClientError(
                        'MariaDB autocommit acknowledgement is unknown')
                return observed
            except BaseException:
                self._uncertain_sessions.add(id(handle))
                raise
        try:
            result = super().control_transaction(handle, action)
            self._executions.sessions.status_unknown.discard(id(handle))
            return result
        except BaseException:
            self._uncertain_sessions.add(id(handle))
            raise

    def close_session(self, handle):
        with self._executions.lock:
            self._executions.require_idle(handle)
            surface_xa.release(self, handle)
            self._session_requests.pop(id(handle), None)
            self._completion_identities.pop(id(handle), None)
            self._source_revisions.pop(id(handle), None)
            self._editor_context_snapshots.pop(id(handle), None)
            self._executions.sessions.forget(handle)
            return self._close_idle_session(handle)

    def _close_idle_session(self, handle):
        from .mariadb_connections import discard
        if id(handle) in getattr(self, '_backup_stage_handles', set()):
            # BACKUP locks are connection-scoped and do not belong to a pool's
            # next borrower, even when pool_reset_connection was disabled.
            self._backup_stage_handles.discard(id(handle))
            self._forget_connection(handle)
            discard(handle)
            self._uncertain_sessions.discard(id(handle))
            return {'rollback_requested': False, 'connection_released': True,
                'native_disconnect_requested': True, 'backup_session_discarded': True,
                'lock_state_independently_observed': False, 'state': 'unknown',
                'driver_observation_only': True, 'finality_interpreted_by_common_code': False}
        if id(handle) in getattr(self, '_temporary_session_handles', set()):
            # Session TEMPORARY tables belong exclusively to this session;
            # discard the physical connection so no pool borrower inherits them.
            self._temporary_session_handles.discard(id(handle))
            self._forget_connection(handle)
            discard(handle)
            self._uncertain_sessions.discard(id(handle))
            return {'rollback_requested': False, 'connection_released': True,
                    'native_disconnect_requested': True, 'temporary_session_discarded': True,
                    'state': 'closed', 'driver_observation_only': True,
                    'finality_interpreted_by_common_code': False}
        if id(handle) in self._uncertain_sessions:
            self._forget_connection(handle)
            discard(handle)
            self._uncertain_sessions.discard(id(handle))
            return {'rollback_requested': False, 'connection_released': True,
                    'state': 'unknown', 'driver_observation_only': True,
                    'finality_interpreted_by_common_code': False}
        try:
            return super().close_session(handle)
        except BaseException:
            self._forget_connection(handle)
            discard(handle)
            raise

    def close(self):
        self._executions.close()
        try:
            for handle in tuple(self._connections):
                if (
                    id(handle) in self._uncertain_sessions
                    or id(handle) in self._backup_stage_handles
                    or id(handle) in self._temporary_session_handles
                ):
                    self.close_session(handle)
            super().close()
        finally:
            self._mariadb_connector.close()
            self._completion_identities.clear()
            self._source_revisions.clear()
            self._editor_context_snapshots.clear()
            self._uncertain_sessions.clear()
            self._session_requests.clear()
            self._surface_xa.clear()
            self._executions.sessions.entries.clear()
            self._executions.sessions.status_unknown.clear()
            self._backup_stage_handles.clear()
            self._temporary_session_handles.clear()

    @staticmethod
    def _workspace_path(workspace, value):
        if not isinstance(workspace, str) or not workspace:
            raise RelationalClientError('MariaDB tool workspace is required')
        root = Path(workspace).resolve(strict=False)
        if not root.is_absolute() or root in {Path('/'), Path.home()}:
            raise RelationalClientError('MariaDB tool workspace is unsafe')
        if not isinstance(value, str) or not value.strip() or '\x00' in value:
            raise RelationalClientError('MariaDB dump path is invalid')
        candidate = Path(value.strip())
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve(strict=False)
        try:
            candidate.relative_to(root)
        except ValueError:
            raise RelationalClientError(
                'MariaDB dump path escapes the tool workspace'
            ) from None
        if candidate == root:
            raise RelationalClientError(
                'MariaDB dump path must be a child path'
            )
        return root, candidate

    @staticmethod
    def _metadata_path(path):
        return path.with_name(path.name + '.cdeadmin.json')

    @staticmethod
    def _file_sha256(path):
        digest = hashlib.sha256()
        size = 0
        with path.open('rb') as stream:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
        return digest.hexdigest(), size

    @staticmethod
    def _defaults_file(password):
        if not isinstance(password, str) or '\x00' in password:
            raise RelationalCredentialError(
                'MariaDB tool credential is invalid'
            )
        escaped = (
            password.replace('\\', '\\\\').replace('"', '\\"')
            .replace('\n', '\\n').replace('\r', '\\r')
        )
        return f'[client]\npassword="{escaped}"\n'.encode('utf-8')

    def _tool_grant(self, route, executable_id):
        timeout = route.get('tool_timeout', 3600)
        if isinstance(timeout, bool) or not isinstance(timeout, int):
            raise RelationalClientError('MariaDB tool timeout is invalid')
        try:
            return ProviderToolGrant(
                executable_id, route.get('tool_workspace'),
                route.get('host'), int(route.get('port', 3306)),
                timeout_seconds=timeout,
            )
        except (ProviderToolError, TypeError, ValueError) as exc:
            raise RelationalClientError(str(exc)) from None

    def _tool_secret(self, route, callback):
        references = dict(route.get('credential_references') or {})
        primary = route.get('credential_reference_id')
        if primary is not None:
            references.setdefault('database_password', primary)
        reference = references.get('database_password')
        if reference is None:
            return callback('')
        principal = route.get('principal_reference')
        if not isinstance(principal, str) or not principal.strip() or not (
                callable(self.config.secret_acquirer)):
            raise RelationalCredentialError(
                'MariaDB tool credential binding is unavailable'
            )
        try:
            lease = self.config.secret_acquirer(
                str(reference), principal.strip(), 'provider_tool',
                'database_password',
            )
        except Exception:
            raise RelationalCredentialError(
                'MariaDB tool credential is unavailable'
            ) from None
        with lease:
            return lease.use(
                lambda view: callback(bytes(view).decode('utf-8'))
            )

    @staticmethod
    def _connection_arguments(route, options):
        arguments = [
            '--user=' + str(route.get('user') or route.get('username') or ''),
            '--default-character-set=' + str(
                options.get('default_character_set', 'utf8mb4')
            ),
            '--max-allowed-packet=' + str(
                int(options.get('max_allowed_packet', 1073741824))
            ),
        ]
        if route.get('unix_socket'):
            arguments.extend([
                '--protocol=socket', '--socket=' + str(route['unix_socket']),
            ])
        else:
            arguments.extend([
                '--protocol=tcp', '--host=' + str(route['host']),
                '--port=' + str(route.get('port', 3306)),
            ])
        ssl_requested = route.get('ssl') is True or any(
            route.get(key) for key in (
                'ssl_key', 'ssl_cert', 'ssl_ca', 'ssl_capath', 'ssl_cipher',
                'ssl_crlpath', 'tls_version',
            )
        )
        arguments.append('--ssl' if ssl_requested else '--skip-ssl')
        for key, native in (
            ('ssl_key', 'ssl-key'), ('ssl_cert', 'ssl-cert'),
            ('ssl_ca', 'ssl-ca'), ('ssl_capath', 'ssl-capath'),
            ('ssl_cipher', 'ssl-cipher'), ('ssl_crlpath', 'ssl-crlpath'),
            ('tls_version', 'tls-version'),
        ):
            value = route.get(key)
            if value:
                arguments.append(f'--{native}={value}')
        if ssl_requested:
            arguments.append(
                '--ssl-verify-server-cert'
                if route.get('ssl_verify_cert') is True else
                '--skip-ssl-verify-server-cert'
            )
        if options.get('compress_connection') is True:
            arguments.append('--compress')
        return arguments

    @staticmethod
    def _inventory(connection, database):
        cursor = connection.cursor()
        try:
            cursor.execute('SELECT VERSION()')
            version = _version(cursor.fetchone())
            cursor.execute(
                'SELECT TABLE_NAME, TABLE_TYPE FROM '
                'information_schema.TABLES WHERE TABLE_SCHEMA = ? '
                'ORDER BY TABLE_NAME',
                (database,),
            )
            objects = [
                {'name': str(name), 'type': str(object_type)}
                for name, object_type in cursor.fetchall()
            ]
            return {'runtime_version': version, 'objects': objects}
        finally:
            cursor.close()

    def _invoke_tool(
            self, route, executable_id, arguments, password, *,
            input_path=None, accepted_return_codes=frozenset({0})):
        grant = self._tool_grant(route, executable_id)
        try:
            version_observation = self._tool_runner.run(grant, ['--version'])
            version_text = (
                str(version_observation.get('stdout') or '') + ' ' +
                str(version_observation.get('stderr') or '')
            )
            version_return_codes = (
                {0, 1} if executable_id == 'mariadb-upgrade' else {0}
            )
            if version_observation.get(
                    'return_code') not in version_return_codes or (
                    '12.2.2-MariaDB' not in version_text):
                raise RelationalClientError(
                    'MariaDB tool must be from the exact 12.2.2 release'
                )
            result = self._tool_runner.run(
                grant, arguments, input_path=input_path,
                secret_config=self._defaults_file(password),
                secret_argument='--defaults-file={path}',
                secret_suffix='.cnf', secret_argument_position=0,
                redact_values=(password,),
            )
        except ProviderToolError as exc:
            raise RelationalClientError(str(exc)) from None
        if result['return_code'] not in accepted_return_codes:
            raise RelationalClientError(
                f'{executable_id} failed; inspect the redacted provider '
                'observation'
            )
        return {
            **result, 'stdout': '', 'stderr': '',
            'tool_version_identity': '12.2.2-MariaDB',
        }

    @staticmethod
    def _upgrade_check_arguments(route):
        arguments = [
            '--check-if-upgrade-is-needed',
            '--user=' + str(route.get('user') or route.get('username') or ''),
        ]
        if route.get('unix_socket'):
            arguments.extend([
                '--protocol=socket', '--socket=' + str(route['unix_socket']),
            ])
        else:
            arguments.extend([
                '--protocol=tcp', '--host=' + str(route['host']),
                '--port=' + str(route.get('port', 3306)),
            ])
        ssl_requested = route.get('ssl') is True or any(
            route.get(key) for key in (
                'ssl_key', 'ssl_cert', 'ssl_ca', 'ssl_capath', 'ssl_cipher',
                'ssl_crlpath', 'tls_version',
            )
        )
        arguments.append('--ssl' if ssl_requested else '--skip-ssl')
        for key, native in (
            ('ssl_key', 'ssl-key'), ('ssl_cert', 'ssl-cert'),
            ('ssl_ca', 'ssl-ca'), ('ssl_capath', 'ssl-capath'),
            ('ssl_cipher', 'ssl-cipher'), ('ssl_crlpath', 'ssl-crlpath'),
            ('tls_version', 'tls-version'),
        ):
            value = route.get(key)
            if value:
                arguments.append(f'--{native}={value}')
        if ssl_requested:
            arguments.append(
                '--ssl-verify-server-cert'
                if route.get('ssl_verify_cert') is True else
                '--skip-ssl-verify-server-cert'
            )
        return arguments

    def _backup_arguments(self, route, options, path):
        arguments = self._connection_arguments(route, options)
        arguments.extend([
            '--quick', '--result-file=' + str(path),
        ])
        if options.get('include_schema', True) is False:
            arguments.append('--no-create-info')
        if options.get('include_data', True) is False:
            arguments.append('--no-data')
        if options.get('single_transaction', True):
            arguments.append('--single-transaction')
        elif options.get('lock_all_tables', False):
            arguments.append('--lock-all-tables')
        else:
            arguments.append('--skip-lock-tables')
        switches = (
            ('add_drop_database', '--add-drop-database', None),
            ('add_drop_table', '--add-drop-table', '--skip-add-drop-table'),
            ('routines', '--routines', None),
            ('events', '--events', None),
            ('triggers', '--triggers', '--skip-triggers'),
            ('dump_history', '--dump-history', None),
            ('hex_blob', '--hex-blob', None),
            ('order_by_primary', '--order-by-primary', None),
            ('extended_insert', '--extended-insert',
             '--skip-extended-insert'),
            ('complete_insert', '--complete-insert', None),
            ('comments', '--comments', '--skip-comments'),
            ('dump_date', '--dump-date', '--skip-dump-date'),
            ('tz_utc', '--tz-utc', '--skip-tz-utc'),
            ('flush_logs', '--flush-logs', None),
        )
        defaults = {
            'add_drop_database': True, 'add_drop_table': True,
            'routines': True, 'events': True, 'triggers': True,
            'dump_history': False, 'hex_blob': True,
            'order_by_primary': False, 'extended_insert': True,
            'complete_insert': False, 'comments': True, 'dump_date': True,
            'tz_utc': True, 'flush_logs': False,
        }
        for field_id, enabled, disabled in switches:
            if options.get(field_id, defaults[field_id]):
                arguments.append(enabled)
            elif disabled:
                arguments.append(disabled)
        if options.get('as_of'):
            arguments.append('--as-of=' + str(options['as_of']))
        position = options.get('replication_position', 'NONE')
        if position != 'NONE':
            arguments.append(
                '--master-data=1' if position == 'EXECUTABLE'
                else '--master-data=2'
            )
        if options.get('gtid'):
            arguments.append('--gtid')
        arguments.extend(['--databases', str(route['database'])])
        return arguments

    def _restore_arguments(self, route, options):
        arguments = self._connection_arguments(route, options)
        arguments.extend(['--batch', '--skip-auto-rehash'])
        arguments.append(
            '--abort-source-on-error'
            if options.get('abort_on_error', True) else '--force'
        )
        if options.get('binary_mode', True):
            arguments.append('--binary-mode')
        if options.get('show_warnings', True):
            arguments.append('--show-warnings')
        return arguments

    def run_database_operation(
            self, connection, route, operation_id, options):
        if operation_id == 'purge_binary_logs':
            from .mariadb_binary_log_purge import purge
            owns_connection = connection is None
            purge_connection = connection or self._connect({'route': route})
            try:
                return purge(purge_connection, options)
            finally:
                if owns_connection:
                    self._forget_and_close(purge_connection)
        if operation_id == 'check_upgrade_required':
            if not isinstance(options, dict) or options:
                raise RelationalClientError(
                    'MariaDB upgrade check does not accept options'
                )

            def check_upgrade(password):
                observation = self._invoke_tool(
                    route, 'mariadb-upgrade',
                    self._upgrade_check_arguments(route), password,
                    accepted_return_codes=frozenset({0, 1}),
                )
                return {
                    **observation,
                    'operation_id': operation_id,
                    'upgrade_required': observation['return_code'] == 0,
                    'upgrade_check_completed': True,
                    'check_is_read_only': True,
                    'driver_observation_only': True,
                    'transaction_finality_interpreted_by_common_code': False,
                }

            return self._tool_secret(route, check_upgrade)
        if operation_id not in {'backup_logical', 'restore_logical'}:
            return super().run_database_operation(
                connection, route, operation_id, options
            )
        if not isinstance(options, dict):
            raise RelationalClientError('MariaDB tool options are invalid')
        _root, path = self._workspace_path(
            route.get('tool_workspace'), options['path']
        )
        metadata_path = self._metadata_path(path)
        database = str(route.get('database') or '')
        if operation_id == 'backup_logical':
            if path.exists() or metadata_path.exists():
                raise RelationalClientError(
                    'MariaDB backup artifact already exists'
                )
            owns_connection = connection is None
            inventory_connection = connection or self._connect({
                'route': route
            })
            try:
                before = self._inventory(inventory_connection, database)
            finally:
                if owns_connection:
                    self._forget_and_close(inventory_connection)

            def backup(password):
                try:
                    observation = self._invoke_tool(
                        route, 'mariadb-dump',
                        self._backup_arguments(route, options, path),
                        password,
                    )
                    if not path.is_file():
                        raise RelationalClientError(
                            'MariaDB backup produced no dump file'
                        )
                    digest, size = self._file_sha256(path)
                    if size == 0:
                        raise RelationalClientError(
                            'MariaDB backup produced an empty dump file'
                        )
                    metadata = {
                        'schema': 'cdeadmin.mariadb-logical-backup.v1',
                        'engine_id': 'mariadb',
                        'reference_version': MARIADB_PROFILE.exact_version,
                        'database': database,
                        'dump_file': path.name,
                        'dump_sha256': digest,
                        'dump_size': size,
                        'source_inventory': before,
                        'backup_options': {
                            key: value for key, value in options.items()
                            if key != 'path'
                        },
                    }
                    with metadata_path.open('x', encoding='utf-8') as stream:
                        json.dump(metadata, stream, indent=2, sort_keys=True)
                        stream.write('\n')
                    return {
                        **observation, 'operation_id': operation_id,
                        'artifact_path': str(path),
                        'metadata_path': str(metadata_path),
                        'artifact_sha256': digest,
                        'artifact_total_bytes': size,
                        'mariadb_dump_completed': True,
                        'driver_observation_only': True,
                        'transaction_finality_interpreted_by_common_code':
                            False,
                    }
                except Exception:
                    path.unlink(missing_ok=True)
                    metadata_path.unlink(missing_ok=True)
                    raise

            return self._tool_secret(route, backup)
        if not path.is_file() or not metadata_path.is_file():
            raise RelationalClientError(
                'MariaDB restore source lacks its ScratchRobin metadata'
            )
        try:
            metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise RelationalClientError(
                'MariaDB restore metadata is invalid'
            ) from None
        metadata_mismatch = any((
            metadata.get('schema') != 'cdeadmin.mariadb-logical-backup.v1',
            metadata.get('engine_id') != 'mariadb',
            metadata.get('reference_version') != MARIADB_PROFILE.exact_version,
            metadata.get('database') != database,
            metadata.get('dump_file') != path.name,
        ))
        if metadata_mismatch:
            raise RelationalClientError(
                'MariaDB restore metadata does not match the target'
            )
        digest, size = self._file_sha256(path)
        if digest != metadata.get('dump_sha256') or size != metadata.get(
                'dump_size'):
            raise RelationalClientError(
                'MariaDB restore dump checksum does not match metadata'
            )
        if options.get('dry_run'):
            return {
                'operation_id': operation_id, 'dry_run': True,
                'artifact_path': str(path), 'artifact_sha256': digest,
                'artifact_total_bytes': size,
                'metadata_validated': True,
                'driver_observation_only': True,
                'transaction_finality_interpreted_by_common_code': False,
            }

        def restore(password):
            observation = self._invoke_tool(
                route, 'mariadb-client',
                self._restore_arguments(route, options), password,
                input_path=path,
            )
            verification = self._connect({'route': route})
            try:
                after = self._inventory(verification, database)
            finally:
                self._forget_and_close(verification)
            expected = metadata.get('source_inventory', {}).get('objects')
            if not isinstance(expected, list) or after['objects'] != expected:
                raise RelationalClientError(
                    'MariaDB restore object postcondition failed'
                )
            return {
                **observation, 'operation_id': operation_id,
                'artifact_path': str(path), 'artifact_sha256': digest,
                'artifact_total_bytes': size,
                'restore_postcondition': {
                    'runtime_version': after['runtime_version'],
                    'expected_objects': expected,
                    'observed_objects': after['objects'],
                    'object_postcondition_passed': True,
                },
                'mariadb_restore_completed': True,
                'driver_observation_only': True,
                'transaction_finality_interpreted_by_common_code': False,
            }

        return self._tool_secret(route, restore)


class MySQLDBAPIClient(RelationalDBAPIClient):
    """MySQL DB-API plus a constrained MySQL Shell administration port."""

    def admin_operation_field_contract(self, request):
        kind, operation = request['resource_kind'], request['operation_id']
        if kind == 'server' and operation in {
                'show_engine_status', 'show_engine_logs', 'show_engine_mutex'}:
            fields = copy.deepcopy(request['legacy_fields'])
            if (request.get('draft') or {}).get('engine_scope') == 'ALL':
                for field in fields:
                    if field['field_id'] == 'engine':
                        field.pop('default', None)
            return {'fields': fields, 'authority': 'ui_descriptors/mysql/operations.json'}
        if (kind == 'table' and operation in {'create', 'alter'}) or (
                kind == 'constraint' and operation == 'create'):
            from .descriptor_contracts import table_contract
            return table_contract(kind, operation, request['legacy_fields'])
        if kind in {'view', 'materialized-view'} and operation in {'create', 'alter'}:
            from .descriptor_contracts import view_contract
            return view_contract(kind, operation, request['legacy_fields'])
        from .database_inputs import OPERATIONS as database_operations
        if (kind in {'system-variable', 'session'} or
                kind == 'database' and operation in database_operations or
                kind == 'resource-group' and operation == 'assign' or
                kind == 'replication-channel' and operation in {'start', 'stop', 'reset', 'filter'}):
            from ..mysql_descriptor_contract import maintenance_contract
            return maintenance_contract(kind, operation, request.get('draft') or {})
        if request['resource_kind'] == 'privilege' and request['operation_id'] in {'grant', 'revoke'}:
            from .descriptor_contracts import privilege_contract
            return privilege_contract(request['operation_id'])
        if request['resource_kind'] == 'role':
            from .descriptor_contracts import role_contract
            return role_contract(request['operation_id'], request['legacy_fields'])
        if request['resource_kind'] == 'user' and request['operation_id'] in {'create', 'alter', 'rename'}:
            from .descriptor_contracts import account_contract
            return account_contract(request['operation_id'], request['legacy_fields'])
        if request['resource_kind'] == 'trigger' and request['operation_id'] == 'create':
            from .descriptor_contracts import trigger_contract
            return trigger_contract(request['legacy_fields'])
        if request['resource_kind'] in {'procedure', 'function', 'event'}:
            from .descriptor_contracts import routine_contract
            return routine_contract(request['resource_kind'], request['operation_id'], request['legacy_fields'])
        if request['resource_kind'] == 'index':
            from .descriptor_contracts import index_contract
            return index_contract(request['operation_id'], request['legacy_fields'])
        return None

    transaction_actions = ('commit', 'rollback', 'autocommit_on',
                           'autocommit_off', 'start_xa', 'prepare')

    def plan_admin_operation(self, request):
        planned = super().plan_admin_operation(request)
        compiled = planned.get('provider_payload', {}).get('compiled', {})
        if compiled.get('destructive_identity_required'):
            if request.get('session_id') is not None:
                raise RelationalClientError('Reviewed MySQL table DROP owns a dedicated administrative connection')
            from . import destructive_identity
            return destructive_identity.bind_review(self, planned, 'mysql')
        if 'mysql_account_change' in compiled:
            planned['provider_payload']['password_delivery_scope'] = request.get('plan_id')
        if 'mysql_session_catalog' in compiled:
            if not request.get('session_id'):
                raise RelationalClientError('Select a retained session before reviewing this operation')
            compiled['mysql_session_id'] = request['session_id']
            return planned
        if 'mysql_flush' in compiled and compiled['mysql_flush'].get('retained_session_required'):
            if not request.get('session_id'):
                raise RelationalClientError('Select a retained session before reviewing MySQL table FLUSH lock/unlock')
            compiled['mysql_flush']['mysql_session_id'] = request['session_id']
            return HANDLERS['mysql_flush'].bind_review(self, planned)
        if any(isinstance(s, dict) and s.get('ndb_required') for s in compiled.get('statements', [])):
            return HANDLERS['mysql_ndb'].bind_review(self, planned)
        from .relay_positions import position, bind_review as bind_relay
        if position(compiled):
            return bind_relay(self, planned)
        for suffix in ('failover privilege_change account_change trigger_create routine_create index_create server_control xa '
                'page_tracking rewriter key_cache_lifecycle instance user_keys key_cache engine_diagnostics utility '
                'flush live_plan xcollection ndb').split():
            key = 'mysql_'+suffix
            if key in compiled:return HANDLERS[key].bind_review(self, planned)
        if compiled.get('driver_operation') == 'mysql-shell' and compiled.get('operation_id') == 'verify_logical':
            from .mysql_dump_verification import bind_review
            return bind_review(self, planned)
        for key in ('mysql_column_masking','mysql_foreign_server','mysql_spatial_reference'):
            if key in compiled:return HANDLERS[key].bind_review(self, planned)
        return planned

    _OPTION_NAMES = {
        'backup_logical': {
            'consistent': 'consistent',
            'skip_consistency_checks': 'skipConsistencyChecks',
            'ddl_only': 'ddlOnly', 'data_only': 'dataOnly',
            'checksum': 'checksum', 'chunking': 'chunking',
            'bytes_per_chunk': 'bytesPerChunk', 'threads': 'threads',
            'max_rate': 'maxRate', 'show_progress': 'showProgress',
            'default_character_set': 'defaultCharacterSet',
            'compression': 'compression', 'tz_utc': 'tzUtc',
            'events': 'events', 'routines': 'routines',
            'libraries': 'libraries', 'triggers': 'triggers',
            'include_tables': 'includeTables',
            'exclude_tables': 'excludeTables',
            'include_events': 'includeEvents',
            'exclude_events': 'excludeEvents',
            'include_routines': 'includeRoutines',
            'exclude_routines': 'excludeRoutines',
            'include_libraries': 'includeLibraries',
            'exclude_libraries': 'excludeLibraries',
            'include_triggers': 'includeTriggers',
            'exclude_triggers': 'excludeTriggers',
            'partitions': 'partitions', 'where': 'where',
            'compatibility': 'compatibility',
            'target_version': 'targetVersion',
            'skip_upgrade_checks': 'skipUpgradeChecks',
            'dry_run': 'dryRun',
        },
        'restore_logical': {
            'analyze_tables': 'analyzeTables',
            'background_threads': 'backgroundThreads',
            'character_set': 'characterSet', 'checksum': 'checksum',
            'create_invisible_pks': 'createInvisiblePKs',
            'defer_table_indexes': 'deferTableIndexes',
            'disable_bulk_load': 'disableBulkLoad',
            'drop_existing_objects': 'dropExistingObjects',
            'dry_run': 'dryRun', 'exclude_events': 'excludeEvents',
            'exclude_libraries': 'excludeLibraries',
            'exclude_routines': 'excludeRoutines',
            'exclude_schemas': 'excludeSchemas',
            'exclude_tables': 'excludeTables',
            'exclude_triggers': 'excludeTriggers',
            'exclude_users': 'excludeUsers',
            'handle_grant_errors': 'handleGrantErrors',
            'ignore_existing_objects': 'ignoreExistingObjects',
            'ignore_version': 'ignoreVersion',
            'include_events': 'includeEvents',
            'include_libraries': 'includeLibraries',
            'include_routines': 'includeRoutines',
            'include_schemas': 'includeSchemas',
            'include_tables': 'includeTables',
            'include_triggers': 'includeTriggers',
            'include_users': 'includeUsers',
            'load_data': 'loadData', 'load_ddl': 'loadDdl',
            'load_indexes': 'loadIndexes', 'load_users': 'loadUsers',
            'max_bytes_per_transaction': 'maxBytesPerTransaction',
            'progress_file': 'progressFile',
            'reset_progress': 'resetProgress', 'schema': 'schema',
            'session_init_sql': 'sessionInitSql',
            'show_metadata': 'showMetadata',
            'show_progress': 'showProgress', 'skip_binlog': 'skipBinlog',
            'threads': 'threads', 'update_gtid_set': 'updateGtidSet',
            'wait_dump_timeout': 'waitDumpTimeout',
        },
    }

    def __init__(self, config, module=None, tool_runner=None):
        super().__init__(config, module)
        from .mysql_connections import Connector
        self._mysql_connector = Connector(self.module, config.secret_acquirer)
        self._connector = self._mysql_connector
        self._uncertain_sessions = set()
        self._surface_xa = {}
        from .mysql_execution import Executions
        self._executions = Executions(self)
        self._session_requests = {}
        self._native_operations = 0
        self._session_catalogs = {}
        self._tool_runner = tool_runner or ProviderToolRunner({
            'mysql-shell': os.environ.get(
                'CDEADMIN_MYSQLSH_BINARY', 'mysqlsh'
            ),
            'mysql-binlog': os.environ.get('CDEADMIN_MYSQL_BINLOG_BINARY','mysqlbinlog'),
            'mysql-client': os.environ.get('CDEADMIN_MYSQL_CLIENT_BINARY','mysql'),
            'mysql-server': os.environ.get('CDEADMIN_MYSQL_SERVER_BINARY','mysqld'),
            'myisamchk': os.environ.get('CDEADMIN_MYSQL_MYISAMCHK_BINARY', 'myisamchk'),
            'myisampack': os.environ.get('CDEADMIN_MYSQL_MYISAMPACK_BINARY', 'myisampack'),
            'innochecksum': os.environ.get('CDEADMIN_MYSQL_INNOCHECKSUM_BINARY', 'innochecksum'),
            'ibd2sdi': os.environ.get('CDEADMIN_MYSQL_IBD2SDI_BINARY', 'ibd2sdi'),
            'mysqlslap': os.environ.get('CDEADMIN_MYSQL_MYSQLSLAP_BINARY', 'mysqlslap'),
        })

    def _invoke_connector(self, request, connector, overrides=None, **kwargs):
        if connector is self._mysql_connector:
            principal = self._route(request).get('principal_reference')
            def scoped(*args, **options):
                return self._mysql_connector.connect(principal, *args, **options)
            connector = scoped
        return super()._invoke_connector(request, connector, overrides, **kwargs)

    def _connect(self, request):
        # Keep admission through native initialization and handle publication.
        # This includes dedicated catalog/collector connections, not just the
        # interactive sessions published by the provider facade.
        with self._executions.lock:
            if self._executions.closing:
                raise RelationalClientError('MySQL client is closing')
            return super()._connect(request)

    def open_session(self, request):
        with self._executions.lock:
            if self._executions.closing:
                raise RelationalClientError('MySQL client is closing')
            handle = super().open_session(request)
            try:
                selected = getattr(handle, '_cdeadmin_failover_target', None)
                if isinstance(selected, dict):
                    route = {**self._route(request), **selected}
                    route.pop('failover', None)
                    if selected.get('credential_reference_id'):
                        references = dict(route.get('credential_references') or {})
                        references.pop('database_password', None)
                        references[selected['credential_kind']] = selected['credential_reference_id']
                        route['credential_references'] = references
                    request = {**request, 'route': route}
                    self._connection_databases[id(handle)] = route.get('database')
                self._executions.sessions.register(handle)
                runtime = super().runtime_identity(request, handle)
                from .mysql_session_variables import install
                install(self, handle, request)
            except BaseException:
                self._discard_failed_session(handle)
                raise
            handle._cdeadmin_admitted_runtime_identity = runtime
            self._session_requests[id(handle)] = copy.deepcopy(dict(request))
            return handle

    def runtime_identity(self, request, handle=None):
        if handle is not None and id(handle) in self._session_requests:
            # Native server version cannot change on an existing connection.
            # Bind the admission observation to its retained native identity;
            # another VERSION query would overwrite the user's diagnostics.
            self._executions.sessions.get(handle)
            return copy.deepcopy(handle._cdeadmin_admitted_runtime_identity)
        return super().runtime_identity(request, handle)

    def validate_admin_operation(self, request):
        value=super().validate_admin_operation(request)
        if not value.get('errors') and request.get('resource_kind')=='user' and request.get('operation_id') in {'create','alter'}:
            from . import mysql_accounts, mysql_passwords
            intent=mysql_accounts.compile_operation(request['operation_id'],request.get('draft'),request.get('target_resource'))['mysql_account_change']
            try:mysql_passwords.binding(self,intent)
            except RelationalClientError as error:
                value['errors']=[{'field_id':'authentication_mode','code':'protected_password_delivery_unavailable','message':str(error)}]
        return value

    def list_resources(self, request):
        if request.get('_provider_session_handle') is None or self._uses_server_scope(request):return super().list_resources(request)
        from .mysql_completion import catalog
        return catalog(self, request)

    def apply_admin_operation(self, request):
        handle = request.get('_provider_session_handle')
        if handle is not None:
            from .mysql_session_catalog import invalidate
            invalidate(self, handle)
        return super().apply_admin_operation(request)

    def execute(self, handle, request):
        session_request = self._session_requests.get(id(handle))
        if session_request is None:
            raise RelationalClientError('MySQL session route is unavailable')
        from .mysql_session_catalog import invalidate
        invalidate(self, handle)
        return self._executions.execute(handle, request, session_request)

    def describe_result(self, token):
        return self._executions.describe(token)

    def cancel(self, token):
        return self._executions.cancel(token)

    def _discard_failed_session(self, connection):
        from .mysql_connections import discard
        self._forget_connection(connection)
        discard(connection)

    def _require_usable_session(self, handle):
        if id(handle) in self._uncertain_sessions:
            raise RelationalClientError(
                'MySQL session outcome is unknown; close it before '
                'opening a separate session. Do not replay the operation.')

    def describe_transaction(self, handle):
        with self._executions.lock:
            if self._executions.active(handle):
                return {'state': 'executing', 'connection_usable': False,
                        'driver_observation_only': True,
                        'finality_interpreted_by_common_code': False}
            return self._describe_idle_transaction(handle)

    def _describe_idle_transaction(self, handle):
        from .session_state import transaction_observation
        return surface_xa.describe(self, handle, transaction_observation(
            handle, 'MySQL', self._executions.sessions, self._uncertain_sessions,
        ))

    def control_transaction(self, handle, action):
        with self._executions.lock:
            self._executions.require_idle(handle)
            return self._control_idle_transaction(handle, action)

    def _control_idle_transaction(self, handle, action):
        self._require_usable_session(handle)
        from .mysql_session_catalog import invalidate
        invalidate(self, handle)
        if surface_xa.control(self, handle, action, 'MySQL'):
            return self._describe_idle_transaction(handle)
        if action not in self.transaction_actions:
            return super().control_transaction(handle, action)
        if action in {'autocommit_on', 'autocommit_off'}:
            observation = self._describe_idle_transaction(handle)
            if not observation.get('connection_usable') or not observation.get('status_current'):
                raise RelationalClientError('MySQL session outcome is unknown')
            enabled = action == 'autocommit_on'
            if observation['autocommit'] == enabled:
                return observation
            if observation['in_transaction']:
                raise RelationalClientError(
                    'Commit or roll back the MySQL transaction before '
                    'changing autocommit')
            try:
                handle.autocommit = enabled
                self._executions.sessions.status_unknown.discard(id(handle))
                observed = self._describe_idle_transaction(handle)
                if (not observed.get('connection_usable') or
                        observed.get('autocommit') != enabled):
                    raise RelationalClientError(
                        'MySQL autocommit acknowledgement is unknown')
                return observed
            except BaseException:
                self._uncertain_sessions.add(id(handle))
                raise
        try:
            result = super().control_transaction(handle, action)
            self._executions.sessions.status_unknown.discard(id(handle))
            return result
        except BaseException:
            self._uncertain_sessions.add(id(handle))
            raise

    def close_session(self, handle):
        with self._executions.lock:
            self._executions.require_idle(handle)
            surface_xa.release(self, handle)
            from .mysql_session_catalog import invalidate
            invalidate(self, handle)
            from .mysql_session_variables import uninstall
            uninstall(handle)
            self._session_requests.pop(id(handle), None)
            self._executions.sessions.forget(handle)
            return self._close_idle_session(handle)

    def _close_idle_session(self, handle):
        from .mysql_connections import discard
        if id(handle) in self._uncertain_sessions:
            self._forget_connection(handle)
            discard(handle)
            self._uncertain_sessions.discard(id(handle))
            return {'rollback_requested': False, 'connection_released': True,
                    'state': 'unknown', 'driver_observation_only': True,
                    'finality_interpreted_by_common_code': False}
        try:
            return super().close_session(handle)
        except BaseException:
            self._forget_connection(handle)
            discard(handle)
            raise

    def close(self):
        with self._executions.lock:
            if self._native_operations:
                raise RelationalClientError('MySQL native utility work is active')
            if self._executions.grid_reads:
                raise RelationalClientError('MySQL row read still owns its connection')
            self._executions.closing = True
        self._executions.close()
        try:
            from .mysql_session_variables import uninstall
            for handle in tuple(self._connections):
                uninstall(handle)
                if id(handle) in self._uncertain_sessions:
                    self.close_session(handle)
            super().close()
        finally:
            self._mysql_connector.close()
            self._session_catalogs.clear()
            self._uncertain_sessions.clear()
            self._session_requests.clear()
            self._surface_xa.clear()
            self._executions.sessions.entries.clear()
            self._executions.sessions.status_unknown.clear()

    @staticmethod
    def _workspace_path(workspace, value, label):
        if not isinstance(workspace, str) or not workspace:
            raise RelationalClientError('MySQL Shell workspace is required')
        root = Path(workspace).resolve(strict=False)
        if not root.is_absolute() or root in {Path('/'), Path.home()}:
            raise RelationalClientError('MySQL Shell workspace is unsafe')
        if not isinstance(value, str) or not value or '\x00' in value:
            raise RelationalClientError(f'{label} is invalid')
        candidate = Path(value)
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve(strict=False)
        try:
            candidate.relative_to(root)
        except ValueError:
            raise RelationalClientError(
                f'{label} escapes the MySQL Shell workspace'
            ) from None
        if candidate == root:
            raise RelationalClientError(f'{label} must be a child path')
        return root, candidate

    def _tool_grant(self, route):
        timeout = route.get('tool_timeout', 3600)
        if isinstance(timeout, bool) or not isinstance(timeout, int):
            raise RelationalClientError('MySQL Shell timeout is invalid')
        try:
            return ProviderToolGrant(
                'mysql-shell', route.get('tool_workspace'),
                route.get('host'), int(route.get('port', 3306)),
                timeout_seconds=timeout,
            )
        except (ProviderToolError, TypeError, ValueError) as exc:
            raise RelationalClientError(str(exc)) from None

    @contextmanager
    def _native_operation(self):
        with self._executions.lock:
            if self._executions.closing:
                raise RelationalClientError('MySQL client is closing')
            self._native_operations += 1
        try:
            yield
        finally:
            with self._executions.lock:
                self._native_operations -= 1

    def _tool_secrets(self, route, callback, *, allow_recovery_credentials=False):
        with self._native_operation():
            return self._acquire_tool_secrets(route, callback,
                allow_recovery_credentials=allow_recovery_credentials)

    def _acquire_tool_secrets(self, route, callback, *, allow_recovery_credentials=False):
        if route.get('mysql_recovery_binding') and not allow_recovery_credentials:
            from .mysql_recovery_bridge import require_replay_utility
            require_replay_utility(route)
        references = dict(route.get('credential_references') or {})
        primary = route.get('credential_reference_id')
        if primary is not None:
            references.setdefault('database_password', primary)
        bindings = [
            (kind, references[kind]) for kind in (
                'database_password', 'database_password_2',
                'database_password_3',
            ) if kind in references
        ]
        if not bindings:
            return callback([])
        principal = route.get('principal_reference')
        if not isinstance(principal, str) or not principal.strip() or not (
                callable(self.config.secret_acquirer)):
            raise RelationalCredentialError(
                'MySQL Shell credential binding is unavailable'
            )

        def acquire(index, values):
            if index == len(bindings):
                return callback(values)
            kind, reference = bindings[index]
            try:
                lease = self.config.secret_acquirer(
                    str(reference), principal.strip(), 'provider_tool', kind
                )
            except Exception:
                raise RelationalCredentialError(
                    'MySQL Shell credentials are unavailable'
                ) from None
            with lease:
                return lease.use(lambda view: acquire(
                    index + 1,
                    [*values, bytes(view).decode('utf-8')],
                ))

        return acquire(0, [])

    @staticmethod
    def _shell_connection_arguments(route):
        arguments = [
            '--no-defaults', '--mysql', '--js',
            '--host=' + str(route['host']),
            '--port=' + str(route.get('port', 3306)),
            '--user=' + str(route.get('user') or route.get('username') or ''),
            '--passwords-from-stdin',
        ]
        if route.get('ssl_disabled'):
            arguments.append('--ssl-mode=DISABLED')
        elif route.get('ssl_verify_identity'):
            arguments.append('--ssl-mode=VERIFY_IDENTITY')
        elif route.get('ssl_verify_cert'):
            arguments.append('--ssl-mode=VERIFY_CA')
        else:
            arguments.append('--ssl-mode=REQUIRED')
        mappings = (
            ('ssl_ca', '--ssl-ca='), ('ssl_cert', '--ssl-cert='),
            ('ssl_key', '--ssl-key='), ('ssl_cipher', '--ssl-cipher='),
        )
        for key, prefix in mappings:
            if route.get(key):
                arguments.append(prefix + str(route[key]))
        versions = route.get('tls_versions')
        if isinstance(versions, list) and versions:
            arguments.append('--tls-version=' + ','.join(versions))
        suites = route.get('tls_ciphersuites')
        if isinstance(suites, list) and suites:
            arguments.append('--tls-ciphersuites=' + ':'.join(suites))
        arguments.append(
            '--compress=REQUIRED' if route.get('compress')
            else '--compress=DISABLED'
        )
        return arguments

    @classmethod
    def _shell_options(cls, operation, options):
        mapping = cls._OPTION_NAMES[operation]
        return {
            native: options[field]
            for field, native in mapping.items()
            if field in options and options[field] is not None and
            options[field] != ''
        }

    @staticmethod
    def _artifact_manifest(path):
        files = []
        total = 0
        for item in sorted(path.rglob('*')):
            if not item.is_file():
                continue
            digest = hashlib.sha256()
            size = 0
            with item.open('rb') as stream:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size += len(chunk)
            total += size
            files.append({
                'path': str(item.relative_to(path)),
                'size': size, 'sha256': digest.hexdigest(),
            })
        return files, total

    @staticmethod
    def _selected_restore_schemas(path, options):
        try:
            metadata = json.loads((path / '@.json').read_text(
                encoding='utf-8'
            ))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise RelationalClientError(
                'MySQL Shell dump metadata is invalid'
            ) from None
        schemas = metadata.get('schemas')
        if not isinstance(schemas, list) or not schemas or not all(
                isinstance(item, str) and item for item in schemas):
            raise RelationalClientError(
                'MySQL Shell dump has no verifiable schema inventory'
            )
        includes = options.get('include_schemas')
        excludes = set(options.get('exclude_schemas') or [])
        if includes:
            schemas = [item for item in schemas if item in set(includes)]
        schemas = [item for item in schemas if item not in excludes]
        if options.get('schema'):
            if len(schemas) != 1:
                raise RelationalClientError(
                    'MySQL Shell target schema requires one selected schema'
                )
            schemas = [options['schema']]
        if not schemas:
            raise RelationalClientError(
                'MySQL Shell restore selected no schemas to verify'
            )
        return schemas

    def _verify_restore(self, route, path, options):
        schemas = self._selected_restore_schemas(path, options)
        verification = self._connect({'route': route})
        cursor = None
        try:
            cursor = verification.cursor()
            cursor.execute('SELECT VERSION()')
            version = _version(cursor.fetchone())
            cursor.execute(
                'SELECT SCHEMA_NAME FROM information_schema.SCHEMATA '
                'WHERE SCHEMA_NAME IN (' +
                ','.join(['%s'] * len(schemas)) + ')', tuple(schemas),
            )
            observed = sorted(str(row[0]) for row in cursor.fetchall())
            if observed != sorted(schemas):
                raise RelationalClientError(
                    'MySQL Shell restore schema postcondition failed'
                )
            return {
                'runtime_version': version,
                'expected_schemas': sorted(schemas),
                'observed_schemas': observed,
                'schema_postcondition_passed': True,
            }
        finally:
            if cursor is not None:
                cursor.close()
            self._forget_and_close(verification)

    def run_database_operation(
            self, connection, route, operation_id, options):
        with self._native_operation():
            return self._run_database_operation(connection, route, operation_id, options)

    def _run_database_operation(
            self, connection, route, operation_id, options):
        if operation_id == 'verify_logical':
            from .mysql_dump_verification import verify
            return verify(self, route, options)
        if operation_id not in {'backup_logical', 'restore_logical'}:
            return super().run_database_operation(
                connection, route, operation_id, options
            )
        if not isinstance(options, dict):
            raise RelationalClientError('MySQL Shell options are invalid')
        _root, path = self._workspace_path(
            route.get('tool_workspace'), options['path'],
            'MySQL Shell dump path',
        )
        if operation_id == 'backup_logical':
            if path.exists():
                raise RelationalClientError(
                    'MySQL Shell backup path already exists'
                )
            database = str(route.get('database') or '')
            method = 'dumpSchemas'
            operands = [[database], str(path)]
        else:
            if not path.is_dir() or not (path / '@.json').is_file() or not (
                    path / '@.done.json').is_file():
                raise RelationalClientError(
                    'MySQL Shell restore source is not a completed dump'
                )
            method = 'loadDump'
            operands = [str(path)]
        effective_options = dict(options)
        progress_file = effective_options.get('progress_file')
        if progress_file:
            _progress_root, progress_path = self._workspace_path(
                route.get('tool_workspace'), progress_file,
                'MySQL Shell progress file',
            )
            effective_options['progress_file'] = str(progress_path)
        if operation_id == 'restore_logical':
            self._selected_restore_schemas(path, effective_options)
        shell_options = self._shell_options(operation_id, effective_options)
        source = 'util.%s(%s)' % (
            method,
            ', '.join(json.dumps(value, separators=(',', ':')) for value in (
                *operands, shell_options,
            )),
        )
        def invoke_native(passwords):
            try:
                from .mysql_shell_tools import run
                observation = run(self, route, source, passwords)
            except ProviderToolError as exc:
                raise RelationalClientError(str(exc)) from None
            if observation['return_code'] != 0:
                raise RelationalClientError(
                    'MySQL Shell operation failed; inspect the redacted '
                    'provider observation'
                )
            if effective_options.get('dry_run'):
                return {
                    **observation,
                    'stdout': '', 'stderr': '',
                    'operation_id': operation_id,
                    'artifact_path': str(path),
                    'mysql_shell_completed': True,
                    'dry_run': True,
                    'driver_observation_only': True,
                    'transaction_finality_interpreted_by_common_code': False,
                }
            files, total = self._artifact_manifest(path)
            if not files or not (path / '@.json').is_file() or not (
                    path / '@.done.json').is_file():
                raise RelationalClientError(
                    'MySQL Shell operation has no verifiable dump metadata'
                )
            return {
                **observation,
                'stdout': '', 'stderr': '',
                'operation_id': operation_id,
                'artifact_path': str(path),
                'artifact_file_count': len(files),
                'artifact_total_bytes': total,
                'artifact_manifest': files,
                'mysql_shell_completed': True,
                'driver_observation_only': True,
                'transaction_finality_interpreted_by_common_code': False,
            }

        if operation_id == 'backup_logical':
            def invoke(passwords):
                from .mysql_backup_events import track, completed
                with track(self, route, path, effective_options) as ticket:
                    return completed(ticket, invoke_native(passwords))
        else:
            invoke = invoke_native

        enable_local_infile = (
            operation_id == 'restore_logical' and
            effective_options.get('enable_local_infile') is True
        )
        if not enable_local_infile:
            result = self._tool_secrets(route, invoke)
        else:
            owns_connection = connection is None
            settings_connection = connection or self._connect({
                'route': route
            })
            settings_cursor = None
            changed = False
            try:
                settings_cursor = settings_connection.cursor()
                settings_cursor.execute('SELECT @@GLOBAL.local_infile')
                prior = bool(settings_cursor.fetchone()[0])
                if not prior:
                    settings_cursor.execute('SET GLOBAL local_infile = ON')
                    changed = True
                result = self._tool_secrets(route, invoke)
                result['local_infile_temporarily_enabled'] = changed
                result['local_infile_prior_state'] = prior
            finally:
                try:
                    if changed:
                        if settings_cursor is None:
                            settings_cursor = settings_connection.cursor()
                        settings_cursor.execute(
                            'SET GLOBAL local_infile = OFF'
                        )
                finally:
                    if settings_cursor is not None:
                        settings_cursor.close()
                    if owns_connection:
                        self._forget_and_close(settings_connection)
        if operation_id == 'restore_logical' and not effective_options.get(
                'dry_run'):
            result['restore_postcondition'] = self._verify_restore(
                route, path, effective_options
            )
        return result


class MySQLPilotProvider(NativeEditorProvider, ActualEnginePilotProvider):
    # Browse data (owner direction 2026-11-06).
    _browse_text = browse_builders.mysql_family
    # SQL builder (owner direction 2026-11-08: MySQL and MariaDB next).
    # MySQL 9.7.0 accepts the standard GROUP BY ROLLUP (...) form.
    _sql_builder_names = browse_builders.mysql_names
    _sql_builder_dialect = {'text': 'mysql', **sql_dialects.MYSQL}
    def __init__(self, context, permissions, client):
        super().__init__(context, permissions, client, MYSQL_PROFILE)

    def describe_refusal(self, message):
        """Why a native refusal happened, in MySQL's vocabulary (Decision 22)."""
        from .refusal_codes import describe
        return describe(message)

    def is_native_administrator(self, request):
        """Whether the connected account holds SUPER, on the reader's own session; any failure answers no."""
        try:
            return bool(self.client.describe_administrator(request if isinstance(request, dict) else {}))
        except Exception:
            return False

    def read_visual_admin_rows(self, request):
        if not isinstance(self.client, MySQLDBAPIClient):
            return super().read_visual_admin_rows(request)
        return surface_row_read.read(self, request, super().read_visual_admin_rows)

    def describe_surface_statement(self, request):
        from ..native_editor import session_access
        from .mysql_statement_description import describe

        self._require('execute')
        handle = self._editor_session(request)
        with session_access(self.client, handle, 'mysql'):
            return describe(self.client, handle, request.get('source'))

    def convert_surface_field(self, request):
        from ..surface_uuid import convert
        return convert(self, request, 'mysql')

    @contextmanager
    def profile_change_guard(self):
        """Preserve native sessions, including idle temporary/prepared state."""
        native = isinstance(self.client, MySQLDBAPIClient)
        with self.client._executions.lock if native else nullcontext():
            if self._sessions or (native and (
                    self.client._connections or self.client._session_requests or
                    self.client._native_operations or
                    self.client._uncertain_sessions or any(
                        not token.finished.is_set()
                        for token in self.client._executions.tokens))):
                raise RelationalClientError(
                    'Close MySQL SQL sessions and dedicated native work before '
                    'changing this connection; explicitly finish pending work')
            yield

    def release_for_profile_change(self):
        with self.profile_change_guard():
            self.close()

    def apply_server_operation(self, route, record, operation):
        from ..mysql_server_application import apply_operation
        self._require('administer', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL server application client is unavailable')
        connection = self.client._connect({'route': {**route, 'database': None}})
        try:
            return apply_operation(connection, record, operation)
        finally:
            self.client._discard_failed_session(connection)

    def apply_data_import(self, route, record):
        from ..mysql_data_application import apply_import, verify
        self._require('data_write', 'resource')
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL data client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            result = apply_import(connection, record)
        finally:
            self.client._discard_failed_session(connection)
        if result['state'] == 'committed':
            check = None
            try:
                check = self.client._connect({'route': {**route, 'autocommit': True}})
                observed = verify(check, record['plan'])
                result.update(independent_verification=observed, rediscovery_verified=observed['verified'])
            except Exception as error:
                result.update(rediscovery_verified=False, verification_error_type=type(error).__name__)
            finally:
                if check is not None:
                    self.client._discard_failed_session(check)
        return result

    def apply_schema_review(self, route, record):
        from ..mysql_schema_application import apply_review
        self._require('administer', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL application client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            return apply_review(connection, record)
        finally:
            self.client._discard_failed_session(connection)

    def encode_native_metadata(self, route, metadata):
        from ..mysql_native_encoding import encode_metadata
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL encoding client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            return encode_metadata(connection, metadata)
        finally:
            self.client._discard_failed_session(connection)

    def validate_schema_plan(self, route, plan):
        from ..mysql_schema_validation import validate
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL validation client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            return validate(connection, plan)
        finally:
            self.client._discard_failed_session(connection)

    def capture_server_catalog(self, route, *, spatial_reference_ids=None):
        from .mysql_server_catalog import capture
        self._require('data_read', 'resource')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL catalog client is unavailable')
        connection = self.client._connect({'route': {**route, 'database': None}})
        try:
            return capture(connection, spatial_reference_ids=spatial_reference_ids)
        finally:
            self.client._discard_failed_session(connection)

    def capture_data(self, route, resource_id, *, endpoint_id, target_id, mode='sample', row_limit=100):
        from .mysql_data_capture import capture
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL data client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            return capture(connection, route.get('database'), resource_id, endpoint_id=endpoint_id,
                target_id=target_id, mode=mode, row_limit=row_limit)
        finally:
            self.client._discard_failed_session(connection)

    def capture_catalog(self, route, *, include_system=False):
        """Capture on a dedicated lease, never an interactive session handle."""
        from .mysql_catalog import capture
        self._require('data_read', 'resource')
        if not isinstance(self.client, MySQLDBAPIClient):
            raise RelationalClientError('Native MySQL catalog client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            return capture(connection, route.get('database'), include_system=include_system)
        finally:
            # Even a bounded-read interruption may leave an unread result.
            # Retire this attachment rather than lending it to user work.
            self.client._discard_failed_session(connection)


class MariaDBPilotProvider(NativeEditorProvider, ActualEnginePilotProvider):
    # Browse data (owner direction 2026-11-06).
    _browse_text = browse_builders.mysql_family
    # SQL builder (owner direction 2026-11-08). MariaDB 12.2.2 has no
    # ROLLUP (...) function form and refuses WITH ROLLUP with ORDER BY
    # (error 1221).
    _sql_builder_names = browse_builders.mysql_names
    _sql_builder_dialect = {
        **sql_dialects.MARIADB,
        'text': 'mysql', 'rollup': 'with_rollup',
        'rollup_order_by': 'MariaDB cannot sort a WITH ROLLUP result with '
                           'ORDER BY.'}
    def __init__(self, context, permissions, client):
        super().__init__(context, permissions, client, MARIADB_PROFILE)

    def describe_refusal(self, message):
        """Why a native refusal happened, in MariaDB's vocabulary (Decision 22)."""
        from .mariadb_refusal_codes import describe
        return describe(message)

    def is_native_administrator(self, request):
        """Whether the connected account holds SUPER, on the reader's own session; any failure answers no."""
        try:
            return bool(self.client.describe_administrator(request if isinstance(request, dict) else {}))
        except Exception:
            return False

    def _runtime_version_without_session(self):
        verified = getattr(self.context, 'verified_runtime_version', None)
        if isinstance(verified, str) and verified and MARIADB_PROFILE.accepts_runtime_version(verified):
            return verified
        if getattr(self.context, 'runtime_verification_state', 'unverified') != 'verified':
            return MARIADB_PROFILE.exact_version
        return None

    def _dialect_task_proven(self, task_id, observed_version):
        if isinstance(observed_version, str) and re.match(r'^11\.8\.\d+$', observed_version):
            return task_id == 'visual_admin.system-variable.set_global'
        return False

    def read_visual_admin_rows(self, request):
        if not isinstance(self.client, MariaDBDBAPIClient):
            return super().read_visual_admin_rows(request)
        return surface_row_read.read(self, request, super().read_visual_admin_rows)

    def describe_surface_statement(self, request):
        from ..native_editor import session_access
        from .mariadb_statement_description import describe

        self._require('execute')
        handle = self._editor_session(request)
        with session_access(self.client, handle, 'mariadb'):
            return describe(self.client, handle, request.get('source'))

    def convert_surface_field(self, request):
        from ..surface_uuid import convert
        return convert(self, request, 'mariadb')

    def native_editor_context_action(self, request):
        from .mariadb_editor_context import observe
        from .mariadb_completion import complete
        from ..native_editor import session_access
        self._require('execute')
        handle=self._editor_session(request)
        values={key:value for key,value in request.items() if key not in {'session_id','language_profile'}}
        if (request.get('language_profile')!='mariadb-sql' or set(values)!={'operation','diagnostics_change_confirmed'}
                or values['operation']!='refresh_completion' or values['diagnostics_change_confirmed'] is not True):
            raise RelationalClientError('Explicit original-session diagnostics acknowledgement is required')
        with session_access(self.client,handle,'mariadb'):
            try:context=observe(self.client,handle,include_temporary=True)
            except Exception:
                self.client._uncertain_sessions.add(id(handle))
                return {'outcome':'context_refresh_unavailable','accepted':False,'close_session_required':True,
                    'original_session_commands_attempted':1,'original_session_commands_sent':None,
                    'original_diagnostics_preserved':None,'automatic_retry':False}
            try:
                completed = complete(self.client, handle, source_context=context)
                revisions = getattr(self.client, '_source_revisions', None)
                snapshots = getattr(self.client, '_editor_context_snapshots', None)
                if isinstance(revisions, dict) and isinstance(snapshots, dict):
                    snapshots[id(handle)] = revisions.get(id(handle), 0)
                return {'editor_context': completed}
            except Exception:
                return {'outcome':'context_refresh_unavailable','accepted':False,'close_session_required':False,
                    'original_session_commands_sent':context.get('original_session_commands_sent',1),
                    'original_diagnostics_preserved':False,'automatic_retry':False}

    def native_session_flagsets_action(self, request):
        from .mariadb_flagsets import action
        from ..native_editor import session_access
        self._require('execute')
        self._require('administer')
        if request.get('language_profile') != 'mariadb-sql':
            raise RelationalClientError('Native MariaDB session required')
        handle=self._editor_session(request)
        with session_access(self.client,handle,'mariadb'):
            if request.get('operation') == 'set_session_flags' and callable(getattr(self.client, '_invalidate_editor_context', None)):
                self.client._invalidate_editor_context(handle)
            try:
                return action(handle,{key:value for key,value in request.items()
                    if key not in {'session_id','language_profile'}})
            except RelationalClientError as error:
                if getattr(error, 'native_outcome', None) == 'unknown_outcome':
                    self.client._uncertain_sessions.add(id(handle))
                raise
            except Exception as error:
                self.client._uncertain_sessions.add(id(handle))
                raise RelationalClientError('Native session FLAGSET observation failed; close this session') from None

    def native_session_variables_action(self, request):
        from .mariadb_session_variables import action
        from ..native_editor import session_access
        self._require('execute')
        if request.get('language_profile') != 'mariadb-sql':
            raise RelationalClientError('Native MariaDB session required')
        handle = self._editor_session(request)
        with session_access(self.client, handle, 'mariadb'):
            if request.get('operation') == 'set_session' and callable(getattr(self.client, '_invalidate_editor_context', None)):
                self.client._invalidate_editor_context(handle)
            try:
                return action(handle, {key: value for key, value in request.items()
                    if key not in {'session_id', 'language_profile'}})
            except RelationalClientError as error:
                if getattr(error, 'native_outcome', None) == 'unknown_outcome':
                    self.client._uncertain_sessions.add(id(handle))
                raise
            except Exception:
                self.client._uncertain_sessions.add(id(handle))
                raise RelationalClientError('Native session variable observation failed; close this session') from None

    def backup_stage_action(self, request):
        from .mariadb_backup_stages import action
        self._require('execute')
        self._require('backup_admin')
        if request.get('language_profile') != 'mariadb-sql':
            raise RelationalClientError('Native MariaDB query session required')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB backup-stage client is unavailable')
        handle = self._editor_session(request)
        try:
            return action(self.client, handle, {key: value for key, value in request.items()
                if key not in {'session_id', 'language_profile'}})
        except (ValueError, RelationalClientError):
            raise
        except Exception as error:
            self.client._uncertain_sessions.add(id(handle))
            raise RelationalClientError('Native MariaDB backup-stage workflow failed (' +
                type(error).__name__ + ')') from None

    def apply_server_operation(self, route, record, operation):
        from ..mariadb_server_application import apply_operation
        self._require('administer', 'resource')
        self._require('execute')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB server application client is unavailable')
        connection = self.client._connect({'route': {**route, 'database': None}})
        try:
            return apply_operation(connection, record, operation)
        finally:
            self.client._discard_failed_session(connection)

    def apply_data_import(self, route, record):
        from ..mariadb_data_application import apply_import, verify
        self._require('data_write', 'resource')
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB data client is unavailable')
        connection = self.client._connect({'route': route})
        try:
            result = apply_import(connection, record)
        finally:
            self.client._discard_failed_session(connection)
        if result['state'] == 'committed':
            check = None
            try:
                check = self.client._connect({'route': {**route, 'autocommit': True}})
                observed = verify(check, record['plan'])
                result.update(independent_verification=observed, rediscovery_verified=observed['verified'])
            except Exception as error:
                result.update(rediscovery_verified=False, verification_error_type=type(error).__name__)
            finally:
                if check is not None:
                    self.client._discard_failed_session(check)
        return result

    def validate_schema_plan(self, route, plan):
        from ..mariadb_schema_validation import validate
        self._require('administer', 'resource')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB validation client is unavailable')
        connection = self.client._connect({'route': {**route, 'autocommit': True, 'reconnect': False}})
        try:
            return validate(connection, plan)
        finally:
            self.client._discard_failed_session(connection)

    def apply_schema_review(self, route, record):
        from ..mariadb_schema_application import apply_review
        self._require('administer', 'resource')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB application client is unavailable')
        connection = self.client._connect({'route': {**route, 'autocommit': True, 'reconnect': False}})
        try:
            return apply_review(connection, record)
        finally:
            self.client._discard_failed_session(connection)

    def encode_native_metadata(self, route, metadata):
        from .mariadb_native_encoding import encode_metadata
        self._require('data_read', 'resource')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB encoding client is unavailable')
        connection = self.client._connect({'route': {**route, 'autocommit': True, 'reconnect': False}})
        try:
            return encode_metadata(connection, metadata)
        finally:
            self.client._discard_failed_session(connection)

    def capture_server_catalog(self, route):
        from .mariadb_server_catalog import capture
        self._require('data_read', 'resource')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB server catalog client is unavailable')
        connection = self.client._connect({'route': {**route, 'database': None, 'autocommit': True}})
        try:
            return capture(connection)
        finally:
            self.client._discard_failed_session(connection)

    def capture_data(self, route, resource_id, *, endpoint_id, target_id, expected_server_uid, mode='sample', row_limit=100):
        from .mariadb_data_capture import capture
        self._require('data_read', 'resource')
        self._require('execute')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB data client is unavailable')
        connection = self.client._connect({'route': {**route, 'autocommit': True, 'reconnect': False}})
        try:
            return capture(connection, route.get('database'), resource_id, endpoint_id=endpoint_id,
                target_id=target_id, expected_server_uid=expected_server_uid, mode=mode, row_limit=row_limit)
        finally:
            self.client._discard_failed_session(connection)

    def capture_catalog(self, route, *, include_system=False):
        """Observe native MariaDB metadata on an independently owned lease."""
        from .mariadb_catalog import capture
        self._require('data_read', 'resource')
        if not isinstance(self.client, MariaDBDBAPIClient):
            raise RelationalClientError('Native MariaDB catalog client is unavailable')
        connection = self.client._connect({'route': {**route, 'autocommit': True}})
        try:
            return capture(connection, route.get('database'), include_system=include_system)
        finally:
            self.client._discard_failed_session(connection)


def _route_arguments(route, profile):
    if profile is MYSQL_PROFILE:
        if route.get('auth_plugin') == 'mysql_native_password':
            raise RelationalClientError(
                'MySQL 9.7 does not support mysql_native_password')
        options = mysql_route(route)
        if 'mysql_recovery_binding' in route:
            options['mysql_recovery_binding'] = copy.deepcopy(route['mysql_recovery_binding'])
        if 'use_pure' in route:
            if type(route['use_pure']) is not bool:
                raise RelationalClientError(
                    'MySQL driver mode must be boolean')
            options['use_pure'] = route['use_pure']
        for name in ('allow_local_infile', 'allow_local_infile_in_path'):
            if name in route:
                options[name] = route[name]
        return options
    allowed = {
        'host', 'port', 'user', 'database', 'unix_socket',
        'connection_timeout', 'connect_timeout', 'read_timeout',
        'write_timeout', 'local_infile', 'compress', 'init_command',
        'default_file', 'default_group', 'plugin_dir', 'reconnect',
        'ssl_key', 'ssl_cert', 'ssl_ca', 'ssl_capath', 'ssl_cipher',
        'ssl_crlpath', 'ssl_verify_cert', 'ssl', 'tls_version',
        'autocommit', 'pool_name', 'pool_size', 'pool_reset_connection',
        'pool_validation_interval',
    }
    result = {key: value for key, value in route.items() if key in allowed}
    if profile is MARIADB_PROFILE and 'connection_timeout' in result:
        result['connect_timeout'] = result.pop('connection_timeout')
    if profile is MARIADB_PROFILE and not result.get('ssl') and not any(
            result.get(key) for key in ('ssl_ca', 'ssl_capath', 'ssl_cert', 'ssl_key')):
        # The registration default ssl_verify_cert=True governs TLS routes only;
        # MariaDB Connector/Python treats it as "require TLS" on its own.
        result.pop('ssl_verify_cert', None)
    if result.get('pool_size') and not result.get('pool_name'):
        route_id = str(route.get('route_id') or 'unscoped')
        result['pool_name'] = 'cde_' + hashlib.sha256(
            route_id.encode('utf-8')
        ).hexdigest()[:24]
    return result


def _initialize_connection(connection, route):
    isolation = route.get('transaction_isolation')
    if isolation is None:
        return
    allowed = {
        'READ UNCOMMITTED', 'READ COMMITTED', 'REPEATABLE READ',
        'SERIALIZABLE',
    }
    if isolation not in allowed:
        raise RelationalClientError(
            'MySQL-family transaction isolation is invalid'
        )
    cursor = connection.cursor()
    try:
        cursor.execute(
            f'SET SESSION TRANSACTION ISOLATION LEVEL {isolation}'
        )
    finally:
        cursor.close()


def _initialize_mysql_connection(connection, route):
    _initialize_connection(connection, route)
    # Connector/Python's post-connection initialization ignores empty strings.
    # Clearing sql_mode explicitly differs from preserving server defaults.
    if route.get('sql_mode') == '':
        connection.sql_mode = ''


def _version(row):
    value = str(row[0]).strip() if row else ''
    match = re.match(r'^(\d+\.\d+\.\d+)', value)
    if match is None:
        raise RelationalClientError(
            'MySQL-family profile version is unavailable'
        )
    return match.group(1)


def _resources(connection, request, profile=MYSQL_PROFILE):
    cursor = connection.cursor()
    try:
        generation = str(request.get('capability_generation') or 'current')
        route = request.get('route') if isinstance(request, dict) else None
        selected_database = route.get('database') if isinstance(
            route, dict
        ) else None
        selected_database = selected_database if isinstance(selected_database, str) and selected_database else None
        resources = {}
        catalog_failures = []
        catalog_unavailable = []
        system_databases = {'information_schema', 'mysql',
                            'performance_schema', 'sys'}

        def catalog_source(source):
            if selected_database not in system_databases:
                return source
            # Keep endpoint scans bounded, but never exclude the system
            # database the user explicitly selected in the navigator.
            return re.sub(
                r"(?:WHERE|AND) (?:TABLE|TRIGGER|ROUTINE|EVENT|LIBRARY)_SCHEMA "
                r"NOT IN \('information_schema', 'mysql', "
                r"'performance_schema', 'sys'\) ", '', source)

        def record_failure(source, error):
            code = getattr(error, 'errno', None)
            server_native = resources.get('server:' + profile.engine_name, {}).get('native', {})
            if (profile is MARIADB_PROFILE and source == 'SHOW BINARY LOGS' and
                    code == 1381 and server_native.get('log_bin') in (0, False, '0', 'OFF')):
                catalog_unavailable.append({'feature': 'binary-log',
                    'state': 'disabled', 'native_error_code': 1381,
                    'sqlstate': getattr(error, 'sqlstate', None)})
                return
            # Name the catalog table the query read, so a consumer can tell which part of the
            # inventory is missing (never the query text, which may carry identifiers).
            named = re.search(r'(?i)\bFROM\s+((?:mysql|information_schema|performance_schema|sys)\.\w+)', source)
            catalog_failures.append({
                'query_sha256': hashlib.sha256(source.encode()).hexdigest(),
                **({'catalog_object': named.group(1).lower()} if named else {}),
                'error_code': None if code is None else str(code),
                'sqlstate': getattr(error, 'sqlstate', None),
                'category': ('permission_denied' if code in {1142, 1227}
                             else 'query_failed'),
            })

        def resource_key(kind, path, name):
            parts = [kind, *map(str, path), str(name)]
            # Retain established uncomplicated IDs and avoid delimiter collisions.
            return (profile.engine_id + '-resource:' + json.dumps(parts, ensure_ascii=False, separators=(',', ':'))
                    if any(':' in part for part in parts)
                    else ':'.join(parts))

        def add(kind, path, name, native=None, *, identity=None):
            path = [str(item) for item in path]
            name = str(name)
            resource_id = identity or resource_key(kind, path, name)
            resource = resources.setdefault(resource_id, {
                'resource_id': resource_id,
                'resource_kind': kind,
                'display_name': name,
                'display_path': [*path, name],
                'authority_path': [*path, kind, name],
                'generation': generation,
            })
            if native:
                resource.setdefault('native', {}).update(native)
            if kind in {'user', 'role', 'tablespace', 'logfile-group', 'ndb-node', 'plugin', 'available-plugin', 'component',
                    'loadable-function', 'resource-group', 'system-variable', 'session', 'metric',
                    'character-set', 'collation', 'storage-engine', 'replication-channel',
                    'group-replication', 'group-replication-member', 'server-link', 'spatial-reference-system', 'lock', 'lock-wait',
                    'binary-log', 'binary-log-status', 'binary-log-event', 'general-log-entry',
                    'slow-query', 'log-configuration', 'tls-configuration', 'server-status'}:
                resource.setdefault('native', {})['navigator_scope'] = 'server'
            if (path and path[0] in system_databases) or (
                    kind == 'database' and name in system_databases):
                resource.setdefault('native', {})['system_object'] = True

        def optional(source, parameters=()):
            try:
                if parameters:
                    cursor.execute(catalog_source(source), parameters)
                else:
                    cursor.execute(catalog_source(source))
                return cursor.fetchall()
            except Exception as error:
                record_failure(source, error)
                return []

        def normalized(value):
            if value is None or isinstance(value, (str, int, float, bool)):
                return value
            if isinstance(value, (bytes, bytearray, memoryview)):
                return bytes(value).hex()
            return str(value)

        def optional_records(source, parameters=None):
            try:
                if parameters is None:
                    cursor.execute(catalog_source(source))
                else:
                    cursor.execute(catalog_source(source), parameters)
                names = tuple(str(item[0]).lower() for item in (
                    cursor.description or ()
                ))
                return [
                    {
                        name: normalized(row[index])
                        for index, name in enumerate(names)
                    }
                    for row in cursor.fetchall()
                ]
            except Exception as error:
                record_failure(source, error)
                return []

        if profile is MYSQL_PROFILE:
            server_observation = optional(
                'SELECT VERSION(), @@hostname, @@port, @@server_uuid, '
                '@@version_comment, @@version_compile_machine, '
                '@@version_compile_os, @@lower_case_table_names, '
                '@@default_storage_engine, @@transaction_isolation, '
                'CURRENT_USER(), USER(), @@sql_mode'
            )
            server_names = (
                'version', 'hostname', 'port', 'server_uuid',
                'version_comment', 'version_compile_machine',
                'version_compile_os', 'lower_case_table_names',
                'default_storage_engine', 'transaction_isolation',
                'current_user', 'session_user', 'sql_mode',
            )
        else:
            server_observation = optional(
                'SELECT VERSION(), @@hostname, @@port, @@server_id, '
                '@@version_comment, '
                '@@version_compile_machine, @@version_compile_os, '
                '@@lower_case_table_names, @@default_storage_engine, '
                '@@tx_isolation, CURRENT_USER(), USER(), @@sql_mode, '
                '@@character_set_server, @@collation_server, @@log_bin, '
                '@@binlog_format, @@gtid_strict_mode, '
                '(SELECT VARIABLE_VALUE FROM information_schema.GLOBAL_VARIABLES '
                "WHERE VARIABLE_NAME='WSREP_ON'), "
                '@@max_connections, @@server_uid'
            )
            server_names = (
                'version', 'hostname', 'port', 'server_id', 'version_comment',
                'version_compile_machine', 'version_compile_os',
                'lower_case_table_names', 'default_storage_engine',
                'tx_isolation', 'current_user', 'session_user', 'sql_mode',
                'character_set_server', 'collation_server', 'log_bin',
                'binlog_format', 'gtid_strict_mode', 'wsrep_on',
                'max_connections', 'server_uid',
            )
        add('server', [], profile.engine_name, (
            dict(zip(server_names, server_observation[0]))
            if server_observation else {
                'observation_error': 'server_properties_unavailable',
            }
        ))
        schema_source = (
            'SELECT SCHEMA_NAME, DEFAULT_CHARACTER_SET_NAME, '
            'DEFAULT_COLLATION_NAME, DEFAULT_ENCRYPTION '
            'FROM information_schema.SCHEMATA ORDER BY SCHEMA_NAME'
            if profile is MYSQL_PROFILE else
            'SELECT SCHEMA_NAME, DEFAULT_CHARACTER_SET_NAME, '
            'DEFAULT_COLLATION_NAME, SCHEMA_COMMENT '
            'FROM information_schema.SCHEMATA '
            'ORDER BY SCHEMA_NAME'
        )
        for row in optional(schema_source):
            native = {
                'default_character_set': row[1],
                'default_collation': row[2],
            }
            if profile is MYSQL_PROFILE:
                native['default_encryption'] = row[3]
                # MySQL reports READ ONLY in a trailing SHOW CREATE comment,
                # not in I_S.SCHEMATA. Absence after a successful native read
                # means OFF; an unavailable read must never become OFF.
                definition = optional('SHOW CREATE DATABASE ' + '`' + str(row[0]).replace('`', '``') + '`')
                if (len(definition) == 1 and len(definition[0]) >= 2 and
                        isinstance(definition[0][1], str) and
                        definition[0][1].startswith('CREATE DATABASE ')):
                    native['definition'] = definition[0][1]
                    native['read_only'] = ('ON' if definition[0][1].rstrip().endswith(' /* READ ONLY = 1 */') else 'OFF')
                    native['database_options_state'] = 'observed'
                else:
                    native['database_options_state'] = 'unavailable'
            else:
                native['schema_comment'] = row[3]
            add('database', [], row[0], native)
        table_facts = {}
        if profile is MYSQL_PROFILE:
            # The options a table was given, for re-opening it in the table form.
            from .mysql_table_options import catalog_options
            for row in optional(
                'SELECT t.TABLE_SCHEMA, t.TABLE_NAME, t.ENGINE, t.TABLE_COLLATION, c.CHARACTER_SET_NAME, '
                't.TABLE_COMMENT, t.CREATE_OPTIONS, CAST(t.CREATE_TIME AS CHAR) FROM information_schema.TABLES t '
                'LEFT JOIN information_schema.COLLATIONS c ON c.COLLATION_NAME = t.TABLE_COLLATION '
                "WHERE t.TABLE_TYPE = 'BASE TABLE' AND t.TABLE_SCHEMA NOT IN ('information_schema', 'mysql', "
                "'performance_schema', 'sys')"
            ):
                table_facts[(str(row[0]), str(row[1]))] = {
                    'engine': row[2], 'table_collation': row[3], 'table_character_set': row[4],
                    'table_comment': row[5], 'table_options': catalog_options(row[6]),
                    **(({'create_time': str(row[7])} if len(row) > 7 and row[7] is not None else {}))}
        cursor.execute(catalog_source(
            'SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE '
            'FROM information_schema.TABLES '
            "WHERE TABLE_SCHEMA NOT IN ('information_schema', 'mysql', "
            "'performance_schema', 'sys') "
            'ORDER BY TABLE_SCHEMA, TABLE_NAME'
        ))
        raw_table_rows = cursor.fetchall()
        mariadb_temp_pairs = set()
        mariadb_base_pairs = set()
        if profile is MARIADB_PROFILE:
            for s_raw, n_raw, t_raw in raw_table_rows:
                t_up = str(t_raw).upper()
                if t_up == 'TEMPORARY':
                    mariadb_temp_pairs.add((str(s_raw), str(n_raw)))
                elif t_up == 'BASE TABLE':
                    mariadb_base_pairs.add((str(s_raw), str(n_raw)))
        peer_ddl_map = request.get('_committed_peer_ddl') if isinstance(request, dict) else None
        for schema_name, object_name, object_type in raw_table_rows:
            schema_name = str(schema_name)
            add('database', [], schema_name)
            object_type = str(object_type).upper()
            escaped_schema = schema_name.replace('`', '``')
            escaped_name = str(object_name).replace('`', '``')
            if object_type == 'TEMPORARY' and profile is MARIADB_PROFILE:
                from .mariadb_temporary_tables import (
                    temporary_column_resource_id,
                    temporary_table_resource_id,
                )
                definition = optional(f'SHOW CREATE TABLE `{escaped_schema}`.`{escaped_name}`')
                temp_ddl = str(definition[0][1]) if definition else ''
                shadows_base = (schema_name, str(object_name)) in mariadb_base_pairs
                temp_id = temporary_table_resource_id(schema_name, object_name)
                temp_native = {
                    'table_type': 'TEMPORARY',
                    'temporary': True,
                    'authority_scope': 'retained-session',
                    'shadows_base_table': shadows_base,
                    **({'shadowed_base_resource_id': resource_key('table', [schema_name], object_name)} if shadows_base else {}),
                    **({'ddl': temp_ddl} if temp_ddl else {}),
                    'administration': {
                        'allowed_operations': ['inspect', 'drop_temporary', 'insert', 'update', 'delete'],
                    },
                }
                add('table', [schema_name], object_name, temp_native, identity=temp_id)
                for col_row in optional(f'SHOW FULL COLUMNS FROM `{escaped_schema}`.`{escaped_name}`'):
                    col_name = str(col_row[0])
                    col_extra = str(col_row[6] or '')
                    add(
                        'column',
                        [schema_name, object_name],
                        col_name,
                        {
                            'temporary': True,
                            'authority_scope': 'retained-session',
                            'navigator_parent_resource_id': temp_id,
                            'details': [
                                None if item is None else str(item)
                                for item in (col_row[1], col_row[3], col_row[5])
                            ],
                            'extra': col_extra,
                            'comment': str(col_row[8] or '') if len(col_row) > 8 else '',
                        },
                        identity=temporary_column_resource_id(schema_name, object_name, col_name),
                    )
                continue
            create_source = ''
            is_shadowed_mariadb_base = (
                profile is MARIADB_PROFILE
                and object_type == 'BASE TABLE'
                and (schema_name, str(object_name)) in mariadb_temp_pairs
            )
            if object_type == 'SEQUENCE' and profile is MARIADB_PROFILE:
                kind = 'sequence'
                definition = optional(
                    f'SHOW CREATE SEQUENCE `{escaped_schema}`.'
                    f'`{escaped_name}`'
                )
                create_source = (
                    str(definition[0][1]) if definition else ''
                )
                seq_state_rows = optional(
                    f'SELECT next_not_cached_value, cycle_count FROM `{escaped_schema}`.`{escaped_name}`'
                )
                seq_comment_rows = optional(
                    'SELECT TABLE_COMMENT FROM information_schema.TABLES '
                    'WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s',
                    (schema_name, str(object_name)),
                )
            elif object_type == 'VIEW' and profile is MYSQL_PROFILE:
                definition = optional(
                    f'SHOW CREATE VIEW `{escaped_schema}`.`{escaped_name}`'
                )
                create_source = (
                    str(definition[0][1]) if definition else ''
                )
                from ..mysql_view_identity import HEADER as view_header
                matched = view_header.match(create_source)
                kind = 'materialized-view' if matched and matched['materialized'] else 'view'
            elif is_shadowed_mariadb_base:
                kind = 'table'
                if isinstance(peer_ddl_map, dict):
                    create_source = str(peer_ddl_map.get((schema_name, str(object_name))) or '')
            else:
                kind = 'view' if 'VIEW' in object_type else 'table'
                show_kind = 'VIEW' if kind == 'view' else 'TABLE'
                if object_type == 'SYSTEM VIEW':
                    # SYSTEM VIEWs include dictionary views and temporary
                    # native tables. SHOW CREATE TABLE supports both;
                    # SHOW CREATE VIEW fails with 1347 on the native tables.
                    show_kind = 'TABLE'
                definition = optional(
                    f'SHOW CREATE {show_kind} `{escaped_schema}`.'
                    f'`{escaped_name}`'
                )
                create_source = (
                    str(definition[0][1]) if definition else ''
                )
            native = {'table_type': object_type}
            if is_shadowed_mariadb_base:
                from .mariadb_temporary_tables import temporary_table_resource_id
                native.update(
                    authority_scope='committed-catalog',
                    shadowed_by_session_temporary=True,
                    shadowing_temporary_resource_id=temporary_table_resource_id(schema_name, object_name),
                )
            if create_source:
                native['ddl'] = create_source
            if kind == 'sequence' and profile is MARIADB_PROFILE:
                if seq_state_rows:
                    native['current_value'] = str(seq_state_rows[0][0])
                    native['cycle_count'] = int(seq_state_rows[0][1] or 0)
                if seq_comment_rows and seq_comment_rows[0][0]:
                    native['comment'] = str(seq_comment_rows[0][0])
            if kind == 'table' and (schema_name, str(object_name)) in table_facts:
                from .mysql_table_options import ddl_options
                facts = table_facts[(schema_name, str(object_name))]
                native.update(facts, table_options={**facts['table_options'], **ddl_options(create_source)})
            if kind in ('view', 'materialized-view') and profile is MYSQL_PROFILE:
                from ..mysql_view_identity import declared_aliases
                native['view_aliases'] = declared_aliases(create_source)
                facts = optional('SELECT VIEW_DEFINITION,CHECK_OPTION,DEFINER,SECURITY_TYPE,IS_UPDATABLE '
                                 'FROM information_schema.VIEWS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s',
                                 (schema_name, object_name))
                if facts:
                    row = facts[0]
                    native.update(view_definition=row[0], check_option=row[1],
                                  definer=row[2], sql_security=row[3], is_updatable=row[4])
                    user, separator, host = str(row[2]).rpartition('@')
                    if separator:
                        native.update(definer_user=user, definer_host=host)
                algorithm = re.match(r'CREATE\s+ALGORITHM\s*=\s*(UNDEFINED|MERGE|TEMPTABLE)\b', create_source, re.I)
                if algorithm:
                    native['algorithm'] = algorithm.group(1).upper()
                output_columns = optional('SELECT COLUMN_NAME FROM information_schema.COLUMNS '
                                          'WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION',
                                          (schema_name, object_name))
                if output_columns:
                    native['view_columns'] = [str(row[0]) for row in output_columns]
            add(kind, [schema_name], object_name, native)
        queries = (
            ('column', 'SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, '
             'COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT '
             "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA NOT IN "
             "('information_schema', 'mysql', 'performance_schema', 'sys') "
             'ORDER BY 1, 2, '
             'ORDINAL_POSITION'),
            ('index', 'SELECT DISTINCT TABLE_SCHEMA, TABLE_NAME, INDEX_NAME, '
             'NON_UNIQUE, INDEX_TYPE FROM information_schema.STATISTICS '
             "WHERE TABLE_SCHEMA NOT IN ('information_schema', 'mysql', "
             "'performance_schema', 'sys') "
             'ORDER BY 1, 2, 3'),
            ('constraint', 'SELECT TABLE_SCHEMA, TABLE_NAME, '
             'CONSTRAINT_NAME, CONSTRAINT_TYPE FROM information_schema.'
             "TABLE_CONSTRAINTS WHERE TABLE_SCHEMA NOT IN "
             "('information_schema', 'mysql', 'performance_schema', 'sys') "
             'ORDER BY 1, 2, 3'),
            ('trigger', 'SELECT TRIGGER_SCHEMA, EVENT_OBJECT_TABLE, '
             'TRIGGER_NAME, ACTION_TIMING, EVENT_MANIPULATION '
             "FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA NOT IN "
             "('information_schema', 'mysql', 'performance_schema', 'sys') "
             'ORDER BY 1, 2, 3'),
            ('partition', 'SELECT TABLE_SCHEMA, TABLE_NAME, PARTITION_NAME, '
             'PARTITION_METHOD, PARTITION_EXPRESSION FROM information_schema.'
             "PARTITIONS WHERE PARTITION_NAME IS NOT NULL AND TABLE_SCHEMA "
             "NOT IN ('information_schema', 'mysql', 'performance_schema', "
             "'sys') ORDER BY 1, 2, 3"),
        )
        for kind, source in queries:
            for row in optional(source):
                schema_name, parent, name, *detail = row
                add(kind, [schema_name, parent], name, {
                    'details': [
                        None if item is None else str(item)
                        for item in detail
                    ],
                })
        if profile is MYSQL_PROFILE:
            from .column_masking import policy_clauses
            from .mysql_catalog import _value as column_value
            mode = resources.get('server:MySQL', {}).get('native', {}).get('sql_mode')
            column_policy_cache = {}
            for record in optional_records(
                    'SELECT *,CAST(SQL_MODE AS CHAR) AS SQL_MODE FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA NOT IN '
                    "('information_schema','mysql','performance_schema','sys') ORDER BY TRIGGER_SCHEMA,EVENT_OBJECT_TABLE,ACTION_ORDER,TRIGGER_NAME"):
                add('trigger', [record['trigger_schema'], record['event_object_table']], record['trigger_name'], {
                    **record, 'timing': record['action_timing'], 'event': record['event_manipulation'],
                    'table': [record['event_object_schema'], record['event_object_table']],
                    'administration': {'allowed_operations': ['inspect', 'create', 'drop']}})
            column_records = optional_records('SELECT * FROM information_schema.COLUMNS WHERE TABLE_SCHEMA NOT IN '
                    "('information_schema', 'mysql', 'performance_schema', 'sys') ORDER BY TABLE_SCHEMA,TABLE_NAME,ORDINAL_POSITION")
            for record in column_records:
                schema, table, column = (record.get(key) for key in ('table_schema', 'table_name', 'column_name'))
                if not all(isinstance(value, str) for value in (schema, table, column)):
                    continue
                key = resource_key('column', [schema, table], column)
                if key not in resources:
                    continue
                facts = {key: column_value(value) for key, value in record.items()}
                value = resources[key].setdefault('native', {})
                value['catalog_metadata'] = facts
                value['extra'] = facts.get('extra')
                from .mysql_table_options import default_sql
                value['default_sql'] = default_sql(facts.get('column_default'), facts.get('data_type'),
                                                   facts.get('extra'), mode)
                # The type as the Columns grid's type text declares it (AUTO_INCREMENT is in extra).
                value['type_sql'] = str(facts.get('column_type')) + (
                    ' AUTO_INCREMENT' if 'auto_increment' in str(facts.get('extra') or '').lower() else '')
                table_resource = resources.get(resource_key('table', [schema], table), {})
                ddl = table_resource.get('native', {}).get('ddl')
                try:
                    if not isinstance(mode, str) or not isinstance(ddl, str):
                        raise ValueError('Native table definition context unavailable')
                    if (schema, table) not in column_policy_cache:
                        column_policy_cache[schema, table] = policy_clauses(ddl, mode)
                    policy = column_policy_cache[schema, table][column]
                    if bool(policy['name']) != ('MASKING POLICY' in str(facts.get('extra', '')).upper()):
                        raise ValueError('Native column declaration and facts disagree')
                    value['masking_policy'] = {'name': policy['name'], 'available': True}
                except (ValueError, KeyError):
                    value['masking_policy'] = {'name': None, 'available': False,
                        'reason': 'Exact native column declaration unavailable'}
            indexes = {}
            for record in optional_records(
                'SELECT * FROM information_schema.STATISTICS WHERE TABLE_SCHEMA NOT IN '
                "('information_schema','mysql','performance_schema','sys') ORDER BY TABLE_SCHEMA,TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX"
            ):
                key = (record['table_schema'], record['table_name'], record['index_name'])
                indexes.setdefault(key, []).append(record)
            for (database, table, name), parts in indexes.items():
                native = {key: value for key, value in parts[0].items() if key not in {'table_schema', 'table_name'}}
                native['key_parts'] = parts
                native['visible'] = None if parts[0].get('is_visible') is None else parts[0]['is_visible'] == 'YES'
                native['visibility'] = None if native['visible'] is None else 'VISIBLE' if native['visible'] else 'INVISIBLE'
                native['unique'] = parts[0]['non_unique'] == 0
                native['index_kind'] = {'FULLTEXT': 'FULLTEXT', 'SPATIAL': 'SPATIAL', 'RTREE': 'SPATIAL'}.get(parts[0]['index_type'], 'NORMAL')
                native['method'] = parts[0]['index_type'] if parts[0]['index_type'] in {'BTREE', 'HASH'} else 'DEFAULT'
                native['definition_parts'] = [{
                    **({'name': row['column_name']} if row.get('column_name') is not None else {'expression': row.get('expression')}),
                    **({'prefix_length': row['sub_part']} if row.get('sub_part') is not None else {}),
                    'direction': {'A': 'ASC', 'D': 'DESC'}.get(row.get('collation'), 'DEFAULT'),
                } for row in parts]
                native['administration'] = {'allowed_operations': ['inspect', 'drop'] if name.upper() == 'PRIMARY' else (
                    ['inspect', 'drop', 'alter', 'rename', 'visibility'] if profile is MYSQL_PROFILE else ['inspect', 'drop', 'rename', 'visibility'])}
                add('index', [database, table], name, native)
            parameter_failures = len(catalog_failures)
            parameter_rows = optional_records(
                'SELECT * FROM information_schema.PARAMETERS WHERE SPECIFIC_SCHEMA NOT IN '
                "('information_schema','mysql','performance_schema','sys') ORDER BY SPECIFIC_SCHEMA,SPECIFIC_NAME,ORDINAL_POSITION")
            parameters_observed = len(catalog_failures) == parameter_failures
            routine_parameters = {}
            for row in parameter_rows:
                routine_parameters.setdefault((row['specific_schema'], row['specific_name'], row['routine_type']), []).append(row)
            for record in optional_records(
                'SELECT ROUTINE_SCHEMA, ROUTINE_NAME, ROUTINE_TYPE, SECURITY_TYPE, SQL_DATA_ACCESS, ROUTINE_COMMENT, IS_DETERMINISTIC,ROUTINE_DEFINITION,DEFINER,DTD_IDENTIFIER,CAST(SQL_MODE AS CHAR) AS SQL_MODE,CHARACTER_SET_CLIENT,COLLATION_CONNECTION,DATABASE_COLLATION '
                'FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA NOT IN '
                "('information_schema','mysql','performance_schema','sys') ORDER BY 1,2"
            ):
                native = {key: value for key, value in record.items() if key not in {'routine_schema', 'routine_name', 'routine_type'}}
                native['routine_definition_state'] = 'visible' if record.get('routine_definition') is not None else 'unavailable'
                native['parameter_catalog_state'] = 'observed' if parameters_observed else 'unavailable'
                if parameters_observed:
                    rows = routine_parameters.get((record['routine_schema'], record['routine_name'], record['routine_type']), [])
                    native['parameters'] = rows
                    native['parameter_records'] = [{'name': row['parameter_name'], 'mode': row['parameter_mode'] or 'IN',
                        'type': row['dtd_identifier'],
                        **({'character_set': row['character_set_name']} if row.get('character_set_name') else {}),
                        **({'collation': row['collation_name']} if row.get('collation_name') else {})}
                        for row in rows if row['ordinal_position'] != 0]
                    if record['routine_type'] == 'FUNCTION':
                        native['returns'] = next((row['dtd_identifier'] for row in rows if row['ordinal_position'] == 0), None)
                add(record['routine_type'].lower(), [record['routine_schema']], record['routine_name'], native)
            # Key columns, references, actions and check expressions, for re-opening a table.
            constraint_facts = {}
            for record in optional_records(
                'SELECT TABLE_SCHEMA,TABLE_NAME,CONSTRAINT_NAME,COLUMN_NAME,REFERENCED_TABLE_SCHEMA,'
                'REFERENCED_TABLE_NAME,REFERENCED_COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE '
                "WHERE TABLE_SCHEMA NOT IN ('information_schema','mysql','performance_schema','sys') "
                'ORDER BY TABLE_SCHEMA,TABLE_NAME,CONSTRAINT_NAME,ORDINAL_POSITION'
            ):
                facts = constraint_facts.setdefault(
                    (record['table_schema'], record['table_name'], record['constraint_name']), {'columns': []})
                facts['columns'].append(record['column_name'])
                if record['referenced_table_name'] is not None:
                    facts['referenced_table'] = record['referenced_table_schema'] + '.' + record['referenced_table_name']
                    facts.setdefault('referenced_columns', []).append(record['referenced_column_name'])
            for record in optional_records(
                'SELECT CONSTRAINT_SCHEMA,TABLE_NAME,CONSTRAINT_NAME,UPDATE_RULE,DELETE_RULE '
                'FROM information_schema.REFERENTIAL_CONSTRAINTS '
                "WHERE CONSTRAINT_SCHEMA NOT IN ('information_schema','mysql','performance_schema','sys')"
            ):
                constraint_facts.setdefault((record['constraint_schema'], record['table_name'], record['constraint_name']),
                                            {}).update(on_update=record['update_rule'], on_delete=record['delete_rule'])
            check_clauses = {(record['constraint_schema'], record['constraint_name']): record['check_clause']
                             for record in optional_records(
                                 'SELECT CONSTRAINT_SCHEMA,CONSTRAINT_NAME,CHECK_CLAUSE FROM information_schema.CHECK_CONSTRAINTS '
                                 "WHERE CONSTRAINT_SCHEMA NOT IN ('information_schema','mysql','performance_schema','sys')")}
            constraint_records = optional_records(
                'SELECT TABLE_SCHEMA,TABLE_NAME,CONSTRAINT_NAME,CONSTRAINT_TYPE,ENFORCED '
                'FROM information_schema.TABLE_CONSTRAINTS '
                "WHERE TABLE_SCHEMA NOT IN ('information_schema','mysql','performance_schema','sys') "
                'ORDER BY TABLE_SCHEMA,TABLE_NAME,CONSTRAINT_NAME'
            )
            for record in constraint_records:
                native = {**record, 'enforcement': 'ENFORCED' if record['enforced'] == 'YES' else 'NOT ENFORCED', 'administration': {'allowed_operations':
                    ['inspect', 'create', 'drop'] + (['enforcement'] if record['constraint_type'] == 'CHECK' else [])}}
                native.update(constraint_facts.get((record['table_schema'], record['table_name'], record['constraint_name']), {}))
                if record['constraint_type'] == 'CHECK':
                    check = check_clauses.get((record['table_schema'], record['constraint_name']))
                    if check is not None:
                        native['check_clause'] = check
                add('constraint', [record['table_schema'], record['table_name']], record['constraint_name'], native)
            from .mysql_xcollections import KIND as xcollection_kind, discover_collections_from_rows
            srv_uuid_val = resources.get('server:MySQL', {}).get('native', {}).get('server_uuid')
            for coll in discover_collections_from_rows(column_records, constraint_records):
                add(xcollection_kind, [coll['schema']], coll['name'], {
                    **coll,
                    **({'server_uuid': srv_uuid_val} if srv_uuid_val else {}),
                })
            for record in optional_records(
                'SELECT p.TABLE_SCHEMA, p.TABLE_NAME, p.PARTITION_NAME, p.PARTITION_METHOD, p.PARTITION_EXPRESSION, '
                'p.PARTITION_ORDINAL_POSITION, p.PARTITION_DESCRIPTION, p.TABLE_ROWS, p.DATA_LENGTH, p.INDEX_LENGTH, '
                't.ENGINE, p.TABLESPACE_NAME, p.SUBPARTITION_NAME, p.SUBPARTITION_METHOD, p.SUBPARTITION_EXPRESSION '
                'FROM information_schema.PARTITIONS p JOIN information_schema.TABLES t '
                'ON t.TABLE_SCHEMA=p.TABLE_SCHEMA AND t.TABLE_NAME=p.TABLE_NAME WHERE p.PARTITION_NAME IS NOT NULL '
                "AND p.TABLE_SCHEMA NOT IN ('information_schema','mysql','performance_schema','sys') "
                'ORDER BY p.TABLE_SCHEMA,p.TABLE_NAME,p.PARTITION_ORDINAL_POSITION,p.SUBPARTITION_ORDINAL_POSITION'
            ):
                add('partition', [record['table_schema'], record['table_name']], record['partition_name'], {
                    key: value for key, value in record.items() if not key.startswith('subpartition_')})
                if record.get('subpartition_name'):
                    partition = resources[resource_key('partition',[record['table_schema'],record['table_name']],record['partition_name'])]
                    partition['native'].setdefault('subpartitions', []).append({key:value for key,value in record.items() if key.startswith('subpartition_')})
            for resource in resources.values():
                if resource['resource_kind'] != 'partition':
                    continue
                native = resource['native']
                allowed = ['inspect']
                if native.get('engine') == 'InnoDB':
                    allowed += ['analyze', 'check', 'optimize', 'rebuild', 'truncate']
                    if native.get('partition_method') in {'RANGE', 'RANGE COLUMNS', 'LIST', 'LIST COLUMNS'}:
                        allowed += ['drop', 'reorganize']
                    if not native.get('subpartitions'):
                        allowed += ['exchange']
                native['administration'] = {'allowed_operations': allowed}
        for schema_name, name, routine_type, data_type in optional(
            'SELECT ROUTINE_SCHEMA, ROUTINE_NAME, ROUTINE_TYPE, DATA_TYPE '
            "FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA NOT IN "
            "('information_schema', 'mysql', 'performance_schema', 'sys') "
            'ORDER BY 1, 2'
        ):
            kind = str(routine_type).lower()
            if kind in {'package', 'package body'} and (
                profile is MARIADB_PROFILE
            ):
                from .mariadb_catalog import identifier as quote_package
                part = 'package_body' if kind == 'package body' else 'package_specification'
                native = {'routine_type': 'PACKAGE', part: {
                    'routine_type': str(routine_type).upper(), 'data_type': data_type,
                    'show_create': optional_records('SHOW CREATE ' + str(routine_type).upper() + ' ' +
                        quote_package(schema_name) + '.' + quote_package(name))}}
                add('package', [schema_name], name, native)
                continue
            if kind not in {'procedure', 'function'}:
                continue
            add(kind, [schema_name], name, {'data_type': data_type})
        for schema_name, name, status, event_type in optional(
            'SELECT EVENT_SCHEMA, EVENT_NAME, STATUS, EVENT_TYPE '
            "FROM information_schema.EVENTS WHERE EVENT_SCHEMA NOT IN "
            "('information_schema', 'mysql', 'performance_schema', 'sys') "
            'ORDER BY 1, 2'
        ):
            add('event', [schema_name], name, {
                'status': status, 'event_type': event_type,
            })
        if profile is MYSQL_PROFILE:
            from .mysql_catalog import identifier as quote_event_identifier
            for record in optional_records("SELECT * FROM information_schema.EVENTS WHERE EVENT_SCHEMA NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys') ORDER BY EVENT_SCHEMA,EVENT_NAME"):
                record['show_create']=optional_records('SHOW CREATE EVENT '+quote_event_identifier(record['event_schema'])+'.'+quote_event_identifier(record['event_name']))
                from ..mysql_events import schedule_from_show_create
                created=(record['show_create'] or [{}])[0].get('create event')
                if schedule_from_show_create(created):record['schedule']=schedule_from_show_create(created)
                add('event',[record['event_schema']],record['event_name'],record)
        roles = set()
        if profile is MYSQL_PROFILE:
            # MySQL stores role membership with the role on the FROM side.
            # The TO side is the user (or role) receiving that role.
            for user, host in optional(
                'SELECT DISTINCT FROM_USER, FROM_HOST FROM mysql.role_edges '
                'ORDER BY 1, 2'
            ):
                roles.add((str(user), str(host)))
                add('role', [], f'{user}@{host}', {
                    'user': str(user), 'host': str(host),
                }, identity=('mysql-role:' + json.dumps([str(user), str(host)], ensure_ascii=False, separators=(',', ':'))
                    if '@' in str(user) or '@' in str(host) else None))
            accounts = optional(
                'SELECT User, Host, account_locked FROM mysql.user '
                'ORDER BY 1, 2'
            )
        else:
            accounts = optional(
                'SELECT User, Host, is_role, plugin, password_expired, '
                'default_role, max_questions, max_updates, max_connections, '
                'max_user_connections, max_statement_time, ssl_type, '
                'ssl_cipher, x509_issuer, x509_subject FROM mysql.user '
                'ORDER BY 1, 2'
            )
            locked_accounts = {}
            for user, host, locked in optional(
                    "SELECT User, Host, COALESCE(JSON_VALUE(Priv,'$.account_locked'),'false') IN ('true','1') FROM mysql.global_priv"):
                locked_accounts[(str(user), str(host))] = bool(locked)
            for row in accounts:
                user, host, is_role = row[:3]
                if str(is_role).upper() == 'Y':
                    roles.add((str(user), str(host)))
                    add('role', [], str(user), {
                        'user': str(user), 'host': str(host),
                        'default_role': row[5],
                    })
        for row in accounts:
            user, host, account_state = row[:3]
            if profile is MYSQL_PROFILE and str(user):
                # MySQL grants roles from ordinary named account identities;
                # CREATE ROLE is not a persisted origin/type discriminator.
                # Include unused role-capable accounts so a freshly created
                # empty role remains available for native membership actions.
                add('role', [], f'{user}@{host}', {
                    'user': str(user), 'host': str(host), 'account_locked': str(account_state),
                    'role_usage_observed': (str(user), str(host)) in roles,
                    'named_account_role_alias': True, 'create_origin_not_attested': True,
                }, identity=('mysql-role:'+json.dumps([str(user),str(host)],ensure_ascii=False,separators=(',',':'))
                             if '@' in str(user) or '@' in str(host) else None))
            if profile is MYSQL_PROFILE or (str(user), str(host)) not in roles:
                if profile is MYSQL_PROFILE:
                    native = {'account_locked': str(account_state), 'user': str(user), 'host': str(host),
                              'role_usage_observed': (str(user), str(host)) in roles}
                else:
                    native = {
                        'user': str(user), 'host': str(host),
                        'is_role': str(account_state),
                        'authentication_plugin': row[3],
                        'password_expired': row[4],
                        'default_role': row[5],
                        'max_queries_per_hour': int(row[6] or 0),
                        'max_updates_per_hour': int(row[7] or 0),
                        'max_connections_per_hour': int(row[8] or 0),
                        'max_user_connections': int(row[9] or 0),
                        'max_statement_time': str(row[10] or 0),
                        'tls_requirement': row[11],
                        'tls_cipher': row[12],
                        'x509_issuer': row[13],
                        'x509_subject': row[14],
                        'account_locked': locked_accounts.get(
                            (str(user), str(host))
                        ),
                        'authentication_secrets_returned': False,
                    }
                add('user', [], f'{user}@{host}', native, identity=(
                    profile.engine_id + '-account:' + json.dumps([str(user), str(host)], ensure_ascii=False, separators=(',', ':'))
                    if '@' in str(user) or '@' in str(host) else None))
        if profile is MYSQL_PROFILE:
            for record in optional_records(
                    'SELECT User,Host,plugin,account_locked,password_expired,password_last_changed,password_lifetime,'
                    'password_reuse_history,password_reuse_time,password_require_current,ssl_type,'
                    'CONVERT(ssl_cipher USING utf8mb4) AS tls_cipher,CONVERT(x509_issuer USING utf8mb4) AS tls_issuer,'
                    'CONVERT(x509_subject USING utf8mb4) AS tls_subject,max_questions AS max_queries_per_hour,'
                    'max_updates AS max_updates_per_hour,max_connections AS max_connections_per_hour,max_user_connections,'
                    "JSON_EXTRACT(User_attributes,'$.metadata') AS metadata_attributes,"
                    "JSON_EXTRACT(User_attributes,'$.Password_locking.failed_login_attempts') AS failed_login_attempts,"
                    "JSON_EXTRACT(User_attributes,'$.Password_locking.password_lock_time_days') AS password_lock_time "
                    'FROM mysql.user ORDER BY User,Host'):
                user, host = record['user'], record['host']
                native = {**record, 'authentication_plugin': record['plugin'], 'authentication_secrets_returned': False}
                attributes = record.get('metadata_attributes')
                if isinstance(attributes, str):
                    try: native['metadata_attributes'] = json.loads(attributes)
                    except ValueError: native['metadata_attributes_state'] = 'unavailable'
                native.setdefault('metadata_attributes_state', 'absent' if attributes is None else 'observed')
                add('user', [], user+'@'+host, native, identity=(
                    'mysql-account:'+json.dumps([user,host],ensure_ascii=False,separators=(',',':'))
                    if '@' in user or '@' in host else None))
            before_failures = len(catalog_failures)
            factor_rows = optional_records(
                'SELECT u.User,u.Host,f.ordinal_position,f.plugin,f.requires_registration,f.passwordless '
                'FROM mysql.user u CROSS JOIN JSON_TABLE(COALESCE(u.User_attributes,JSON_OBJECT()),'
                "'$.multi_factor_authentication[*]' COLUMNS(ordinal_position FOR ORDINALITY,plugin VARCHAR(64) PATH '$.plugin',"
                "requires_registration INT PATH '$.requires_registration',passwordless INT PATH '$.passwordless')) AS f "
                'ORDER BY u.User,u.Host,f.ordinal_position')
            factor_map = {}
            for row in factor_rows:
                factor_map.setdefault((row['user'], row['host']), []).append({
                    'factor': row['ordinal_position']+1, 'plugin': row['plugin'],
                    'requires_registration': bool(row['requires_registration']), 'passwordless': bool(row['passwordless'])})
            for resource in resources.values():
                if resource['resource_kind'] == 'user':
                    native = resource['native']
                    native['factor_catalog_state'] = 'observed' if len(catalog_failures) == before_failures else 'unavailable'
                    if native['factor_catalog_state'] == 'observed':
                        native['authentication_factors'] = factor_map.get((native['user'], native['host']), [])
        if profile is MYSQL_PROFILE:
            default_role_rows = optional_records(
                'SELECT USER, HOST, DEFAULT_ROLE_USER, DEFAULT_ROLE_HOST '
                'FROM mysql.default_roles '
                'ORDER BY USER, HOST, DEFAULT_ROLE_USER, DEFAULT_ROLE_HOST'
            )
            default_roles_by_acct = {}
            default_role_pairs_by_acct = {}
            for drow in default_role_rows:
                u_key = (str(drow.get('user') or ''), str(drow.get('host') or '%'))
                dr_u = str(drow.get('default_role_user') or '')
                dr_h = str(drow.get('default_role_host') or '%')
                default_roles_by_acct.setdefault(u_key, []).append({
                    'role': f'{dr_u}@{dr_h}',
                    'user': dr_u,
                    'host': dr_h,
                })
                default_role_pairs_by_acct.setdefault(u_key, set()).add((dr_u, dr_h))
            edge_rows = optional_records(
                'SELECT FROM_USER, FROM_HOST, TO_USER, TO_HOST, WITH_ADMIN_OPTION '
                'FROM mysql.role_edges '
                'ORDER BY FROM_USER, FROM_HOST, TO_USER, TO_HOST'
            )
            member_of_by_acct = {}
            members_by_acct = {}
            for erow in edge_rows:
                f_u = str(erow.get('from_user') or '')
                f_h = str(erow.get('from_host') or '%')
                t_u = str(erow.get('to_user') or '')
                t_h = str(erow.get('to_host') or '%')
                adm = str(erow.get('with_admin_option') or '').upper() == 'Y'
                is_def = (f_u, f_h) in default_role_pairs_by_acct.get((t_u, t_h), set())
                member_of_by_acct.setdefault((t_u, t_h), []).append({
                    'role': f'{f_u}@{f_h}',
                    'user': f_u,
                    'host': f_h,
                    'admin_option': adm,
                    'default_role': is_def,
                })
                members_by_acct.setdefault((f_u, f_h), []).append({
                    'principal': f'{t_u}@{t_h}',
                    'user': t_u,
                    'host': t_h,
                    'admin_option': adm,
                })
            for resource in resources.values():
                if resource['resource_kind'] in {'user', 'role'}:
                    nat = resource.setdefault('native', {})
                    acct_key = (str(nat.get('user') or ''), str(nat.get('host') or '%'))
                    nat['member_of'] = list(member_of_by_acct.get(acct_key, ()))
                    nat['members'] = list(members_by_acct.get(acct_key, ()))
                    nat['default_roles'] = list(default_roles_by_acct.get(acct_key, ()))
        elif profile is MARIADB_PROFILE:
            mapping_rows = optional_records(
                'SELECT Host, User, Role, Admin_option '
                'FROM mysql.roles_mapping '
                'ORDER BY Role, User, Host'
            )
            maria_member_of = {}
            maria_members = {}
            for mrow in mapping_rows:
                m_user = str(mrow.get('user') or '')
                m_host = str(mrow.get('host') or '')
                m_role = str(mrow.get('role') or '')
                adm = str(mrow.get('admin_option') or '').upper() == 'Y'
                maria_member_of.setdefault((m_user, m_host), []).append({
                    'role': m_role,
                    'admin_option': adm,
                })
                maria_members.setdefault(m_role, []).append({
                    'principal': f'{m_user}@{m_host}' if m_host else m_user,
                    'user': m_user,
                    'host': m_host,
                    'principal_type': 'role' if not m_host else 'user',
                    'admin_option': adm,
                })
            for resource in resources.values():
                if resource['resource_kind'] in {'user', 'role'}:
                    nat = resource.setdefault('native', {})
                    u_name = str(nat.get('user') or resource['display_name'])
                    h_name = str(nat.get('host') or '')
                    def_role = str(nat.get('default_role') or '')
                    m_of = [
                        {**entry, 'default_role': bool(def_role and entry['role'] == def_role)}
                        for entry in maria_member_of.get((u_name, h_name), ())
                    ]
                    nat['member_of'] = m_of
                    nat['members'] = (
                        list(maria_members.get(u_name, ()))
                        if resource['resource_kind'] == 'role'
                        else []
                    )
                    nat['default_roles'] = (
                        [{'role': def_role}] if def_role else []
                    )
        for grantee, privilege in optional(
            'SELECT GRANTEE, PRIVILEGE_TYPE FROM information_schema.'
            'USER_PRIVILEGES ORDER BY 1, 2'
        ):
            add('privilege', [grantee], privilege, {
                'grantee': str(grantee), 'privilege': str(privilege),
                'scope': 'global', 'navigator_scope': 'server',
            })
        if profile in (MYSQL_PROFILE, MARIADB_PROFILE):
            for resource in resources.values():
                if resource['resource_kind'] in {
                    'database', 'table', 'view', 'materialized-view',
                    'procedure', 'function', 'package', 'sequence',
                }:
                    resource.setdefault('native', {}).setdefault('privileges', [])
            from ..mysql_grants import QUERIES as scoped_grants, routine_grants
            for _section, scope, source, keys in scoped_grants:
                if scope == 'routine' and profile is MYSQL_PROFILE:
                    accounts = optional_records("SELECT User,Host,CONCAT(QUOTE(User),'@',QUOTE(Host)) AS grantee_identity FROM mysql.user ORDER BY User,Host")
                    records = routine_grants(accounts, optional_records)
                elif scope == 'routine':
                    from ..mariadb_grants import routine_grants as maria_routine_grants
                    principals = optional_records("SELECT User,Host,is_role,CONCAT(QUOTE(User),'@',QUOTE(Host)) AS grantee_identity FROM mysql.user ORDER BY User,Host")
                    records = maria_routine_grants(principals, optional_records)
                else:
                    records = optional_records(source)
                for record in records:
                    database = record['table_schema']
                    if selected_database and database != selected_database:
                        continue
                    relation_owner_id = None
                    if scope == 'routine':
                        path = [database, record['routine_name']]
                        raw_rkind = record['routine_type'].lower()
                        owner_kind = 'package' if raw_rkind == 'package body' else raw_rkind
                    elif scope in {'table', 'column'}:
                        path = [database, record['table_name']]
                        matched_rel_kind = next(
                            (
                                rk for rk in ('table', 'view', 'materialized-view', 'sequence')
                                if resource_key(rk, [database], record['table_name']) in resources
                            ),
                            'table',
                        )
                        relation_owner_id = resource_key(
                            matched_rel_kind, [database], record['table_name']
                        )
                        owner_kind = 'column' if scope == 'column' else matched_rel_kind
                        if scope == 'column':
                            path.append(record['column_name'])
                    else:
                        path = [database]
                        owner_kind = 'database'
                    name = record['grantee'] + ' / ' + record['privilege_type']
                    owner_id = resource_key(owner_kind, path[:-1], path[-1])
                    priv_entry = {
                        'grantee': record['grantee'],
                        'privilege': record['privilege_type'],
                        'grant_option': str(record.get('is_grantable') or '').upper() == 'YES',
                        'scope': scope,
                        'database': database,
                        **({'column': record['column_name']} if scope == 'column' and record.get('column_name') else {}),
                        **({'routine_type': record['routine_type']} if scope == 'routine' and record.get('routine_type') else {}),
                    }
                    if owner_id in resources and resources[owner_id]['resource_kind'] != 'column':
                        resources[owner_id].setdefault('native', {}).setdefault(
                            'privileges', []
                        ).append(priv_entry)
                    elif scope == 'column' and relation_owner_id in resources:
                        resources[relation_owner_id].setdefault('native', {}).setdefault(
                            'privileges', []
                        ).append(priv_entry)
                    add('privilege', path, name, {**record, 'grantee': record['grantee'],
                        'privilege': record['privilege_type'], 'scope': scope, 'database': database,
                        'navigator_parent_resource_id': owner_id,
                        'administration': {'allowed_operations': ['inspect', 'revoke']}},
                        identity=profile.engine_id + '-grant:' + json.dumps([scope, *[record[key] for key in keys]], ensure_ascii=False, separators=(',', ':')))
        tablespace_source = (
            'SELECT DISTINCT TABLESPACE_NAME, ENGINE FROM '
            'information_schema.FILES WHERE TABLESPACE_NAME IS NOT NULL '
            'ORDER BY 1'
            if profile is MYSQL_PROFILE else
            "SELECT NAME, 'InnoDB' FROM information_schema."
            'INNODB_SYS_TABLESPACES ORDER BY NAME'
        )
        for name, engine in optional(tablespace_source):
            add('tablespace', [], name, {'engine': engine})
        from .installed_catalog import PLUGINS, PLUGIN_COLUMNS, FUNCTIONS
        plugin_rows = optional(PLUGINS if profile is MYSQL_PROFILE else 'SHOW PLUGINS')
        if profile is MYSQL_PROFILE:
            from .spatial_reference_systems import SELECT as srs_select, normalized as srs_normalized
            for row in optional(srs_select + ' ORDER BY SRS_ID'):
                add('spatial-reference-system', [], str(row[1]), {
                    **srs_normalized(row),
                    'has_organization': row[2] is not None,
                    'has_description': row[5] is not None,
                    'server_uuid': resources.get('server:MySQL', {}).get('native', {}).get('server_uuid'),
                })
            keyring_status = optional_records('SELECT STATUS_KEY, STATUS_VALUE FROM performance_schema.keyring_component_status')
            keyring_active = any(row.get('status_key') == 'Component_status' and row.get('status_value') == 'Active' for row in keyring_status) or any(
                str(row[0]).startswith('keyring_') and str(row[1]).upper() == 'ACTIVE' for row in plugin_rows)
            for record in optional_records(
                'SELECT s.NAME, s.SPACE_TYPE, s.STATE, s.ENCRYPTION, s.AUTOEXTEND_SIZE, '
                's.FILE_SIZE, s.ALLOCATED_SIZE, s.PAGE_SIZE, s.ZIP_PAGE_SIZE, '
                'e.ENGINE_ATTRIBUTE FROM information_schema.INNODB_TABLESPACES s '
                'LEFT JOIN information_schema.TABLESPACES_EXTENSIONS e ON e.TABLESPACE_NAME=s.NAME '
                'ORDER BY s.NAME'
            ):
                space_type = record['space_type']
                allowed = ['inspect']
                changes = []
                if space_type == 'General':
                    allowed += ['alter', 'rename', 'drop']
                    changes = ['AUTOEXTEND_SIZE', 'ENGINE_ATTRIBUTE'] + (['ENCRYPTION'] if keyring_active else [])
                elif space_type == 'Undo' and str(record['name']).lower() not in {'innodb_undo_001', 'innodb_undo_002'}:
                    allowed += ['alter', 'drop']
                    changes = ['ACTIVE', 'INACTIVE']
                add('tablespace', [], record['name'], {**record, 'engine': 'InnoDB',
                    'available_tablespace_changes': changes, 'keyring_observed_active': keyring_active,
                    'administration': {'allowed_operations': allowed}})
        if profile is MYSQL_PROFILE:
            for record in optional_records('SELECT component_id,component_group_id,component_urn FROM mysql.component ORDER BY component_id'):
                add('component',[],record['component_urn'],record)
        maria_all_plugins = {}
        if profile is MARIADB_PROFILE:
            from .mariadb_available_plugins import classify_plugin, discover_catalog_plugins
            maria_all_plugins = discover_catalog_plugins(
                optional_records,
                add,
                server_uid=resources.get('server:MariaDB', {}).get('native', {}).get('server_uid'),
            )
        for plugin in plugin_rows:
            name, status, plugin_type, library, license_name = plugin[:5]
            # MariaDB's uuid is both a DATA TYPE and a FUNCTION plugin.
            # Preserve native names for operations and distinct catalog IDs.
            identity = ('mariadb:plugin:' + json.dumps([name, plugin_type],
                ensure_ascii=False, separators=(',', ':'))) if profile is MARIADB_PROFILE else None
            maria_classified = {}
            if profile is MARIADB_PROFILE:
                maria_classified = maria_all_plugins.get((str(name), str(plugin_type))) or classify_plugin({
                    'plugin_name': name,
                    'plugin_status': status,
                    'plugin_type': plugin_type,
                    'plugin_library': library,
                    'plugin_license': license_name,
                })
            add('plugin', [], name, {
                **(dict(zip((key.lower() for key in PLUGIN_COLUMNS), plugin)) if profile is MYSQL_PROFILE else {}),
                **maria_classified,
                **({'plugin_name': name} if profile is MARIADB_PROFILE else {}),
                'status': status,
                'plugin_type': plugin_type,
                'library': library,
                'license': license_name,
            }, identity=identity)
        if profile is MYSQL_PROFILE:
            for record in optional_records("SELECT * FROM information_schema.LIBRARIES WHERE LIBRARY_SCHEMA NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys') ORDER BY LIBRARY_SCHEMA,LIBRARY_NAME"):
                from .mysql_catalog import identifier as quote_library_identifier
                record['show_create']=optional_records('SHOW CREATE LIBRARY '+quote_library_identifier(record['library_schema'])+'.'+quote_library_identifier(record['library_name']))
                add('library',[record['library_schema']],record['library_name'],record)
            functions={}
            for record in optional_records('SELECT name,ret,dl,type FROM mysql.func ORDER BY name'):
                name=record['name'];functions[name]={**record,'registration_origin':'mysql.func'}
            for record in optional_records(FUNCTIONS):
                name=record['udf_name'];functions.setdefault(name,{'registration_origin':'runtime-service'}).update(record)
            for name,record in functions.items():
                record['administration']={'allowed_operations':['inspect','drop'] if record['registration_origin']=='mysql.func' else ['inspect']}
                add('loadable-function',[],name,record)
        if profile is MARIADB_PROFILE:
            for record in optional_records('SELECT name,ret,dl,type FROM mysql.func ORDER BY name'):
                record.update(registration_origin='mysql.func',
                              administration={'allowed_operations': ['inspect', 'drop']})
                add('loadable-function', [], record['name'], record)
            from .mariadb_catalog import program_object_natives
            program_object_natives(optional_records, add)
            from .mariadb_tables import enrich_catalog_tables_and_children
            from .mariadb_indexes import enrich_catalog_indexes
            from .mariadb_objects import enrich_catalog_views_and_program_objects
            maria_sql_mode = resources.get('server:MariaDB', {}).get('native', {}).get('sql_mode')
            enrich_catalog_tables_and_children(
                optional, optional_records, resources, resource_key, add, maria_sql_mode
            )
            enrich_catalog_indexes(optional_records, resources, resource_key, add)
            enrich_catalog_views_and_program_objects(
                optional, optional_records, resources, resource_key, add, catalog_failures
            )
        if profile is MYSQL_PROFILE and any(str(row[0]).lower()=='group_replication' and str(row[1]).upper()=='ACTIVE' for row in plugin_rows):
            members=optional_records('SELECT * FROM performance_schema.replication_group_members')
            stats=optional_records('SELECT * FROM performance_schema.replication_group_member_stats')
            group={'group_replication_plugin_status':'ACTIVE','members':members,'member_statistics':stats}
            for field,source in [('configuration','SELECT @@GLOBAL.group_replication_group_name AS group_name, @@GLOBAL.group_replication_single_primary_mode AS single_primary_mode'),
                *([('communication_protocol','SELECT group_replication_get_communication_protocol() AS value'),
                   ('write_concurrency','SELECT group_replication_get_write_concurrency() AS value')] if any(str(row.get('member_state')).upper()=='ONLINE' for row in members) else [])]:
                group[field]=optional_records(source)
            add('group-replication',[],'Group Replication',group)
            for member in members:
                if member.get('member_id'):add('group-replication-member',['Group Replication'],str(member['member_id']),member)
        from .installed_catalog import CHANNELS, CHANNEL_COLUMNS, CHANNEL_OBSERVATIONS, CHANNEL_COLLECTIONS, channel_native
        replication_source = (
            CHANNELS
            if profile is MYSQL_PROFILE else
            'SELECT Connection_name, Master_host, Master_user, Master_port, '
            'Connect_retry, Master_log_file, Read_master_log_pos, '
            'Relay_log_file, Relay_log_pos, Slave_IO_running, '
            'Slave_SQL_running, Last_errno, Last_error, '
            'Seconds_behind_master, Master_SSL_allowed, '
            'Master_SSL_verify_server_cert, Using_Gtid, Gtid_IO_Pos, '
            'SQL_Delay, SQL_Remaining_Delay, Slave_heartbeat_period '
            'FROM information_schema.SLAVE_STATUS ORDER BY Connection_name'
        )
        for row in optional(replication_source):
            if profile is MYSQL_PROFILE:
                native = channel_native(dict(zip((key.lower() for key in CHANNEL_COLUMNS), row)))
                name = native['channel_name']
            else:
                name, host, user, port, *detail = row
                native = {
                    'host': host, 'user': user, 'port': port,
                    **dict(zip((
                        'connect_retry', 'master_log_file',
                        'read_master_log_position', 'relay_log_file',
                        'relay_log_position', 'io_running', 'sql_running',
                        'last_error_number', 'last_error',
                        'seconds_behind_master', 'ssl_allowed',
                        'verify_server_certificate', 'using_gtid',
                        'gtid_io_position', 'sql_delay',
                        'sql_remaining_delay', 'heartbeat_period',
                    ), detail)),
                    'replication_password_returned': False,
                }
                native = {
                    key: (str(value) if value is not None and not isinstance(
                        value, (str, int, float, bool)) else value)
                    for key, value in native.items()
                }
            if profile is MYSQL_PROFILE:
                from ..mysql_replication import channel_label
                name = channel_label(name)
            add('replication-channel', [], name, native)
        if profile is MYSQL_PROFILE:
            from ..mysql_replication import channel_label
            available_collections=set()
            for observation, query in CHANNEL_OBSERVATIONS:
                before = len(catalog_failures); records = optional_records(query)
                if observation in CHANNEL_COLLECTIONS and len(catalog_failures)==before:available_collections.add(observation)
                for record in records:
                    name = record['channel_name']
                    key = resource_key('replication-channel', [], channel_label(name))
                    if key not in resources:
                        add('replication-channel', [], channel_label(name), channel_native({'channel_name':name}))
                    if observation in CHANNEL_COLLECTIONS:resources[key]['native'].setdefault(observation,[]).append(record)
                    else:resources[key]['native'][observation] = record
            for item in resources.values():
                if item['resource_kind']=='replication-channel':
                    item['native']['server_uuid']=resources.get('server:MySQL',{}).get('native',{}).get('server_uuid')
                    for field in available_collections:item['native'].setdefault(field,[])
        if profile is MYSQL_PROFILE:
            from .foreign_servers import SELECT as foreign_select, normalized as foreign_normalized
            for record in optional_records(foreign_select + ' ORDER BY Server_name'):
                record = foreign_normalized(record)
                record['server_uuid'] = resources.get('server:MySQL', {}).get('native', {}).get('server_uuid')
                add('server-link', [], record['server_name'], record)
            for record in optional_records(
                'SELECT t.THREAD_ID, t.PROCESSLIST_ID, t.PROCESSLIST_USER, t.PROCESSLIST_HOST, '
                't.PROCESSLIST_DB, t.PROCESSLIST_COMMAND, t.PROCESSLIST_TIME, t.PROCESSLIST_STATE, '
                't.RESOURCE_GROUP FROM performance_schema.threads t '
                'WHERE t.PROCESSLIST_ID IS NOT NULL ORDER BY t.PROCESSLIST_ID'
            ):
                record['processlist_id'] = str(record['processlist_id'])
                record['thread_id'] = str(record['thread_id'])
                srv_uuid_val = resources.get('server:MySQL', {}).get('native', {}).get('server_uuid')
                if srv_uuid_val:
                    record['server_uuid'] = srv_uuid_val
                add('session', ['Sessions'], record['processlist_id'], record)
            waits = optional_records(
                'SELECT rt.PROCESSLIST_ID AS waiting_session, bt.PROCESSLIST_ID AS blocking_session '
                'FROM performance_schema.data_lock_waits w '
                'JOIN performance_schema.threads rt ON rt.THREAD_ID = w.REQUESTING_THREAD_ID '
                'JOIN performance_schema.threads bt ON bt.THREAD_ID = w.BLOCKING_THREAD_ID')
            for item in resources.values():
                if item['resource_kind'] != 'session':
                    continue
                me = str(item['native'].get('processlist_id'))
                item['native']['blocked_by'] = ', '.join(sorted(
                    {str(w['blocking_session']) for w in waits if str(w['waiting_session']) == me}))
                item['native']['blocking'] = ', '.join(sorted(
                    {str(w['waiting_session']) for w in waits if str(w['blocking_session']) == me}))
            from .mysql_ndb import discover_ndb_resources
            discover_ndb_resources(
                optional_records,
                add,
                server_uuid=resources.get('server:MySQL', {}).get('native', {}).get('server_uuid'),
            )
            from .system_variables import SELECT as variables_select, administration as variable_administration
            for record in optional_records(variables_select):
                allowed = variable_administration(record)
                add('system-variable', ['Configuration'], record['variable_name'],
                    {**record, **({'administration': allowed} if allowed is not None else {})})
        if profile is MYSQL_PROFILE:
            for name, resource_type, enabled in optional(
                'SELECT RESOURCE_GROUP_NAME, RESOURCE_GROUP_TYPE, '
                'RESOURCE_GROUP_ENABLED '
                'FROM information_schema.RESOURCE_GROUPS '
                'ORDER BY RESOURCE_GROUP_NAME'
            ):
                add('resource-group', [], name, {
                    'resource_type': resource_type, 'enabled': enabled,
                })
        else:
            for record in optional_records(
                'SELECT Server_name, Host, Db, Username, Port, Socket, Wrapper, Owner '
                'FROM mysql.servers ORDER BY Server_name'
            ):
                add('server-link', [], record['server_name'],
                    {**record, 'database': record['db']})
            for record in optional_records(
                'SELECT ID, USER, HOST, DB, COMMAND, TIME, STATE, INFO, '
                'TIME_MS, STAGE, MAX_STAGE, PROGRESS, MEMORY_USED, '
                'MAX_MEMORY_USED, EXAMINED_ROWS, SENT_ROWS, QUERY_ID, TID, '
                'TMP_SPACE_USED FROM information_schema.PROCESSLIST '
                'ORDER BY ID'
            ):
                add('session', ['Sessions'], record['id'], record)
            for record in optional_records(
                'SELECT VARIABLE_NAME, SESSION_VALUE, GLOBAL_VALUE, '
                'GLOBAL_VALUE_ORIGIN, DEFAULT_VALUE, VARIABLE_SCOPE, '
                'VARIABLE_TYPE, VARIABLE_COMMENT, NUMERIC_MIN_VALUE, '
                'NUMERIC_MAX_VALUE, NUMERIC_BLOCK_SIZE, ENUM_VALUE_LIST, '
                'READ_ONLY, COMMAND_LINE_ARGUMENT, GLOBAL_VALUE_PATH '
                'FROM information_schema.SYSTEM_VARIABLES '
                'ORDER BY VARIABLE_NAME'
            ):
                add(
                    'system-variable', ['Configuration'],
                    record['variable_name'], record,
                )
            for record in optional_records(
                'SELECT lock_id, lock_trx_id, lock_mode, lock_type, '
                'lock_table, lock_index, lock_space, lock_page, lock_rec, '
                'lock_data FROM information_schema.INNODB_LOCKS '
                'ORDER BY lock_id'
            ):
                add('lock', ['Locks'], record['lock_id'], record)
            for record in optional_records(
                'SELECT requesting_trx_id, requested_lock_id, '
                'blocking_trx_id, blocking_lock_id FROM '
                'information_schema.INNODB_LOCK_WAITS '
                'ORDER BY requesting_trx_id, blocking_trx_id'
            ):
                name = (
                    f"{record['requesting_trx_id']} -> "
                    f"{record['blocking_trx_id']}"
                )
                add('lock-wait', ['Lock waits'], name, record)
            # Who waits for whom, by session id: a session shows what blocks it and what it blocks.
            waits = optional_records(
                'SELECT waiting.trx_mysql_thread_id AS waiting_session, '
                'blocking.trx_mysql_thread_id AS blocking_session '
                'FROM information_schema.INNODB_LOCK_WAITS w '
                'JOIN information_schema.INNODB_TRX waiting ON waiting.trx_id = w.requesting_trx_id '
                'JOIN information_schema.INNODB_TRX blocking ON blocking.trx_id = w.blocking_trx_id')
            for item in resources.values():
                if item['resource_kind'] != 'session':
                    continue
                me = str(item['native'].get('id'))
                item['native']['blocked_by'] = ', '.join(sorted(
                    {str(w['blocking_session']) for w in waits if str(w['waiting_session']) == me}))
                item['native']['blocking'] = ', '.join(sorted(
                    {str(w['waiting_session']) for w in waits if str(w['blocking_session']) == me}))
            for record in optional_records(
                'SELECT TABLE_SCHEMA, TABLE_NAME, ENGINE, TABLE_ROWS, '
                'DATA_LENGTH, INDEX_LENGTH, DATA_FREE, AUTO_INCREMENT, '
                'CREATE_TIME, UPDATE_TIME, CHECK_TIME, TABLE_COLLATION, '
                'CHECKSUM, CREATE_OPTIONS, TABLE_COMMENT, MAX_INDEX_LENGTH, '
                'TEMPORARY FROM information_schema.TABLES WHERE '
                "TABLE_SCHEMA NOT IN ('information_schema', 'mysql', "
                "'performance_schema', 'sys') ORDER BY TABLE_SCHEMA, "
                'TABLE_NAME'
            ):
                is_temp_storage = str(record.get('temporary', 'N')).upper() == 'Y'
                storage_identity = None
                if is_temp_storage:
                    from .mariadb_temporary_tables import temporary_storage_resource_id
                    storage_identity = temporary_storage_resource_id(
                        record['table_schema'], record['table_name']
                    )
                add(
                    'table-storage', [record['table_schema']],
                    record['table_name'],
                    {
                        **record,
                        'temporary': is_temp_storage,
                        'authority_scope': 'retained-session' if is_temp_storage else 'committed-catalog',
                    },
                    identity=storage_identity,
                )
                tbl_key = resource_key('table', [record['table_schema']], record['table_name'])
                if tbl_key in resources and not is_temp_storage:
                    tbl_native = resources[tbl_key].setdefault('native', {})
                    if record.get('engine') is not None:
                        tbl_native.setdefault('engine', record['engine'])
                    if record.get('create_time') is not None:
                        tbl_native.setdefault('create_time', str(record['create_time']))
            binary_logs = optional_records('SHOW BINARY LOGS')
            for record in binary_logs:
                name = record.get('log_name') or record.get('file')
                if name:
                    add('binary-log', [], name, record)
                    from .mariadb_binlog_events import read as read_events
                    event_source = "SHOW BINLOG EVENTS IN " + repr(name)
                    try:
                        observation = read_events(cursor, name)
                    except Exception as error:
                        record_failure(event_source, error)
                        observation = {'events': [], 'complete': False, 'truncated': False,
                                       'limit': 200, 'automatic_retry': False}
                    resources[resource_key('binary-log', [], name)]['native']['event_observation'] = {
                        key: value for key, value in observation.items() if key != 'events'}
                    for event in observation['events']:
                        event_name = (
                            f"{event.get('pos')} / "
                            f"{event.get('event_type')}"
                        )
                        add(
                            'binary-log-event',
                            [name], event_name, {
                                **event,
                                'navigator_parent_resource_id':
                                    f'binary-log:{name}',
                            },
                        )
            for record in optional_records('SHOW BINLOG STATUS'):
                name = record.get('file') or 'Current binary log position'
                add('binary-log-status', [], name, record)
            log_values = {
                record['variable_name']: record['global_value']
                for record in optional_records(
                    'SELECT VARIABLE_NAME, GLOBAL_VALUE FROM '
                    'information_schema.SYSTEM_VARIABLES WHERE '
                    "VARIABLE_NAME IN ('GENERAL_LOG', 'GENERAL_LOG_FILE', "
                    "'SLOW_QUERY_LOG', 'SLOW_QUERY_LOG_FILE', "
                    "'LOG_OUTPUT') ORDER BY VARIABLE_NAME"
                )
            }
            add(
                'log-configuration', ['Logs'], 'Server log configuration',
                log_values,
            )
            for record in optional_records(
                'SELECT event_time, user_host, thread_id, server_id, '
                'command_type, argument FROM mysql.general_log '
                'ORDER BY event_time DESC LIMIT 200'
            ):
                name = f"{record['event_time']} / {record['thread_id']}"
                add('general-log-entry', ['Logs', 'General log'], name, record)
            for record in optional_records(
                'SELECT start_time, user_host, query_time, lock_time, '
                'rows_sent, rows_examined, db, last_insert_id, insert_id, '
                'server_id, sql_text, thread_id, rows_affected FROM '
                'mysql.slow_log ORDER BY start_time DESC LIMIT 200'
            ):
                name = f"{record['start_time']} / {record['thread_id']}"
                add('slow-query', ['Logs', 'Slow query log'], name, record)
            tls_values = {
                record['variable_name']: record['global_value']
                for record in optional_records(
                    'SELECT VARIABLE_NAME, GLOBAL_VALUE FROM '
                    'information_schema.SYSTEM_VARIABLES WHERE '
                    "VARIABLE_NAME IN ('HAVE_SSL', 'HAVE_OPENSSL', "
                    "'SSL_CA', 'SSL_CERT', 'SSL_KEY', 'TLS_VERSION') "
                    'ORDER BY VARIABLE_NAME'
                )
            }
            add(
                'tls-configuration', ['Security'],
                'TLS configuration', tls_values,
            )
        if profile in (MYSQL_PROFILE, MARIADB_PROFILE):
            for kind, source, name_field in (
                ('character-set', 'SELECT CHARACTER_SET_NAME, DEFAULT_COLLATE_NAME, DESCRIPTION, MAXLEN FROM information_schema.CHARACTER_SETS', 'character_set_name'),
                ('collation', 'SELECT COLLATION_NAME, CHARACTER_SET_NAME, ID, IS_DEFAULT, IS_COMPILED, SORTLEN' + (', PAD_ATTRIBUTE' if profile is MYSQL_PROFILE else '') + ' FROM information_schema.COLLATIONS', 'collation_name'),
                ('storage-engine', 'SELECT ENGINE, SUPPORT, COMMENT, TRANSACTIONS, XA, SAVEPOINTS FROM information_schema.ENGINES', 'engine'),
            ):
                for record in optional_records(source):
                    add(kind, [], record[name_field], {**record, 'system_object': True,
                        'administration': {'allowed_operations': ['inspect']}})
        status_source = (
            'SELECT VARIABLE_NAME, VARIABLE_VALUE FROM '
            'performance_schema.global_status'
            if profile is MYSQL_PROFILE else
            'SELECT VARIABLE_NAME, VARIABLE_VALUE FROM '
            'information_schema.GLOBAL_STATUS'
        )
        values = {
            str(name).upper(): value
            for name, value in optional(status_source)
        }
        limits = optional(
            'SELECT @@max_connections, @@character_set_server, '
            '@@collation_server, @@log_bin'
        )
        limit_names = ('max_connections', 'character_set_server', 'collation_server', 'log_bin')
        observed_server = (
            dict(zip(server_names, server_observation[0])) if server_observation else {})
        limit_values = dict(zip(limit_names, limits[0])) if limits else {}

        def status_number(name):
            """A counter the server reported, or None: an absent value is never zero."""
            raw = values.get(name.upper())
            try:
                return None if raw is None else int(raw)
            except (TypeError, ValueError):
                return None

        # A read-only snapshot of what the server reports now. A value the server does not report is
        # None, never zero; observed_at says when this one reading was taken.
        add('server-status', [], 'Server status', {
            'version': observed_server.get('version'),
            'version_comment': observed_server.get('version_comment'),
            'uptime_seconds': status_number('UPTIME'),
            'threads_connected': status_number('THREADS_CONNECTED'),
            'threads_running': status_number('THREADS_RUNNING'),
            'max_connections': limit_values.get('max_connections'),
            'max_used_connections': status_number('MAX_USED_CONNECTIONS'),
            'connections_total': status_number('CONNECTIONS'),
            'aborted_connects': status_number('ABORTED_CONNECTS'),
            'questions': status_number('QUESTIONS'),
            'slow_queries': status_number('SLOW_QUERIES'),
            'character_set_server': limit_values.get('character_set_server'),
            'collation_server': limit_values.get('collation_server'),
            'log_bin': limit_values.get('log_bin'),
            'default_storage_engine': observed_server.get('default_storage_engine'),
            'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'administration': {'allowed_operations': ['inspect']},
        })
        for metric in _metric_records(profile):
            native_name = metric['native_name']
            add('metric', ['Metrics'], native_name, {
                **metric,
                'value': (
                    None if native_name.upper() not in values else
                    str(values[native_name.upper()])
                ),
                'observation_error': (
                    None if native_name.upper() in values else
                    'metric_absent_from_exact_runtime'
                ),
            })
        definition_kinds = {
            'database', 'table', 'view', 'materialized-view', 'column',
            'index', 'constraint', 'trigger', 'partition', 'procedure',
            'function', 'event', 'sequence', 'package', 'tablespace',
            'logfile-group', 'x-collection',
            'plugin', 'available-plugin', 'component', 'library', 'loadable-function', 'resource-group', 'server-link', 'spatial-reference-system', 'system-variable',
            'log-configuration', 'tls-configuration',
        }
        state_kinds = {
            'server', 'replication-channel', 'group-replication', 'group-replication-member', 'ndb-node', 'session', 'lock', 'lock-wait',
            'binary-log-status',
        }
        data_kinds = {
            'binary-log', 'binary-log-event', 'general-log-entry',
            'slow-query',
        }
        security_kinds = {'user', 'role', 'privilege'}
        srv_native_info = resources.get(f'server:{profile.engine_name}', {}).get('native', {})
        for resource in resources.values():
            native = resource.setdefault('native', {})
            if resource['resource_kind'] == 'table':
                if profile is MYSQL_PROFILE and srv_native_info.get('server_uuid'):
                    native.setdefault('server_uuid', srv_native_info['server_uuid'])
                elif profile is MARIADB_PROFILE and srv_native_info.get('server_uid'):
                    native.setdefault('server_uid', srv_native_info['server_uid'])
            owner = native.get('navigator_parent_resource_id')
            if (resource['resource_kind'] == 'privilege' and
                    native.get('scope') != 'global' and owner not in resources):
                # Grants may survive DROP or refer to an object not visible to
                # this account. Keep their exact facts reachable at database scope.
                database = native['database']
                native.update(object_visible=False,
                    navigator_parent_resource_id=resource_key('database', [], database))
                address = native.get('routine_name') or native.get('table_name') or database
                resource['display_name'] = native['scope'] + ': ' + address + ' / ' + resource['display_name']
                resource['display_path'] = [database, resource['display_name']]
            snapshot = copy.deepcopy(native)
            kind = resource['resource_kind']
            if kind in definition_kinds:
                native['definition'] = snapshot
            elif kind in state_kinds:
                native['state'] = snapshot
            elif kind in data_kinds:
                native['data'] = snapshot
            elif kind == 'table-storage':
                native['statistics'] = snapshot
            elif kind == 'metric':
                native['statistics'] = snapshot
            elif kind in security_kinds:
                native['security'] = snapshot
                if kind == 'privilege':
                    native['privileges'] = [snapshot]
        annotate_relation_ownership(list(resources.values()))
        coverage = {
            'state': 'partial' if catalog_failures else 'queried',
            'complete_native_inventory': False,
            'failed_query_count': len(catalog_failures),
            'failures': catalog_failures,
            **({'unavailable': catalog_unavailable} if catalog_unavailable else {}),
        }
        for resource in resources.values():
            if resource['resource_kind'] in {'server', 'database'}:
                resource.setdefault('native', {})['catalog_coverage'] = (
                    copy.deepcopy(coverage))
            elif catalog_failures:
                # An object selection must not hide the endpoint's limited
                # visibility. Avoid copying the full failure list per column.
                resource.setdefault('native', {})['catalog_coverage'] = {
                    'state': 'partial', 'scope': 'endpoint-catalog',
                    'failed_query_count': len(catalog_failures),
                    'complete_native_inventory': False,
                    'details_resource_id': f'server:{profile.engine_name}',
                }
        if selected_database is None:
            return list(resources.values())
        database_scoped = {
            'database', 'table', 'view', 'materialized-view', 'column',
            'index', 'constraint', 'trigger', 'partition', 'procedure',
            'function', 'event', 'sequence', 'package', 'library',
            'table-storage', 'x-collection',
        }
        return [
            resource for resource in resources.values()
            if resource['resource_kind'] not in database_scoped or (
                resource['display_name'] == selected_database
                if resource['resource_kind'] == 'database' else
                bool(resource['display_path']) and
                resource['display_path'][0] == selected_database
            )
        ]
    finally:
        cursor.close()


def _security(connection, request):
    cursor = connection.cursor()
    try:
        cursor.execute('SELECT CURRENT_USER(), USER()')
        current_user, session_user = cursor.fetchone()
        generation = str(request.get('capability_generation') or 'current')
        return {
            'resource_id': f'authorization:{current_user}',
            'display_name': str(current_user),
            'authority_path': ['authorization', str(current_user)],
            'generation': generation,
            'native': {
                'current_user': str(current_user),
                'session_user': str(session_user),
            },
        }
    finally:
        cursor.close()


def _administrator(connection, request):
    """Whether the connected account holds the global SUPER privilege (Decision 22: such an account may read a
    logged refusal reason). USER_PRIVILEGES lists the account's own global grants only, so a SUPER that arrives
    through a role is not seen; an account merely named root is not taken for an administrator. Anything unclear
    answers no."""
    cursor = connection.cursor()
    try:
        cursor.execute('SELECT CURRENT_USER()')
        row = cursor.fetchone()
        user, separator, host = str(row[0]).rpartition('@') if row else ('', '', '')
        if not separator or not user:
            return False
        def quote(value):
            return "'" + value.replace("'", "''") + "'"
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.USER_PRIVILEGES WHERE GRANTEE = %s AND PRIVILEGE_TYPE = 'SUPER'",
            (f'{quote(user)}@{quote(host)}',))
        row = cursor.fetchone()
        return bool(row) and int(row[0]) > 0
    finally:
        cursor.close()


def _create_client(profile, permissions, context):
    mysql_values = None
    if profile is MYSQL_PROFILE:
        from pgadmin.cdeadmin.sdk import load_optional_module
        load_optional_module('mysql.connector')
        from . import mysql_values
    module_name = (
        'mysql.connector' if profile is MYSQL_PROFILE else 'mariadb'
    )
    def acquire(reference, principal, purpose, kind):
        from ...security import SecretAccessError
        try:
            return permissions.acquire_secret(reference, principal, purpose, kind)
        except SecretAccessError:
            if profile is not MYSQL_PROFILE or kind != 'password':
                raise
            from flask import current_app
            from ...security.generated_passwords import for_app
            results = for_app(current_app._get_current_object(), context)
            if results.principal != principal:
                raise SecretAccessError('Protected credential owner does not match') from None
            results.register(reference)
            return permissions.acquire_secret(reference, principal, purpose, kind)
    config = RelationalClientConfig(
        profile=profile,
        module_name=module_name,
        version_query='SELECT VERSION()',
        version_parser=_version,
        connect_arguments=lambda route: _route_arguments(route, profile),
        metadata_reader=lambda connection, request: _resources(
            connection, request, profile
        ),
        security_reader=_security,
        extensions={'administrator_reader': _administrator},
        credential_arguments=(
            {
                'database_password': 'password',
                'database_password_2': 'password2',
                'database_password_3': 'password3',
                'password': 'password',
            }
            if profile is MYSQL_PROFILE else
            {'database_password': 'password'}
        ),
        secret_acquirer=acquire,
        connection_initializer=(
            _initialize_mysql_connection if profile is MYSQL_PROFILE
            else _initialize_connection),
        query_parameter_normalizer=(
            mysql_values.parameters if profile is MYSQL_PROFILE else None),
        query_columns_reader=(
            mysql_values.columns if profile is MYSQL_PROFILE else None),
        administration=(
            MYSQL_ADMINISTRATION if profile is MYSQL_PROFILE
            else MARIADB_ADMINISTRATION
        ),
    )
    if profile is MARIADB_PROFILE:
        return MariaDBDBAPIClient(
            config, context.pool_namespace
        )
    client = MySQLDBAPIClient(config)
    def receiver(plan_id):
        from flask import current_app
        from ...security.generated_passwords import for_app
        return for_app(current_app._get_current_object(), context, plan_id)
    client.protected_password_receiver_factory = receiver
    return client


def create_provider(context, permissions, client=None):
    providers = {
        MYSQL_PROFILE.profile_id: MySQLPilotProvider,
        MARIADB_PROFILE.profile_id: MariaDBPilotProvider,
    }
    provider_type = providers[context.profile_id]
    return provider_type(
        context, permissions, client or _create_client(
            MYSQL_PROFILE if provider_type is MySQLPilotProvider
            else MARIADB_PROFILE,
            permissions,
            context,
        )
    )
