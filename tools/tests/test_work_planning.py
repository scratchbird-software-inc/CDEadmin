"""Planning (docs/PROJECT_MANAGER.md, Planning): tasks, milestones, releases, windows, dependencies, the calendar, and the SBN text for the four plan views, which the vendored SBN
verifier checks (with a bad file as a control, so a zero-diagnostic answer means something). Real embedded Firebird stores; the verifier needs node."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

from pgadmin.cdeadmin.work_store import plan_ddn
from pgadmin.cdeadmin.work_store.planning import Planning
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound

ROOT = Path(__file__).resolve().parents[2]
VERIFIER = ROOT / 'web/pgadmin/static/vendor/ddn/current/complete/sbn-verifier.js'


@pytest.fixture
def store(tmp_path):
    work = WorkStore(tmp_path / 'work.fdb')
    try:
        work.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return work


@pytest.fixture
def plan(store):
    return Planning(store, clock=lambda: '2026-12-28T10:00:00Z')


def _verify(documents: dict[str, str]) -> dict[str, list]:
    """The vendored SBN verifier's diagnostics for each text (staged, semantic level)."""
    if shutil.which('node') is None or not VERIFIER.exists():
        pytest.skip('node or the vendored SBN verifier is not available')
    script = ("import { pathToFileURL } from 'node:url';import fs from 'node:fs';const mod = await import(pathToFileURL(process.argv[1]).href);"
              "const v = mod.createVerifier(mod.createCompleteRuntimeOptions());const docs = JSON.parse(fs.readFileSync(0,'utf8'));const out={};"
              "for (const [k,t] of Object.entries(docs)) { const r = await mod.verifySourcesWithModel(v, mod.createSourceSet({'design.sbnd': t},'design.sbnd'),"
              "{scope:{kind:'workarea'},purpose:'view',level:'semantic'}); out[k]=(r.report?r.report.diagnostics:r.diagnostics)||[]; }"
              "v.destroy();process.stdout.write(JSON.stringify(out));")
    done = subprocess.run(['node', '--input-type=module', '-e', script, str(VERIFIER)], input=json.dumps(documents), capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-500:]
    return json.loads(done.stdout)


FIXTURES = ROOT / 'web/regression/javascript/cdeadmin/fixtures/plan_views'


def _sample(plan):
    group = plan.add(7, 'task', 'Analytics "alpha"', '2026-10-05', '2026-10-30')
    t1 = plan.add(7, 'task', 'Define metrics', '2026-10-05', '2026-10-09', parent_id=group['id'], progress=100, status='done', assignee='Ann', hours=20)
    t2 = plan.add(7, 'task', 'Build charts', '2026-10-08', '2026-10-23', parent_id=group['id'], progress=60, status='in_progress', assignee='Ann', hours=30)
    plan.add(7, 'milestone', 'Kick-off', '2026-10-05')
    rel = plan.add(7, 'release', '1.0', '2026-10-30', label='1.0.0')
    plan.add(7, 'window', 'Database upgrade', '2026-10-24', '2026-10-25')
    plan.depend(7, t1['id'], t2['id'])
    plan.depend(7, t2['id'], rel['id'])
    return group, t1, t2, rel


def test_each_kind_has_its_own_rules_and_dates_must_be_real_days(plan):
    task = plan.add(7, 'task', 'Build', '2026-10-05', '2026-10-09', project='Alpha')
    assert task['status'] == 'planned' and task['progress'] == 0 and task['version'] == 1
    assert plan.add(7, 'milestone', 'Done', '2026-10-09')['ends_on'] == '2026-10-09'
    for args, match in ((('milestone', 'M', '2026-10-05', '2026-10-06'), 'one day'), (('release', 'R', '2026-10-05', '2026-10-06'), 'one day'), (('task', 'T', '2026-10-09', '2026-10-05'), 'ends on or after'),
                        (('task', 'T', '2026-02-30'), 'real day'), (('task', 'T', '10/05/2026'), 'real day'), (('task', ' ', '2026-10-05'), 'title is needed'), (('epic', 'T', '2026-10-05'), 'one of'),
                        (('task', 'T', '2026-01-01', '2037-01-01'), 'at most')):
        with pytest.raises(WorkStoreError, match=match):
            plan.add(7, *args)
    with pytest.raises(WorkStoreError, match='status of a release'):
        plan.add(7, 'release', 'R', '2026-10-05', status='done')
    with pytest.raises(WorkStoreError, match='Progress is 0 to 100'):
        plan.add(7, 'task', 'T', '2026-10-05', progress=101)
    with pytest.raises(WorkStoreError, match='Hours a week'):
        plan.add(7, 'task', 'T', '2026-10-05', hours=-1)


