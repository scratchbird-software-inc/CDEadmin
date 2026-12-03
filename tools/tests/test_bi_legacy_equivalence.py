"""The converted job returns what the earlier question returned (docs/ANALYTICS_MODULE.md P7, AD-15).

Each earlier question is run with its own compiler (``compile_bi_question_sql``) and, converted, as the job would run it (a query datasource's ``sqlmodel@2`` through the one
generator, or a table datasource under the display's aggregation), both on the same SQLite data.  The rows must be the same, with a stated tolerance for floats and, unless the
question sorts, in any order.  The content and the comparison are in ``tools/analytics_conversion_corpus.py``, shared with the conversion report.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))

import analytics_conversion_corpus as corp  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.import_common import Report  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.legacy_convert import _rich_question  # noqa: E402


@pytest.fixture(scope='module')
def demo():
    connection = corp.demo_connection()
    if connection is None:
        pytest.skip('the demonstration SQLite database is not in this checkout')
    yield connection
    connection.close()


@pytest.fixture(scope='module')
def shop():
    connection = corp.shop_database()
    yield connection
    connection.close()


def test_every_seeded_question_returns_the_same_rows_converted(demo):
    kinds = {}
    for q in corp.seeded_questions():
        plan, expected, _columns, got, equal = corp.compare(demo, q['title'], q['question'], q['ordered'])
        assert equal, (q['key'], plan['report'], got[:3] if got else got, expected[:3] if expected else expected)
        assert expected, q['key']                                                   # a comparison of real rows, not of two empty results
        kinds[q['key']] = plan['datasources'][0]['object']['kind']
    assert len(kinds) == 6 and kinds['open-work-orders'] == 'query' and kinds['work-orders-by-status'] == 'table'     # saved SQL becomes a query; the plain ones stay table datasources


CASES = corp.corpus()


@pytest.mark.parametrize('label,question,ordered', CASES, ids=[c[0] for c in CASES])
def test_the_richer_forms_return_the_same_rows_converted_with_nothing_left_out(shop, label, question, ordered):
    plan, expected, columns, got, equal = corp.compare(shop, label, question, ordered)
    assert equal, (label, columns, got[:3] if got else got, expected[:3] if expected else expected)
    assert expected, label                                                          # real rows
    losses = [m['message'] for m in plan['report'] if m['level'] == 'lost']
    assert losses == [], (label, losses)
    assert {d['object']['kind'] for d in plan['datasources']} == {'query'}, label   # each of these is more than one table, one grouping and one measure


def test_a_loss_in_the_report_is_visible_to_the_equivalence_check():
    """The check above reads the report's real field (``level == 'lost'``): a question the new form cannot hold is reported as skipped, not silently dropped."""
    report = Report()
    assert _rich_question({'query': {'sbsql': {'from': {'relation': ['t']}, 'joins': 'nope'}}}, 'Bad', '1:main', set(), report) is None
    assert [i['level'] for i in report.items] == ['skipped']
