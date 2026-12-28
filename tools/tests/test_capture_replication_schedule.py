"""Unattended capture passes and replication observations (docs/DATA_DEVELOPER.md DD-CDC, DD-REP): the kinds on the schedule service, with real SQLite capture and a fake scheduler."""
import sqlite3
from contextlib import contextmanager, nullcontext
from datetime import datetime
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.data_developer import cdc_store, etl_schedule as es, host, repl_store, routes, schedule_kinds as kinds
from pgadmin.cdeadmin.data_developer.cdc_routes import capture_pass
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint
from test_etl_schedule import FakeScheduler, MemoryRepository, Row

SOURCE = {'side': {'sid': 1}, 'label': 'shopdb'}
SINK = {'side': {'sid': 2}, 'label': 'mirrordb', 'table': 'mirror'}
SCHEDULE = {'expression': '0 * * * *', 'timezone': 'UTC'}


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv('CDEADMIN_CAPTURE_STORE_PATH', str(tmp_path / 'c.fdb'))
    cdc_store._shared = None
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    s.execute('CREATE TABLE people (id integer not null, name varchar(20))')
    s.executemany('INSERT INTO people VALUES (?,?)', [(1, 'ann'), (2, 'bob')])
    t.execute('CREATE TABLE mirror (id integer not null, name varchar(20))')
    conns = {'s': s, 't': t}

    @contextmanager
    def fake_open(provider, route, engine, schema, *, writing):
        c = conns[provider]
        c.execute('BEGIN')
        yield CopyEndpoint(c, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        if c.in_transaction:
            c.execute('ROLLBACK')
    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: ({1: 's', 2: 't'}[int(side['sid'])], {}, 'sqlite', None))
    monkeypatch.setattr(host, 'open_side', fake_open)
    yield s, t
    if cdc_store._shared is not None:
        cdc_store._shared.close()
        cdc_store._shared = None
    s.close()
    t.close()


class Stack:
    def __init__(self, kind):
        self.clock = [datetime(2026, 12, 28, 9, 0)]
        self.scheduler, self.repo = FakeScheduler(), MemoryRepository()
        self.service = es.ScheduleService(self.scheduler, self.repo, kind, lambda row: nullcontext(), lambda: self.clock[0])
        self.servers = {1: Row(id=1, user_id=7), 2: Row(id=2, user_id=7)}

    def authorize(self, subject, **over):
        args = dict(schedule=SCHEDULE, days=30, acknowledged={}, typed=None, name=None)
        args.update(over)
        return self.service.authorize(7, subject, args['schedule'], args['days'], args['acknowledged'], args['typed'], self.servers.get, args['name'])

    def primary(self):
        return next(d for d in self.scheduler.rows if d.is_primary)


def saved(store, sink=True, name='people'):
    from pgadmin.cdeadmin.data_developer import cdc_capture as cap
    made = store.save(7, cap.validate({'name': name, 'source': {**SOURCE, 'table': 'people'}, 'key': ['id'], 'columns': [], **({'sink': SINK} if sink else {})}))
    return made['id']


def baselined(world, store, flow_id):
    from pgadmin.cdeadmin.data_developer import cdc_capture as cap
    from pgadmin.cdeadmin.data_developer.cdc_routes import project, read_flow_source
    flow = store.flow(7, flow_id)
    _e, columns, rows, table_columns = read_flow_source(None, 7, flow)
    schema = cap.schema_of(table_columns, flow['definition']['columns'], flow['definition']['key'])
    names = [c['name'] for c in schema]
    store.baseline(7, flow_id, schema, cap.snapshot(names, project(columns, rows, names), flow['definition']['key']), len(rows), 'baseline')


