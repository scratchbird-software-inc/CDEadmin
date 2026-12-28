"""Column renames with a mapping review (docs/DATA_DEVELOPER.md DD-CMP-03, second half): proposed inside tables both sides have, confirmed per pair, written as RENAME COLUMN."""
import sqlite3

import pytest

from pgadmin.cdeadmin.data_developer import deploy, migration_record as mr, source_control as sc
from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint
from test_rename_detection import obj, world


def test_the_columns_of_a_definition_are_read_without_the_constraints():
    pg = '''CREATE TABLE "public"."t" (
      id integer NOT NULL,
      "Full Name" character varying(40) DEFAULT 'a,b',
      price numeric(10,2),
      CONSTRAINT t_pk PRIMARY KEY (id),
      UNIQUE (price)
    )'''
    cols = sc.table_columns(pg)
    assert [c['name'] for c in cols] == ['id', 'Full Name', 'price'] and cols[1]['type'] == 'character varying(40)' and cols[2]['type'] == 'numeric(10,2)'
    my = 'CREATE TABLE `t` (\n  `id` int NOT NULL AUTO_INCREMENT,\n  `n` varchar(20) DEFAULT NULL,\n  PRIMARY KEY (`id`),\n  KEY `k` (`n`)\n) ENGINE=InnoDB'
    assert [(c['name'], c['type']) for c in sc.table_columns(my)] == [('id', 'int'), ('n', 'varchar(20)')] and sc.table_columns('CREATE VIEW v AS SELECT 1') == []


OLD = 'CREATE TABLE people (id integer NOT NULL, name text, born date)'
NEW = 'CREATE TABLE people (id integer NOT NULL, full_name text, born date)'


def test_a_renamed_column_is_proposed_then_written_when_confirmed_and_is_the_whole_difference():
    files, built = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], NEW)])
    plain = sc.plan('sqlite', files, built)
    assert [s['action'] for s in plain['steps']] == ['review'] and len(plain['proposals']) == 1                               # nothing is assumed
    p = plain['proposals'][0]
    assert p['kind'] == 'column' and p['from_name'] == 'people.name' and p['to_name'] == 'full_name' and p['identical'] and p['statements'] == ['ALTER TABLE "people" RENAME COLUMN "name" TO "full_name"']
    confirmed = sc.plan('sqlite', files, built, [{'from': p['from'], 'to': p['to']}])
    assert [(s['action'], s['kind'], s['name']) for s in confirmed['steps']] == [('rename', 'column', 'people.name to full_name')] and confirmed['review'] == 0 and confirmed['renames'] == 1
    step = confirmed['steps'][0]
    assert step['statement'] == 'ALTER TABLE "people" RENAME COLUMN "name" TO "full_name";' and step['from_path'].endswith('people.sql') and step['destructive'] is False and confirmed['proposals'] == []
    text = sc.script('sqlite', 'rename', confirmed)
    assert '-- Step 1: RENAME column people.name to full_name' in text and [s['action'] for s in mr.parse_script(text)] == ['rename']                # the script reads back for running


def test_other_differences_stay_a_review_after_the_rename_and_a_different_type_is_not_proposed():
    more = 'CREATE TABLE people (id integer NOT NULL, full_name text, born date, extra text)'
    files, built = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], more)])
    p = sc.plan('sqlite', files, built)['proposals']
    assert [(x['from_name'], x['to_name']) for x in p] == [('people.name', 'full_name')] or [(x['from_name'], x['to_name']) for x in p] == [('people.name', 'extra')]
    pick = next(x for x in p if x['to_name'] == 'full_name') if any(x['to_name'] == 'full_name' for x in p) else p[0]
    after = sc.plan('sqlite', files, built, [{'from': pick['from'], 'to': pick['to']}])
    assert [s['action'] for s in after['steps']] == ['rename', 'review'] and 'After the column renames' in after['steps'][1]['note']
    retyped = 'CREATE TABLE people (id integer NOT NULL, full_name integer, born date)'
    f2, b2 = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], retyped)])
    assert sc.plan('sqlite', f2, b2)['proposals'] == []                                                                         # same position, different type: not the same column
    loose = 'CREATE TABLE people (id integer NOT NULL, full_name text NOT NULL, born date)'
    f3, b3 = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], loose)])
    q = sc.plan('sqlite', f3, b3)['proposals'][0]
    assert q['identical'] is False and q['similarity'] == 0.85 and 'other settings differ' in q['basis']                          # same type, other settings differ: proposed with less confidence
    fixed = sc.plan('sqlite', f3, b3, [{'from': q['from'], 'to': q['to']}])
    assert [s['action'] for s in fixed['steps']] == ['rename', 'review']                                                         # NOT NULL still differs


