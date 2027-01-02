"""The status report (docs/STATUS_REPORT.md): the counting rules, that automation can lower a stage and never raise one, that the records are true to the code, and that the
notation's own verifier accepts every diagram (with a broken one as a control)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/status_report'))
import sbn  # noqa: E402
import status_report as sr  # noqa: E402

FILE = 'tools/status_report/status_report.py'
SCREEN, HOST = sr.JS_TESTS + 'A.spec.jsx::a', sr.PY_TESTS + 'test_a.py::test_a'


def evidence(text='def count(', side='host', **changes):
    return {'side': side, 'file': FILE, 'text': text, 'hash': sr.evidence_hash(FILE, text), **changes}


def control(state='working', **changes):
    base = {'id': 'x', 'label': 'X', 'state': state, 'complexity': 'simple', 'evidence': [evidence()] if state == 'working' else [], 'tests': [HOST] if state == 'working' else [], 'note': 'n'}
    return {**base, **changes}


def judged(*items, results=None):
    return [sr.judge(i, results or {'tests': {HOST: 'passed', SCREEN: 'passed'}}) for i in items]


def program(*buttons, drawings=('x', 'y')):
    keys = ('group', 'label', 'enabled', 'linked', 'icon')
    return {'bars': {'bar': [dict(zip(keys, b)) for b in buttons], 'other': []}, 'home': {}, 'drawings': {d: '<svg/>' for d in drawings}}


def area(*controls, dialogs=(), uses=(), **changes):
    return {'id': 'a', 'title': 'A', 'bars': ['bar'], 'controls': [{'tab': 'T', 'group': 'G', **c} for c in controls], 'dialogs': list(dialogs), 'uses': list(uses), **changes}


def graded(record, shown=None, shared=None, results=None):
    return sr.grade_area(record, results or {'tests': {HOST: 'passed'}}, shown or program(('G', 'X', True, True, 'x')), shared or {})


def test_a_button_that_is_drawn_and_clickable_but_not_linked_and_has_no_icon_is_half_done():
    """The owner's own example, 31 December 2026."""
    found = graded(area(control('missing')), program(('G', 'X', True, False, 'stand_in')))
    assert found['controls'][0]['elements'] == {'placed': True, 'clickable': True, 'works': False, 'icon': False}
    assert (found['percent'], found['stage']) == (50, 'partial')


def test_a_control_that_works_from_another_place_is_partial_and_a_dead_button_is_not_linked():
    assert graded(area(control()), program())['percent'] == 25
    assert graded(area(control()), program(('G', 'X', False, False, 'x')))['percent'] == 75
    assert graded(area(control()), program(('G', 'X', True, False, 'x')))['controls'][0]['elements']['works'] is False
    assert graded(area(control()))['stage'] == 'tested'


def test_a_shared_tool_is_judged_on_its_parts_alone_and_has_charts_of_its_own():
    tool = {'id': 't', 'title': 'T', 'parts': [control(complexity='moderate'), *(control('partly', id='p%d' % n, complexity='moderate') for n in range(8)), control('proposed', id='z')], 'depends_on': []}
    found = sr.assess('notation_tools', [tool], {'tests': {HOST: 'passed'}})
    assert (found['percent'], found['totals']['accepted'], found['totals']['proposed']) == (11, 9, 1)     # partly there does not count
    assert [n for n in sbn.book(found, {}).names if n.startswith('tool-')] == ['tool-t-1', 'tool-t-2']


def test_the_same_control_can_be_further_along_in_another_work_area():
    shown = program(('G', 'X', True, True, 'x'))
    assert graded(area(control()), shown)['percent'] == 100 and graded(area(control(), bars=['other']), shown)['percent'] == 25


