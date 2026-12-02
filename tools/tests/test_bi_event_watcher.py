"""Refresh of cached datasources on server events: subscriptions, rises, debounce, lost subscriptions."""
from pgadmin.cdeadmin.bi_jobs.event_watcher import EventWatcher, event_names


def ds(name='orders', events=('ORDERS_CHANGED',), mode='cached', more=()):
    triggers = [{'kind': 'event', 'event': e} for e in events] + list(more)
    return {'name': name, 'mode': mode, 'cache': {'refresh': {'triggers': triggers}}}


class Fake:
    """A stand-in for the native subscription service."""

    def __init__(self, jobs):
        self.job_list, self.now, self.calls, self.refreshed, self.errors = jobs, 0.0, [], [], []
        self.counts, self.state, self.next_id = {}, 'listening', 0

    def watcher(self, **kw):
        w = EventWatcher(lambda: self.job_list, self.start, self.poll, self.stop, lambda u, j, d: self.refreshed.append((j['job_id'], d['name'])),
                         clock=lambda: self.now, on_error=lambda k, e: self.errors.append((k, str(e))), **kw)
        return w

    def start(self, user, job, d, names):
        self.next_id += 1
        self.calls.append(('start', tuple(names)))
        self.counts = dict.fromkeys(names, 0)
        return {'subscription_id': f's{self.next_id}', 'state': 'listening', 'counts': {n: str(v) for n, v in self.counts.items()}}

    def poll(self, user, job, d, sid):
        return {'state': self.state, 'counts': {n: str(v) for n, v in self.counts.items()}}

    def stop(self, user, job, d, sid):
        self.calls.append(('stop', sid))


def one(*datasources):
    return [(7, {'job_id': 'j1', 'datasources': list(datasources)})]


def test_the_event_names_of_a_cached_datasource_only():
    assert event_names(ds(events=('A', 'B', 'A'), more=[{'kind': 'interval', 'seconds': 60}])) == ['A', 'B']
    assert event_names(ds(mode='live')) == [] and event_names({'name': 'x', 'mode': 'cached', 'cache': {'refresh': {'triggers': [{'kind': 'manual'}]}}}) == []
    assert len(event_names(ds(events=tuple(f'E{i}' for i in range(20))))) == 15


def test_a_rise_in_the_event_count_refreshes_once_and_nothing_else_does():
    f = Fake(one(ds()))
    w = f.watcher()
    assert w.run_once() == [] and f.calls == [('start', ('ORDERS_CHANGED',))] and f.refreshed == []          # starting a subscription refreshes nothing
    assert w.run_once() == [] and f.refreshed == []
    f.counts['ORDERS_CHANGED'] = 2                                                                              # two events between passes
    f.now = 100
    assert w.run_once() == [('j1', 'orders')] and f.refreshed == [('j1', 'orders')]
    assert w.run_once() == [] and len(f.refreshed) == 1                                                         # the same count is not new news


def test_a_burst_of_events_refreshes_once_per_debounce_period_and_the_rest_waits():
    f = Fake(one(ds()))
    w = f.watcher(debounce=10)
    w.run_once()
    f.counts['ORDERS_CHANGED'] = 1
    f.now = 100
    w.run_once()
    f.counts['ORDERS_CHANGED'] = 2
    f.now = 103
    assert w.run_once() == [] and len(f.refreshed) == 1                                                         # too soon
    f.now = 111
    assert w.run_once() == [('j1', 'orders')] and len(f.refreshed) == 2                                         # the held one goes out later
    f.now = 200
    assert w.run_once() == [] and len(f.refreshed) == 2


def test_a_lost_subscription_is_restarted_and_refreshes_once_to_catch_up():
    f = Fake(one(ds()))
    w = f.watcher()
    w.run_once()
    f.state = 'failed'
    assert w.run_once() == [] and any('ended (failed)' in e[1] for e in f.errors)
    f.state = 'listening'
    f.now = 50
    assert w.run_once() == [('j1', 'orders')] and [c[0] for c in f.calls] == ['start', 'start']                 # a new subscription, then one catch-up refresh
    f.now = 200
    assert w.run_once() == [] and len(f.refreshed) == 1


def test_a_datasource_that_loses_its_event_trigger_or_its_job_is_unsubscribed_and_changed_names_resubscribe():
    f = Fake(one(ds()))
    w = f.watcher()
    w.run_once()
    f.job_list = one(ds(events=('OTHER',)))
    w.run_once()
    assert f.calls == [('start', ('ORDERS_CHANGED',)), ('stop', 's1'), ('start', ('OTHER',))]
    f.job_list = one(ds(events=()))
    w.run_once()
    assert f.calls[-1] == ('stop', 's2') and w.subs == {}


def test_one_failing_datasource_does_not_stop_the_others_and_close_stops_every_subscription():
    f = Fake(one(ds('a'), ds('b')))
    real = f.start
    f.start = lambda u, j, d, n: (_ for _ in ()).throw(RuntimeError('no connection')) if d['name'] == 'a' else real(u, j, d, n)
    w = f.watcher()
    w.run_once()
    assert f.errors == [(('j1', 'a'), 'no connection')] and list(w.subs) == [('j1', 'b')]
    w.close()
    assert f.calls[-1][0] == 'stop' and w.subs == {}