def test_a_capture_flow_is_scheduled_only_when_ready_and_its_sink_is_acknowledged(world):
    store = cdc_store.shared_store()
    fid = saved(store)
    st = Stack(kinds.CaptureKind(None))
    with pytest.raises(es.ScheduleRefused, match='Take a baseline'):
        st.authorize(fid)
    baselined(world, store, fid)
    with pytest.raises(es.ScheduleRefused, match='delivers the changes it finds to mirror'):
        st.authorize(fid, typed='mirrordb')
    with pytest.raises(es.ScheduleRefused, match='Type the name of the target database exactly to confirm: mirrordb'):
        st.authorize(fid, acknowledged={'deliver': True})
    with pytest.raises(es.ScheduleRefused, match='not found'):
        st.authorize('nope', acknowledged={'deliver': True}, typed='mirrordb')
    shown = st.authorize(fid, acknowledged={'deliver': True}, typed='mirrordb')
    assert shown['kind'] == 'capture' and shown['subject_version'] == 1 and sorted((s['primary'], s['writes']) for s in shown['servers']) == [(False, False), (True, True)]
    assert st.service.get(7, fid)['id'] == shown['id'] and st.repo.get(7, fid, 'pipeline') is None             # a schedule is of its kind


def test_a_flow_without_a_sink_needs_nothing_acknowledged_and_its_source_is_read_only(world):
    store = cdc_store.shared_store()
    fid = saved(store, sink=False)
    baselined(world, store, fid)
    st = Stack(kinds.CaptureKind(None))
    shown = st.authorize(fid)
    assert [(s['primary'], s['writes']) for s in shown['servers']] == [(True, False)]


def test_a_scheduled_pass_captures_and_delivers_and_pauses_where_a_person_must_decide(world):
    s, t = world
    store = cdc_store.shared_store()
    fid = saved(store)
    baselined(world, store, fid)
    st = Stack(kinds.CaptureKind(None))
    st.authorize(fid, acknowledged={'deliver': True}, typed='mirrordb')
    row = st.repo.get(7, fid, 'capture')
    primary = st.primary()
    s.execute('DELETE FROM people WHERE id = 1')
    s.execute("INSERT INTO people VALUES (3, 'cy')")
    out = st.service.run_delegated(primary)
    assert out['state'] == 'delivered' and out['run_id'] == '2' and row.last_state == 'done' and sorted(t.execute('SELECT id FROM mirror').fetchall()) == [(3,)]
    assert store.flow(7, fid)['delivered_seq'] == 2
    assert st.service.run_delegated(primary)['state'] == 'delivered'                                           # nothing changed: a pass with no events is a good pass
    s.execute('ALTER TABLE people ADD COLUMN extra text')                                                     # the table's columns changed
    out = st.service.run_delegated(primary)
    assert out['state'] == 'failed' and row.status == 'paused' and row.pause_reason == 'flow_stopped' and store.flow(7, fid)['state'] == 'stopped'
    st.service.resume(7, fid)                                                                                  # resuming does not decide for the person
    out = st.service.run_delegated(primary)
    assert out['state'] == 'failed' and 'stopped' in out['error_code'] and row.consecutive_failures == 1


def test_an_unconfirmed_delivery_pauses_the_schedule_until_a_person_settles_it(world, monkeypatch):
    s, t = world
    store = cdc_store.shared_store()
    fid = saved(store)
    baselined(world, store, fid)
    st = Stack(kinds.CaptureKind(None))
    st.authorize(fid, acknowledged={'deliver': True}, typed='mirrordb')
    row = st.repo.get(7, fid, 'capture')
    s.execute("INSERT INTO people VALUES (3, 'cy')")
    real = CopyEndpoint.end

    def end(self, how):
        if how == 'commit':
            raise RuntimeError('link lost')
        return real(self, how)
    monkeypatch.setattr(CopyEndpoint, 'end', end)
    out = st.service.run_delegated(st.primary())
    monkeypatch.setattr(CopyEndpoint, 'end', real)
    assert out['state'] == 'outcome_unknown' and row.pause_reason == 'outcome_unknown' and store.flow(7, fid)['state'] == 'unknown'
    with pytest.raises(es.ScheduleRefused, match='unknown outcome'):
        st.service.authorize(7, fid, SCHEDULE, 30, {'deliver': True}, 'mirrordb', st.servers.get)           # a flow in doubt cannot be scheduled again either


