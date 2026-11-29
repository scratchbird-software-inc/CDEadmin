"""BI library on the Firebird design store: collections, placement, tags, trash."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401
from test_design_store import SAMPLE_DDN
from pgadmin.cdeadmin.design_store import (
    DesignStore, DesignStoreConflict, DesignStoreError, DesignStoreNotFound,
)
from pgadmin.cdeadmin.design_store.library import LibraryService

P = 'proj-lib'


@pytest.fixture
def rig(tmp_path):
    store = DesignStore(db_path=tmp_path / 'designs.fdb')
    library = LibraryService(store)

    def design(key, kind='question'):
        return store.create_design(project_id=P, key=key, kind=kind, title=key.title(),
                                   ddn_text=SAMPLE_DDN, actor_id=1)
    return store, library, design


def test_collection_tree_names_and_moves(rig):
    _store, lib, _design = rig
    sales = lib.create_collection(project_id=P, name='Sales', actor_id=1)
    emea = lib.create_collection(project_id=P, name='EMEA', actor_id=1, parent_id=sales['id'])
    with pytest.raises(DesignStoreConflict):
        lib.create_collection(project_id=P, name='EMEA', actor_id=1, parent_id=sales['id'])
    lib.create_collection(project_id=P, name='EMEA', actor_id=1)  # same name, other parent
    tree = lib.collection_tree(P)
    assert [n['name'] for n in tree] == ['EMEA', 'Sales']
    assert [c['name'] for c in tree[1]['children']] == ['EMEA']
    with pytest.raises(DesignStoreConflict):  # into its own descendant
        lib.update_collection(sales['id'], actor_id=1, parent_id=emea['id'])
    moved = lib.update_collection(emea['id'], actor_id=1, name='Europe', parent_id=None)
    assert moved['parent_id'] is None and moved['name'] == 'Europe'


def test_items_placement_pinning_and_root(rig):
    _store, lib, design = rig
    a, b = design('alpha'), design('beta')
    coll = lib.create_collection(project_id=P, name='Ops', actor_id=1)
    assert {i['id'] for i in lib.list_items(P, collection_id=None)} == {a['id'], b['id']}
    lib.place_item(a['id'], collection_id=coll['id'], actor_id=1, pinned=True)
    assert [i['id'] for i in lib.list_items(P, collection_id=coll['id'])] == [a['id']]
    assert [i['id'] for i in lib.list_items(P, collection_id=None)] == [b['id']]
    assert lib.list_items(P)[0]['id'] == a['id']  # pinned first
    assert lib.list_collections(P)[0]['item_count'] == 1
    with pytest.raises(DesignStoreNotFound):
        lib.place_item('missing', collection_id=None, actor_id=1)


def test_tags_filter_rename_and_delete(rig):
    _store, lib, design = rig
    a, b = design('alpha'), design('beta')
    lib.tag_item(a['id'], 'finance', project_id=P, actor_id=1)
    lib.tag_item(a['id'], 'finance', project_id=P, actor_id=1)  # idempotent
    lib.tag_item(b['id'], 'finance', project_id=P, actor_id=1)
    lib.tag_item(b['id'], 'daily', project_id=P, actor_id=1)
    assert {t['name']: t['item_count'] for t in lib.list_tags(P)} == {'finance': 2, 'daily': 1}
    assert {i['id'] for i in lib.list_items(P, tag='daily')} == {b['id']}
    lib.rename_tag(P, 'daily', 'nightly')
    with pytest.raises(DesignStoreConflict):
        lib.rename_tag(P, 'nightly', 'finance')
    assert lib.untag_item(b['id'], 'finance', project_id=P)
    assert lib.delete_tag(P, 'nightly')
    assert [i['id'] for i in lib.list_items(P, tag='finance')] == [a['id']]
    assert lib.list_items(P, tag='nightly') == []


def test_item_trash_restore_and_typed_permanent_delete(rig):
    store, lib, design = rig
    a = design('alpha')
    coll = lib.create_collection(project_id=P, name='Ops', actor_id=1)
    lib.place_item(a['id'], collection_id=coll['id'], actor_id=1)
    with pytest.raises(DesignStoreConflict):  # not yet trashed
        lib.delete_item_permanently(a['id'], confirm_title='Alpha', actor_id=1)
    lib.trash_item(a['id'], actor_id=1)
    assert lib.list_items(P) == []
    assert [i['id'] for i in lib.list_items(P, trashed=True)] == [a['id']]
    restored = lib.restore_item(a['id'], actor_id=1)
    assert restored['collection_id'] == coll['id']
    lib.trash_item(a['id'], actor_id=1)
    with pytest.raises(DesignStoreError):
        lib.delete_item_permanently(a['id'], confirm_title='alpha', actor_id=1)
    lib.delete_item_permanently(a['id'], confirm_title='Alpha', actor_id=1)
    with pytest.raises(Exception):
        store.get_design(a['id'])


def test_collection_trash_cascades_and_restores_together(rig):
    _store, lib, design = rig
    a, b = design('alpha'), design('beta')
    top = lib.create_collection(project_id=P, name='Top', actor_id=1)
    sub = lib.create_collection(project_id=P, name='Sub', actor_id=1, parent_id=top['id'])
    lib.place_item(a['id'], collection_id=top['id'], actor_id=1)
    lib.place_item(b['id'], collection_id=sub['id'], actor_id=1)
    assert lib.trash_collection(top['id'], actor_id=1) == {
        'collection_id': top['id'], 'collections': 2, 'items': 2}
    assert lib.list_collections(P) == [] and lib.list_items(P) == []
    # the child alone comes back at the root while its parent stays trashed
    lib.restore_collection(sub['id'], actor_id=1)
    assert [c['name'] for c in lib.list_collections(P)] == ['Sub']
    assert lib.list_collections(P)[0]['parent_id'] is None
    assert [i['id'] for i in lib.list_items(P, collection_id=sub['id'])] == [b['id']]
    lib.restore_collection(top['id'], actor_id=1)
    assert [i['id'] for i in lib.list_items(P, collection_id=top['id'])] == [a['id']]


def test_permanent_collection_delete_needs_trash_and_exact_name(rig):
    store, lib, design = rig
    a = design('alpha')
    top = lib.create_collection(project_id=P, name='Top', actor_id=1)
    lib.place_item(a['id'], collection_id=top['id'], actor_id=1)
    with pytest.raises(DesignStoreConflict):
        lib.delete_collection_permanently(top['id'], confirm_name='Top', actor_id=1)
    lib.trash_collection(top['id'], actor_id=1)
    with pytest.raises(DesignStoreError):
        lib.delete_collection_permanently(top['id'], confirm_name='top', actor_id=1)
    assert lib.delete_collection_permanently(top['id'], confirm_name='Top', actor_id=1) == {
        'collections': 1, 'designs': 1}
    assert lib.list_collections(P, include_trashed=True) == []
    assert store.list_designs(project_id=P) == []