def test_groups_nest_and_cannot_hold_themselves_and_only_a_task_holds_others(plan):
    g, t1, t2, rel = _sample(plan)
    sub = plan.add(7, 'task', 'Sub', '2026-10-06', '2026-10-07', parent_id=t1['id'])
    with pytest.raises(WorkStoreError, match='inside itself'):
        plan.update(7, g['id'], version=1, parent_id=sub['id'])
    with pytest.raises(WorkStoreError, match='Only a task can hold'):
        plan.add(7, 'task', 'Bad', '2026-10-06', parent_id=rel['id'])
    with pytest.raises(WorkStoreNotFound, match='parent was not found'):
        plan.add(7, 'task', 'Bad', '2026-10-06', parent_id='nope')
    with pytest.raises(WorkStoreError, match='Move or delete what is inside'):
        plan.delete(7, g['id'], version=1)
    assert plan.delete(7, sub['id'], version=1) == {'deleted': sub['id']}


def test_update_needs_the_version_read_and_a_moved_milestone_stays_one_day(plan):
    m = plan.add(7, 'milestone', 'Go', '2026-10-05')
    moved = plan.update(7, m['id'], version=1, starts_on='2026-10-07')
    assert moved['starts_on'] == moved['ends_on'] == '2026-10-07' and moved['version'] == 2
    with pytest.raises(WorkStoreConflict):
        plan.update(7, m['id'], version=1, title='Stale')
    with pytest.raises(WorkStoreConflict):
        plan.update(7, m['id'], version=None, title='No version')
    with pytest.raises(WorkStoreError, match='Cannot change'):
        plan.update(7, m['id'], version=2, kind='task')
    assert plan.update(7, m['id'], version=2, status='reached')['status'] == 'reached'


def test_dependencies_never_point_at_themselves_repeat_or_close_a_loop_and_go_with_their_items(plan):
    g, t1, t2, rel = _sample(plan)
    for a, b, match in ((t1['id'], t1['id'], 'itself'), (t1['id'], t2['id'], 'already there'), (rel['id'], t1['id'], 'loop')):
        with pytest.raises(WorkStoreError, match=match):
            plan.depend(7, a, b)
    assert len(plan.dependencies(7)) == 2
    plan.delete(7, t2['id'], version=1)
    assert plan.dependencies(7) == []                                        # a deleted item takes its dependencies with it


def test_another_person_sees_none_of_it_until_shared_and_then_may_only_do_what_the_level_allows(store):
    from pgadmin.cdeadmin.work_store.access import Access, NoAccess
    access = Access(store)
    mine = Planning(store, access=access)
    task = mine.add(7, 'task', 'Build', '2026-10-05', '2026-10-09')
    assert mine.list(8) == []
    with pytest.raises(WorkStoreNotFound):
        mine.get(8, task['id'])
    access.share(7, 7, 'work_item', '*', 'user', '8', 'view')
    assert [i['title'] for i in mine.list(8)] == ['Build']
    with pytest.raises(NoAccess):
        mine.update(8, task['id'], version=1, status='done')
    access.share(7, 7, 'work_item', '*', 'user', '8', 'edit')
    assert mine.update(8, task['id'], version=1, status='done')['status'] == 'done'


