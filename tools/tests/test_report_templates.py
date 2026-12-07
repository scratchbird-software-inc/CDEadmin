"""The report template model and its preview (docs/REPORTING.md RP-TPL, RP-D20 to RP-D24, RP-D29, RP-D30). Pure Python: no database."""
import base64
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.report_engine import write_html, write_markdown  # noqa: E402
from pgadmin.cdeadmin.report_templates import model  # noqa: E402
from pgadmin.cdeadmin.report_templates.model import TemplateError, normalize  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import NoAccess, SourceUnavailable, build_document, clean_parameters  # noqa: E402

PNG = base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'\x00' * 16).decode()
SAMPLES = {'hosts': {'columns': ['host', 'team', 'uptime', 'incidents'],
                     'rows': [['db-1', 'core', '99.9', '2'], ['db-2', 'core', '98.5', '5'], ['db-3', 'data', '100', '0']]}}


def template(**over):
    base = {'name': 'Estate summary', 'classification': 'Internal', 'samples': SAMPLES,
            'parameters': [{'key': 'period', 'label': 'Period', 'type': 'choice', 'choices': ['Last week', 'Last month'], 'default': 'Last week', 'required': True},
                           {'key': 'owner', 'label': 'Owner', 'type': 'person'}],
            'blocks': [
                {'type': 'heading', 'level': 1, 'text': [{'text': 'Estate summary: '}, {'field': 'param:period'}]},
                {'type': 'text', 'content': [{'text': 'Prepared for '}, {'field': 'param:owner', 'bold': True}, {'text': ' on '}, {'field': 'meta:generated_at'}]},
                {'type': 'table', 'source': {'kind': 'sample', 'name': 'hosts'}, 'caption': 'Hosts',
                 'columns': [{'field': 'host', 'label': 'Host'}, {'field': 'uptime', 'label': 'Uptime', 'format': 'percent'},
                             {'field': 'incidents', 'label': 'Incidents', 'format': 'number'}],
                 'sort': [{'field': 'incidents', 'descending': True}], 'totals': ['incidents']},
                {'type': 'prompt', 'label': 'Impact', 'guidance': 'Who was affected and for how long?', 'needed_to_send': True},
                {'type': 'conditional', 'condition': {'kind': 'compare', 'source': {'kind': 'sample', 'name': 'hosts'}, 'field': 'incidents', 'op': 'greater', 'value': '3'},
                 'blocks': [{'type': 'text', 'content': 'At least one host had more than three incidents.'}]},
                {'type': 'repeat', 'source': {'kind': 'sample', 'name': 'hosts'}, 'group_by': 'team', 'blocks': [
                    {'type': 'heading', 'level': 2, 'text': [{'field': 'group:value'}]},
                    {'type': 'table', 'source': {'kind': 'sample', 'name': 'hosts'}, 'columns': [{'field': 'host'}]}]},
                {'type': 'chart', 'display': {'job_id': 'j1', 'display': 'uptime'}, 'alt': 'Uptime by host over the period', 'width': 60},
                {'type': 'sign_off', 'approvers': [{'name': 'Ann', 'role': 'Head of operations'}]},
            ]}
    base.update(over)
    return base


def bad(**patch):
    raw = copy.deepcopy(template())
    for path, value in patch.items():
        target = raw
        keys = path.split('.')
        for key in keys[:-1]:
            target = target[int(key)] if key.isdigit() else target[key]
        last = keys[-1]
        if value is ...:
            del target[int(last) if last.isdigit() else last]
        else:
            target[int(last) if last.isdigit() else last] = value
    return raw


# -- the model -------------------------------------------------------------------------------------------------------------------------------------------------------
def test_a_good_template_is_stored_in_its_normal_form_and_normalising_twice_changes_nothing():
    once = normalize(template())
    assert once['schema'] == model.SCHEMA and once['style']['body_size'] == 11 and once['blocks'][0]['id']
    assert normalize(once) == once
    assert [b['type'] for b in once['blocks']] == ['heading', 'text', 'table', 'prompt', 'conditional', 'repeat', 'chart', 'sign_off']
    assert once['blocks'][1]['content'][1] == {'field': 'param:owner', 'bold': True}
    assert once['blocks'][6]['width'] == 60 and once['blocks'][3]['needed_to_send'] is True


