"""Generating a report from a template and editing, regenerating and resolving it (docs/REPORTING.md RP-RPT, RP-D9, RP-D10, RP-D17, RP-D20). Pure Python."""
import copy
import datetime
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.report_engine import Meta, write_html, write_markdown  # noqa: E402
from pgadmin.cdeadmin.report_templates import generate as g  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import NoAccess, SourceUnavailable  # noqa: E402
from pgadmin.cdeadmin.report_templates.model import normalize  # noqa: E402
from test_report_templates import SAMPLES, template as raw_template  # noqa: E402

BASE = normalize(raw_template())                      # a stored template has stable block ids, so every generation of it keys the same parts


def template():
    return copy.deepcopy(BASE)

T0 = datetime.datetime(2026, 12, 6, 9, 0, tzinfo=datetime.timezone.utc)
T1 = T0 + datetime.timedelta(hours=2)


def provider_for(rows):
    def provider(src):
        if src['kind'] == 'sample':
            sample = copy.deepcopy(SAMPLES[src['name']])
            return sample['columns'], rows if rows is not None else sample['rows']
        raise SourceUnavailable('not in this test')
    return provider


def make(raw=None, rows=None, now=T0, charts=None, params=None):
    raw = raw or template()
    if rows is not None:                                   # a sample data set is the template's own, so a change of data is a change of the sample
        raw['samples']['hosts']['rows'] = rows
    return g.build_parts(raw, params or {'period': 'Last week', 'owner': 'Ann'}, provider_for(None), now=now, author='Dalton', version=1, charts=charts)


def by_type(parts, kind):
    return [p for p in parts if p['kind'] == kind]


def test_generation_makes_one_part_per_block_part_with_a_key_a_source_note_and_the_time_it_was_read():
    parts, found = make()
    assert [p['kind'] for p in parts] == ['heading', 'paragraph', 'table', 'prompt', 'paragraph', 'heading', 'table', 'heading', 'table', 'chart_unavailable', 'sign_off']
    assert len({p['key'] for p in parts}) == len(parts) and all(p['as_of'] == '2026-12-06T09:00:00Z' for p in parts)
    table = parts[2]
    assert table['source'] == 'sample data "hosts", 3 rows' and table['generated']['rows'][0] == ['db-2', '98.5%', '5'] and table['generated']['rows'][-1][2] == '7'
    assert parts[5]['generated']['text'] == 'core' and parts[7]['generated']['text'] == 'data'
    assert parts[6]['key'].count('#') == 1 and 'core' in parts[6]['key']                       # a section per group has its own key
    assert found['prompts'] == 1 and found['gaps'] == 0
    assert all(p['origin'] == 'generated' and p['edited'] is None and p['conflict'] is None for p in parts)


def test_a_source_that_cannot_be_read_is_a_gap_part_and_a_chart_without_a_drawing_says_why():
    def denied(src):
        raise NoAccess('not yours')
    asset = template()
    asset['blocks'] = [{'id': 'ta', 'type': 'table', 'source': {'kind': 'assets', 'asset_type': 'Server'}, 'columns': [{'field': 'Name'}]}] + asset['blocks'][-2:]
    parts, found = g.build_parts(asset, {'period': 'Last week'}, denied, now=T0)
    gaps = by_type(parts, 'gap')
    assert gaps and gaps[0]['generated']['text'] == 'No access to this data' and gaps[0]['source'] == 'Project Manager assets: Server' and found['gaps'] == 1
    chart = by_type(parts, 'chart_unavailable')[0]
    assert chart['generated']['reason'] == 'Analytics displays are not drawn in this report' and chart['generated']['alt'] == 'Uptime by host over the period'

    def drawn(block, columns, rows):
        return b'\x89PNG\r\n\x1a\n' + b'x' * 10
    seen = []

    def provider(src):
        seen.append(src['kind'])
        return ['x', 'y'], [['a', '1']]
    parts, _f = g.build_parts(template(), {'period': 'Last week'}, provider, now=T0, charts=drawn)
    assert by_type(parts, 'chart')[0]['generated']['width'] == 60 and 'display' in seen
    parts, _f = g.build_parts(template(), {'period': 'Last week'}, provider_for(None), now=T0, charts=drawn)
    assert by_type(parts, 'chart_unavailable')[0]['generated']['reason'] == 'not in this test'               # the display could not be read: the chart says why


def test_parts_become_the_document_the_writers_render_with_edits_prompts_and_signoff_shown():
    parts, _f = make()
    meta = Meta('Estate summary', 'Estate summary', 1, '2026-12-06 09:00 UTC', '2026-12-06 09:00 UTC', 'Dalton', 'Internal')
    md = write_markdown(g.parts_to_document(parts, meta)).text
    assert 'Estate summary: Last week' in md and 'To be written' in md and 'Waiting' in md and '| Total |  | 7 |' in md
    edited = g.edit_part(parts, parts[3]['key'], {'text': 'Customers could not log in for 40 minutes.'})
    signoff = [{'name': 'Ann', 'role': 'Head', 'state': 'approved', 'at': '2026-12-06T10:00:00Z', 'version': 1}]
    html = write_html(g.parts_to_document(edited, meta, signoff=signoff))
    assert 'Customers could not log in for 40 minutes.' in html and 'To be written' not in html and 'Approved' in html


