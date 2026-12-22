##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Fail-closed inventory for the preserved PostgreSQL administration UI."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path


SURFACE_ID = 'pgadmin.preserved-postgresql-administration'
SURFACE_SCHEMA = 'cdeadmin.postgresql-preserved-surface-audit.v1'


def _entry(
        root, operations, *, extra_roots=(), sql_root=None, markers=None):
    roots = (root,) + tuple(extra_roots)
    value = {
        'roots': roots,
        'operation_obligations': operations,
        'asset_patterns': {
            'controllers': tuple(f'{item}/__init__.py' for item in roots),
            'forms': tuple(f'{item}/static/js/*.ui.js' for item in roots),
            'tests': tuple(f'{item}/tests/**/test_*.py' for item in roots),
            'sql_templates': (
                f'{sql_root or root}/templates/**/*.sql',
            ),
        },
    }
    for marker_id, pattern in (markers or {}).items():
        value['asset_patterns'][f'marker:{marker_id}'] = (pattern,)
    return value


_SERVERS = 'web/pgadmin/browser/server_groups/servers'
_DATABASES = f'{_SERVERS}/databases'
_SCHEMAS = f'{_DATABASES}/schemas'
_TABLES = f'{_SCHEMAS}/tables'


PRESERVED_SURFACE_CONCEPTS = {
    'servers': _entry(
        _SERVERS, {'server': ('create', 'alter', 'drop', 'inspect')}
    ),
    'databases': _entry(
        _DATABASES,
        {'database': ('create', 'alter', 'drop', 'inspect')},
    ),
    'schemas': _entry(
        _SCHEMAS, {'schema': ('create', 'alter', 'drop', 'inspect')}
    ),
    'tables': _entry(
        _TABLES,
        {'table': (
            'create', 'alter', 'drop', 'inspect',
            'insert', 'update', 'delete',
        )},
        extra_roots=('web/pgadmin/tools/sqleditor',),
        sql_root=_TABLES,
        markers={
            'grid_editors': (
                'web/pgadmin/tools/sqleditor/static/js/components/'
                'QueryToolDataGrid/Editors.jsx'
            ),
            'grid_dml_tests': (
                'web/pgadmin/tools/sqleditor/utils/tests/'
                'test_save_changed_data.py'
            ),
            'grid_insert_sql': (
                'web/pgadmin/tools/sqleditor/templates/sqleditor/'
                'sql/default/insert.sql'
            ),
            'grid_update_sql': (
                'web/pgadmin/tools/sqleditor/templates/sqleditor/'
                'sql/default/update.sql'
            ),
            'grid_delete_sql': (
                'web/pgadmin/tools/sqleditor/templates/sqleditor/'
                'sql/default/delete.sql'
            ),
        },
    ),
    'views': _entry(
        f'{_SCHEMAS}/views',
        {'view': ('create', 'alter', 'drop', 'inspect')},
    ),
    'materialized_views': _entry(
        f'{_SCHEMAS}/views',
        {'materialized-view': (
            'create', 'alter', 'drop', 'inspect', 'refresh',
        )},
        markers={
            'mview_form': f'{_SCHEMAS}/views/static/js/mview.ui.js',
            'mview_create_sql': (
                f'{_SCHEMAS}/views/templates/mviews/pg/**/sql/create.sql'
            ),
        },
    ),
    'columns': _entry(
        f'{_TABLES}/columns',
        {'column': ('create', 'alter', 'drop', 'inspect')},
        sql_root=_TABLES,
    ),
    'domains': _entry(
        f'{_SCHEMAS}/domains',
        {'domain': ('create', 'alter', 'drop', 'inspect')},
    ),
    'types': _entry(
        f'{_SCHEMAS}/types',
        {
            'type': ('create', 'alter', 'drop', 'inspect'),
            'aggregate': ('create', 'alter', 'drop', 'inspect'),
            'cast': ('create', 'alter', 'drop', 'inspect'),
            'access-method': ('create', 'drop', 'inspect'),
            'transform': ('create', 'drop', 'inspect'),
            'collation': ('create', 'alter', 'drop', 'inspect'),
            'conversion': ('create', 'alter', 'drop', 'inspect'),
            'language': ('create', 'alter', 'drop', 'inspect'),
            'operator': ('create', 'alter', 'drop', 'inspect'),
            'operator-class': ('create', 'alter', 'drop', 'inspect'),
            'operator-family': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(
            f'{_SCHEMAS}/aggregates',
            f'{_DATABASES}/casts',
            f'{_SCHEMAS}/collations',
            f'{_DATABASES}/languages',
            f'{_SCHEMAS}/operators',
        ),
        markers={
            'aggregate_form': (
                f'{_SCHEMAS}/aggregates/static/js/aggregate.ui.js'
            ),
            'cast_form': f'{_DATABASES}/casts/static/js/cast.ui.js',
            'collation_form': (
                f'{_SCHEMAS}/collations/static/js/collation.ui.js'
            ),
            'language_form': (
                f'{_DATABASES}/languages/static/js/language.ui.js'
            ),
            'operator_form': (
                f'{_SCHEMAS}/operators/static/js/operator.ui.js'
            ),
            'cdeadmin_native_type_forms': (
                'web/pgadmin/cdeadmin/providers/postgresql/provider.py'
            ),
        },
    ),
    'sequences': _entry(
        f'{_SCHEMAS}/sequences',
        {'sequence': ('create', 'alter', 'drop', 'inspect')},
    ),
    'functions': _entry(
        f'{_SCHEMAS}/functions',
        {'function': ('create', 'alter', 'drop', 'inspect')},
    ),
    'procedures': _entry(
        f'{_SCHEMAS}/functions',
        {'procedure': ('create', 'alter', 'drop', 'inspect')},
        markers={
            'procedure_model': (
                f'{_SCHEMAS}/functions/static/js/procedure.js'
            ),
            'procedure_create_sql': (
                f'{_SCHEMAS}/functions/templates/procedures/'
                'pg/**/create.sql'
            ),
        },
    ),
    'triggers': _entry(
        f'{_TABLES}/triggers',
        {
            'trigger': ('create', 'alter', 'drop', 'inspect'),
            'event-trigger': ('create', 'alter', 'drop', 'inspect'),
            'rule': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(
            f'{_DATABASES}/event_triggers', f'{_TABLES}/rules',
        ),
        sql_root=_TABLES,
        markers={
            'table_trigger_form': (
                f'{_TABLES}/triggers/static/js/trigger.ui.js'
            ),
            'event_trigger_form': (
                f'{_DATABASES}/event_triggers/static/js/'
                'event_trigger.ui.js'
            ),
            'rule_form': f'{_TABLES}/rules/static/js/rule.ui.js',
        },
    ),
    'indexes': _entry(
        f'{_TABLES}/indexes',
        {'index': ('create', 'alter', 'drop', 'inspect')},
        sql_root=_TABLES,
    ),
    'constraints': _entry(
        f'{_TABLES}/constraints',
        {'constraint': ('create', 'alter', 'drop', 'inspect')},
        extra_roots=(
            f'{_TABLES}/constraints/check_constraint',
            f'{_TABLES}/constraints/exclusion_constraint',
            f'{_TABLES}/constraints/foreign_key',
            f'{_TABLES}/constraints/index_constraint',
        ),
        sql_root=_TABLES,
        markers={
            'check_constraint_form': (
                f'{_TABLES}/constraints/check_constraint/static/js/'
                'check_constraint.ui.js'
            ),
            'exclusion_constraint_form': (
                f'{_TABLES}/constraints/exclusion_constraint/static/js/'
                'exclusion_constraint.ui.js'
            ),
            'foreign_key_form': (
                f'{_TABLES}/constraints/foreign_key/static/js/'
                'foreign_key.ui.js'
            ),
            'primary_key_form': (
                f'{_TABLES}/constraints/index_constraint/static/js/'
                'primary_key.ui.js'
            ),
            'unique_constraint_form': (
                f'{_TABLES}/constraints/index_constraint/static/js/'
                'unique_constraint.ui.js'
            ),
        },
    ),
    'roles_and_grants': _entry(
        f'{_SERVERS}/roles',
        {
            'role': ('create', 'alter', 'drop', 'inspect'),
            'privilege': ('grant', 'revoke', 'inspect'),
            'row-policy': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(f'{_TABLES}/row_security_policies',),
        markers={
            'privilege_macro': (
                f'{_SERVERS}/templates/macros/privilege.macros'
            ),
            'row_policy_form': (
                f'{_TABLES}/row_security_policies/static/js/'
                'row_security_policy.ui.js'
            ),
        },
    ),
    'extensions_and_plugins': _entry(
        f'{_DATABASES}/extensions',
        {
            'extension': ('create', 'alter', 'drop', 'inspect'),
            'foreign-data-wrapper': (
                'create', 'alter', 'drop', 'inspect',
            ),
            'foreign-server': ('create', 'alter', 'drop', 'inspect'),
            'user-mapping': ('create', 'alter', 'drop', 'inspect'),
            'foreign-table': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(
            f'{_DATABASES}/foreign_data_wrappers',
            f'{_DATABASES}/foreign_data_wrappers/foreign_servers',
            f'{_DATABASES}/foreign_data_wrappers/foreign_servers/'
            'user_mappings',
            f'{_SCHEMAS}/foreign_tables',
        ),
        markers={
            'fdw_form': (
                f'{_DATABASES}/foreign_data_wrappers/static/js/'
                'foreign_data_wrapper.ui.js'
            ),
            'foreign_server_form': (
                f'{_DATABASES}/foreign_data_wrappers/foreign_servers/'
                'static/js/foreign_server.ui.js'
            ),
            'user_mapping_form': (
                f'{_DATABASES}/foreign_data_wrappers/foreign_servers/'
                'user_mappings/static/js/user_mapping.ui.js'
            ),
            'foreign_table_form': (
                f'{_SCHEMAS}/foreign_tables/static/js/'
                'foreign_table.ui.js'
            ),
        },
    ),
    'partitions': _entry(
        f'{_TABLES}/partitions',
        {'partition': ('create', 'alter', 'drop', 'inspect')},
        sql_root=_TABLES,
        markers={
            'partition_form': (
                f'{_TABLES}/partitions/static/js/partition.ui.js'
            ),
            'partition_create_sql': (
                f'{_TABLES}/templates/partitions/sql/pg/**/create.sql'
            ),
        },
    ),
    'tablespaces_and_filespaces': _entry(
        f'{_SERVERS}/tablespaces',
        {'tablespace': ('create', 'alter', 'drop', 'inspect')},
    ),
    'replication_objects': _entry(
        f'{_DATABASES}/publications',
        {
            'publication': ('create', 'alter', 'drop', 'inspect'),
            'subscription': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(f'{_DATABASES}/subscriptions',),
        sql_root=_DATABASES,
        markers={
            'publication_form': (
                f'{_DATABASES}/publications/static/js/publication.ui.js'
            ),
            'subscription_form': (
                f'{_DATABASES}/subscriptions/static/js/'
                'subscription.ui.js'
            ),
            'postgresql_18_subscription_sql': (
                f'{_DATABASES}/subscriptions/templates/subscriptions/'
                'sql/18_plus/update.sql'
            ),
        },
    ),
    'jobs_and_events': _entry(
        f'{_SERVERS}/pgagent',
        {
            'job': ('create', 'alter', 'drop', 'inspect'),
            'schedule': ('create', 'alter', 'drop', 'inspect'),
        },
        extra_roots=(f'{_SERVERS}/pgagent/schedules',),
        sql_root=f'{_SERVERS}/pgagent',
        markers={
            'job_form': (
                f'{_SERVERS}/pgagent/static/js/pga_job.ui.js'
            ),
            'schedule_form': (
                f'{_SERVERS}/pgagent/schedules/static/js/'
                'pga_schedule.ui.js'
            ),
            'job_create_sql': (
                f'{_SERVERS}/pgagent/templates/pga_job/'
                'sql/pre3.4/create.sql'
            ),
            'schedule_create_sql': (
                f'{_SERVERS}/pgagent/templates/pga_schedule/'
                'sql/pre3.4/create.sql'
            ),
        },
    ),
}


def concept_declarations():
    """Return declarations bound to the preserved native surface."""
    return {
        concept_id: {
            'status': 'supported',
            'external_surface': SURFACE_ID,
            'external_surface_digest_required': True,
            'reason': (
                'The preserved PostgreSQL navigator and object dialogs own '
                'this administration workflow.'
            ),
            'evidence': ['provider-preserved-ui:postgresql'],
            'operation_obligations': {
                kind: list(operations)
                for kind, operations in definition[
                    'operation_obligations'].items()
            },
            'live_operations': {},
        }
        for concept_id, definition in PRESERVED_SURFACE_CONCEPTS.items()
    }


TEXT_SEARCH_KINDS = ('text-search-configuration', 'text-search-dictionary',
                     'text-search-parser', 'text-search-template')


def preserved_operations():
    """Return the exact object-operation map owned by the legacy surface."""
    result = {}
    for definition in PRESERVED_SURFACE_CONCEPTS.values():
        for kind, operations in definition['operation_obligations'].items():
            result.setdefault(kind, set()).update(operations)
    return {
        kind: frozenset(operations)
        for kind, operations in result.items()
    }


def administration_operations():
    """Preserved operations plus separately implemented native product features."""
    from .large_objects import OPERATIONS
    from .maintenance import MAINTENANCE_OPERATIONS
    result = {**preserved_operations(), 'large-object': OPERATIONS}
    for kind, operations in MAINTENANCE_OPERATIONS.items():
        result[kind] = frozenset(result.get(kind, frozenset()) | operations)
    # Text search kinds have no preserved-surface concept of their own; the
    # provider tree edits them natively (M5, 2026-11-11).
    for kind in TEXT_SEARCH_KINDS + ('pgagent-job', 'partitioned-table', 'extended-statistics'):
        # pgAgent jobs (M6) and partitioned tables (M7) likewise.
        result[kind] = frozenset(result.get(kind, frozenset())
                                 | {'create', 'alter', 'drop', 'inspect'})
    result['default-privileges'] = frozenset({'inspect','grant','revoke'})
    result['parameter-acl'] = frozenset({'inspect','grant','revoke'})
    # Object privileges are read from each object; only the change is an operation (Decision 21).
    result['privilege'] = frozenset({'grant', 'revoke'})
    result['prepared-transaction'] = frozenset({'inspect', 'resolve'})
    result['foreign-server'] = frozenset(result['foreign-server'] | {'import-foreign-schema'})
    result['database'] = frozenset(result['database'] | {'install-drop-namespace-guard'})
    return result


def adapt_catalog(catalog):
    """Bind the common catalog to exact preserved-surface operations."""
    from .maintenance import (
        CONFIRMED, MAINTENANCE_OPERATIONS, MUTATION_CLASSES, form as maintenance_form,
    )
    admitted_operations = administration_operations()
    result = copy.deepcopy(catalog)
    resources = {
        resource['resource_kind']: resource
        for resource in result.get('objects', [])
    }
    titles = {'job': 'pgAgent job', 'schedule': 'pgAgent schedule'}
    mutation_classes = {
        'inspect': 'read',
        'create': 'admin', 'alter': 'admin',
        'insert': 'write', 'update': 'write',
        'grant': 'admin', 'revoke': 'admin',
        'delete': 'destructive', 'drop': 'destructive',
        'refresh': 'admin', 'install-drop-namespace-guard': 'admin',
        'import-foreign-schema': 'admin', 'resolve': 'destructive',
        'read': 'read', 'write': 'write', 'truncate': 'destructive',
        'import-server-file': 'admin', 'export-server-file': 'destructive',
        **MUTATION_CLASSES,
    }
    maintenance = MAINTENANCE_OPERATIONS
    native_form_kinds = {
        'conversion', 'operator-class', 'operator-family', 'access-method', 'transform', 'operator', 'aggregate', 'large-object',
        'sequence', 'extension', 'row-policy', 'schema', 'database',
        'domain', 'type', 'view', 'materialized-view', 'function',
        'procedure', 'index', 'trigger', 'event-trigger', 'rule', 'role',
        'tablespace', 'cast', 'collation', 'language',
        'foreign-data-wrapper', 'foreign-server', 'user-mapping',
        'publication', 'subscription', 'text-search-configuration',
        'text-search-dictionary', 'text-search-parser',
        'text-search-template', 'pgagent-job', 'column', 'constraint',
        'table', 'partitioned-table', 'foreign-table', 'extended-statistics', 'parameter-acl', 'default-privileges',
        'prepared-transaction', 'privilege',
    }

    def native_field(field_id, label, control='text', required=False, **extra):
        return {
            'field_id': field_id, 'label': label, 'control': control,
            'required': required, **extra,
        }

    def native_form(kind, operation_id, title):
        field = native_field

        if kind == 'prepared-transaction':
            from .prepared_transactions import form as xact_form
            return xact_form(operation_id, field)
        if kind == 'default-privileges':
            from .default_privileges import form
            return form(operation_id,field)
        if kind == 'parameter-acl':
            from .parameter_acl import form
            return form(operation_id,field)
        if kind == 'privilege':
            from .privileges import form as privilege_form
            return privilege_form(operation_id, field)
        if kind == 'extended-statistics':
            from .statistics import form
            return form(operation_id,field)
        if kind == 'large-object':
            from .large_objects import form
            return form(operation_id, field)
        if kind == 'sequence':
            from .sequences import form as sequence_form
            return sequence_form(operation_id, field)
        if kind == 'extension':
            from .extensions import form as extension_form
            return extension_form(operation_id, field)
        if kind == 'row-policy':
            from .policies import form as policy_form
            return policy_form(operation_id, field)
        if kind == 'schema':
            from .schemas import form as schema_form
            return schema_form(operation_id, field)
        if kind == 'database' and operation_id == 'install-drop-namespace-guard':
            return {'form_key':'native:postgresql:database:drop-namespace-guard',
                'title':'Install native DROP namespace guard',
                'fields':[field('confirmation','Type INSTALL DROP NAMESPACE GUARD',required=True)]}
        if kind == 'database':
            from .databases import form as database_form
            return database_form(operation_id, field)
        if kind in {'domain', 'type'}:
            from .types import domain_form, type_form
            return (domain_form if kind == 'domain' else type_form)(
                operation_id, field)
        if kind in {'view', 'materialized-view'}:
            from .views import form as view_form
            return view_form(kind, operation_id, field)
        if kind in {'function', 'procedure'} or (
                kind == 'aggregate' and operation_id == 'alter'):
            from .routines import form as routine_form
            return routine_form(kind, operation_id, field)
        if kind == 'index':
            from .indexes import form as index_form
            return index_form(operation_id, field)
        if kind in {'trigger', 'event-trigger', 'rule'}:
            from .triggers import form as trigger_form
            return trigger_form(kind, operation_id, field)
        if kind == 'pgagent-job':
            from .pgagent import form as job_form
            return job_form(operation_id, field)
        if kind == 'column':
            from .columns import form as column_form
            return column_form(operation_id, field)
        if kind == 'constraint':
            from .constraints import form as constraint_form
            return constraint_form(operation_id, field)
        if kind in {'table', 'partitioned-table'}:
            from .tables import form as table_form
            return table_form(operation_id, field)
        if kind == 'foreign-table':
            from .foreign_tables import form as foreign_table_form
            return foreign_table_form(operation_id, field)
        if kind in {'role', 'tablespace'}:
            from .cluster import role_form, tablespace_form
            return (role_form if kind == 'role' else tablespace_form)(
                operation_id, field)
        if kind in {'cast', 'collation', 'language'}:
            from .catalog_objects import form as catalog_form
            return catalog_form(kind, operation_id, field)
        if kind in {'foreign-data-wrapper', 'foreign-server',
                    'user-mapping'}:
            from .foreign_objects import form as foreign_form
            return foreign_form(kind, operation_id, field)
        if kind in {'publication', 'subscription'}:
            from .replication import form as replication_form
            return replication_form(kind, operation_id, field)
        if kind.startswith('text-search-'):
            from .text_search import form as text_search_form
            return text_search_form(kind, operation_id, field)
        if operation_id == 'inspect':
            fields = []
        elif kind == 'aggregate' and operation_id == 'create':
            fields = [field('schema', 'Schema', required=True), field('name', 'Name', required=True),
                      field('replace', 'Allow CREATE OR REPLACE', 'boolean'),
                      field('definition', 'Native aggregate definition', 'code', required=True,
                            help='One qualified CREATE AGGREGATE statement. Supports native ordered-set, hypothetical, variadic, parallel and moving-aggregate options.')]
        elif kind == 'operator' and operation_id == 'create':
            fields = [field('schema', 'Schema', required=True),
                      field('name', 'Operator symbol', required=True),
                      field('function', 'Implementation function', required=True, catalog_kind='function'),
                      field('left_type', 'Left operand type (omit for prefix)', catalog_kind='type'),
                      field('right_type', 'Right operand type', required=True, catalog_kind='type'),
                      field('options', 'Optimization options', 'json', help='Optional commutator, negator, restrict, join function references and hashes/merges booleans.')]
        elif kind == 'operator' and operation_id == 'alter':
            fields = [field('action', 'Alter action', 'select', True, options=[
                {'value': 'owner', 'label': 'Change owner'},
                {'value': 'schema', 'label': 'Move to schema'},
                {'value': 'comment', 'label': 'Set or remove comment'},
                {'value': 'options', 'label': 'Change optimization options'}]),
                field('value', 'Owner, schema or comment', visible_when={'field_id': 'action', 'in': ['owner', 'schema', 'comment']}),
                field('options', 'Optimization options', 'json', required=True,
                      visible_when={'field_id': 'action', 'equals': 'options'},
                      help='restrict/join: function or null to remove; commutator/negator: operator reference; hashes/merges: true to enable.')]
        elif operation_id == 'create' and kind == 'access-method':
            fields = [field('name', 'Name', required=True),
                      field('method_type', 'Method type', 'select', True, options=[
                          {'value': 'INDEX', 'label': 'Index'}, {'value': 'TABLE', 'label': 'Table'}]),
                      field('handler', 'Handler function', required=True, catalog_kind='function')]
        elif operation_id == 'create' and kind == 'transform':
            fields = [field('data_type', 'Data type', required=True, catalog_kind='type'),
                      field('language', 'Language', required=True, catalog_kind='language'),
                      field('replace', 'Replace existing transform', 'boolean'),
                      field('from_sql', 'FROM SQL function', 'json', help='Function and argument_types object.'),
                      field('to_sql', 'TO SQL function', 'json', help='Function and argument_types object. At least one direction is required.')]
        elif operation_id == 'create':
            fields = [
                field('schema', 'Schema', required=True),
                field('name', 'Name', required=True),
            ]
            if kind == 'conversion':
                fields.extend((
                    field('source_encoding', 'Source encoding', required=True),
                    field('target_encoding', 'Target encoding', required=True),
                    field('function', 'Conversion function',
                          required=True, catalog_kind='function'),
                    field('default', 'Default conversion', 'boolean'),
                ))
            else:
                fields.append(field(
                    'index_method', 'Index access method',
                    required=True, catalog_kind='access-method',
                ))
                if kind == 'operator-class':
                    fields.extend((
                        field('data_type', 'Indexed data type',
                              required=True, catalog_kind='type'),
                        field('family', 'Operator family',
                              catalog_kind='operator-family'),
                        field('default', 'Default operator class', 'boolean'),
                        field('storage_type', 'Storage data type',
                              catalog_kind='type'),
                        field('operators', 'Strategy operators', 'json', help=(
                            'Array of strategy, operator, optional operand_types (two types), '
                            'and optional sort_family. Use [] when the access method needs no operators.')),
                        field('functions', 'Support functions', 'json', help=(
                            'Array of support, function, argument_types, and optional operand_types. '
                            'Example: [{"support":1,"function":"pg_catalog.btint4cmp",'
                            '"argument_types":["pg_catalog.int4","pg_catalog.int4"]}]')),
                    ))
        elif operation_id == 'alter':
            fields = [
                field('action', 'Alter action', 'select', True, options=[
                    {'value': 'owner', 'label': 'Change owner'},
                    {'value': 'rename', 'label': 'Rename'},
                    {'value': 'schema', 'label': 'Move to schema'},
                ]),
                field('value', 'New owner, name, or schema', required=kind != 'operator-family'),
            ]
            if kind == 'operator-family':
                fields[1]['required'] = True
                fields[1]['visible_when'] = {'field_id': 'action', 'in': ['owner', 'rename', 'schema']}
                fields[0]['options'].extend([
                    {'value': 'add_members', 'label': 'Add members'},
                    {'value': 'drop_members', 'label': 'Remove members'}])
                fields.extend([
                    field('operators', 'Added operators', 'json', visible_when={'field_id': 'action', 'equals': 'add_members'}, help='Strategy, operator and operand_types entries.'),
                    field('functions', 'Added functions', 'json', visible_when={'field_id': 'action', 'equals': 'add_members'}, help='Support number, function, argument_types and operand_types entries.'),
                    field('members', 'Removed members', 'json', required=True, visible_when={'field_id': 'action', 'equals': 'drop_members'}, help='Kind (OPERATOR/FUNCTION), number and two operand_types per entry.')])
            if kind == 'aggregate':
                fields[0]['options'].append({'value': 'comment', 'label': 'Set or remove comment'})
                fields[1].update(label='New owner, name, schema or comment', required=False)
        else:
            fields = [
                field('cascade', 'Drop dependent objects', 'boolean'),
                field('confirmation', 'Type object name to confirm',
                      required=True),
            ]
        return {
            'form_id': f'postgresql-{kind}-{operation_id}',
            'form_key': f'native:postgresql:{"database" if kind in {"access-method", "transform"} else "schema"}:{kind}',
            'title': f'{operation_id.title()} {title}',
            'fields': fields,
        }
    for kind, admitted in admitted_operations.items():
        resource = resources.get(kind)
        if resource is None:
            resource = {
                'resource_kind': kind,
                'title': titles.get(kind, kind.replace('-', ' ').title()),
                'operations': [],
            }
            result.setdefault('objects', []).append(resource)
            resources[kind] = resource
        existing = {
            operation['operation_id']: operation
            for operation in resource.get('operations', [])
            if operation['operation_id'] in admitted
        }
        for operation_id in admitted:
            operation = existing.get(operation_id, {
                'operation_id': operation_id,
                'title': operation_id.replace('-', ' ').title(),
                'mutation_class': mutation_classes[operation_id],
                'form_id': 'postgresql-preserved-route',
                'target_required': operation_id not in {'create', 'import-server-file', 'install-drop-namespace-guard'},
                'confirmation_required': operation_id in {
                    'delete', 'drop', 'truncate', 'export-server-file', 'resolve',
                    # Installs a function into pg_catalog: the descriptor says confirm, so the plan must too (item 17).
                    'install-drop-namespace-guard',
                },
            })
            if kind in {'parameter-acl','default-privileges','prepared-transaction','privilege'}:operation['target_required']=False
            if kind == 'privilege':
                # A privilege change is reviewed and confirmed; REVOKE ... CASCADE reaches other roles' grants.
                operation['confirmation_required'] = True
            if operation_id in maintenance.get(kind, ()):
                operation['form'] = maintenance_form(
                    kind, operation_id, lambda *a, **k: native_field(*a, **k))
                operation['execution_route'] = 'provider-native'
                operation['mutation_class'] = mutation_classes[operation_id]
                operation['confirmation_required'] = (kind, operation_id) in CONFIRMED
                # Server operations act on the connection's server (M6).
                operation['target_required'] = kind != 'server'
            elif kind in native_form_kinds and not (
                    kind in {'sequence', 'extension', 'row-policy',
                             'schema', 'database', 'domain', 'type',
                             'view', 'materialized-view', 'function',
                             'procedure', 'index', 'trigger',
                             'event-trigger', 'rule', 'role',
                             'tablespace', 'cast', 'collation',
                             'language', 'foreign-data-wrapper',
                             'foreign-server', 'user-mapping',
                             'publication', 'subscription',
                             'text-search-configuration',
                             'text-search-dictionary', 'text-search-parser',
                             'text-search-template', 'pgagent-job',
                             'column', 'constraint', 'table',
                             'partitioned-table', 'foreign-table'} and
                    operation_id == 'inspect') and not (
                    kind in {'table', 'partitioned-table', 'foreign-table'}
                    and operation_id in {'insert', 'update', 'delete'}):
                # The table's data operations stay with the inherited grid
                # (M7 edits the table itself natively).
                # Object-family inspection is the provider tree's own (M3);
                # database drop joined the editor with FORCE (M6).
                operation['form'] = native_form(
                    kind, operation_id, resource['title']
                )
                operation['execution_route'] = 'provider-native'
            else:
                operation['form'] = {
                    'form_id': 'postgresql-preserved-route',
                    'title': f'{operation_id.title()} {resource["title"]}',
                    'fields': [],
                    'external_surface': SURFACE_ID,
                }
                operation['execution_route'] = 'legacy-preserved'
            existing[operation_id] = operation
        resource['operations'] = [
            existing[operation_id]
            for operation_id in sorted(admitted)
        ]
    result['objects'] = [
        resource for resource in result.get('objects', [])
        if resource['resource_kind'] in admitted_operations
    ]
    return result


def _matched_files(root, patterns):
    files = set()
    for pattern in patterns:
        files.update(path for path in root.glob(pattern) if path.is_file())
    return sorted(files)


def audit_preserved_surface(root):
    """Inventory required native assets and bind their contents to a digest."""
    root = Path(root).resolve()
    concepts = {}
    missing = []
    surface_hash = hashlib.sha256()
    for concept_id, definition in PRESERVED_SURFACE_CONCEPTS.items():
        groups = {}
        concept_files = set()
        for group_id, patterns in definition['asset_patterns'].items():
            files = _matched_files(root, patterns)
            if not files:
                missing.append(f'{concept_id}:{group_id}')
            relative = [str(path.relative_to(root)) for path in files]
            groups[group_id] = {
                'count': len(relative),
                'files': relative,
            }
            concept_files.update(files)
        for path in sorted(concept_files):
            relative = str(path.relative_to(root))
            surface_hash.update(relative.encode('utf-8'))
            surface_hash.update(b'\0')
            surface_hash.update(path.read_bytes())
            surface_hash.update(b'\0')
        concepts[concept_id] = {
            'status': 'passed' if all(
                group['count'] for group in groups.values()
            ) else 'failed',
            'asset_groups': groups,
            'operations': {
                kind: list(operations)
                for kind, operations in definition[
                    'operation_obligations'].items()
            },
        }
    return {
        'schema': SURFACE_SCHEMA,
        'surface_id': SURFACE_ID,
        'concept_count': len(concepts),
        'concepts': concepts,
        'missing_asset_groups': missing,
        'surface_sha256': surface_hash.hexdigest(),
        'passed': not missing,
    }


__all__ = (
    'PRESERVED_SURFACE_CONCEPTS', 'SURFACE_ID', 'SURFACE_SCHEMA',
    'adapt_catalog', 'audit_preserved_surface', 'concept_declarations',
    'preserved_operations',
)