@pytest.mark.parametrize('patch, path', [
    ({'blocks.0.type': 'script'}, 'blocks[0].type'),
    ({'blocks.0.level': 9}, 'blocks[0].level'),
    ({'blocks.0.text': [{'field': 'param:nope'}]}, 'blocks[0].text[0].field'),
    ({'blocks.0.text': [{'field': 'group:value'}]}, 'blocks[0].text[0].field'),                 # a group field outside a repeat
    ({'blocks.0.text': [{'text': 'a', 'field': 'param:period'}]}, 'blocks[0].text[0]'),
    ({'blocks.0.text': [{'text': 'SELECT * FROM secret'}]}, 'blocks[0].text[0].text'),       # a template carries text, not statements
    ({'blocks.2.source': {'kind': 'sample', 'name': 'missing'}}, 'blocks[2].source.name'),
    ({'blocks.2.columns': []}, 'blocks[2].columns'),
    ({'blocks.2.sort': [{'field': 'nope'}]}, 'blocks[2].sort[0].field'),
    ({'blocks.2.totals': ['nope']}, 'blocks[2].totals[0]'),
    ({'blocks.2.max_rows': 0}, 'blocks[2].max_rows'),
    ({'blocks.4.condition': {'kind': 'compare', 'source': {'kind': 'sample', 'name': 'hosts'}, 'field': 'x', 'op': '=='}}, 'blocks[4].condition.op'),
    ({'blocks.4.condition': {'kind': 'parameter_equals', 'param': 'ghost', 'value': 'x'}}, 'blocks[4].condition.param'),
    ({'blocks.4.condition': {'kind': 'expression', 'code': '1+1'}}, 'blocks[4].condition.kind'),         # no free expressions (RP-D23)
    ({'blocks.6.alt': ''}, 'blocks[6].alt'),                                                           # alternative text is required (RP-D30)
    ({'blocks.6.width': 5}, 'blocks[6].width'),
    ({'blocks.7.approvers': []}, 'blocks[7].approvers'),
    ({'classification': 'Top secret'}, 'classification'),
    ({'name': ''}, 'name'),
    ({'parameters.0.key': 'Bad Key'}, 'parameters[0].key'),
    ({'parameters.0.default': 'Never'}, 'parameters[0].default'),
    ({'schema': 'other.v9'}, 'schema'),
    ({'surprise': True}, ''),
])
def test_a_template_that_is_wrong_is_refused_with_the_path_and_never_the_value(patch, path):
    with pytest.raises(TemplateError) as caught:
        normalize(bad(**patch))
    assert caught.value.path == path
    assert 'secret' not in str(caught.value) and 'SELECT' not in str(caught.value)                     # the message names the place, never the value


def test_a_repeat_goes_one_level_deep_and_blocks_cannot_nest_without_limit():
    inner = {'type': 'repeat', 'source': {'kind': 'sample', 'name': 'hosts'}, 'group_by': 'team', 'blocks': []}
    outer = {'type': 'repeat', 'source': {'kind': 'sample', 'name': 'hosts'}, 'group_by': 'team', 'blocks': [inner]}
    with pytest.raises(TemplateError, match='cannot hold another repeat'):
        normalize(template(blocks=[outer]))
    cond = {'type': 'conditional', 'condition': {'kind': 'parameter_equals', 'param': 'period', 'value': 'Last week'}, 'blocks': []}
    deep = copy.deepcopy(cond)
    deep['blocks'] = [copy.deepcopy(cond)]
    deep['blocks'][0]['blocks'] = [copy.deepcopy(cond)]
    with pytest.raises(TemplateError, match='nested too deeply'):
        normalize(template(blocks=[deep]))
    many = [{'type': 'page_break'}] * 201
    with pytest.raises(TemplateError, match='more than 200'):
        normalize(template(blocks=many))


