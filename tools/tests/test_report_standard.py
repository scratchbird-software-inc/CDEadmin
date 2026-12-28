"""The five standard templates and the copy and update flow (docs/REPORTING.md section 10, RP-D13, RP-D27)."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.report_templates import standard  # noqa: E402
from pgadmin.cdeadmin.report_templates.model import normalize  # noqa: E402
from pgadmin.cdeadmin.report_templates.generate import build_parts  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable  # noqa: E402
from datetime import datetime, timezone  # noqa: E402


def test_the_five_standard_templates_are_valid_stable_and_every_data_section_names_a_real_source():
    cat = standard.catalog()
    assert [c['key'] for c in cat] == ['incident', 'access_review', 'asset_register', 'estate_summary', 'availability_health'] and all(c['standard'] and c['version'] == standard.VERSION for c in cat)
    for c in cat:
        once = standard.get(c['key'])
        assert normalize(once) == once and standard.get(c['key']) == once                  # same ids every time: an update can compare by id
        assert once['blocks'][-1]['type'] == 'sign_off' and once['blocks'][0]['type'] == 'heading'
        ids = [b['id'] for b in once['blocks']]
        assert len(ids) == len(set(ids))
    with pytest.raises(KeyError):
        standard.get('nope')


def test_a_section_with_no_source_yet_says_so_and_nothing_is_invented():
    parts, found = build_parts(standard.get('estate_summary'), {'period': '2026-11-30 to 2026-12-06'}, lambda source: (_ for _ in ()).throw(SourceUnavailable('not here')),
                               now=datetime(2026, 12, 6, tzinfo=timezone.utc), author='dalton', version=1)
    text = ' '.join(str(p['generated']) for p in parts)
    assert 'Not available yet' not in text                                           # version 2: incidents and backup proof are real sources, not written-in gaps
    gaps = [p for p in parts if p['kind'] == 'gap']
    assert len(gaps) >= 4 and all(g['source'] for g in gaps) and found is not None and all('not here' in str(g['generated']) for g in gaps[-3:])
    access, _ = build_parts(standard.get('access_review'), {'server': '1'}, lambda source: (_ for _ in ()).throw(SourceUnavailable('this engine has no principals')),
                            now=datetime(2026, 12, 6, tzinfo=timezone.utc), author='d', version=1)
    assert any('this engine has no principals' in str(p['generated']) for p in access if p['kind'] == 'gap')
    assert [p for p in access if p['sensitive']]                                            # the account list is sensitive


def test_a_copy_is_its_own_template_that_remembers_the_standard_version_and_each_block():
    c = standard.copy_of('asset_register', 'Our register')
    assert c['name'] == 'Our register' and c['copied_from']['key'] == 'asset_register' and c['copied_from']['version'] == standard.VERSION
    assert set(c['copied_from']['blocks']) == {b['id'] for b in c['blocks']} and normalize(c) == c
    assert standard.update_plan(c)['available'] is False and 'newest' in standard.update_plan(c)['reason']
    assert standard.update_plan(standard.get('incident'))['reason'] == 'This template is not a copy of a standard template.'


def newer(monkeypatch):
    monkeypatch.setattr(standard, 'VERSION', standard.VERSION + 1)
    original = standard.BUILDERS['asset_register']

    def builder():
        t = original()
        for b in t['blocks']:
            if b['id'] == 'title':
                b['text'] = [{'text': 'Asset register and expiries'}]
            if b['id'] == 'licences':
                b['caption'] = 'Licences and subscriptions'
        t['blocks'] = [b for b in t['blocks'] if b['id'] not in ('domains-h', 'domains')]
        t['blocks'].insert(2, {'id': 'summary', 'type': 'text', 'content': 'Generated from the asset registry.'})
        return t
    monkeypatch.setitem(standard.BUILDERS, 'asset_register', builder)


def test_an_update_compares_block_by_block_using_which_side_changed_and_never_merges_by_itself(monkeypatch):
    mine = standard.copy_of('asset_register')
    for b in mine['blocks']:
        if b['id'] == 'licences':
            b['caption'] = 'Our licences'                                                   # changed here and in the standard
        if b['id'] == 'servers':
            b['caption'] = 'Our servers'                                                    # changed only here
    mine = normalize(mine)
    base = standard.VERSION
    newer(monkeypatch)
    plan = standard.update_plan(mine)
    status = {r['id']: r['status'] for r in plan['blocks']}
    assert plan['available'] and (plan['from_version'], plan['to_version']) == (base, base + 1)
    assert status['title'] == 'changed_by_standard' and status['licences'] == 'both_changed' and status['servers'] == 'changed_by_you' and status['summary'] == 'added'
    assert status['domains'] == 'removed_by_standard' and status['databases'] == 'unchanged'
    with pytest.raises(ValueError, match='Choose keep mine'):
        standard.apply_update(mine, {})                                                     # a block both sides changed needs a decision
    with pytest.raises(ValueError, match='A choice is'):
        standard.apply_update(mine, {'licences': 'x', 'domains': 'keep_mine', 'domains-h': 'keep_mine'})
    done = standard.apply_update(mine, {'licences': 'show_both', 'domains': 'take_new', 'domains-h': 'take_new'})
    by = {b['id']: b for b in done['blocks']}
    assert by['title']['text'] == [{'text': 'Asset register and expiries'}] and by['summary']['type'] == 'text' and 'domains' not in by and 'domains-h' not in by
    assert by['servers']['caption'] == 'Our servers' and by['licences']['caption'] == 'Our licences' and by['licences-new']['caption'] == 'Licences and subscriptions'
    assert done['copied_from']['version'] == base + 1 and done['name'] == mine['name']
    again = standard.update_plan(done)
    assert again['available'] is False
    kept = standard.apply_update(mine, {'licences': 'keep_mine', 'domains': 'keep_mine', 'domains-h': 'keep_mine'})
    assert 'domains' in {b['id'] for b in kept['blocks']} and {b['id']: b for b in kept['blocks']}['licences']['caption'] == 'Our licences'
    taken = standard.apply_update(mine, {'licences': 'take_new', 'domains': 'take_new', 'domains-h': 'take_new'})
    assert {b['id']: b for b in taken['blocks']}['licences']['caption'] == 'Licences and subscriptions'
