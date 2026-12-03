import config  # noqa: F401  (puts web/ on sys.path)
import pytest
from pgadmin.cdeadmin.workspace.catalog_model import build_model
from pgadmin.cdeadmin.workspace.catalog_model_firebird import build_tables

PROV = {'endpoint_id': 'e', 'database_target_id': 'd'}


def row(kind, name, parent=None, **native):
    path = [parent, name] if parent else [name]
    return {'resource_id': kind + ':' + ':'.join(path), 'resource_kind': kind, 'display_name': name,
            'display_path': path, 'native': native}


def seg(*names):
    return [{'field_name': n, 'position': i} for i, n in enumerate(names)]


def fixture():
    return [
        row('table', 'ORDERS'), row('table', 'CUSTOMER'), row('table', 'LINE'), row('view', 'V_CUST'),
        row('column', 'ID', 'CUSTOMER', field_type=8, field_scale=0, position=0),
        row('column', 'EMAIL', 'CUSTOMER', field_type=37, field_scale=0, field_sub_type=0,
            character_length=50, position=1, not_null=1),
        row('column', 'BAL', 'CUSTOMER', field_type=16, field_sub_type=1, field_scale=-2, field_precision=18,
            position=2, default_source='DEFAULT 0'),
        row('column', 'NOTE', 'CUSTOMER', field_type=261, field_sub_type=1, position=3),
        row('column', 'ID', 'ORDERS', field_type=8, field_scale=0, position=0),
        row('column', 'CUSTOMER_ID', 'ORDERS', field_type=8, field_scale=0, position=1),
        row('column', 'ORDER_DATE', 'ORDERS', field_type=12, field_scale=0, position=2),
        row('column', 'ORDER_ID', 'LINE', field_type=8, field_scale=0, position=0),
        row('column', 'LINE_NO', 'LINE', field_type=8, field_scale=0, position=1),
        row('column', 'ID', 'V_CUST', field_type=8, field_scale=0, position=0),
        row('index', 'RDB$PK_C', 'CUSTOMER', segments=seg('ID'), unique=1),
        row('index', 'RDB$UQ_E', 'CUSTOMER', segments=seg('EMAIL'), unique=1),
        row('index', 'RDB$PK_O', 'ORDERS', segments=seg('ID'), unique=1),
        row('index', 'RDB$FK_O', 'ORDERS', segments=seg('CUSTOMER_ID')),
        row('index', 'IX_DATE', 'ORDERS', segments=seg('ORDER_DATE')),
        row('index', 'RDB$PK_L', 'LINE', segments=seg('ORDER_ID', 'LINE_NO'), unique=1),
        row('constraint', 'PK_C', 'CUSTOMER', constraint_type='PRIMARY KEY', index_name='RDB$PK_C'),
        row('constraint', 'UQ_E', 'CUSTOMER', constraint_type='UNIQUE', index_name='RDB$UQ_E'),
        row('constraint', 'PK_O', 'ORDERS', constraint_type='PRIMARY KEY', index_name='RDB$PK_O'),
        row('constraint', 'PK_L', 'LINE', constraint_type='PRIMARY KEY', index_name='RDB$PK_L'),
        row('constraint', 'FK_O_C', 'ORDERS', constraint_type='FOREIGN KEY', index_name='RDB$FK_O',
            referenced_relation='CUSTOMER', referenced_index='RDB$PK_C',
            delete_rule='CASCADE', update_rule='RESTRICT'),
    ]


def by_name(tables):
    return {t['name']: t for t in tables}


def test_fields_keys_and_types():
    tables, warnings = build_tables('firebird', fixture(), PROV)
    t = by_name(tables)
    assert warnings == []
    cust = {f['name']: f for f in t['CUSTOMER']['fields']}
    assert [f['name'] for f in t['CUSTOMER']['fields']] == ['ID', 'EMAIL', 'BAL', 'NOTE']
    assert cust['ID']['pk'] and not cust['ID']['nullable'] and not cust['ID']['unique']
    assert cust['EMAIL']['datatype'] == 'VARCHAR(50)' and cust['EMAIL']['unique'] and not cust['EMAIL']['nullable']
    assert cust['BAL']['datatype'] == 'NUMERIC(18, 2)' and cust['BAL']['default'] == '0'
    assert cust['BAL']['nullable'] is True
    assert cust['NOTE']['datatype'] == 'BLOB SUB_TYPE 1'
    assert t['CUSTOMER']['schema'] == 'main' and t['CUSTOMER']['kind'] == 'table'


def test_composite_pk():
    t = by_name(build_tables('firebird', fixture(), PROV)[0])
    assert [f['pk'] for f in t['LINE']['fields']] == [True, True]


def test_fk_cascade_and_indexes_exclude_backing():
    t = by_name(build_tables('firebird', fixture(), PROV)[0])
    assert t['ORDERS']['foreign_keys'] == [{'name': 'FK_O_C', 'columns': ['CUSTOMER_ID'], 'ref_table': 'CUSTOMER',
        'ref_columns': ['ID'], 'on_delete': 'CASCADE', 'on_update': 'NO ACTION'}]
    assert t['ORDERS']['indexes'] == [{'name': 'IX_DATE', 'columns': ['ORDER_DATE'], 'unique': False}]
    assert t['CUSTOMER']['indexes'] == []


def test_view_has_columns_only():
    v = by_name(build_tables('firebird', fixture(), PROV)[0])['V_CUST']
    assert v['kind'] == 'view' and v['foreign_keys'] == [] and v['indexes'] == []
    assert [f['name'] for f in v['fields']] == ['ID']


def test_missing_target_and_missing_rules_warn():
    rows = [r for r in fixture() if r['display_name'] != 'CUSTOMER' or r['resource_kind'] != 'table']
    tables, warnings = build_tables('firebird', rows, PROV)
    assert by_name(tables)['ORDERS']['foreign_keys'] == []
    assert any('outside the capture' in w for w in warnings)
    rows = fixture()
    for r in rows:
        if r['display_name'] == 'FK_O_C':
            del r['native']['delete_rule'], r['native']['update_rule']
    tables, warnings = build_tables('firebird', rows, PROV)
    fk = by_name(tables)['ORDERS']['foreign_keys'][0]
    assert fk['on_delete'] == fk['on_update'] == 'NO ACTION'
    assert sum('NO ACTION assumed' in w for w in warnings) == 2


def test_dispatcher_sorted_and_deterministic():
    model = build_model('firebird', fixture(), PROV)
    assert model['engine'] == 'firebird'
    assert [t['name'] for t in model['tables']] == ['CUSTOMER', 'LINE', 'ORDERS', 'V_CUST']
    assert model == build_model('firebird', list(reversed(fixture())), PROV)


def test_no_columns_warns():
    tables, warnings = build_tables('firebird', [row('table', 'T')], PROV)
    assert tables[0]['fields'] == [] and warnings == ['Column metadata unavailable: T']
