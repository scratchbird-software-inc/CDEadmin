"""Query datasources (docs/ANALYTICS_MODULE.md SQ-17, SQ-18, SQ-19): structured or SQL-text queries, run remotely on the
connection or locally in the local BI database over cached copies, with a row cap."""
import gc

import pytest

from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.local_query import relations_of
from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
from pgadmin.cdeadmin.bi_jobs.query import build_select
from pgadmin.cdeadmin.bi_jobs.remote_reader import QueryReader

SALES = [{'name': 'id', 'type': 'integer', 'primary_key': True}, {'name': 'region', 'type': 'varchar(20)'},
         {'name': 'mon', 'type': 'integer'}, {'name': 'amount', 'type': 'integer'}]
ROWS = [{'id': i + 1, 'region': r, 'mon': m, 'amount': a} for i, (r, m, a) in enumerate([
    ('north', 1, 100), ('north', 2, 120), ('north', 3, 90), ('south', 1, 80), ('south', 2, 80), ('south', 3, 130),
    ('east', 1, 200), ('east', 2, 50), ('east', 3, 70)])]


def col(*p):
    return {'column': list(p)}


RUNNING_TOTAL = {'query': {'selects': [{
    'from': {'source': {'relation': ['sales']}},
    'columns': [{'expr': col('region')}, {'expr': col('mon')}, {'expr': col('amount')},
                {'expr': {'window': {'function': 'sum', 'argument': col('amount'), 'partition_by': [col('region')],
                                     'order_by': [{'expr': col('mon')}],
                                     'frame': {'unit': 'rows', 'start': {'unbounded_preceding': True}, 'end': {'current_row': True}}}},
                 'alias': 'running'}]}],
    'order_by': [{'expr': col('region')}, {'expr': col('mon')}]}}
TOP_TWO = {'query': {'selects': [{
    'from': {'source': {'relation': ['sales']}},
    'columns': [{'expr': col('region')}, {'expr': col('amount')}],
    'qualify': {'compare': {'left': {'window': {'function': 'row_number', 'partition_by': [col('region')],
                                                'order_by': [{'expr': col('amount'), 'direction': 'desc'}, {'expr': col('id')}]}},
                            'op': '<=', 'right': {'value': 2}}}}],
    'order_by': [{'expr': col('region')}, {'expr': col('amount'), 'direction': 'desc'}]}}


class Reader:
    def columns(self, ds):
        return [dict(c) for c in SALES]

    def rows(self, ds, *, columns, since=None, limit=None):
        for r in ROWS:
            yield {c: r.get(c) for c in columns}


def sales_ds():
    return normalize_datasource({'name': 'sales', 'mode': 'cached', 'connection_ref': 'c1',
                                 'object': {'kind': 'table', 'name': 'public.sales'}, 'columns': SALES})


@pytest.fixture()
def env(tmp_path):
    engine = CacheEngine(LocalBiStore(tmp_path / 'bi_local.fdb'), Reader())
    source = sales_ds()
    assert engine.refresh('job1', source)['outcome'] == 'ok'
    yield engine, {'sales': source}
    gc.collect()


def local_query(model, **over):
    return normalize_datasource({'name': 'q', 'mode': 'live', 'run': 'local', 'inputs': ['sales'],
                                 'object': {'kind': 'query', 'model': model}, **over})


def test_a_local_query_runs_a_window_over_the_cache_in_firebird(env):
    engine, sources = env
    result = engine.read_query('job1', local_query(RUNNING_TOTAL), sources)
    assert result['engine'] == 'firebird' and result['columns'] == ['region', 'mon', 'amount', 'running']
    assert result['rows'][:3] == [['east', 1, 200, 200], ['east', 2, 50, 250], ['east', 3, 70, 320]]
    assert 'OVER (PARTITION BY "region"' in result['sql'] and 'sales' not in result['sql'].replace('BIC', '')


def test_a_local_query_filters_on_a_window_with_qualify(env):
    engine, sources = env
    rows = engine.read_query('job1', local_query(TOP_TWO), sources)['rows']
    assert rows == [['east', 200], ['east', 70], ['north', 120], ['north', 100], ['south', 130], ['south', 80]]


