"""Rename and move detection with a mapping review (docs/DATA_DEVELOPER.md DD-CMP-03): proposed, never guessed, confirmed per pair."""
import sqlite3

import pytest

from pgadmin.cdeadmin.data_developer import deploy, migration_record as mr, source_control as sc
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint


def obj(kind, path, ddl):
    return {'id': kind + '-' + '.'.join(path), 'kind': kind, 'qualifiedName': '.'.join(path), 'displayName': path[-1], 'native': {'path': path, 'ddl': ddl}}


def world(engine, live_objects, file_objects):
    """``(files, built)``: the repository's files are the layout of ``file_objects``; the database is ``live_objects``."""
    files = {f['path']: f['content'] for f in sc.layout(engine, {'revision': 'a', 'objects': file_objects})['files']}
    files[sc.MANIFEST] = __import__('json').dumps(sc.layout(engine, {'revision': 'a', 'objects': file_objects})['manifest'])
    return files, sc.layout(engine, {'revision': 'b', 'objects': live_objects})


USERS = 'CREATE TABLE users (id integer, name text)'
PEOPLE = 'CREATE TABLE people (id integer, name text)'


def test_a_rename_is_proposed_not_applied_until_confirmed():
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('table', ['people'], PEOPLE)])
    made = sc.plan('sqlite', files, built)
    assert [(s['action'], s['name']) for s in made['steps']] == [('create', 'people'), ('drop', 'users')]                         # unchanged until the person says so
    assert len(made['proposals']) == 1
    p = made['proposals'][0]
    assert p['identical'] and p['from_name'] == 'users' and p['to_name'] == 'people' and p['can_rename'] and p['statements'] == ['ALTER TABLE "users" RENAME TO "people"']
    confirmed = sc.plan('sqlite', files, built, [{'from': p['from'], 'to': p['to']}])
    assert [(s['action'], s['name']) for s in confirmed['steps']] == [('rename', 'users to people')] and confirmed['renames'] == 1 and confirmed['drops'] == 0
    assert confirmed['proposals'] == [] and confirmed['destructive'] == 0 and confirmed['steps'][0]['statement'] == 'ALTER TABLE "users" RENAME TO "people";'


def test_statements_per_engine_and_kind():
    r = sc.rename_statements
    assert r('postgresql', 'table', ['public', 'users'], ['public', 'people']) == ['ALTER TABLE "public"."users" RENAME TO "people"']
    assert r('postgresql', 'table', ['public', 'users'], ['sales', 'users']) == ['ALTER TABLE "public"."users" SET SCHEMA "sales"']
    assert r('postgresql', 'table', ['public', 'users'], ['sales', 'people']) == ['ALTER TABLE "public"."users" RENAME TO "people"', 'ALTER TABLE "public"."people" SET SCHEMA "sales"']
    assert r('postgresql', 'view', ['public', 'v'], ['public', 'w']) == ['ALTER VIEW "public"."v" RENAME TO "w"'] and r('postgresql', 'index', ['public', 'i'], ['public', 'j'])[0].startswith('ALTER INDEX')
    assert r('mysql', 'table', ['users'], ['people']) == ['RENAME TABLE `users` TO `people`'] and r('mariadb', 'view', ['v'], ['w']) == ['RENAME TABLE `v` TO `w`']
    assert r('duckdb', 'table', ['users'], ['people']) == ['ALTER TABLE "users" RENAME TO "people"']
    assert r('firebird', 'table', ['USERS'], ['PEOPLE']) == [] and r('sqlite', 'view', ['v'], ['w']) == [] and r('sqlite', 'table', ['a'], ['b', 'c']) == []
    assert r('postgresql', 'table', ['public', 'we"ird'], ['public', 'x']) == ['ALTER TABLE "public"."we""ird" RENAME TO "x"']             # identifiers are quoted, quotes doubled


