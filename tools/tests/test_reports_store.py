"""Generated reports: store, editing, regeneration, review and sign-off (RP-RPT, RP-D9 to RP-D11, RP-D17 to RP-D19) on a real embedded Firebird file."""
import copy
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.report_engine import write_markdown  # noqa: E402
from pgadmin.cdeadmin.report_templates.model import TemplateError  # noqa: E402
from pgadmin.cdeadmin.report_templates.reports import Reports  # noqa: E402
from pgadmin.cdeadmin.report_templates.store import (ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportStoreNotFound,  # noqa: E402
                                                     ReportTemplates)
from test_report_templates import template as raw_template  # noqa: E402


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        self.now += timedelta(minutes=5)
        return self.now


@pytest.fixture()
def world(tmp_path):
    store = ReportTemplates(tmp_path / 'reports.fdb', clock=Clock())
    made = store.create(7, 'Estate summary', raw_template())
    return store, Reports(store), made


def provider(src):
    raise AssertionError('this template reads only its own sample data')


def generate(world, user=7, **kw):
    store, reports, made = world
    return reports.generate(user, made['id'], {'period': 'Last week', 'owner': 'Ann'}, provider, author='dalton', **kw)


def part(report, kind, nth=0):
    return [p for p in report['parts'] if p['kind'] == kind][nth]


def test_a_report_is_generated_as_wip_with_one_data_time_its_template_frozen_and_the_approvers_named(world):
    report = generate(world)
    assert (report['status'], report['version'], report['revision'], report['owner_id']) == ('WIP', 1, 1, 7)
    assert report['template_version'] == 1 and report['template']['name'] == 'Estate summary' and report['params'] == {'period': 'Last week', 'owner': 'Ann'}
    assert report['name'].startswith('Estate summary, 2026-12-06') and report['mixed'] is False and report['unfilled_prompts'] == 1
    assert [(e['name'], e['state']) for e in report['signoff']] == [('Ann', 'pending')] and report['found']['prompts'] == 1
    assert world[1].list()[0]['id'] == report['id'] and world[1].list(status='DRAFT') == []
    world[0].update(7, world[2]['id'], dict(world[2]['template'], description='changed later'), 1)
    assert world[1].get(report['id'])['template']['description'] == ''                    # a later change of the template never changes a report
    with pytest.raises(TemplateError):
        world[1].generate(7, world[2]['id'], {'period': 'Never'}, provider)
    with pytest.raises(ReportStoreNotFound):
        world[1].get('11111111-1111-4111-8111-111111111111')


def test_editing_keeps_generated_and_written_text_apart_and_a_stale_save_is_refused(world):
    _s, reports, _m = world
    report = generate(world)
    head = part(report, 'heading')['key']
    edited = reports.edit_part(7, report['id'], report['revision'], head, {'text': 'Our estate'})
    assert edited['revision'] == 2 and part(edited, 'heading')['edited']['text'] == 'Our estate' and part(edited, 'heading')['generated']['text'] != 'Our estate'
    with pytest.raises(ReportStoreConflict, match='now revision 2'):
        reports.edit_part(8, report['id'], report['revision'], head, {'text': 'Too late'})
    written = reports.add_written(7, report['id'], 2, head, 'paragraph', {'runs': [{'text': 'My note'}]})
    key = written['parts'][1]['key']
    assert written['parts'][1]['origin'] == 'written' and written['revision'] == 3
    moved = reports.move_written(7, report['id'], 3, key, 1)
    assert moved['parts'][2]['key'] == key
    assert [p['key'] for p in reports.remove_written(7, report['id'], 4, key)['parts']] == [p['key'] for p in report['parts']]
    with pytest.raises(ReportStoreError, match='generated'):
        reports.remove_written(7, report['id'], 5, head)
    answered = reports.edit_part(7, report['id'], 5, part(report, 'prompt')['key'], {'text': 'Forty minutes.'})
    assert answered['unfilled_prompts'] == 0
    assert reports.rename(7, report['id'], 6, 'Q4 estate')['name'] == 'Q4 estate'
    with pytest.raises(ReportStoreError):
        reports.rename(7, report['id'], 7, 'a\nb')


