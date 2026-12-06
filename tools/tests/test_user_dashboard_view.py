"""What the user dashboard shows in each mode, decided in the host (EC-3): tile contract, locked views, staleness, tray and
notifications. These are the rules the page used to compute in JavaScript."""
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.user_dashboard import alerts, layout, tiles  # noqa: E402
from pgadmin.cdeadmin.user_dashboard.view import LastGood, build_view  # noqa: E402

AS_OF = '2026-12-04T12:00:00.000000Z'
NOON = datetime(2026, 12, 4, 12, 0)


def connections(**over):
    data = {'defined': 12, 'sessions_reported': True, 'connected': 9, 'dropped': 1, 'failed': 0, 'not_connected': 1,
            'needs_verification': 1, 'engines_in_use': 6, 'needs_attention': 2, 'by_engine': {'mysql': {'dropped': 1}},
            'items': [{'id': 'connection:billing', 'severity': 'warning', 'message': 'Billing dropped its connection',
                       'engine': 'mysql', 'last_error': 'server closed the connection'}]}
    data.update(over)
    return {'status': 'ok', 'as_of': AS_OF, 'reason': None, 'data': data}


def item(**over):
    base = {'id': 'i1', 'key': 'connection:a', 'source': 'connections', 'severity': 'warning',
            'message': 'Orders dropped its connection', 'at': AS_OF, 'seen': False, 'acknowledged': False, 'cleared_at': None}
    base.update(over)
    return base


def attention(items=None, **over):
    items = [item()] if items is None else items
    opened = [i for i in items if not i.get('cleared_at') and not i.get('acknowledged')]
    worst = max((i['severity'] for i in opened), key=lambda s: ['info', 'warning', 'critical'].index(s), default=None)
    return {'status': 'ok', 'as_of': AS_OF, 'reason': None,
            'data': {'items': items, 'summary': {'open': len(opened), 'unread': sum(1 for i in opened if not i['seen']),
                                                 'worst': worst}}, **over}


def unavailable(reason='not built'):
    return {'status': 'unavailable', 'as_of': AS_OF, 'data': {}, 'reason': reason}


def summary(**over):
    payloads = {tile: unavailable('waits') for tile in tiles.TILE_IDS}
    payloads.update(
        session={'status': 'ok', 'as_of': AS_OF, 'reason': None, 'data': {'name': 'D. Calford', 'session_seconds': 60}},
        connections=connections(), attention=attention(),
        my_work={'status': 'ok', 'as_of': AS_OF, 'reason': None, 'data': {'recent': []}},
        quick_starts={'status': 'ok', 'as_of': AS_OF, 'reason': None, 'data': {'actions': [{'id': 'new_query'}]}},
        organisation={'status': 'ok', 'as_of': AS_OF, 'reason': None, 'data': {'registered': False, 'how': 'ask'}})
    payloads.update(over)
    return {'as_of': AS_OF, 'tiles': payloads}


def view_of(mode='open', layout_=None, user=1, last_good=None, announced=None, notify=False, now=NOON, **over):
    return build_view(summary(**over), mode=mode, layout=layout_ or layout.default_layout(), user_id=user,
                      last_good=last_good or LastGood(), announced=announced or alerts.AnnouncedItems(), now=now, notify=notify)


def ids(view):
    return [t['id'] for t in view['tiles']]


# -- the tile contract ---------------------------------------------------------------------------------------------
def test_a_tile_that_does_not_follow_the_contract_is_refused_when_it_is_registered():
    good = {'id': 't', 'scope': 'local', 'source': 's', 'locked': 'full', 'cost': {'open_seconds': 5}}
    assert tiles.validate_tile(good) is good
    for bad, message in (({**good, 'id': None}, 'id'), ({**good, 'scope': 'cloud'}, 'scope'),
                         ({**good, 'locked': 'visible'}, 'locked'), ({**good, 'cost': {'open_seconds': 0}}, 'refresh'),
                         ({**good, 'cost': {}}, 'refresh'), ({**good, 'source': None}, 'source')):
        with pytest.raises(tiles.TileError, match=message):
            tiles.validate_tile(bad)