def test_a_similar_definition_is_a_rename_plus_a_review_and_a_dissimilar_one_is_not_proposed():
    near = 'CREATE TABLE people (id integer, name text, born date)'
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('table', ['people'], near)])
    p = sc.plan('sqlite', files, built)['proposals']
    assert len(p) == 1 and not p[0]['identical'] and 0.8 <= p[0]['similarity'] < 1 and 'alike' in p[0]['basis']
    made = sc.plan('sqlite', files, built, [{'from': p[0]['from'], 'to': p[0]['to']}])
    assert [s['action'] for s in made['steps']] == ['rename', 'review'] and made['review'] == 1 and 'born date' in made['steps'][1]['statement']
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('table', ['orders'], 'CREATE TABLE orders (total numeric, placed timestamp, customer_ref text, note text)')])
    assert sc.plan('sqlite', files, built)['proposals'] == []
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('view', ['people'], 'CREATE VIEW people AS SELECT id, name FROM users')])
    assert sc.plan('sqlite', files, built)['proposals'] == []                                                                       # never across kinds


def test_each_object_is_proposed_once_and_the_best_pair_wins():
    live = [obj('table', ['a'], 'CREATE TABLE a (x integer, y integer)'), obj('table', ['b'], 'CREATE TABLE b (x integer, y integer, z text)')]
    want = [obj('table', ['c'], 'CREATE TABLE c (x integer, y integer, z text)')]
    files, built = world('sqlite', live, want)
    p = sc.plan('sqlite', files, built)['proposals']
    assert [(x['from_name'], x['to_name']) for x in p] == [('b', 'c')]


def test_a_confirmation_that_does_not_fit_is_refused():
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('table', ['people'], PEOPLE)])
    ok = sc.plan('sqlite', files, built)['proposals'][0]
    for pair, text in (({'from': 'nope', 'to': ok['to']}, 'not a drop and a create'), ({'from': ok['from'], 'to': 'nope'}, 'not a drop and a create')):
        with pytest.raises(sc.SourceControlRefused, match=text):
            sc.plan('sqlite', files, built, [pair])
    f2, b2 = world('firebird', [obj('table', ['USERS'], 'CREATE TABLE USERS (ID integer)')], [obj('table', ['PEOPLE'], 'CREATE TABLE PEOPLE (ID integer)')])
    q = sc.plan('firebird', f2, b2)['proposals'][0]
    assert not q['can_rename'] and 'stays a drop and a create' in q['note']
    with pytest.raises(sc.SourceControlRefused, match='does not write a rename'):
        sc.plan('firebird', f2, b2, [{'from': q['from'], 'to': q['to']}])
    f3, b3 = world('sqlite', [obj('table', ['users'], USERS)], [obj('view', ['people'], 'CREATE VIEW people AS SELECT 1')])
    with pytest.raises(sc.SourceControlRefused, match='same kind'):
        sc.plan('sqlite', f3, b3, [{'from': 'structure/_/table/users.sql', 'to': 'structure/_/view/people.sql'}])


def test_a_confirmed_rename_runs_for_real_and_a_script_carries_it(tmp_path):
    files, built = world('sqlite', [obj('table', ['users'], USERS)], [obj('table', ['people'], PEOPLE)])
    p = sc.plan('sqlite', files, built)['proposals'][0]
    made = sc.plan('sqlite', files, built, [{'from': p['from'], 'to': p['to']}])
    steps = deploy.check_plan(made, False, [], 'Shop', 'Shop')                                    # a rename runs without the drops being asked for
    assert [s['action'] for s in steps] == ['rename'] and deploy.snapshot_of(steps, built) == {p['from']: built['files'][0]['content']}
    conn = sqlite3.connect(str(tmp_path / 'x.db'), isolation_level=None)
    conn.execute('CREATE TABLE users (id integer, name text)')
    conn.execute("INSERT INTO users VALUES (1, 'Ann')")
    conn.execute('BEGIN')
    ran = deploy.execute(CopyEndpoint(conn, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK'), steps, True)
    assert ran['outcome'] == 'ok' and conn.execute('SELECT name FROM people').fetchall() == [('Ann',)]                       # the rows came with it
    text = sc.script('sqlite', 'rename', made)
    assert '-- Step 1: RENAME table users to people' in text and '1 to rename' in text
    parsed = mr.parse_script(text)
    assert [(s['action'], s['statement']) for s in parsed] == [('rename', 'ALTER TABLE "users" RENAME TO "people";')]