def test_saving_the_flow_again_pauses_its_schedule(world):
    store = cdc_store.shared_store()
    fid = saved(store)
    baselined(world, store, fid)
    st = Stack(kinds.CaptureKind(None))
    st.authorize(fid, acknowledged={'deliver': True}, typed='mirrordb')
    from pgadmin.cdeadmin.data_developer import cdc_capture as cap
    store.save(7, cap.validate({'name': 'people', 'source': {**SOURCE, 'table': 'people'}, 'key': ['id'], 'columns': ['id'], 'sink': SINK}), fid)
    out = st.service.run_delegated(st.primary())
    assert out['phase'] == 'refused' and st.repo.get(7, fid, 'capture').pause_reason == 'definition_changed'


def test_a_flow_reached_through_a_chosen_database_cannot_be_scheduled(world):
    from pgadmin.cdeadmin.data_developer import cdc_capture as cap
    store = cdc_store.shared_store()
    made = store.save(7, cap.validate({'name': 'x', 'source': {'side': {'sid': 1, 'database_target_id': 'other'}, 'label': 'shopdb', 'table': 'people'}, 'key': ['id'], 'columns': []}))
    with pytest.raises(es.ScheduleRefused, match='chosen database'):
        Stack(kinds.CaptureKind(None)).authorize(made['id'])


def test_the_capture_pass_is_the_one_the_page_runs(world):
    store = cdc_store.shared_store()
    fid = saved(store)
    baselined(world, store, fid)
    result = capture_pass(None, 7, store, store.flow(7, fid))
    assert result['state'] == 'captured' and result['events'] == 0 and result['delivery'] == {'state': 'none', 'delivered': 0}


def test_a_server_observation_is_scheduled_read_only_and_records_history(tmp_path, monkeypatch):
    seen = []
    kind = kinds.ReplicationKind(None, store=lambda: 'store', runner=lambda app, owner, side, store: seen.append((owner, side, store)) or {'events': []})
    st = Stack(kind)
    with pytest.raises(es.ScheduleRefused, match='registered server'):
        st.authorize('x')
    shown = st.authorize('1', name='Production')
    assert shown['kind'] == 'replication' and [(s['primary'], s['writes']) for s in shown['servers']] == [(True, False)] and shown['acknowledged'] == {}
    assert st.repo.get(7, '1', 'replication').name == 'Production'
    out = st.service.run_delegated(st.primary())
    assert out['state'] == 'delivered' and seen == [(7, {'sid': 1, 'label': 'Production'}, 'store')]
    st.servers[1] = Row(id=1, user_id=99)
    with pytest.raises(es.ScheduleRefused, match='not a server of yours'):
        st.authorize('1')


def test_a_server_that_cannot_be_read_counts_as_a_failure_and_three_pause_the_schedule(monkeypatch):
    def boom(app, owner, side, store):
        raise host.MaskedCopyRefused('The server could not be read. Check that it is connected.')
    st = Stack(kinds.ReplicationKind(None, store=lambda: None, runner=boom))
    st.authorize('1')
    row = st.repo.get(7, '1', 'replication')
    for n in (1, 2, 3):
        out = st.service.run_delegated(st.primary())
        assert out['state'] == 'failed' and 'could not be read' in out['error_code']
    assert row.status == 'paused' and row.pause_reason == 'repeated_failures'


def test_the_real_observation_is_the_one_the_page_records(tmp_path, monkeypatch):
    from pgadmin.cdeadmin.data_developer import repl_routes
    monkeypatch.setenv('CDEADMIN_REPLICATION_STORE_PATH', str(tmp_path / 'r.fdb'))
    repl_store._shared = None
    store = repl_store.shared_store()
    try:
        monkeypatch.setattr(routes, '_discover', lambda app, owner, side, what: {'engine': 'x', 'label': 'S', 'servers': [], 'links': [], 'measures': [], 'notes': []})
        got = repl_routes.observe_side(None, 7, {'sid': 1, 'label': 'Prod'}, store)
        assert got['lag_seconds'] and len(store.history(7, '1:')['observations']) == 1
    finally:
        store.close()
        repl_store._shared = None