def test_the_standard_tiles_are_the_specified_ones_in_order_with_their_locked_defaults():
    assert tiles.TILE_IDS == ('session', 'connections', 'attention', 'running_now', 'database_health', 'machines', 'my_work',
                              'on_call', 'incidents', 'change_in_flight', 'quick_starts', 'organisation')
    assert {t for t, v in tiles.DEFAULT_LOCKED.items() if v == 'hidden'} == {
        'session', 'my_work', 'on_call', 'incidents', 'change_in_flight', 'quick_starts'}
    assert tiles.TILES_BY_ID['organisation']['scope'] == 'master'
    assert layout.TILE_IDS == tiles.TILE_IDS and dict(layout.STANDARD_TILES) == tiles.DEFAULT_LOCKED


def test_a_tile_refreshes_more_slowly_the_less_the_window_is_used():
    connections_tile = tiles.TILES_BY_ID['connections']
    assert [tiles.refresh_seconds(connections_tile, m) for m in tiles.MODES] == [10, 30, 30, 120]
    assert tiles.refresh_seconds(connections_tile, 'nonsense') is None
    assert (tiles.poll_seconds('open'), tiles.poll_seconds('minimised')) == (10, 120)


# -- what each tile shows --------------------------------------------------------------------------------------------
def test_a_tile_is_loading_ok_stale_or_unavailable_and_never_zero():
    c = tiles.TILES_BY_ID['connections']
    assert tiles.tile_view(c, None)['state'] == 'loading'
    ok = tiles.tile_view(c, connections())
    assert (ok['state'], ok['as_of'], ok['data']['defined'], ok['locked']) == ('ok', AS_OF, 12, False)
    down = {'status': 'unavailable', 'as_of': '2026-12-04T12:05:00.000000Z', 'reason': 'down'}
    stale = tiles.tile_view(c, down, last_good=connections())
    assert (stale['state'], stale['data']['defined'], stale['as_of'], stale['reason']) == ('stale', 12, AS_OF, 'down')
    none = tiles.tile_view(c, down)
    assert (none['state'], none['reason']) == ('unavailable', 'down') and 'data' not in none


def test_a_tile_the_user_may_not_see_or_that_is_hidden_while_locked_is_absent_not_blank():
    guarded = {**tiles.TILES_BY_ID['connections'], 'permission': 'x.view'}
    assert tiles.tile_view(guarded, connections()) is None
    assert tiles.tile_view(guarded, connections(), permissions=['x.view'])['state'] == 'ok'
    quick = tiles.TILES_BY_ID['quick_starts']
    assert tiles.tile_view(quick, {'status': 'ok', 'data': {}}, mode='locked') is None
    assert tiles.tile_view(quick, {'status': 'ok', 'data': {}}, mode='minimised') is None        # minimised follows locked
    assert tiles.tile_view(quick, {'status': 'ok', 'data': {}}, mode='resting')['state'] == 'ok'
    assert tiles.tile_view(quick, {'status': 'ok', 'data': {}}, mode='locked', locked_override={'quick_starts': 'full'}) is not None
    with pytest.raises(tiles.TileError, match='Unknown mode'):
        tiles.tile_view(quick, None, mode='sleeping')


def test_the_host_names_the_connections_colour_in_every_view_not_only_the_locked_one():
    c = tiles.TILES_BY_ID['connections']
    assert tiles.tile_view(c, connections())['data']['health'] == 'warning'
    assert tiles.tile_view(c, connections(dropped=0, needs_verification=0, items=[]))['data']['health'] == 'ok'
    stale = tiles.tile_view(c, unavailable('down'), last_good=connections())
    assert stale['state'] == 'stale' and stale['data']['health'] == 'warning'
    assert 'health' not in tiles.tile_view(tiles.TILES_BY_ID['session'], {'status': 'ok', 'data': {'name': 'x'}})['data']


def test_the_locked_status_view_of_connections_keeps_counts_and_a_colour_and_no_names():
    c = tiles.TILES_BY_ID['connections']
    locked = tiles.tile_view(c, connections(), mode='locked')
    assert locked['locked'] is True and locked['refresh_seconds'] == 30
    data = locked['data']
    assert data['items'] == [] and data['hidden'] is True and data['health'] == 'warning' and 'by_engine' not in data
    assert (data['defined'], data['dropped']) == (12, 1)
    assert 'Billing' not in repr(locked)


