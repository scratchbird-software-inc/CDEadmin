"""Change capture by snapshot comparison (docs/DATA_DEVELOPER.md DD-CDC, DD-D24): the comparison, the store and real SQLite-to-SQLite flows."""
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import cdc_capture as cap, cdc_routes, cdc_store, host, routes
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint

SIDE = {'side': {'sid': 1, 'database_target_id': 's'}, 'label': 'shopdb'}


def test_the_comparison_finds_deletes_updates_and_inserts_by_key():
    cols = ['id', 'name']
    before = cap.snapshot(cols, [[1, 'a'], [2, 'b'], [3, 'c']], ['id'])
    after = cap.snapshot(cols, [[2, 'B'], [3, 'c'], [4, 'd']], ['id'])
    ev = cap.compare(cols, before, after, ['id'])
    assert [(e['kind'], e['key']) for e in ev] == [('delete', [1]), ('update', [2]), ('insert', [4])]
    assert ev[1]['before'] == {'id': 2, 'name': 'b'} and ev[1]['after'] == {'id': 2, 'name': 'B'} and ev[0]['after'] is None and ev[2]['before'] is None
    assert cap.compare(cols, after, after, ['id']) == []
    plan = cap.apply_plan(ev, ['id'])
    assert plan == [('delete', {'id': 1}), ('delete', {'id': 2}), ('insert', {'id': 2, 'name': 'B'}), ('delete', {'id': 4}), ('insert', {'id': 4, 'name': 'd'})]     # a repeat is harmless


def test_a_key_must_identify_every_row_and_values_are_kept_as_text_safe_json():
    with pytest.raises(cap.CaptureRefused, match='same key'):
        cap.snapshot(['id'], [[1], [1]], ['id'])
    with pytest.raises(cap.CaptureRefused, match='no value in a key column'):
        cap.snapshot(['id', 'x'], [[None, 1]], ['id'])
    assert cap.safe(Decimal('1.50')) == '1.50' and cap.safe(7) == 7 and cap.safe(None) is None
    with pytest.raises(cap.CaptureRefused, match='binary'):
        cap.safe(b'x')
    cols = [{'name': 'id', 'type': 'integer'}, {'name': 'img', 'type': 'bytea'}, {'name': 'n', 'type': 'text'}]
    with pytest.raises(cap.CaptureRefused, match='img'):
        cap.schema_of(cols, [], ['id'])
    assert [c['name'] for c in cap.schema_of(cols, ['id', 'n'], ['id'])] == ['id', 'n']
    with pytest.raises(cap.CaptureRefused, match='no column zz'):
        cap.schema_of(cols, ['id', 'zz'], ['id'])


def test_schema_changes_are_found_and_the_definition_is_checked():
    t = [{'name': 'id', 'type': 'integer'}, {'name': 'n', 'type': 'text'}]
    assert cap.schema_change(t, t + [{'name': 'x', 'type': 'text'}], False) == {'added': ['x'], 'removed': [], 'retyped': []}
    assert cap.schema_change(t, t + [{'name': 'x', 'type': 'text'}], True) is None                       # named columns: a new column is not ours
    assert cap.schema_change(t, [t[0]], True) == {'added': [], 'removed': ['n'], 'retyped': []}
    assert cap.schema_change(t, [t[0], {'name': 'n', 'type': 'integer'}], False)['retyped'] == ['n'] and cap.schema_change(t, t, False) is None
    good = {'name': 'f', 'source': SIDE | {'table': 't'}, 'key': ['id'], 'columns': ['id', 'n']}
    assert cap.validate(good)['sink'] is None
    for bad, why in [({**good, 'key': []}, 'Choose the key'), ({**good, 'columns': ['n']}, 'among the columns'), ({**good, 'name': ''}, 'flow name'), ({**good, 'sink': {'table': 'x'}}, 'connected database')]:
        with pytest.raises(cap.CaptureRefused, match=why):
            cap.validate(bad)