def test_a_button_is_matched_by_group_or_by_a_label_that_can_mean_only_one_control():
    shown = program(('H', 'X', True, True, 'x'))
    assert graded(area(control()), shown)['percent'] == 100
    two = area(control(), control(id='y', group='K'))
    assert [c['elements']['placed'] for c in graded(two, shown)['controls']] == [False, False]
    named = area(control(label='Named otherwise', button=['bar', 'H', 'X']))
    assert graded(named, shown)['controls'][0]['elements']['placed'] is True


def test_a_level_is_weighted_by_the_number_and_the_complexity_of_what_is_in_it():
    """The owner's own example, 31 December 2026: a hundred simple controls outweigh five, and two complex tasks can outweigh both."""
    def group(name, n, complexity):
        return [control('missing', id=name + str(i), label=name + str(i), group=name, complexity=complexity) for i in range(n)]
    found = graded(area(*group('Many', 100, 'simple'), *group('Few', 5, 'simple'), *group('Hard', 2, 'major')), program())
    weights = {line['title']: line['weight'] for line in found['lines']}
    assert weights['Hard'] > weights['Many'] > weights['Few'] and found['weight'] == sum(weights.values())


def test_every_level_is_the_weighted_average_of_its_line_items():
    dialog = {'id': 'd', 'title': 'D', 'parts': [control(id=str(n)) for n in range(4)] + [control('missing', id='m')]}
    record = area(control(), control('missing', id='y', label='Y', group='K', complexity='moderate'), control('proposed', id='z'), dialogs=[dialog])
    found = graded(record)                      # G 100 % of 1, K 0 % of 5, the dialog 80 % of 5
    assert [(line['percent'], line['weight']) for line in found['lines']] == [(100, 1), (0, 5), (80, 5)] and found['percent'] == 45
    assert found['totals']['proposed'] == 1
    whole = graded(area(control(complexity='complex')))
    assert sr.grade_module([whole, found])['percent'] == 80      # 20 of 20 and 5 of 11
    assert sr.percent(sr.Fraction(299, 300)) == 99               # never shown as 100


def test_a_button_nobody_recorded_is_reported():
    shown = program(('G', 'X', True, True, 'x'), ('G', 'New thing', True, True, 'y'), ('G', 'Go', True, True, 'y'))
    assert graded(area(control(), other_buttons={'Go': 'Opens this work area.'}), shown)['unrecorded'] == ['G, New thing']


def test_a_shared_dialog_is_one_line_item_where_it_can_be_reached():
    shared = {'d': sr.grade_dialog({'id': 'd', 'title': 'D', 'parts': [control(), control('missing', id='y')]}, {'tests': {HOST: 'passed'}})}
    reached = graded(area(control(), uses=[control(dialog='d', tests=[])]), shared=shared)
    assert [(line['kind'], line['percent']) for line in reached['lines']] == [('group', 100), ('shared', 50)] and reached['percent'] == 66
    assert graded(area(control(), uses=[control('missing', dialog='d')]), shared=shared)['percent'] == 33


@pytest.mark.parametrize('outcome', ['failed', 'skipped', 'not run'])
def test_only_a_test_that_passed_is_proof(outcome):
    assert judged(control())[0]['tested'] is True
    assert judged(control(), results={'tests': {HOST: outcome}})[0]['tested'] is False
    both = control(evidence=[evidence(), evidence(side='screen')])
    assert judged(both)[0]['proof'] == {'screen': 'no test', 'host': 'passed'} and judged(both)[0]['tested'] is False
    assert judged(control(evidence=[evidence(), evidence(side='screen')], tests=[HOST, SCREEN]))[0]['tested'] is True


def test_code_that_disappears_stops_a_control_counting_and_code_that_changes_is_reported():
    lost = judged(control(evidence=[evidence(text='no such text in the file', hash='0')]))[0]
    assert lost['state'] == 'missing' and lost['lost'] and not lost['tested']
    changed = judged(control(evidence=[evidence(hash='0')]))[0]
    assert changed['state'] == 'working' and changed['changed'] is True


