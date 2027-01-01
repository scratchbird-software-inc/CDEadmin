"""Reporting's Project Manager and spreadsheet sources (docs/REPORTING.md RP-TPL-05, RP-LIB, RP-D28): the incident record and its sources, backup proof, the
incident_resolved trigger, an imported spreadsheet, and the standard templates that now read them. Real embedded Firebird stores."""

from __future__ import annotations

import base64

import pytest

from pgadmin.cdeadmin.estate.records import BackupRecords
from pgadmin.cdeadmin.report_templates import standard
from pgadmin.cdeadmin.report_templates.generate import build_parts
from pgadmin.cdeadmin.report_templates.model import TemplateError, normalize
from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable
from pgadmin.cdeadmin.report_templates.sources import ReportSources, backup_adapter, incidents_adapter
from pgadmin.cdeadmin.report_templates.workbook_import import WorkbookRefused, import_sheet
from pgadmin.cdeadmin.results.renderers import export_xlsx
from pgadmin.cdeadmin.work_store.incidents import Incidents
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound


@pytest.fixture
def store(tmp_path):
    work = WorkStore(tmp_path / 'work.fdb')
    try:
        work.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return work


class Clock:
    def __init__(self, at='2026-12-20T10:00:00Z'):
        self.at = at

    def __call__(self):
        return self.at


def test_an_incident_is_started_worked_and_resolved_with_its_figures_and_a_timeline(store):
    clock, raised = Clock(), []
    inc = Incidents(store, on_resolved=lambda i: raised.append(i['id']) or ['x'], clock=clock)
    clock.at = '2026-12-20T10:30:00Z'
    made = inc.start(7, 'Orders database down', severity='high', started_at='2026-12-20T10:00:00Z', alert='alert:orders-latency', server_id=3)
    assert made['state'] == 'acknowledged' and made['origin'] == 'alert' and made['durations']['to_acknowledge'] == 1800
    clock.at = '2026-12-20T11:00:00Z'
    inc.set_state(7, made['id'], 'investigating', note='Looking at the disk')
    clock.at = '2026-12-20T11:45:00Z'
    inc.set_cause(7, made['id'], 'capacity')
    inc.add_note(7, made['id'], 'Ticket OPS-12 raised', link=True)
    clock.at = '2026-12-20T12:00:00Z'
    mitigated = inc.set_state(7, made['id'], 'mitigated')
    assert mitigated['durations']['to_mitigate'] == 7200 and mitigated['durations']['to_resolve'] is None
    clock.at = '2026-12-20T13:00:00Z'
    done = inc.set_state(7, made['id'], 'resolved')
    assert done['durations'] == {'to_acknowledge': 1800, 'to_mitigate': 7200, 'to_resolve': 10800} and done['triggers'] == ['x'] and raised == [made['id']]
    full = inc.get(7, made['id'])
    assert [(e['kind'], e['state']) for e in full['timeline']] == [('state', 'acknowledged'), ('state', 'investigating'), ('note', ''), ('link', ''), ('state', 'mitigated'), ('state', 'resolved')]
    with pytest.raises(WorkStoreError, match='closed'):
        inc.set_state(7, made['id'], 'investigating')
    with pytest.raises(WorkStoreNotFound):
        inc.get(8, made['id'])                                                          # an incident is its owner's
    assert inc.list(8) == [] and [i['id'] for i in inc.list(7, state='open')] == []


def test_a_note_never_holds_sql_or_a_credential_and_a_late_start_or_stale_version_is_refused(store):
    clock = Clock()
    inc = Incidents(store, clock=clock)
    made = inc.start(1, 'Slow queries')
    assert made['state'] == 'investigating' and made['origin'] == 'manual'
    for text in ('SELECT * FROM orders', 'password = hunter2', 'postgresql://app:s3cret@db/orders'):
        with pytest.raises(WorkStoreError, match='SQL text or a credential'):
            inc.add_note(1, made['id'], text)
    with pytest.raises(WorkStoreError, match='future'):
        inc.start(1, 'Tomorrow', started_at='2027-01-01T00:00:00Z')
    with pytest.raises(WorkStoreConflict):
        inc.set_state(1, made['id'], 'mitigated', version=99)
    with pytest.raises(WorkStoreError, match='severity'):
        inc.start(1, 'x', severity='huge')
    with pytest.raises(WorkStoreError, match='cause'):
        inc.set_cause(1, made['id'], 'gremlins')
    seen = []
    failing = Incidents(store, on_resolved=lambda i: 1 / 0, clock=clock)
    other = failing.start(1, 'A trigger fails')
    out = failing.set_state(1, other['id'], 'resolved')
    assert out['state'] == 'resolved' and out['triggers'] == {'error': 'ZeroDivisionError'} and seen == []      # the resolution stands


def test_the_incident_sources_list_count_causes_and_read_one_timeline(store):
    clock = Clock('2026-12-20T10:00:00Z')
    inc = Incidents(store, clock=clock)
    a = inc.start(1, 'Disk full', started_at='2026-12-20T10:00:00Z', alert='a1')
    clock.at = '2026-12-20T11:00:00Z'
    inc.set_cause(1, a['id'], 'capacity')
    inc.set_state(1, a['id'], 'resolved')
    b = inc.start(1, 'Another disk', started_at='2026-12-20T10:30:00Z')
    inc.set_cause(1, b['id'], 'capacity')
    inc.start(1, 'Unsorted', started_at='2026-12-20T10:40:00Z')
    sources = ReportSources(incidents=incidents_adapter(inc, 1))
    columns, rows = sources.provider({'kind': 'incidents', 'report': 'list', 'days': 3650})
    assert columns[0] == 'Started (UTC)' and [r[1] for r in rows] == ['Unsorted', 'Another disk', 'Disk full'] and rows[2][7] == '60' and rows[0][7] == ''
    columns, rows = sources.provider({'kind': 'incidents', 'report': 'causes', 'days': 3650})
    assert rows[0] == ['capacity', '2', '1', '60', '60'] and rows[1][0] == 'not set'
    columns, rows = sources.provider({'kind': 'incidents', 'report': 'timeline', 'param': 'incident', 'incident': a['id']})
    assert [r[2] for r in rows] == ['State change', 'Note', 'State change'] and rows[0][3] == 'acknowledged'
    with pytest.raises(SourceUnavailable, match='not found'):
        ReportSources(incidents=incidents_adapter(inc, 2)).provider({'kind': 'incidents', 'report': 'timeline', 'param': 'incident', 'incident': a['id']})
    with pytest.raises(SourceUnavailable):
        ReportSources().provider({'kind': 'incidents', 'report': 'list', 'days': 7})


