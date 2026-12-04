"""The user dashboard's layout and attention feed (docs/USER_DASHBOARD.md sections 5, 6 and 10)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.user_dashboard import attention, layout  # noqa: E402
from pgadmin.cdeadmin.user_dashboard.summary import WAITING, build_summary  # noqa: E402


class Store:
    """The two methods of the shell's key-value store."""
    def __init__(self):
        self.data = {}

    def _get_json(self, scope, key, default):
        return self.data.get((scope, key), default)

    def _put_json(self, scope, key, value):
        self.data[(scope, key)] = value


def real_store(tmp_path):
    from pgadmin.cdeadmin.workspace.shell_authority import ShellAuthorityStore
    return ShellAuthorityStore(str(tmp_path / 'shell.db'))


# -- layout ---------------------------------------------------------------------------------------
def test_the_default_layout_is_the_standard_dashboard_in_the_specified_order():
    default = layout.default_layout()
    assert default['order'] == ['session', 'connections', 'attention', 'running_now', 'database_health', 'machines',
                                'my_work', 'on_call', 'incidents', 'change_in_flight', 'quick_starts', 'organisation']
    assert default['hidden'] == [] and default['locked'] == {}
    # Section 5: what each tile shows while locked by default.
    assert {tile: view for tile, view in layout.STANDARD_TILES if view == 'hidden'} == {
        tile: 'hidden' for tile in ('session', 'my_work', 'on_call', 'incidents', 'change_in_flight', 'quick_starts')}


def test_a_layout_is_stored_per_user_survives_a_new_store_object_and_resets(tmp_path):
    first = real_store(tmp_path)
    saved = layout.put_layout(first, 7, {'order': ['my_work', 'connections'], 'hidden': ['machines'],
                                         'locked': {'connections': 'full'}})
    assert saved['order'][:2] == ['my_work', 'connections'] and set(saved['order']) == set(layout.TILE_IDS)
    again = real_store(tmp_path)                                    # a restart
    assert layout.get_layout(again, 7) == saved
    assert layout.get_layout(again, 8) == layout.default_layout()   # another user is untouched
    assert layout.reset_layout(again, 7) == layout.default_layout()
    assert layout.get_layout(real_store(tmp_path), 7) == layout.default_layout()


@pytest.mark.parametrize('bad, message', [
    ('x', 'object'), ({'order': 'a'}, 'list of tile ids'), ({'order': ['nope']}, 'does not exist'),
    ({'order': ['session', 'session']}, 'twice'), ({'hidden': [3]}, 'list of tile ids'),
    ({'locked': {'session': 'big'}}, 'full, status or hidden'), ({'locked': {'nope': 'full'}}, 'does not exist'),
    ({'alerts': {'quiet_hours': {'enabled': True, 'start': '25:00', 'end': '07:00'}}}, 'HH:MM'),
    ({'alerts': {'quiet_hours': {'enabled': 'yes', 'start': '22:00', 'end': '07:00'}}}, 'on or off'),
    ({'alerts': {'muted_sources': ['Bad Name']}}, 'source names'),
])
def test_a_layout_that_names_nothing_real_is_refused_and_stores_nothing(bad, message):
    store = Store()
    with pytest.raises(layout.LayoutError, match=message):
        layout.put_layout(store, 1, bad)
    assert store.data == {}


def test_a_stored_layout_that_no_longer_validates_falls_back_to_the_default():
    store = Store()
    store._put_json(layout.SCOPE, '1', {'order': ['a_tile_that_was_removed']})
    assert layout.get_layout(store, 1) == layout.default_layout()


def test_there_is_no_way_to_resize_a_tile():
    assert 'size' not in layout.default_layout() and layout.validate_layout({'size': {'session': 3}}) == layout.default_layout()


# -- attention feed ---------------------------------------------------------------------------------
def feed_at(store=None):
    clock = {'now': datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)}
    feed = attention.AttentionFeed(store or Store(), clock=lambda: clock['now'])
    return feed, clock


def test_an_item_is_not_removed_by_being_seen_and_acknowledging_is_a_separate_recorded_act():
    feed, clock = feed_at()
    item = feed.post(1, key='connection:a', source='connections', severity='warning', message='Orders dropped')
    assert feed.summary(1) == {'open': 1, 'unread': 1, 'worst': 'warning'}
    feed.mark_seen(1)
    assert feed.summary(1) == {'open': 1, 'unread': 0, 'worst': 'warning'}      # still open and still counted
    assert [i['id'] for i in feed.items(1)] == [item['id']]
    clock['now'] += timedelta(minutes=5)
    done = feed.acknowledge(1, item['id'], 'dalton')
    assert done['acknowledged'] and done['acknowledged_by'] == 'dalton' and done['acknowledged_at'].startswith('2026-12-04T12:05')
    assert feed.summary(1) == {'open': 0, 'unread': 0, 'worst': None}
    assert len(feed.items(1)) == 1                                              # the record stays


def test_the_worst_unacknowledged_severity_and_the_unread_count_are_what_the_tray_carries():
    feed, _ = feed_at()
    feed.post(1, key='a', source='connections', severity='info', message='one')
    feed.post(1, key='b', source='connections', severity='critical', message='two')
    feed.post(1, key='c', source='connections', severity='warning', message='three')
    assert feed.summary(1) == {'open': 3, 'unread': 3, 'worst': 'critical'}
    feed.acknowledge(1, next(i['id'] for i in feed.items(1) if i['key'] == 'b'), 'me')
    assert feed.summary(1)['worst'] == 'warning'


