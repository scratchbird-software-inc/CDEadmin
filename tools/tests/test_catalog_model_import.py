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
