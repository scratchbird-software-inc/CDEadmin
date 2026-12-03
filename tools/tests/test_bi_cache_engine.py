"""Cached and local datasources in the local BI database (docs/ANALYTICS_JOB_MODEL.md sections 5 and 7), on a real Firebird file."""
import datetime

import pytest

from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine, SchemaDrift, cache_id_for
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
from pgadmin.cdeadmin.bi_jobs.type_map import TypeChoiceNeeded, map_type


class FakeReader:
    def __init__(self, columns, rows):
        self.cols, self.data, self.fail, self.seen_since = columns, rows, None, []

    def columns(self, ds):
        return [dict(c) for c in self.cols]

    def rows(self, ds, *, columns, since=None, limit=None):
        if self.fail:
            raise RuntimeError(self.fail)
        self.seen_since.append(since)
        out = [r for r in self.data if since is None or r.get('updated_at') is None or r['updated_at'] > since]
        for r in out[:limit] if limit else out:
            yield {c: r.get(c) for c in columns}


class Clock:
    def __init__(self):
        self.now = datetime.datetime(2026, 12, 1, 9, 0, 0)

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += datetime.timedelta(**kw)


COLS = [{'name': 'order_id', 'type': 'integer', 'primary_key': True}, {'name': 'region', 'type': 'varchar(20)'},
        {'name': 'amount', 'type': 'numeric(12,2)'}, {'name': 'updated_at', 'type': 'timestamp'}]


def rows(n, start=1, stamp=None):
    stamp = stamp or datetime.datetime(2026, 11, 1)
    return [{'order_id': i, 'region': 'EMEA' if i % 2 else 'APAC', 'amount': i * 10, 'updated_at': stamp} for i in range(start, start + n)]


def ds(**cache):
    return normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'public.orders'},
                                 'columns': [{'name': c['name']} for c in COLS], 'cache': cache})


@pytest.fixture()
def env(tmp_path):
    clock = Clock()
    reader = FakeReader(COLS, rows(5))
    store = LocalBiStore(tmp_path / 'bi_local.fdb')
    yield CacheEngine(store, reader, clock=clock), reader, clock
    import gc
    gc.collect()                       # close any leaked Firebird attachment while its file still exists


def table_exists(engine, name):
    conn = engine.store.connect()
    try:
        return bool(conn.execute('SELECT COUNT(*) FROM RDB$RELATIONS WHERE TRIM(RDB$RELATION_NAME) = ?', (name,)).fetchone()[0])
    finally:
        conn.close()


def test_type_mapping_is_explicit_about_loss():
    assert map_type('integer')[0] == 'INTEGER' and map_type('numeric(12,2)')[0] == 'NUMERIC(12,2)'
    assert map_type('character varying(40)')[0] == 'VARCHAR(40)' and map_type('timestamptz')[0] == 'TIMESTAMP WITH TIME ZONE'
    assert map_type('text')[:2] == ('BLOB SUB_TYPE TEXT', False)
    assert map_type('jsonb')[1] is True and map_type('integer[]')[1] is True and map_type('numeric(60,2)')[1] is True


def test_a_replace_refresh_copies_the_rows_and_swaps_atomically(env):
    engine, reader, clock = env
    d = ds()
    first = engine.refresh('job1', d)
    assert first['outcome'] == 'ok' and first['state'] == 'current' and first['rows_total'] == 5 and first['revision'] == 1
    st = engine.status('job1', d)
    assert st['state'] == 'current' and st['num_rows'] == 5 and st['table_name'].endswith('_1')
    assert [c['type'] for c in st['schema']] == ['INTEGER', 'VARCHAR(20)', 'NUMERIC(12,2)', 'TIMESTAMP']
    old = st['table_name']
    reader.data = rows(3)
    second = engine.refresh('job1', d)
    assert second['revision'] == 2 and second['rows_total'] == 3
    assert not table_exists(engine, old)                                   # no history kept: the old copy is dropped
    got = engine.read('job1', d, order=['order_id'])
    assert [r[0] for r in got['rows']] == [1, 2, 3] and got['columns'][-1] == '_locally_edited'


def test_history_keeps_snapshots_up_to_the_count(env):
    engine, reader, clock = env
    d = ds(history={'snapshots': 2})
    for n in (4, 3, 2, 1):
        reader.data = rows(n)
        engine.refresh('job1', d)
    cache_id = cache_id_for('job1', d)
    snaps = engine.snapshots(cache_id)
    assert [s['revision'] for s in snaps] == [3, 2] and all(table_exists(engine, s['table_name']) for s in snaps)
    assert not table_exists(engine, f'BIC_{cache_id[:14]}_1')              # the oldest beyond the count is dropped