def test_the_calendar_puts_plan_items_due_work_and_asset_dates_on_each_day_they_fall(plan):
    plan.add(7, 'window', 'Upgrade', '2026-10-24', '2026-10-26')
    plan.add(7, 'release', '1.0', '2026-10-30')
    plan.add(7, 'task', 'Outside', '2027-03-01', '2027-03-02')
    work = [{'id': 'w1', 'title': 'Patch', 'due_on': '2026-10-25', 'status': 'open'}, {'id': 'w2', 'title': 'Done', 'due_on': '2026-10-25', 'status': 'done'}]
    assets = [{'id': 'a1', 'name': 'Acme licence', 'type': 'Licence', 'status': {'date': '2026-10-28', 'date_role': 'expiry', 'state': 'due_soon'}}]
    got = plan.calendar(7, '2026-10-24', '2026-10-31', work_items=work, assets=assets)
    assert [(e['day'], e['kind']) for e in got] == [('2026-10-24', 'window'), ('2026-10-25', 'window'), ('2026-10-25', 'work_item'), ('2026-10-26', 'window'), ('2026-10-28', 'expiry'),
                                                     ('2026-10-30', 'release')]
    with pytest.raises(WorkStoreError, match='at most 400 days'):
        plan.calendar(7, '2026-01-01', '2027-06-01')


def test_the_four_views_are_valid_ddn_and_a_bad_file_is_caught(plan):
    group, t1, t2, rel = _sample(plan)
    items, deps = plan.list(7), plan.dependencies(7)
    cal = plan.calendar(7, '2026-10-01', '2026-10-31')
    good = {'gantt': plan_ddn.gantt(items, deps, title='A "quoted" plan'), 'roadmap': plan_ddn.roadmap(items), 'calendar': plan_ddn.calendar(cal),
            'resources': plan_ddn.resources(items, {'Ann': 40})}
    bad = {'bad': good['gantt'].replace('start "2026-10-08"', 'start "2026-11-30"')}               # a task that starts after it ends
    out = _verify({**good, **bad})
    assert {k: [d['code'] for d in v if d.get('severity') == 'error'] for k, v in out.items() if k != 'bad'} == {k: [] for k in good}
    assert any(d.get('severity') in ('error', 'warning') for d in out['bad']), 'the verifier let a task end before it started pass: a zero-diagnostic answer proves nothing'
    assert 'depends' in good['gantt'] and 'x_load' in good['resources'] and 'capacity 40' in good['resources'] and 'milestone' not in good['roadmap']
    assert good['roadmap'].count('x_record') == 3 and 'Define metrics' not in good['roadmap']        # only milestone, release and window


def test_a_laned_roadmap_written_as_a_grouped_gantt_is_valid_ddn(plan):
    """SBN's reply of 2026-12-28 (item 2.2) asks whether `timeline.gantt@1` serves as a roadmap with lanes before a lane field is added to `timeline.basic@1`."""
    _sample(plan)
    items = plan.list(7)
    text = plan_ddn.roadmap_lanes(items)
    out = _verify({'lanes': text})
    assert [d['code'] for d in out['lanes'] if d.get('severity') == 'error'] == [], out['lanes']
    assert 'timeline.gantt@1' in text and text.count('pm::lane::') >= 2 and 'parent "parent"' in text
    assert 'Define metrics' not in text                                                           # tasks are not on the roadmap


def test_a_person_without_capacity_is_drawn_so_and_overbooking_is_a_warning_not_a_refusal(plan):
    _sample(plan)
    items = plan.list(7)
    out = _verify({'nocap': plan_ddn.resources(items, {}), 'over': plan_ddn.resources(items, {'Ann': 10})})
    assert [d for d in out['nocap'] if d.get('severity') == 'error'] == []
    assert [d for d in out['over'] if d.get('severity') == 'error'] == [] and any(d['code'] == 'SBN-LOAD-OVER' for d in out['over'])


def test_text_is_quoted_and_a_view_is_bounded():
    assert plan_ddn._q('say "hi"\nnow') == '"say ""hi"" now"'
    many = [{'id': str(i), 'kind': 'task', 'title': 't', 'starts_on': '2026-01-01', 'ends_on': '2026-01-02', 'status': 'planned', 'parent_id': '', 'progress': 0} for i in range(plan_ddn.MAX_ELEMENTS + 1)]
    with pytest.raises(ValueError, match='at most'):
        plan_ddn.gantt(many, [])
    with pytest.raises(ValueError, match='day, week or month'):
        plan_ddn.resources([], {}, bucket='year')


