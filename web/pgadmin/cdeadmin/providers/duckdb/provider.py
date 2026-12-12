"""DuckDB embedded-helper semantic provider pilot."""

import os
import json
import re
import stat
from collections.abc import Mapping

from pgadmin.cdeadmin.sdk import (
    ActualEnginePilotProvider,
    PilotProfile,
    RelationalClientConfig,
    RelationalClientError,
)
from ..relational_admin import (
    RelationalAdminDialect,
)
from . import versions
from .administration import DuckDBAdministration
from .driver import DuckDBClient
from .object_metadata import KINDS as COMMENT_KINDS
from ..native_editor import NativeEditorProvider
from ..embedded_route import duckdb_arguments
from ..embedded_route import contained_database
from .. import browse_builders
from ...sdk import sql_dialects


PROFILE = PilotProfile(
    'org.cdeadmin.duckdb', 'duckdb-native', 'duckdb', 'DuckDB', versions.REFERENCE,
    'embedded_duckdb', 'relational', 'duckdb-sql', 'DuckDB SQL',
    'duckdb-native-transaction', 'columnar',
    ('database', 'attached-database', 'schema', 'table', 'column', 'view',
     'index', 'constraint', 'sequence', 'type', 'macro', 'function',
     'secret', 'extension', 'materialization'),
    ('duckdb-shell', 'export', 'import', 'extension-manager'),
    ('embedded_runtime', 'filesystem'),
    result_renderer_kind='columnar',
    result_renderer_id='cdeadmin.result.columnar.grid',
    result_component_reference='cdeadmin/results/ColumnarView',
    result_export_formats=('csv', 'json', 'jsonl'),
    result_worker_required=True,
    parameter_shape='object-or-array',
    parameter_hint='Named object or positional array; exact value envelopes',
    semantic_sql_dialect={
        'contract_complete': True,
        'language_profile': 'duckdb-sql', 'quote_open': '"',
        'quote_close': '"', 'supports_rollup': True,
        'rollup_style': 'function', 'limit_style': 'limit',
        'true_literal': 'TRUE', 'false_literal': 'FALSE',
        'time_operations': (
            'as_of', 'range', 'period_to_date', 'period_comparison',
        ),
        'window_operations': (
            'running_sum', 'moving_sum', 'moving_average', 'lag', 'delta',
            'percent_change', 'rank', 'dense_rank',
        ),
    },
    semantic_materialization_kind='materialization',
    dialect_contract_id=f'duckdb.dialect.{versions.REFERENCE}.v1',
    dialect_evidence=(
        f'duckdb-{versions.REFERENCE}-source-and-runtime-inventory',
        f'duckdb-{versions.REFERENCE}-task-live-execution',
    ),
    dialect_contract_file=f'duckdb_dialect_{versions.REFERENCE.replace(".", "_")}.json',
    metrics_contract_file=f'duckdb_metrics_{versions.REFERENCE.replace(".", "_")}.json',
    query_plan_templates=(
        ('DuckDB physical query plan', 'EXPLAIN {source}'),
        ('DuckDB profiled query plan', 'EXPLAIN ANALYZE {source}'),
    ),
    support_policy=True,
    tested_versions=versions.TESTED,
)


ADMINISTRATION = DuckDBAdministration(RelationalAdminDialect(
    engine_id='duckdb',
    embedded_database=True,
    database_create_mode='embedded-file',
    database_extension='.duckdb',
    not_applicable_concepts=frozenset({
        'servers', 'materialized_views', 'domains', 'procedures',
        'triggers', 'roles_and_grants', 'partitions',
        'tablespaces_and_filespaces', 'replication_objects',
        'jobs_and_events',
    }),
    additional_concept_declarations={
        'columnar': {
            'native_relations': {
                'status': 'supported',
                'resource_kinds': ['table', 'view'],
                'reason': (
                    'DuckDB relations use the provider columnar object '
                    'editor and structured relational administration.'
                ),
                'evidence': ['provider-dialect:duckdb'],
            },
            'projections': 'not_applicable',
            'dictionaries': 'not_applicable',
            'data_skipping_indexes': 'not_applicable',
            'partitions': 'not_applicable',
        },
        'semantic': {
            concept_id: {
                'status': 'supported',
                'resource_kinds': (
                    ['materialization']
                    if concept_id == 'materializations' else []
                ),
                'external_surface': 'cdeadmin.semantic-model-workspace.v1',
                'reason': (
                    'The provider compiles this semantic-model concept to '
                    'DuckDB SQL through the semantic workspace.'
                ),
                'evidence': ['provider-semantic-compiler:duckdb'],
            }
            for concept_id in (
                'cubes', 'dimensions', 'hierarchies', 'levels', 'measures',
                'materializations',
            )
        },
    },
    supported={kind: operations | (frozenset({'comment'}) if kind in COMMENT_KINDS else frozenset())
               for kind, operations in {
        'database': frozenset({
            'inspect', 'create', 'drop', 'checkpoint',
            'force_checkpoint', 'vacuum', 'analyze',
            'export_database', 'import_database', 'test_restore', 'update_extensions',
        }),
        'attached-database': frozenset({'inspect'}),
        'schema': frozenset({
            'inspect', 'create', 'drop',
        }),
        'table': frozenset({
            'inspect', 'create', 'alter', 'rename', 'drop',
            'insert', 'update', 'delete',
        }),
        'view': frozenset({'inspect', 'create', 'alter', 'rename', 'drop'}),
        'column': frozenset({'inspect', 'create', 'rename', 'drop'}),
        'constraint': frozenset({'inspect'}),
        'index': frozenset({'inspect', 'create', 'drop'}),
        'sequence': frozenset({'inspect', 'create', 'alter', 'drop'}),
        'type': frozenset({'inspect', 'create', 'drop'}),
        'macro': frozenset({'inspect', 'create', 'alter', 'drop'}),
        'function': frozenset({'inspect'}),
        'secret': frozenset({'inspect', 'create', 'drop'}),
        'extension': frozenset({'inspect', 'execute', 'update'}),
        'materialization': frozenset({'create'}),
    }.items()},
))


