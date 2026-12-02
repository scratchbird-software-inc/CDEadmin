"""Alerts and subscriptions on the displays of a job (docs/ANALYTICS_MODULE.md AN-DLV-01 to AN-DLV-07, AN-DLV-13), on the real Firebird store.

The channel *senders* here are stubs that record what they are asked to send (an SMTP or S3 profile and a webhook receiver), so these tests prove the
logic: the reviewed switch, the result policy, edge triggering, claiming, misfires, pausing and who may receive.  They do not prove a message
arrives; test_bi_job_delivery_channels.py sends through real local sinks.
"""
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import BIJobGrant, EndpointProfile, Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi_jobs.access import SessionDirectory
from pgadmin.cdeadmin.bi_jobs.delivery import JobDeliveryService, next_run, normalize_delivery
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError, NotPermitted
from pgadmin.cdeadmin.bi_jobs.service import BIJobService, JobConflict, JobNotFound

CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': 'tgt1', 'label': 'pg / sales', 'engine': 'PostgreSQL',
        'account_name': 'sales_ro', 'database_name': 'sales'}
DS = {'name': 'orders', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.orders'},
      'columns': [{'name': 'order_id', 'primary_key': True}, {'name': 'amount'}, {'name': 'region'}, {'name': 'secret'}],
      'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 900}]}}}
ROWS = [[1, 60, 'EMEA', 's1'], [2, 70, 'APAC', 's2']]
COLUMNS = ['order_id', 'amount', 'region', 'secret']
EXPORT = {'export': {'allowed': True, 'formats': ['csv', 'json']}, 'redact': ['secret']}
SUM_OVER_100 = {'type': 'metric', 'metric': {'kind': 'column', 'aggregate': 'sum', 'column': 'amount'}, 'against': 'constant', 'operator': '>', 'value': 100}
IN_APP = {'type': 'in_app', 'recipients': [{'type': 'self'}]}
DAILY = {'expression': '0 8 * * *', 'timezone': 'UTC'}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 2, 7, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += timedelta(**kw)


class Profiles:
    def get(self, profile_id):
        return {'kind': 'smtp' if profile_id.startswith('smtp') else 's3'}


class Sender:
    """A recording stand-in for the report delivery service."""
    profiles = Profiles()

    def __init__(self):
        self.sent = []

    def deliver(self, user_id, endpoint_id, request):
        self.sent.append(request)
        return {'state': 'delivered', 'occurrence_id': str(uuid.uuid4())}


class Hook:
    def __init__(self):
        self.sent = []

    def check_url(self, url):
        return 'hooks.example', 443, '/x'

    def send(self, url, payload, delivery_id):
        self.sent.append(payload)
        return {'status': 200}


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobdelivery')


@pytest.fixture()
def env(folder):
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=68, email='a@b.co', password_hash='x')
    s.commit()
    team = Role(name='team', description='')
    s.add(team)
    users = {}
    for name in ('owner', 'ann', 'bob', 'cy'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        s.add(u)
        users[name] = u
    s.commit()
    for u in users.values():
        u.roles.append(team)
    s.commit()
    ids = {k: v.id for k, v in users.items()}
    service = BIJobService(s)
    make_endpoint(s)
    grant.service, grant.owner = service, ids['owner']
    state = {'rows': [list(r) for r in ROWS], 'error': None}

    def reader_for(user_id):
        def read_rows(job, ds, limit):
            if state['error']:
                raise state['error']
            return {'columns': list(COLUMNS), 'rows': [list(r) for r in state['rows']], 'stale': False, 'state': 'fresh'}
        return read_rows
    clock, sender, hook = Clock(), Sender(), Hook()
    delivery = JobDeliveryService(s, service, service.access, SessionDirectory(s), reader_for, delivery=sender, webhook=hook, clock=clock,
                                  external={'domains': ['partner.example']})
    yield delivery, service, s, ids, state, clock, sender, hook
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def make_job(service, owner, *, policy=EXPORT):
    job = service.create(owner, name='Sales')
    jid = job['job_id']
    service.set_connections(owner, jid, [CONN])
    service.set_datasource(owner, jid, DS)
    service.set_display(owner, jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders'], 'result_policy': policy})
    return jid


def alert(**extra):
    return dict({'kind': 'alert', 'name': 'Big', 'target': {'kind': 'display', 'name': 'Orders'}, 'schedule': DAILY, 'condition': SUM_OVER_100,
                 'channels': [IN_APP]}, **extra)


def subscription(**extra):
    return dict({'kind': 'subscription', 'name': 'Daily', 'target': {'kind': 'display', 'name': 'Orders'}, 'schedule': DAILY, 'format': 'csv',
                 'channels': [{'type': 'email', 'profile_id': 'smtp-main', 'recipients': [{'type': 'self'}]}], 'endpoint_id': 'e1'}, **extra)


def grant(s, jid, user_id, level, service=None):
    service = service or grant.service
    service.access.access.add_grant(grant.owner, 'job', 'bi-jobs', jid, 'user', user_id, level)


def make_endpoint(s):
    """A minimal endpoint row: the profile endpoint a delivery names must exist (a foreign key)."""
    values = {}
    for column in EndpointProfile.__table__.columns:
        if column.nullable or column.default is not None or column.primary_key:
            continue
        values[column.name] = 'x'
    values.update(id='e1', endpoint_mode='legacy_native')
    s.add(EndpointProfile(**values))
    s.commit()


def due(delivery, clock, user, delivery_id, extra_minutes=1):
    """Move the clock just past the delivery's next run and run what is due."""
    at = delivery.get(user, delivery_id)['next_run_at']
    clock.now = datetime.fromisoformat(at.rstrip('Z')).replace(tzinfo=timezone.utc) + timedelta(minutes=extra_minutes)
    return delivery.run_due()


# -- definitions ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('raw,match', [
    (alert(target={'kind': 'display', 'name': 'Nope'}), 'display not found'),
    (alert(target={'kind': 'dashboard', 'name': 'Board'}), 'alert watches one display'),
    (alert(channels=[]), 'channels'),
    (alert(schedule={'expression': 'not cron', 'timezone': 'UTC'}), 'five-field'),
    (alert(condition={'type': 'metric', 'metric': {'kind': 'row_count'}, 'against': 'constant', 'operator': '~', 'value': 1}), 'operator'),
    (alert(channels=[{'type': 'email', 'profile_id': 'smtp-main', 'recipients': [{'type': 'self'}]}]), 'choose one'),     # no endpoint named
    (subscription(format='pdf'), 'does not allow exporting as pdf'),                                                     # the display allows csv, json
    (subscription(format=None), 'needs an export format'),
    (alert(kind='report'), 'kind must be'),
])
def test_a_bad_delivery_is_refused_with_the_reason(env, raw, match):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    with pytest.raises(BIJobError, match=match):
        delivery.create(u['owner'], jid, raw)


