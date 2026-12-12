"""Database descriptor inputs retain native option types through the real facade."""
from copy import deepcopy
import json
import pytest
from test_cdeadmin_visual_admin import Permissions, context
from test_cdeadmin_relational_visual_admin import AdministrationClient
from pgadmin.cdeadmin.providers.mysql_family.provider import MYSQL_ADMINISTRATION, MySQLDBAPIClient
from pgadmin.cdeadmin.providers.mysql_family.database_inputs import normalize, OPERATIONS
from pgadmin.cdeadmin.visual_admin import ProviderVisualAdministration
from pgadmin.cdeadmin.visual_admin.catalog import catalog_for_engine
from pgadmin.cdeadmin.sdk import RelationalClientError
from ui_descriptor_roundtrip import backend_draft, engine_operations, operation_draft

DECLARED = engine_operations('mysql')
TARGET = {'resource_kind': 'database', 'display_name': 'inventory', 'display_path': ['inventory']}
ROUTE = {'host': 'owned', 'database': 'inventory', 'tool_workspace': '/owned'}


class Client(AdministrationClient):
    admin_operation_field_contract = MySQLDBAPIClient.admin_operation_field_contract


def service():
    return ProviderVisualAdministration(context(), Permissions({'data_read', 'data_write', 'administer', 'maintenance_admin', 'backup_admin', 'restore_admin'}), 'mysql', '9.7.0', Client(MYSQL_ADMINISTRATION))


def payload(operation, values=None):
    declaration = DECLARED[operation + '@database']
    values = operation_draft(declaration, values, 'inventory')
    draft = backend_draft({'tabs': [{'fields': declaration['fields']}]}, values)
    return {'resource_kind': 'database', 'operation_id': operation, 'target_resource': TARGET,
            'draft': draft, '_provider_route': ROUTE}


@pytest.mark.parametrize('operation', sorted(OPERATIONS))
def test_each_database_operation_reaches_descriptor_fields_and_existing_permissions(operation):
    values = {'path': 'dump', 'tables': [{'value': 't`雪'}]}
    if operation in {'backup_logical', 'restore_logical', 'verify_logical'}:
        values = {'path': 'dump'}
    value = payload(operation, values)
    admitted = service().validate(value)
    assert admitted['valid'], admitted['errors']
    assert service().plan(value)['state'] == 'ready'
    database = next(row for row in MYSQL_ADMINISTRATION.catalog(catalog_for_engine('mysql'))['objects']
                    if row['resource_kind'] == 'database')
    catalog_operation = next(row for row in database['operations'] if row['operation_id'] == operation)
    assert catalog_operation['form']['form_id'] == 'mysql.database.' + operation
    assert catalog_operation['required_permissions']
    assert DECLARED[operation+'@database']['status'] == 'complete'


@pytest.mark.parametrize('operation', ['backup_logical', 'restore_logical'])
def test_native_dump_form_offers_only_options_the_native_dumper_implements(operation):
    from pgadmin.cdeadmin.providers.mysql_family import native_dump
    fields = {f['field_id'] for f in DECLARED[operation+'@database']['fields']}
    if operation == 'backup_logical':
        assert fields - {'path', 'dry_run'} <= set(native_dump.DEFAULT_OPTIONS)
        # nothing the native dumper cannot do is offered
        assert not fields & {'ddl_only', 'data_only', 'chunking', 'compression', 'where', 'partitions', 'max_rate'}
    else:
        assert fields == {'path', 'confirmation', 'abort_on_error', 'show_warnings', 'checksum', 'dry_run'}


def test_native_table_lists_are_optional_and_validated():
    value = payload('backup_logical', {'path': 'dump'})
    assert 'include_tables' not in value['draft'] or value['draft']['include_tables'] == []
    value = payload('backup_logical', {'path': 'dump', 'include_tables': [{'value': 't`雪'}]})
    assert service().validate(value)['valid']
    value['draft']['include_tables'] = 'not-a-list'
    assert not service().validate(value)['valid']


@pytest.mark.parametrize('operation,changes', [
    ('backup_logical', {'single_transaction': True, 'lock_all_tables': True}),
    ('backup_logical', {'include_schema': False, 'include_data': False}),
    ('backup_logical', {'replication_position': 'EVERYTHING'}),
    ('backup_logical', {'threads': True}), ('backup_logical', {'threads': 0}),
    ('restore_logical', {'confirmation': 'other'}), ('verify_logical', {'compare_live': 'yes'}),
    ('restore_logical', {'abort_on_error': 'no'})])
def test_typed_controls_do_not_bypass_native_conflicts_or_confirmation(operation, changes):
    assert not service().validate(payload(operation, {'path': 'dump', **changes}))['valid']


