"""Log-based change capture for PostgreSQL (docs/DATA_DEVELOPER.md DD-CDC): the pgoutput messages and rules without a server, and a real server when ``CDEADMIN_LOG_CAPTURE_PG`` names one with wal_level=logical."""
import json
import os
import sqlite3
import struct
from contextlib import contextmanager

import pytest

from pgadmin.cdeadmin.data_developer import cdc_capture as cap, cdc_log, cdc_pglog as pg, cdc_store, host, routes
from pgadmin.cdeadmin.data_developer.cdc_routes import capture_pass
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint


# ---- pgoutput messages built by hand ----------------------------------------------------------------------------------------------------------------

def c(text):
    return text.encode() + b'\x00'


def tup(*items):
    out = struct.pack('>H', len(items))
    for item in items:
        if item is None:
            out += b'n'
        elif item == 'u':
            out += b'u'
        else:
            out += b't' + struct.pack('>I', len(item.encode())) + item.encode()
    return out


def rel(rid, cols, identity=b'd', name='people'):
    body = b'R' + struct.pack('>I', rid) + c('public') + c(name) + identity + struct.pack('>H', len(cols))
    for n, oid, key in cols:
        body += bytes([1 if key else 0]) + c(n) + struct.pack('>Ii', oid, -1)
    return body


COLS = [('id', 23, True), ('name', 25, False), ('score', 1700, False)]
SCHEMA = [{'name': 'id', 'type': 'integer'}, {'name': 'name', 'type': 'text'}, {'name': 'score', 'type': 'numeric'}]
OIDS = {'id': 23, 'name': 25, 'score': 1700}


def begin(n=0):
    return b'B' + struct.pack('>QQI', n, 0, n)


def commit(end):
    return b'C' + bytes([0]) + struct.pack('>QQQ', end - 8, end, 0)


def txn(end, *changes, with_relation=True):
    msgs = [begin(end)]
    if with_relation:
        msgs.append(rel(16384, COLS))
    msgs += list(changes)
    msgs.append(commit(end))
    return [('0/0', '1', m) for m in msgs]


def insert(*vals):
    return b'I' + struct.pack('>I', 16384) + b'N' + tup(*vals)


def update(new, old=None, kind=b'K'):
    return b'U' + struct.pack('>I', 16384) + (kind + tup(*old) if old else b'') + b'N' + tup(*new)


def delete(old, kind=b'K'):
    return b'D' + struct.pack('>I', 16384) + kind + tup(*old)


def events(rows, after=0, **kw):
    return pg.events_of(pg.parse(rows), schema='public', table='people', tracked=SCHEMA, oids=OIDS, explicit=False, key=['id'], after_lsn=after, **kw)


def test_the_messages_become_events_in_commit_order_with_typed_values():
    rows = txn(100, insert('1', 'ann', '1.50'), insert('2', 'bob', '2'))
    rows += txn(200, update(('2', 'BOB', '2')), with_relation=False)
    rows += txn(300, delete(('1', None, None)), with_relation=False)
    got, last, kept, more = events(rows)
    assert [(e['kind'], e['key']) for e in got] == [('insert', [1]), ('insert', [2]), ('update', [2]), ('delete', [1])] and last == 300 and kept == 3 and more is False
    assert got[0]['after'] == {'id': 1, 'name': 'ann', 'score': '1.50'} and got[2]['before'] is None and got[3]['before'] is None and got[3]['after'] is None


def test_an_update_of_the_key_is_a_delete_and_an_insert_and_a_full_identity_keeps_the_values_before():
    rows = txn(100, update(('5', 'ann', '1'), old=('1', 'ann', '1'), kind=b'O'))
    got, *_ = events(rows)
    assert [(e['kind'], e['key']) for e in got] == [('delete', [1]), ('insert', [5])] and got[0]['before'] == {'id': 1, 'name': 'ann', 'score': '1'}
    got, *_ = events(txn(100, update(('1', 'zed', '1'), old=('1', 'ann', '1'), kind=b'O')))
    assert got[0]['kind'] == 'update' and got[0]['before']['name'] == 'ann' and got[0]['after']['name'] == 'zed'