def test_editing_a_part_keeps_what_was_generated_beside_it_and_putting_it_back_removes_the_edit():
    parts, _f = make()
    head = parts[0]['key']
    one = g.edit_part(parts, head, {'text': 'Our estate'})
    assert one[0]['edited'] == {'level': 1, 'text': 'Our estate'} and one[0]['generated']['text'] == 'Estate summary: Last week'
    assert one[0]['edited_from'] == parts[0]['generated'] and parts[0]['edited'] is None            # the original list is untouched
    back = g.edit_part(one, head, {'text': 'Estate summary: Last week'})
    assert back[0]['edited'] is None and 'edited_from' not in back[0]
    assert g.revert_part(one, head)[0]['edited'] is None
    for kind_key, content in ((parts[0]['key'], {'text': ''}), (parts[0]['key'], {'text': 'a\nb'}), (parts[1]['key'], {'runs': []}), (parts[3]['key'], {'text': 'x' * 8001}),
                              (parts[2]['key'], {'text': 'x'}), ('nope', {'text': 'x'})):
        with pytest.raises(g.EditError):
            g.edit_part(parts, kind_key, content)
    para = g.edit_part(parts, parts[1]['key'], {'runs': [{'text': 'Prepared by ', 'bold': True}, {'text': 'Dalton'}]})
    assert para[1]['edited']['runs'][0] == {'text': 'Prepared by ', 'bold': True, 'italic': False}


def test_what_a_person_writes_is_marked_theirs_can_move_and_be_removed_but_generated_parts_cannot():
    parts, _f = make()
    first = parts[0]['key']
    added = g.add_written(parts, first, 'paragraph', {'runs': [{'text': 'My note'}]}, 'w1')
    assert added[1]['key'] == 'w1' and added[1]['origin'] == 'written' and added[1]['generated'] is None and added[1]['edited']['runs'][0]['text'] == 'My note'
    at_start = g.add_written(parts, None, 'heading', {'text': 'Cover', 'level': 1}, 'w2')
    assert at_start[0]['key'] == 'w2' and at_start[0]['edited']['level'] == 1
    moved = g.move_written(added, 'w1', 1)
    assert [p['key'] for p in moved][:3] == [first, parts[1]['key'], 'w1']
    assert g.move_written(added, 'w1', -5) == added
    assert [p['key'] for p in g.remove_written(added, 'w1')] == [p['key'] for p in parts]
    for call in (lambda: g.remove_written(parts, first), lambda: g.move_written(parts, first, 1), lambda: g.add_written(parts, first, 'table', {}, 'w3'),
                 lambda: g.revert_part(added, 'w1'), lambda: g.edit_part_written(parts, first, {'text': 'x'})):
        with pytest.raises(g.EditError):
            call()


def test_regenerating_keeps_an_edit_when_the_generated_text_under_it_is_unchanged_and_reports_a_conflict_when_it_changed():
    parts, _f = make()
    head, para = parts[0]['key'], parts[1]['key']
    mine = g.edit_part(parts, head, {'text': 'Our estate'})
    mine = g.edit_part(mine, para, {'runs': [{'text': 'My paragraph'}]})
    same, _f = make(now=T0)                                                            # the same data at the same time: nothing under the edits changed
    merged, summary = g.merge(mine, same)
    assert summary == {'conflicts': 0, 'kept_edits': 2, 'new_parts': 0, 'dropped_parts': 0}
    assert merged[0]['edited']['text'] == 'Our estate' and merged[0]['conflict'] is None
    changed, _f = make(params={'period': 'Last month', 'owner': 'Ann'}, now=T1)
    merged, summary = g.merge(mine, changed)
    assert summary['conflicts'] == 2 and summary['kept_edits'] == 0                      # the heading (the period) and the paragraph (the generated time) changed
    assert merged[0]['edited']['text'] == 'Our estate' and merged[0]['conflict']['new']['text'] == 'Estate summary: Last month'
    assert merged[0]['conflict']['mine']['text'] == 'Our estate' and merged[0]['as_of'] == '2026-12-06T11:00:00Z'
    assert merged[1]['edited']['runs'][0]['text'] == 'My paragraph' and merged[1]['conflict']['new']['runs'][-1]['text'].endswith('11:00 UTC')


