"""On-call rotations, overrides, swaps, tiers and escalation (docs/PROJECT_MANAGER.md PM-D22). Real embedded Firebird stores; the clock is the test's."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.access import Access
from pgadmin.cdeadmin.work_store.incidents import Incidents
from pgadmin.cdeadmin.work_store.rotations import Escalations, Rotations
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.support import OnCall

MON = '2026-12-28T09:00:00Z'                                  # a Monday, the anchor


@pytest.fixture
def world(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    clock = {'now': MON}
    access = Access(store)
    rotations = Rotations(store, lambda: clock['now'], access)
    notes = []
    manual = OnCall(store, lambda: clock['now'], access)
    manual.rotations = rotations
    esc = Escalations(store, rotations, lambda: clock['now'], access, note=lambda u, i, t: notes.append((u, i, t)), manual=lambda u, at: manual.now(u, at))
    return types.SimpleNamespace(store=store, clock=clock, rotations=rotations, esc=esc, notes=notes, manual=manual, access=access)


def test_a_rotation_moves_through_its_people_one_shift_at_a_time_and_nobody_is_on_before_it_starts(world):
    r = world.rotations.add(7, 'Primary', ['Ann', 'Bob', 'Cy'])
    assert r['tier'] == 1 and r['shift_hours'] == 168 and r['anchor_at'] == MON
    who = lambda at: world.rotations.who(7, r['id'], at)           # noqa: E731
    assert who('2026-12-28T09:00:00Z')['person'] == 'Ann' and who('2026-12-28T09:00:00Z')['until'] == '2027-01-04T09:00:00Z'
    assert who('2027-01-04T08:59:59Z')['person'] == 'Ann' and who('2027-01-04T09:00:00Z')['person'] == 'Bob'
    assert who('2027-01-18T09:00:00Z')['person'] == 'Ann'                                          # round again after three weeks
    assert who('2026-12-20T09:00:00Z') == {'person': None, 'source': 'none', 'until': None}
    world.rotations.update(7, r['id'], version=1, enabled=False)
    assert who(MON)['person'] is None


def test_a_rotation_is_checked_and_each_person_sees_only_their_own_unless_shared(world):
    for bad, match in (({'name': ' ', 'people': ['a']}, 'name is needed'), ({'name': 'x', 'people': []}, 'at least one person'), ({'name': 'x', 'people': ['a'], 'tier': 9}, 'tier is 1 to 5'),
                       ({'name': 'x', 'people': ['a'], 'shift_hours': 0}, '1 hour to 31 days'), ({'name': 'x', 'people': ['a'], 'anchor_at': 'monday'}, 'time like')):
        with pytest.raises(WorkStoreError, match=match):
            world.rotations.add(7, **bad)
    r = world.rotations.add(7, 'Primary', ['Ann'])
    with pytest.raises(WorkStoreError, match='already a rotation'):
        world.rotations.add(7, 'primary', ['Bob'])
    assert world.rotations.list(8) == []
    with pytest.raises(WorkStoreNotFound):
        world.rotations.get(8, r['id'])
    world.access.share(7, 7, 'rota', '*', 'user', '8', 'view')
    assert [x['name'] for x in world.rotations.list(8)] == ['Primary']
    with pytest.raises(Exception, match='only view'):
        world.rotations.override(8, r['id'], 'Bob', MON, '2026-12-29T09:00:00Z')


def test_an_override_replaces_the_person_for_its_period_and_the_latest_made_wins(world):
    r = world.rotations.add(7, 'Primary', ['Ann', 'Bob'])
    o1 = world.rotations.override(7, r['id'], 'Dee', '2026-12-30T00:00:00Z', '2026-12-31T00:00:00Z', 'Ann is ill')
    who = lambda at: world.rotations.who(7, r['id'], at)           # noqa: E731
    assert who('2026-12-29T23:59:59Z')['person'] == 'Ann' and who('2026-12-30T00:00:00Z') == {'person': 'Dee', 'source': 'override', 'until': '2026-12-31T00:00:00Z', 'override_id': o1['id'], 'reason': 'Ann is ill'}
    assert who('2026-12-31T00:00:00Z')['person'] == 'Ann'
    world.clock['now'] = '2026-12-29T10:00:00Z'
    world.rotations.override(7, r['id'], 'Eli', '2026-12-30T12:00:00Z', '2026-12-30T18:00:00Z')
    assert who('2026-12-30T13:00:00Z')['person'] == 'Eli' and who('2026-12-30T19:00:00Z')['person'] == 'Dee'
    line = world.rotations.timeline(7, r['id'], '2026-12-29T00:00:00Z', '2026-12-31T12:00:00Z')
    assert [(s['person'], s['source']) for s in line] == [('Ann', 'rotation'), ('Dee', 'override'), ('Eli', 'override'), ('Dee', 'override'), ('Ann', 'rotation')]
    assert line[0]['starts_at'] == '2026-12-29T00:00:00Z' and line[-1]['ends_at'] == '2026-12-31T12:00:00Z'
    assert world.rotations.remove_override(7, o1['id']) == {'removed': o1['id']} and who('2026-12-30T00:00:00Z')['person'] == 'Ann'
    with pytest.raises(WorkStoreError, match='start and an end after it'):
        world.rotations.override(7, r['id'], 'Dee', '2026-12-31T00:00:00Z', '2026-12-30T00:00:00Z')
    with pytest.raises(WorkStoreError, match='after the start'):
        world.rotations.timeline(7, r['id'], '2026-12-31T00:00:00Z', '2026-12-30T00:00:00Z')


def test_a_swap_exchanges_two_shifts_together_and_cannot_leave_either_person_off(world):
    r = world.rotations.add(7, 'Primary', ['Ann', 'Bob'])
    made = world.rotations.swap(7, r['id'], '2026-12-29T00:00:00Z', '2027-01-05T00:00:00Z', 'Bob has a wedding')
    assert [(m['person'], m['starts_at']) for m in made] == [('Bob', '2026-12-28T09:00:00Z'), ('Ann', '2027-01-04T09:00:00Z')] and all(m['kind'] == 'swap' for m in made)
    assert world.rotations.who(7, r['id'], '2026-12-30T00:00:00Z')['person'] == 'Bob' and world.rotations.who(7, r['id'], '2027-01-05T00:00:00Z')['person'] == 'Ann'
    assert 'Swap with Ann. Bob has a wedding' == made[0]['reason']
    with pytest.raises(WorkStoreError, match='different shifts'):
        world.rotations.swap(7, r['id'], '2026-12-29T00:00:00Z', '2026-12-30T00:00:00Z')
    with pytest.raises(WorkStoreError, match='Nobody is on'):
        world.rotations.swap(7, r['id'], '2026-12-01T00:00:00Z', '2027-01-05T00:00:00Z')
    swapped_again = world.rotations.swap(7, r['id'], '2026-12-29T00:00:00Z', '2027-01-05T00:00:00Z')              # swapping back: Bob's and Ann's now
    assert world.rotations.who(7, r['id'], '2026-12-30T00:00:00Z')['person'] == 'Ann' and len(swapped_again) == 2
    sw = world.rotations.overrides(7, r['id'], '2026-12-01T00:00:00Z')[0]
    with pytest.raises(WorkStoreError, match='two overrides'):
        world.rotations.remove_override(7, sw['id'])
    same = world.rotations.add(7, 'Solo', ['Ann', 'Ann'])
    with pytest.raises(WorkStoreError, match='nothing to swap'):
        world.rotations.swap(7, same['id'], '2026-12-29T00:00:00Z', '2027-01-05T00:00:00Z')


def test_tiers_show_who_is_on_at_each_level_and_a_manual_shift_is_tier_one(world):
    world.rotations.add(7, 'Primary', ['Ann', 'Bob'], tier=1)
    world.rotations.add(7, 'Escalation', ['Cy'], tier=2)
    world.rotations.add(7, 'Manager', ['Dee'], tier=3, anchor_at='2027-06-01T00:00:00Z')               # not started
    answer = world.manual.now(7)
    assert [(t['tier'], t['person']) for t in answer['tiers']] == [(1, 'Ann'), (2, 'Cy')] and answer['person'] == 'Ann'
    world.manual.add_shift(7, 'Zed', '2026-12-28T08:00:00Z', '2026-12-28T20:00:00Z')
    answer = world.manual.now(7)
    assert answer['person'] == 'Zed' and [(t['tier'], t['person'], t['source']) for t in answer['tiers']] == [(1, 'Zed', 'manual'), (2, 'Cy', 'rotation')]
    plain = OnCall(world.store, lambda: MON, world.access)
    assert plain.now(7)['tiers'] == [] and plain.now(7)['person'] == 'Zed'                              # without rotations, as before


def test_an_escalation_policy_says_which_tiers_are_due_and_records_each_once(world):
    world.rotations.add(7, 'Primary', ['Ann'], tier=1)
    world.rotations.add(7, 'Second', ['Cy'], tier=2)
    with pytest.raises(WorkStoreNotFound, match='no default'):
        world.esc.due(7, MON)
    policy = world.esc.add_policy(7, 'Standard', [{'tier': 2, 'after_minutes': 30}, {'tier': 1, 'after_minutes': 0}, {'tier': 3, 'after_minutes': 90}])
    assert policy['default'] is True and [s['tier'] for s in policy['steps']] == [1, 2, 3]
    assert world.esc.due(7, MON, at='2026-12-28T09:10:00Z') == [{'tier': 1, 'after_minutes': 0, 'reached_at': MON, 'person': 'Ann', 'policy': 'Standard', 'policy_id': policy['id']}]
    late = world.esc.due(7, MON, at='2026-12-28T11:00:00Z')
    assert [(d['tier'], d['person']) for d in late] == [(1, 'Ann'), (2, 'Cy'), (3, None)]               # nobody is on at tier 3: said, not guessed
    first = world.esc.escalate(7, 'inc-1', MON, at='2026-12-28T09:10:00Z')
    assert [d['tier'] for d in first] == [1] and world.notes == [(7, 'inc-1', 'Escalated to tier 1: Ann (Standard, after 0 min).')]
    again = world.esc.escalate(7, 'inc-1', MON, at='2026-12-28T11:00:00Z')
    assert [d['tier'] for d in again] == [2, 3] and 'nobody is on at that tier' in world.notes[-1][2]
    assert world.esc.escalate(7, 'inc-1', MON, at='2026-12-28T12:00:00Z') == [] and [h['tier'] for h in world.esc.history('inc-1')] == [1, 2, 3]
    for bad, match in (([], 'at least one step'), ([{'tier': 1, 'after_minutes': 0}, {'tier': 1, 'after_minutes': 5}], 'appears once'), ([{'tier': 9, 'after_minutes': 0}], 'tier 1 to 5'),
                       ([{'tier': 1}], 'minutes after which')):
        with pytest.raises(WorkStoreError, match=match):
            world.esc.add_policy(7, 'Bad', bad)
    with pytest.raises(WorkStoreError, match='already a policy'):
        world.esc.add_policy(7, 'standard', [{'tier': 1, 'after_minutes': 0}])


def test_the_routes_keep_rotations_swap_and_escalate_an_incident(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    held = {'pm.oncall.edit'}
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: name in held)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    app = Flask('rota')
    app._cdeadmin_incidents = Incidents(store)
    routes.init_app(app)
    c = app.test_client()
    made = c.post('/cdeadmin/work/rotations', json={'name': 'Primary', 'people': ['Ann', 'Bob'], 'anchor_at': '2026-01-05T09:00:00Z'}).get_json()['data']
    c.post('/cdeadmin/work/rotations', json={'name': 'Second', 'people': ['Cy'], 'tier': 2, 'anchor_at': '2026-01-05T09:00:00Z'})
    listing = c.get('/cdeadmin/work/rotations').get_json()['data']
    assert [x['name'] for x in listing['items']] == ['Primary', 'Second'] and [t['tier'] for t in listing['tiers']] == [1, 2]
    line = c.get('/cdeadmin/work/rotations/%s/timeline?from=2026-01-05T09:00:00Z&to=2026-01-26T09:00:00Z' % made['id']).get_json()['data']
    assert [s['person'] for s in line['items']] == ['Ann', 'Bob', 'Ann']
    swapped = c.post('/cdeadmin/work/rotations/%s/swap' % made['id'], json={'at_a': '2026-01-06T00:00:00Z', 'at_b': '2026-01-13T00:00:00Z'}).get_json()['data']['items']
    assert [m['person'] for m in swapped] == ['Bob', 'Ann']
    held.discard('pm.oncall.edit')
    assert c.post('/cdeadmin/work/rotations/%s/overrides' % made['id'], json={'person': 'X', 'starts_at': '2026-01-06T00:00:00Z', 'ends_at': '2026-01-07T00:00:00Z'}).status_code == 403
    held.add('pm.oncall.edit')
    assert c.post('/cdeadmin/work/escalation/policies', json={'name': 'Std', 'steps': [{'tier': 1, 'after_minutes': 0}, {'tier': 2, 'after_minutes': 1}]}).status_code == 200
    inc = c.post('/cdeadmin/work/incidents', json={'title': 'Outage', 'started_at': '2026-01-06T00:00:00Z'}).get_json()['data']
    out = c.post('/cdeadmin/work/incidents/%s/escalate' % inc['id'], json={}).get_json()['data']
    assert [e['tier'] for e in out['escalated']] == [1, 2] and [h['tier'] for h in out['history']] == [1, 2]
    got = c.get('/cdeadmin/work/incidents/%s' % inc['id']).get_json()['data']
    assert any('Escalated to tier 1' in e['text'] for e in got['timeline'])
    assert c.post('/cdeadmin/work/incidents/%s/escalate' % inc['id'], json={}).get_json()['data']['escalated'] == []