def test_a_failed_refresh_keeps_the_last_good_copy_and_marks_it_stale(env):
    engine, reader, clock = env
    d = ds(failure={'retries': 2, 'alert_after': 2})
    engine.refresh('job1', d)
    reader.fail = 'remote unreachable'
    one = engine.refresh('job1', d)
    assert one['outcome'] == 'failed' and one['state'] == 'stale' and one['retry'] and not one['alert']
    two = engine.refresh('job1', d)
    assert two['alert'] and two['failure_count'] == 2
    got = engine.read('job1', d)
    assert len(got['rows']) == 5 and got['stale'] is True and got['state'] == 'stale'     # stale, never an empty success
    reader.fail = None
    assert engine.refresh('job1', d)['state'] == 'current' and engine.status('job1', d)['failure_count'] == 0
    assert [e['outcome'] for e in engine.log(cache_id_for('job1', d))][:3] == ['ok', 'failed', 'failed']


def test_a_first_failure_with_no_copy_is_failed_not_empty(env):
    engine, reader, clock = env
    reader.fail = 'boom'
    d = ds()
    assert engine.refresh('job1', d)['state'] == 'failed'
    assert engine.read('job1', d)['rows'] == []


def test_keyed_refresh_merges_and_only_asks_for_newer_rows(env):
    engine, reader, clock = env
    d = ds(refresh={'method': 'keyed', 'key': ['order_id'], 'incremental_column': 'updated_at'})
    engine.refresh('job1', d)
    new = datetime.datetime(2026, 12, 1)
    reader.data = rows(5) + [{'order_id': 3, 'region': 'AMER', 'amount': 999, 'updated_at': new},
                             {'order_id': 6, 'region': 'AMER', 'amount': 60, 'updated_at': new}]
    result = engine.refresh('job1', d)
    assert result['method'] == 'keyed' and result['rows_total'] == 6
    assert reader.seen_since[0] is None and reader.seen_since[1] == datetime.datetime(2026, 11, 1)
    by_id = {r[0]: r for r in engine.read('job1', d)['rows']}
    assert by_id[3][1] == 'AMER' and by_id[3][2] == 999 and 6 in by_id


def test_limits_retention_and_size(env):
    engine, reader, clock = env
    reader.data = rows(10)
    first = engine.refresh('job1', ds(first_pull_limit=4))
    assert first['state'] == 'partial' and first['rows_total'] == 4 and 'limit of 4' in first['message']
    capped = ds(max_size={'rows': 6, 'on_limit': 'stop'})
    assert engine.refresh('job2', capped)['rows_total'] == 6
    oldest = ds(max_size={'rows': 6, 'on_limit': 'drop_oldest'})
    out = engine.refresh('job3', oldest)
    assert out['rows_total'] == 6 and out['state'] == 'current'
    assert sorted(r[0] for r in engine.read('job3', oldest)['rows']) == [5, 6, 7, 8, 9, 10]
    # retention: keyed rows loaded earlier than the window are deleted on a later refresh
    kept = ds(retention_days=30, refresh={'method': 'keyed', 'key': ['order_id']})
    reader.data = rows(3)
    engine.refresh('job4', kept)
    clock.advance(days=40)
    reader.data = rows(2, start=100)
    engine.refresh('job4', kept)
    assert sorted(r[0] for r in engine.read('job4', kept)['rows']) == [100, 101]


def test_protected_columns_never_reach_the_cache(env):
    engine, reader, clock = env
    d = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                              'columns': [{'name': 'order_id'}, {'name': 'region'}, {'name': 'amount', 'redacted': True}]})
    engine.refresh('job1', d)
    got = engine.read('job1', d)
    assert 'amount' not in got['columns'] and 'amount' not in [c['name'] for c in engine.status('job1', d)['schema']]


