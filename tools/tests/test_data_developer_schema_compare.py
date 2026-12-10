"""The host side of Schema Comparison on real SQLite and DuckDB catalog captures: snapshot objects, statements for review and the drift check."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for place in (ROOT / 'web', ROOT / 'tools' / 'tests'):
    if str(place) not in sys.path:
        sys.path.insert(0, str(place))

from pgadmin.cdeadmin.data_developer import schema_compare as sc  # noqa: E402
from test_masked_copy_host import Place  # noqa: E402


def host_for(places):
    def capture(side):
        place = places[side['sid']]
        found = place.provider.capture_catalog(place.route, include_system=False)
        return place.engine, found['resources'], found.get('complete', True) is not False
    return sc.SchemaCompare(capture)


@pytest.fixture(params=['sqlite', 'duckdb'])
def world(request, tmp_path):
    a, b = Place(request.param, tmp_path, 'left'), Place(request.param, tmp_path, 'right')
    for place in (a, b):
        place.sql('CREATE TABLE parent (id INTEGER PRIMARY KEY, name VARCHAR NOT NULL)')
    a.sql('ALTER TABLE parent ADD COLUMN extra VARCHAR')
    a.sql('CREATE TABLE child (id INTEGER, pid INTEGER)')
    a.sql('CREATE INDEX ix ON child(pid)')
    host = host_for({1: a, 2: b})
    yield request.param, host, a, b
    a.close()
    b.close()


def by_name(answer):
    return {(o['kind'], o['qualifiedName'].split('.', 1)[-1] if o['qualifiedName'].startswith('main.') else o['qualifiedName']): o
            for o in answer['value']['objects']}


def test_two_databases_with_different_names_line_up_and_hold_only_schema_objects(world):
    engine, host, _a, _b = world
    left, right = by_name(host.capture({'sid': 1})), by_name(host.capture({'sid': 2}))
    assert set(right) <= set(left)
    assert {('table', 'child'), ('index', 'child.ix'), ('column', 'parent.extra')} <= set(left) - set(right)
    assert not {kind for kind, _name in left} & {'database', 'pragma', 'native-function', 'extension', 'compile-option', 'native-collation'}
    # The same declaration in two databases compares equal: nothing in the compared facts names the file or its object numbers.
    assert left[('column', 'parent.id')]['normalized'] == right[('column', 'parent.id')]['normalized']
    assert left[('table', 'parent')]['normalized'] != right[('table', 'parent')]['normalized']
    assert left[('column', 'parent.id')]['parentId'] == left[('table', 'parent')]['id']
    assert all(o['nativeId'] is None for o in left.values())


def test_the_revision_is_stable_until_the_target_changes(world):
    _engine, host, _a, b = world
    first = host.capture({'sid': 2})['value']['revision']
    assert host.check_target({'sid': 2}, first)['unchanged'] is True
    b.sql('CREATE TABLE later (x INTEGER)')
    again = host.check_target({'sid': 2}, first)
    assert again['unchanged'] is False and again['revision'] != first


def test_statements_are_written_for_review_and_run_on_the_target(world):
    engine, host, a, b = world
    left = by_name(host.capture({'sid': 1}))
    operations = [('column', 'parent.extra', True), ('table', 'child', False), ('index', 'child.ix', False)]
    for kind, name, parent_there in operations:
        obj = left[(kind, name)]
        written = sc.render(engine, {'action': 'create', 'kind': kind, 'qualifiedName': obj['qualifiedName']}, obj,
                            parent_in_target=parent_there, source_engine=engine)
        assert written['executable'] is True
        b.sql(written['nativeStatement'])
    assert b.sql('SELECT extra FROM parent') == [] and b.sql('SELECT pid FROM child') == []
    for kind, name in (('index', 'child.ix'), ('table', 'child')):
        obj = left[(kind, name)]
        dropped = sc.render(engine, {'action': 'drop', 'kind': kind, 'qualifiedName': obj['qualifiedName']}, obj)
        assert dropped['warnings'] and dropped['executable']
        b.sql(dropped['nativeStatement'])


def test_what_cannot_be_written_faithfully_is_a_comment_that_says_why():
    column = {'native': {'path': ['t', 'c'], 'catalog_metadata': {'data_type': 'INTEGER', 'nullable': False, 'default': None}}}
    inside = sc.render('sqlite', {'action': 'create', 'kind': 'column', 'qualifiedName': 't.c'}, column)
    assert inside['executable'] is False and inside['nativeStatement'].startswith('-- ')
    added = sc.render('mysql', {'action': 'create', 'kind': 'column', 'qualifiedName': 't.c'}, column, parent_in_target=True)
    assert added['nativeStatement'] == 'ALTER TABLE `t` ADD COLUMN `c` INTEGER NOT NULL;' and added['warnings']
    changed = sc.render('postgresql', {'action': 'alter', 'kind': 'table', 'qualifiedName': 's.t'},
                        {'native': {'ddl': 'CREATE TABLE s.t (\n a int\n)', 'path': ['s', 't']}})
    assert changed['executable'] is False and all(line.startswith('--') for line in changed['nativeStatement'].splitlines())
    other = sc.render('postgresql', {'action': 'create', 'kind': 'table', 'qualifiedName': 't'},
                      {'native': {'ddl': 'CREATE TABLE t (a TINYINT)', 'path': ['t']}}, source_engine='mysql')
    assert other['executable'] is False
    assert 'Converting between engines is not built' in other['nativeStatement']
    assert sc.render('mysql', {'action': 'drop', 'kind': 'index', 'qualifiedName': 't.i'}, {'native': {'path': ['t', 'i']}})[
        'nativeStatement'] == 'DROP INDEX `i` ON `t`;'
    # A name with a dot or a quote stays one quoted name.
    odd = sc.render('sqlite', {'action': 'drop', 'kind': 'table', 'qualifiedName': 'a.b"c'}, {'native': {'path': ['a.b"c']}})
    assert odd['nativeStatement'] == 'DROP TABLE "a.b""c";'
    with pytest.raises(sc.SchemaCompareRefused):
        sc.render('oracle', {'action': 'drop', 'kind': 'table', 'qualifiedName': 't'})
    with pytest.raises(sc.SchemaCompareRefused):
        sc.render('sqlite', {'action': 'run', 'kind': 'table', 'qualifiedName': 't'})


def test_nothing_that_looks_like_a_credential_is_passed_on():
    value, _warnings, _state, _version = sc.snapshot([{
        'resource_id': 'r1', 'resource_kind': 'foreign-server', 'display_path': ['f'], 'display_name': 'f',
        'native': {'options': {'password': 'hunter2', 'host': 'h'}, 'api_secret': 'x'}}], 'postgresql')
    assert 'hunter2' not in str(value) and 'api_secret' not in str(value) and value['objects'][0]['native']['options'] == {'host': 'h'}
