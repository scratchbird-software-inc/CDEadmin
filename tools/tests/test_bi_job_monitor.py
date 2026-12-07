"""The Analytics Monitor and Settings (AN-MON-01, AN-ADM-01, AN-ADM-02, AN-LIB-20): what they read, what they say, and that they only read.

The monitor's rules are tested on injected collaborators; the cache read-only ``peek`` and one real refresh run on a real Firebird local
store, like ``test_bi_cache_engine.py``.
"""
import datetime
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.bi_jobs import settings as bi_settings  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.monitor import AnalyticsMonitor, DEFAULT_RESULT_BYTES, trigger_text  # noqa: E402

NOW = datetime.datetime(2026, 12, 6, 10, 0, 0, tzinfo=datetime.timezone.utc)
HOUR = datetime.timedelta(hours=1)


def at(delta):
    return (NOW - delta).isoformat()


def job(job_id='j1', name='Sales analysis', owner=True, datasources=None):
    return {'job_id': job_id, 'name': name, 'is_owner': owner, 'datasources': datasources if datasources is not None else [
        {'name': 'sales', 'mode': 'cached', 'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 900}]}}},
        {'name': 'orders_feed', 'mode': 'cached', 'cache': {'refresh': {'triggers': [{'kind': 'server_event'}]}}},
        {'name': 'live_one', 'mode': 'live'}]}


def monitor(**over):
    rows = {('j1', 'sales'): {'cache_id': 'c1', 'state': 'current', 'last_refresh_at': NOW - HOUR, 'last_success_at': NOW - HOUR, 'num_rows': 300,
                              'num_bytes': 1000, 'failure_count': 0, 'last_error': None},
            ('j1', 'orders_feed'): {'cache_id': 'c2', 'state': 'stale', 'last_refresh_at': NOW - 2 * HOUR, 'last_success_at': NOW - 30 * HOUR,
                                    'num_rows': 5, 'num_bytes': 500, 'failure_count': 2, 'last_error': 'connection closed ' * 30}}
    logs = {'c1': [{'started_at': NOW - HOUR, 'outcome': 'ok'}, {'started_at': NOW - 40 * HOUR, 'outcome': 'ok'}],
            'c2': [{'started_at': NOW - 2 * HOUR, 'outcome': 'failed'}, {'started_at': NOW - 3 * HOUR, 'outcome': 'failed'}]}
    delivery = {'id': 'd1', 'job_id': 'j1', 'name': 'Weekly sales pack', 'kind': 'subscription', 'status': 'active', 'pause_reason': None,
                'switch': {'state': 'on'}, 'next_run_at': (NOW + HOUR).isoformat()}
    events = {'d1': [{'at': at(HOUR), 'outcome': 'sent', 'error_class': None, 'error_message': None,
                      'deliveries': [{'channel': 'email', 'state': 'delivered'}]},
                     {'at': at(2 * HOUR), 'outcome': 'error', 'error_class': 'delivery_failed', 'error_message': 'a channel did not deliver',
                      'deliveries': [{'channel': 'email', 'state': 'failed', 'code': 'smtp_refused'}]},
                     {'at': at(50 * HOUR), 'outcome': 'error', 'error_class': 'delivery_failed', 'error_message': 'old', 'deliveries': []}]}
    kwargs = dict(
        jobs=lambda user: [job()], peek=lambda job_id, ds: rows.get((job_id, ds['name'])), log=lambda cache_id, limit: logs.get(cache_id, []),
        deliveries=lambda user, job_id: [delivery], history=lambda user, did, limit: events.get(did, []),
        publications=lambda user, job_id: [{'fleet': [{'state': 'active', 'last_seen_at': at(datetime.timedelta(minutes=2))},
                                                       {'state': 'active', 'last_seen_at': at(5 * HOUR)}, {'state': 'revoked', 'last_seen_at': None}]}],
        trash=lambda user: (100, 1000), clock=lambda: NOW)
    kwargs.update(over)
    return AnalyticsMonitor(**kwargs)


def test_the_overview_counts_the_window_lists_refresh_state_and_says_what_is_stale():
    answer = monitor().overview(7, '24h')
    assert answer['counts'] == {'refreshes': 3, 'failed': 2, 'deliveries': 1, 'devices_online': 1, 'devices_total': 2, 'stale': 1}
    assert [(r['datasource'], r['state']) for r in answer['refresh']] == [('orders_feed', 'stale'), ('sales', 'current')]   # trouble first, live skipped
    stale = answer['refresh'][0]
    assert stale['trigger'] == 'server event' and stale['failure_count'] == 2 and len(stale['error']) == 200 and stale['next_due_at'] is None
    sales = answer['refresh'][1]
    assert sales['trigger'] == 'every 15 min' and sales['rows'] == 300 and sales['next_due_at'] == (NOW - HOUR + 15 * HOUR / 60).isoformat()


def test_a_longer_window_counts_more_and_an_unknown_window_is_refused():
    assert monitor().overview(7, '7d')['counts']['refreshes'] == 4
    assert monitor().overview(7, '7d')['failures'][-1]['reason'] == 'old'
    with pytest.raises(ValueError, match='window'):
        monitor().overview(7, 'forever')


def test_delivery_failures_say_when_what_channel_and_why_and_only_within_the_window():
    failures = monitor().overview(7, '24h')['failures']
    assert failures == [{'at': at(2 * HOUR), 'job': 'Sales analysis', 'item': 'Weekly sales pack', 'delivery_id': 'd1', 'channel': 'email',
                         'reason': 'a channel did not deliver'}]


def test_the_queue_lists_what_runs_next_in_order_and_a_paused_delivery_says_why():
    queue = monitor().overview(7)['queue']
    assert {(q['kind'], q['item']) for q in queue} == {('refresh', 'sales'), ('delivery', 'Weekly sales pack')}
    assert all(q['next_at'] for q in queue) and queue == sorted(queue, key=lambda q: q['next_at'])
    paused = {'id': 'd2', 'job_id': 'j1', 'name': 'Alert', 'kind': 'alert', 'status': 'paused', 'pause_reason': 'repeated_failures',
              'switch': {'state': 'on'}, 'next_run_at': None}
    queue = monitor(deliveries=lambda user, job_id: [paused]).overview(7)['queue']
    assert {'kind': 'delivery', 'job': 'Sales analysis', 'item': 'Alert', 'job_id': 'j1', 'delivery_id': 'd2', 'next_at': None,
            'state': 'paused: repeated_failures'} in queue


def test_the_allowance_is_the_users_own_trash_and_the_bytes_of_the_caches_they_own():
    answer = monitor().overview(7)['allowance']
    assert answer == {'trash': {'used': 100, 'limit': 1000}, 'results': {'used': 1500, 'limit': DEFAULT_RESULT_BYTES, 'enforced': False}}
    shared = monitor(jobs=lambda user: [job('j1~u7', owner=False)], peek=lambda job_id, ds: {'cache_id': 'x', 'state': 'current', 'num_bytes': 9999,
                                                                                            'failure_count': 0}).overview(7)
    assert shared['allowance']['results']['used'] == 0                     # a private copy of someone else's job is not charged to the owner's count
    assert monitor(result_limit=4096).overview(7)['allowance']['results']['limit'] == 4096


def test_a_datasource_never_refreshed_is_said_so_and_an_empty_account_is_empty():
    answer = monitor(peek=lambda job_id, ds: None).overview(7)
    assert {r['state'] for r in answer['refresh']} == {'never refreshed'} and answer['counts']['refreshes'] == 0
    empty = monitor(jobs=lambda user: [], deliveries=lambda *a: [], publications=lambda *a: []).overview(7)
    assert empty['refresh'] == [] and empty['queue'] == [] and empty['failures'] == [] and empty['counts']['devices_total'] == 0


def test_the_monitor_only_reads_and_trigger_words_are_plain():
    calls = []
    monitor(peek=lambda job_id, ds: calls.append(('peek', job_id)) or None).overview(7)
    assert {c[0] for c in calls} == {'peek'}
    assert trigger_text([{'kind': 'interval', 'seconds': 900}, {'kind': 'schedule', 'cron': '0 6 * * *'}, {'kind': 'kafka'}]) == 'every 15 min, 0 6 * * *, Kafka'
    assert trigger_text([{'kind': 'interval', 'seconds': 45}]) == 'every 45 s' and trigger_text([]) == 'manual'


# -- Settings ----------------------------------------------------------------------------------------------------------------------------------------------
def test_settings_list_every_key_with_its_meaning_and_never_a_secret_or_a_host_list():
    shown = bi_settings.describe({'CDEADMIN_BI_EMBED_ENABLED': True, 'CDEADMIN_BI_DEVICE_SECRET': 'super-secret-key',
                                  'CDEADMIN_BI_WEBHOOK_HOSTS': {'hooks.example.test': {}}, 'CDEADMIN_BI_WEBHOOK_TIMEOUT': 9,
                                  'CDEADMIN_BI_AI_HOSTS': {}})
    by = {row['key']: row for row in shown}
    assert by['CDEADMIN_BI_EMBED_ENABLED']['value'] == 'on' and by['CDEADMIN_BI_EMBED_ENABLED']['source'] == 'configured'
    assert by['CDEADMIN_BI_DEVICE_SECRET']['value'] == 'set' and by['CDEADMIN_BI_WEBHOOK_HOSTS']['value'] == '1 entry'
    assert by['CDEADMIN_BI_WEBHOOK_TIMEOUT']['value'] == '9' and by['CDEADMIN_BI_AI_HOSTS']['source'] == 'default'
    assert by['CDEADMIN_BI_AI_ENABLED']['value'] == 'off' and by['CDEADMIN_BI_AI_ENABLED']['source'] == 'default'
    assert 'super-secret-key' not in repr(shown) and 'hooks.example.test' not in repr(shown)
    assert all(row['group'] and row['meaning'] for row in shown) and len({row['key'] for row in shown}) == len(shown)


def test_every_configuration_key_the_code_reads_is_listed():
    import re
    seen = set()
    for path in (ROOT / 'web/pgadmin/cdeadmin').rglob('*.py'):
        seen.update(re.findall(r"['\"](CDEADMIN_BI_[A-Z_]+)['\"]", path.read_text(encoding='utf-8', errors='ignore')))
    listed = {key for _g, key, *_rest in bi_settings.KEYS}
    assert seen - listed == set(), 'a CDEADMIN_BI_* key the code reads is not on the Settings page'


def test_the_result_allowance_is_the_configured_positive_number_else_256_mib(monkeypatch):
    assert bi_settings.result_allowance({}) == DEFAULT_RESULT_BYTES
    assert bi_settings.result_allowance({bi_settings.RESULT_ALLOWANCE_KEY: 1024}) == 1024
    for bad in (0, -5, 'lots', None, ''):
        assert bi_settings.result_allowance({bi_settings.RESULT_ALLOWANCE_KEY: bad}) == DEFAULT_RESULT_BYTES
    monkeypatch.setenv(bi_settings.RESULT_ALLOWANCE_KEY, '2048')
    assert bi_settings.result_allowance({}) == 2048


# -- the cache's read-only peek, on a real local store -------------------------------------------------------------------------------------------------
def test_peek_reads_a_cache_row_without_creating_one(tmp_path):
    from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
    from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
    from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
    ds = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c1', 'object': {'kind': 'table', 'name': 'public.orders'},
                               'columns': [{'name': 'order_id'}], 'cache': {}})
    engine = CacheEngine(LocalBiStore(tmp_path / 'bi_local.fdb'))
    assert engine.peek('job-1', ds) is None
    assert engine.peek('job-1', ds) is None                                 # asking again still creates nothing
    created = engine.ensure('job-1', ds)
    seen = engine.peek('job-1', ds)
    assert seen['cache_id'] == created['cache_id'] and seen['state'] == 'empty'