def test_automation_reaches_tested_and_a_review_counts_only_for_what_it_covered():
    record = area(control())
    now = sr.fingerprint(graded(record)['controls'])
    review = {'stage': 'complete', 'by': 'owner', 'date': '2026-12-31', 'fingerprint': now}
    assert graded({**record, 'reviews': [review]})['stage'] == 'complete'
    assert graded({**record, 'reviews': [{**review, 'stage': 'staged'}]})['stage'] == 'staged'
    old = graded({**record, 'reviews': [{**review, 'fingerprint': 'old'}]})
    assert old['stage'] == 'tested' and 're-review needed' in old['review_note']
    # A button that loses its icon after the review ends the review too, and a review cannot lift unfinished or unproven work.
    plain = graded({**record, 'reviews': [review]}, program(('G', 'X', True, True, 'stand_in')))
    assert (plain['stage'], plain['percent']) == ('partial', 75)
    unproven = graded(area(control(tests=[]), reviews=[review]))
    assert (unproven['stage'], unproven['percent']) == ('partial', 100)
    assert sr.fingerprint(plain['controls']) != now


def test_planned_blocked_and_proposed():
    nothing = program()
    assert graded(area(control('missing')), nothing)['stage'] == 'planned'
    assert graded(area(control('missing'), blocked={'on': 'ScratchBird', 'why': 'w'}), nothing)['stage'] == 'blocked'
    assert graded(area(control('proposed')), nothing)['stage'] == 'proposed'
    assert graded(area(control('partly')), nothing)['stage'] == 'partial'


def test_the_outcome_of_a_test_with_several_cases_is_its_worst_and_a_later_run_replaces_it(tmp_path, monkeypatch):
    monkeypatch.setattr(sr, 'load_areas', lambda _m: [{'controls': [control(tests=[HOST, SCREEN])]}])
    first, second = tmp_path / 'a.xml', tmp_path / 'b.xml'
    case = '<testcase classname="tools.tests.test_a" name="test_a[%s]">%s</testcase>'
    first.write_text('<r>%s%s</r>' % (case % ('one', ''), case % ('two', '<skipped/>')))
    second.write_text('<r>%s</r>' % case % ('one', ''))
    assert sr.collect('m', [], [first])['tests'] == {HOST: 'skipped', SCREEN: 'not run'}
    assert sr.collect('m', [], [first, second])['tests'][HOST] == 'passed'


@pytest.mark.parametrize('module', [m['id'] for m in sr.settings()['modules']])
def test_the_records_are_true_to_the_code(module):
    errors, _notices = sr.problems(module)
    assert errors == []


def test_what_is_held_back_is_caught_and_an_absent_list_is_said(monkeypatch, tmp_path):
    record = {'id': 'a', 'title': 'A', 'controls': [control(note='The Purple Walrus is coming')], 'dialogs': []}
    monkeypatch.setattr(sr, 'load_areas', lambda _m: [record])
    monkeypatch.delenv(sr.HELD_BACK_FILE, raising=False)
    errors, notices = sr.problems('m')
    assert not any('held back' in line for line in errors) and any('not checked' in line for line in notices)
    (tmp_path / 'terms').write_text('purple\\s+walrus\n')
    monkeypatch.setenv(sr.HELD_BACK_FILE, str(tmp_path / 'terms'))
    assert any('held back' in line for line in sr.problems('m')[0])


def test_every_view_passes_the_notations_own_verifier():
    if shutil.which('node') is None:
        pytest.skip('node is not available')
    words = {s['id']: s['word'] for s in sr.settings()['stages']}
    modules = [sr.assess(m['id']) for m in sr.settings()['modules']]
    past = {m['meta']['id']: {'days': {'2026-12-01': {'controls': 2, 'points': 4}, '2026-12-28': {'controls': 1, 'points': 1}}, 'spans': {a['id']: ('2026-12-01', '2026-12-28') for a in m['areas']}} for m in modules}
    summary = sbn.summary(modules, past)
    documents = {'summary': {'text': summary.text(), 'views': summary.names}}
    for m in sr.settings()['modules']:
        book = sbn.book(sr.assess(m['id']), words)
        documents[m['id']] = {'text': book.text(), 'views': book.names}
        documents['control'] = {'text': book.text().replace('chart.basic@1', 'chart.nonsense@1', 1), 'views': []}
    done = subprocess.run(['node', str(ROOT / 'tools/status_report/verify.mjs')], input=json.dumps(documents), capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-500:]
    found = json.loads(done.stdout)
    assert found.pop('control')['diagnostics']
    assert {k: v['diagnostics'] for k, v in found.items() if v['diagnostics']} == {}


