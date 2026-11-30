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


def _client(tmp_path):
    from flask import Flask
    from pgadmin.cdeadmin.design_store.routes import init_app as init_routes_app

    app = Flask(__name__)
    app.secret_key = 'test-secret-key'
    app.config['TESTING'] = True
    app.config['LOGIN_DISABLED'] = True
    app.config['CDEADMIN_DESIGN_STORE_PATH'] = str(tmp_path / 'routes.fdb')
    init_routes_app(app)
    return app.test_client()


def test_library_routes_end_to_end_and_project_scoping(tmp_path):
    client = _client(tmp_path)
    base = '/cdeadmin/api/projects/p1/library'

    def ok(res):
        assert res.status_code == 200, res.get_json()
        return res.get_json()['data']

    design = ok(client.post('/cdeadmin/api/projects/p1/designs', json={
        'key': 'q1', 'kind': 'question', 'title': 'Revenue', 'ddn_text': SAMPLE_DDN}))
    other = ok(client.post('/cdeadmin/api/projects/p2/designs', json={
        'key': 'q1', 'kind': 'question', 'title': 'Other', 'ddn_text': SAMPLE_DDN}))

    top = ok(client.post(f'{base}/collections', json={'name': 'Finance'}))
    sub = ok(client.post(f'{base}/collections', json={'name': 'EMEA', 'parent_id': top['id']}))
    tree = ok(client.get(f'{base}/collections?tree=1'))
    assert tree[0]['name'] == 'Finance' and tree[0]['children'][0]['id'] == sub['id']
    assert client.post(f'{base}/collections', json={'name': 'Finance'}).status_code == 409
    renamed = ok(client.patch(f'{base}/collections/{sub["id"]}', json={'name': 'Europe'}))
    assert renamed['name'] == 'Europe'

    ok(client.post(f'{base}/items/{design["id"]}/place', json={'collection_id': sub['id']}))
    assert [i['id'] for i in ok(client.get(f'{base}/items?collection={sub["id"]}'))] == [design['id']]
    assert ok(client.get(f'{base}/items?collection=')) == []  # nothing left at the root
    ok(client.post(f'{base}/items/{design["id"]}/tag', json={'tag': 'kpi'}))
    assert [t['name'] for t in ok(client.get(f'{base}/tags'))] == ['kpi']
    assert len(ok(client.get(f'{base}/items?tag=kpi&kind=question'))) == 1
    ok(client.post(f'{base}/items/{design["id"]}/pin', json={'pinned': True}))
    assert ok(client.get(f'{base}/items'))[0]['pinned'] == 1

    # another project's design and collection are not reachable through this one
    assert client.post(f'{base}/items/{other["id"]}/trash').status_code == 404
    other_coll = ok(client.post('/cdeadmin/api/projects/p2/library/collections', json={'name': 'X'}))
    assert client.patch(f'{base}/collections/{other_coll["id"]}', json={'name': 'Y'}).status_code == 404
    assert client.post(f'{base}/items/{design["id"]}/place',
                       json={'collection_id': other_coll['id']}).status_code == 404
    assert client.post(f'{base}/items/{design["id"]}/bogus').status_code == 400

    ok(client.post(f'{base}/items/{design["id"]}/trash'))
    assert ok(client.get(f'{base}/items')) == []
    assert len(ok(client.get(f'{base}/items?trashed=1'))) == 1
    wrong = client.delete(f'{base}/items/{design["id"]}', json={'confirm_title': 'revenue'})
    assert wrong.status_code == 400
    ok(client.post(f'{base}/items/{design["id"]}/restore'))
    ok(client.post(f'{base}/collections/{top["id"]}/trash'))
    assert ok(client.get(f'{base}/collections')) == []
    ok(client.post(f'{base}/collections/{top["id"]}/restore'))
    ok(client.post(f'{base}/items/{design["id"]}/trash'))
    ok(client.delete(f'{base}/items/{design["id"]}', json={'confirm_title': 'Revenue'}))
    assert ok(client.patch(f'{base}/tags/kpi', json={'name': 'metrics'}))['name'] == 'metrics'
    assert ok(client.delete(f'{base}/tags/metrics'))['deleted'] is True


def test_duplicate_bookmark_and_tags_in_listing(rig):
    _store, lib, design = rig
    a = design('alpha')
    coll = lib.create_collection(project_id=P, name='Ops', actor_id=1)
    lib.place_item(a['id'], collection_id=coll['id'], actor_id=1)
    lib.tag_item(a['id'], 'finance', project_id=P, actor_id=1)
    copy1 = lib.duplicate_item(a['id'], actor_id=1)
    copy2 = lib.duplicate_item(a['id'], actor_id=1)
    assert copy1['key'] == 'alpha-copy' and copy2['key'] == 'alpha-copy-2'
    assert copy1['title'] == 'Alpha (copy)' and copy1['version']['status'] == 'draft'
    in_ops = {i['id'] for i in lib.list_items(P, collection_id=coll['id'])}
    assert in_ops == {a['id'], copy1['id'], copy2['id']}
    lib.set_bookmark(a['id'], user_id=7)
    rows = {i['id']: i for i in lib.list_items(P, user_id=7)}
    assert rows[a['id']]['bookmarked'] and rows[a['id']]['tags'] == ['finance']
    assert not {i['id']: i for i in lib.list_items(P, user_id=8)}[a['id']]['bookmarked']
    lib.set_bookmark(a['id'], user_id=7, on=False)
    assert not {i['id']: i for i in lib.list_items(P, user_id=7)}[a['id']]['bookmarked']


