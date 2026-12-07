"""What a report block may read (docs/REPORTING.md RP-TPL-05): assets, Analytics displays (and their charts), the person's journal, connections and principals,
each as the person generating the report, with a gap and its reason when it cannot be read."""
import datetime
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from PIL import Image  # noqa: E402

from pgadmin.cdeadmin.report_templates import generate as g  # noqa: E402
from pgadmin.cdeadmin.report_templates.model import TemplateError, normalize  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import NoAccess, SourceUnavailable  # noqa: E402
from pgadmin.cdeadmin.report_templates.sources import ReportSources, display_adapter, journal_adapter  # noqa: E402

NOW = datetime.datetime(2026, 12, 6, 12, 0, tzinfo=datetime.timezone.utc)


def table(source, *fields):
    return {'type': 'table', 'source': source, 'columns': [{'field': f} for f in fields]}


def make(blocks, sources, params=None):
    template = normalize({'name': 'T', 'blocks': blocks})
    return g.build_parts(template, params or {}, sources.provider, now=NOW, charts=sources.charts)


def test_the_model_knows_the_new_source_kinds_and_refuses_what_does_not_fit_them():
    ok = normalize({'name': 'T', 'blocks': [table({'kind': 'journal', 'days': 30, 'category': 'query'}, 'When'), table({'kind': 'connections'}, 'Connection'),
                                              table({'kind': 'principals', 'sid': 4}, 'Name')]})
    assert ok['blocks'][0]['source'] == {'kind': 'journal', 'days': 30, 'category': 'query'} and ok['blocks'][2]['source'] == {'kind': 'principals', 'sid': 4}
    assert normalize({'name': 'T', 'blocks': [table({'kind': 'journal'}, 'When')]})['blocks'][0]['source']['days'] == 7
    for bad in ({'kind': 'journal', 'days': 0}, {'kind': 'journal', 'days': 400}, {'kind': 'principals'}, {'kind': 'principals', 'sid': 0}, {'kind': 'connections', 'x': 1},
                {'kind': 'ftp'}):
        with pytest.raises(TemplateError):
            normalize({'name': 'T', 'blocks': [table(bad, 'x')]})


def test_every_source_kind_is_read_as_a_table_with_a_source_note_and_an_unavailable_one_is_a_gap_with_its_reason():
    journal = [{'occurred_at': '2026-12-06T10:00:00Z', 'kind': 'query.run', 'outcome': 'ok', 'summary': 'A statement ran on shop', 'engine': 'postgresql', 'target': 'shop',
                'duration_ms': 12}]
    sources = ReportSources(assets=lambda s: (['Name'], [['host-1']]), journal=lambda days, cat: journal if days == 30 else [],
                            connections=lambda: [{'name': 'shop', 'engine': 'PostgreSQL', 'verification_state': 'verified'}, {'name': 'Audit', 'engine': 'SQLite'}],
                            principals=lambda sid: {'users': [{'name': 'ann', 'host': None, 'is_admin': True, 'locked': False, 'member_of': [{'role': 'ops'}], 'system_privileges': ['LOGIN']}],
                                                    'roles': [{'name': 'ops', 'is_admin': False, 'member_of': []}], 'capabilities': {}})
    parts, found = make([table({'kind': 'assets', 'asset_type': 'Server'}, 'Name'), table({'kind': 'journal', 'days': 30}, 'When', 'Kind', 'Duration (ms)'),
                         table({'kind': 'connections'}, 'Connection', 'State'), table({'kind': 'principals', 'sid': 4}, 'Name', 'Kind', 'Roles held', 'Administrator'),
                         table({'kind': 'journal', 'days': 1}, 'When')], sources)
    notes = [p['source'] for p in parts]
    assert notes == ['Project Manager assets: Server, 1 row', 'your activity journal, last 30 days, 1 row', 'your registered connections, 2 rows', 'the principals of server 4, 2 rows',
                     'your activity journal, last 1 day, 0 rows']
    assert parts[1]['generated']['rows'] == [['2026-12-06T10:00:00Z', 'query.run', '12']]
    assert parts[2]['generated']['rows'] == [['Audit', 'unverified'], ['shop', 'verified']]                         # sorted by name, state shown as it is
    assert parts[3]['generated']['rows'] == [['ann', 'User', 'ops', 'yes'], ['ops', 'Role', '', 'no']] and found['gaps'] == 0
    bare = ReportSources()
    parts, found = make([table({'kind': 'journal'}, 'When'), table({'kind': 'principals', 'sid': 1}, 'Name')], bare)
    assert [p['kind'] for p in parts] == ['gap', 'gap'] and 'journal entries are not available here' in parts[0]['generated']['text'] and found['gaps'] == 2


def test_principals_say_why_when_the_engine_has_none_or_the_server_does_not_let_you_read_them():
    embedded = ReportSources(principals=lambda sid: {'supported': False, 'capabilities': {'visibility_message': 'sqlite is an embedded file engine without native SQL users or roles.'}})
    parts, found = make([table({'kind': 'principals', 'sid': 2}, 'Name')], embedded)
    assert parts[0]['kind'] == 'gap' and 'embedded file engine' in parts[0]['generated']['text'] and found['gaps'] == 1
    denied = ReportSources(principals=lambda sid: {'capabilities': {'visibility_state': 'denied', 'visibility_message': 'Current session lacks permission to query pg_roles.'}})
    parts, found = make([table({'kind': 'principals', 'sid': 2}, 'Name')], denied)
    assert parts[0]['generated']['text'] == 'No access to this data' and 'pg_roles' in found['notes'][0]


