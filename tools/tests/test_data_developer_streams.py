"""The Streams board (docs/DATA_DEVELOPER.md section 4): a person's own ended jobs grouped by what needs doing; an unknown outcome needs action and is never shown as done."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.data_developer.streams import KINDS, LABELS, PER_GROUP, build_streams, classify  # noqa: E402


def entry(kind, outcome, n=1, **extra):
    return dict({'id': 'e%d' % n, 'kind': kind, 'outcome': outcome, 'summary': 'A masked copy ended', 'occurred_at': '2026-12-06T10:%02d:00Z' % n, 'duration_ms': 1200}, **extra)


def test_failed_and_unknown_need_action_and_the_rest_are_idle_and_nothing_is_running_yet():
    out = build_streams([entry('job.masked_copy', 'failed', 1), entry('job.test_data', 'ok', 2), entry('job.pipeline', 'unknown', 3), entry('job.masked_copy', 'cancelled', 4),
                         entry('report.sent', 'failed', 5), entry('job.masked_copy', 'info', 6)])
    assert [i['id'] for i in out['needs_action']] == ['e1', 'e3'] and [i['id'] for i in out['idle']] == ['e2', 'e4', 'e6']
    assert out['running'] == [] and 'nothing is shown as running yet' in out['running_note']
    assert out['counts'] == {'needs_action': 2, 'running': 0, 'idle': 3}                 # an entry of another kind is not data work
    assert out['needs_action'][0]['label'] == 'Masked copy' and out['needs_action'][1]['label'] == 'Pipeline'
    assert classify({'outcome': 'unknown'}) == 'needs_action' and classify({'outcome': 'ok'}) == 'idle'
    assert set(KINDS) == set(LABELS)


def test_a_long_list_is_cut_to_a_group_but_counted_in_full_and_an_empty_one_is_valid():
    many = [entry('job.masked_copy', 'ok', n % 60, id='x%d' % n) for n in range(PER_GROUP + 10)]
    out = build_streams(many)
    assert len(out['idle']) == PER_GROUP and out['counts']['idle'] == PER_GROUP + 10
    assert build_streams([])['counts'] == {'needs_action': 0, 'running': 0, 'idle': 0}


def test_the_route_reads_only_the_signed_in_persons_own_journal(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    from pgadmin.cdeadmin.design_store import activity_journal as aj
    journal = aj.ActivityJournal(db_path=str(tmp_path / 'journal.fdb'))
    monkeypatch.setattr(aj, 'shared_journal', lambda: journal)
    journal.job_run(7, 'masked_copy', 'masked-copy', 'failed', summary='A masked copy failed')
    journal.job_run(7, 'masked_copy', 'masked-copy', 'ok', summary='A masked copy finished')
    journal.job_run(8, 'masked_copy', 'masked-copy', 'failed', summary='someone else')
    who = types.SimpleNamespace(id=7, username='dalton')
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda f: f
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.data_developer import routes
    app = Flask('dd')
    routes.init_app(app)
    out = app.test_client().get('/cdeadmin/data_developer/streams').get_json()['data']
    assert out['counts'] == {'needs_action': 1, 'running': 0, 'idle': 1}
    assert [i['summary'] for i in out['needs_action']] == ['A masked copy failed']
    who.id = 9
    assert app.test_client().get('/cdeadmin/data_developer/streams').get_json()['data']['counts']['needs_action'] == 0