@pytest.mark.parametrize('data, health', [
    (None, 'unknown'), ({}, 'unknown'), ({'defined': 0}, 'unknown'), ({'defined': 5}, 'ok'),
    ({'defined': 5, 'dropped': 1}, 'warning'), ({'defined': 5, 'failed': 1}, 'warning'),
    ({'defined': 5, 'needs_verification': 2}, 'warning'),
    ({'defined': 5, 'dropped': 1, 'items': [{'severity': 'critical'}]}, 'failed'),
])
def test_the_connections_colour_word_comes_from_the_counts_and_items(data, health):
    assert tiles.connections_health(data) == health


def test_the_locked_status_view_of_attention_keeps_how_many_and_the_worst_never_a_message():
    locked = tiles.tile_view(tiles.TILES_BY_ID['attention'], attention([item(severity='critical')]), mode='locked')
    assert locked['data'] == {'items': [], 'hidden': True, 'summary': {'open': 1, 'unread': 1, 'worst': 'critical'}}
    assert 'Orders' not in repr(locked)


def test_a_tile_with_no_status_view_keeps_nothing_while_locked_and_a_stale_status_tile_is_reduced_too():
    waiting = tiles.tile_view(tiles.TILES_BY_ID['organisation'], {'status': 'ok', 'data': {'registered': False, 'how': 'ask'}},
                              mode='locked')
    assert waiting['data'] == {} and waiting['locked'] is True
    stale = tiles.tile_view(tiles.TILES_BY_ID['connections'], unavailable('down'), mode='locked', last_good=connections())
    assert stale['state'] == 'stale' and stale['data']['items'] == [] and 'by_engine' not in stale['data']


# -- the view the page draws -----------------------------------------------------------------------------------------------
def test_the_view_is_the_users_order_without_their_hidden_tiles():
    mine = layout.validate_layout({'order': ['organisation', 'connections'], 'hidden': ['machines']})
    view = view_of(layout_=mine)
    assert ids(view)[:2] == ['organisation', 'connections'] and 'machines' not in ids(view)
    assert view['mode'] == 'open' and view['poll_seconds'] == 10 and view['as_of'] == AS_OF
    assert all(t['refresh_seconds'] for t in view['tiles'])


def test_each_mode_shows_what_its_rules_allow_and_the_users_locked_view_overrides_the_default():
    assert 'session' in ids(view_of('open')) and 'session' in ids(view_of('resting'))
    locked = view_of('locked')
    assert 'session' not in ids(locked) and 'quick_starts' not in ids(locked) and 'my_work' not in ids(locked)
    assert 'connections' in ids(locked) and 'attention' in ids(locked)
    mine = layout.validate_layout({'locked': {'quick_starts': 'full', 'connections': 'hidden'}})
    custom = view_of('locked', mine)
    assert 'quick_starts' in ids(custom) and 'connections' not in ids(custom)
    assert view_of('minimised')['poll_seconds'] == 120
    with pytest.raises(ValueError, match='open, resting, locked or minimised'):
        view_of('sleeping')


def test_a_source_that_stops_answering_shows_its_last_value_marked_stale_for_that_user_only():
    memory = LastGood()
    view_of(last_good=memory, user=1)
    down = view_of(last_good=memory, user=1, connections=unavailable('The connection state could not be read.'))
    stale = next(t for t in down['tiles'] if t['id'] == 'connections')
    assert stale['state'] == 'stale' and stale['data']['defined'] == 12 and stale['reason'].startswith('The connection state')
    other = view_of(last_good=memory, user=2, connections=unavailable('down'))
    assert next(t for t in other['tiles'] if t['id'] == 'connections')['state'] == 'unavailable'


def test_the_tray_carries_the_worst_severity_and_follows_the_locked_view_only_while_locked():
    items = [item(id='a', severity='warning'), item(id='b', key='k2', severity='critical')]
    view = view_of(attention=attention(items))
    assert view['tray'] == {'worst': 'critical', 'unread': 2, 'tooltip': 'Robin: 2 need attention'}
    assert view_of('locked', attention=attention(items))['tray']['tooltip'] == 'Robin: something needs attention'
    hidden = layout.validate_layout({'locked': {'attention': 'hidden'}})
    assert view_of('locked', hidden, attention=attention(items))['tray'] == {'worst': None, 'unread': 0, 'tooltip': 'Robin'}
    assert view_of('minimised', hidden, attention=attention(items))['tray']['worst'] == 'critical'   # only locked reads it
    assert view_of(attention=unavailable('down'))['tray'] is None and view_of(attention=unavailable('down'))['notifications'] == []
    assert view_of(attention=attention([]))['tray'] == {'worst': None, 'unread': 0, 'tooltip': 'Robin'}


