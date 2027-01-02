"""Studio's own reader of notation files, and the facts it takes out of them (docs/NOTATION_TOOLS.md). Nothing here needs Node.

``fixtures/sbn_reader_cases.json`` holds what the notation project's tools answered to workspaces from Studio's own tests, before Studio's reader took over."""
import importlib
import json
import time
from pathlib import Path

import pytest

from pgadmin.cdeadmin.workspace import ddn_source as ddn, sbn_facts, sbn_reader

CASES = json.loads((Path(__file__).parent / 'fixtures/sbn_reader_cases.json').read_text(encoding='utf-8'))
VIEW = 'view "v" as "sbn@1"\n    with\n        id "v"\n'


def answer(case):
    given, job = case['input'], getattr(sbn_facts, case['job'])
    if case['job'] == 'merge':
        return job(given['baseline'], given['draft'], given['incoming'])
    return job(given, case['engine']) if case['engine'] else job(given)


@pytest.mark.parametrize('case', CASES, ids=lambda case: '%s-%s-%s' % (case['job'], case['engine'] or 'any', 'refused' if case['refused'] else 'read'))
def test_the_recorded_answers_stay_the_same(case):
    if not case['refused']:
        assert json.loads(json.dumps(answer(case))) == case['answer']
        return
    with pytest.raises(sbn_reader.Refused) as refused:
        answer(case)
    if case['job'] == 'merge':
        assert str(refused.value) == case['answer']['error']
    elif case['answer'] and case['answer']['diagnostics']:
        # A broken name may lead to more remarks further on. What is wrong first has to be the same.
        assert [d['code'] for d in refused.value.diagnostics][:2] == [d['code'] for d in case['answer']['diagnostics']][:2]


def admit(text, **more):
    files = {'a.sbnd': 'version sbnd_v1.00\n' + VIEW + text, **{name + '.sbnd': 'version sbnd_v1.00\n' + body for name, body in more.items()}}
    return sbn_reader.admit(ddn.workspace(files, 'a.sbnd', 'v'))


def record(name, facts='', identity=None):
    return f'element "{name}" as "record"\n    with\n        id "{identity or name}"\n{facts}'


@pytest.mark.parametrize('text,code', [
    (record('a') + record('a', identity='b'), 'name.duplicate'),
    (record('a') + 'element "b" as "record"\n  with\n\tid "b"\n', 'syntax.tab'),
    (record('a', '      title "x"\n'), 'syntax.indent'),
    ('element "a as "record"\n', 'syntax.statement'),
    (record('a') + '    notes\n        no title\n', 'syntax.statement'),
    (record('a', '        zork 1\n'), 'property.unknown'),
    ('element "a" as "no_such_type"\n', None),
    ('\n'.join(' ' * (4 * depth) + 'x' for depth in range(80)) + '\n', None)])
def test_unsound_text_is_refused_with_a_place(text, code):
    with pytest.raises(sbn_reader.Refused) as refused:
        admit(text)
    found = refused.value.diagnostics
    assert found and all(d['source'] == 'a.sbnd' and d['offset'] > 0 for d in found) and (code is None or code in [d['code'] for d in found])
    assert 'zork' not in str(refused.value) and 'zork' not in json.dumps(found)


def test_places_count_as_the_editor_does():
    text = '// 😀😀\n' + record('a', '        zork 1\n')
    with pytest.raises(sbn_reader.Refused) as refused:
        admit(text)
    whole = 'version sbnd_v1.00\n' + VIEW + text
    assert refused.value.diagnostics[0]['offset'] == len(whole[:whole.index('zork')].encode('utf-16-le')) // 2


def test_line_ends_and_a_leading_mark_do_not_matter():
    text = 'version sbnd_v1.00\n' + VIEW + record('a', '        title "é 😀"\n')
    for form in (text.replace('\n', '\r\n'), '\ufeff' + text):
        row = sbn_reader.admit(ddn.workspace({'a.sbnd': form}, 'a.sbnd', 'v'))['a.sbnd'].records[-1]
        assert (row.id, row.role, row.facts['title']) == ('a', 'record', 'é 😀')


def test_text_that_looks_like_statements_stays_text():
    rows = admit(record('a') + '    notes : n\n        element "b" as "record"\n        use "nothing"\n')['a.sbnd'].records
    assert [row.id for row in rows if row.kind == 'definition'] == ['a']