def test_regenerating_keeps_edits_reports_conflicts_and_a_conflict_blocks_sign_off_until_resolved(world):
    _s, reports, _m = world
    report = generate(world)
    head, para = part(report, 'heading')['key'], part(report, 'paragraph')['key']
    r = reports.edit_part(7, report['id'], report['revision'], head, {'text': 'Our estate'})
    r = reports.edit_part(7, report['id'], r['revision'], para, {'runs': [{'text': 'My paragraph'}]})
    again = reports.regenerate(7, report['id'], r['revision'], provider)
    # the heading's generated text did not change under the edit; the paragraph carries the generated time, which did
    assert again['merge'] == {'conflicts': 1, 'kept_edits': 1, 'new_parts': 0, 'dropped_parts': 0} and again['as_of'] > report['as_of']
    assert part(again, 'heading')['edited']['text'] == 'Our estate' and part(again, 'paragraph')['edited']['runs'][0]['text'] == 'My paragraph'
    assert again['conflicts'] == 1 and part(again, 'paragraph')['conflict']['new']['runs'][-1]['text'].endswith('UTC')
    d = reports.set_status(7, report['id'], 'DRAFT', again['revision'])
    d = reports.edit_part(7, report['id'], d['revision'], part(d, 'prompt')['key'], {'text': 'Done'})
    with pytest.raises(ReportStoreError, match='Resolve the conflicts'):
        reports.set_status(7, report['id'], 'PENDING', d['revision'])
    solved = reports.resolve_conflict(7, report['id'], d['revision'], para, 'keep_mine')
    assert solved['conflicts'] == 0 and part(solved, 'paragraph')['edited']['runs'][0]['text'] == 'My paragraph'
    assert reports.set_status(7, report['id'], 'PENDING', solved['revision'])['status'] == 'PENDING'
    with pytest.raises(ReportStoreForbidden, match='never refreshes'):
        reports.regenerate(7, report['id'], solved['revision'] + 1, provider)


def test_refreshing_one_block_alone_flags_the_report_mixed_and_a_pending_report_is_not_regenerated(world):
    _s, reports, _m = world
    report = generate(world)
    table_block = part(report, 'table')['block_id']
    mixed = reports.regenerate(7, report['id'], report['revision'], provider, only={table_block})
    assert mixed['mixed'] is True and mixed['as_of'] == report['as_of']                  # the report's own data time is not moved by a partial refresh
    assert part(mixed, 'table')['as_of'] > part(mixed, 'heading')['as_of']
    full = reports.regenerate(7, report['id'], mixed['revision'], provider)
    assert full['mixed'] is False and full['as_of'] > report['as_of']


def test_status_steps_need_the_report_to_be_ready_and_approvers_named(world):
    _s, reports, _m = world
    report = generate(world)
    with pytest.raises(ReportStoreError, match='cannot go from WIP to PENDING'):
        reports.set_status(7, report['id'], 'PENDING', report['revision'])
    d = reports.set_status(7, report['id'], 'DRAFT', report['revision'])
    with pytest.raises(ReportStoreError, match='prompted fields'):
        reports.set_status(7, report['id'], 'PENDING', d['revision'])
    d = reports.edit_part(7, report['id'], d['revision'], part(d, 'prompt')['key'], {'text': 'Done'})
    p = reports.set_status(7, report['id'], 'PENDING', d['revision'])
    assert p['status'] == 'PENDING'
    with pytest.raises(ReportStoreForbidden, match='awaiting sign-off'):
        reports.edit_part(7, report['id'], p['revision'], part(p, 'heading')['key'], {'text': 'sneaky'})
    with pytest.raises(ReportStoreForbidden):
        reports.add_approver(7, report['id'], p['revision'], 'Bo')
    with pytest.raises(ReportStoreError, match='one of'):
        reports.set_status(7, report['id'], 'DONE', p['revision'])
    bare = world[0].create(7, 'No approvers', {'name': 'No approvers', 'blocks': [{'type': 'text', 'content': 'x'}]})
    r2 = reports.generate(7, bare['id'], {}, provider)
    d2 = reports.set_status(7, r2['id'], 'DRAFT', r2['revision'])
    with pytest.raises(ReportStoreError, match='at least one approver'):
        reports.set_status(7, r2['id'], 'PENDING', d2['revision'])
    d2 = reports.add_approver(7, r2['id'], d2['revision'], 'Bo', 'Reviewer')
    assert reports.set_status(7, r2['id'], 'PENDING', d2['revision'])['signoff'][0]['name'] == 'Bo'


def ready(world, extra=None):
    """A report awaiting sign-off by Ann (from the template) and the people in ``extra``."""
    _s, reports, _m = world
    report = generate(world)
    d = reports.set_status(7, report['id'], 'DRAFT', report['revision'])
    d = reports.edit_part(7, report['id'], d['revision'], part(d, 'prompt')['key'], {'text': 'Done'})
    for name in extra or []:
        d = reports.add_approver(7, report['id'], d['revision'], name)
    return reports.set_status(7, report['id'], 'PENDING', d['revision'])