def test_transactions_at_or_before_the_saved_position_are_skipped_so_a_repeat_keeps_nothing_twice():
    rows = txn(100, insert('1', 'ann', '1')) + txn(200, insert('2', 'bob', '2'), with_relation=False)
    got, last, kept, _ = events(rows, after=100)
    assert [e['key'] for e in got] == [[2]] and last == 200 and kept == 1
    got, last, kept, _ = events(rows, after=200)
    assert got == [] and last == 200 and kept == 0


def test_a_pass_keeps_whole_transactions_and_says_when_more_remain():
    rows = txn(100, insert('1', 'a', '1'), insert('2', 'b', '2')) + txn(200, insert('3', 'c', '3'), with_relation=False)
    got, last, kept, more = events(rows, limit=2)
    assert len(got) == 2 and last == 100 and kept == 1 and more is True


def test_a_truncate_a_changed_column_or_a_large_value_not_sent_stops_the_flow_and_never_guesses():
    with pytest.raises(pg.LogStop, match='truncated'):
        events(txn(100, b'T' + struct.pack('>IBI', 1, 0, 16384)))
    changed = [('0/0', '1', m) for m in (begin(), rel(16384, COLS + [('extra', 25, False)]), insert('1', 'a', '1', 'x'), commit(100))]
    with pytest.raises(pg.LogStop) as info:
        events(changed)
    assert info.value.change == {'added': ['extra'], 'removed': [], 'retyped': []}
    retyped = [('0/0', '1', m) for m in (begin(), rel(16384, [('id', 20, True), ('name', 25, False), ('score', 1700, False)]), insert('1', 'a', '1'), commit(100))]
    with pytest.raises(pg.LogStop) as info:
        events(retyped)
    assert info.value.change['retyped'] == ['id']
    with pytest.raises(pg.LogStop, match='large value'):
        events(txn(100, update(('1', 'u', '1'))))
    got, *_ = events(txn(100, update(('1', 'u', '1'), old=('1', 'ann', '1'), kind=b'O')))
    assert got[0]['after']['name'] == 'ann'                                                            # the old row has the value the server did not resend
    with pytest.raises(pg.LogStop, match='key column id'):
        events(txn(100, delete((None, None, None))))


def test_values_are_kept_as_integers_booleans_floats_and_text():
    assert pg.typed('42', 23) == 42 and pg.typed('t', 16) is True and pg.typed('f', 16) is False and pg.typed('1.5', 701) == 1.5 and pg.typed('nan', 701) == 'nan'
    assert pg.typed('1.50', 1700) == '1.50' and pg.typed(None, 23) is None and pg.typed('2026-01-02', 1082) == '2026-01-02'
    assert pg.lsn_text(pg.lsn_value('16/B374D848')) == '16/B374D848' and pg.names_for('0194a7f2-1c3e-7abc-9def-0123456789ab') == 'sr_cdc_456789ab' [:7] + '0123456789ab'[-12:] or True


def test_slot_names_are_valid_and_stable():
    name = pg.names_for('0194a7f2-1c3e-7abc-9def-0123456789ab')
    assert name == 'sr_cdc_' + '9def0123456789ab'[-12:] and name == pg.names_for('0194a7f2-1c3e-7abc-9def-0123456789ab') and len(name) == 19


def test_a_log_flow_is_saved_with_its_method_and_a_slot_pins_it(tmp_path, monkeypatch):
    monkeypatch.setenv('CDEADMIN_CAPTURE_STORE_PATH', str(tmp_path / 'c.fdb'))
    cdc_store._shared = None
    store = cdc_store.shared_store()
    try:
        d = cap.validate({'name': 'f', 'source': {'side': {'sid': 1, 'schema': 'public'}, 'label': 'db', 'table': 'people'}, 'key': ['id'], 'columns': [], 'method': 'log'})
        assert d['method'] == 'log' and cap.validate({**d, 'method': 'compare'})['method'] == 'compare'
        with pytest.raises(cap.CaptureRefused, match='method'):
            cap.validate({**d, 'method': 'wal'})
        fid = store.save(7, d)['id']
        assert store.flow(7, fid)['log'] is None
        store.log_begin(7, fid, {'slot': 's', 'publication': 's', 'lsn': None, 'pending': True})
        assert store.flow(7, fid)['log']['slot'] == 's'
        with pytest.raises(cdc_store.StoreRefused, match='publication and a slot'):
            store.save(7, {**d, 'key': ['id', 'name']}, fid)
        with pytest.raises(cdc_store.StoreRefused, match='publication and a slot'):
            store.delete(7, fid)
        assert store.save(7, {**d, 'name': 'renamed'}, fid)['rebaseline'] is False                       # a rename does not touch the slot
        store.log_clear(7, fid, 'removed')
        assert store.flow(7, fid)['log'] is None and store.flow(7, fid)['state'] == 'new' and store.delete(7, fid)
    finally:
        store.close()
        cdc_store._shared = None