def test_a_local_recursive_query_is_bounded_by_the_row_cap(env):
    engine, sources = env
    series = {'recursive': True, 'with': [{'name': 'n', 'columns': ['i'], 'query': {'selects': [
        {'from': {'source': {'relation': ['sales']}}, 'columns': [{'expr': {'value': 1}}],
         'where': {'compare': {'left': col('id'), 'op': '=', 'right': {'value': 1}}}},
        {'from': {'source': {'cte': 'n'}}, 'columns': [{'expr': {'binary': {'op': '+', 'left': col('i'), 'right': {'value': 1}}}}]}],
        'operators': ['union_all']}}],
        'query': {'selects': [{'from': {'source': {'cte': 'n'}}}]}}
    result = engine.read_query('job1', local_query(series), sources, limit=50, timeout=20)
    assert len(result['rows']) == 50
    assert any(w['kind'] == 'row_cap' for w in result['warnings'])


def test_a_runaway_local_query_is_stopped_by_the_time_limit(env):
    engine, sources = env
    joins = [{'type': 'cross', 'source': {'relation': ['sales']}, 'alias': f't{i}'} for i in range(1, 11)]
    explosion = {'query': {'selects': [{'from': {'source': {'relation': ['sales']}, 'alias': 't0'}, 'joins': joins,
                                        'columns': [{'expr': {'aggregate': {'function': 'count', 'argument': '*'}}}]}]}}
    with pytest.raises(BIJobError, match='longer than 1 seconds'):
        engine.read_query('job1', local_query(explosion), sources, limit=None, timeout=1)


def test_a_runaway_recursion_meets_the_engine_depth_limit_with_a_clear_message(env):
    engine, sources = env
    series = {'recursive': True, 'with': [{'name': 'n', 'columns': ['i'], 'query': {'selects': [
        {'from': {'source': {'relation': ['sales']}}, 'columns': [{'expr': {'value': 1}}],
         'where': {'compare': {'left': col('id'), 'op': '=', 'right': {'value': 1}}}},
        {'from': {'source': {'cte': 'n'}}, 'columns': [{'expr': {'binary': {'op': '+', 'left': col('i'), 'right': {'value': 1}}}}]}],
        'operators': ['union_all']}}],
        'query': {'selects': [{'from': {'source': {'cte': 'n'}},
                               'columns': [{'expr': {'aggregate': {'function': 'count', 'argument': '*'}}}]}]}}
    with pytest.raises(BIJobError, match='local query failed'):
        engine.read_query('job1', local_query(series), sources, limit=None, timeout=20)


def test_inputs_are_checked(env):
    engine, sources = env
    with pytest.raises(BIJobError, match='is not one of its inputs'):
        engine.read_query('job1', local_query({'query': {'selects': [{'from': {'source': {'relation': ['other']}}}]}}), sources)
    with pytest.raises(BIJobError, match='must be a cached or local datasource'):
        engine.read_query('job1', local_query(TOP_TWO, inputs=['missing']), sources)
    assert relations_of(TOP_TWO) == ['sales']


def test_a_query_datasource_is_validated_and_never_holds_both_forms_or_a_write():
    ok = normalize_datasource({'name': 'q1', 'mode': 'cached', 'connection_ref': 'c1',
                               'object': {'kind': 'query', 'sql': 'SELECT 1 AS a'}, 'columns': [{'name': 'a', 'type': 'integer'}]})
    assert ok['run'] == 'remote' and ok['object']['sql'] == 'SELECT 1 AS a'
    for bad, message in [
            ({'object': {'kind': 'query', 'sql': 'SELECT 1', 'model': TOP_TWO}}, 'either a structured query or SQL text'),
            ({'object': {'kind': 'query', 'sql': 'DELETE FROM t'}}, 'SELECT statement'),
            ({'object': {'kind': 'query', 'model': TOP_TWO}, 'run': 'local', 'mode': 'cached', 'connection_ref': ''}, 'keep its mode live'),
            ({'object': {'kind': 'query', 'model': TOP_TWO}, 'run': 'local', 'mode': 'live', 'connection_ref': ''}, 'name the cached datasources'),
            ({'object': {'kind': 'query', 'sql': 'SELECT 1'}, 'run': 'local', 'mode': 'live', 'inputs': ['sales'], 'connection_ref': ''}, 'is structured'),
            ({'object': {'kind': 'query', 'model': TOP_TWO}, 'run': 'local', 'mode': 'live', 'inputs': ['q'], 'connection_ref': ''}, 'cannot read itself')]:
        with pytest.raises(BIJobError, match=message):
            normalize_datasource({'name': 'q', 'mode': 'live', 'connection_ref': 'c1', **bad})