def test_sign_off_is_in_order_records_person_time_and_version_and_the_author_cannot_approve_their_own_report(world):
    _s, reports, _m = world
    p = ready(world, ['Bo'])
    with pytest.raises(ReportStoreForbidden, match='permission'):
        reports.sign(8, p['id'], p['revision'], 'approve', can_sign=False)
    with pytest.raises(ReportStoreForbidden, match='generated a report cannot approve'):
        reports.sign(7, p['id'], p['revision'], 'approve', can_sign=True, username='dalton')
    with pytest.raises(ReportStoreForbidden, match='next approver is Ann'):
        reports.sign(8, p['id'], p['revision'], 'approve', can_sign=True, username='bo', known_users=frozenset({'ann', 'bo'}))
    first = reports.sign(8, p['id'], p['revision'], 'approve', can_sign=True, username='ann', known_users=frozenset({'ann', 'bo'}))
    assert first['status'] == 'PENDING' and first['signoff'][0]['state'] == 'approved' and first['signoff'][0]['by'] == 8 and first['signoff'][0]['version'] == 1
    assert first['signoff'][0]['at'] and first['signoff'][1]['state'] == 'pending' and first['approvals'] == {'done': 1, 'total': 2}
    last = reports.sign(9, p['id'], first['revision'], 'approve', can_sign=True, username='bo', known_users=frozenset({'ann', 'bo'}))
    assert last['status'] == 'APPROVED' and last['approvals'] == {'done': 2, 'total': 2}
    with pytest.raises(ReportStoreError, match='Only a report awaiting sign-off'):
        reports.sign(8, p['id'], last['revision'], 'approve', can_sign=True)
    with pytest.raises(ReportStoreForbidden, match='not deleted'):
        reports.delete(7, p['id'], last['revision'])
    assert [e['action'] for e in reports.events(p['id'])][:2] == ['approve', 'approve']
    assert 'Approved' in write_markdown(reports.document(p['id'])[0]).text


def test_a_name_from_the_local_list_may_be_signed_by_anyone_with_the_permission_and_the_template_can_allow_the_author(world):
    _s, reports, _m = world
    p = ready(world)
    approved = reports.sign(8, p['id'], p['revision'], 'approve', can_sign=True, username='someone_else')                  # 'Ann' is not a user name: a local list name
    assert approved['status'] == 'APPROVED' and approved['signoff'][0]['by'] == 8
    t = raw_template()
    for b in t['blocks']:
        if b['type'] == 'sign_off':
            b['self_approval'] = True
    own = world[0].create(7, 'Self sign', t)
    r = reports.generate(7, own['id'], {'period': 'Last week'}, provider)
    d = reports.set_status(7, r['id'], 'DRAFT', r['revision'])
    d = reports.edit_part(7, r['id'], d['revision'], part(d, 'prompt')['key'], {'text': 'x'})
    p2 = reports.set_status(7, r['id'], 'PENDING', d['revision'])
    assert reports.sign(7, r['id'], p2['revision'], 'approve', can_sign=True, username='dalton')['status'] == 'APPROVED'


def test_asking_for_changes_needs_a_note_returns_the_report_to_draft_and_clears_nothing_already_approved_until_it_is_edited(world):
    _s, reports, _m = world
    p = ready(world, ['Bo'])
    with pytest.raises(ReportStoreError, match='what needs to change'):
        reports.sign(8, p['id'], p['revision'], 'changes', can_sign=True)
    first = reports.sign(8, p['id'], p['revision'], 'approve', can_sign=True)
    back = reports.sign(9, p['id'], first['revision'], 'changes', can_sign=True, note='The impact is vague.')
    assert back['status'] == 'DRAFT' and back['signoff'][1]['state'] == 'changes_requested' and back['signoff'][1]['note'] == 'The impact is vague.'
    edited = reports.edit_part(7, p['id'], back['revision'], part(back, 'prompt')['key'], {'text': 'Forty minutes, all customers.'})
    assert edited['status'] == 'DRAFT'
    again = reports.set_status(7, p['id'], 'PENDING', edited['revision'])
    assert [e['state'] for e in again['signoff']] == ['pending', 'pending']                 # asking for changes starts the round again, in order


def test_editing_an_approved_report_clears_the_approvals_and_starts_the_next_version_at_wip(world):
    _s, reports, _m = world
    p = ready(world)
    approved = reports.sign(8, p['id'], p['revision'], 'approve', can_sign=True)
    assert (approved['status'], approved['version']) == ('APPROVED', 1)
    with pytest.raises(ReportStoreForbidden, match='approved report is not refreshed'):
        reports.regenerate(7, p['id'], approved['revision'], provider)
    edited = reports.edit_part(7, p['id'], approved['revision'], part(approved, 'heading')['key'], {'text': 'Revised'})
    assert (edited['status'], edited['version']) == ('WIP', 2) and [e['state'] for e in edited['signoff']] == ['pending']
    assert [e['action'] for e in reports.events(p['id'])][0] == 'new_version'


def test_delete_is_refused_in_review_and_kept_reports_stay_and_a_deleted_draft_disappears(world):
    _s, reports, _m = world
    d = generate(world)
    assert reports.delete(7, d['id'], d['revision']) == {'deleted': d['id']}
    assert reports.list() == []
    with pytest.raises(ReportStoreNotFound):
        reports.get(d['id'])
    p = ready(world)
    with pytest.raises(ReportStoreForbidden, match='not deleted'):
        reports.delete(7, p['id'], p['revision'])


def test_the_document_for_the_writers_shows_edits_prompts_and_the_record(world):
    _s, reports, _m = world
    report = generate(world)
    r = reports.edit_part(7, report['id'], report['revision'], part(report, 'prompt')['key'], {'text': 'Forty minutes.'})
    doc, row = reports.document(report['id'])
    md = write_markdown(doc).text
    assert 'Forty minutes.' in md and 'To be written' not in md and row['id'] == report['id'] and 'Estate summary' in md