# ---- history, forecast and resources -------------------------------------------------------------------------------------------------------------------------------------------

import history  # noqa: E402
import pages  # noqa: E402
import resources  # noqa: E402


def test_a_control_that_failed_in_use_is_not_done_whatever_its_tests_say():
    failed, worked = judged(control(seen={'result': 'failed', 'date': '2026-12-31', 'engine': 'SQLite'}), control(seen={'result': 'worked', 'date': '2026-12-31', 'engine': 'SQLite'}))
    assert (failed['state'], failed['tested'], worked['state']) == ('partly', False, 'working')
    assert sr.count([failed, worked])['seen'] == 1


def test_findings_as_data_agree_with_the_written_list():
    assert sr.finding_problems() == []


def test_code_counts_from_the_commit_after_which_it_never_left(monkeypatch):
    known = {'c1': 0, 'c2': 1, 'c3': 2, 'c4': 3}
    monkeypatch.setattr(history, 'order', lambda: known)
    texts = {'a.py': [('c1', 'def one('), ('c2', ''), ('c3', 'def one(')], 'tools/tests/test_a.py': [('c4', 'def test_a(')]}
    monkeypatch.setattr(history, 'versions', lambda files: {f: texts.get(f, []) for f in files})
    kept, tested, gone, bare = ({'id': n, 'evidence': e, 'tests': t} for n, e, t in (
        ('kept', [{'file': 'a.py', 'text': 'def one('}], []), ('tested', [{'file': 'a.py', 'text': 'def one('}], [HOST]), ('gone', [{'file': 'a.py', 'text': 'def two('}], []), ('bare', [], [])))
    assert history.since([kept, tested, gone, bare]) == {'kept': 'c3', 'tested': 'c4', 'gone': None, 'bare': None}


def test_a_forecast_is_a_repeatable_range():
    rows = [('c%d' % n, .5, 10 if n % 2 else 0) for n in range(40)]
    low, middle, high = history._hours_for(rows, 100)
    assert low < middle < high and low < 10 < high
    assert history._hours_for(rows, 100) == (low, middle, high)
    assert history._hours_for([('c', 1, 0)], 100) is None


def test_the_last_run_of_a_day_counts_once():
    old, new = {'date': '2026-12-31', 'commit': 'a', 'n': 1}, {'date': '2026-12-31', 'commit': 'a', 'n': 2}
    assert history.keep([old, {'date': '2026-12-30', 'commit': 'b'}], new) == [{'date': '2026-12-30', 'commit': 'b'}, new]


def test_an_area_that_has_no_icon_bar_by_design_is_judged_on_the_job_alone():
    said = {'id': 'x', 'group': 'G', 'label': 'Commit', 'state': 'working', 'complexity': 'simple', 'score': 1}
    judged = sr.with_elements(said, {'id': 'x', 'module': 'analytics', 'bars': [], 'no_bar': 'why', 'controls': [said]}, {'bars': {}, 'drawings': [], 'home': {}})
    assert judged['score'] == 1 and 'elements' not in judged


def test_a_day_on_which_the_report_covers_more_keeps_both_figures():
    before, after = {'date': '2026-12-31', 'commit': 'a'}, {'date': '2026-12-31', 'commit': 'a', 'areas': 90}
    assert history.keep([before], after) == [before, after]


