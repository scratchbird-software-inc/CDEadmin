"""PostgreSQL catalog capture -> neutral ERD table model."""
from tools.cdeadmin_firebird_admin_mapping_gate import _create_client  # noqa: F401
from pgadmin.cdeadmin.workspace import catalog_model
from pgadmin.cdeadmin.workspace.catalog_model_postgresql import build_tables

PROV = {'endpoint_id': 'ep', 'database_target_id': 'postgresql-database:42'}


def rel(oid, schema, name, cols, kind='table'):
    attrs = [dict(attnum=i, attname=n, formatted_type=t, attnotnull=nn, **extra)
             for i, (n, t, nn, extra) in enumerate(cols, 1)]
    return {'resource_id': f'postgresql:pg_class:{oid}', 'resource_kind': kind, 'display_name': name,
            'display_path': ['db', schema, name],
            'native': {'catalog': 'pg_class', 'oid': oid, 'schema': schema,
                       'children': {'pg_attribute': attrs}}}


def con(oid, name, contype, src, keys, tgt=0, fkeys=(), dele='a', upd='a'):
    return {'resource_id': f'postgresql:pg_constraint:{oid}', 'resource_kind': 'constraint',
            'display_name': name, 'native': {'catalog': 'pg_constraint', 'catalog_row': {
                'conname': name, 'contype': contype, 'conrelid': str(src), 'confrelid': str(tgt),
                'conkey': list(keys), 'confkey': list(fkeys), 'confdeltype': dele, 'confupdtype': upd}}}


def index(oid, name, table, keys, unique=False, primary=False, pred=None):
    owner = {'customer': 1, 'orders': 2}[table]
    return {'resource_id': f'postgresql:pg_class:{oid}', 'resource_kind': 'index', 'display_name': name,
            'display_path': ['db', 'public', table, name],
            'native': {'catalog': 'pg_class', 'oid': oid, 'children': {'pg_index': [
                {'indrelid': owner, 'indkey': keys, 'indisunique': unique, 'indisprimary': primary,
                 'indpred': pred}]}}}


def items():
    return [
        rel(1, 'public', 'customer', [('id', 'bigint', True, {}), ('email', 'text', False, {}),
                                       ('tags', 'text[]', False, {'attndims': 1}),
                                       ('created', 'timestamp with time zone', True,
                                        {'default_expression': 'now()'})]),
        rel(2, 'public', 'orders', [('a', 'integer', True, {}), ('b', 'integer', True, {}),
                                     ('customer_id', 'bigint', False, {})]),
        rel(3, 'audit', 'log', [('id', 'integer', True, {}), ('customer_id', 'bigint', False, {})]),
        rel(4, 'public', 'v_customer', [('id', 'bigint', False, {})], 'view'),
        rel(5, 'public', 'mv', [('id', 'bigint', False, {})], 'materialized-view'),
        con(10, 'customer_pkey', 'p', 1, [1]),
        con(11, 'customer_email_key', 'u', 1, [2]),
        con(12, 'orders_pkey', 'p', 2, [1, 2]),
        con(13, 'orders_customer_fk', 'f', 2, [3], 1, [1], dele='c', upd='n'),
        con(14, 'log_customer_fk', 'f', 3, [2], 1, [1], dele='d', upd='r'),
        con(15, 'orders_missing_fk', 'f', 2, [3], 999, [1]),
        index(20, 'ix_orders_cust', 'orders', [3]),
    ]


def test_model_shape_and_facts():
    tables, warnings = build_tables('postgresql', items(), PROV)
    by = {(t['schema'], t['name']): t for t in tables}
    cust = {f['name']: f for f in by[('public', 'customer')]['fields']}
    assert cust['id']['pk'] and not cust['id']['nullable'] and cust['id']['datatype'] == 'bigint'
    assert cust['email']['unique'] and cust['email']['nullable'] and not cust['email']['pk']
    assert cust['tags']['datatype'] == 'text[]'
    assert cust['created']['default'] == 'now()' and cust['id']['default'] == ''
    orders = by[('public', 'orders')]
    assert [f['name'] for f in orders['fields'] if f['pk']] == ['a', 'b']
    fk = orders['foreign_keys'][0]
    assert fk == {'name': 'orders_customer_fk', 'columns': ['customer_id'], 'ref_table': 'customer',
                  'ref_columns': ['id'], 'on_delete': 'CASCADE', 'on_update': 'SET NULL'}
    assert len(orders['foreign_keys']) == 1
    assert [f['references'] for f in orders['fields']] == ['', '', 'customer.id']
    assert any('OID 999' in w for w in warnings)
    assert orders['indexes'] == [{'name': 'ix_orders_cust', 'columns': ['customer_id'], 'unique': False}]


def test_cross_schema_fk_and_kinds():
    tables, _ = build_tables('postgresql', items(), PROV)
    by = {(t['schema'], t['name']): t for t in tables}
    fk = by[('audit', 'log')]['foreign_keys'][0]
    assert fk['ref_table'] == 'public.customer'
    assert (fk['on_delete'], fk['on_update']) == ('SET DEFAULT', 'RESTRICT')
    assert by[('public', 'v_customer')]['kind'] == 'view' and by[('public', 'mv')]['kind'] == 'view'
    assert by[('public', 'customer')]['kind'] == 'table'
    assert by[('public', 'customer')]['resource_id'] == 'postgresql:pg_class:1'


def test_unique_index_and_expression_index_warning():
    rows = items() + [index(21, 'ux_email', 'customer', [2], unique=True),
                      index(22, 'ix_expr', 'customer', [0])]
    tables, warnings = build_tables('postgresql', rows, PROV)
    cust = next(t for t in tables if t['name'] == 'customer')
    assert {'name': 'ux_email', 'columns': ['email'], 'unique': True} in cust['indexes']
    assert any('ix_expr' in w for w in warnings)


def test_dispatcher_sorted_and_deterministic():
    model = catalog_model.build_model('postgresql', items(), PROV)
    assert model['engine'] == 'postgresql'
    keys = [(t['schema'], t['name']) for t in model['tables']]
    assert keys == sorted(keys) and keys[0] == ('audit', 'log')
    assert model == catalog_model.build_model('postgresql', list(reversed(items())), PROV)
