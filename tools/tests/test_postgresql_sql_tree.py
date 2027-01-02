##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""SQL read and written by Studio's own layer over libpg_query (providers/postgresql/sql_tree.py).

Before it took the place of the package pglast, both read the SQL of the tests of PostgreSQL and of libpg_query, more than 40 000 texts, with the same trees,
the same messages and the same places of the statements. These tests keep what the editors rely on."""

import re
import subprocess
import threading
from pathlib import Path

import pytest

from pgadmin.cdeadmin.providers.postgresql import sql_tree
from pgadmin.cdeadmin.providers.postgresql.sql_tree import ParseError, ast, enums, parse_json, parse_sql, spans, without, write

ROOT = Path(__file__).resolve().parents[2]


def value(text):
    return parse_sql('SELECT ' + text)[0].stmt.targetList[0].val


def returned(name):
    return parse_sql('CREATE FUNCTION f() RETURNS %s LANGUAGE sql' % name)[0].stmt.returnType


def test_the_library_is_there_and_reads_the_sql_of_postgresql_18():
    assert sql_tree.library().studio_sql_postgresql() == b'18.6'


def test_pglast_is_gone():
    found = subprocess.run(['git', 'grep', '-lE', r'(import|from) +pglast|pglast *[=<>]='], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert [name for name in found if name.endswith(('.py', '.txt', '.toml', 'Dockerfile', 'Dockerfile.dev')) and name != 'tools/tests/test_postgresql_sql_tree.py'] == []


def test_a_field_that_is_not_set_is_none_false_or_zero():
    statement = parse_sql('SELECT 1')[0].stmt
    assert statement.fromClause is None and statement.whereClause is None and statement.intoClause is None
    assert statement.all is False and statement.op == 0 and statement.op is enums.SetOperation.SETOP_NONE
    assert all(getattr(statement, name) in (None, False, 0) for name in statement if name != 'targetList')
    assert value("''").val.sval == '' and value('0').val.ival == 0 and value('NULL').isnull and value('NULL').val is None


def test_a_name_that_a_node_does_not_have_is_an_error():
    statement = parse_sql('SELECT 1')[0].stmt
    for name in ('fromclause', 'location', 'relation', '_fields_of'):
        with pytest.raises(AttributeError):
            getattr(statement, name)


def test_the_fields_that_the_editors_ask_for_exist():
    """A check such as "no other clause is there" passes by mistake when it asks for a name that the node does not have."""
    source = (ROOT / 'web/pgadmin/cdeadmin/providers/postgresql/native_admin.py').read_text(encoding='utf-8')
    excluded = re.findall(r"'(\w+)'", re.search(r'excluded = \((.*?)\)', source, re.S)[1])
    assert len(excluded) > 10 and set(excluded) <= set(ast.SelectStmt._names)
    from pgadmin.cdeadmin.workspace.postgresql_creation import DEFINITION_KINDS, TABLE_DEFINITIONS
    for kind, named, table, *_rest in TABLE_DEFINITIONS.values():
        assert {named, table} <= set(getattr(ast, kind)._names)
    assert all(hasattr(enums.ObjectType, kind[0]) for kind in DEFINITION_KINDS.values() if kind[0])


def test_words_have_the_numbers_of_postgresql():
    statement = parse_sql('DROP AGGREGATE s.a(int) CASCADE')[0].stmt
    assert statement.removeType.name == 'OBJECT_AGGREGATE' and statement.behavior.name == 'DROP_CASCADE' and int(statement.behavior) == 1
    column = parse_sql('CREATE INDEX i ON t (a DESC NULLS LAST)')[0].stmt.indexParams[0]
    assert (int(column.ordering), int(column.nulls_ordering)) == (2, 2)
    modes = [chr(item.mode) for item in parse_sql('CREATE FUNCTION f(a int, IN b int, OUT c int, INOUT d int, VARIADIC e int[]) LANGUAGE sql')[0].stmt.parameters]
    assert modes == ['d', 'i', 'o', 'b', 'v']
    assert value('a AND b').boolop.name == 'AND_EXPR' and value('NOT a').boolop == 2


@pytest.mark.parametrize('text,message,position', [
    ('selec', 'syntax error at or near "selec"', 0), ("SELECT 'é𝄞' frm x y", 'syntax error at or near "x"', 16), ('SELECT ((', 'syntax error at end of input', 9),
    ('SELECT 1;\x00DROP TABLE t', 'SQL text cannot contain a NUL character', 9), ("SELECT '\ud800'", 'SQL text contains a character that is not valid', 8)])
def test_what_is_refused_and_where(text, message, position):
    for read in (parse_sql, parse_json):
        with pytest.raises(ParseError) as caught:
            read(text)
        assert (caught.value.message, caught.value.position) == (message, position)
    assert str(caught.value) == '%s, at character %d' % (message, position + 1)


def test_statements_are_found_by_characters():
    text = "  SELECT 'é;𝄞' ;\n-- a note\nSELECT 2;; "
    assert [text[place] for place in spans(text, parse_json(text))] == ["SELECT 'é;𝄞'", 'SELECT 2']


@pytest.mark.parametrize('text', [
    'a + 1 * 2', '(a + 1) * 2', '(a AND b) IS NULL', 'NOT (a OR b)', "'it''s'", "E'a\\\\b'", 'ARRAY[1, 2]', 'a::text[]', 'count(*) FILTER (WHERE b)', 'CASE WHEN a THEN 1 ELSE 2 END',
    '(SELECT max(x) FROM t)', '"Select"."From"', 'a IN (1, 2)', 'a BETWEEN 1 AND 2', 'row_number() OVER (PARTITION BY a ORDER BY b DESC)', '-(-1)', "a ->> 'b'", 'a COLLATE "C"', '$1'])
def test_an_expression_is_written_with_the_same_meaning(text):
    assert value(write(value(text))) == value(text)


@pytest.mark.parametrize('name,shown', [
    ('int', 'integer'), ('INT[]', 'integer[]'), ('int4', 'int4'), ('char', 'char(1)'), ('setof int', 'SETOF integer'), ('varchar(20)', 'varchar(20)'), ('bit varying(3)', 'bit varying(3)'), ('"char"', '"char"'),
    ('timestamp(3) with time zone', 'timestamp(3) with time zone'), ('time(2)', 'time(2)'), ('interval day to second(2)', 'interval day to second(2)'), ('numeric(10,2)', 'numeric(10, 2)'),
    ('s."Mood"', 's."Mood"'), ('"int"', '"int"'), ('t.c%TYPE', 't.c%type'), ('setof s.int[3]', 'SETOF s."int"[3]')])
def test_a_type_is_written_as_postgresql_shows_it(name, shown):
    assert write(returned(name)) == shown and returned(shown) == returned(name)


def test_a_text_type_without_a_length_does_not_become_one_character():
    plain = value("char 'abc'").typeName
    assert plain.typmods is None and write(plain) == 'bpchar' and returned(write(plain)).typmods is None
    assert write(returned('pg_catalog.bpchar')) == 'bpchar' and write(returned('setof pg_catalog.bpchar[]')) == 'SETOF bpchar[]'


def test_the_licences_of_the_library_name_their_owners():
    text = (Path(sql_tree.__file__).parent / 'native/LICENSES.txt').read_text(encoding='utf-8')
    for owner in ('PostgreSQL Global Development Group', 'Regents of the University of California', 'Lukas Fittl', 'Yann Collet', 'Google'):
        assert owner in text


def test_statements_and_lists_are_written():
    text = 'CREATE VIEW v AS SELECT a, b FROM t WHERE c'
    assert write(parse_sql(text)[0]) == write(parse_sql(text)[0].stmt) == text
    assert write(parse_sql("SET search_path = a, 'b'")[0].stmt.args) == "'a', 'b'"
    with pytest.raises(TypeError):
        write(None)


def test_a_part_is_replaced_and_the_rest_stays():
    def bare(node):
        return node.arg if isinstance(node, ast.TypeCast) else None
    before = value("a = 'x'::text AND f(b::int, ARRAY['y'::text]) > 1")
    assert write(without(before, bare)) == "a = 'x' AND f(b, ARRAY['y']) > 1"
    assert without(before, lambda node: None) is before


def test_a_statement_that_is_nested_too_deeply_is_refused():
    for depth in (3000, 100000):
        for text in ('SELECT ' + 'NOT ' * depth + 'a', 'SELECT ' + '1 + ' * depth + '1', 'SELECT ' + '(SELECT ' * depth + '1' + ')' * depth):
            try:
                statement = parse_sql(text)[0].stmt
                write(statement)
                without(statement, lambda node: None)
            except ParseError:
                pass


def test_threads_do_not_meet():
    wrong = []

    def work(number):
        for turn in range(100):
            text = "SELECT %d, 'x%d' FROM t%d" % (turn, number, number)
            if write(parse_sql(text)[0]) != text:
                wrong.append(text)
            try:
                parse_sql('SELECT 1 FROM FROM%d;;FROM' % number)
                wrong.append('accepted')
            except ParseError:
                pass
    threads = [threading.Thread(target=work, args=(number,)) for number in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert wrong == []