def test_nothing_in_the_program_is_left_out_in_silence(monkeypatch):
    import covered
    assert covered.problems() == []
    assert sum(covered.totals().values()) == len(covered.files())
    counts, screens = covered.uncited()
    assert 0 < len(screens) <= sum(counts.values()) <= covered.totals()['judged'], 'the page counts the files that no control names'
    real = covered.files()
    monkeypatch.setattr(covered, 'files', lambda: real + ['web/pgadmin/cdeadmin/something_new/routes.py'])
    monkeypatch.setattr(covered, 'applications', lambda: list(covered.rules()['applications']) + ['brand-new'])
    covered.sorted_files.cache_clear()
    said = covered.problems()
    covered.sorted_files.cache_clear()
    assert any('something_new' in line for line in said) and any('brand-new' in line for line in said) and len(said) == 2


def test_every_shared_section_and_navigator_is_drawn_from_the_program():
    import interface
    assert len(sr.shown()['sections']) >= 28 and len(sr.shown()['actions']) >= 242
    assert {n['module'] for n in interface.navigators()[0]} == {m['id'] for m in sr.settings()['modules']} - {'user_dashboard', 'notation_tools', 'other_engines'}
    assert all('undefined' not in (d or '') for d in map(str, sr.shown()['drawings']))


def test_every_page_can_be_made_without_its_drawings(tmp_path, monkeypatch):
    """Drawing takes minutes and pages take seconds, so a page that cannot be written is found here."""
    import pages
    for module in [sr.assess(m['id']) for m in sr.settings()['modules']]:
        meta = module['meta']
        if meta.get('kind') == 'tools':
            monkeypatch.setattr(pages, '_picture', lambda *_a: '')
            assert '<h1>' in (pages._engines_page if meta.get('engines') else pages._tools_page)(module, {}, '')
            made = [pages._tool_page(module, t, {}, '') for t in module['areas']]
        else:
            monkeypatch.setattr(pages, '_picture', lambda *_a: '')
            assert '<h1>' in pages._module_page(module, {}, '')
            made = [pages._area_page(module, a, {}, '') for a in module['areas']] + [pages._dialog_page(module, d, {}, '') for d in module['shared']]
        assert made and all('</html>' in page for page in made)


def test_every_engine_is_judged_on_the_same_jobs():
    jobs = {p['key'] for g in json.loads((sr.HERE / 'engine_parts.json').read_text(encoding='utf-8'))['groups'] for p in g['parts']}
    engines = sr.load_areas('other_engines')
    assert len(engines) == 20
    for engine in engines:
        judged = [p['key'] for p in engine['parts']]
        assert len(judged) == len(set(judged)) and set(judged) | set(engine['not_applicable']) == jobs and not set(judged) & set(engine['not_applicable']), engine['id']


def test_a_test_in_a_class_or_a_subfolder_is_found_in_the_results(tmp_path, monkeypatch):
    host, screen = 'tools/tests/test_a.py::test_in', 'web/regression/javascript/families/B.spec.jsx::b'
    monkeypatch.setattr(sr, 'recorded', lambda _m: [{'controls': [{'tests': [host, screen]}]}])
    (tmp_path / 'j.json').write_text(json.dumps({'testResults': [{'name': '/x/web/regression/javascript/families/B.spec.jsx', 'assertionResults': [{'title': 'b', 'status': 'passed'}]}]}))
    (tmp_path / 'p.xml').write_text('<testsuites><testsuite><testcase classname="tools.tests.test_a.Group" name="test_in"/></testsuite></testsuites>')
    assert sr.collect('x', [tmp_path / 'j.json'], [tmp_path / 'p.xml'])['tests'] == {host: 'passed', screen: 'passed'}


def test_the_interface_pages_can_be_made_for_every_module():
    import interface
    made = interface.build([sr.assess(m['id']) for m in sr.settings()['modules']], '')
    assert {'interface.html', 'navigators.html', 'icon-bars.html', 'dialogs.html', 'sections.html', 'icons.html'} <= set(made)
    assert all('undefined' not in page and 'None<' not in page for page in made.values())


