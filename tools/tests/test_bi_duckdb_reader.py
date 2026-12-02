"""AN-DS-10: the BI reader reads DuckDB's columnar, paged results."""
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.workspace.service import (
    ProviderWorkspaceError, ProviderWorkspaceService, _collect_columnar_page,
    _columnar_rows)

COLUMNS = [{'name': 'id', 'key': '0', 'ordinal': 0},
           {'name': 'region', 'key': '1', 'ordinal': 1}]


def page(rows, offset, end=False, complete=False, error=None):
    payload = {'rows': rows, 'has_page': True, 'row_offset': offset,
               'result_set_index': 0, 'result_set_end': end}
    if complete:
        payload.update(error=error, cancelled=False)
    return {'result_kind': 'columnar', 'schema': {'columns': COLUMNS},
            'payload': payload, 'complete': complete}


class Studio:
    """Hands out one page per poll, as the DuckDB driver's describe() does."""

    def __init__(self, pages):
        self.pages, self.polled = list(pages), 0

    def open_session(self, *a):
        return {'provider_session': {'session_id': 's1'}}

    def execute(self, *a, **k):
        return {'occurrence_id': 'o1'}

    def poll(self, context, occurrence_id):
        self.polled += 1
        result = self.pages[min(self.polled, len(self.pages)) - 1]
        return {'operation': {'terminal': result['complete']}, 'result': result}

    def close_session(self, *a):
        pass


def reader(studio):
    service = ProviderWorkspaceService.__new__(ProviderWorkspaceService)
    service.studio_service = studio
    provider = SimpleNamespace(semantic_model_descriptor=lambda: {
        'language_profile': 'duckdb-sql', 'engine_id': 'duckdb'})
    return service._bi_job_run(SimpleNamespace(), None, provider)


def test_pages_are_joined_in_order():
    studio = Studio([page([[1, 'a'], [2, 'b']], 0),
                     page([[3, 'c']], 2, end=True),
                     page([[3, 'c']], 2, end=True, complete=True)])
    with reader(studio) as (run, engine):
        result = run('SELECT id, region FROM t', [])
    assert engine == 'duckdb'
    assert result['columns'] == ['id', 'region']
    assert result['rows'] == [(1, 'a'), (2, 'b'), (3, 'c')]


def test_a_repeated_final_page_is_counted_once():
    pages = {}
    final = page([[1, 'a']], 0, end=True, complete=True)
    for _ in range(3):
        _collect_columnar_page(pages, final)
    assert _columnar_rows(pages, final, 'duckdb')['rows'] == [(1, 'a')]


def test_an_empty_result_has_no_rows_and_a_failure_is_raised():
    empty = {'result_kind': 'columnar', 'schema': {'columns': []},
             'payload': {'rows': [], 'has_page': False, 'error': None},
             'complete': True}
    assert _columnar_rows({}, empty, 'duckdb') == {'columns': [], 'rows': []}
    failed = page([], 0, end=True, complete=True, error={'message': 'boom'})
    with pytest.raises(ProviderWorkspaceError, match='boom'):
        _columnar_rows({}, failed, 'duckdb')


def test_duckdb_feeds_a_cache_through_the_real_driver_pages(tmp_path):
    """AN-DS-10, live: DuckDB's own paged results (the real driver's ``Execution``) are read by the BI reader and copied
    into the local BI database; every row arrives, in order, with the result's own column types."""
    import gc
    import time

    duckdb = pytest.importorskip('duckdb')
    from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
    from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
    from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
    from pgadmin.cdeadmin.bi_jobs.remote_reader import QueryReader
    from pgadmin.cdeadmin.providers.duckdb.driver import Execution

    connection = duckdb.connect()
    connection.execute("CREATE TABLE sales AS SELECT i AS id, 'r' || (i % 3) AS region, i * 2 AS amount "
                       "FROM range(1, 601) t(i)")

    def run(sql, params):
        execution = Execution(connection, sql, list(params) or None, lambda *_: None)
        execution.worker.start()
        pages = {}
        while True:
            page = execution.describe()
            _collect_columnar_page(pages, page)
            if page['complete']:
                return _columnar_rows(pages, page, 'duckdb')
            time.sleep(0.005)

    ds = normalize_datasource({'name': 'sales', 'mode': 'cached', 'connection_ref': 'c1',
                               'object': {'kind': 'query', 'sql': 'SELECT id, region, amount FROM sales'}})
    ds['object']['written'] = ('SELECT id, region, amount FROM sales', [])
    reader = QueryReader(run, 'duckdb', window=250)
    assert [(c['name'], c['type']) for c in reader.columns(ds)] == [('id', 'BIGINT'), ('region', 'VARCHAR'), ('amount', 'BIGINT')]
    store = LocalBiStore(tmp_path / 'bi_local.fdb')
    engine = CacheEngine(store, reader)
    ds['columns'] = reader.columns(ds)
    assert engine.refresh('job1', ds)['outcome'] == 'ok'
    result = engine.read('job1', ds, order=['id'])
    assert len(result['rows']) == 600
    assert result['rows'][0][:3] == [1, 'r1', 2] and result['rows'][-1][:3] == [600, 'r0', 1200]
    gc.collect()