def test_the_store_keeps_events_with_the_snapshot_and_blocks_after_an_unknown_delivery(tmp_path):
    s = cdc_store.CaptureStore(tmp_path / 'c.fdb')
    d = cap.validate({'name': 'f', 'source': SIDE | {'table': 't'}, 'key': ['id'], 'columns': []})
    made = s.save(5, d)
    assert s.flow(5, made['id'])['state'] == 'new' and s.flow(6, made['id']) is None
    with pytest.raises(cdc_store.StoreRefused, match='already have'):
        s.save(5, d)
    with pytest.raises(cdc_store.StoreRefused, match='not ready'):
        s.record_pass(5, made['id'], {}, 0, [])
    schema = [{'name': 'id', 'type': 'integer'}]
    s.baseline(5, made['id'], schema, {'[1]': [1]}, 1, 'baseline')
    ev = [{'kind': 'insert', 'key': [2], 'before': None, 'after': {'id': 2}}, {'kind': 'delete', 'key': [1], 'before': {'id': 1}, 'after': None}]
    got = s.record_pass(5, made['id'], {'[2]': [2]}, 1, ev)
    assert got['from_seq'] == 0 and got['to_seq'] == 2 and s.snapshot(5, made['id']) == {'[2]': [2]} and [e['seq'] for e in s.events(5, made['id'])] == [1, 2]
    assert [e['seq'] for e in s.events(5, made['id'], after=1, upto=2)] == [2] and [p['outcome'] for p in s.passes(5, made['id'])] == ['captured', 'baseline']
    s.delivered(5, made['id'], 1)
    s.delivered(5, made['id'], 0)                                                                         # a position never moves back
    assert s.flow(5, made['id'])['delivered_seq'] == 1
    s.mark_unknown(5, made['id'], 'x')
    with pytest.raises(cdc_store.StoreRefused, match='unknown outcome'):
        s.delete(5, made['id'])
    with pytest.raises(cdc_store.StoreRefused, match='unknown outcome'):
        s.baseline(5, made['id'], schema, {}, 0, 'x')
    assert s.settle(6, made['id'], None) is False and s.settle(5, made['id'], 99) and s.flow(5, made['id'])['delivered_seq'] == 2 and s.flow(5, made['id'])['state'] == 'ready'
    assert s.delete(5, made['id']) and s.flows(5) == []
    s.close()


@pytest.fixture
def world(tmp_path, monkeypatch):
    held = {'dd.cdc.run'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held))
    monkeypatch.setenv('CDEADMIN_CAPTURE_STORE_PATH', str(tmp_path / 'c.fdb'))
    cdc_store._shared = None
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    s.execute('CREATE TABLE people (id integer not null, name varchar(20), score numeric(8,2))')
    s.executemany('INSERT INTO people VALUES (?,?,?)', [(1, 'ann', '1.5'), (2, 'bob', '2'), (3, 'cy', '3')])
    t.execute('CREATE TABLE mirror (id integer not null, name varchar(20), score numeric(8,2))')
    conns = {'s': s, 't': t}

    @contextmanager
    def fake_open(provider, route, engine, schema, *, writing):
        c = conns[provider]
        c.execute('BEGIN')
        yield CopyEndpoint(c, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
        if c.in_transaction:
            c.execute('ROLLBACK')
    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: (side['database_target_id'], {}, 'sqlite', None))
    monkeypatch.setattr(host, 'open_side', fake_open)
    app = Flask('t')
    cdc_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/cdc/' + action, json=body).get_json()  # noqa: E731
    yield post, held, s, t
    if cdc_store._shared is not None:
        cdc_store._shared.close()
        cdc_store._shared = None
    s.close()
    t.close()


def flow(sink=True, columns=()):
    return {'name': 'people', 'source': SIDE | {'table': 'people'}, 'key': ['id'], 'columns': list(columns),
            **({'sink': {'side': {'sid': 2, 'database_target_id': 't'}, 'label': 'mirrordb', 'table': 'mirror'}} if sink else {})}


def test_a_flow_captures_changes_between_passes_and_keeps_the_sink_in_step(world):
    post, held, s, t = world
    made = post('save', flow=flow())['data']
    assert 'Take a baseline' in post('pass', id=made['id'], typed='mirrordb')['errormsg']
    held.clear()
    assert 'permission' in post('baseline', id=made['id'])['errormsg']
    held.add('dd.cdc.run')
    assert post('baseline', id=made['id'])['data']['rows'] == 3
    assert 'Type the name' in post('pass', id=made['id'])['errormsg']
    assert post('pass', id=made['id'], typed='mirrordb')['data']['events'] == 0                         # what was there is not an event
    s.execute('DELETE FROM people WHERE id = 1')
    s.execute("UPDATE people SET name = 'BOB' WHERE id = 2")
    s.execute("INSERT INTO people VALUES (4, 'dee', '4.25')")
    got = post('pass', id=made['id'], typed='mirrordb')['data']
    assert got['events'] == 3 and got['delivery'] == {'state': 'delivered', 'delivered': 3} and got['from_seq'] == 0 and got['to_seq'] == 3
    assert sorted(t.execute('SELECT id, name, score FROM mirror').fetchall()) == [(2, 'BOB', 2), (4, 'dee', 4.25)]
    ev = post('events', id=made['id'])['data']
    assert [(e['seq'], e['kind'], e['key']) for e in ev['items']] == [(1, 'delete', [1]), (2, 'update', [2]), (3, 'insert', [4])] and ev['delivered_seq'] == 3
    assert ev['items'][1]['before']['name'] == 'bob' and ev['items'][1]['after']['name'] == 'BOB'
    assert post('pass', id=made['id'], typed='mirrordb')['data']['events'] == 0
    t.execute('DELETE FROM mirror')
    rep = post('replay', id=made['id'], after=0, upto=3, typed='mirrordb')['data']                       # a bounded range, applied again by key
    assert rep['state'] == 'delivered' and sorted(t.execute('SELECT id FROM mirror').fetchall()) == [(2,), (4,)]
    assert 'Choose a range' in post('replay', id=made['id'], after=3, upto=3, typed='mirrordb')['errormsg']
    out = post('export', id=made['id'], after=1, upto=3)['data']
    assert out['events'] == 2 and out['filename'] == 'people-2-3.jsonl' and '"kind": "update"' in out['text']
    assert [p['outcome'] for p in post('get', id=made['id'])['data']['passes']][-1] == 'baseline'