def test_a_lossy_type_needs_an_explicit_choice(env):
    engine, reader, clock = env
    reader.cols = COLS + [{'name': 'attrs', 'type': 'jsonb'}]
    reader.data = [dict(r, attrs='{"a": 1}') for r in rows(2)]
    d = normalize_datasource({'name': 'o', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                              'columns': [{'name': c['name']} for c in COLS + [{'name': 'attrs'}]]})
    out = engine.refresh('job1', d)
    assert out['outcome'] == 'failed' and 'attrs (jsonb)' in out['error']
    as_text = normalize_datasource({**{'name': 'o', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                                       'columns': [{'name': c['name']} for c in COLS + [{'name': 'attrs'}]]},
                                    'cache': {'type_choices': {'attrs': 'text'}}})
    assert engine.refresh('job1', as_text)['outcome'] == 'ok'
    skipped = normalize_datasource({'name': 'o2', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                                    'columns': [{'name': c['name']} for c in COLS + [{'name': 'attrs'}]], 'cache': {'type_choices': {'attrs': 'skip'}}})
    engine.refresh('job1', skipped)
    assert 'attrs' not in engine.read('job1', skipped)['columns']


def test_schema_drift_stops_or_adapts(env):
    engine, reader, clock = env
    d = ds()
    engine.refresh('job1', d)
    reader.cols = COLS + [{'name': 'channel', 'type': 'varchar(10)'}]
    wider = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'public.orders'}})
    out = engine.refresh('job1', wider)                                     # no column list: take them all, shape differs
    assert out['outcome'] == 'failed' and 'changed shape' in out['error'] and out['state'] == 'stale'
    adapt = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'public.orders'},
                                  'cache': {'schema_drift': 'adapt'}})
    assert engine.refresh('job1', adapt)['outcome'] == 'ok'
    assert 'channel' in [c['name'] for c in engine.status('job1', adapt)['schema']]


def test_a_local_datasource_is_editable_and_cache_only(env):
    engine, reader, clock = env
    d = normalize_datasource({'name': 'region_groups', 'mode': 'local', 'writable': True,
                              'columns': [{'name': 'region', 'type': 'varchar(20)', 'primary_key': True}, {'name': 'grp', 'type': 'varchar(20)'}]})
    engine.write('job1', d, 'insert', {'region': 'EMEA', 'grp': 'West'})
    engine.write('job1', d, 'insert', {'region': 'APAC', 'grp': 'East'})
    engine.write('job1', d, 'update', {'region': 'EMEA', 'grp': 'Europe'})
    engine.write('job1', d, 'delete', {'region': 'APAC'})
    got = engine.read('job1', d)
    assert got['rows'] == [['EMEA', 'Europe', False]] and engine.status('job1', d)['num_rows'] == 1
    with pytest.raises(BIJobError, match='only a cached datasource'):
        engine.refresh('job1', d)
    ro = normalize_datasource({'name': 'ro', 'mode': 'local', 'columns': [{'name': 'a', 'type': 'integer'}]})
    with pytest.raises(BIJobError, match='not writable'):
        engine.write('job1', ro, 'insert', {'a': 1})


def test_edits_to_a_keyed_cache_are_an_overlay_that_survives_refresh(env):
    engine, reader, clock = env
    d = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                              'columns': [dict(c) for c in COLS], 'writable': True,
                              'cache': {'refresh': {'method': 'keyed', 'key': ['order_id']}}})
    engine.refresh('job1', d)
    engine.write('job1', d, 'update', {'order_id': 2, 'region': 'LOCAL'}, user='dc')
    engine.write('job1', d, 'delete', {'order_id': 3})
    engine.write('job1', d, 'insert', {'order_id': 50, 'region': 'NEW', 'amount': 5})
    got = engine.read('job1', d)
    by_id = {r[0]: r for r in got['rows']}
    assert by_id[2][1] == 'LOCAL' and by_id[2][-1] is True and 3 not in by_id and by_id[50][-1] is True and by_id[1][-1] is False
    assert got['locally_edited'] == 2
    reader.data = rows(5)                                                   # a refresh merges by key; the overlay stays
    engine.refresh('job1', d)
    again = {r[0]: r for r in engine.read('job1', d)['rows']}
    assert again[2][1] == 'LOCAL' and 3 not in again
    with pytest.raises(BIJobError, match='write'):                         # not a declared action for an unknown kind
        engine.write('job1', d, 'upsert', {'order_id': 1})


def test_a_full_replace_is_refused_while_local_edits_exist(env):
    engine, reader, clock = env
    keyed = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'o'},
                                  'columns': [dict(c) for c in COLS], 'writable': True,
                                  'cache': {'refresh': {'method': 'keyed', 'key': ['order_id']}}})
    engine.refresh('job1', keyed)
    engine.write('job1', keyed, 'update', {'order_id': 1, 'region': 'X'})
    replace = dict(keyed, cache=dict(keyed['cache'], refresh=dict(keyed['cache']['refresh'], method='replace', key=[])))
    with pytest.raises(BIJobError, match='discard local edits'):
        engine.refresh('job1', replace)