def test_native_backup_refuses_options_it_does_not_have():
    value = payload('backup_logical', {'path': 'dump'})
    value['draft']['ddl_only'] = True
    assert not service().validate(value)['valid']


def histogram(kind='singleton', data_type='int', rows=None):
    return {'tables': [{'value': 't'}], 'histogram_action': 'UPDATE',
            'histogram_columns': [{'value': 'v'}], 'histogram_source': 'IMPORT',
            'histogram_type': kind, 'histogram_data_type': data_type,
            'histogram_bucket_rows': rows or [{'lower': '1', 'frequency': 1}]}


@pytest.mark.parametrize('kind,rows,expected', [('singleton', [{'lower': str(2**64-1), 'frequency': 1}], [[2**64-1, 1.0]]),
    ('equi-height', [{'lower': '1', 'upper': str(2**64-1), 'frequency': .75, 'distinct': str(2**64-1)}], [[1, 2**64-1, .75, 2**64-1]])])
def test_typed_histogram_buckets_preserve_exact_unsigned_endpoints_and_counts(kind, rows, expected):
    request = payload('analyze_tables', histogram(kind, 'uint', rows))
    admitted = service().validate(request)
    assert admitted['valid'], admitted['errors']
    imported = normalize('analyze_tables', admitted['draft'])['histogram_data']
    assert imported['buckets'] == expected
    assert type(imported['sampling-rate']) is type(imported['null-values']) is float
    plan = MYSQL_ADMINISTRATION.plan({**request, 'draft': admitted['draft']})
    sql = plan['command_preview']['statements'][0]['source']
    assert str(2**64-1) in sql and 'USING DATA' in sql


@pytest.mark.parametrize('data_type,text,expected', [('int', str(-(2**63)), -(2**63)), ('enum', '1', 1),
    ('set', '2', 2), ('double', '1e-300', 1e-300), ('decimal', '0.125', .125),
    ('string', 'base64:type254:6Zuq', 'base64:type254:6Zuq'), ('date', '2026-10-26', '2026-10-26'),
    ('time', '01:02:03.123456', '01:02:03.123456'), ('datetime', '2026-10-26 01:02:03', '2026-10-26 01:02:03')])
def test_every_native_histogram_value_family_has_a_typed_transport(data_type, text, expected):
    request = payload('analyze_tables', histogram(data_type=data_type, rows=[{'lower': text, 'frequency': 1}]))
    assert service().validate(request)['valid']
    assert normalize('analyze_tables', request['draft'])['histogram_data']['buckets'] == [[expected, 1.0]]


@pytest.mark.parametrize('row', [{'lower': '1', 'frequency': True}, {'lower': str(2**64), 'frequency': 1},
    {'lower': '01', 'frequency': 1}, {'lower': '1', 'frequency': float('nan')},
    {'lower': '1', 'frequency': 1, 'extra': 'ignored'}, {'lower': '1', 'upper': '2', 'frequency': 1}])
def test_invalid_histogram_records_fail_before_native_dispatch(row):
    request = payload('analyze_tables', histogram(data_type='uint', rows=[row]))
    assert not service().validate(request)['valid']


def test_original_exported_histograms_are_not_reinterpreted_as_grid_records():
    exported = {'histogram-type': 'singleton', 'data-type': 'int', 'buckets': [[1, 1.0]],
                'sampling-rate': 1.0, 'null-values': 0.0, 'auto-update': False,
                'number-of-buckets-specified': 100, 'collation-id': 8}
    request = payload('analyze_tables', {'tables': ['t'], 'histogram_action': 'UPDATE', 'histogram_columns': ['v']})
    request['draft']['histogram_data'] = exported
    assert service().validate(request)['valid']
    before = deepcopy(exported)
    assert normalize('analyze_tables', request['draft'])['histogram_data'] == before
    request['draft']['histogram_data'] = json.dumps(exported)
    assert service().validate(request)['valid']


def test_empty_histogram_keeps_numeric_frequency_types_required_by_mysql():
    request = payload('analyze_tables', {**histogram(), 'histogram_bucket_rows': []})
    imported = normalize('analyze_tables', request['draft'])['histogram_data']
    assert imported['buckets'] == []
    assert type(imported['sampling-rate']) is type(imported['null-values']) is float


def test_retired_dump_browser_gate_fails_explicitly_before_creating_a_fixture(tmp_path):
    from cdeadmin_mysql_dump_verification_qualification import qualify
    with pytest.raises(RuntimeError, match='Decision12'):
        qualify(tmp_path/'unused', '/unused/mysqlsh', browser_binary='/unused/browser')
    assert not list(tmp_path.iterdir())


def test_retired_backup_browser_gate_cannot_claim_the_empty_fallback_is_a_form():
    from cdeadmin_mysql_backup_restore_ui_gate import _operations
    with pytest.raises(RuntimeError, match='Decision12'):
        _operations()