class DuckDBPilotProvider(NativeEditorProvider, ActualEnginePilotProvider):
    # Browse data (owner direction 2026-11-06).
    _browse_text = browse_builders.duckdb
    _sql_builder_names = browse_builders.duckdb_names
    _sql_builder_dialect = sql_dialects.DUCKDB

    def read_visual_admin_rows(self, request):
        execution = request.get('_row_read_execution') if isinstance(request, dict) else None
        if execution is None:
            return super().read_visual_admin_rows(request)
        payload = {key: value for key, value in request.items() if key != '_row_read_execution'}
        context = self._visual_admin_session_context(payload)
        if context is None:
            return super().read_visual_admin_rows(payload)
        context['_row_read_execution'] = execution
        context['_row_read_checkpoint'] = execution.check_stop
        try:
            page = self._visual_admin.read_rows(payload, context)
            execution.check_stop()
            return page
        except Exception:
            try:
                execution.check_stop()
            except RuntimeError:
                ADMINISTRATION.invalidate_row_session(context['session_id'])
                self._visual_admin.invalidate_session_plans(context['session_id'])
                raise
            raise

    def describe_surface_statement(self, request):
        from uuid import uuid4
        from duckdb import StatementType
        from ..native_editor import session_access

        self._require('execute')
        handle = self._editor_session(request)
        source = request.get('source')
        if not isinstance(source, str) or not source.strip():
            raise RelationalClientError('Statement source is required')
        with session_access(self.client, handle, 'duckdb'):
            statements = handle.extract_statements(source)
            if len(statements) != 1:
                raise RelationalClientError('Select exactly one DuckDB statement to prepare')
            statement = statements[0]
            name = f'sr_describe_{uuid4().hex}'
            handle.execute(f'PREPARE {name} AS {statement.query}')
            try:
                metadata = handle.execute(
                    'SELECT parameter_types, result_types FROM duckdb_prepared_statements() WHERE name = ?',
                    [name],
                ).fetchone()
                if metadata is None:
                    raise RelationalClientError('DuckDB returned no prepared statement metadata')
                parameter_types, result_types = metadata
                result_types = result_types or []
                parameter_types = parameter_types or []
                names = []
                if not statement.named_parameters and versions.statement_type(statement) == StatementType.SELECT:
                    names = [row[0] for row in handle.execute(f'DESCRIBE {statement.query}').fetchall()]
                return {
                    'statement_type': getattr(versions.statement_type(statement), 'name', '???'),
                    'statement_execution_requested': False,
                    'columns_complete': len(names) == len(result_types),
                    'parameters_complete': all(item != 'UNKNOWN' for item in parameter_types),
                    'columns': [
                        {'position': index + 1, 'name': names[index] if index < len(names) else '',
                         'native_type': native_type}
                        for index, native_type in enumerate(result_types)
                    ],
                    'parameters': [
                        {'position': index + 1, 'name': f'Parameter {index + 1}', 'native_type': native_type}
                        for index, native_type in enumerate(parameter_types)
                    ],
                }
            finally:
                try:
                    handle.execute(f'DEALLOCATE {name}')
                except Exception:
                    self.client._states[id(handle)]['session_reuse_blocked'] = True
                    raise RelationalClientError('DuckDB prepared statement cleanup is unconfirmed') from None

    def convert_surface_field(self, request):
        from ..surface_uuid import convert
        return convert(self, request, 'duckdb')

    def __init__(self, context, permissions, client):
        super().__init__(context, permissions, client, PROFILE)

    def _discard_unverified_session(self, handle):
        self.client._discard_failed_session(handle)

    def bind_receipt_archive(self, request, archive, route):
        self._require('execute')
        if request.get('language_profile')!='duckdb-sql':
            raise RelationalClientError('Native DuckDB query session required')
        handle=self._editor_session(request)
        self.client.bind_receipt_archive(handle,archive,route)

    def attachment_action(self, request, route):
        from .attachments import action
        self._require('execute')
        if request.get('language_profile') != 'duckdb-sql':
            raise RelationalClientError('Native DuckDB query session required')
        if request.get('operation') not in {'inventory', 'discover_foreign', 'receipt'}:
            self._require('administer', 'resource')
            self._require('filesystem')
        handle = self._editor_session(request)
        with self.client._lock:
            retained = self.client._attachment_reviews.get(request.get('review_id'))
            reading = request.get('operation') in {'receipt', 'discard'} or (
                request.get('operation') == 'apply' and retained is not None and retained['state'] != 'reviewed')
            if not reading:
                self.client._require_idle(handle)
                self.client._busy.add(id(handle))
            try:
                result=action(self.client, handle, route, {key: value for key, value in request.items()
                    if key not in {'session_id', 'language_profile'}},
                    authorize_secret=self._require_native_http_secret)
                if result.get('review_id'):self.client.publish_receipt(handle,'attachments',result)
                return result
            except (ValueError, RelationalClientError):
                raise
            except Exception as error:
                from .driver import uncertain
                try:
                    self.client._observe(handle, blocked=uncertain(error))
                except Exception:
                    self.client._observe(handle, blocked=True)
                raise RelationalClientError('Native DuckDB attachment workflow failed (' +
                    type(error).__name__ + ')') from None
            finally:
                if not reading:
                    self.client._busy.discard(id(handle))

    def database_copy_action(self, request, route):
        from .database_copy import action
        self._require('execute')
        self._require('data_read', 'resource')
        if request.get('language_profile') != 'duckdb-sql':
            raise RelationalClientError('Native DuckDB query session required')
        if request.get('operation') not in {'inventory', 'receipt'}:
            self._require('administer', 'resource')
            self._require('data_write', 'resource')
            self._require('filesystem')
        handle = self._editor_session(request)
        try:
            result=action(self.client, handle, route, {key: value for key, value in request.items()
                if key not in {'session_id', 'language_profile'}})
            if result.get('review_id') and result.get('phase')=='finished':
                self.client.publish_receipt(handle,'database_copy',result)
            return result
        except (ValueError, RelationalClientError):
            raise
        except Exception as error:
            with self.client._lock:
                self.client._states[id(handle)]['session_reuse_blocked'] = True
            raise RelationalClientError('Native DuckDB database-copy workflow failed (' +
                type(error).__name__ + ')') from None

    def extension_action(self, request, route):
        from .extension_actions import action
        self._require('execute')
        self._require('data_read', 'resource')
        if request.get('language_profile')!='duckdb-sql':
            raise RelationalClientError('Native DuckDB query session required')
        if request.get('operation') not in {'inventory','capabilities','receipt'}:
            self._require('administer','resource');self._require('filesystem')
        handle=self._editor_session(request)
        with self.client._lock:
            retained=self.client._extension_reviews.get(request.get('review_id'))
            reading=request.get('operation')=='receipt' or (request.get('operation')=='apply' and retained is not None and retained['state']!='reviewed')
            if not reading:self.client._require_idle(handle);self.client._busy.add(id(handle))
            try:
                result=action(self.client,handle,route,{key:value for key,value in request.items() if key not in {'session_id','language_profile'}},
                    authorize_secret=self._require_native_http_secret)
                if result.get('review_id'):self.client.publish_receipt(handle,'extensions',result)
                return result
            except (ValueError,RelationalClientError):raise
            except Exception as error:
                from .driver import uncertain
                try:self.client._observe(handle,blocked=uncertain(error))
                except Exception:self.client._observe(handle,blocked=True)
                raise RelationalClientError('Native DuckDB extension workflow failed ('+type(error).__name__+')') from None
            finally:
                if not reading:self.client._busy.discard(id(handle))

    def runtime_settings_action(self, request, route):
        from .runtime_settings import action
        self._require('execute')
        if request.get('language_profile') != 'duckdb-sql':
            raise RelationalClientError('Native DuckDB query session required')
        if request.get('operation') != 'inventory':
            self._require('administer', 'resource')
        handle = self._editor_session(request)
        with self.client._lock:
            self.client._require_idle(handle)
            self.client._busy.add(id(handle))
            try:
                result = action(
                    self.client, handle, route,
                    {k: v for k, v in request.items() if k not in {'session_id', 'language_profile'}},
                )
                return result
            finally:
                self.client._busy.discard(id(handle))

    def _require_native_http_secret(self):
        # Missing optional authority is an ordinary operation refusal. Calling
        # require for a permission known to be absent would quarantine the
        # provider for violating its SDK admission contract.
        if not self.permissions.allows('secret_read'):
            raise RelationalClientError('Native HTTP credentials require secret-read authority')
        self._require('secret_read')

    def script_statement_outcome(self, occurrence):
        from pgadmin.cdeadmin.data_studio.scripts import retained_outcome
        result = occurrence.get('result') or {}
        payload = (result.get('extensions', {}).get('duckdb') or {}).get('payload')
        if isinstance(payload, dict) and payload.get('session_reuse_blocked'):
            # A native I/O or internal failure can leave the dispatch outcome
            # unknown even when the driver also reports an error type.
            return 'unknown'
        return retained_outcome(occurrence, 'duckdb')

    def validate_source_without_execution(self, request):
        from .language import analyze
        if not isinstance(request, dict) or request.get('language_profile') != 'duckdb-sql':
            raise RelationalClientError('DuckDB SQL language binding required')
        session = self._sessions.get(request.get('session_id'))
        if session is None:
            raise RelationalClientError('DuckDB session is unavailable')
        from ..native_editor import session_access
        from .driver import uncertain
        def observed_error(error):
            if uncertain(error):
                self.client._observe(session.handle, blocked=True)
        with session_access(self.client, session.handle, 'duckdb'):
            result = analyze(request.get('source'), script=request.get('script', False),
                parser=session.handle.extract_statements, on_native_error=observed_error)
            result['session_reuse_blocked'] = bool(self.client._states.get(id(session.handle), {}).get('session_reuse_blocked'))
            return result

    def capture_catalog(self, route, *, include_system=False,
                        include_macro_source=False):
        from .catalog import capture
        self._require('data_read', 'resource')
        path = contained_database(route)
        if path == ':memory:':
            raise RelationalClientError('An independent in-memory connection is a different DuckDB database')
        if not os.path.isfile(path):
            raise RelationalClientError('DuckDB catalog capture requires an existing registered database file')
        connection = self.client._connect({'route': route})
        try:
            return capture(connection, include_system=include_system,
                include_macro_source=include_macro_source)
        finally:
            self.client._discard_failed_session(connection)

    def capture_data(self, route, resource_id, *, endpoint_id, target_id,
                     mode='sample', row_limit=100):
        from .data_capture import capture
        return capture(self, route, resource_id, endpoint_id=endpoint_id,
                       target_id=target_id, mode=mode, row_limit=row_limit)



