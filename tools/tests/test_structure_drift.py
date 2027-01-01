"""Structure drift against the recorded migrations (docs/DATA_DEVELOPER.md DD-GIT-05, second reading): the database against the structure the latest applied script was written for."""
import sqlite3

import pytest

from pgadmin.cdeadmin.data_developer import source_control as sc, source_routes
from test_migration_record import MADE, STEPS, make

PEOPLE = 'CREATE TABLE people (id integer, name text)'


def snapshot(conn):
    rows = conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    return {'revision': 'x', 'engine': 'sqlite', 'objects': [{'id': 'table-' + n, 'kind': 'table', 'qualifiedName': n, 'displayName': n, 'native': {'path': [n], 'ddl': ddl}} for n, ddl in rows]}


def files_for(repo, *definitions):
    scratch = sqlite3.connect(':memory:')
    for d in definitions:
        scratch.execute(d)
    sc.write_structure(repo, sc.layout('sqlite', snapshot(scratch)))
    scratch.close()
    return sc.commit(repo, 'structure', 'ann')


def test_a_database_is_compared_with_the_structure_its_latest_script_was_written_for(tmp_path, monkeypatch):
    held = {'dd.source.write', 'dd.deploy.production'}
    post, conn, repo = make(tmp_path, monkeypatch, held)
    conn.execute('DROP TABLE old')
    monkeypatch.setattr(source_routes, 'capture_snapshot', lambda app, uid, side: ('sqlite', snapshot(conn), []))
    side = {'sid': 1}
    ask = dict(repository='shop', side=side, label='Shop', typed='Shop')
    asked = lambda **more: post('migrations/drift', repository='shop', side=side, **more).get_json()  # noqa: E731
    assert 'no migration record' in asked()['errormsg']                                                  # nothing applied: nothing to compare with
    files_for(repo, PEOPLE)
    sc.write_migration(repo, 'people', sc.script('sqlite', 'people', {**MADE, 'steps': [{**STEPS[0], 'statement': PEOPLE + ';', 'name': 'people'}], 'drops': 0, 'destructive': 0}))
    # the script is not committed yet, so Studio does not know which structure it was written for
    ran = post('migrations/apply', **ask).get_json()
    assert ran['data']['outcome'] == 'ok'
    assert 'not committed' in asked()['errormsg']
    sc.commit(repo, 'the script', 'ann', 'migrations')
    clean = asked()['data']
    assert clean['basis']['number'] == 1 and clean['basis']['file'] == '0001_people.sql' and clean['drifted'] is False and clean['changed_total'] == 0 and clean['only_in_database_total'] == 0   # Studio's own record is not drift
    assert clean['unmigrated'] == {'added': 0, 'removed': 0, 'changed': 0} and clean['changed_since'] == []
    conn.execute('ALTER TABLE people ADD COLUMN age integer')                                              # someone changes the database behind Studio's back
    conn.execute('CREATE TABLE extra (n integer)')
    drift = asked()['data']
    assert drift['drifted'] is True and [c['name'] for c in drift['changed']] == ['people'] and [o['name'] for o in drift['only_in_database']] == ['extra']
    shown = asked(path=drift['changed'][0]['path'])['data']
    assert '+' in shown['difference'] and 'age' in shown['difference']
    files_for(repo, PEOPLE, 'CREATE TABLE later (n integer)')                                             # the files move on without a script
    assert asked()['data']['unmigrated'] == {'added': 1, 'removed': 0, 'changed': 0}
    (repo / 'migrations' / '0001_people.sql').write_text('-- edited\n', encoding='utf-8')                  # a script edited after it ran
    assert 'No migration is recorded as applied' in asked()['errormsg']                                     # a changed script no longer counts as applied, so nothing is claimed
