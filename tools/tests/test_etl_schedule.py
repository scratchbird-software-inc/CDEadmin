"""Scheduled, unattended pipeline runs (docs/DATA_DEVELOPER.md DD-ETL): the migration and models, the scheduler on the report scheduler's machinery, and the schedule service."""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.data_developer import etl, etl_schedule as es
from pgadmin.cdeadmin.report_scheduler.models import ReportSchedulerError

ROOT = Path(__file__).resolve().parents[2]
sa = pytest.importorskip('sqlalchemy')
from alembic.migration import MigrationContext  # noqa: E402
from alembic.operations import Operations  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / ('web/migrations/versions/%s_.py' % name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TABLES = {'cde_dd_etl_schedule', 'cde_dd_etl_delegation', 'cde_dd_etl_credential', 'cde_dd_etl_occurrence'}


def test_the_migration_chains_enforces_its_constraints_and_reverses():
    previous, mine, kinds = load('cde_bi_jobs_v8'), load('cde_dd_etl_schedule_v1'), load('cde_dd_schedule_kinds_v1')
    assert mine.down_revision == previous.revision and kinds.down_revision == mine.revision
    engine = sa.create_engine('sqlite:///:memory:')
    with engine.connect() as c:
        meta = sa.MetaData()
        sa.Table('user', meta, sa.Column('id', sa.Integer(), primary_key=True))
        sa.Table('cde_endpoint', meta, sa.Column('id', sa.String(36), primary_key=True))
        meta.create_all(c)
        mine.op = Operations(MigrationContext.configure(c))
        mine.upgrade()
        assert TABLES <= set(sa.inspect(c).get_table_names())
        c.commit()
        kinds.op = mine.op
        kinds.upgrade()
        c.commit()
        c.execute(sa.text('PRAGMA foreign_keys=ON'))
        c.execute(sa.text('INSERT INTO user (id) VALUES (1)'))
        c.execute(sa.text("INSERT INTO cde_endpoint (id) VALUES ('ep')"))
        now = datetime.now(timezone.utc)
        table = sa.Table('cde_dd_etl_schedule', sa.MetaData(), autoload_with=c)
        base = dict(user_id=1, kind='pipeline', subject_id='p', subject_version=1, name='n', status='active', schedule='{}', schedule_anchor=now, servers='{}', acknowledged='{}',
                    consecutive_failures=0, created_at=now, updated_at=now)
        c.execute(table.insert().values(id='a', **base))
        for label, values in {'one schedule per subject': dict(id='b', **{**base, 'kind': 'capture'}), 'status': dict(id='c', **{**base, 'status': 'gone', 'subject_id': 'q'}),
                              'user': dict(id='d', **{**base, 'user_id': 9, 'subject_id': 'r'})}.items():
            with pytest.raises(sa.exc.IntegrityError):
                c.execute(table.insert().values(**values))
        delegation = sa.Table('cde_dd_etl_delegation', sa.MetaData(), autoload_with=c)
        row = dict(schedule_id='a', user_id=1, endpoint_id='ep', is_primary=True, writes=True, route_id='r', endpoint_generation='g', state='active', credential_generation=1, created_at=now,
                   updated_at=now, expires_at=now)
        c.execute(delegation.insert().values(id='d1', **row))
        with pytest.raises(sa.exc.IntegrityError):
            c.execute(delegation.insert().values(id='d2', **row))                                         # one delegation per server of a schedule
        occurrence = sa.Table('cde_dd_etl_occurrence', sa.MetaData(), autoload_with=c)
        o = dict(delegation_id='d1', scheduled_for=now, state='scheduled', phase='queued', progress='{}', created_at=now, updated_at=now)
        c.execute(occurrence.insert().values(id='o1', **o))
        with pytest.raises(sa.exc.IntegrityError):
            c.execute(occurrence.insert().values(id='o2', **o))                                           # one claim per instant
        with pytest.raises(sa.exc.IntegrityError):
            c.execute(occurrence.insert().values(id='o3', **{**o, 'scheduled_for': now + timedelta(hours=1), 'state': 'bogus'}))
        c.execute(table.insert().values(id='a3', **{**base, 'kind': 'capture', 'subject_id': 'z'}))
        c.execute(sa.text("DELETE FROM cde_dd_etl_schedule WHERE id = 'a'"))                              # deleting a schedule removes its delegations and occurrences
        assert c.execute(sa.select(sa.func.count()).select_from(occurrence)).scalar() == 0
        kinds.downgrade()                                                                                  # a capture schedule has no place in the old shape and goes
        old = {col['name'] for col in sa.inspect(c).get_columns('cde_dd_etl_schedule')}
        assert 'pipeline_id' in old and 'kind' not in old and c.execute(sa.text('SELECT COUNT(*) FROM cde_dd_etl_schedule')).scalar() == 0
        mine.downgrade()
        assert not TABLES & set(sa.inspect(c).get_table_names())
        mine.upgrade()
        kinds.upgrade()
        assert TABLES <= set(sa.inspect(c).get_table_names())
        for model, name in (('DDEtlSchedule', 'cde_dd_etl_schedule'), ('DDEtlDelegation', 'cde_dd_etl_delegation'), ('DDEtlCredential', 'cde_dd_etl_credential'),
                            ('DDEtlOccurrence', 'cde_dd_etl_occurrence')):
            import pgadmin.model as models
            assert {col.name for col in getattr(models, model).__table__.columns} == {col['name'] for col in sa.inspect(c).get_columns(name)}   # the model and the migration agree


class Row(SimpleNamespace):
    pass


def test_the_scheduler_is_the_report_scheduler_with_its_own_envelope_and_write_authority_only_where_asked():
    secrets = SimpleNamespace(register_resolver=lambda *a: None)
    s = es.PipelineScheduler(None, SimpleNamespace(secrets=secrets), None, repository=SimpleNamespace())
    assert s.resolver_id != 'cdeadmin.delegated-report-worker' and s.aad_schema == 'cdeadmin.etl-credential.v1' and s.credential_model == 'DDEtlCredential'
    assert 'data_write' in s._permissions(Row(writes=True)) and 'data_write' not in s._permissions(Row(writes=False))
    schedule = Row(status='active', kind='pipeline', schedule=json.dumps({'expression': '0 * * * *', 'timezone': 'UTC'}), schedule_anchor=datetime(2026, 1, 1))
    assert s._schedule_for(Row(is_primary=True, schedule=schedule)) == {'expression': '0 * * * *', 'timezone': 'UTC'}
    with pytest.raises(ReportSchedulerError):
        s._schedule_for(Row(is_primary=False, schedule=schedule))                                       # a read-only server's delegation is never scheduled itself
    with pytest.raises(ReportSchedulerError):
        s._schedule_for(Row(is_primary=True, schedule=Row(status='paused')))
    assert s._schedule_base(Row(schedule=schedule), None) == datetime(2026, 1, 1)
    assert s._schedule_base(Row(schedule=schedule), Row(scheduled_for=datetime(2026, 2, 1))) == datetime(2026, 2, 1)
    paused = []
    s.on_expired = paused.append
    s._expired(Row(schedule='x'))
    assert paused == ['x']


def test_a_schedule_is_five_fields_and_at_most_every_five_minutes():
    assert es.check_schedule({'expression': ' 0 3 * * * ', 'timezone': 'America/Toronto'}) == {'expression': '0 3 * * *', 'timezone': 'America/Toronto'}
    for bad in ({'expression': '* * * * *', 'timezone': 'UTC'}, {'expression': '*/4 * * * *', 'timezone': 'UTC'}, {'expression': '0 0 0 * * *', 'timezone': 'UTC'},
                {'expression': '0 * * * *', 'timezone': 'Nowhere/Land'}, {'expression': 'nope', 'timezone': 'UTC'}, {'expression': '0 * * * *'}, 'x', {'expression': '0 * * * *', 'timezone': 'UTC', 'x': 1}):
        with pytest.raises(es.ScheduleRefused):
            es.check_schedule(bad)
    assert es.check_schedule({'expression': '*/5 * * * *', 'timezone': 'UTC'})


def definition(mode='replace', source_sid=1, target_sid=2, with_sid=None, target_db=None):
    steps = [{'op': 'project', 'columns': ['a']}]
    if with_sid is not None:
        steps = [{'op': 'join', 'with_': {'side': {'sid': with_sid}, 'label': 'extra', 'table': 'x'}, 'how': 'inner', 'on': [{'left': 'a', 'right': 'a'}]}]
    return {'name': 'nightly', 'on_error': 'skip', 'steps': steps, 'source': {'side': {'sid': source_sid}, 'label': 'shopdb', 'table': 'sales'},
            'target': {'side': {'sid': target_sid, 'database_target_id': target_db}, 'label': 'reportdb', 'table': 'report', 'mode': mode}}


def test_every_server_of_a_pipeline_is_found_and_only_the_target_writes():
    found = es.sides_of(definition(source_sid=1, target_sid=2, with_sid=3))
    assert found == {'1': {'writes': False, 'label': 'shopdb'}, '3': {'writes': False, 'label': 'extra'}, '2': {'writes': True, 'label': 'reportdb'}}
    assert es.sides_of(definition(source_sid=2, target_sid=2))['2']['writes'] is True                 # a server that is both is written
    with pytest.raises(es.ScheduleRefused, match='chosen database'):
        es.sides_of(definition(target_db='other'))
    assert es.sides_of(definition(target_db='cdeadmin-server-scope'))


class FakeScheduler:
    def __init__(self):
        self.rows, self.revoked, self.fail_on = [], [], None
        self.enqueued, self.claims = [], []
        query = SimpleNamespace(filter_by=lambda **k: SimpleNamespace(first=lambda: Row(id=k.get('id'), state='executing')))
        self.repository = SimpleNamespace(enqueue=self._enqueue, occurrence=SimpleNamespace(query=query))

    def delegations_of(self, schedule_id):
        return [r for r in self.rows if r.schedule_id == schedule_id]

    def authorize_server(self, server, schedule, *, primary, writes, expires_in_days):
        if self.fail_on == server.id:
            raise RuntimeError('secret store down')
        row = Row(id='d%d' % (len(self.rows) + 1), schedule_id=schedule.id, schedule=schedule, endpoint_id='ep%d' % server.id, is_primary=primary, writes=writes, state='active',
                  expires_at=datetime(2026, 12, 27) + timedelta(days=expires_in_days))
        self.rows.append(row)
        return row, row.endpoint_id

    def revoke_schedule(self, schedule_id):
        self.revoked.append(schedule_id)
        for r in self.delegations_of(schedule_id):
            r.state = 'revoked'

    def _enqueue(self, delegation_id, scheduled_for, **_):
        self.enqueued.append(delegation_id)
        return Row(id='occ%d' % len(self.enqueued), delegation_id=delegation_id), True

    def claim(self, worker, occurrence_id):
        self.claims.append(worker)
        return Row(id=occurrence_id, claimed_by=worker, delegation=next(r for r in self.rows if r.is_primary)), 'tok'

    def transition(self, *a, **k):
        self.last = (a, k)

    def heartbeat(self, *a, **k):
        pass


class MemoryRepository:
    def __init__(self):
        self.rows = {}

    def get(self, owner, subject_id, kind='pipeline'):
        return next((r for r in self.rows.values() if (r.user_id, r.kind, r.subject_id) == (owner, kind, subject_id)), None)

    def save(self, row):
        self.rows[row.id] = row
        return row

    def delete(self, row):
        self.rows.pop(row.id, None)

    def occurrences(self, schedule_id, limit=20):
        return []


class Pipelines:
    def __init__(self, definition_):
        self.found = {'id': 'p1', 'version': 1, 'definition': definition_}

    def pipeline(self, owner, pipeline_id):
        return self.found if pipeline_id == 'p1' and self.found else None


class Stack:
    def __init__(self, mode='replace', **kw):
        self.clock = [datetime(2026, 12, 27, 9, 0)]
        self.scheduler, self.repo, self.pipes = FakeScheduler(), MemoryRepository(), Pipelines(definition(mode, **kw))
        self.ran, self.result = [], {'state': 'done', 'run': 'run1'}
        self.service = es.ScheduleService(self.scheduler, self.repo, es.PipelineKind(lambda: self.pipes, self.runner), lambda row: __import__('contextlib').nullcontext(), lambda: self.clock[0])
        self.servers = {1: Row(id=1, user_id=7), 2: Row(id=2, user_id=7), 3: Row(id=3, user_id=7)}

    def runner(self, owner, store, pid, version, defn, trigger):
        self.ran.append((owner, pid, version, trigger))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    def authorize(self, **over):
        args = dict(owner=7, pipeline_id='p1', schedule={'expression': '0 3 * * *', 'timezone': 'UTC'}, days=30, acknowledged={'replace': True}, typed='reportdb', server_for=self.servers.get)
        args.update(over)
        return self.service.authorize(args.pop('owner'), args.pop('pipeline_id'), args.pop('schedule'), args.pop('days'), args.pop('acknowledged'), args.pop('typed'), args.pop('server_for'))


def test_authorising_needs_the_name_typed_the_effect_acknowledged_and_the_owner_of_every_server():
    st = Stack(with_sid=3)
    with pytest.raises(es.ScheduleRefused, match='Type the name'):
        st.authorize(typed='x')
    with pytest.raises(es.ScheduleRefused, match='replaces every row'):
        st.authorize(acknowledged={})
    with pytest.raises(es.ScheduleRefused, match='1 to 365'):
        st.authorize(days=0)
    with pytest.raises(es.ScheduleRefused, match='1 to 365'):
        st.authorize(days=True)
    st.servers[3] = Row(id=3, user_id=99)
    with pytest.raises(es.ScheduleRefused, match='not a server of yours'):
        st.authorize()
    st.servers[3] = Row(id=3, user_id=7)
    assert st.repo.rows == {} and st.scheduler.rows == []                                                # nothing was created by a refusal
    shown = st.authorize()
    assert shown['status'] == 'active' and shown['subject_version'] == 1 and shown['acknowledged'] == {'replace': True}
    assert sorted((s['primary'], s['writes']) for s in shown['servers']) == [(False, False), (False, False), (True, True)] and all(s['unattended'] for s in shown['servers'])
    assert shown['next'] == ['2026-12-28T03:00:00Z', '2026-12-29T03:00:00Z', '2026-12-30T03:00:00Z']
    assert st.service.get(7, 'p1')['id'] == shown['id'] and st.service.get(8, 'p1') is None


def test_an_appending_pipeline_needs_its_own_acknowledgement_and_a_failed_authorisation_leaves_nothing():
    st = Stack('append')
    with pytest.raises(es.ScheduleRefused, match='adds its rows again'):
        st.authorize(acknowledged={'replace': True})
    assert st.authorize(acknowledged={'append': True})['acknowledged'] == {'append': True}
    st2 = Stack(with_sid=3)
    st2.scheduler.fail_on = 3
    with pytest.raises(RuntimeError):
        st2.authorize()
    assert st2.repo.rows == {} and st2.scheduler.revoked                                                  # the delegations made so far were revoked, the new schedule removed


def test_a_scheduled_run_records_how_it_ended_and_pauses_where_it_should():
    st = Stack()
    st.authorize()
    row = st.repo.get(7, 'p1')
    primary = next(d for d in st.scheduler.rows if d.is_primary)
    ok = st.service.run_delegated(primary)
    assert ok == {'state': 'delivered', 'phase': 'finished', 'error_code': None, 'run_id': 'run1'} and st.ran == [(7, 'p1', 1, 'schedule')] and row.last_state == 'done' and row.consecutive_failures == 0
    st.result = {'state': 'failed', 'run': 'r2'}
    for n in (1, 2):
        assert st.service.run_delegated(primary)['state'] == 'failed' and row.status == 'active' and row.consecutive_failures == n
    assert st.service.run_delegated(primary)['state'] == 'failed' and row.status == 'paused' and row.pause_reason == 'repeated_failures'
    assert st.service.run_delegated(primary)['phase'] == 'paused'                                          # a paused schedule runs nothing
    assert len(st.ran) == 4
    st.service.resume(7, 'p1')
    assert row.status == 'active' and row.consecutive_failures == 0
    st.result = {'state': 'unknown', 'run': 'r3'}
    assert st.service.run_delegated(primary)['state'] == 'outcome_unknown' and row.pause_reason == 'outcome_unknown'
    st.service.resume(7, 'p1')
    st.result = etl.PipelineRefused('A run of this pipeline ended with an unknown outcome. Look at the target, then settle that run before running again.')
    out = st.service.run_delegated(primary)
    assert out['state'] == 'failed' and 'unknown outcome' in out['error_code'] and row.pause_reason == 'outcome_unknown'                  # the manual rule holds for a schedule
    st.service.resume(7, 'p1')
    st.result = ValueError('/home/ann/secret path')
    assert 'secret' not in str(st.service.run_delegated(primary)['error_code'])                            # anything unexpected is named by class only


def test_a_changed_pipeline_an_expired_authority_and_a_revocation_stop_the_schedule():
    st = Stack(with_sid=3)
    st.authorize()
    row = st.repo.get(7, 'p1')
    primary = next(d for d in st.scheduler.rows if d.is_primary)
    st.pipes.found = {**st.pipes.found, 'version': 2}                                                      # the pipeline was saved again
    assert st.service.run_delegated(primary)['phase'] == 'refused' and row.pause_reason == 'definition_changed' and st.ran == []
    with pytest.raises(es.ScheduleRefused, match='saved again'):
        st.service.resume(7, 'p1')
    st.pipes.found = {**st.pipes.found, 'version': 1}
    st.service.resume(7, 'p1')
    st.scheduler.rows[0].expires_at = st.clock[0] - timedelta(seconds=1)                                   # one server's authority ran out
    assert st.service.run_delegated(primary)['phase'] == 'refused' and row.pause_reason == 'delegation_expired' and st.ran == []
    with pytest.raises(es.ScheduleRefused, match='expired or was revoked'):
        st.service.resume(7, 'p1')
    st.scheduler.rows[0].expires_at = st.clock[0] + timedelta(days=1)
    st.pipes.found = None                                                                                  # a deleted pipeline cannot be resumed either
    with pytest.raises(es.ScheduleRefused, match='no longer exists'):
        st.service.resume(7, 'p1')
    st.pipes.found = {'id': 'p1', 'version': 1, 'definition': definition(with_sid=3)}
    st.service.resume(7, 'p1')
    revoked = st.service.revoke(7, 'p1')
    assert revoked['status'] == 'paused' and revoked['pause_reason'] == 'revoked' and not any(s['unattended'] for s in revoked['servers'])
    with pytest.raises(es.ScheduleRefused, match='expired or was revoked'):
        st.service.resume(7, 'p1')
    assert st.service.remove(7, 'p1') == {'removed': True} and st.repo.get(7, 'p1') is None
    with pytest.raises(es.ScheduleRefused, match='no schedule'):
        st.service.pause(7, 'p1')


def test_run_now_queues_one_occurrence_and_runs_it_as_the_worker_would():
    st = Stack()
    st.authorize()
    got = st.service.run_now(7, 'p1')
    assert got['state'] == 'delivered' and st.ran == [(7, 'p1', 1, 'run_now')] and st.scheduler.claims == ['run-now:7']
    st.service.pause(7, 'p1')
    with pytest.raises(es.ScheduleRefused, match='paused'):
        st.service.run_now(7, 'p1')
    assert len(st.ran) == 1


def test_the_delegated_resolver_opens_each_side_from_its_own_delegation_and_writes_only_where_allowed():
    from pgadmin.cdeadmin.data_developer.host import MaskedCopyRefused
    calls = []

    class Perms:
        def require(self, *a):
            calls.append(a)

    provider = SimpleNamespace(permissions=Perms())
    sched = SimpleNamespace(delegations_of=lambda sid: [Row(endpoint_id='ep1', writes=False, id='d1'), Row(endpoint_id='ep2', writes=True, id='d2')],
                            runtime=lambda d: (provider, None, {'route': {'route_id': d.id}}))
    schedule = Row(id='s', servers=json.dumps({'1': 'ep1', '2': 'ep2'}))
    import pgadmin.cdeadmin.data_developer.routes as routes
    original = routes.engine_of
    routes.engine_of = lambda p: 'sqlite'
    try:
        resolve = es.delegated_resolver(sched, schedule)
        assert resolve({'sid': 1}, False)[1:3] == ({'route_id': 'd1'}, 'sqlite') and ('data_read', 'resource') in calls
        with pytest.raises(MaskedCopyRefused, match='reading only'):
            resolve({'sid': 1}, True)
        assert resolve({'sid': 2}, True)[1] == {'route_id': 'd2'} and ('data_write', 'resource') in calls and ('execute',) in calls
        with pytest.raises(MaskedCopyRefused, match='not authorised'):
            resolve({'sid': 9}, False)
        sched.runtime = lambda d: (_ for _ in ()).throw(RuntimeError('host db.internal refused'))
        with pytest.raises(MaskedCopyRefused, match='no longer valid') as info:
            resolve({'sid': 1}, False)
        assert 'internal' not in str(info.value)
    finally:
        routes.engine_of = original


def test_a_run_reads_through_the_forced_resolver_not_a_session():
    from pgadmin.cdeadmin.data_developer import routes
    seen = []
    with routes.forced_resolver(lambda side, writing: seen.append((side, writing)) or 'x'):
        assert routes._resolver(None, 1)({'sid': 5}, True) == 'x'
    assert seen == [({'sid': 5}, True)]
    assert getattr(routes._forced, 'resolve', None) is None


def test_the_report_scheduler_machinery_serves_the_pipeline_tables_for_real(tmp_path):
    """Enqueue, claim, heartbeat, transition and stale recovery on the real models and SQLAlchemy, through the pipeline scheduler subclass."""
    from flask import Flask
    import pgadmin.model as models
    from pgadmin.cdeadmin.report_scheduler import WorkerKeyRing
    app = Flask('t')
    app.config.update(SQLALCHEMY_DATABASE_URI='sqlite:///%s' % (tmp_path / 'c.db'), SQLALCHEMY_TRACK_MODIFICATIONS=False)
    models.db.init_app(app)
    secrets = SimpleNamespace(register_resolver=lambda *a: None)
    import base64
    ring = WorkerKeyRing({'k1': base64.b64encode(b'k' * 32).decode()}, 'k1')
    with app.app_context():
        models.db.metadata.create_all(models.db.engine, tables=[models.DDEtlSchedule.__table__, models.DDEtlDelegation.__table__, models.DDEtlCredential.__table__, models.DDEtlOccurrence.__table__])
        scheduler = es.PipelineScheduler(None, SimpleNamespace(secrets=secrets), ring)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        anchor = now - timedelta(hours=3)
        schedule = models.DDEtlSchedule(id='s1', user_id=1, kind='pipeline', subject_id='p1', subject_version=1, name='n', status='active', schedule=json.dumps({'expression': '0 * * * *', 'timezone': 'UTC'}),
                                        schedule_anchor=anchor, servers='{}', acknowledged='{}', consecutive_failures=0, created_at=anchor, updated_at=anchor)
        primary = models.DDEtlDelegation(id='d1', schedule_id='s1', user_id=1, endpoint_id='ep1', is_primary=True, writes=True, route_id='r', endpoint_generation='g', state='active',
                                         credential_generation=1, created_at=anchor, updated_at=anchor, expires_at=now + timedelta(days=1))
        reader = models.DDEtlDelegation(id='d2', schedule_id='s1', user_id=1, endpoint_id='ep2', is_primary=False, writes=False, route_id='r', endpoint_generation='g', state='active',
                                        credential_generation=1, created_at=anchor, updated_at=anchor, expires_at=now + timedelta(days=1))
        models.db.session.add_all([schedule, primary, reader])
        models.db.session.commit()
        counts = scheduler.enqueue_due()
        assert counts['scheduled'] + counts['missed'] >= 1 and counts['expired'] == 0                          # the instant that is due, on the target's delegation only
        assert models.DDEtlOccurrence.query.filter_by(delegation_id='d2').count() == 0 and models.DDEtlOccurrence.query.filter_by(delegation_id='d1').count() == counts['scheduled'] + counts['missed']
        assert scheduler.enqueue_due() == {'scheduled': 0, 'missed': 0, 'expired': 0}                      # an instant is queued once
        claimed = scheduler.claim('w1')
        assert claimed is not None and claimed[0].state == 'claimed' and claimed[0].delegation.schedule.subject_id == 'p1'
        occurrence, token = claimed
        scheduler.transition(occurrence.id, token, 'executing', 'executing', progress='{}')
        scheduler.transition(occurrence.id, token, 'delivered', 'finished', progress='{}', run_id='run9')
        assert models.DDEtlOccurrence.query.filter_by(id=occurrence.id).first().run_id == 'run9'
        schedule.status = 'paused'
        models.db.session.commit()
        assert scheduler.enqueue_due() == {'scheduled': 0, 'missed': 0, 'expired': 0}                      # a paused schedule queues nothing
        primary.expires_at = now - timedelta(seconds=1)
        models.db.session.commit()
        assert scheduler.enqueue_due()['expired'] >= 1 and primary.state == 'expired'
        models.db.session.remove()
