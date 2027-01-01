"""Resumable, chunked transfers with progress (docs/DATA_DEVELOPER.md DD-IO-04): keyset paging, checkpoints, unknown chunks, and real SQLite-to-SQLite runs through the routes."""
import datetime as dt
import sqlite3
import uuid
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import move_resume as mr, move_routes, move_transfer as mt, transfer_store as ts
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint
from pgadmin.cdeadmin.data_developer.host import catalog


class Auto(CopyEndpoint):
    """A SQLite endpoint that begins a transaction on first use, as the server drivers do."""

    def cursor(self):
        if not self.connection.in_transaction:
            self.connection.execute('BEGIN')
        return super().cursor()


def endpoint(conn):
    return Auto(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK')


def test_key_values_survive_the_checkpoint_and_the_paging_condition_is_lexicographic():
    for value in (5, Decimal('1.50'), 'a b', dt.date(2020, 1, 2), dt.datetime(2020, 1, 2, 3, 4, 5), dt.time(1, 2), uuid.UUID(int=7), 2.5, True):
        assert mr.decode_key(mr.encode_key(value)) == value
    with pytest.raises(mr.ResumeRefused, match='cannot be paged'):
        mr.encode_key(b'x')
    ep = endpoint(sqlite3.connect(':memory:', isolation_level=None))
    assert mr.key_condition(ep, ['a'], None) == ('', [])
    where, params = mr.key_condition(ep, ['a', 'b'], [mr.encode_key(1), mr.encode_key('x')])
    assert where == ' WHERE ("a" > ?) OR ("a" = ? AND "b" > ?)' and params == [1, 1, 'x']
    assert mr.chunk_sql('sqlite', ep, 't', ['a', 'b'], ['a'], None, 10)[0] == 'SELECT "a", "b" FROM "t" ORDER BY "a" LIMIT 10'
    assert mr.chunk_sql('firebird', ep, 't', ['a'], ['a'], None, 10)[0] == 'SELECT FIRST 10 "a" FROM "t" ORDER BY "a"'


def test_a_key_that_is_null_repeats_or_cannot_be_paged_on_is_refused():
    c = sqlite3.connect(':memory:', isolation_level=None)
    c.execute('CREATE TABLE t (id integer, name text, tag text, blob_ blob)')
    c.executemany('INSERT INTO t VALUES (?,?,?,?)', [(1, 'a', None, b'x'), (2, 'a', 'z', b'y'), (3, 'b', 'z', b'y')])
    ep = endpoint(c)
    cols = [{'name': 'id', 'type': 'integer'}, {'name': 'name', 'type': 'text'}, {'name': 'tag', 'type': 'text'}, {'name': 'blob_', 'type': 'blob'}]
    assert mr.check_key(ep, 't', cols, ['id']) == ['id'] and mr.check_key(ep, 't', cols, ['name', 'id']) == ['name', 'id']
    for key, why in ((['name'], 'repeats in 1'), (['tag'], 'NULL'), (['blob_'], 'cannot be paged'), (['nope'], 'no column'), ([], 'choose'), (['id', 'id'], 'choose'), ('id', 'choose')):
        with pytest.raises(mr.ResumeRefused, match=why):
            mr.check_key(ep, 't', cols, key)


@pytest.fixture
def world(tmp_path, monkeypatch):
    held = {'dd.move.transfer'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    user = SimpleNamespace(username='ann', id=1, has_permission=lambda p: p in held)
    monkeypatch.setattr(flask_security, 'current_user', user)
    monkeypatch.setenv('CDEADMIN_TRANSFER_STORE_PATH', str(tmp_path / 'transfers.fdb'))
    s, t = sqlite3.connect(str(tmp_path / 's.db'), isolation_level=None), sqlite3.connect(str(tmp_path / 't.db'), isolation_level=None)
    s.execute('CREATE TABLE people (id integer not null, name varchar(20), price numeric(8,2))')
    s.executemany('INSERT INTO people VALUES (?,?,?)', [(i, "n'%d" % i, i / 4) for i in range(1, 251)])
    s.execute('CREATE TABLE pets (code varchar(5), n integer)')
    s.executemany('INSERT INTO pets VALUES (?,?)', [('c%03d' % i, i) for i in range(30)])
    sep, tep = endpoint(s), endpoint(t)

    @contextmanager
    def opened(app, uid, data, writing):
        known = {i['table']: i for i in catalog(sep, 'sqlite', None)}
        have = {i['table']: i for i in catalog(tep, 'sqlite', None)}
        tep.end('rollback')
        plans = [mt.plan_table(x, known[x]['columns'], 'sqlite', have[x]['columns'] if x in have else None, {str(k): v for k, v in (data.get('types') or {}).items()}, data.get('append') is True) for x in data['tables']]
        try:
            yield 'sqlite', 'sqlite', sep, tep, plans, sum(sep_count(x) for x in data['tables'])
        finally:
            for c in (s, t):
                if c.in_transaction:
                    c.execute('ROLLBACK')                                                              # whatever was not committed is gone, as when a connection closes

    def sep_count(name):
        return s.execute('SELECT COUNT(*) FROM "%s"' % name).fetchone()[0]
    monkeypatch.setattr(move_routes, 'open_transfer', opened)
    app = Flask('t')
    move_routes.init_app(app)
    post = lambda what, **b: app.test_client().post('/cdeadmin/data_developer/move/resumable/' + what, json=b)  # noqa: E731
    yield post, held, s, t, user
    ts.shared_store().close()
    s.close()
    t.close()


BASE = dict(source={'sid': 1}, target={'sid': 2}, label='T', typed='T')


def start(post, **more):
    got = post('start', **{**BASE, 'tables': ['people', 'pets'], 'keys': {'people': ['id'], 'pets': ['code']}, 'chunk': 100, **more})
    return got.get_json()


def test_a_transfer_is_started_then_copied_in_chunks_with_progress_and_ends_counted(world):
    post, held, s, t, _u = world
    began = start(post)['data']
    assert began['rows'] == 0 and began['total'] == 280 and began['status'] == 'in_progress' and began['created'] == ['people', 'pets'] and 'Nothing has been copied' in began['note']
    assert t.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('people','pets')").fetchone()[0] == 2 and t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == 0
    seen = []
    for _ in range(20):
        got = post('step', id=began['id'], budget=0).get_json()['data']                                # a budget of nothing: one chunk a call
        seen.append(got['rows'])
        if got['status'] == 'done':
            break
    assert seen[:3] == [100, 200, 250] and got['status'] == 'done' and got['percent'] == 100 and 'counts match' in got['note']
    assert seen == sorted(seen) and t.execute('SELECT COUNT(*), MIN(id), MAX(id) FROM people').fetchone() == (250, 1, 250) and t.execute('SELECT COUNT(*) FROM pets').fetchone()[0] == 30
    assert t.execute("SELECT name FROM people WHERE id = 7").fetchone()[0] == "n'7"
    assert 'Nothing was run' in post('step', id=began['id']).get_json()['data']['note']                   # a finished transfer is not run again
    assert [j['status'] for j in post('jobs').get_json()['data']['items']] == ['done']


def test_a_stopped_transfer_carries_on_from_the_last_committed_chunk(world):
    post, held, s, t, _u = world
    job = start(post)['data']['id']
    post('step', id=job, budget=0)
    ts.shared_store().close()                                                                              # the whole process goes away: only the store and the target remain
    assert t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == 100
    again = post('jobs', id=job).get_json()['data']
    assert again['rows'] == 100 and again['status'] == 'in_progress'
    done = post('step', id=job, budget=20).get_json()['data']
    assert done['status'] == 'done' and t.execute('SELECT COUNT(*), COUNT(DISTINCT id) FROM people').fetchone() == (250, 250)


def test_a_failed_chunk_is_rolled_back_and_the_transfer_carries_on_when_asked(world):
    post, held, s, t, _u = world
    job = start(post, tables=['people'], keys={'people': ['id']})['data']['id']
    t.execute('CREATE TRIGGER no150 BEFORE INSERT ON people WHEN NEW.id = 150 BEGIN SELECT RAISE(ABORT, \'no\'); END')
    got = post('step', id=job, budget=20).get_json()['data']
    assert got['status'] == 'failed' and got['rows'] == 100 and 'rolled back' in got['note'] and got['tables'][0]['error']['stage'] == 'write' and got['tables'][0]['pending'] is None
    assert t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == 100                                   # nothing of the failed chunk was kept
    t.execute('DROP TRIGGER no150')
    done = post('step', id=job, budget=20).get_json()['data']
    assert done['status'] == 'done' and t.execute('SELECT COUNT(*), COUNT(DISTINCT id) FROM people').fetchone() == (250, 250)


@pytest.mark.parametrize('really', [True, False])
def test_an_unconfirmed_commit_is_unknown_and_is_settled_only_as_the_count_allows(world, monkeypatch, really):
    post, held, s, t, _u = world
    job = start(post, tables=['people'], keys={'people': ['id']})['data']['id']
    post('step', id=job, budget=0)
    real, calls = Auto.end, {'n': 0}

    def end(self, action):
        if action == 'commit' and self.connection is t:
            calls['n'] += 1
            if calls['n'] == 1:
                if really:
                    real(self, 'commit')                                                                   # it happened, but no answer came
                raise RuntimeError('link lost')
        return real(self, action)
    monkeypatch.setattr(Auto, 'end', end)
    stopped = post('step', id=job, budget=20).get_json()['data']
    assert stopped['status'] == 'unknown' and stopped['tables'][0]['pending'] == 100 and 'Studio has not retried' in stopped['note']
    monkeypatch.setattr(Auto, 'end', real)
    assert 'Nothing was run' in post('step', id=job).get_json()['data']['note']                            # nothing after it is written
    assert t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == (200 if really else 100)
    look = post('settle', id=job, table='people').get_json()['data']['evidence']
    assert look['matches'] == ('applied' if really else 'not_applied') and look['if_applied'] == 200 and look['if_not_applied'] == 100
    wrong = 'not_applied' if really else 'applied'
    refused = post('settle', id=job, table='people', decision=wrong).get_json()
    assert 'will not settle' in refused['errormsg'] and post('jobs', id=job).get_json()['data']['status'] == 'unknown'
    held.clear()
    assert post('settle', id=job, table='people', decision='applied').status_code == 403
    held.add('dd.move.transfer')
    settled = post('settle', id=job, table='people', decision='applied' if really else 'not_applied').get_json()['data']
    assert settled['evidence']['settled'] and settled['status'] == 'in_progress'
    done = post('step', id=job, budget=20).get_json()['data']
    assert done['status'] == 'done' and t.execute('SELECT COUNT(*), COUNT(DISTINCT id) FROM people').fetchone() == (250, 250)


def test_a_chunk_left_pending_by_a_call_that_went_away_is_unknown(world):
    post, held, s, t, user = world
    job = start(post, tables=['people'], keys={'people': ['id']})['data']['id']
    store = ts.shared_store()
    found = store.get(1, job)
    found['state']['tables'][0]['pending'] = {'rows': 100, 'last': [mr.encode_key(100)]}
    store.save(1, job, found['state'], 'in_progress')
    got = post('step', id=job).get_json()['data']
    assert got['status'] == 'unknown' and got['tables'][0]['error']['error_type'] == 'ChunkNotSettled' and t.execute('SELECT COUNT(*) FROM people').fetchone()[0] == 0


def test_the_checks_before_anything_is_written_and_who_may_do_what(world):
    post, held, s, t, user = world
    assert 'Type the name' in start(post, typed='x')['errormsg']
    s.execute('INSERT INTO pets VALUES (?, ?)', ('c001', 99))
    assert 'repeats in 1' in post('start', **BASE, tables=['pets'], keys={'pets': ['code']}).get_json()['errormsg']
    assert 'choose one' in post('start', **BASE, tables=['pets'], keys={}).get_json()['errormsg']
    assert 'between 1 and' in post('start', **BASE, tables=['people'], keys={'people': ['id']}, chunk=10 ** 9).get_json()['errormsg']
    assert t.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0] == 0           # a refused start created nothing
    held.clear()
    assert start(post).get('errormsg', '').startswith('You do not have') and post('step', id='x').status_code == 403
    held.add('dd.move.transfer')
    job = start(post, tables=['people'], keys={'people': ['id']})['data']['id']
    user.id = 2                                                                                            # another person's transfer is not found
    assert 'not one of yours' in post('step', id=job).get_json()['errormsg'] and post('jobs').get_json()['data']['items'] == []
    user.id = 1
    store = ts.shared_store()
    store.claim(1, job)
    assert 'already working' in post('step', id=job).get_json()['errormsg'] and 'Wait for it' in post('abandon', id=job).get_json()['errormsg']
    store.save(1, job, store.get(1, job)['state'], 'in_progress', release=True)
    gone = post('abandon', id=job).get_json()['data']
    assert 'removed nothing' in gone['note'] and 'abandoned' in post('step', id=job).get_json()['errormsg'] and t.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'people'").fetchone()[0] == 1
