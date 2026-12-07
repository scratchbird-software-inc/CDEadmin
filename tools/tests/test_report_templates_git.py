"""Report templates in Git (docs/REPORTING.md RP-TPL-13): committed locally per template, history listed, a commit read back as a new WIP template."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

pytestmark = pytest.mark.skipif(shutil.which('git') is None, reason='git is not installed')

from pgadmin.cdeadmin.report_templates.store import ReportStoreError, ReportStoreNotFound, ReportTemplates  # noqa: E402
from pgadmin.cdeadmin.report_templates.templates_git import TemplateGit  # noqa: E402
from test_report_templates import template as raw_template  # noqa: E402


def test_a_template_is_committed_listed_and_read_back_as_a_new_work_in_progress_template(tmp_path):
    store = ReportTemplates(tmp_path / 'r.fdb')
    git = TemplateGit(store, tmp_path / 'git')
    made = store.create(7, 'Estate', raw_template())
    assert git.history(made['id']) == []
    first = git.save(7, made['id'], 'dalton')
    assert first['state'] == 'committed' and first['path'] == 'templates/%s.report-template.json' % made['id']
    assert git.save(7, made['id'], 'dalton')['state'] == 'unchanged'
    changed = raw_template()
    changed['description'] = 'second'
    store.update(7, made['id'], changed, made['revision'])
    second = git.save(7, made['id'], 'dalton')
    assert second['state'] == 'committed' and second['commit'] != first['commit']
    history = git.history(made['id'])
    assert [h['commit'] for h in history] == [second['commit'], first['commit']] and history[0]['author'] == 'dalton' and 'WIP' in history[0]['subject']
    loaded = git.load(8, made['id'], first['commit'], 'Estate from Git')
    assert (loaded['status'], loaded['owner_id'], loaded['name'], loaded['version']) == ('WIP', 8, 'Estate from Git', 1) and loaded['template']['description'] != 'second'
    assert store.get(made['id'])['template']['description'] == 'second'                 # the original is untouched
    with pytest.raises(ReportStoreNotFound):
        git.load(8, made['id'], 'deadbeef', 'X')
    with pytest.raises(ReportStoreNotFound):
        git.load(8, made['id'], 'zz', 'X')
    with pytest.raises(ReportStoreNotFound):
        git.save(7, 'nope', 'd')
    other = store.create(7, 'Other', raw_template())
    with pytest.raises(ReportStoreNotFound):
        git.load(8, other['id'], first['commit'], 'Y')                                   # a commit of another template cannot be read through this one