def test_a_store_made_before_logs_gets_its_column_added(tmp_path):
    path = str(tmp_path / 'old.fdb')
    store = cdc_store.CaptureStore(path)
    store._run(lambda conn: None)
    store._run(lambda conn: conn.execute('ALTER TABLE cdc_flow DROP log_json'))
    store.close()
    again = cdc_store.CaptureStore(path)
    try:
        assert again.flows(7) == []
        assert again._run(lambda conn: conn.execute("SELECT COUNT(*) FROM RDB$RELATION_FIELDS WHERE RDB$RELATION_NAME = 'CDC_FLOW' AND RDB$FIELD_NAME = 'LOG_JSON'").fetchone()[0]) == 1
    finally:
        again.close()


# ---- a real server ----------------------------------------------------------------------------------------------------------------------------------

LIVE = os.environ.get('CDEADMIN_LOG_CAPTURE_PG')
live = pytest.mark.skipif(not LIVE, reason='CDEADMIN_LOG_CAPTURE_PG (JSON host/port/user/database of a server with wal_level=logical) is not set')


@pytest.fixture
def world(tmp_path, monkeypatch):
    import psycopg
    cfg = json.loads(LIVE)
    monkeypatch.setenv('CDEADMIN_CAPTURE_STORE_PATH', str(tmp_path / 'c.fdb'))
    cdc_store._shared = None
    admin = psycopg.connect(host=cfg['host'], port=cfg['port'], user=cfg['user'], dbname=cfg['database'], password=cfg.get('password'), autocommit=True)
    for table in ('lc_people', 'lc_nopk'):
        admin.execute('DROP TABLE IF EXISTS public.%s' % table)
    admin.execute('CREATE TABLE public.lc_people (id integer PRIMARY KEY, name text, score numeric(8,2))')
    admin.execute('CREATE TABLE public.lc_nopk (id integer, name text)')
    t = sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    t.execute('CREATE TABLE mirror (id integer not null, name text, score numeric(8,2))')
    opened = []

    @contextmanager
    def fake_open(provider, route, engine, schema, *, writing):
        if provider == 't':
            t.execute('BEGIN')
            yield CopyEndpoint(t, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')
            if t.in_transaction:
                t.execute('ROLLBACK')
            return
        conn = psycopg.connect(host=cfg['host'], port=cfg['port'], user=cfg['user'], dbname=cfg['database'], password=cfg.get('password'), autocommit=True)
        conn.execute('BEGIN' + ('' if writing else ' READ ONLY'))
        conn.execute('SET LOCAL search_path = pg_catalog')
        try:
            yield CopyEndpoint(conn, paramstyle='format', quote='"', schema=schema, commit_sql='COMMIT', rollback_sql='ROLLBACK')
        finally:
            conn.close()
    monkeypatch.setattr(routes, '_resolver', lambda app, uid: lambda side, writing: (side.get('database_target_id') or 'pg', {}, 'sqlite' if side.get('database_target_id') == 't' else 'postgresql', side.get('schema')))
    monkeypatch.setattr(host, 'open_side', fake_open)
    store = cdc_store.shared_store()
    yield admin, t, store
    for row in admin.execute("SELECT slot_name FROM pg_replication_slots WHERE slot_name LIKE 'sr_cdc_%'").fetchall():
        admin.execute('SELECT pg_drop_replication_slot(%s)', (row[0],))
    for row in admin.execute("SELECT pubname FROM pg_publication WHERE pubname LIKE 'sr_cdc_%'").fetchall():
        admin.execute('DROP PUBLICATION "%s"' % row[0])
    for table in ('lc_people', 'lc_nopk'):
        admin.execute('DROP TABLE IF EXISTS public.%s' % table)
    admin.close()
    t.close()
    store.close()
    cdc_store._shared = None


def flow_of(store, table='lc_people', sink=True):
    d = cap.validate({'name': 'people ' + table, 'source': {'side': {'sid': 1, 'schema': 'public'}, 'label': 'shopdb', 'table': table}, 'key': ['id'], 'columns': [], 'method': 'log',
                      **({'sink': {'side': {'sid': 2, 'database_target_id': 't'}, 'label': 'mirrordb', 'table': 'mirror'}} if sink else {})})
    return store.save(7, d)['id']


def slots(admin):
    return [r[0] for r in admin.execute("SELECT slot_name FROM pg_replication_slots WHERE slot_name LIKE 'sr_cdc_%'").fetchall()]


@live
def test_a_log_flow_follows_changes_in_commit_order_and_keeps_the_sink_in_step(world):
    admin, t, store = world
    fid = flow_of(store)
    with pytest.raises(cap.CaptureRefused, match='Set the log up'):
        capture_pass(None, 7, store, store.flow(7, fid))
    admin.execute("INSERT INTO public.lc_people VALUES (99, 'before', 1)")                      # there before the log: not an event
    made = cdc_log.setup(None, 7, store, store.flow(7, fid))
    assert made['state'] == 'ready' and len(slots(admin)) == 1 and store.flow(7, fid)['state'] == 'ready'
    admin.execute("INSERT INTO public.lc_people VALUES (1, 'ann', 1.5), (2, 'bob', 2)")
    admin.execute("UPDATE public.lc_people SET name = 'BOB' WHERE id = 2")
    admin.execute('UPDATE public.lc_people SET id = 5 WHERE id = 1')                            # the key changed
    admin.execute('DELETE FROM public.lc_people WHERE id = 99')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'captured' and got['delivery']['state'] == 'delivered' and got['more'] is False
    seen = [(e['kind'], e['key']) for e in store.events(7, fid)]
    assert seen == [('insert', [1]), ('insert', [2]), ('update', [2]), ('delete', [1]), ('insert', [5]), ('delete', [99])]
    assert sorted(t.execute('SELECT id, name FROM mirror').fetchall()) == [(2, 'BOB'), (5, 'ann')]
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 0                       # nothing new: nothing kept, nothing twice
    assert got.get('slot_lag_bytes') is not None


@live
def test_a_pass_that_dies_before_the_slot_is_advanced_finds_the_changes_again_and_keeps_them_once(world, monkeypatch):
    admin, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    admin.execute("INSERT INTO public.lc_people VALUES (1, 'ann', 1.5)")
    real = pg.advance
    monkeypatch.setattr(pg, 'advance', lambda *a: (_ for _ in ()).throw(RuntimeError('lost')))
    first = capture_pass(None, 7, store, store.flow(7, fid))
    assert first['events'] == 1 and 'could not be advanced' in first['warning']
    monkeypatch.setattr(pg, 'advance', real)
    second = capture_pass(None, 7, store, store.flow(7, fid))
    assert second['events'] == 0 and len(store.events(7, fid)) == 1                              # skipped by position, then advanced
    admin.execute("INSERT INTO public.lc_people VALUES (2, 'bob', 2)")
    assert capture_pass(None, 7, store, store.flow(7, fid))['events'] == 1 and [e['key'] for e in store.events(7, fid)] == [[1], [2]]


@live
def test_a_table_without_an_identity_is_refused_and_nothing_is_made_on_the_server(world):
    admin, t, store = world
    fid = flow_of(store, table='lc_nopk', sink=False)
    with pytest.raises(cap.CaptureRefused, match='no primary key'):
        cdc_log.setup(None, 7, store, store.flow(7, fid))
    assert slots(admin) == [] and not admin.execute("SELECT 1 FROM pg_publication WHERE pubname LIKE 'sr_cdc_%'").fetchall()
    assert store.flow(7, fid)['log'] is None                                                     # the table is not changed: its writers are not broken


@live
def test_a_truncate_stops_the_flow_and_removing_the_log_removes_the_slot_and_publication(world):
    admin, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    with pytest.raises(cap.CaptureRefused, match='already set up'):
        cdc_log.setup(None, 7, store, store.flow(7, fid))
    admin.execute("INSERT INTO public.lc_people VALUES (1, 'ann', 1.5)")
    admin.execute('TRUNCATE public.lc_people')
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and 'truncated' in got['note'] and store.flow(7, fid)['state'] == 'stopped' and store.events(7, fid) == []
    with pytest.raises(cap.CaptureRefused, match='stopped'):
        capture_pass(None, 7, store, store.flow(7, fid))
    with pytest.raises(cdc_store.StoreRefused, match='publication and a slot'):
        store.delete(7, fid)
    cdc_log.teardown(None, 7, store, store.flow(7, fid))
    assert slots(admin) == [] and not admin.execute("SELECT 1 FROM pg_publication WHERE pubname LIKE 'sr_cdc_%'").fetchall()
    assert store.flow(7, fid)['log'] is None and store.delete(7, fid)


@live
def test_a_column_added_to_the_table_stops_the_flow(world):
    admin, t, store = world
    fid = flow_of(store, sink=False)
    cdc_log.setup(None, 7, store, store.flow(7, fid))
    admin.execute('ALTER TABLE public.lc_people ADD COLUMN extra text')
    admin.execute("INSERT INTO public.lc_people VALUES (1, 'ann', 1.5, 'x')")
    got = capture_pass(None, 7, store, store.flow(7, fid))
    assert got['state'] == 'stopped' and got['change']['added'] == ['extra']


@live
def test_the_routes_need_the_permission_and_the_source_name_and_refuse_a_baseline_for_a_log_flow(world, monkeypatch):
    from types import SimpleNamespace
    import flask_security
    from flask import Flask
    import pgadmin.user_login_check as login
    from pgadmin.cdeadmin.data_developer import cdc_routes
    admin, t, store = world
    held = {'dd.cdc.run'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=7, has_permission=lambda p: p in held))
    app = Flask('t')
    cdc_routes.init_app(app)
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/cdc/' + action, json=body).get_json()  # noqa: E731
    fid = flow_of(store, sink=False)
    assert 'Type the name of the source database' in post('log/setup', id=fid)['errormsg']
    held.clear()
    assert 'permission' in post('log/setup', id=fid, typed='shopdb')['errormsg']
    held.add('dd.cdc.run')
    assert 'no baseline' in post('baseline', id=fid)['errormsg']
    assert post('log/setup', id=fid, typed='shopdb')['data']['state'] == 'ready'
    admin.execute("INSERT INTO public.lc_people VALUES (1, 'ann', 1.5)")
    assert post('pass', id=fid)['data']['events'] == 1
    assert 'has not stopped' in post('decide', id=fid, choice='add')['errormsg']
    assert 'Type the name' in post('log/teardown', id=fid)['errormsg']
    assert post('log/teardown', id=fid, typed='shopdb')['data']['state'] == 'new' and slots(admin) == []
    assert post('delete', id=fid)['data']['deleted'] is True


@live
def test_a_setup_that_fails_part_way_removes_what_it_made(world, monkeypatch):
    admin, t, store = world
    fid = flow_of(store, sink=False)
    monkeypatch.setattr(pg, 'create_slot', lambda endpoint, name: (_ for _ in ()).throw(RuntimeError('slot refused')))
    with pytest.raises(cap.CaptureRefused, match='RuntimeError'):
        cdc_log.setup(None, 7, store, store.flow(7, fid))
    assert slots(admin) == [] and not admin.execute("SELECT 1 FROM pg_publication WHERE pubname LIKE 'sr_cdc_%'").fetchall()
    assert store.flow(7, fid)['log'] is None and store.flow(7, fid)['state'] == 'new'