# -- tray and notifications ---------------------------------------------------------------------------------------------------
def plan(items=None, announced=(), mode='minimised', view='status', alerts_=None, now=NOON):
    return alerts.notification_plan([item()] if items is None else items, set(announced), mode=mode, view=view,
                                    alerts=alerts_, now=now)


def test_a_notification_is_raised_only_while_minimised_or_locked_once_per_item_for_warning_and_critical():
    assert plan(mode='open')[0] == [] and plan(mode='resting')[0] == []
    first, done = plan(view='full')
    assert first == [{'severity': 'warning', 'title': 'Robin', 'body': 'Orders dropped its connection'}] and done == {'i1'}
    assert plan(announced=done)[0] == []
    assert plan([item(severity='info')])[0] == [] and plan([item(cleared_at=AS_OF)])[0] == []
    assert plan([item(acknowledged=True)])[0] == []


def test_the_wording_follows_the_attention_tiles_locked_view_only_while_locked_and_hidden_says_nothing():
    assert plan(mode='locked', view='full')[0][0]['body'] == 'Orders dropped its connection'
    assert plan(mode='locked', view='status')[0][0]['body'] == 'Something needs attention'
    nothing, done = plan(mode='locked', view='hidden')
    assert nothing == [] and 'i1' in done                          # dealt with, silently
    assert len(plan(mode='minimised', view='hidden')[0]) == 1      # the locked view applies only while locked


def test_quiet_hours_do_not_silence_a_critical_item_but_a_mute_silences_everything_from_its_source():
    quiet = {'quiet_hours': {'enabled': True, 'start': '22:00', 'end': '07:00'}}
    night = datetime(2026, 12, 4, 23, 30)
    assert plan(alerts_=quiet, now=night)[0] == []
    assert len(plan([item(severity='critical')], alerts_=quiet, now=night)[0]) == 1
    assert len(plan(alerts_=quiet, now=NOON)[0]) == 1
    assert plan(alerts_={'muted_sources': ['connections']})[0] == []
    assert plan([item(severity='critical')], alerts_={'muted_sources': ['connections']})[0] == []


def test_quiet_hours_wrap_past_midnight_and_equal_times_mean_none():
    q = {'enabled': True, 'start': '22:00', 'end': '07:00'}
    at = lambda h, m: datetime(2026, 12, 4, h, m)                      # noqa: E731
    assert [alerts.in_quiet_hours(q, at(23, 0)), alerts.in_quiet_hours(q, at(6, 59)), alerts.in_quiet_hours(q, at(7, 0)),
            alerts.in_quiet_hours(q, at(12, 0))] == [True, True, False, False]
    assert not alerts.in_quiet_hours({'enabled': True, 'start': '08:00', 'end': '08:00'}, at(8, 0))
    assert not alerts.in_quiet_hours({'enabled': False, 'start': '22:00', 'end': '07:00'}, at(23, 0))
    assert alerts.in_quiet_hours({'enabled': True, 'start': '09:00', 'end': '17:00'}, at(12, 0))
    assert not alerts.in_quiet_hours(None, at(12, 0))


def test_a_burst_of_new_items_becomes_one_notification():
    many = [item(id=x, key='k' + x) for x in 'abcd']
    out, done = plan(many)
    assert out == [{'severity': 'warning', 'title': 'Robin', 'body': '4 things need attention'}] and len(done) == 4
    assert len(plan(many[:3], view='full')[0]) == 3
    status = plan(many[:2], view='status', mode='locked')[0]
    assert status == [{'severity': 'warning', 'title': 'Robin', 'body': '2 things need attention'}]