def test_a_confirmed_pair_must_be_one_the_plan_proposes_and_each_engine_has_its_statement():
    files, built = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], NEW)])
    path = next(iter(p for p in files if p.endswith('people.sql')))
    for pair in ({'from': path + '#born', 'to': path + '#full_name'}, {'from': path + '#name', 'to': path + '#born'}, {'from': path + '#name', 'to': 'other.sql#full_name'}):
        with pytest.raises(sc.SourceControlRefused, match='column rename'):
            sc.plan('sqlite', files, built, [pair])
    item = {'name': 'public.people', 'parts': ['public', 'people']}
    assert sc.column_statement('postgresql', item, 'name', 'full') == 'ALTER TABLE "public"."people" RENAME COLUMN "name" TO "full"'
    assert sc.column_statement('mysql', {'name': 'people', 'parts': ['people']}, 'a', 'b') == 'ALTER TABLE `people` RENAME COLUMN `a` TO `b`'
    assert sc.column_statement('firebird', {'name': 'P', 'parts': ['P']}, 'A', 'B') == 'ALTER TABLE "P" ALTER COLUMN "A" TO "B"'
    pg_old, pg_new = 'CREATE TABLE people (\n  id integer NOT NULL,\n  name text,\n  CONSTRAINT p PRIMARY KEY (id)\n)', 'CREATE TABLE people (\n  id integer NOT NULL,\n  full_name text,\n  CONSTRAINT p PRIMARY KEY (id)\n)'
    f, b = world('postgresql', [obj('table', ['public', 'people'], pg_old)], [obj('table', ['public', 'people'], pg_new)])
    made = sc.plan('postgresql', f, b)
    assert made['proposals'][0]['statements'] == ['ALTER TABLE "public"."people" RENAME COLUMN "name" TO "full_name"']
    both = sc.plan('postgresql', f, b, [{'from': made['proposals'][0]['from'], 'to': made['proposals'][0]['to']}])
    assert [s['action'] for s in both['steps']] == ['rename']
    for engine, pt in (('mysql', ['people']), ('mariadb', ['people']), ('duckdb', ['main', 'people']), ('firebird', ['PEOPLE'])):
        ob, nb = pg_old.replace('"', ''), pg_new
        fl, bl = world(engine, [obj('table', pt, ob)], [obj('table', pt, nb)])
        assert sc.plan(engine, fl, bl)['proposals'][0]['can_rename'] is True


def test_the_rename_runs_on_a_real_database_and_keeps_the_data(tmp_path):
    files, built = world('sqlite', [obj('table', ['people'], OLD)], [obj('table', ['people'], NEW)])
    p = sc.plan('sqlite', files, built)['proposals'][0]
    made = sc.plan('sqlite', files, built, [{'from': p['from'], 'to': p['to']}])
    db = sqlite3.connect(str(tmp_path / 'x.db'), isolation_level=None)
    db.execute(OLD)
    db.execute("INSERT INTO people VALUES (1, 'ann', '2000-01-01')")
    db.execute('BEGIN')
    done = deploy.execute(CopyEndpoint(db, paramstyle='qmark', quote='"', commit_sql='COMMIT', rollback_sql='ROLLBACK'), deploy.check_plan(made, False, [], 'x', 'x'), True)
    assert done['outcome'] == 'ok' and db.execute('SELECT id, full_name, born FROM people').fetchall() == [(1, 'ann', '2000-01-01')]
    db.close()