def test_a_delivery_that_is_not_confirmed_is_unknown_and_stops_the_flow_until_settled(world, monkeypatch):
    post, _held, s, t = world
    made = post('save', flow=flow())['data']
    post('baseline', id=made['id'])
    s.execute("INSERT INTO people VALUES (9, 'zed', '9')")
    real = CopyEndpoint.end

    def end(self, action):
        if action == 'commit' and self.connection is t:
            raise RuntimeError('link lost')
        return real(self, action)
    monkeypatch.setattr(CopyEndpoint, 'end', end)
    got = post('pass', id=made['id'], typed='mirrordb')['data']
    assert got['events'] == 1 and got['delivery']['state'] == 'unknown'
    monkeypatch.setattr(CopyEndpoint, 'end', real)
    assert 'unknown outcome' in post('pass', id=made['id'], typed='mirrordb')['errormsg'] and 'unknown outcome' in post('deliver', id=made['id'], typed='mirrordb')['errormsg']
    assert post('get', id=made['id'])['data']['state'] == 'unknown'
    assert post('settle', id=made['id'])['data']['settled'] is True                                     # no position given: the pending event is delivered again
    again = post('deliver', id=made['id'], typed='mirrordb')['data']
    assert again == {'state': 'delivered', 'delivered': 1} and t.execute('SELECT name FROM mirror WHERE id = 9').fetchone() == ('zed',)
    assert post('get', id=made['id'])['data']['delivered_seq'] == 1


def test_a_change_to_the_columns_stops_the_flow_and_asks_add_ignore_or_stop(world):
    post, _held, s, _t = world
    made = post('save', flow=flow(sink=False))['data']
    post('baseline', id=made['id'])
    s.execute('ALTER TABLE people ADD COLUMN extra text')
    got = post('pass', id=made['id'])['data']
    assert got['state'] == 'stopped' and got['change']['added'] == ['extra'] and post('get', id=made['id'])['data']['state'] == 'stopped'
    assert 'stopped on a change' in post('pass', id=made['id'])['errormsg'] and 'Choose Add or Ignore' in post('decide', id=made['id'], choice='stop')['errormsg']
    assert post('decide', id=made['id'], choice='ignore')['data']['state'] == 'ready'
    s.execute("UPDATE people SET extra = 'x', name = 'ANN' WHERE id = 1")
    one = post('pass', id=made['id'])['data']
    assert one['events'] == 1 and set(post('events', id=made['id'])['data']['items'][0]['after']) == {'id', 'name', 'score'}      # the new column is not in the events
    s.execute('ALTER TABLE people DROP COLUMN extra')
    gone = post('pass', id=made['id'])['data']                                                           # the flow names its columns now: the dropped extra column is not one of them
    assert gone['state'] == 'captured' and gone['events'] == 0


def test_adding_the_new_columns_takes_a_new_baseline_without_events(world):
    post, _held, s, _t = world
    made = post('save', flow=flow(sink=False))['data']
    post('baseline', id=made['id'])
    s.execute("ALTER TABLE people ADD COLUMN extra text DEFAULT 'x'")
    assert post('pass', id=made['id'])['data']['state'] == 'stopped'
    assert post('decide', id=made['id'], choice='add')['data']['state'] == 'ready'
    assert post('pass', id=made['id'])['data']['events'] == 0 and post('get', id=made['id'])['data']['schema'][-1]['name'] == 'extra'
    s.execute("UPDATE people SET extra = 'y' WHERE id = 2")
    assert post('pass', id=made['id'])['data']['events'] == 1


def test_a_key_that_does_not_identify_the_rows_or_a_table_that_is_too_big_refuses_the_pass(world, monkeypatch):
    post, _held, s, _t = world
    made = post('save', flow={**flow(sink=False), 'key': ['name'], 'name': 'by name'})['data']
    post('baseline', id=made['id'])
    s.execute("INSERT INTO people VALUES (8, 'ann', '0')")
    assert 'same key' in post('pass', id=made['id'])['errormsg'] and post('events', id=made['id'])['data']['items'] == []
    monkeypatch.setattr(cap, 'MAX_ROWS', 2)
    assert 'more than 2 rows' in post('baseline', id=made['id'])['errormsg']