def test_what_was_already_in_the_feed_when_the_host_started_is_not_news_and_each_user_is_separate():
    announced = alerts.AnnouncedItems()
    kw = dict(mode='minimised', view='full', alerts={}, now=NOON, notify=True)
    assert announced.plan(1, [item()], **kw) == []                                 # the first look only records
    assert announced.plan(1, [item()], **kw) == []                                 # still nothing new
    new = item(id='i2', key='k2', message='Billing could not connect')
    assert [n['body'] for n in announced.plan(1, [item(), new], **kw)] == ['Billing could not connect']
    assert announced.plan(1, [item(), new], **kw) == []                            # never twice
    assert announced.plan(2, [item(), new], **kw) == []                            # another user's first look
    assert announced.plan(1, [item(id='i3', key='k3')], **{**kw, 'notify': False}) == []   # not asked: nothing sent, not consumed
    assert len(announced.plan(1, [item(id='i3', key='k3')], **kw)) == 1
    announced.forget(1)
    assert announced.plan(1, [item(id='i9', key='k9')], **kw) == []                # seeded again


def test_the_announced_set_forgets_what_left_the_feed_once_it_grows_large():
    announced = alerts.AnnouncedItems()
    kw = dict(mode='minimised', view='full', alerts={}, now=NOON, notify=True)
    announced.plan(1, [item()], **kw)
    many = [item(id='x%d' % n, key='k%d' % n, severity='info') for n in range(alerts.MAX_ANNOUNCED + 5)]
    announced.plan(1, many, **kw)
    assert len(announced._seen[1]) <= len(many)


# -- the route ---------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=7, username='dalton', last_login_at=None, current_login_at=None,
                                has_permission=lambda name: True)         # an Administrator holds every permission
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.user_dashboard import routes
    from pgadmin.cdeadmin.workspace.shell_authority import ShellAuthorityStore
    store = ShellAuthorityStore(str(tmp_path / 'shell.db'))
    monkeypatch.setattr(routes, '_shell_store', lambda app: store)
    monkeypatch.setattr(routes, 'definitions_for_user', lambda user_id: [])
    monkeypatch.setattr(routes, 'my_work', lambda user_id: [])
    app = Flask('dash')
    routes.init_app(app)
    from pgadmin.cdeadmin.user_dashboard.attention import AttentionFeed
    return types.SimpleNamespace(client=app.test_client(), feed=routes._feed(app), who=who, routes=routes, app=app)


def test_the_route_answers_with_the_view_for_the_requested_mode(api):
    api.feed.post(7, key='connection:a', source='connections', severity='critical', message='Orders failed')
    opened = api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data']
    assert opened['mode'] == 'open' and opened['poll_seconds'] == 10 and ids(opened) == list(tiles.TILE_IDS)
    assert opened['tray']['worst'] == 'critical' and opened['notifications'] == []
    locked = api.client.get('/cdeadmin/user_dashboard/summary?mode=locked').get_json()['data']
    assert locked['mode'] == 'locked' and 'session' not in ids(locked) and locked['poll_seconds'] == 30
    attention_tile = next(t for t in locked['tiles'] if t['id'] == 'attention')
    assert attention_tile['data']['summary']['open'] == 1 and 'Orders' not in repr(locked)
    assert api.client.get('/cdeadmin/user_dashboard/summary?mode=sleeping').status_code == 400
    assert api.client.get('/cdeadmin/user_dashboard/summary?tz_offset=abc').status_code == 400


def test_the_route_applies_the_saved_layout_and_raises_new_notifications_only_when_asked_and_once(api):
    store = api.routes._shell_store(None)
    layout.put_layout(store, 7, {'order': ['organisation'], 'hidden': ['session']})
    view = api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data']
    assert ids(view)[0] == 'organisation' and 'session' not in ids(view)
    url = '/cdeadmin/user_dashboard/summary?mode=minimised&notify=1&tz_offset=0'
    assert api.client.get(url).get_json()['data']['notifications'] == []                    # the first look records
    api.feed.post(7, key='connection:a', source='connections', severity='warning', message='Orders dropped')
    assert api.client.get('/cdeadmin/user_dashboard/summary?mode=minimised&tz_offset=0').get_json()['data']['notifications'] == []
    sent = api.client.get(url).get_json()['data']['notifications']
    assert [n['body'] for n in sent] == ['Orders dropped'] and sent[0]['severity'] == 'warning'
    assert api.client.get(url).get_json()['data']['notifications'] == []                    # never twice