def test_the_routes_keep_the_plan_and_serve_its_views(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: True)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    app = Flask('plan')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = AssetRegistry(store)
    routes.init_app(app)
    c = app.test_client()
    a = c.post('/cdeadmin/work/plan', json={'kind': 'task', 'title': 'Build', 'starts_on': '2026-10-05', 'ends_on': '2026-10-09', 'assignee': 'Ann', 'hours': 20}).get_json()['data']
    b = c.post('/cdeadmin/work/plan', json={'kind': 'release', 'title': '1.0', 'starts_on': '2026-10-30'}).get_json()['data']
    assert c.post('/cdeadmin/work/plan', json={'kind': 'task', 'title': 'Bad', 'starts_on': 'soon'}).status_code == 400
    assert c.post('/cdeadmin/work/plan/dependencies', json={'before_id': a['id'], 'after_id': b['id']}).status_code == 200
    assert c.post('/cdeadmin/work/plan/dependencies', json={'before_id': b['id'], 'after_id': a['id']}).status_code == 400
    listing = c.get('/cdeadmin/work/plan?kind=task').get_json()['data']
    assert [i['title'] for i in listing['items']] == ['Build'] and len(listing['dependencies']) == 1
    assert c.put('/cdeadmin/work/plan/%s' % a['id'], json={'version': 1, 'progress': 50}).get_json()['data']['progress'] == 50
    assert c.put('/cdeadmin/work/plan/%s' % a['id'], json={'version': 1, 'progress': 60}).status_code == 409
    for view in plan_ddn.VIEWS:
        got = c.get('/cdeadmin/work/plan/ddn?view=%s&from=2026-10-01&to=2026-10-31' % view)
        assert got.status_code == 200 and got.get_json()['data']['ddn'].startswith('version sbnd_v1.00'), view
    assert c.get('/cdeadmin/work/plan/ddn?view=pie').status_code == 400 and c.get('/cdeadmin/work/plan/ddn?view=calendar').status_code == 400
    assert [e['day'] for e in c.get('/cdeadmin/work/plan/calendar?from=2026-10-29&to=2026-10-31').get_json()['data']['items']] == ['2026-10-30']
    assert c.delete('/cdeadmin/work/plan/%s' % b['id']).status_code == 409
    assert c.delete('/cdeadmin/work/plan/%s?version=1' % b['id']).status_code == 200


def test_the_sample_views_the_viewer_render_test_reads_are_what_this_module_writes(plan, monkeypatch):
    """``PlanViews.spec.js`` renders these files with the vendored SBN viewer. They must be exactly what the generator writes, so the render proves the generator and not a copy.
    ``UPDATE_PLAN_FIXTURES=1`` rewrites them."""
    import itertools
    import os
    counter = itertools.count(1)
    monkeypatch.setattr('pgadmin.cdeadmin.work_store.planning.uuid7', lambda: 'item-%03d' % next(counter))          # stable ids, so the text is the same on every run
    _sample(plan)
    items, deps = plan.list(7), plan.dependencies(7)
    written = {'gantt': plan_ddn.gantt(items, deps, title='A plan'), 'roadmap': plan_ddn.roadmap(items), 'calendar': plan_ddn.calendar(plan.calendar(7, '2026-10-01', '2026-10-31')),
               'resources': plan_ddn.resources(items, {'Ann': 40}), 'roadmap_lanes': plan_ddn.roadmap_lanes(items, title='A laned roadmap')}
    if os.environ.get('UPDATE_PLAN_FIXTURES'):
        FIXTURES.mkdir(parents=True, exist_ok=True)
        for name, text in written.items():
            (FIXTURES / (name + '.sbnd')).write_text(text, encoding='utf-8')
    for name, text in written.items():
        assert (FIXTURES / (name + '.sbnd')).read_text(encoding='utf-8') == text, '%s changed: run with UPDATE_PLAN_FIXTURES=1 and re-run the viewer test' % name