def test_a_chart_file_carries_its_own_letters():
    font = ROOT / 'web/pgadmin/static/fonts/notation/inter/Inter-Variable.woff2'
    svg = resources.with_font('<svg viewBox="0 0 9 9"><text>Done</text></svg>', font)
    assert svg.startswith('<svg viewBox="0 0 9 9"><style>@font-face{font-family:Inter') and len(svg) < 40000


def test_resources_name_no_person(monkeypatch):
    """Nothing asks Git for more than names of commits and their times, so no author, address or message can reach a website."""
    asked = []
    real = history._git
    monkeypatch.setattr(history, '_git', lambda *args, **more: asked.append(args) or real(*args, **more))
    history.order.cache_clear()
    history.dates.cache_clear()
    history.read([sr.assess('notation_tools', results={'tests': {}})])
    formats = {a for args in asked for a in args if a.startswith('--format=')}
    assert formats and all(set(f.removeprefix('--format=').split()) <= {'%H', '%ct', '%x01%H'} for f in formats)


def test_the_browser_script_can_take_away_but_not_repair():
    seen = lambda result: {'result': result, 'date': '2026-12-01', 'engine': 'SQLite'}  # noqa: E731
    ran = lambda ok: {'x': (ok, 'flow', '2026-12-31', 'SQLite')}  # noqa: E731
    assert sr.with_flow(control(seen=seen('worked')), ran(True))['seen']['date'] == '2026-12-31'
    assert 'seen' not in sr.with_flow(control(seen=seen('worked')), ran(False))
    assert sr.with_flow(control(seen=seen('failed')), ran(True))['seen']['result'] == 'failed'


def test_a_build_that_fails_leaves_the_old_report(tmp_path, monkeypatch):
    import pages
    old = tmp_path / 'report'
    (old / 'status').mkdir(parents=True)
    (old / 'status/report.css').write_text('old')
    def fails(*_args):
        raise SystemExit('refused')
    monkeypatch.setattr(pages, '_write', fails)
    with pytest.raises(SystemExit):
        pages.build(['data_developer'], old)
    assert (old / 'status/report.css').read_text() == 'old'
    (tmp_path / 'other').mkdir()
    (tmp_path / 'other/thesis.txt').write_text('mine')
    with pytest.raises(SystemExit, match='something other'):
        pages.build(['data_developer'], tmp_path / 'other')


def test_work_of_more_than_one_step_needs_host_code_or_a_reason_and_an_id_belongs_to_one_thing(monkeypatch):
    item = {'id': 'a', 'tab': 'T', 'group': 'G', 'label': 'X', 'state': 'working', 'complexity': 'moderate', 'tests': [],
            'evidence': [{'side': 'screen', 'file': 'tools/status_report/sbn.py', 'text': 'def gantt(', 'hash': sr.evidence_hash('tools/status_report/sbn.py', 'def gantt(')}]}
    record = {'id': 'x', 'title': 'X', 'controls': [item], 'dialogs': []}
    assert any('client_only' in line for line in sr.record_problems('data_developer', record)[0])
    assert sr.record_problems('data_developer', {**record, 'controls': [{**item, 'client_only': 'Said why.'}]})[0] == []
    monkeypatch.setattr(sr, 'recorded', lambda _m: [record])
    assert any('"a"' in line for line in sr.id_problems())


def test_an_icon_of_the_older_set_is_its_own_only_while_no_other_button_shows_it():
    one = {'bars': {'b': [{'group': 'G', 'label': 'Commit', 'icon': 'action.commit', 'enabled': True, 'linked': True}]}, 'drawings': [], 'home': {}}
    two = {**one, 'bars': {'b': one['bars']['b'], 'c': [{'group': 'G', 'label': 'Keep', 'icon': 'action.commit', 'enabled': True, 'linked': True}]}}
    said = {'id': 'x', 'group': 'G', 'label': 'Commit', 'state': 'working', 'complexity': 'simple'}
    here = {'id': 'x', 'module': 'analytics', 'bars': ['b'], 'controls': [said]}
    assert sr.with_elements(said, here, one)['elements']['icon'] is True
    assert sr.with_elements(said, here, two)['elements']['icon'] is False