def test_the_layout_routes_return_the_layout_with_the_catalog_of_tiles(api):
    got = api.client.get('/cdeadmin/user_dashboard/layout').get_json()['data']
    assert got['layout'] == layout.default_layout() and [c['id'] for c in got['catalog']] == list(tiles.TILE_IDS)
    assert {c['id']: c['locked'] for c in got['catalog']} == tiles.DEFAULT_LOCKED
    assert all(c['permitted'] is True for c in got['catalog'])
    assert {c['id']: c['permission'] for c in got['catalog'] if c['permission']} == {'change_in_flight': 'tools_schema_diff'}
    saved = api.client.put('/cdeadmin/user_dashboard/layout', json={'hidden': ['machines']}).get_json()['data']
    assert saved['layout']['hidden'] == ['machines'] and saved['catalog'] == got['catalog']
    reset = api.client.delete('/cdeadmin/user_dashboard/layout').get_json()['data']
    assert reset['layout'] == layout.default_layout()
    assert api.client.put('/cdeadmin/user_dashboard/layout', json={'order': ['nope']}).status_code == 400


def test_seeing_the_feed_marks_it_seen_only_in_the_open_mode_with_the_tile_shown_and_removes_nothing(api):
    api.feed.post(7, key='connection:a', source='connections', severity='warning', message='Orders dropped')
    for url in ('?mode=locked', '?mode=resting', '?mode=minimised'):
        api.client.get('/cdeadmin/user_dashboard/summary' + url)
    assert api.feed.summary(7)['unread'] == 1
    api.client.put('/cdeadmin/user_dashboard/layout', json={'hidden': ['attention']})
    api.client.get('/cdeadmin/user_dashboard/summary')
    assert api.feed.summary(7)['unread'] == 1                                   # the tile is not shown, so nothing was seen
    api.client.delete('/cdeadmin/user_dashboard/layout')
    first = api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data']
    assert first['tray']['unread'] == 1                                         # this answer still counts it unread
    assert api.feed.summary(7) == {'open': 1, 'unread': 0, 'worst': 'warning'}  # seen, still open, nothing removed
    assert len(api.feed.items(7)) == 1


def test_the_local_time_follows_the_browsers_offset_from_utc():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    from pgadmin.cdeadmin.user_dashboard.routes import _local_now
    assert abs((_local_now(0) - now).total_seconds()) < 5
    assert abs((_local_now(300) - (now - timedelta(minutes=300))).total_seconds()) < 5
    assert isinstance(_local_now(None), datetime)


def test_a_tile_whose_permission_the_user_lacks_is_absent_and_listed_as_hidden_with_the_permission_needed(api):
    held = {'tools_schema_diff'}
    api.who.has_permission = lambda name: name in held
    shown = api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data']
    assert 'change_in_flight' in ids(shown)
    held.clear()                                                  # the permission is taken away
    gone = api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data']
    assert 'change_in_flight' not in ids(gone) and ids(gone) == [t for t in tiles.TILE_IDS if t != 'change_in_flight']
    catalog = {c['id']: c for c in api.client.get('/cdeadmin/user_dashboard/layout').get_json()['data']['catalog']}
    assert catalog['change_in_flight'] == {'id': 'change_in_flight', 'locked': 'hidden', 'permission': 'tools_schema_diff',
                                           'permitted': False}
    assert catalog['connections']['permitted'] is True             # a tile that needs no permission is always permitted
    held.add('tools_schema_diff')                                  # and it returns when the permission does
    assert 'change_in_flight' in ids(api.client.get('/cdeadmin/user_dashboard/summary').get_json()['data'])


def test_a_permission_that_cannot_be_decided_is_not_held():
    from pgadmin.cdeadmin.user_dashboard.routes import held_tile_permissions

    def broken(_name):
        raise RuntimeError('role store unavailable')
    assert held_tile_permissions(types.SimpleNamespace(has_permission=broken)) == frozenset()
    assert held_tile_permissions(types.SimpleNamespace()) == frozenset()
    assert held_tile_permissions(types.SimpleNamespace(has_permission=lambda n: True)) == frozenset({'tools_schema_diff'})

