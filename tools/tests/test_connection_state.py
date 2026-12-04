"""The connection state service (foundation F2; DM-CONN-06/07, DM-D16; item 16)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.connection_state import (  # noqa: E402
    ATTENTION_KIND, ConnectionStateError, ConnectionStateService, EVENTS,
    STATES, journal_listener, state_after_verification,
)


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 3, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def tick(self, minutes=1):
        self.now += timedelta(minutes=minutes)


@pytest.fixture()
def svc():
    clock = Clock()
    service = ConnectionStateService(clock=clock)
    service.clock = clock
    return service


def estate(svc):
    svc.define('orders', 'postgresql', 'Orders', user_id=1, environment_tag='Production', verification_state='verified')
    svc.define('billing', 'mysql', 'Billing', user_id=1, environment_tag='Staging', verification_state='verified')
    svc.define('books', 'sqlite', 'Frappe Books', user_id=1, verification_state='verified')
    svc.define('inventory', 'mysql', 'Inventory', user_id=1, verification_state='unverified')


# ---- states ---------------------------------------------------------------------------

def test_a_new_connection_starts_from_its_verification(svc):
    assert state_after_verification('verified') == 'not_connected'
    for other in ('unverified', 'stale', None, 'whatever'):
        assert state_after_verification(other) == 'needs_verification'
    estate(svc)
    assert svc.state('orders')['state'] == 'not_connected'
    assert svc.state('inventory')['state'] == 'needs_verification'


def test_the_life_of_a_connection(svc):
    estate(svc)
    seen = []
    for event, want in (('opened', 'connected'), ('dropped', 'dropped'),
                        ('recovered', 'connected'), ('closed', 'not_connected')):
        svc.clock.tick()
        change = svc.report('orders', event)
        seen.append((change.event, change.previous, change.current))
        assert svc.state('orders')['state'] == want
    assert seen == [('opened', 'not_connected', 'connected'),
                    ('dropped', 'connected', 'dropped'),
                    ('recovered', 'dropped', 'connected'),
                    ('closed', 'connected', 'not_connected')]


def test_a_failed_attempt_and_lost_verification(svc):
    estate(svc)
    assert svc.report('billing', 'failed', error='connection refused').current == 'failed'
    assert svc.state('billing')['last_error'] == 'connection refused'
    assert svc.report('billing', 'verified').current == 'not_connected'
    assert svc.state('billing')['last_error'] is None
    assert svc.report('books', 'verification_lost').current == 'needs_verification'
    # already needing verification: no change, but the reason is kept
    assert svc.report('books', 'verification_failed', error='saved password missing') is None
    assert svc.state('books')['last_error'] == 'saved password missing'


def test_events_that_change_nothing_return_nothing(svc):
    estate(svc)
    assert svc.report('orders', 'closed') is None            # not connected
    assert svc.report('orders', 'recovered') is None         # not dropped
    assert svc.report('orders', 'reconnecting') is None
    svc.report('orders', 'opened')
    assert svc.report('orders', 'opened') is None            # already
    assert svc.report('orders', 'verified') is None          # verifying a live one ends nothing
    assert svc.state('orders')['state'] == 'connected'
    assert svc.events_after(0)[-1].event == 'opened'


def test_unknown_events_and_connections_are_refused(svc):
    estate(svc)
    with pytest.raises(ConnectionStateError, match='one of'):
        svc.report('orders', 'exploded')
    with pytest.raises(ConnectionStateError, match='not defined'):
        svc.report('nope', 'opened')
    with pytest.raises(ConnectionStateError):
        svc.define('', 'mysql', 'x')
    with pytest.raises(ConnectionStateError):
        svc.define('x', '', 'x')
    assert set(EVENTS) >= {'opened', 'dropped', 'recovered'} and 'connected' in STATES


# ---- reconnecting -------------------------------------------------------------------------

def test_a_drop_says_whether_robin_is_trying_again(svc):
    estate(svc)
    svc.report('orders', 'opened')
    first = svc.report('orders', 'dropped', error='server closed the connection')
    assert first.reconnecting is True and svc.state('orders')['reconnecting'] is True
    giving_up = svc.report('orders', 'gave_up', error='retries exhausted')
    assert giving_up.reconnecting is False and giving_up.current == 'dropped'
    assert svc.state('orders')['last_error'] == 'retries exhausted'
    again = svc.report('orders', 'reconnecting')
    assert again.current == 'dropped' and again.reconnecting is True


# ---- the summary -------------------------------------------------------------------------

def test_the_summary_counts_by_state_and_by_engine(svc):
    estate(svc)
    svc.report('orders', 'opened')
    svc.report('billing', 'opened')
    svc.report('billing', 'dropped', error='lost')
    summary = svc.summary()
    assert summary['defined'] == 4 and summary['connected'] == 1
    assert summary['dropped'] == 1 and summary['needs_verification'] == 1
    assert summary['not_connected'] == 1 and summary['failed'] == 0
    assert summary['needs_attention'] == 2
    assert summary['engines_in_use'] == 3
    assert summary['by_engine']['mysql']['dropped'] == 1
    assert summary['by_engine']['mysql']['needs_verification'] == 1
    assert summary['by_engine']['postgresql']['connected'] == 1
    assert summary['as_of'].endswith('Z')
    assert sum(summary[s] for s in STATES) == summary['defined']


def test_a_user_sees_their_own_and_unowned_connections(svc):
    svc.define('a', 'mysql', 'A', user_id=1, verification_state='verified')
    svc.define('b', 'mysql', 'B', user_id=2, verification_state='verified')
    svc.define('c', 'mysql', 'C', user_id=None, verification_state='verified')
    assert {c['connection_id'] for c in svc.snapshot(1)} == {'a', 'c'}
    assert svc.summary(2)['defined'] == 2
    assert svc.summary()['defined'] == 3


# ---- attention (DM-D16) --------------------------------------------------------------------

def test_a_drop_raises_one_item_and_recovery_clears_it(svc):
    estate(svc)
    svc.report('billing', 'opened')
    svc.clock.tick(5)
    drop = svc.report('billing', 'dropped', error='server closed the connection')
    assert drop.attention['action'] == 'raise'
    item = drop.attention['item']
    assert item['id'] == 'connection:billing' and item['kind'] == ATTENTION_KIND
    assert item['severity'] == 'warning' and item['name'] == 'Billing'
    assert item['engine'] == 'mysql' and item['environment_tag'] == 'Staging'
    assert item['last_error'] == 'server closed the connection'
    assert item['since'] == '2026-12-03T09:05:00.000000Z' and item['as_of']
    assert item['message'] == 'Billing dropped its connection'
    assert svc.attention_items()[0]['id'] == 'connection:billing'
    svc.clock.tick(2)
    update = svc.report('billing', 'gave_up', error='retries exhausted')
    assert update.attention['action'] == 'update'
    assert update.attention['item']['since'] == '2026-12-03T09:05:00.000000Z'   # still the drop time
    back = svc.report('billing', 'recovered')
    assert back.attention['action'] == 'clear'
    assert svc.attention_items() == []
    assert svc.state('billing')['last_error'] is None


def test_a_production_connection_is_critical_and_the_tag_can_change_it(svc):
    estate(svc)
    svc.report('orders', 'opened')
    drop = svc.report('orders', 'dropped', error='lost')
    assert drop.attention['item']['severity'] == 'critical'
    svc.set_environment_tag('orders', 'Staging')
    changed = svc.events_after(0)[-1]
    assert changed.event == 'environment_tag_changed' and changed.attention['action'] == 'update'
    assert changed.attention['item']['severity'] == 'warning'
    assert svc.attention_items()[0]['severity'] == 'warning'
    # a tag on a healthy connection changes nothing to announce
    before = len(svc.events_after(0))
    svc.set_environment_tag('books', 'Personal')
    assert len(svc.events_after(0)) == before and svc.state('books')['environment_tag'] == 'Personal'


def test_a_failed_attempt_is_an_item_and_a_new_verification_clears_it(svc):
    estate(svc)
    failed = svc.report('inventory', 'failed', error='saved password missing')
    assert failed.attention['action'] == 'raise'
    assert failed.attention['item']['message'] == 'Inventory could not connect'
    cleared = svc.report('inventory', 'verified')
    assert cleared.attention['action'] == 'clear' and svc.attention_items() == []


def test_removing_a_connection_clears_its_item(svc):
    estate(svc)
    svc.report('orders', 'opened')
    svc.report('orders', 'dropped')
    gone = svc.remove('orders')
    assert gone.attention['action'] == 'clear'
    assert svc.attention_items() == [] and svc.summary()['defined'] == 3
    assert svc.remove('orders') is None


def test_errors_are_short_and_on_one_line(svc):
    estate(svc)
    svc.report('orders', 'opened')
    svc.report('orders', 'dropped', error='line one\n   line two ' + 'x' * 800)
    error = svc.state('orders')['last_error']
    assert '\n' not in error and len(error) == 500 and error.startswith('line one line two')


# ---- events and listeners --------------------------------------------------------------------

def test_a_late_listener_asks_for_what_it_missed(svc):
    estate(svc)
    first = svc.report('orders', 'opened')
    svc.report('orders', 'dropped')
    svc.report('orders', 'recovered')
    assert [e.seq for e in svc.events_after(0)] == [1, 2, 3]
    assert [e.event for e in svc.events_after(first.seq)] == ['dropped', 'recovered']
    assert svc.events_after(3) == []


def test_listeners_hear_each_change_once_and_one_that_fails_stops_nobody(svc):
    estate(svc)
    heard, also = [], []
    stop = svc.subscribe(heard.append)
    svc.subscribe(lambda change: 1 / 0)
    svc.subscribe(also.append)
    svc.report('orders', 'opened')
    svc.report('orders', 'dropped')
    assert [e.event for e in heard] == ['opened', 'dropped'] == [e.event for e in also]
    stop()
    svc.report('orders', 'recovered')
    assert [e.event for e in heard] == ['opened', 'dropped']


def test_the_event_buffer_is_bounded(svc):
    estate(svc)
    for _ in range(600):
        svc.report('orders', 'opened')
        svc.report('orders', 'closed')
    events = svc.events_after(0)
    assert len(events) == 1000 and events[-1].seq == 1200


# ---- keeping the defined set in step -------------------------------------------------------------

def test_sync_adds_updates_and_removes_and_keeps_live_state(svc):
    estate(svc)
    svc.report('orders', 'opened')
    svc.report('billing', 'opened')
    svc.report('billing', 'dropped')
    svc.sync([
        {'connection_id': 'orders', 'engine': 'postgresql', 'name': 'Orders (renamed)', 'user_id': 1,
         'environment_tag': 'Production', 'verification_state': 'verified'},
        {'connection_id': 'new', 'engine': 'duckdb', 'name': 'Sales mart', 'user_id': 1,
         'verification_state': 'verified'},
    ])
    assert {c['connection_id'] for c in svc.snapshot()} == {'orders', 'new'}
    assert svc.state('orders')['state'] == 'connected' and svc.state('orders')['name'] == 'Orders (renamed)'
    assert svc.state('new')['state'] == 'not_connected'
    assert svc.attention_items() == []                 # billing was removed, its item cleared


# ---- the journal ------------------------------------------------------------------------------

def test_connection_changes_reach_the_users_journal(svc, tmp_path):
    from pgadmin.cdeadmin.design_store import ActivityJournal
    journal = ActivityJournal(db_path=tmp_path / 'activity_journal.fdb')
    svc.subscribe(journal_listener(journal))
    estate(svc)
    svc.define('shared', 'mysql', 'Shared', user_id=None, verification_state='verified')
    svc.report('billing', 'opened')
    svc.report('billing', 'dropped', error='server closed the connection')
    svc.report('billing', 'recovered')
    svc.report('shared', 'opened')                         # no user: not journaled
    svc.report('billing', 'verification_lost')              # not a session event
    entries = journal.entries(1, newest_first=False)
    assert [(e['kind'], e['outcome']) for e in entries] == [
        ('connection.opened', 'info'), ('connection.dropped', 'failed'), ('connection.recovered', 'info')]
    assert entries[1]['summary'] == 'server closed the connection'
    assert entries[1]['subject_id'] == 'billing' and entries[1]['engine'] == 'mysql'


# ---- the first producer: verification ----------------------------------------------------------------

def test_verification_reports_through_the_runtime_helpers(monkeypatch):
    from types import SimpleNamespace
    from pgadmin.cdeadmin.connection_state import runtime
    runtime.reset_for_tests()
    server = SimpleNamespace(name='Orders', endpoint_profile=SimpleNamespace(
        extension_profile=SimpleNamespace(
            schema_reference='cdeadmin.endpoint.extensions.v1',
            profile_data='{"environment_tag":"Production"}')))
    endpoint = SimpleNamespace(id='ep-1', profile_id='postgresql-native', provider_id='org.cdeadmin.postgresql',
                               user_id=7, legacy_server=server, legacy_shared_server=None)
    monkeypatch.setattr('pgadmin.cdeadmin.endpoints.profiles.registration_profile',
                        lambda profile_id: {'engine_id': 'postgresql'})
    runtime.report_verification(endpoint, 'verified')
    row = runtime.service().state('ep-1')
    assert (row['engine'], row['name'], row['user_id'], row['environment_tag'], row['state']) == (
        'postgresql', 'Orders', 7, 'Production', 'not_connected')
    runtime.report_verification(endpoint, 'stale')
    assert runtime.service().state('ep-1')['state'] == 'needs_verification'
    runtime.report_verification(endpoint, 'verified')
    assert runtime.service().state('ep-1')['state'] == 'not_connected'
    runtime.report_verification(SimpleNamespace(), 'verified')       # never raises
    runtime.reset_for_tests()


def test_the_endpoint_service_reports_every_verification_change():
    source = (WEB / 'pgadmin' / 'cdeadmin' / 'endpoints' / 'service.py').read_text()
    body = source.split('def _record_verification(')[1].split('\n    @')[0].split('\n    def ')[0]
    assert 'report_verification(endpoint, state)' in body
    assert body.index('db.session.commit()') < body.index('report_verification')


def test_the_summary_does_not_claim_zero_connected_before_any_session_is_reported(svc):
    estate(svc)
    assert svc.summary()['sessions_reported'] is False
    svc.report('orders', 'verified')                    # verification is not a session event
    svc.report('books', 'verification_lost')
    assert svc.summary()['sessions_reported'] is False
    svc.report('orders', 'closed')                      # the session layer spoke, even if nothing changed
    assert svc.summary()['sessions_reported'] is True