def test_a_prompted_answer_always_survives_and_new_and_dropped_parts_are_counted():
    parts, _f = make()
    answered = g.edit_part(parts, parts[3]['key'], {'text': 'Forty minutes.'})
    raw = template()
    raw['blocks'] = [b for b in raw['blocks'] if b['type'] != 'chart']
    raw['blocks'].append({'type': 'text', 'content': 'A new closing note'})
    fresh, _f = make(raw, now=T1)
    merged, summary = g.merge(answered, fresh)
    assert summary == {'conflicts': 0, 'kept_edits': 1, 'new_parts': 1, 'dropped_parts': 1}
    assert by_type(merged, 'prompt')[0]['edited']['text'] == 'Forty minutes.' and not by_type(merged, 'chart_unavailable')
    assert merged[-1]['generated']['runs'][0]['text'] == 'A new closing note'
    # an edited part whose block is gone stays, marked as an orphan the person decides about
    edited_chart = copy.deepcopy(parts)
    edited_chart[0]['edited'] = {'level': 1, 'text': 'Kept heading'}
    raw2 = template()
    raw2['blocks'] = raw2['blocks'][1:]
    merged, summary = g.merge(edited_chart, make(raw2, now=T1)[0])
    assert merged[-1]['orphan'] is True and merged[-1]['edited']['text'] == 'Kept heading' and summary['kept_edits'] == 1


def test_written_parts_stay_after_the_part_they_followed_through_a_regeneration():
    parts, _f = make()
    anchor = parts[2]['key']
    mine = g.add_written(parts, anchor, 'paragraph', {'runs': [{'text': 'Remark on the table'}]}, 'w1')
    mine = g.add_written(mine, None, 'heading', {'text': 'Cover', 'level': 1}, 'w0')
    fresh, _f = make(now=T0)
    merged, _s = g.merge(mine, fresh)
    keys = [p['key'] for p in merged]
    assert keys[0] == 'w0' and keys.index('w1') == keys.index(anchor) + 1
    raw = template()
    raw['blocks'] = [b for b in raw['blocks'] if b['type'] != 'table'][:2]
    merged, _s = g.merge(mine, make(raw, now=T1)[0])
    assert merged[-1]['key'] == 'w1'                                                         # its anchor is gone: it goes to the end rather than being lost


def test_a_conflict_is_resolved_by_keeping_taking_or_showing_both_and_nothing_else_is_accepted():
    parts, _f = make()
    mine = g.edit_part(parts, parts[0]['key'], {'text': 'Our estate'})
    merged, _s = g.merge(mine, make(params={'period': 'Last month', 'owner': 'Ann'}, now=T1)[0])
    head = merged[0]['key']
    kept = g.resolve_conflict(merged, head, 'keep_mine')
    assert kept[0]['conflict'] is None and kept[0]['edited']['text'] == 'Our estate' and kept[0]['edited_from']['text'] == 'Estate summary: Last month'
    taken = g.resolve_conflict(merged, head, 'take_new')
    assert taken[0]['edited'] is None and 'edited_from' not in taken[0] and taken[0]['generated']['text'] == 'Estate summary: Last month'
    both = g.resolve_conflict(merged, head, 'show_both')
    assert both[0]['edited']['text'] == 'Our estate' and both[1]['origin'] == 'written' and both[1]['edited']['text'] == 'Estate summary: Last month'
    again, _s = g.merge(kept, make(params={'period': 'Last month', 'owner': 'Ann'}, now=T1)[0])
    assert again[0]['conflict'] is None                                                         # resolved: the same generation no longer conflicts
    for call in (lambda: g.resolve_conflict(merged, head, 'whatever'), lambda: g.resolve_conflict(kept, head, 'keep_mine'), lambda: g.resolve_conflict(merged, 'nope', 'keep_mine')):
        with pytest.raises(g.EditError):
            call()


def test_refreshing_one_block_alone_leaves_the_rest_as_they_were_and_flags_the_report_mixed():
    parts, _f = make()
    assert g.is_mixed(parts) is False
    rows = [['db-9', 'core', '97.0', '9']]
    fresh, _f = make(rows=rows, now=T1)
    table_block = parts[2]['block_id']
    mixed = g.refresh_selected(parts, fresh, {table_block})
    assert mixed[2]['as_of'] == '2026-12-06T11:00:00Z' and mixed[2]['generated']['rows'][0][0] == 'db-9'
    assert mixed[0]['as_of'] == '2026-12-06T09:00:00Z' and g.is_mixed(mixed) is True
    merged, _s = g.merge(parts, mixed)
    assert merged[0]['as_of'] == '2026-12-06T09:00:00Z' and g.is_mixed(merged) is True


def test_prompts_needed_to_send_and_sensitive_parts_are_listed():
    raw = template()
    raw['blocks'][1]['sensitive'] = True
    parts, found = make(raw)
    assert g.unfilled_prompts(parts) == [parts[3]['key']] and found['sensitive'] == 1
    assert g.sensitive_parts(parts) == [{'key': parts[1]['key'], 'kind': 'paragraph'}]
    assert g.unfilled_prompts(g.edit_part(parts, parts[3]['key'], {'text': '  '})) == [parts[3]['key']]
    assert g.unfilled_prompts(g.edit_part(parts, parts[3]['key'], {'text': 'Done'})) == []
