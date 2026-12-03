"""The neutral catalog model is accepted by the ERD import, and the export hands it over on request."""
import test_catalog_model_embedded as embedded  # noqa: F401  (also makes pgadmin importable)
from pgadmin.cdeadmin.design_store.erd_extensions import _introspect_catalog_tables
from pgadmin.cdeadmin.workspace import catalog_model


def test_model_tables_are_what_the_erd_import_reads(tmp_path):
    model = catalog_model.build_model('sqlite', embedded.sqlite_items(tmp_path), embedded.PROV)
    tables, loss = _introspect_catalog_tables({'tables': model['tables'], 'endpoint_id': '7'},
                                              default_engine='sqlite')
    by_name = {table['name']: table for table in tables}
    assert set(by_name) == {'cust', 'line', 'ord', 'v'}
    assert by_name['ord']['foreign_keys'][0]['ref_table'] in {'line', 'cust'}
    assert [field['name'] for field in by_name['cust']['fields'] if field['pk']] == ['id']
    assert not any(item['code'] == 'catalog_snapshot_empty' for item in loss)


def test_model_flag_is_off_unless_requested_and_resets():
    assert catalog_model.is_requested() is False
    with catalog_model.requested():
        assert catalog_model.is_requested() is True
    assert catalog_model.is_requested() is False


def test_export_carries_the_model_only_when_requested(tmp_path):
    from pgadmin.cdeadmin.workspace.firebird_catalog_export import build_export
    items = embedded.sqlite_items(tmp_path)
    args = dict(endpoint_id='e', target_id='t', generation='g', engine='sqlite')
    assert 'catalog_model' not in build_export(items, **args)
    with catalog_model.requested():
        exported = build_export(items, **args)
    assert {t['name'] for t in exported['catalog_model']['tables']} == {'cust', 'line', 'ord', 'v'}


def test_each_foreign_key_is_imported_once(tmp_path):
    """A single-column key was drawn twice when fields also carried 'references'."""
    model = catalog_model.build_model('sqlite', embedded.sqlite_items(tmp_path), embedded.PROV)
    order = next(t for t in model['tables'] if t['name'] == 'ord')
    assert all(field['references'] == '' for field in order['fields'])
    tables, _loss = _introspect_catalog_tables({'tables': model['tables']}, default_engine='sqlite')
    imported = next(t for t in tables if t['name'] == 'ord')
    assert len(imported['foreign_keys']) == 2
    assert sorted(fk['ref_table'] for fk in imported['foreign_keys']) == ['cust', 'line']


def test_a_preserved_postgresql_registration_is_read_like_a_verified_one():
    from pgadmin.cdeadmin.workspace.catalog_diagrams import ENGINES
    assert ENGINES['postgresql-unverified-registration'] == ENGINES['postgresql-native'] == 'postgresql'
    assert set(ENGINES.values()) == set(catalog_model.MODEL_ENGINES)