def test_a_remote_query_is_read_as_a_derived_table_with_its_values_bound():
    ds = normalize_datasource({'name': 'q', 'mode': 'live', 'connection_ref': 'c1',
                               'object': {'kind': 'query', 'sql': 'SELECT 1 AS a'}, 'columns': [{'name': 'a', 'type': 'integer'}],
                               'filter': {'all': [{'column': 'a', 'op': 'gt', 'value': 0}]}, 'limit': 10})
    ds['object']['written'] = ('SELECT id AS a FROM t WHERE x = ?', ['k'])
    sql, params = build_select(ds, 'sqlite')
    assert sql == 'SELECT "a" FROM (SELECT id AS a FROM t WHERE x = ?) "q" WHERE "a" > ? LIMIT 10' and params == ['k', 0]
    with pytest.raises(BIJobError, match='written for its connection'):
        build_select(normalize_datasource({'name': 'q', 'mode': 'live', 'connection_ref': 'c1',
                                           'object': {'kind': 'query', 'sql': 'SELECT 1'}}), 'sqlite')


def test_the_reader_describes_a_query_by_running_it_for_no_rows():
    seen = []

    def run(sql, params):
        seen.append((sql, params))
        return {'columns': ['a', 'b'], 'rows': [], 'types': ['INTEGER', 'VARCHAR']}
    ds = normalize_datasource({'name': 'q', 'mode': 'live', 'connection_ref': 'c1', 'object': {'kind': 'query', 'sql': 'SELECT 1'}})
    ds['object']['written'] = ('SELECT 1 AS a, \'x\' AS b', [])
    columns = QueryReader(run, 'sqlite').columns(ds)
    assert seen == [('SELECT * FROM (SELECT 1 AS a, \'x\' AS b) "q" WHERE 1 = 0', [])]
    assert [(c['name'], c['type']) for c in columns] == [('a', 'INTEGER'), ('b', 'VARCHAR')]


def test_the_builder_for_a_local_query_offers_the_jobs_cached_tables_and_firebirds_options():
    from pgadmin.cdeadmin.bi_jobs.local_query import options_for_job, readable_source, stage_model
    local = normalize_datasource({'name': 'notes', 'mode': 'local', 'columns': [{'name': 'id', 'type': 'integer'}]})
    live = normalize_datasource({'name': 'lv', 'mode': 'live', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 't'}})
    info = options_for_job([sales_ds(), local, live])
    assert [r['path'] for r in info['relations']] == [['sales'], ['notes']]
    assert info['relations'][0]['columns'] == ['id', 'region', 'mon', 'amount']
    assert info['options']['window']['available'] and info['options']['qualify']['available']
    text = readable_source(TOP_TWO, ['sales'])
    assert 'FROM "sales"' in text and '__q1' in text and 'FETCH FIRST' not in text
    with_item = {'with': [{'name': 'a', 'query': TOP_TWO['query']}, {'name': 'b', 'query': TOP_TWO['query']}],
                 'query': {'selects': [{'from': {'source': {'cte': 'b'}}}]}}
    sliced = stage_model(with_item, 'a')
    assert [w['name'] for w in sliced['with']] == ['a'] and sliced['query']['selects'][0]['from']['source'] == {'cte': 'a'}
    with pytest.raises(BIJobError, match='No CTE named z'):
        stage_model(with_item, 'z')
