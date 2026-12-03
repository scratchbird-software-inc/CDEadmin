##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Joined datasources: FirebirdSQL over the cached copies in the local BI database (docs/ANALYTICS_JOB_MODEL.md, "Joins across connections")."""
import gc

import pytest

from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.join_engine import build_join_sql
from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore

ORDER_COLS = [{'name': 'order_id', 'type': 'integer', 'primary_key': True}, {'name': 'region', 'type': 'varchar(20)'},
              {'name': 'amount', 'type': 'integer'}]
TARGET_COLS = [{'name': 'region', 'type': 'varchar(20)'}, {'name': 'target', 'type': 'integer'}]


class MultiReader:
    """A fake remote with one table per datasource name."""

    def __init__(self, tables):
        self.tables = tables

    def columns(self, ds):
        return [dict(c) for c in self.tables[ds['name']][0]]

    def rows(self, ds, *, columns, since=None, limit=None):
        for r in self.tables[ds['name']][1]:
            yield {c: r.get(c) for c in columns}


def cached(name, cols, **extra):
    return normalize_datasource({'name': name, 'mode': 'cached', 'connection_ref': name, 'object': {'kind': 'table', 'name': f'public.{name}'},
                                 'columns': [{'name': c['name'], 'type': c['type'], 'primary_key': c.get('primary_key', False)} for c in cols], **extra})


def joined(**over):
    derived = {'kind': 'join', 'base': 'orders', 'joins': [{'source': 'targets', 'type': 'left', 'cardinality': 'many_to_one',
                                                             'on': [{'left': {'source': 'orders', 'column': 'region'}, 'right': {'source': 'targets', 'column': 'region'}}]}],
               'select': [{'source': 'orders', 'column': 'region'}, {'source': 'orders', 'column': 'amount'}, {'source': 'targets', 'column': 'target'}]}
    derived.update(over)
    return normalize_datasource({'name': 'orders_vs_targets', 'mode': 'joined', 'derived': derived})


def tables(orders=None, targets=None):
    return {'orders': (ORDER_COLS, orders or [{'order_id': 1, 'region': 'EMEA', 'amount': 10}, {'order_id': 2, 'region': 'APAC', 'amount': 20},
                                              {'order_id': 3, 'region': 'AMER', 'amount': 30}]),
            'targets': (TARGET_COLS, targets or [{'region': 'EMEA', 'target': 100}, {'region': 'APAC', 'target': 200}])}


@pytest.fixture()
def env(tmp_path):
    state = {'tables': tables()}
    store = LocalBiStore(tmp_path / 'bi_local.fdb')
    reader = MultiReader(state['tables'])
    engine = CacheEngine(store, reader)
    sources = {'orders': cached('orders', ORDER_COLS), 'targets': cached('targets', TARGET_COLS)}
    yield engine, sources, state, reader
    gc.collect()


def load(engine, sources, names=('orders', 'targets')):
    for n in names:
        assert engine.refresh('job1', sources[n])['outcome'] == 'ok'


# ---- the SQL text -------------------------------------------------------------------------------------------------------
def test_the_join_is_written_as_quoted_firebird_sql_from_known_columns():
    d = joined()['derived']
    schema = {'orders': ['order_id', 'region', 'amount'], 'targets': ['region', 'target']}
    readable = build_join_sql(d, schema.__getitem__, lambda n: n, readable=True)
    assert readable == ('SELECT "orders"."region" AS "region", "orders"."amount" AS "amount", "targets"."target" AS "target"\n'
                        'FROM "orders" "orders"\nLEFT JOIN "targets" "targets" ON "targets"."region" = "orders"."region"')
    real = build_join_sql(d, schema.__getitem__, {'orders': 'BIC_1', 'targets': 'BIC_2'}.__getitem__, limit=5)
    assert 'FROM "BIC_1" "S0"\nLEFT JOIN "BIC_2" "S1" ON "S1"."region" = "S0"."region"' in real and real.endswith('FETCH FIRST 5 ROWS ONLY')
    with pytest.raises(BIJobError, match='not in datasource'):
        build_join_sql(d, {'orders': ['order_id'], 'targets': ['region']}.__getitem__, lambda n: n)


def test_a_join_definition_is_validated():
    for over, message in (({'joins': []}, '1 to 4'),
                          ({'select': []}, 'at least one output'),
                          ({'select': [{'source': 'nowhere', 'column': 'a'}]}, 'from a datasource of the join'),
                          ({'joins': [{'source': 'orders', 'on': [{'left': {'source': 'orders', 'column': 'a'}, 'right': {'source': 'orders', 'column': 'a'}}]}]}, 'already part'),
                          ({'joins': [{'source': 'targets', 'on': []}]}, 'matching pair'),
                          ({'joins': [{'source': 'targets', 'type': 'cross', 'on': [{'left': {'source': 'orders', 'column': 'region'}, 'right': {'source': 'targets', 'column': 'region'}}]}]}, 'must be one of'),
                          ({'joins': [{'source': 'targets', 'on': [{'left': {'source': 'targets', 'column': 'region'}, 'right': {'source': 'orders', 'column': 'region'}}]}]}, 'right side must be'),
                          ({'select': [{'source': 'orders', 'column': 'region'}, {'source': 'targets', 'column': 'region', 'as': 'region'}]}, 'duplicate output')):
        with pytest.raises(BIJobError, match=message):
            joined(**over)
    with pytest.raises(BIJobError, match='no connection'):
        normalize_datasource({'name': 'j', 'mode': 'joined', 'connection_ref': 'x', 'derived': joined()['derived']})
    with pytest.raises(BIJobError, match='security'):
        normalize_datasource({'name': 'j', 'mode': 'joined', 'security': {'policies': ['p']}, 'derived': joined()['derived']})
    ds = joined()
    assert ds['derived']['inputs'] == ['orders', 'targets'] and [c['name'] for c in ds['columns']] == ['region', 'amount', 'target']