def test_trash_quota_blocks_then_frees_by_empty_or_restore(rig):
    store, lib, design = rig
    from pgadmin.cdeadmin.design_store.library_trash import TrashCan, TrashQuotaExceeded
    can = TrashCan(store)
    a, b = design('alpha'), design('beta')
    size = lib.store.get_design(a['id'])['version']['ddn_text'].encode().__len__()
    assert can.usage(P, 1)['limit_bytes'] > size  # the default is generous
    can.set_limit(P, user_id=None, limit_bytes=size + 10, actor_id=1)   # project default
    can.set_limit(P, user_id=2, limit_bytes=size * 5, actor_id=1)       # one user's own limit
    lib.trash_item(a['id'], actor_id=1)
    assert can.usage(P, 1)['used_bytes'] == size and can.usage(P, 1)['items'] == 1
    with pytest.raises(TrashQuotaExceeded):          # user 1 is full
        lib.trash_item(b['id'], actor_id=1)
    lib.trash_item(b['id'], actor_id=2)              # user 2 has more room
    assert [u['user_id'] for u in can.usage_by_user(P)] == [1, 2]
    lib.restore_item(a['id'], actor_id=1)            # restoring frees the space
    assert can.usage(P, 1)['used_bytes'] == 0
    lib.trash_item(a['id'], actor_id=1)
    assert all('bytes' in i and 'trashed_by' in i for i in lib.list_items(P, trashed=True))
    result = can.empty(P, user_id=1)                 # emptying only touches that user's items
    assert result['items'] == 1 and result['freed_bytes'] == size
    with pytest.raises(DesignStoreNotFound):
        store.get_design(a['id'])
    assert store.get_design(b['id'])['id'] == b['id']
    can.set_limit(P, user_id=2, limit_bytes=None, actor_id=1)    # drop the override
    assert can.usage(P, 2)['limit_bytes'] == size + 10


def test_collection_trash_is_charged_to_the_user_and_blocked_over_limit(rig):
    store, lib, design = rig
    from pgadmin.cdeadmin.design_store.library_trash import TrashCan, TrashQuotaExceeded
    coll = lib.create_collection(project_id=P, name='Ops', actor_id=1)
    a = design('alpha')
    lib.place_item(a['id'], collection_id=coll['id'], actor_id=1)
    can = TrashCan(store)
    can.set_limit(P, user_id=None, limit_bytes=1, actor_id=1)
    with pytest.raises(TrashQuotaExceeded):
        lib.trash_collection(coll['id'], actor_id=1)
    assert lib.list_items(P, collection_id=coll['id'])           # nothing was trashed
    can.set_limit(P, user_id=1, limit_bytes=10**9, actor_id=1)
    lib.trash_collection(coll['id'], actor_id=1)
    assert can.usage(P, 1)['items'] == 1 and can.usage(P, 1)['collections'] == 1
    emptied = can.empty(P, user_id=1)
    assert emptied['items'] == 1 and emptied['collections'] == 1 and emptied['freed_bytes'] > 0
    assert lib.list_collections(P, include_trashed=True) == []


def test_trash_routes_usage_empty_and_limit(tmp_path):
    client = _client(tmp_path)
    base = '/cdeadmin/api/projects/p1/library'

    def ok(res):
        assert res.status_code == 200, res.get_json()
        return res.get_json()['data']

    d = ok(client.post('/cdeadmin/api/projects/p1/designs', json={
        'key': 'q1', 'kind': 'question', 'title': 'Revenue', 'ddn_text': SAMPLE_DDN}))
    ok(client.post(f'{base}/items/{d["id"]}/trash'))
    usage = ok(client.get(f'{base}/trash'))['mine']
    assert usage['items'] == 1 and usage['used_bytes'] > 0 and usage['limit_bytes'] > 0
    assert ok(client.get(f'{base}/trash?all=1'))['users'][0]['items'] == 1
    ok(client.put(f'{base}/trash/limit', json={'limit_bytes': 1}))          # project default
    other = ok(client.post('/cdeadmin/api/projects/p1/designs', json={
        'key': 'q2', 'kind': 'question', 'title': 'Other', 'ddn_text': SAMPLE_DDN}))
    assert client.post(f'{base}/items/{other["id"]}/trash').status_code == 409   # over the limit
    assert client.post(f'{base}/trash/empty', json={}).status_code == 400        # must type EMPTY
    assert ok(client.post(f'{base}/trash/empty', json={'confirm': 'EMPTY'}))['items'] == 1
    assert ok(client.get(f'{base}/trash'))['mine']['items'] == 0
    assert client.put(f'{base}/trash/limit', json={'limit_bytes': -5}).status_code == 400