def test_block_ids_are_kept_unique_and_images_are_checked():
    with pytest.raises(TemplateError, match='used by another block'):
        normalize(template(blocks=[{'id': 'a', 'type': 'page_break'}, {'id': 'a', 'type': 'page_break'}]))
    ok = normalize(template(blocks=[{'type': 'image', 'alt': 'Logo', 'media_type': 'image/png', 'data': PNG}]))
    assert ok['blocks'][0]['alt'] == 'Logo'
    for patch in ({'data': 'not base64!!'}, {'data': base64.b64encode(b'x' * (model.MAX_IMAGE_BYTES + 1)).decode()}, {'media_type': 'image/svg+xml'}, {'alt': ''}):
        with pytest.raises(TemplateError):
            normalize(template(blocks=[{'type': 'image', 'alt': 'Logo', 'media_type': 'image/png', 'data': PNG, **patch}]))


def test_styles_header_and_footer_are_picked_not_free_css():
    ok = normalize(template(style={'body_size': 12, 'colour': '#ABCDEF', 'spacing': 'compact'}, footer={'right': [{'field': 'page'}, {'text': ' of '}, {'field': 'pages'}]}))
    assert ok['style']['colour'] == '#abcdef' and ok['footer']['right'][0] == {'field': 'page'}
    for style in ({'colour': 'red; background:url(x)'}, {'sans': 'Arial}</style><script>'}, {'body_size': 40}, {'spacing': 'wide'}, {'extra': 1}):
        with pytest.raises(TemplateError):
            normalize(template(style=style))
    with pytest.raises(TemplateError, match='header or footer'):
        normalize(template(blocks=[{'type': 'text', 'content': [{'field': 'page'}]}]))


def test_sample_data_sets_are_small_and_well_formed():
    for samples in ({'hosts': {'columns': ['a'], 'rows': [['1', '2']]}}, {'hosts': {'columns': [], 'rows': []}}, {'Bad Name': {'columns': ['a'], 'rows': []}},
                    {'hosts': {'columns': ['a'], 'rows': [['x']] * 51}}):
        with pytest.raises(TemplateError):
            normalize(template(samples=samples, blocks=[]))


def test_sensitive_blocks_and_needed_prompts_are_listed_for_the_designer_and_the_send_preview():
    raw = template()
    raw['blocks'][2]['sensitive'] = True
    raw['blocks'][4]['blocks'][0]['sensitive'] = True
    stored = normalize(raw)
    assert [(s['type'], s['path']) for s in model.sensitive_blocks(stored)] == [('table', []), ('text', ['conditional'])]
    assert model.needed_prompts(stored) == [stored['blocks'][3]['id']]
    assert model.blank('Fresh')['blocks'][0]['text'] == [{'field': 'meta:title'}]


# -- the preview -----------------------------------------------------------------------------------------------------------------------------------------------------------
def render(raw=None, params=None, provider=None, mode='sample', include_sensitive=False):
    document, found = build_document(raw or template(), params, provider, mode=mode, author='Dalton', version=3)
    return document, found, write_html(document, include_sensitive=include_sensitive), write_markdown(document, include_sensitive=include_sensitive).text


def test_a_sample_preview_fills_fields_sorts_totals_and_marks_prompts_gaps_and_charts():
    document, found, html, md = render(params={'period': 'Last month', 'owner': 'Ann'})
    assert 'Estate summary: Last month' in md and 'Prepared for' in md and 'Ann' in md
    assert '(sample data)' in html
    assert md.index('db-2') < md.index('db-1') < md.index('db-3')                       # sorted by incidents, largest first
    assert '| Total |  | 7 |' in md                                                     # the incidents column is totalled: 2 + 5 + 0
    assert '99.9%' in md and '100.0%' in md
    assert 'At least one host had more than three incidents.' in md                    # db-2 has 5
    assert '### core' in md and '### data' in md and md.index('db-1', md.index('### core')) < md.index('### data')       # a section per team, its own rows
    assert 'Chart unavailable' in html and 'Uptime by host over the period' in html and 'Chart unavailable' in md
    assert 'Who was affected and for how long?' in html
    assert found == {'mode': 'sample', 'gaps': 0, 'prompts': 1, 'sensitive': 0, 'notes': []}