# ---- running it on the cache ---------------------------------------------------------------------------------------------
def test_a_left_join_runs_on_the_cached_copies_and_keeps_unmatched_rows(env):
    engine, sources, _, _ = env
    load(engine, sources)
    out = engine.read_joined('job1', joined(), sources)
    assert out['columns'] == ['region', 'amount', 'target', '_locally_edited'] and out['state'] == 'current'
    assert sorted(r[:3] for r in out['rows']) == [['AMER', 30, None], ['APAC', 20, 200], ['EMEA', 10, 100]]
    assert out['warnings'] == [] and out['sql'].startswith('SELECT "S0"."region"')
    inner = engine.read_joined('job1', joined(joins=[dict(joined()['derived']['joins'][0], type='inner')]), sources)
    assert sorted(r[0] for r in inner['rows']) == ['APAC', 'EMEA']
    assert len(engine.read_joined('job1', joined(), sources, limit=1)['rows']) == 1


def test_repeated_keys_on_the_right_side_are_reported_as_fan_out(env):
    engine, sources, state, reader = env
    state['tables']['targets'] = (TARGET_COLS, [{'region': 'EMEA', 'target': 100}, {'region': 'EMEA', 'target': 110}, {'region': 'APAC', 'target': 200}])
    reader.tables = state['tables']
    load(engine, sources)
    warnings = engine.read_joined('job1', joined(), sources)['warnings']
    assert [w['kind'] for w in warnings] == ['fan_out'] and 'declared many to one' in warnings[0]['message'] and warnings[0]['source'] == 'targets'
    undeclared = joined(joins=[dict(joined()['derived']['joins'][0], cardinality='undeclared')])
    assert 'declared' not in engine.read_joined('job1', undeclared, sources)['warnings'][0]['message']
    many = joined(joins=[dict(joined()['derived']['joins'][0], cardinality='many_to_many')])
    assert engine.read_joined('job1', many, sources)['warnings'] == []                   # declared, so not a surprise


def test_local_edits_of_an_input_are_reported_not_silently_missing(env):
    engine, sources, _, _ = env
    orders = cached('orders', ORDER_COLS, writable=True, cache={'refresh': {'method': 'keyed', 'key': ['order_id']}})
    sources['orders'] = orders
    load(engine, sources)
    engine.write('job1', orders, 'update', {'order_id': 2, 'region': 'LOCAL'}, user='u')
    out = engine.read_joined('job1', joined(), sources)
    assert any(w['kind'] == 'local_edits' and w['source'] == 'orders' and '1 local edit' in w['message'] for w in out['warnings'])
    assert 'LOCAL' not in [r[0] for r in out['rows']]                                # the join is over the cached copy, as reported


def test_a_local_datasource_can_be_an_input(env):
    engine, sources, _, _ = env
    labels = normalize_datasource({'name': 'labels', 'mode': 'local', 'writable': True,
                                   'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}, {'name': 'label', 'type': 'varchar(20)'}]})
    sources['labels'] = labels
    load(engine, sources, ('orders',))
    engine.write('job1', labels, 'insert', {'region': 'EMEA', 'label': 'Europe'}, user='u')
    d = {'kind': 'join', 'base': 'orders', 'joins': [{'source': 'labels', 'type': 'left', 'cardinality': 'many_to_one',
                                                      'on': [{'left': {'source': 'orders', 'column': 'region'}, 'right': {'source': 'labels', 'column': 'region'}}]}],
         'select': [{'source': 'orders', 'column': 'order_id'}, {'source': 'labels', 'column': 'label'}]}
    out = engine.read_joined('job1', normalize_datasource({'name': 'j', 'mode': 'joined', 'derived': d}), sources)
    assert sorted(out['rows'], key=lambda r: r[0]) == [[1, 'Europe', False], [2, None, False], [3, None, False]]


def test_an_input_without_data_gives_an_empty_result_that_says_why(env):
    engine, sources, _, _ = env
    load(engine, sources, ('orders',))
    out = engine.read_joined('job1', joined(), sources)
    assert out['rows'] == [] and out['state'] == 'empty' and out['warnings'][0]['source'] == 'targets'


def test_inputs_with_security_live_inputs_and_hidden_columns_are_refused(env):
    engine, sources, _, _ = env
    load(engine, sources)
    with pytest.raises(BIJobError, match='cached or local'):
        engine.read_joined('job1', joined(), {'orders': sources['orders']})
    with pytest.raises(BIJobError, match='must be a cached or local'):
        engine.read_joined('job1', joined(), dict(sources, targets=dict(sources['targets'], mode='live')))
    with pytest.raises(BIJobError, match='row or column security'):
        engine.read_joined('job1', joined(), dict(sources, targets=dict(sources['targets'], security={'policies': ['p']})))
    hidden = dict(sources['targets'], columns=[dict(c, hidden=c['name'] == 'target') for c in sources['targets']['columns']])
    with pytest.raises(BIJobError, match='hidden or redacted'):
        engine.read_joined('job1', joined(), dict(sources, targets=hidden))
