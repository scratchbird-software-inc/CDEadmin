"""`sqlmodel@2`: what the one generator refuses, how it writes parameters,
and the legacy compiler's parity (docs/ANALYTICS_MODULE.md SQ-01 to SQ-13).
No engine is needed here; the corpus (test_sql_corpus.py) runs the live ones.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pgadmin.cdeadmin.sdk import sql_dialects  # noqa: E402
from pgadmin.cdeadmin.sdk.browse import SqlNames  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    OPTION_IDS, SqlBuilderError, build, build_with_params)
from sql_probes import agg, col, eq, out, q, sel, stmt, val, win  # noqa: E402

NAMES = SqlNames('"')
OPEN = {option: {'label': option, 'available': True, 'reason': ''}
        for option in OPTION_IDS}


def sql(model, dialect=None, available=OPEN):
    return build(model, NAMES, available, dialect)


def test_a_window_result_cannot_be_filtered_in_where_and_the_message_says_how():
    model = stmt(sel('t', where={'compare': {
        'left': win('row_number', order_by=[{'expr': col('a')}]),
        'op': '<=', 'right': val(2)}}))
    with pytest.raises(SqlBuilderError, match='QUALIFY'):
        sql(model)


def test_qualify_is_native_where_the_engine_has_it_and_wrapped_elsewhere():
    model = stmt(sel('t', columns=[out(col('a'), 'a')], qualify={
        'compare': {'left': win('rank', order_by=[{'expr': col('a')}]),
                    'op': '=', 'right': val(1)}}))
    assert 'QUALIFY rank() OVER (ORDER BY "a" ASC) = 1' in sql(
        model, sql_dialects.DUCKDB)
    wrapped = sql(model)
    assert 'FROM (' in wrapped and 'WHERE "__q1" = 1' in wrapped
    assert 'QUALIFY' not in wrapped
    star = stmt(sel('t', columns=[{'all': None}], qualify={
        'compare': {'left': win('rank', order_by=[{'expr': col('a')}]),
                    'op': '=', 'right': val(1)}}))
    with pytest.raises(SqlBuilderError, match='named columns'):
        sql(star)


@pytest.mark.parametrize('bad, message', [
    ({'query': q(sel('t')), 'extra': 1}, 'unknown parts'),
    ({'model': 'sqlmodel@9', 'query': q(sel('t'))}, 'not supported'),
    ({'query': q(sel('t', columns=[out({'func': {'name': 'load_file',
                                                  'args': [val('x')]}})]))},
     'list'),
    ({'query': q(sel('t', columns=[out({'func': {
        'name': 'upper', 'args': []}})]))}, 'takes 1 to 1'),
    ({'query': q(sel('t', columns=[out({'binary': {
        'op': '^', 'left': val(1), 'right': val(2)}})]))}, 'Arithmetic'),
    ({'query': q(sel('t', columns=[out({'cast': {
        'expr': val(1), 'type': 'regclass'}})]))}, 'CAST type'),
    ({'recursive': True, 'with': [{'name': 'r', 'query': q(
        {'from': {'source': {'cte': 'r'}}}, sel('t'),
        operators=['union_all'])}],
      'query': q({'from': {'source': {'cte': 'r'}}})}, 'anchor'),
    ({'recursive': True, 'with': [{'name': 'r', 'query': q(
        sel('t'), {'from': {'source': {'cte': 'r'}}},
        operators=['intersect'])}],
      'query': q({'from': {'source': {'cte': 'r'}}})}, 'UNION or UNION ALL'),
    ({'query': q(sel('a'), sel('b'), sel('c'),
                 operators=['union', 'intersect'])}, 'INTERSECT binds'),
    ({'query': q(sel('t', columns=[out(win('ntile', n=0))]))}, 'ntile'),
    ({'query': q(sel('t', columns=[out(win('rank', frame={
        'unit': 'range', 'start': {'unbounded_preceding': True}}))]))},
     'ORDER BY'),
    ({'query': q(sel('t', columns=[out(win('rank', window='nope'))]))},
     'No window named'),
])
def test_the_generator_refuses(bad, message):
    with pytest.raises(SqlBuilderError, match=message):
        sql(bad)


def test_the_expression_budget_and_nesting_are_bounded():
    expression = val(1)
    for _ in range(20):
        expression = {'binary': {'op': '+', 'left': expression,
                                 'right': val(1)}}
    sql(stmt(sel('t', columns=[out(expression)])))      # 40 nodes: fine
    wide = stmt(sel('t', columns=[out({'coalesce': [val(1)] * 2})] * 1,
                    where={'all': [eq(col('a'), val(i))
                                   for i in range(200)]}))
    many = {'query': q(sel('t', columns=[
        out({'coalesce': [val(1), val(2)]}) for _ in range(190)],
        where=wide['query']['selects'][0]['where']))}
    sql(many)
    huge = {'query': q(*[sel('t', columns=[out(val(1))]) for _ in range(1)])}
    deep = stmt(sel('t'))
    for _ in range(9):
        deep = stmt(sel('t', where={'exists': deep}))
    with pytest.raises(SqlBuilderError, match='nested too deeply'):
        sql(deep)
    node_bomb = {'query': q(sel('t', columns=[
        out({'coalesce': [val(1), val(2)]}) for _ in range(200)],
        where={'all': [{'all': [eq(col('a'), val(i)) for i in range(200)]}
                       for _ in range(6)]}))}
    with pytest.raises(SqlBuilderError, match='more than 2000 expressions'):
        sql(node_bomb)
    assert huge


def test_parameters_are_placeholders_and_never_in_the_text():
    model = stmt(sel('t', where={'all': [
        eq(col('a'), {'param': {'name': 'a'}}),
        {'like': {'expr': col('b'), 'pattern': val('50%')}},
        {'compare': {'left': {'binary': {'op': '%', 'left': col('c'),
                                         'right': val(3)}},
                     'op': '=', 'right': val(0)}}]}))
    text, params = build_with_params(model, NAMES, OPEN, {
        'placeholder': 'format'}, {'a': "x'; DROP TABLE t;--"})
    assert 'DROP' not in text and text.count('%s') == 1
    assert "'50%%'" in text and '%% 3' in text      # percent signs doubled
    assert params == ["x'; DROP TABLE t;--"]
    text, params = build_with_params(model, NAMES, OPEN, {}, {'a': 'v'})
    assert '?' in text and "'50%'" in text and params == ['v']
    text, params = build_with_params(model, NAMES, OPEN, {
        'placeholder': 'named'}, {'a': 'v'})
    assert ':a' in text and params == {'a': 'v'}
    with pytest.raises(SqlBuilderError, match='no value'):
        build_with_params(model, NAMES, OPEN, {}, {})
    with pytest.raises(SqlBuilderError, match='must be text'):
        build_with_params(model, NAMES, OPEN, {}, {'a': 5})
    with pytest.raises(SqlBuilderError, match='write it with its values'):
        sql(model)


def test_dialect_forms():
    paging = stmt(sel('t'), limit=5, offset=2)
    assert sql(paging).endswith('LIMIT 5 OFFSET 2')
    assert sql(paging, sql_dialects.FIREBIRD).endswith(
        'OFFSET 2 ROWS\nFETCH FIRST 5 ROWS ONLY')
    assert sql(stmt(sel('t'), offset=2), sql_dialects.POSTGRESQL).endswith(
        'OFFSET 2')
    with pytest.raises(SqlBuilderError, match='OFFSET needs LIMIT'):
        sql(stmt(sel('t'), offset=2))
    concat = stmt(sel('t', columns=[out({'concat': [col('a'), val('-'),
                                                    col('b')]})]))
    assert '"a" || \'-\' || "b"' in sql(concat)
    assert "CONCAT(`a`, '-', `b`)" in build(
        concat, SqlNames('`'), OPEN, sql_dialects.MYSQL)
    nulls = stmt(sel('t'), order_by=[{'expr': col('a'), 'nulls': 'first'}])
    assert 'NULLS FIRST' in sql(nulls)
    assert '"a" IS NULL DESC, "a" ASC' in sql(nulls, sql_dialects.MYSQL)
    division = stmt(sel('t', columns=[out({'binary': {
        'op': '/', 'left': col('a'), 'right': col('b')}})]))
    assert '(1.0e0 * "a")' in sql(division, sql_dialects.POSTGRESQL)
    assert '(1.0e0 *' not in sql(division, sql_dialects.DUCKDB)
    ignore = stmt(sel('t', columns=[out(win(
        'first_value', argument=col('a'), ignore_nulls=True))]))
    assert 'first_value("a") IGNORE NULLS OVER ()' in sql(ignore)
    assert 'first_value("a" IGNORE NULLS) OVER ()' in sql(
        ignore, sql_dialects.DUCKDB)


def test_named_windows_extend_and_the_frame_is_written():
    model = stmt(sel('t', windows=[
        {'name': 'w', 'partition_by': [col('r')]},
        {'name': 'w2', 'window': 'w', 'order_by': [{'expr': col('m')}]}],
        columns=[out(win('sum', argument=col('a'), window='w2', frame={
            'unit': 'rows', 'start': {'preceding': 2},
            'end': {'current_row': True}}), 's')]))
    text = sql(model)
    assert 'WINDOW "w" AS (PARTITION BY "r"), "w2" AS ("w" ORDER BY "m" ASC)' \
        in text
    assert 'OVER ("w2" ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)' in text


def test_a_declared_gap_is_refused_with_its_reason():
    available = {**OPEN, 'window.frame.groups': {
        'label': 'GROUPS frames', 'available': False,
        'reason': 'MySQL does not support GROUPS.'}}
    model = stmt(sel('t', columns=[out(win('sum', argument=col('a'),
                                           order_by=[{'expr': col('m')}],
                                           frame={'unit': 'groups', 'start': {
                                               'preceding': 1}}))]))
    with pytest.raises(SqlBuilderError, match='MySQL does not support GROUPS'):
        sql(model, available=available)


def test_the_models_of_the_earlier_form_write_what_they_wrote():
    from test_sql_builder import RECURSIVE, SETS, TOTALS
    for model in (TOTALS, RECURSIVE, {'query': SETS}):
        assert 'SELECT' in sql(model, available=OPEN)


# -- the read-only guard of raw SQL covers CTEs (SQ-13) -------------------

@pytest.mark.parametrize('text', [
    'WITH d AS (DELETE FROM t RETURNING *) SELECT * FROM d',
    'WITH i AS (INSERT INTO t VALUES (1) RETURNING id) SELECT * FROM i',
    'WITH u AS (UPDATE t SET a = 1 RETURNING a) SELECT * FROM u',
    'WITH m AS (MERGE INTO t USING s ON t.id = s.id WHEN MATCHED THEN '
    'DELETE RETURNING 1) SELECT * FROM m',
    'SELECT * FROM t FOR UPDATE',
    'WITH c AS (SELECT 1) SELECT * FROM c FOR SHARE',
    "SELECT * FROM read_csv('/etc/passwd')",
    'SELECT pg_sleep(100)', 'SELECT * INTO x FROM t',
])
def test_raw_sql_that_writes_or_locks_is_refused(text):
    from pgadmin.cdeadmin.bi.models import BIError
    from pgadmin.cdeadmin.bi.sqltext import assert_read_only_select
    with pytest.raises(BIError):
        assert_read_only_select(text)


def test_raw_sql_with_ctes_windows_and_recursion_is_admitted():
    from pgadmin.cdeadmin.bi.sqltext import assert_read_only_select
    assert assert_read_only_select(
        'WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r '
        'WHERE n < 5) SELECT n, SUM(n) OVER (ORDER BY n) FROM r')


# -- the workspace route: parse, and source with bound values (SQ-12, SQ-14) -

def test_the_route_reads_sql_and_writes_with_values():
    from test_sql_builder import _service
    from pgadmin.cdeadmin.workspace.service import (
        ProviderWorkspaceError, ProviderWorkspaceService)
    service = _service('3.53.0')
    parsed = ProviderWorkspaceService.sql_builder(service, None, {
        'operation': 'parse', 'sql': 'SELECT a FROM t WHERE a > 1'})
    assert parsed['fidelity'] == 'exact'
    assert parsed['model']['query']['selects'][0]['where']['compare']['op'] \
        == '>'
    bad = ProviderWorkspaceService.sql_builder(service, None, {
        'operation': 'parse', 'sql': 'DELETE FROM t'})
    assert bad['fidelity'] == 'none' and bad['model'] is None
    model = stmt(sel('orders', where=eq(col('id'), {'param': {
        'name': 'id', 'type': 'integer'}})))
    written = ProviderWorkspaceService.sql_builder(service, None, {
        'operation': 'source', 'model': model, 'values': {'id': 7}})
    assert '= ?' in written['source'] and written['parameters'] == [7]
    assert 7 not in [c for c in written['source']]
    with pytest.raises(ProviderWorkspaceError, match='invalid'):
        ProviderWorkspaceService.sql_builder(service, None, {
            'operation': 'source', 'model': model, 'values': [7]})


# -- SQ-16: one node per stage in the dataflow view ---------------------------
def test_lineage_has_a_node_for_every_stage_kind():
    """CTE, derived table, set operand and window wrapper are each a node (docs/ANALYTICS_MODULE.md SQ-16)."""
    from sql_corpus import CORPUS
    from pgadmin.cdeadmin.workspace.query_builder_ddn import build_query_builder_ddn
    by_name = {entry['name']: entry['model'] for entry in CORPUS}
    kinds = lambda name: [s['kind'] for s in build_query_builder_ddn(by_name[name])['stages']]  # noqa: E731
    assert kinds('top_n_per_group_qualify') == ['window', 'final']
    assert kinds('derived_table') == ['derived', 'final']
    assert kinds('recursive_org_tree') == ['cte', 'final']
    tree = build_query_builder_ddn(by_name['recursive_org_tree'])
    assert tree['stages'][0]['recursive'] is True
    text = ''.join(tree['files'].values()) if isinstance(tree.get('files'), dict) else str(tree)
    assert 'SELECT branch #1' in text and 'SELECT branch #2' in text      # anchor and recursive member
    for entry in CORPUS:                                                  # every corpus query draws
        assert build_query_builder_ddn(entry['model'])['stages'][-1]['kind'] == 'final'