def test_raising_the_same_condition_again_updates_the_open_item_and_a_clear_keeps_the_record():
    feed, clock = feed_at()
    first = feed.post(1, key='connection:a', source='connections', severity='warning', message='Orders dropped')
    clock['now'] += timedelta(minutes=1)
    second = feed.post(1, key='connection:a', source='connections', severity='critical', message='Orders failed')
    assert second['id'] == first['id'] and second['severity'] == 'critical' and len(feed.items(1)) == 1
    cleared = feed.clear(1, 'connection:a', 'Orders is connected again')
    assert cleared['cleared_at'] and cleared['clear_message'] == 'Orders is connected again'
    assert feed.summary(1)['open'] == 0 and len(feed.items(1)) == 1              # shown as cleared, not deleted
    assert feed.clear(1, 'connection:a') is None                                  # nothing open to clear
    again = feed.post(1, key='connection:a', source='connections', severity='warning', message='Orders dropped')
    assert again['id'] != first['id'] and len(feed.items(1)) == 2                 # a new episode is a new item


def test_each_users_feed_is_their_own_and_it_survives_a_restart(tmp_path):
    feed = attention.AttentionFeed(real_store(tmp_path))
    feed.post(1, key='a', source='connections', severity='info', message='mine')
    again = attention.AttentionFeed(real_store(tmp_path))
    assert [i['message'] for i in again.items(1)] == ['mine'] and again.items(2) == []
    with pytest.raises(attention.AttentionError, match='not in your feed'):
        again.acknowledge(2, again.items(1)[0]['id'], 'someone else')


@pytest.mark.parametrize('arguments, message', [
    ({'key': 'Bad Key', 'source': 'connections', 'severity': 'info', 'message': 'x'}, 'item key'),
    ({'key': 'a', 'source': 'Bad', 'severity': 'info', 'message': 'x'}, 'source'),
    ({'key': 'a', 'source': 'connections', 'severity': 'urgent', 'message': 'x'}, 'Severity'),
    ({'key': 'a', 'source': 'connections', 'severity': 'info', 'message': ''}, 'required'),
    ({'key': 'a', 'source': 'connections', 'severity': 'info', 'message': 'two\nlines'}, 'one line'),
    ({'key': 'a', 'source': 'connections', 'severity': 'info', 'message': 'x' * 201}, 'at most'),
])
def test_an_item_that_is_not_one_plain_line_is_refused(arguments, message):
    feed, _ = feed_at()
    with pytest.raises(attention.AttentionError, match=message):
        feed.post(1, **arguments)
    assert feed.items(1) == []


def test_the_feed_is_bounded_and_drops_cleared_items_before_open_ones():
    feed, clock = feed_at()
    for index in range(attention.MAX_ITEMS):
        feed.post(1, key='k%d' % index, source='connections', severity='info', message='m')
        clock['now'] += timedelta(seconds=1)
    feed.clear(1, 'k5')
    feed.post(1, key='new', source='connections', severity='warning', message='new')
    items = feed.items(1, attention.MAX_ITEMS)
    assert len(items) == attention.MAX_ITEMS and 'k5' not in {i['key'] for i in items} and 'new' in {i['key'] for i in items}


# -- the connection producer ---------------------------------------------------------------------------
def test_a_dropped_connection_raises_an_item_and_its_recovery_clears_it_through_the_real_service():
    from pgadmin.cdeadmin.connection_state.service import ConnectionStateService
    service = ConnectionStateService()
    feed, _ = feed_at()
    service.subscribe(attention.attention_listener(feed))
    service.define('c1', 'postgresql', 'Orders (PostgreSQL)', user_id=7, verification_state='verified')
    service.report('c1', 'opened')
    service.report('c1', 'dropped', error='server closed the connection')
    items = feed.items(7)
    assert len(items) == 1 and items[0]['source'] == 'connections' and items[0]['message'] == 'Orders (PostgreSQL) dropped its connection'
    assert items[0]['subject'] == {'kind': 'connection', 'id': 'c1', 'engine': 'postgresql'} and not items[0]['cleared_at']
    service.report('c1', 'recovered')
    cleared = feed.items(7)[0]
    assert cleared['cleared_at'] and cleared['clear_message'] == 'Orders (PostgreSQL) is connected again'
    assert feed.summary(7)['open'] == 0


# -- the summary ---------------------------------------------------------------------------------------
def test_the_summary_carries_every_standard_tile_and_the_unbuilt_ones_say_what_they_wait_on_never_zero():
    feed, _ = feed_at()
    feed.post(7, key='a', source='connections', severity='warning', message='x')
    state = SimpleNamespace(summary=lambda user_id=None: {'defined': 0}, attention_items=lambda user_id=None: [])
    summary = build_summary(user={'name': 'd'}, user_id=7, connection_state=state, attention_feed=feed)
    assert list(summary['tiles']) == list(layout.TILE_IDS)
    for tile_id, reason in WAITING.items():
        tile = summary['tiles'][tile_id]
        assert tile['status'] == 'unavailable' and tile['reason'] == reason and tile['data'] == {}
    assert summary['tiles']['attention']['data']['summary']['worst'] == 'warning'
    organisation = summary['tiles']['organisation']
    assert organisation['status'] == 'ok' and organisation['data']['registered'] is False   # decision 5: not an error


def test_the_attention_tile_says_it_cannot_be_read_rather_than_showing_an_empty_feed():
    boom = SimpleNamespace(items=lambda *a, **k: (_ for _ in ()).throw(RuntimeError('down')), summary=lambda *a: {})
    state = SimpleNamespace(summary=lambda user_id=None: {'defined': 0}, attention_items=lambda user_id=None: [])
    tile = build_summary(user={}, user_id=7, connection_state=state, attention_feed=boom)['tiles']['attention']
    assert tile['status'] == 'unavailable' and tile['data'] == {}