# -- Analytics displays: the rows come through the display's own policy, the chart is drawn from them -------------------------------------------------------------------------------
JOB = {'job_id': 'j1', 'datasources': [{'name': 'sales', 'mode': 'cached'}],
       'displays': [{'name': 'Revenue', 'chart_type': 'bar', 'datasources': ['sales'], 'mapping': {'x': 'region', 'y': 'amount'}, 'title': 'Revenue by region',
                     'result_policy': {'redact': ['card']}},
                    {'name': 'Heat', 'chart_type': 'heatmap', 'datasources': ['sales'], 'mapping': {}}]}
DATA = {'columns': ['region', 'amount', 'card'], 'rows': [['EMEA', '10', '4111'], ['APAC', '25', '4222']], 'state': 'current'}


def analytics(job=JOB):
    def read_job(job_id):
        if job_id == 'secret':
            raise NoAccess('you may not read that job')
        if job_id != 'j1':
            raise SourceUnavailable('there is no such job')
        return job
    return ReportSources(display=display_adapter(read_job, lambda j, ds, limit: DATA))


def test_an_analytics_table_block_uses_the_displays_own_result_policy_so_a_redacted_column_never_reaches_the_report():
    parts, found = make([table({'kind': 'display', 'job_id': 'j1', 'display': 'Revenue'}, 'region', 'amount')], analytics())
    assert parts[0]['kind'] == 'table' and parts[0]['generated']['rows'] == [['EMEA', '10'], ['APAC', '25']] and parts[0]['source'].startswith('Analytics display Revenue')
    parts, _f = make([table({'kind': 'display', 'job_id': 'j1', 'display': 'Revenue'}, 'region', 'card')], analytics())
    assert parts[0]['generated']['columns'] == ['region'] and 'card' not in str(parts[0]['generated'])      # the policy removed the column: the report cannot show it


def test_a_chart_block_is_drawn_from_the_display_and_otherwise_says_why():
    chart = {'type': 'chart', 'display': {'job_id': 'j1', 'display': 'Revenue'}, 'alt': 'Revenue by region', 'width': 50}
    parts, _f = make([chart], analytics())
    assert parts[0]['kind'] == 'chart' and parts[0]['generated']['alt'] == 'Revenue by region' and parts[0]['source'] == 'Analytics display Revenue'
    import base64
    image = Image.open(io.BytesIO(base64.b64decode(parts[0]['generated']['png'])))
    assert image.format == 'PNG' and image.size[0] == 480
    cases = [({'job_id': 'j1', 'display': 'Heat'}, 'chart_unavailable', 'heatmap chart is not drawn in reports yet'),
             ({'job_id': 'j1', 'display': 'Nope'}, 'chart_unavailable', 'no display named Nope'),
             ({'job_id': 'zz', 'display': 'Revenue'}, 'chart_unavailable', 'there is no such job'),
             ({'job_id': 'secret', 'display': 'Revenue'}, 'gap', 'No access to this data')]
    for ref, kind, text in cases:
        parts, _f = make([{**chart, 'display': ref}], analytics())
        assert parts[0]['kind'] == kind and text in str(parts[0]['generated']), ref
    parts, _f = make([chart], ReportSources())
    assert parts[0]['kind'] == 'chart_unavailable' and 'Analytics displays are not available here' in parts[0]['generated']['reason']


def test_a_failure_inside_analytics_is_reported_by_class_and_never_by_message():
    def boom(job, ds, limit):
        raise RuntimeError('password=hunter2 refused')
    sources = ReportSources(display=display_adapter(lambda job_id: JOB, boom))
    parts, _f = make([table({'kind': 'display', 'job_id': 'j1', 'display': 'Revenue'}, 'region')], sources)
    assert parts[0]['kind'] == 'gap' and 'RuntimeError' in parts[0]['generated']['text'] and 'hunter2' not in str(parts)


def test_the_journal_adapter_reads_only_the_callers_entries_inside_the_window_and_one_category(tmp_path):
    from pgadmin.cdeadmin.design_store import ActivityJournal
    journal = ActivityJournal(db_path=tmp_path / 'j.fdb')
    journal.record(7, 'query.run', 'sql_editor', summary='mine')
    journal.record(7, 'operation.applied', 'native_operations', summary='change')
    journal.record(7, 'query.run', 'sql_editor', summary='old', occurred_at=NOW - datetime.timedelta(days=40))
    journal.record(8, 'query.run', 'sql_editor', summary='someone elses')
    read = journal_adapter(journal, 7, clock=lambda: datetime.datetime.now(datetime.timezone.utc))
    assert sorted(e['summary'] for e in read(7, None)) == ['change', 'mine']
    assert [e['summary'] for e in read(7, 'query')] == ['mine'] and sorted(e['summary'] for e in read(90, None)) == ['change', 'mine', 'old']
    sources = ReportSources(journal=read)
    columns, rows = sources.provider({'kind': 'journal', 'days': 7, 'category': 'operation'})
    assert columns[0] == 'When' and [r[3] for r in rows] == ['change']


def test_an_unknown_kind_and_a_huge_result_are_refused_or_cut():
    with pytest.raises(SourceUnavailable, match='not available to reports'):
        ReportSources().provider({'kind': 'ftp'})
    big = ReportSources(assets=lambda s: (['n'], [[str(i)] for i in range(6000)]))
    assert len(big.provider({'kind': 'assets', 'asset_type': 'x'})[1]) == 5000