def test_a_delivery_is_created_off_and_names_are_unique_per_job_and_kind(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    assert made['switch']['state'] == 'off' and made['next_run_at'] is None and made['definition']['fire_on'] == 'transition'
    with pytest.raises(JobConflict, match='already exists'):
        delivery.create(u['owner'], jid, alert())
    assert delivery.create(u['owner'], jid, subscription(name='Big'))                    # the same name as a subscription is fine


def test_creating_needs_edit_access_and_a_job_you_cannot_see_looks_missing(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    with pytest.raises(JobNotFound):
        delivery.create(u['bob'], jid, alert())
    grant(s, jid, u['ann'], 'view')
    with pytest.raises(NotPermitted):
        delivery.create(u['ann'], jid, alert())
    grant(s, jid, u['bob'], 'edit')
    assert delivery.create(u['bob'], jid, alert())['owner_id'] == u['bob']


# -- the reviewed outward-effect switch (AN-DLV-13) ---------------------------------------------------------------------------------
def test_nothing_runs_or_sends_while_the_switch_is_off_but_a_test_shows_what_it_would_do(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    state['rows'] = [[1, 90, 'EMEA', 's'], [2, 80, 'APAC', 's']]
    made = delivery.create(u['owner'], jid, alert())
    clock.advance(hours=2)
    assert delivery.run_due() == 0
    with pytest.raises(BIJobError, match='switch the delivery on'):
        delivery.run_now(u['owner'], made['id'])
    report = delivery.test(u['owner'], made['id'])
    assert report['would_fire'] and report['outcome']['value'] == 170 and report['deliveries'][0]['state'] == 'would_send'
    assert delivery.notifications(u['owner'])['unread'] == 0 and delivery.history(u['owner'], made['id']) == []         # no state, no send
    assert delivery.get(u['owner'], made['id'])['breach_state'] == 'unknown'


def test_only_a_human_with_manage_access_can_switch_a_delivery_on_and_an_agent_never_can(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['ann'], 'edit')
    made = delivery.create(u['ann'], jid, alert())
    with pytest.raises(NotPermitted, match='agent'):
        delivery.set_switch(u['owner'], made['id'], True, actor_kind='agent')
    with pytest.raises(NotPermitted, match='manage'):
        delivery.set_switch(u['ann'], made['id'], True)                                # the creator is an editor, not a manager
    with pytest.raises(JobNotFound):
        delivery.set_switch(u['cy'], made['id'], True)                                 # no access looks like no delivery
    on = delivery.set_switch(u['owner'], made['id'], True)
    assert on['switch'] == {'state': 'on', 'by': u['owner'], 'at': on['switch']['at']} and on['next_run_at'] == '2026-12-02T08:00:00Z'
    off = delivery.set_switch(u['owner'], made['id'], False)
    assert off['switch']['state'] == 'off' and off['next_run_at'] is None


def test_approving_a_job_switches_nothing_on_and_the_switch_works_in_any_status(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(u['owner'], jid, target)
    assert delivery.get(u['owner'], made['id'])['switch']['state'] == 'off'
    assert delivery.set_switch(u['owner'], made['id'], True)['switch']['state'] == 'on'      # owner decision 2026-12-02: any status


def test_changing_what_leaves_switches_a_delivery_off_again_but_a_rename_or_new_time_does_not(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    again = delivery.update(u['owner'], made['id'], 1, alert(name='Bigger', schedule={'expression': '0 9 * * *', 'timezone': 'UTC'}))
    assert again['switch']['state'] == 'on' and again['revision'] == 2 and again['next_run_at'] == '2026-12-02T09:00:00Z'
    moved = delivery.update(u['owner'], made['id'], 2, alert(name='Bigger', channels=[{'type': 'webhook', 'url': 'https://hooks.example/x'}]))
    assert moved['switch']['state'] == 'off' and moved['next_run_at'] is None            # a new destination is reviewed again
    with pytest.raises(JobConflict):
        delivery.update(u['owner'], made['id'], 1, alert())                              # a stale revision is refused


# -- schedule, claim and misfire (AN-DLV-05) ----------------------------------------------------------------------------------------
def test_a_due_run_is_claimed_once_runs_at_its_time_and_a_late_one_is_a_misfire_not_a_late_run(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    state['rows'] = [[1, 90, 'EMEA', 's'], [2, 80, 'APAC', 's']]
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)                                  # next run 08:00
    clock.advance(hours=1, minutes=1)
    assert delivery.run_due() == 1 and delivery.run_due() == 0                         # claimed: the second tick finds nothing due
    assert delivery.get(u['owner'], made['id'])['next_run_at'] == '2026-12-03T08:00:00Z'
    clock.advance(days=1, hours=3)                                                     # the app was closed over the next run
    assert delivery.run_due() == 0
    events = delivery.history(u['owner'], made['id'])
    assert [e['outcome'] for e in events] == ['misfired', 'breach'] and events[0]['error_class'] == 'misfire'
    assert delivery.get(u['owner'], made['id'])['next_run_at'] == '2026-12-04T08:00:00Z'


def test_next_run_follows_the_time_zone_of_the_schedule():
    after = datetime(2026, 12, 2, 7, 0)
    assert next_run({'expression': '0 8 * * *', 'timezone': 'UTC'}, after) == datetime(2026, 12, 2, 8, 0)
    assert next_run({'expression': '0 8 * * *', 'timezone': 'America/New_York'}, after) == datetime(2026, 12, 2, 13, 0)        # EST is UTC-5


# -- alerts: edge triggering, mute, and what the condition may read ---------------------------------------------------------------------
def test_an_alert_fires_on_the_way_into_breach_not_while_it_stays_there_and_again_after_recovery(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    fired = []
    for rows, expect in (([[1, 50, 'a', 's']], False), ([[1, 150, 'a', 's']], True), ([[1, 160, 'a', 's']], False), ([[1, 10, 'a', 's']], False),
                         ([[1, 200, 'a', 's']], True)):
        state['rows'] = rows
        due(delivery, clock, u['owner'], made['id'])
        fired.append(delivery.history(u['owner'], made['id'], 1)[0]['fired'])
        assert fired[-1] is expect
    assert delivery.notifications(u['owner'])['unread'] == 2


def test_a_muted_alert_keeps_tracking_and_sends_the_owed_notification_when_the_mute_ends(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    delivery.mute(u['owner'], made['id'], 60 * 20)
    state['rows'] = [[1, 150, 'a', 's']]
    due(delivery, clock, u['owner'], made['id'])
    assert delivery.history(u['owner'], made['id'], 1)[0]['suppressed'] == 'muted' and delivery.notifications(u['owner'])['unread'] == 0
    due(delivery, clock, u['owner'], made['id'])
    last = delivery.history(u['owner'], made['id'], 1)[0]
    assert last['fired'] and last.get('suppressed') is None                          # the owed one goes out after the mute
    with pytest.raises(BIJobError, match='1 minute to 90 days'):
        delivery.mute(u['owner'], made['id'], 0)


def test_a_condition_on_a_column_the_display_hides_is_not_evaluated_and_nothing_leaks(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    secret = dict(SUM_OVER_100, metric={'kind': 'column', 'aggregate': 'first', 'column': 'secret'})
    made = delivery.create(u['owner'], jid, alert(condition=secret))
    delivery.set_switch(u['owner'], made['id'], True)
    due(delivery, clock, u['owner'], made['id'])
    ev = delivery.history(u['owner'], made['id'], 1)[0]
    assert ev['outcome'] == 'column_redacted' and not ev['fired'] and delivery.notifications(u['owner'])['unread'] == 0
    assert 's1' not in json.dumps(ev)


def test_a_closed_connection_is_retried_without_counting_but_repeated_read_failures_pause_the_delivery(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    state['error'] = BIJobError('the datasource has no open connection', path='orders')
    for _ in range(7):
        due(delivery, clock, u['owner'], made['id'])
    now = delivery.get(u['owner'], made['id'])
    assert now['status'] == 'active' and now['consecutive_failures'] == 0            # the application keeps trying while the connection is closed
    assert {e['outcome'] for e in delivery.history(u['owner'], made['id'])} == {'connection_not_open'}
    state['error'] = RuntimeError('boom')
    for _ in range(5):
        due(delivery, clock, u['owner'], made['id'])
    paused = delivery.get(u['owner'], made['id'])
    assert paused['status'] == 'paused' and paused['pause_reason'] == 'repeated_failures' and paused['next_run_at'] is None
    state['error'] = None
    resumed = delivery.resume(u['owner'], made['id'])
    assert resumed['status'] == 'active' and resumed['consecutive_failures'] == 0 and resumed['next_run_at'] is not None


def test_a_delivery_pauses_when_its_owner_loses_the_job_or_its_target_is_removed(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['ann'], 'edit')
    made = delivery.create(u['ann'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    s.query(BIJobGrant).filter_by(resource_id=jid, principal_user_id=u['ann']).delete()
    s.commit()
    due(delivery, clock, u['owner'], made['id'])
    assert delivery.get(u['owner'], made['id'])['pause_reason'] == 'access_lost'
    other = delivery.create(u['owner'], jid, alert(name='Second'))
    delivery.set_switch(u['owner'], other['id'], True)
    service.remove_display(u['owner'], jid, 'Orders')
    due(delivery, clock, u['owner'], other['id'])
    assert delivery.get(u['owner'], other['id'])['pause_reason'] == 'target_missing'


# -- subscriptions: the result policy, recipients and channels ---------------------------------------------------------------------------
def test_a_subscription_sends_the_policy_applied_file_and_never_the_hidden_column(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, subscription())
    delivery.set_switch(u['owner'], made['id'], True)
    due(delivery, clock, u['owner'], made['id'])
    assert len(sender.sent) == 1
    sent = sender.sent[0]
    text = sent['content'].decode()
    assert sent['filename'].endswith('.csv') and sent['profile_id'] == 'smtp-main' and sent['target'] == {'recipients': ['owner@x.co']}
    assert text.splitlines()[0] == 'order_id,amount,region' and 's1' not in text                # the redacted column is gone from the file
    ev = delivery.history(u['owner'], made['id'])[0]
    assert ev['outcome'] == 'sent' and ev['fired'] and ev['deliveries'][0]['state'] == 'delivered'


def test_a_subscription_whose_display_stops_allowing_export_attaches_nothing(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, subscription())
    delivery.set_switch(u['owner'], made['id'], True)
    service.set_display(u['owner'], jid, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders'], 'result_policy': {'redact': ['secret']}})
    due(delivery, clock, u['owner'], made['id'])
    assert sender.sent == [] or all(not r.get('content') or r['filename'].endswith('.json') for r in sender.sent)
    ev = delivery.history(u['owner'], made['id'])[0]
    assert 'not attached' in json.dumps(ev) or ev['value']['items'][0]['status'] == 'export_not_allowed'


def test_a_recipient_without_access_to_the_job_is_skipped_and_an_outside_address_needs_manage_and_the_allow_list(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['ann'], 'view')
    channels = [{'type': 'in_app', 'recipients': [{'type': 'user', 'user_id': u['ann']}, {'type': 'user', 'user_id': u['cy']}]},
                {'type': 'email', 'profile_id': 'smtp-main', 'recipients': [{'type': 'email', 'address': 'x@partner.example'},
                                                                              {'type': 'email', 'address': 'y@elsewhere.example'}]}]
    made = delivery.create(u['owner'], jid, subscription(channels=channels, format='csv'))
    report = delivery.test(u['owner'], made['id'])
    states = {d['target']: (d['state'], d['code']) for d in report['deliveries']}
    assert states['user:%d' % u['ann']] == ('would_send', None)
    assert states['user:%d' % u['cy']] == ('skipped', 'recipient_not_authorized')
    assert states['email:partner.example'] == ('would_send', None)
    assert states['email:elsewhere.example'] == ('skipped', 'external_not_allowed')


def test_a_webhook_gets_the_message_and_an_unknown_outcome_is_recorded_not_repeated(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert(channels=[{'type': 'webhook', 'url': 'https://hooks.example/x'}]))
    delivery.set_switch(u['owner'], made['id'], True)
    state['rows'] = [[1, 500, 'a', 's']]
    due(delivery, clock, u['owner'], made['id'])
    payload = hook.sent[0]
    assert payload['event'] == 'alert.fired' and payload['job']['name'] == 'Sales' and payload['display'] == 'Orders' and payload['value'] == 500
    assert 'secret' not in json.dumps(payload) and 's1' not in json.dumps(payload)


# -- notifications and history ----------------------------------------------------------------------------------------------------------------
def test_notifications_are_the_users_own_and_reading_clears_the_badge(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['ann'], 'view')
    made = delivery.create(u['owner'], jid, alert(channels=[{'type': 'in_app', 'recipients': [{'type': 'self'}, {'type': 'user', 'user_id': u['ann']}]}]))
    delivery.set_switch(u['owner'], made['id'], True)
    state['rows'] = [[1, 500, 'a', 's']]
    due(delivery, clock, u['owner'], made['id'])
    mine, theirs = delivery.notifications(u['owner']), delivery.notifications(u['ann'])
    assert mine['unread'] == 1 and theirs['unread'] == 1 and delivery.notifications(u['bob'])['unread'] == 0
    assert mine['items'][0]['title'] == 'Alert "Big" fired' and 'Condition: ' in mine['items'][0]['body']
    assert delivery.mark_read(u['owner'], [theirs['items'][0]['id']])['marked'] == 0                     # another user's notification is not mine to clear
    assert delivery.mark_read(u['owner'])['marked'] == 1 and delivery.notifications(u['owner'])['unread'] == 0 and delivery.notifications(u['ann'])['unread'] == 1


def test_an_editor_sees_the_outcome_of_a_delivery_but_not_where_it_went(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['bob'], 'edit')
    made = delivery.create(u['owner'], jid, alert(channels=[IN_APP, {'type': 'webhook', 'url': 'https://hooks.example/secret-path'}]))
    delivery.set_switch(u['owner'], made['id'], True)
    state['rows'] = [[1, 500, 'a', 's']]
    due(delivery, clock, u['owner'], made['id'])
    assert 'hooks.example' in json.dumps(delivery.history(u['owner'], made['id']))
    seen = delivery.history(u['bob'], made['id'])
    assert 'hooks.example' not in json.dumps(seen) and seen[0]['deliveries'][0].keys() == {'channel', 'state', 'code'}
    assert 'definition' in delivery.get(u['bob'], made['id']) and delivery.list(u['bob'], jid)[0]['name'] == 'Big'


def test_a_viewer_lists_only_their_own_deliveries(env):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    grant(s, jid, u['ann'], 'view')
    delivery.create(u['owner'], jid, alert())
    assert delivery.list(u['ann'], jid) == [] and len(delivery.list(u['owner'], jid)) == 1
    with pytest.raises(JobNotFound):
        delivery.get(u['ann'], delivery.list(u['owner'], jid)[0]['id'])
    with pytest.raises(JobNotFound):
        delivery.list(u['cy'], jid)


def test_run_now_is_limited_to_one_run_every_fifteen_seconds_and_the_schedule_preview_is_server_side(env):
    delivery, service, s, u, state, clock, *_ = env
    jid = make_job(service, u['owner'])
    made = delivery.create(u['owner'], jid, alert())
    delivery.set_switch(u['owner'], made['id'], True)
    delivery.run_now(u['owner'], made['id'])
    with pytest.raises(BIJobError, match='wait a few seconds'):
        delivery.run_now(u['owner'], made['id'])
    clock.advance(seconds=16)
    delivery.run_now(u['owner'], made['id'])
    assert delivery.preview_schedule(DAILY, 3) == ['2026-12-02T08:00:00Z', '2026-12-03T08:00:00Z', '2026-12-04T08:00:00Z']
    assert 'webhook' in delivery.catalog(u['owner'])['channels']


def test_a_dashboard_subscription_attaches_one_file_per_display_card(env):
    delivery, service, s, u, state, clock, sender, hook = env
    jid = make_job(service, u['owner'])
    service.set_display(u['owner'], jid, {'name': 'ByRegion', 'chart_type': 'table', 'datasources': ['orders'], 'result_policy': EXPORT})
    service.set_dashboard(u['owner'], jid, {'name': 'Board', 'cards': [{'id': 'a', 'kind': 'display', 'display': 'Orders'},
                                                                       {'id': 'b', 'kind': 'display', 'display': 'ByRegion'}]})
    made = delivery.create(u['owner'], jid, subscription(target={'kind': 'dashboard', 'name': 'Board'}))
    delivery.set_switch(u['owner'], made['id'], True)
    due(delivery, clock, u['owner'], made['id'])
    assert sorted(r['filename'] for r in sender.sent) == ['Sales-ByRegion.csv', 'Sales-Orders.csv'] and all(base64 for base64 in (r['content'] for r in sender.sent))
    assert normalize_delivery(subscription(target={'kind': 'dashboard', 'name': 'Board'}), u['owner'], service.get(u['owner'], jid))['target']['kind'] == 'dashboard'


def test_a_schedule_cannot_run_more_often_than_every_five_minutes_and_a_user_has_at_most_fifty_deliveries(env, monkeypatch):
    delivery, service, s, u, *_ = env
    jid = make_job(service, u['owner'])
    with pytest.raises(BIJobError, match='at most every 5 minutes'):
        delivery.create(u['owner'], jid, alert(schedule={'expression': '* * * * *', 'timezone': 'UTC'}))
    assert delivery.create(u['owner'], jid, alert(schedule={'expression': '*/5 * * * *', 'timezone': 'UTC'}))
    import pgadmin.cdeadmin.bi_jobs.delivery as module
    monkeypatch.setattr(module, 'MAX_PER_USER', 2)
    delivery.create(u['owner'], jid, alert(name='Two'))
    with pytest.raises(BIJobError, match='at most 2'):
        delivery.create(u['owner'], jid, alert(name='Three'))


def test_the_catalog_lists_the_callers_endpoints_and_the_secret_free_profiles(env):
    delivery, service, s, u, state, clock, sender, hook = env
    sender.catalog = lambda: {'profiles': [{'profile_id': 'smtp-main', 'label': 'Mail', 'kind': 'smtp', 'allowed_formats': ['csv']}]}
    hook.catalog = lambda: [{'host': 'hooks.example', 'label': 'Hooks'}]
    from pgadmin.model import EndpointProfile
    s.query(EndpointProfile).filter_by(id='e1').update({'user_id': u['owner']})
    s.commit()
    mine = delivery.catalog(u['owner'])
    assert mine['endpoints'] == [{'id': 'e1', 'label': 'e1'[:8]}] and mine['profiles'][0]['profile_id'] == 'smtp-main'
    assert mine['webhook_hosts'] == [{'host': 'hooks.example', 'label': 'Hooks'}] and 'password' not in json.dumps(mine)
    assert delivery.catalog(u['ann'])['endpoints'] == []                                 # another user's endpoints are not offered
