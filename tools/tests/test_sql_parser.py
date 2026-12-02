"""SQ-14: SQL text to `sqlmodel@2`. The property: for the supported subset
model -> SQL -> model -> SQL is the identity on the SQL, and the model read
back from generated SQL is the model written (corpus and hand-written)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools', ROOT / 'tools/tests'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from sql_corpus import CORPUS  # noqa: E402
from pgadmin.cdeadmin.sdk.browse import SqlNames  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    OPTION_IDS, SqlBuilderError, build)
from pgadmin.cdeadmin.sdk.sql_parser import parse  # noqa: E402

NAMES = SqlNames('"')
OPEN = {option: {'label': option, 'available': True, 'reason': ''}
        for option in OPTION_IDS}
# Written differently on each engine, or by hand-computed text (a wrapped
# QUALIFY is a derived table, and a parameter has no placeholder here).
NOT_IN_THE_STANDARD_FORM = {'recursive_date_series', 'bound_parameters',
                            'percent_in_text_with_parameter'}


def standard(model):
    return build(model, NAMES, OPEN)


@pytest.mark.parametrize('entry', CORPUS, ids=lambda e: e['name'])
def test_corpus_sql_reads_back_to_the_same_sql(entry):
    if entry['name'] in NOT_IN_THE_STANDARD_FORM:
        pytest.skip('dialect-only form')
    try:
        sql = standard(entry['model'])
    except SqlBuilderError as exc:
        pytest.skip(str(exc))
    parsed = parse(sql)
    assert parsed['fidelity'] == 'exact', (parsed['reason'], sql)
    if 'qualify' in entry['name']:
        # The wrapped form is a derived table: it reads back as one, and the
        # text is laid out differently; it must still read back as itself.
        assert parse(standard(parsed['model']))['model'] == parsed['model']
        return
    assert standard(parsed['model']) == sql


@pytest.mark.parametrize('entry', CORPUS, ids=lambda e: e['name'])
def test_corpus_model_is_the_identity_through_sql(entry):
    if entry['name'] in NOT_IN_THE_STANDARD_FORM:
        pytest.skip('dialect-only form')
    if 'qualify' in entry['name']:
        pytest.skip('a wrapped QUALIFY is a derived table when read back')
    model = entry['model']
    parsed = parse(standard(model))['model']
    assert parse(standard(parsed))['model'] == parsed     # stable
    # The written model reads back with only defaults added.
    assert _bare(parsed) == _bare({'model': 'sqlmodel@2', **model})


def _bare(value):
    """A model without the defaults the parser spells out; a plain LIKE node
    and a LIKE comparison are one thing."""
    if isinstance(value, dict) and set(value) == {'like'} and set(
            value['like']) <= {'expr', 'pattern', 'negate'}:
        like = value['like']
        return {'compare': {'left': _bare(like['expr']),
                            'op': 'NOT LIKE' if like.get('negate') else 'LIKE',
                            'right': _bare(like['pattern'])}}
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == 'operators' and item == []:
                continue
            if key in ('direction',) and item == 'asc':
                continue
            if key in ('distinct', 'materialized') and item is False:
                continue
            out[key] = _bare(item)
        return out
    if isinstance(value, list):
        return [_bare(item) for item in value]
    return value


def test_a_statement_with_everything_the_subset_has():
    sql = '''
    WITH RECURSIVE tree(id, depth) AS (
        SELECT id, 0 FROM staff WHERE manager_id IS NULL
        UNION ALL
        SELECT s.id, tree.depth + 1 FROM staff s JOIN tree ON s.manager_id = tree.id
    ), tops AS NOT MATERIALIZED (SELECT * FROM tree)
    SELECT DISTINCT region, SUM(amount) OVER w AS running,
           CASE WHEN amount > 10 THEN 'big' ELSE 'small' END AS size,
           CAST(amount AS numeric(10, 2)) AS n, COUNT(*) FILTER (WHERE x = 1)
    FROM (SELECT * FROM sales) d
    LEFT JOIN (VALUES (1, 2)) AS v(a, b) USING (a)
    WHERE (a = 1 OR b = 2) AND c NOT IN (1, 2, 3) AND d BETWEEN 1 AND 2
      AND e IS NOT DISTINCT FROM f AND NOT EXISTS (SELECT 1 FROM x)
    GROUP BY ROLLUP (region)
    HAVING SUM(amount) > 100
    WINDOW w AS (PARTITION BY region ORDER BY mon ROWS BETWEEN 1 PRECEDING AND CURRENT ROW EXCLUDE TIES)
    ORDER BY region DESC NULLS LAST
    FETCH FIRST 10 ROWS ONLY
    '''
    parsed = parse(sql)
    assert parsed['fidelity'] == 'exact', parsed['reason']
    again = parse(standard(parsed['model']))
    assert again['fidelity'] == 'exact' and again['model'] == parsed['model']


@pytest.mark.parametrize('sql, reason', [
    ('INSERT INTO t VALUES (1)', 'Expected WITH|SELECT'),
    ('SELECT a FROM t WHERE a = 1 LOCK IN SHARE MODE', 'Unread SQL'),
    ('SELECT foo(a) FROM t', 'not in the model'),
    ('SELECT a::int FROM t', 'Unread|Expected'),
    ('SELECT CAST(a AS regclass) FROM t', 'not in the model'),
    ('SELECT a FROM t UNION', 'Expected SELECT'),
    ('', 'empty'),
])
def test_what_it_cannot_read_is_reported_not_guessed(sql, reason):
    parsed = parse(sql)
    assert parsed['fidelity'] == 'none' and parsed['model'] is None
    import re
    assert re.search(reason, parsed['reason']), parsed['reason']


def test_dropped_comments_make_it_lossy_and_say_so():
    parsed = parse('SELECT a -- the key\nFROM t; ')
    assert parsed['fidelity'] == 'lossy'
    assert parsed['losses'] == ['a trailing semicolon', 'comments']
    assert parsed['model']['query']['selects'][0]['from'] == {
        'source': {'relation': ['t']}}


def test_precedence_of_boolean_and_arithmetic():
    where = parse('SELECT a FROM t WHERE x = 1 OR y = 2 AND z = 3')['model'][
        'query']['selects'][0]['where']
    assert list(where) == ['any'] and list(where['any'][1]) == ['all']
    expr = parse('SELECT 1 + 2 * 3 FROM t')['model']['query']['selects'][0][
        'columns'][0]['expr']
    assert expr['binary']['op'] == '+' and \
        expr['binary']['right']['binary']['op'] == '*'
