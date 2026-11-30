"""BI result and refresh sets in their own Firebird database."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401
from pgadmin.cdeadmin.design_store import DesignStoreError, DesignStoreNotFound
from pgadmin.cdeadmin.design_store.identifiers import uuid7
from pgadmin.cdeadmin.design_store.result_store import ResultStore, CHUNK_ROWS


@pytest.fixture
def store(tmp_path):
    return ResultStore(tmp_path / 'bi_results.fdb')


def test_results_are_chunked_paged_and_replaced_by_newer_equal_results(store):
    design = uuid7()
    rows = [[i, f'n{i}'] for i in range(CHUNK_ROWS * 2 + 5)]
    first = store.store_result(design_id=design, design_version=3, params_sha256='p1',
                               columns=['id', 'name'], rows=rows, params={'x': 1})
    assert first['row_count'] == len(rows) and not first['truncated']
    page = store.read_rows(first['id'], offset=CHUNK_ROWS - 2, limit=5)
    assert page['columns'] == ['id', 'name']
    assert [r[0] for r in page['rows']] == [CHUNK_ROWS - 2 + k for k in range(5)]  # spans a chunk edge
    second = store.store_result(design_id=design, design_version=3, params_sha256='p1',
                                columns=['id'], rows=[[1]])
    assert store.latest_result(design, 3, 'p1')['id'] == second['id']
    with pytest.raises(DesignStoreError):
        store.read_rows(first['id'])  # the older one is expired
    assert store.latest_result(design, 4, 'p1') is None
    with pytest.raises(DesignStoreNotFound):
        store.read_rows('missing')


def test_row_cap_marks_the_result_truncated(store):
    out = store.store_result(design_id=uuid7(), design_version=1, params_sha256='p',
                             columns=['n'], rows=([i] for i in range(50)), max_rows=10)
    assert out['row_count'] == 10 and out['truncated']


def test_purge_removes_expired_then_enforces_the_byte_budget(store):
    d = uuid7()
    old = store.store_result(design_id=d, design_version=1, params_sha256='a',
                            columns=['n'], rows=[[1]], retention_days=-1)
    keep1 = store.store_result(design_id=d, design_version=1, params_sha256='b',
                               columns=['n'], rows=[[i] for i in range(200)])
    keep2 = store.store_result(design_id=d, design_version=1, params_sha256='c',
                               columns=['n'], rows=[[i] for i in range(200)])
    out = store.purge(byte_budget=10 ** 9)
    assert out['removed'] == 1  # only the expired one
    with pytest.raises(DesignStoreNotFound):
        store.read_rows(old['id'])
    out = store.purge(byte_budget=keep2['byte_size'])
    assert out['removed'] == 1  # the oldest complete one goes
    with pytest.raises(DesignStoreNotFound):
        store.read_rows(keep1['id'])
    assert store.read_rows(keep2['id'])['row_count'] == 200


def test_refresh_set_members_policy_and_runs(store):
    d1, d2 = uuid7(), uuid7()
    saved = store.save_refresh_set(project_id='p', name='Morning', actor_id=1, members=[
        {'design_id': d1}, {'design_id': d2, 'version_policy': 'pinned', 'pinned_version': 4}])
    assert saved['members'] == 2
    with pytest.raises(DesignStoreError):
        store.save_refresh_set(project_id='p', name='Bad', actor_id=1,
                               members=[{'design_id': d1, 'version_policy': 'pinned'}])
    again = store.save_refresh_set(project_id='p', name='Morning renamed', actor_id=1,
                                   members=[{'design_id': d1}], refresh_set_id=saved['id'])
    assert again['id'] == saved['id'] and again['members'] == 1
    run = store.record_run(saved['id'], state='running', triggered_by='schedule')
    assert store.record_run(saved['id'], state='complete', run_id=run['id'])['id'] == run['id']
    with pytest.raises(DesignStoreError):
        store.record_run(saved['id'], state='bogus')


def test_per_user_result_allowance_blocks_and_clearing_frees(store):
    from pgadmin.cdeadmin.design_store.result_store import ResultQuotaExceeded
    rows = [[i, 'x' * 20] for i in range(200)]
    small = store.store_result(design_id=uuid7(), design_version=1, params_sha256='a',
                               columns=['i', 's'], rows=rows, created_by=1)
    size = small['byte_size']
    store.set_limit(user_id=None, limit_bytes=size + 100, actor_id=9)     # default allowance
    store.set_limit(user_id=2, limit_bytes=size * 10, actor_id=9)         # one user's own
    assert store.usage(1) == {'user_id': 1, 'used_bytes': size, 'limit_bytes': size + 100, 'results': 1}
    with pytest.raises(ResultQuotaExceeded):                  # user 1 is full; nothing half-stored
        store.store_result(design_id=uuid7(), design_version=1, params_sha256='b',
                           columns=['i', 's'], rows=rows, created_by=1)
    assert store.usage(1)['results'] == 1
    store.store_result(design_id=uuid7(), design_version=1, params_sha256='c',
                       columns=['i', 's'], rows=rows, created_by=2)       # user 2 has room
    assert store.usage(2)['used_bytes'] == size
    # an equal result replaces the user's own older one, so it is not counted twice
    d = uuid7()
    again1 = store.store_result(design_id=d, design_version=1, params_sha256='z',
                                columns=['i', 's'], rows=[[1, 'y']], created_by=2)
    store.store_result(design_id=d, design_version=1, params_sha256='z',
                       columns=['i', 's'], rows=[[2, 'y']], created_by=2)
    assert again1['byte_size'] > 0
    freed = store.clear_results(user_id=1)
    assert freed['removed'] == 1 and freed['freed_bytes'] == size
    assert store.usage(1)['used_bytes'] == 0
    store.set_limit(user_id=2, limit_bytes=None, actor_id=9)
    assert store.usage(2)['limit_bytes'] == size + 100
    with pytest.raises(DesignStoreError):
        store.set_limit(user_id=1, limit_bytes=-1, actor_id=9)
    # results with no owner (e.g. internal) are never limited
    store.store_result(design_id=uuid7(), design_version=1, params_sha256='n',
                       columns=['i', 's'], rows=rows * 5)