def test_a_condition_that_does_not_hold_hides_its_blocks_and_a_parameter_condition_reads_the_parameter():
    raw = template()
    raw['samples']['hosts']['rows'] = [['db-1', 'core', '99.9', '2']]
    _doc, _found, _html, md = render(raw)
    assert 'more than three incidents' not in md
    cond = {'type': 'conditional', 'condition': {'kind': 'parameter_equals', 'param': 'period', 'value': 'Last month'}, 'blocks': [{'type': 'text', 'content': 'Monthly note'}]}
    raw2 = template(blocks=[cond])
    assert 'Monthly note' in render(raw2, {'period': 'Last month'})[3]
    assert 'Monthly note' not in render(raw2, {'period': 'Last week'})[3]
    cond['condition']['negate'] = True
    assert 'Monthly note' in render(template(blocks=[cond]), {'period': 'Last week'})[3]


def test_real_data_comes_from_the_provider_and_a_source_that_cannot_be_read_is_a_visible_gap():
    asset_table = {'type': 'table', 'source': {'kind': 'assets', 'asset_type': 'Server'}, 'columns': [{'field': 'Name'}, {'field': 'Owner'}]}
    raw = template(blocks=[asset_table, asset_table])
    calls = []

    def provider(src):
        calls.append(src['asset_type'])
        return ['Name', 'Owner'], [['alpha', 'ann'], ['beta', 'bo']]
    document, found, html, md = render(raw, provider=provider, mode='data')
    assert md.count('alpha') == 2 and calls == ['Server', 'Server'] and found['gaps'] == 0

    def denied(src):
        raise NoAccess('the Server assets are not yours to read')
    _d, found, html, md = render(raw, provider=denied, mode='data')
    assert 'No access to this data' in html and found['gaps'] == 2 and 'alpha' not in md
    _d, found, html, _m = render(raw, provider=lambda s: (_ for _ in ()).throw(SourceUnavailable('the registry is not open')), mode='data')
    assert 'This data is not available: the registry is not open' in html
    _d, found, html, _m = render(raw, provider=provider, mode='sample')                                   # a sample preview never reaches real data
    assert found['gaps'] == 2 and calls == ['Server', 'Server']


def test_a_source_with_no_provider_behind_it_is_a_gap_with_its_reason_not_a_guess():
    raw = template(blocks=[{'type': 'table', 'source': {'kind': 'display', 'job_id': 'j1', 'display': 'd'}, 'columns': [{'field': 'x'}]}])
    _d, found, html, _m = render(raw, mode='data')
    assert 'This data is not available: no data provider' in html and found['gaps'] == 1


def test_sensitive_blocks_are_flagged_in_the_document_and_hidden_unless_included():
    raw = template()
    raw['blocks'][1]['sensitive'] = True
    _d, found, html_hidden, md_hidden = render(raw)
    _d, _f, html_shown, md_shown = render(raw, include_sensitive=True)
    assert found['sensitive'] == 1 and 'Prepared for' not in md_hidden and 'Prepared for' in md_shown
    assert 'Prepared for' not in html_hidden and 'Prepared for' in html_shown


def test_parameters_are_checked_and_unknown_ones_refused_by_name():
    t = normalize(template())
    assert clean_parameters(t, {}) == {'period': 'Last week'}
    for given, path in (({'period': 'Never'}, 'parameters.period'), ({'ghost': 'x'}, 'parameters.ghost'), ({'owner': 'a\nb'}, 'parameters.owner')):
        with pytest.raises(TemplateError) as caught:
            clean_parameters(t, given)
        assert caught.value.path == path
    t2 = normalize(template(parameters=[{'key': 'n', 'label': 'N', 'type': 'number', 'required': True}, {'key': 'd', 'label': 'D', 'type': 'date'}], blocks=[]))
    with pytest.raises(TemplateError, match='N is required'):
        clean_parameters(t2, {})
    for given in ({'n': 'x'}, {'n': '1', 'd': '2026-13-40'}):
        with pytest.raises(TemplateError):
            clean_parameters(t2, given)
    assert clean_parameters(t2, {'n': '2.5', 'd': '2026-12-06'}) == {'n': '2.5', 'd': '2026-12-06'}


def test_the_preview_refuses_a_bad_mode_and_a_bad_template_and_leaves_html_escaped():
    with pytest.raises(TemplateError):
        build_document(template(), {}, None, mode='live')
    with pytest.raises(TemplateError):
        build_document({'name': ''}, {}, None)
    raw = template(blocks=[{'type': 'text', 'content': '<script>alert(1)</script>'}])
    html = render(raw)[2]
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