@pytest.mark.parametrize('value', [2 ** 53 + 1, -2 ** 100, '', 'a "quoted" \\ line\nand another\u2028', None, True, [], {}, [1, [2, {'a': None}]], '// no remark', 'true', '12'])
def test_what_the_writer_writes_comes_back_exactly(value):
    text = ddn.header('test.values') + ddn.record_definition('a', 'A', {'value': value}, module='test.values', block='items') + VIEW
    row, = [r for r in sbn_reader.admit(ddn.workspace({'a.sbnd': text}, 'a.sbnd', 'v'), 'test.values')['a.sbnd'].records if r.kind == 'definition']
    found = sbn_reader.exact(row.facts)['record']['value']
    assert found == value and type(found) is type(value)


def test_a_reference_leads_only_to_included_files():
    member = '        members\n            item\n                file "b.sbnd"\n                id "b"\n'
    table = 'element "t" as "table"\n    with\n        id "t"\n' + member
    assert admit('include "b.sbnd"\n' + table, b='element "b" as "field"\n    with\n        id "b"\n')
    with pytest.raises(sbn_reader.Refused):
        admit(table, b='element "b" as "field"\n    with\n        id "b"\n')


@pytest.mark.parametrize('change', [{'view': 'w'}, {'entry': 'b.sbnd'}, {'format': 'other'}, {'files': {}}, {'files': {'../a.sbnd': 'x'}}, {'files': {'a.sbnd': 'x' * 2000001}}])
def test_the_envelope_is_checked_first(change):
    with pytest.raises(sbn_reader.Refused):
        sbn_reader.admit({**ddn.workspace({'a.sbnd': 'version sbnd_v1.00\n' + VIEW}, 'a.sbnd', 'v'), **change})


@pytest.mark.parametrize('heading', ['""' * 300000, '"" ' * 200000, "'" * 600001])
def test_a_line_of_quotes_cannot_hold_the_program_up(heading):
    before = time.monotonic()
    with pytest.raises(sbn_reader.Refused):
        admit(record('a') + '    notes ' + heading + '\n        text\n')
    assert time.monotonic() - before < 20                     # about one second; a search that tries every way would never end


def test_reading_stops_at_its_time_limit():
    text = 'version sbnd_v1.00\n' + VIEW + '// remark\n' * 5000
    workspace = ddn.workspace({'a.sbnd': text}, 'a.sbnd', 'v')
    assert sbn_reader.admit(workspace)
    with pytest.raises(sbn_reader.TooLong):
        sbn_reader.admit(workspace, seconds=-1)
    with pytest.raises(sbn_reader.TooLong):
        sbn_facts.merge(workspace, workspace, workspace, seconds=-1)


@pytest.mark.parametrize('module,job,call,words', [
    ('firebird_catalog_import', 'catalog', lambda m, w: m.read_catalog(json.dumps(w)), 'could not admit'),
    ('firebird_data_ddn', 'firebird_data', lambda m, w: m.read(json.dumps(w)), 'could not admit'),
    ('mysql_data_import', 'result_data', lambda m, w: m.read(json.dumps(w)), 'could not be admitted'),
    ('firebird_relational_review', 'relations', lambda m, w: m._read(w, 'firebird'), 'unavailable'),
    ('design_conversion', 'merge', lambda m, w: m.merge_design({'baseline': w, 'draft': w, 'incoming': w}), 'unavailable.*draft is unchanged')])
def test_a_time_limit_is_not_called_an_invalid_file(module, job, call, words, monkeypatch):
    def late(*_args, **_named):
        raise sbn_reader.TooLong()
    monkeypatch.setattr(sbn_facts, job, late)
    module = importlib.import_module('pgadmin.cdeadmin.workspace.' + module)
    for _again in range(4):                                   # the place in the queue is given back every time
        with pytest.raises(ValueError, match=words):
            call(module, ddn.workspace({'a.sbnd': 'version sbnd_v1.00\n' + VIEW}, 'a.sbnd', 'v'))


def test_a_column_written_as_a_row_is_refused_and_not_left_out():
    table = 'element "t" as "table"\n    with\n        id "t"\n    fields\n        id : INTEGER\n'
    assert [row.facts.get('written_as_row') for row in admit(table)['a.sbnd'].records if row.role == 'field'] == [True]
    with pytest.raises(sbn_reader.Refused):
        sbn_facts.relations(ddn.workspace({'a.sbnd': 'version sbnd_v1.00\n' + VIEW + table}, 'a.sbnd', 'v'), 'mysql')