def test_a_draft_covers_the_specification_and_one_engine_that_lacks_a_job_makes_it_partly():
    import draft
    assert {a['id'] for a in draft.specified('user_dashboard')} >= {'dashboard', 'customise', 'ai-administration', 'colours-fonts-and-layout', 'menus-icon-bars-and-actions'}
    good = dict.fromkeys(draft.ENGINES, 'working')
    item = {'id': 'x', 'tab': 'T', 'group': 'G', 'label': 'X', 'state': 'working', 'complexity': 'simple', 'note': '', 'engines': good}
    wrong: list[str] = []
    draft._record(item, 'data_engine_manager/x', wrong)
    assert wrong == []
    mixed = {**good, 'duckdb': 'missing'}
    draft._record({**item, 'engines': mixed, 'state': 'partly'}, 'data_engine_manager/x', wrong)
    assert wrong == []
    draft._record({**item, 'engines': mixed}, 'data_engine_manager/x', wrong)
    draft._record({**item, 'engines': {}}, 'data_engine_manager/x', wrong)
    assert len(wrong) == 2


def test_every_alpha_gate_names_areas_that_exist_and_no_area_is_in_two():
    import gates
    assert gates.problems() == []
    wrong = [{'number': 1, 'areas': {'data_developer': ['compare', 'nowhere']}}, {'number': 2, 'areas': {'data_developer': ['compare']}}]
    assert gates.problems(wrong) == ['alpha gate 1 names "data_developer/nowhere", which has no record', 'alpha gates 1 and 2 both name "data_developer/compare"']


def test_an_alpha_gate_counts_a_shared_dialog_once_and_leaves_proposals_out():
    import gates
    part = {**control('missing', id='shared-part'), 'state': 'missing', 'score': 0}
    shared = {'title': 'Shared', 'parts': [part]}
    area = lambda n, *c: {'id': 'a%d' % n, 'controls': list(c), 'uses': [{'shared': shared}], 'score': sr.Fraction(1, n), 'weight': 1}  # noqa: E731
    module = {'meta': {'id': 'm'}, 'areas': [area(1, control(id='c1'), control('proposed', id='p')), area(2, control('partly', id='c2')), area(3, control(id='elsewhere'))]}
    gate = gates.assess({'number': 1, 'areas': {'m': ['a1', 'a2']}}, [module])
    assert (gate['accepted'], gate['working'], gate['left'], gate['percent']) == (3, 1, 2, 75)
    assert [[i['id'] for i in r['left']] for r in gate['rows']] == [['shared-part'], ['c2']]


def test_a_release_condition_with_open_parts_cannot_be_met(monkeypatch):
    """Condition 16 is counted from the records, so nobody can call it met while one of its jobs still needs the old notation tools."""
    gate = json.loads((sr.HERE / 'release_gate.json').read_text(encoding='utf-8'))
    wanted = next(g for g in gate['gates'] if g['number'] == 16)
    wanted.update(state='part', now='{parts_done} of these {parts} are done: {part_names}.')
    record = [{'requirement': name, 'label': 'Job', 'state': 'missing'} for name in wanted['parts']]
    modules = [{'stage': 'partial', 'areas': [{'id': 'x', 'controls': record}]}]
    monkeypatch.setattr(pages.gates, 'gates', lambda: [])
    monkeypatch.setattr(pages.json, 'loads', lambda text, real=json.loads: gate if '"releases"' in text else real(text))
    assert '0 of these 3 are done: job, job, job.' in pages._gate_page(modules, '')
    wanted['state'] = 'met'
    with pytest.raises(SystemExit, match='is marked as met'):
        pages._gate_page(modules, '')