def _route_arguments(route):
    return duckdb_arguments(route)


def _resource_id(kind, path, name, discriminator=None):
    identity = [kind, *[str(part) for part in path], str(name)]
    if discriminator is not None:
        identity.append(discriminator if kind == 'secret' else {'native_index': discriminator})
    return 'duckdb:' + json.dumps(identity, ensure_ascii=False, separators=(',', ':'))


def _resources(connection, request):
    cursor = connection
    generation = str(request.get('capability_generation') or 'current')
    resources = {}
    database_filter="NOT internal OR database_name='temp'" if request.get('session_catalog') else 'NOT internal'
    schema_filter="NOT d.internal OR d.database_name='temp'" if request.get('session_catalog') else 'NOT d.internal'

    def qualified(parts):
        return '.'.join('"' + str(part).replace('"', '""') + '"' for part in parts)

    def add(kind, path, name, native=None, *, discriminator=None):
        path = [str(item) for item in path]
        name = str(name)
        resource_id = _resource_id(kind, path, name, discriminator)
        resources[resource_id] = {
            'resource_id': resource_id,
            'resource_kind': kind,
            'display_name': name,
            'display_path': [*path, name],
            'authority_path': [*path, kind, name],
            'generation': generation,
        }
        if native:
            resources[resource_id]['native'] = native
        return resources[resource_id]

    cursor.execute(
        'SELECT database_name, database_size, block_size, total_blocks, '
        'used_blocks, free_blocks, wal_size, memory_usage, memory_limit '
        'FROM pragma_database_size()'
    )
    sizes = {
        row[0]: {
            'database_size': row[1], 'block_size': row[2],
            'total_blocks': row[3], 'used_blocks': row[4],
            'free_blocks': row[5], 'wal_size': row[6],
            'memory_usage': row[7], 'memory_limit': row[8],
        }
        for row in cursor.fetchall()
    }
    cursor.execute('PRAGMA platform')
    platform = cursor.fetchone()[0]
    cursor.execute('SELECT version()')
    runtime_version = cursor.fetchone()[0]
    cursor.execute('SELECT current_database()')
    current_database = cursor.fetchone()[0]
    cursor.execute(
        'SELECT database_name, database_oid, path, comment, tags, type, '
        'readonly, encrypted, cipher, options FROM duckdb_databases() '
        'WHERE '+database_filter+' ORDER BY database_name'
    )
    databases = cursor.fetchall()
    for row in databases:
        (
            database, database_oid, path, comment, tags, database_type,
            read_only, encrypted, cipher, options,
        ) = row
        kind = (
            'database' if database == current_database
            else 'attached-database'
        )
        native = {
            'database_name': database,
            'database_oid': database_oid,
            'comment': comment, 'tags': tags,
            'database_type': database_type,
            'read_only': bool(read_only), 'encrypted': bool(encrypted),
            'cipher': cipher,
            'runtime_version': runtime_version, 'platform': platform,
            **sizes.get(database, {}),
        }
        from .catalog import database_location
        native.update(database_location(path, database_type, options))
        if isinstance(path, str) and os.path.isfile(path):
            native['file_bytes'] = os.path.getsize(path)
        add(kind, [], database, native)
    cursor.execute(
        'SELECT s.database_name, s.schema_name, s.oid, s.comment, '
        's.tags, s.sql FROM duckdb_schemas() s '
        'JOIN duckdb_databases() d USING (database_name) '
        'WHERE '+schema_filter+' ORDER BY 1, 2'
    )
    for database, schema, oid, comment, tags, sql in cursor.fetchall():
        native = {
            'catalog_metadata': {
                'oid': oid, 'comment': comment, 'tags': tags,
            },
        }
        if sql:
            native['ddl'] = sql
        add('schema', [database], schema, native)

    cursor.execute(
        'SELECT database_name, schema_name, table_name, table_oid, '
        'comment, tags, temporary, has_primary_key, estimated_size, '
        'column_count, index_count, check_constraint_count, sql '
        'FROM duckdb_tables() WHERE NOT internal ORDER BY 1, 2, 3'
    )
    for row in cursor.fetchall():
        (
            database, schema, name, oid, comment, tags, temporary,
            primary_key, estimated_size, column_count, index_count,
            check_count, sql,
        ) = row
        add('table', [database, schema], name, {
            'catalog_metadata': {
                'oid': oid, 'comment': comment, 'tags': tags,
                'temporary': bool(temporary),
                'has_primary_key': bool(primary_key),
            },
            'statistics': {
                'estimated_rows': estimated_size,
                'column_count': column_count,
                'index_count': index_count,
                'check_constraint_count': check_count,
            },
            'ddl': sql,
            'columns': [],
            'constraints': [],
            'indexes': [],
        })

    cursor.execute(
        'SELECT database_name, schema_name, view_name, view_oid, '
        'comment, tags, temporary, column_count, sql, is_bound '
        'FROM duckdb_views() WHERE NOT internal ORDER BY 1, 2, 3'
    )
    for row in cursor.fetchall():
        (
            database, schema, name, oid, comment, tags, temporary,
            column_count, sql, is_bound,
        ) = row
        add('view', [database, schema], name, {
            'catalog_metadata': {
                'oid': oid, 'comment': comment, 'tags': tags,
                'temporary': bool(temporary),
            },
            'state': {'bound': bool(is_bound)},
            'statistics': {'column_count': column_count},
            'ddl': sql,
            'columns': [],
        })

    cursor.execute(
        'SELECT database_name, schema_name, table_name, column_name, '
        'column_index, comment, column_default, is_nullable, data_type, '
        'data_type_id, character_maximum_length, numeric_precision, '
        'numeric_precision_radix, numeric_scale '
        'FROM duckdb_columns() WHERE NOT internal '
        'ORDER BY 1, 2, 3, column_index'
    )
    for row in cursor.fetchall():
        database, schema, parent, name, *values = row
        native = {
            'catalog_metadata': dict(zip((
                'ordinal_position', 'comment', 'default', 'nullable',
                'data_type', 'data_type_id',
                'character_maximum_length', 'numeric_precision',
                'numeric_precision_radix', 'numeric_scale',
            ), values)),
        }
        column = add('column', [database, schema, parent], name, native)
        parent_id = _resource_id('table', [database, schema], parent)
        if parent_id not in resources:
            parent_id = _resource_id('view', [database, schema], parent)
        if parent_id in resources:
            native['navigator_parent_resource_id'] = parent_id
            native['catalog_metadata']['owner_oid'] = resources[parent_id]['native']['catalog_metadata']['oid']
            resources[parent_id]['native']['columns'].append({
                'resource_id': column['resource_id'],
                'name': str(name),
                **native['catalog_metadata'],
            })

    cursor.execute(
        'SELECT database_name, schema_name, table_name, index_name, '
        'index_oid, comment, tags, is_unique, is_primary, expressions, '
        'sql FROM duckdb_indexes() ORDER BY 1, 2, 3, 4'
    )
    for row in cursor.fetchall():
        database, schema, parent, name, *values = row
        oid, comment, tags, unique, primary, expressions, sql = values
        native = {
            'catalog_metadata': {
                'oid': oid, 'comment': comment, 'tags': tags,
                'unique': bool(unique), 'primary': bool(primary),
                'expressions': expressions,
            },
            'ddl': sql,
        }
        index = add('index', [database, schema, parent], name, native)
        parent_id = _resource_id('table', [database, schema], parent)
        if parent_id in resources:
            native['navigator_parent_resource_id'] = parent_id
            resources[parent_id]['native']['indexes'].append({
                'resource_id': index['resource_id'],
                'name': str(name),
                **native['catalog_metadata'],
                'ddl': sql,
            })

    cursor.execute(
        'SELECT database_name, schema_name, table_name, '
        'constraint_name, constraint_index, constraint_type, '
        'constraint_text, expression, constraint_column_indexes, '
        'constraint_column_names, referenced_table, '
        'referenced_column_names FROM duckdb_constraints() '
        'ORDER BY 1, 2, 3, constraint_index'
    )
    for row in cursor.fetchall():
        database, schema, parent, name, *values = row
        native = {
            'catalog_metadata': dict(zip((
                'constraint_index', 'constraint_type',
                'constraint_text', 'expression', 'column_indexes',
                'column_names', 'referenced_table',
                'referenced_column_names',
            ), values)),
        }
        if values[6]:
            native['dependencies'] = [{
                'relationship': 'foreign-key',
                'referenced_table': values[6],
                'referenced_columns': values[7],
            }]
        constraint = add(
            'constraint', [database, schema, parent], name, native, discriminator=values[0]
        )
        parent_id = _resource_id('table', [database, schema], parent)
        if parent_id in resources:
            native['navigator_parent_resource_id'] = parent_id
            summary = {
                'resource_id': constraint['resource_id'],
                'name': str(name),
                **native['catalog_metadata'],
            }
            resources[parent_id]['native']['constraints'].append(summary)
            if values[6]:
                resources[parent_id]['native'].setdefault(
                    'dependencies', []
                ).append({
                    'relationship': 'foreign-key',
                    'constraint_name': str(name),
                    'referenced_table': values[6],
                    'referenced_columns': values[7],
                })

    cursor.execute(
        'SELECT database_name, schema_name, sequence_name, sequence_oid, '
        'comment, tags, temporary, start_value, min_value, max_value, '
        'increment_by, cycle, last_value, sql '
        'FROM duckdb_sequences() ORDER BY 1, 2, 3'
    )
    for row in cursor.fetchall():
        database, schema, name, *values = row
        sql = values[-1]
        add('sequence', [database, schema], name, {
            'catalog_metadata': dict(zip((
                'oid', 'comment', 'tags', 'temporary', 'start_value',
                'min_value', 'max_value', 'increment_by', 'cycle',
                'last_value',
            ), values[:-1])),
            'state': {'last_value': values[-2]},
            'ddl': sql,
        })

    sequence_oids = {}
    for resource in resources.values():
        if resource['resource_kind'] == 'sequence':
            oid = resource['native']['catalog_metadata'].get('oid')
            if oid is not None:
                sequence_oids.setdefault(oid, []).append(resource)
    cursor.execute("SELECT objid FROM duckdb_dependencies() WHERE deptype = 'a'")
    for (oid,) in cursor.fetchall():
        for sequence in sequence_oids.get(oid, []):
            sequence['native']['catalog_metadata']['automatic_dependency_observed'] = True

    def _split_duckdb_members(resolved_sql):
        open_idx = resolved_sql.find('(')
        if open_idx < 0 or not resolved_sql.endswith(')'):
            return []
        inner = resolved_sql[open_idx + 1:-1]
        parts, buf, depth, in_quote = [], [], 0, False
        for ch in inner:
            if ch in ('"', "'"):
                in_quote = not in_quote
                buf.append(ch)
            elif not in_quote and ch in ('(', '['):
                depth += 1
                buf.append(ch)
            elif not in_quote and ch in (')', ']'):
                depth = max(0, depth - 1)
                buf.append(ch)
            elif not in_quote and depth == 0 and ch == ',':
                parts.append(''.join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if buf:
            parts.append(''.join(buf).strip())
        out = []
        for entry in parts:
            if not entry:
                continue
            if entry.startswith('"'):
                end_q = entry.find('"', 1)
                if end_q > 0:
                    m_name = entry[1:end_q].replace('""', '"')
                    m_type = entry[end_q + 1:].strip()
                    out.append({'name': m_name, 'type': m_type})
                    continue
            pieces = entry.split(None, 1)
            if len(pieces) == 2:
                out.append({'name': pieces[0], 'type': pieces[1]})
        return out

    cursor.execute(
        'SELECT database_name, schema_name, type_name, type_oid, '
        'type_size, logical_type, type_category, comment, tags, labels '
        'FROM duckdb_types() WHERE NOT internal ORDER BY 1, 2, 3'
    )
    for row in cursor.fetchall():
        database, schema, name, *values = row
        cursor.execute('SELECT typeof(NULL::' + qualified((database, schema, name)) + ')')
        resolved_type = cursor.fetchone()[0]
        meta = dict(zip((
            'oid', 'size_bytes', 'logical_type', 'category',
            'comment', 'tags', 'labels',
        ), values)) | {'resolved_type': resolved_type}
        logical_upper = str(meta.get('logical_type') or '').upper()
        resolved_str = str(resolved_type or '')
        if logical_upper == 'ENUM':
            type_kind = 'ENUM'
        elif logical_upper in {'STRUCT', 'UNION'}:
            type_kind = logical_upper
        elif logical_upper == 'ARRAY' and '[' in resolved_str and resolved_str.endswith(']'):
            type_kind = 'ARRAY'
        elif logical_upper == 'MAP' and resolved_str.upper().startswith('MAP(') and resolved_str.endswith(')'):
            type_kind = 'MAP'
        else:
            type_kind = 'ALIAS'
        type_native = {
            'parent': schema,
            'schema': schema,
            'type_kind': type_kind,
            'comment': meta.get('comment'),
            'resolved_type': resolved_type,
            'catalog_metadata': meta,
        }
        if type_kind == 'ENUM':
            type_native['enum_values'] = [
                {'value': str(lbl)} for lbl in (meta.get('labels') or [])
            ]
        elif type_kind in {'STRUCT', 'UNION'}:
            type_native['fields'] = _split_duckdb_members(resolved_str)
        elif type_kind == 'ARRAY':
            b_idx = resolved_str.rfind('[')
            type_native['element_type'] = resolved_str[:b_idx].strip()
            try:
                type_native['array_length'] = int(resolved_str[b_idx + 1:-1].strip())
            except ValueError:
                type_native['array_length'] = None
            type_native['base_type'] = resolved_str
        elif type_kind == 'MAP':
            inner_kv = resolved_str[4:-1]
            depth_m, split_at, in_q = 0, -1, False
            for idx_c, ch_c in enumerate(inner_kv):
                if ch_c in ('"', "'"):
                    in_q = not in_q
                elif not in_q and ch_c in ('(', '['):
                    depth_m += 1
                elif not in_q and ch_c in (')', ']'):
                    depth_m = max(0, depth_m - 1)
                elif not in_q and depth_m == 0 and ch_c == ',':
                    split_at = idx_c
                    break
            if split_at > 0:
                type_native['key_type'] = inner_kv[:split_at].strip()
                type_native['value_type'] = inner_kv[split_at + 1:].strip()
            type_native['base_type'] = resolved_str
        else:
            type_native['base_type'] = resolved_type
        add('type', [database, schema], name, type_native)
    cursor.execute(
        'SELECT database_name, schema_name, function_name, '
        'function_type, alias_of, description, comment, tags, '
        'return_type, parameters, parameter_types, varargs, '
        'macro_definition, has_side_effects, internal, function_oid, '
        'examples, stability, categories '
        'FROM duckdb_functions() ORDER BY 1, 2, 3'
    )
    for row in cursor.fetchall():
        database, schema, name, function_type, *values = row
        kind = 'macro' if 'macro' in str(function_type) else 'function'
        (
            alias_of, description, comment, tags, return_type,
            parameters, parameter_types, varargs, definition,
            has_side_effects, internal, oid, examples, stability,
            categories,
        ) = values
        overload = {
            'catalog_metadata': {
                'function_type': function_type,
                'alias_of': alias_of, 'description': description,
                'comment': comment, 'tags': tags,
                'return_type': return_type, 'varargs': varargs,
                'has_side_effects': bool(has_side_effects),
                'internal': bool(internal), 'oid': oid,
                'examples': examples, 'stability': stability,
                'categories': categories,
            },
            'parameters': [
                {'name': parameter, 'data_type': parameter_type}
                for parameter, parameter_type in zip(
                    parameters or [], parameter_types or []
                )
            ],
            **({'definition': definition} if definition else {}),
        }
        resource_id = _resource_id(kind, [database, schema], name)
        group = resources.get(resource_id)
        if group is None:
            group = add(kind, [database, schema], name, {
                **overload, 'overloads': [],
            })
        native = group['native']
        native['overloads'].append(overload)
        native['overload_count'] = len(native['overloads'])
        if native['overload_count'] > 1:
            # A group is not an arbitrary last overload. Keep only common
            # convenience fields; the complete native facts remain below.
            native['catalog_metadata'] = {
                key: value for key, value in native['catalog_metadata'].items()
                if key in overload['catalog_metadata'] and
                value == overload['catalog_metadata'][key]
            }
            for key in ('parameters', 'definition'):
                if native.get(key) != overload.get(key):
                    native.pop(key, None)
    for group in resources.values():
        native = group['native']
        if group['resource_kind'] in {'macro', 'function'} and native.get('overload_count', 0) > 1:
            native['overloads'].sort(key=lambda item: (len(item['parameters']), json.dumps({
                'function_type': item['catalog_metadata'].get('function_type'),
                'parameters': item['parameters'],
                'varargs': item['catalog_metadata'].get('varargs'),
                'definition': item.get('definition'),
            }, sort_keys=True, default=str)))
    from .extension_updates import inventory as extension_inventory, context as extension_context
    native_extensions = extension_inventory(connection)
    native_extension_context = extension_context(connection)
    for record in native_extensions:
        add('extension', [], record['extension_name'], {
            'loaded': record['loaded'], 'installed': record['installed'],
            'version': record['extension_version'], 'catalog_metadata': record,
            'extension_update_context': native_extension_context,
            **({'administration': {'allowed_operations': ['inspect', 'execute']}}
               if not record['installed'] or record['install_mode'] == 'STATICALLY_LINKED' else {}),
        })
    for resource in resources.values():
        if resource['resource_kind'] == 'database':
            resource['native'].update(extension_inventory=native_extensions,
                extension_update_context=native_extension_context)
    cursor.execute(
        'SELECT name, type, provider, persistent, storage, scope '
        'FROM duckdb_secrets() ORDER BY name'
    )
    for name, kind, provider, persistent, storage, scope in (
        cursor.fetchall()
    ):
        add('secret', [], name, {
            'type': kind, 'provider': provider,
            'persistent': persistent, 'storage': storage,
            'scope': scope,
        }, discriminator={'storage': storage, 'persistent': persistent})
    for resource in resources.values():
        path = resource['display_path']
        if resource['resource_kind'] == 'schema':
            # The registered file node is supplied by the host navigator, not
            # by a resource-node state. Its first child request has no
            # resource_id, so primary schemas must be direct children there.
            if path[0] == current_database:
                continue
            parent = _resource_id('attached-database', [], path[0])
        elif len(path) == 3:
            parent = _resource_id('schema', [path[0]], path[1])
        else:
            continue
        if parent in resources:
            resource.setdefault('native', {})['navigator_parent_resource_id'] = parent
    return list(resources.values())


def _security(connection, request):
    cursor = connection
    cursor.execute('SELECT current_user')
    current_user = str(cursor.fetchone()[0])
    return {
        'resource_id': f'authorization:{current_user}',
        'display_name': current_user,
        'authority_path': ['authorization', current_user],
        'generation': str(
            request.get('capability_generation') or 'current'
        ),
        'native': {'current_user': current_user},
    }


def _initialize_connection(connection, route):
    connection.execute('SET arrow_lossless_conversion=true')
    attachments = route.get('attached_databases', [])
    if not isinstance(attachments, list):
        raise RelationalClientError(
            'DuckDB attached databases must be an array'
        )
    existing = {
        str(row[0]).lower(): str(row[1] or '')
        for row in connection.execute(
            'SELECT database_name, path FROM duckdb_databases()'
        ).fetchall()
    }
    for attachment in attachments:
        if not isinstance(attachment, Mapping):
            raise RelationalClientError(
                'DuckDB attachment must be an object'
            )
        name = attachment.get('name')
        if not isinstance(name, str) or not name or len(name) > 128 or (
                '\x00' in name) or name.lower() in {
                    'memory', 'system', 'temp',
        }:
            raise RelationalClientError('DuckDB attachment name is invalid')
        read_only = attachment.get('read_only', route.get('read_only', False))
        if route.get('read_only') is True and read_only is not True:
            raise RelationalClientError(
                'DuckDB read-only route cannot attach a writable database')
        if not isinstance(read_only, bool):
            raise RelationalClientError(
                'DuckDB attachment read_only must be true or false'
            )
        attached_route = dict(route)
        attached_route['database'] = attachment.get('database')
        path = contained_database(attached_route)
        if name.lower() in existing:
            if existing[name.lower()] and existing[name.lower()] != path:
                raise RelationalClientError(
                    'DuckDB attachment name is already bound to another file'
                )
            continue
        escaped_path = path.replace("'", "''")
        quoted_name = '"' + name.replace('"', '""') + '"'
        mode = ' (READ_ONLY)' if read_only else ''
        connection.execute(
            f"ATTACH '{escaped_path}' AS {quoted_name}{mode}"
        )
        existing[name.lower()] = path


def _initialize_studio_session(connection, _route):
    """Begin the explicit transaction required by the editable Data Studio."""
    connection.execute('BEGIN TRANSACTION')


def _database_create_arguments(route, database, options):
    """Build exact DuckDB creation arguments from a provider-owned form."""
    expected = contained_database({**dict(route), 'database': database})
    if expected != database:
        raise RelationalClientError(
            'DuckDB creation target does not match the trusted route root'
        )
    if route.get('read_only') is True:
        raise RelationalClientError(
            'DuckDB read-only routes cannot create database files'
        )
    unknown = set(options).difference({'config'})
    if unknown:
        raise RelationalClientError(
            'DuckDB database creation options are unsupported'
        )
    config = options.get('config', {})
    from .runtime_settings import validate_open_time_config
    validated = validate_open_time_config(route, config)
    arguments = {'database': database}
    if validated:
        arguments['config'] = dict(validated)
    return arguments


def _drop_database_file(route, database):
    """Delete one contained offline DuckDB file after native identification."""
    path = contained_database(route)
    if path != os.path.realpath(database):
        raise RelationalClientError(
            'DuckDB deletion target does not match the trusted route'
        )
    if route.get('read_only') is True:
        raise RelationalClientError(
            'DuckDB read-only routes cannot delete database files'
        )
    if os.path.lexists(path + '.wal'):
        raise RelationalClientError(
            'DuckDB database has a WAL sidecar; close external sessions and '
            'checkpoint it before deletion'
        )
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise RelationalClientError(
            f'DuckDB database file cannot be opened ({type(exc).__name__})'
        ) from None
    try:
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode):
            raise RelationalClientError(
                'DuckDB deletion target is not a regular file'
            )
        header = os.read(descriptor, 12)
        if details.st_size and header[8:12] != b'DUCK':
            raise RelationalClientError(
                'DuckDB deletion target has no DuckDB database header'
            )
        identity = (details.st_dev, details.st_ino)
    finally:
        os.close(descriptor)
    current = os.lstat(path)
    if stat.S_ISLNK(current.st_mode) or (
            current.st_dev, current.st_ino) != identity:
        raise RelationalClientError(
            'DuckDB deletion target changed during verification'
        )
    os.unlink(path)
    return {
        'driver_operation': 'embedded-drop-database',
        'driver_returned': True,
        'database': path,
        'file_deleted': True,
        'transaction_finality_interpreted_by_common_code': False,
    }


def _version(row):
    value = str(row[0]).strip() if row else ''
    match = re.search(r'(\d+\.\d+\.\d+)', value)
    if match is None:
        raise RelationalClientError('DuckDB profile version is unavailable')
    return match.group(1)


def _create_client():
    return DuckDBClient(RelationalClientConfig(
        profile=PROFILE,
        module_name='duckdb',
        version_query='SELECT version()',
        version_parser=_version,
        connect_arguments=_route_arguments,
        execute_on_connection=True,
        metadata_reader=_resources,
        security_reader=_security,
        administration=ADMINISTRATION,
        connection_initializer=_initialize_connection,
        session_initializer=_initialize_studio_session,
        database_create_arguments=_database_create_arguments,
        database_dropper=_drop_database_file,
    ))


def create_provider(context, permissions, client=None):
    return DuckDBPilotProvider(
        context, permissions, client or _create_client()
    )