def test_a_cache_is_stale_after_its_threshold(env):
    engine, reader, clock = env
    d = ds(stale_after_seconds=3600)
    engine.refresh('job1', d)
    assert engine.read('job1', d)['stale'] is False
    clock.advance(hours=2)
    assert engine.read('job1', d)['stale'] is True


def test_policies_hide_columns_and_rows_on_read(env):
    engine, reader, clock = env
    d = ds()
    engine.refresh('job1', d)
    got = engine.read('job1', d, hide={'amount'}, row_filter=lambda r: r['region'] == 'EMEA')
    assert 'amount' not in got['columns'] and {r[1] for r in got['rows']} == {'EMEA'}


def test_shared_caches_are_identified_by_what_they_hold(env):
    engine, reader, clock = env
    private = ds()
    shared = ds(share='shareable')
    assert cache_id_for('job1', private) != cache_id_for('job2', private)
    assert cache_id_for('job1', shared) == cache_id_for('job2', shared)
    other = normalize_datasource({**shared, 'columns': [{'name': 'order_id'}], 'cache': {'share': 'shareable'}})
    assert cache_id_for('job1', other) != cache_id_for('job1', shared)


def test_purge_removes_tables_snapshots_and_edits(env):
    engine, reader, clock = env
    d = ds(history={'snapshots': 1})
    engine.refresh('job1', d)
    engine.refresh('job1', d)
    table = engine.status('job1', d)['table_name']
    engine.purge('job1', d)
    assert not table_exists(engine, table) and engine.snapshots(cache_id_for('job1', d)) == []


def test_text_values_from_the_result_boundary_are_converted_to_the_column_type(env):
    engine, reader, clock = env
    reader.data = [{'order_id': '7', 'region': 'EMEA', 'amount': '12.50', 'updated_at': '2026-11-03T10:15:00'}]
    out = engine.refresh('job1', ds())
    assert out['outcome'] == 'ok'
    row = engine.read('job1', ds())['rows'][0]
    assert row[0] == 7 and float(row[2]) == 12.5 and row[3] == datetime.datetime(2026, 11, 3, 10, 15)
    reader.data = [{'order_id': 'seven', 'region': 'EMEA', 'amount': '1', 'updated_at': None}]
    bad = engine.refresh('job1', ds())
    assert bad['outcome'] == 'failed' and 'does not fit' in bad['error'] and bad['state'] == 'stale'


def test_a_timestamp_with_a_time_zone_is_kept_as_the_same_instant(env):
    engine, reader, clock = env
    reader.cols = [{'name': 'order_id', 'type': 'integer', 'primary_key': True}, {'name': 'at', 'type': 'timestamptz'}]
    reader.data = [{'order_id': 1, 'at': '2026-11-03 10:15:00+02:00'}, {'order_id': 2, 'at': '2026-11-03T10:15:00Z'}]
    d = normalize_datasource({'name': 'z', 'mode': 'cached', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'z'},
                              'columns': [{'name': 'order_id'}, {'name': 'at'}]})
    out = engine.refresh('job1', d)
    assert out['outcome'] == 'ok', out
    got = {r[0]: r[1] for r in engine.read('job1', d)['rows']}
    assert got[1].astimezone(datetime.timezone.utc).hour == 8 and got[2].astimezone(datetime.timezone.utc).hour == 10


def test_two_refreshes_of_the_same_cache_at_once_do_not_fail_each_other(env):
    """A manual refresh can overlap the scheduler's: the second waits for the first instead of colliding on the cache table."""
    import threading
    import time
    engine, reader, clock = env
    inner = reader.rows

    def slow_rows(d, **kw):
        time.sleep(0.4)
        return inner(d, **kw)
    reader.rows = slow_rows
    d = ds()
    results = []
    other = CacheEngine(engine.store, reader, clock=clock)              # routes build a fresh engine per request, so the guard cannot live on one
    threads = [threading.Thread(target=lambda e=e: results.append(e.refresh('job1', d))) for e in (engine, other)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(r['outcome'] for r in results) == ['ok', 'ok'], results
    assert engine.status('job1', d)['state'] == 'current' and engine.read('job1', d)['rows'][0][0] == 1
