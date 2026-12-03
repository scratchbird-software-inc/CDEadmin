"""Neutral catalog model for MySQL and MariaDB captured metadata (fixture-based, no live server)."""
import pytest
from pgadmin.cdeadmin.workspace.catalog_model import build_model
from pgadmin.cdeadmin.workspace.catalog_model_mysql import build_tables

PROV = {'endpoint_id': 'ep', 'database_target_id': 't'}


def rel(kind, name, children, db='demo'):
    return {'resource_id': 'mysql:' + db + ':' + name, 'resource_kind': kind, 'display_name': name,
            'display_path': [db, name], 'native': {'database': db, 'children': children}}


def col(name, ctype, pos, nullable='YES', default=None):
    return {'column_name': name, 'column_type': ctype, 'ordinal_position': pos,
            'is_nullable': nullable, 'column_default': default}


def items(extra_fk_target=True):
    customer = rel('table', 'customer', {
        'COLUMNS': [col('id', 'bigint', 1, 'NO'), col('email', 'varchar(50)', 2, 'NO'),
                    col('score', 'decimal(10,2)', 3, 'YES', '0.00')],
        'KEY_COLUMN_USAGE': [{'constraint_name': 'PRIMARY', 'column_name': 'id', 'ordinal_position': 1}],
        'STATISTICS': [
            {'index_name': 'PRIMARY', 'column_name': 'id', 'seq_in_index': 1, 'non_unique': 0},
            {'index_name': 'ux_email', 'column_name': 'email', 'seq_in_index': 1, 'non_unique': 0}]})
    link = rel('table', 'order_line', {
        'COLUMNS': [col('order_id', 'int', 1, 'NO'), col('line_no', 'int', 2, 'NO'),
                    col('customer_id', 'bigint', 3)],
        'KEY_COLUMN_USAGE': [
            {'constraint_name': 'PRIMARY', 'column_name': 'line_no', 'ordinal_position': 2},
            {'constraint_name': 'PRIMARY', 'column_name': 'order_id', 'ordinal_position': 1},
            {'constraint_name': 'fk_cust', 'column_name': 'customer_id', 'ordinal_position': 1,
             'referenced_table_schema': 'demo', 'referenced_table_name': 'customer',
             'referenced_column_name': 'id'},
            {'constraint_name': 'fk_gone', 'column_name': 'order_id', 'ordinal_position': 1,
             'referenced_table_schema': 'demo', 'referenced_table_name': 'missing',
             'referenced_column_name': 'id'}],
        'REFERENTIAL_CONSTRAINTS': [
            {'constraint_schema': 'demo', 'constraint_name': 'fk_cust', 'table_name': 'order_line',
             'delete_rule': 'CASCADE', 'update_rule': 'RESTRICT'}],
        'STATISTICS': [
            {'index_name': 'PRIMARY', 'column_name': 'order_id', 'seq_in_index': 1, 'non_unique': 0},
            {'index_name': 'PRIMARY', 'column_name': 'line_no', 'seq_in_index': 2, 'non_unique': 0},
            {'index_name': 'ix_cust', 'column_name': 'customer_id', 'seq_in_index': 1, 'non_unique': 1}]})
    view = rel('view', 'v_customer', {'COLUMNS': [col('id', 'bigint', 1)]})
    return [{'resource_id': 'db', 'resource_kind': 'database', 'display_name': 'demo',
             'display_path': ['demo'], 'native': {'database': 'demo'}}, link, view, customer]


@pytest.mark.parametrize('engine', ['mysql', 'mariadb'])
def test_model_shape(engine):
    # Native metadata is read from either the 'native' key or extensions[engine]['native'].
    data = items()
    if engine == 'mariadb':
        for row in data:
            row['extensions'] = {'mariadb': {'native': row.pop('native')}}
    model = build_model(engine, data, PROV)
    assert model['engine'] == engine
    names = [t['name'] for t in model['tables']]
    assert names == ['customer', 'order_line', 'v_customer']
    cust, line, view = model['tables']
    assert cust['kind'] == 'table' and view['kind'] == 'view' and cust['schema'] == 'demo'
    f = {x['name']: x for x in cust['fields']}
    assert f['id']['pk'] and f['id']['nullable'] is False and f['id']['datatype'] == 'bigint'
    assert f['email']['unique'] and f['email']['datatype'] == 'varchar(50)' and not f['email']['pk']
    assert f['score']['datatype'] == 'decimal(10,2)' and f['score']['default'] == '0.00'
    assert cust['indexes'] == [{'name': 'ux_email', 'columns': ['email'], 'unique': True}]
    lf = {x['name']: x for x in line['fields']}
    assert [x['name'] for x in line['fields']] == ['order_id', 'line_no', 'customer_id']
    assert lf['order_id']['pk'] and lf['line_no']['pk'] and not lf['customer_id']['pk']
    assert lf['customer_id']['references'] == ''  # foreign keys are carried only in foreign_keys (catalog_model.build_model)
    assert line['foreign_keys'] == [{'name': 'fk_cust', 'columns': ['customer_id'],
        'ref_table': 'customer', 'ref_columns': ['id'], 'on_delete': 'CASCADE', 'on_update': 'RESTRICT'}]
    assert line['indexes'] == [{'name': 'ix_cust', 'columns': ['customer_id'], 'unique': False}]
    assert any('fk_gone' in w and 'outside the capture' in w for w in model['warnings'])
    assert view['fields'][0]['name'] == 'id' and view['foreign_keys'] == []


def test_missing_actions_default_with_warning_and_cross_schema():
    data = items()
    data[1]['native']['children'].pop('REFERENTIAL_CONSTRAINTS')
    other = rel('table', 'other', {'COLUMNS': [col('id', 'int', 1, 'NO')]}, db='audit')
    other['native']['children']['KEY_COLUMN_USAGE'] = [{'constraint_name': 'fk_x', 'column_name': 'id',
        'ordinal_position': 1, 'referenced_table_schema': 'demo', 'referenced_table_name': 'customer',
        'referenced_column_name': 'id'}]
    tables, warnings = build_tables('mysql', data + [other], PROV)
    line = next(t for t in tables if t['name'] == 'order_line')
    assert line['foreign_keys'][0]['on_delete'] == 'NO ACTION'
    assert next(t for t in tables if t['schema'] == 'audit')['foreign_keys'][0]['ref_table'] == 'demo.customer'
    assert any('Referential actions were not captured' in w for w in warnings)


def test_mariadb_null_default_and_determinism():
    data = items()
    data[3]['native']['children']['COLUMNS'][2]['column_default'] = 'NULL'
    tables, _ = build_tables('mariadb', [dict(r, extensions={'mariadb': {'native': r['native']}}) for r in data], PROV)
    assert next(t for t in tables if t['name'] == 'customer')['fields'][2]['default'] == ''
    assert build_tables('mysql', data, PROV) == build_tables('mysql', list(reversed(data)), PROV)


def test_unsupported_engine():
    with pytest.raises(ValueError):
        build_tables('oracle', [], PROV)


def test_from_real_capture_fixture():
    from pgadmin.cdeadmin.providers.mysql_family.mysql_catalog import capture
    from test_mysql_catalog import Connection
    resources = capture(Connection(), 'demo')['resources']
    model = build_model('mysql', resources, PROV)
    assert [t['name'] for t in model['tables']] == ['a:`b']
    assert model['tables'][0]['fields'][0]['datatype'] == 'bigint'
