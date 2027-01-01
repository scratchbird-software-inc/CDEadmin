"""Rankings, trends, lists and maps are written by the host. The expected texts are what the browser wrote before, for the same data."""

import json
from pathlib import Path
import re

import pytest

from pgadmin.cdeadmin.ddn_render.scene import build_scene
from pgadmin.cdeadmin.workspace import figures

HELD = Path(__file__).parent / 'fixtures' / 'figures'
CASES = json.loads((HELD / 'written_by_the_browser.json').read_text(encoding='utf-8'))
CHOICES = json.loads((HELD / 'choices.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', CASES, ids=[f"{i}-{c['figure']}" for i, c in enumerate(CASES)])
def test_the_host_writes_what_the_browser_wrote_and_draws_it(case):
    made = figures.write(case['figure'], case['data'])
    if case['text'] is None:
        assert made is None
        return
    source = made['files'][made['entry']]
    expected = case['text']
    if case['figure'] == 'map':                                       # the host leaves out a second copy of the coordinates
        expected = re.sub(r'(?m)^ +native_json .*\n', '', expected)
    assert source.replace('1e-07', '1e-7') == expected
    assert not [d for d in build_scene(source, made['view'])['diagnostics'] if d.get('message')]


def test_the_host_knows_what_the_screens_offer():
    assert {name: (label, list(fields)) for name, (label, fields) in figures.ACTIVITY.items()} == {a['id']: (a['label'], a['fields']) for a in CHOICES['activity']}
    assert {name: list(fields) for name, fields in figures.RANKING.items()} == CHOICES['ranking']
    for engine, known in (('firebird', figures.FIREBIRD_TRENDS), ('mysql', figures.MYSQL_TRENDS), ('postgresql', figures.POSTGRESQL_TRENDS)):
        assert {name: item[0] for name, item in known.items()} == {m['id']: m['label'] for m in CHOICES['trends'][engine]}


@pytest.mark.parametrize('name,data', [
    ('nothing', {}), ('map', []), ('map', {'rows': 5}), ('firebird.activity', {'category': 'SELECT 1'}), ('firebird.trends', {'metric': 'io.page_reads', 'limit': 7}),
    ('mysql.trends', {'metric': 'Questions', 'scope': 'all'}), ('firebird.statement', {'result': {'call_stack': {'status': 'available', 'rows': ['x']}}})])
def test_a_wrong_request_is_refused(name, data):
    with pytest.raises(ValueError):
        figures.write(name, data)


def test_tables_of_the_same_name_each_get_a_bar():
    rows = [{'table_name': 'T', 'record_waits_per_second': value} for value in ('1', '2', '3')]
    made = figures.write('firebird.ranking', {'sample': {'groups': {'table_details': {'status': 'available', 'values': {'rows': rows}}}},
                                              'category': 'table_details', 'field': 'record_waits_per_second'})
    assert not [d for d in build_scene(made['files'][made['entry']], 'ranking')['diagnostics'] if d.get('message')]


def test_exact_values_decide_the_order_and_what_a_chart_cannot_place_stays_in_the_table():
    rows = [{'table_name': name, 'count': value} for name, value in (('first', '9007199254740992'), ('larger', '9007199254740993'), ('tiny', '1e-999'), ('none', None))]
    assert figures._ranked(rows, 'count') == [('9007199254740993', None, 'larger'), ('9007199254740992', None, 'first'), ('1e-999', None, 'tiny')]


def test_a_statement_stays_data_whatever_it_contains():
    text = 'quote " }\nview injected { /*'
    source = figures.write('firebird.statement', {'result': {'sql_text': {'value': text, 'truncated': True}}})['files']['statement.sbnd']
    assert [line for line in source.splitlines() if line.startswith('view')] == ['view "statement" as "table.records@1"']


def test_the_request_needs_a_signed_in_person_and_a_token():
    from pgadmin.cdeadmin.design_store import routes
    text = Path(routes.__file__).read_text(encoding='utf-8')
    place = text.index("'/cdeadmin/api/ddn/figure'")
    assert '@pga_login_required' in text[place:place + 120] and '@csrf_exempt' not in text[place:place + 120]