def test_backup_proof_says_not_recorded_where_nothing_is_written_down(store):
    records = BackupRecords(store)
    records.add(1, 10, 'backup', 'passed', database='orders', happened_at='2026-12-10T02:00:00Z')
    records.add(1, 10, 'restore_test', 'failed', database='orders', happened_at='2026-12-11T02:00:00Z', detail='3 differences')
    records.add(1, 11, 'backup', 'unknown', source='outside', happened_at='2026-12-12T02:00:00Z')
    adapter = backup_adapter(records, 1, servers=lambda: [(10, 'Orders'), (11, 'Billing'), (12, 'Empty')])
    sources = ReportSources(backup=adapter)
    columns, rows = sources.provider({'kind': 'backup', 'report': 'latest', 'days': 90})
    by = {r[0]: r for r in rows}
    assert by['Orders'][2] == 'passed' and by['Orders'][4] == 'failed' and by['Orders'][5] == 'A backup and a restore test are recorded' and by['Billing'][5] == 'A backup is recorded; it was never test restored'
    assert by['Billing'][2] == 'unknown' and by['Billing'][4] == 'not recorded' and by['Empty'][1:] == ['', 'not recorded', '', 'not recorded', 'Not recorded']
    columns, rows = sources.provider({'kind': 'backup', 'report': 'records', 'days': 36500})
    assert len(rows) == 3 and {r[5] for r in rows} == {'by Studio', 'made elsewhere, not verified'} and rows[0][1] == 'Billing'
    assert ReportSources(backup=backup_adapter(records, 2)).provider({'kind': 'backup', 'report': 'records', 'days': 36500})[1] == []      # another person's records are not read


def _workbook(rows, header=('Server', 'Owner')):
    return export_xlsx({'schema': {'columns': [{'name': h} for h in header]}}, [dict(zip(header, r)) for r in rows])


def test_a_spreadsheet_sheet_is_imported_frozen_and_read_by_a_table_without_a_provider():
    data = _workbook([('alpha', 'Ann'), ('beta', 'Bob\nSmith')])
    got = import_sheet(data, 'C:\\files\\estate.xlsx', taken=('sheet1',))
    imported = got['imported']
    assert imported['columns'] == ['Server', 'Owner'] and imported['rows'] == [['alpha', 'Ann'], ['beta', 'Bob Smith']] and imported['file'] == 'estate.xlsx'
    assert got['name'] not in ('sheet1',) and imported['imported_at'].endswith('Z')
    template = normalize({'name': 'T', 'imports': {'owners': imported}, 'blocks': [{'id': 't', 'type': 'table', 'source': {'kind': 'imported', 'name': 'owners'}, 'columns': [{'field': 'Server', 'label': 'Server'}]}]})
    parts, _ = build_parts(template, {}, lambda source: (_ for _ in ()).throw(SourceUnavailable('no provider')), now=__import__('datetime').datetime(2026, 12, 28, tzinfo=__import__('datetime').timezone.utc), author='a', version=1)
    assert 'alpha' in str([p['generated'] for p in parts])
    with pytest.raises(TemplateError, match='does not have'):
        normalize({'name': 'T', 'blocks': [{'id': 't', 'type': 'table', 'source': {'kind': 'imported', 'name': 'ghost'}, 'columns': [{'field': 'x', 'label': 'x'}]}]})
    with pytest.raises(WorkbookRefused):
        import_sheet(b'not a workbook', 'x.xlsx')
    with pytest.raises(WorkbookRefused, match='at most 2000'):
        import_sheet(_workbook([('s%d' % i, 'o') for i in range(2001)]), 'big.xlsx')
    with pytest.raises(WorkbookRefused, match='no sheet of that name'):
        import_sheet(data, 'x.xlsx', sheet='Nope')
    wide = export_xlsx({'schema': {'columns': [{'name': 'c%d' % i} for i in range(31)]}}, [{'c%d' % i: i for i in range(31)}])
    with pytest.raises(WorkbookRefused, match='31 columns'):
        import_sheet(wide, 'wide.xlsx')
    assert base64.b64encode(data)


def test_the_standard_templates_read_the_new_sources_and_a_copy_of_version_one_is_offered_the_update():
    for key, needs in (('incident', 'incidents'), ('estate_summary', 'backup'), ('access_review', 'backup'), ('availability_health', 'health')):
        kinds = {b['source']['kind'] for b in standard.get(key)['blocks'] if b.get('source')}
        assert needs in kinds and normalize(standard.get(key)) == standard.get(key)
    assert not [b for b in standard.get('estate_summary')['blocks'] if 'Not available yet' in str(b)]
    old = standard.copy_of('estate_summary')
    old['copied_from']['version'] = 1
    plan = standard.update_plan(normalize(old))
    assert plan['available'] and (plan['from_version'], plan['to_version']) == (1, 2)
