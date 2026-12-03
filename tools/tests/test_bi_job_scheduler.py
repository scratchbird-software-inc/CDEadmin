"""Timed refresh of cached datasources (docs/ANALYTICS_JOB_MODEL.md section 5.1)."""
import datetime

from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.scheduler import RefreshScheduler, is_due, next_due

UTC = datetime.timezone.utc
T0 = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def ds(triggers, **cache):
    return normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 't'},
                                 'cache': dict(refresh={'triggers': triggers}, **cache)})


def row(last=None, failures=0, state='current'):
    return {'state': state, 'last_refresh_at': last, 'last_success_at': last if not failures else None, 'failure_count': failures}


def test_an_interval_is_due_after_it_has_passed():
    d = ds([{'kind': 'interval', 'seconds': 900}])
    assert is_due(d, row(), T0)                                            # never refreshed
    assert not is_due(d, row(T0), T0 + datetime.timedelta(minutes=14))
    assert is_due(d, row(T0), T0 + datetime.timedelta(minutes=15))


def test_a_schedule_fires_in_its_own_time_zone():
    d = ds([{'kind': 'schedule', 'cron': '0 6 * * 1-5', 'time_zone': 'America/Toronto'}])
    last = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=UTC)               # Tue 07:00 Toronto
    assert next_due(d['cache']['refresh']['triggers'][0], last) == datetime.datetime(2026, 12, 2, 11, 0, tzinfo=UTC)
    assert not is_due(d, row(last), datetime.datetime(2026, 12, 2, 10, 59, tzinfo=UTC))
    assert is_due(d, row(last), datetime.datetime(2026, 12, 2, 11, 0, tzinfo=UTC))
    friday = datetime.datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    assert next_due(d['cache']['refresh']['triggers'][0], friday) == datetime.datetime(2026, 12, 7, 11, 0, tzinfo=UTC)   # skips the weekend


def test_manual_event_and_kafka_triggers_are_not_timed():
    d = ds([{'kind': 'manual'}, {'kind': 'event', 'event': 'ORDERS_CHANGED'}, {'kind': 'kafka', 'topic': 't'}])
    assert not is_due(d, row(T0), T0 + datetime.timedelta(days=30))
    assert next_due({'kind': 'manual'}, T0) is None


def test_the_earliest_of_several_triggers_counts():
    d = ds([{'kind': 'interval', 'seconds': 3600}, {'kind': 'interval', 'seconds': 60}])
    assert is_due(d, row(T0), T0 + datetime.timedelta(seconds=61))


def test_a_failed_refresh_is_retried_after_the_back_off_until_its_retries_are_used():
    d = ds([{'kind': 'interval', 'seconds': 86400}], failure={'retries': 2, 'backoff_seconds': 300})
    assert not is_due(d, row(T0, failures=1), T0 + datetime.timedelta(seconds=299))
    assert is_due(d, row(T0, failures=1), T0 + datetime.timedelta(seconds=300))
    assert is_due(d, row(T0, failures=2), T0 + datetime.timedelta(seconds=300))
    assert not is_due(d, row(T0, failures=3), T0 + datetime.timedelta(seconds=300))       # retries spent: wait for the next trigger
    assert is_due(d, row(T0, failures=3), T0 + datetime.timedelta(days=1))


def test_only_cached_datasources_that_are_not_already_refreshing_are_due():
    d = ds([{'kind': 'interval', 'seconds': 60}])
    assert not is_due(d, row(T0, state='refreshing'), T0 + datetime.timedelta(hours=1))
    live = normalize_datasource({'name': 'v', 'mode': 'live', 'connection_ref': 'c', 'object': {'kind': 'view', 'name': 'v'}})
    assert not is_due(live, row(), T0)


def test_a_pass_refreshes_what_is_due_and_one_failure_does_not_stop_the_rest():
    due = ds([{'kind': 'interval', 'seconds': 60}])
    fresh = ds([{'kind': 'interval', 'seconds': 3600}])
    jobs = [(1, {'job_id': 'j1', 'datasources': [dict(due, name='a'), dict(fresh, name='b'), dict(due, name='c')]})]
    state = {'a': row(T0), 'b': row(T0), 'c': row(T0)}
    refreshed, errors = [], []

    def refresh(user, job, d):
        if d['name'] == 'a':
            raise RuntimeError('connection is not open')
        refreshed.append(d['name'])
    s = RefreshScheduler(lambda: jobs, lambda jid, d: state[d['name']], refresh, clock=lambda: T0 + datetime.timedelta(minutes=5),
                         on_error=lambda key, e: errors.append((key, str(e))))
    assert s.run_once() == [('j1', 'c')]
    assert refreshed == ['c'] and errors == [(('j1', 'a'), 'connection is not open')]
