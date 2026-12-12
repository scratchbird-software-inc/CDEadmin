import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.estate.records import BackupRecords, outcome_of  # noqa: E402
from pgadmin.cdeadmin.estate.routes import estate_rows, pg_version_text  # noqa: E402
from pgadmin.cdeadmin.estate.support import support_of  # noqa: E402
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError  # noqa: E402

TODAY = date(2026, 12, 11)


def test_support_is_known_only_from_a_stated_date():
    assert support_of('postgresql', '14.2', TODAY)['state'] == 'ended'
    assert support_of('mariadb', '12.3.1-MariaDB', TODAY) == {'series': '12.3', 'state': 'supported', 'end_date': '2029-06-12'}
    assert support_of('mariadb', '12.2.2', TODAY) == {'series': '12.2', 'state': 'ending', 'end_date': '2027-05-28'}  # owner exception
    assert support_of('mariadb', '10.6.28', TODAY) == {'series': '10.6', 'state': 'ended', 'end_date': '2026-07-06'}
    assert support_of('mariadb', '99.1.0', TODAY)['state'] == 'unknown'  # newer than the table: never "supported"
    assert support_of('duckdb', 'v1.5.2', TODAY)['state'] == 'ending'
    assert support_of('postgresql', '180003', TODAY)['series'] == '18'
    assert support_of('postgresql', '12.22', TODAY) == {'series': '12', 'state': 'ended', 'end_date': None}
    assert support_of('mysql', '8.0.43', TODAY) == {'series': '8.0', 'state': 'ended', 'end_date': '2026-04'}
    assert support_of('firebird', '5.0.4', TODAY) == {'series': '5.0', 'state': 'supported', 'end_date': None}  # on the roadmap, no date
    assert support_of('firebird', '2.5.9', TODAY)['state'] == 'ended'
    assert support_of('sqlite', '3.53.0', TODAY)['state'] == 'unknown'  # the SQLite project states no support window
    assert support_of('sqlite', None, TODAY) == {'series': None, 'state': 'unknown', 'end_date': None}


def test_an_outcome_is_never_better_than_what_is_known():
    assert outcome_of({'long_running': False}) == ('passed', '')
    assert outcome_of({'long_running': True})[0] == 'unknown'
    assert outcome_of(error=SimpleNamespace(operation={'unknown_outcome': False}))[0] == 'failed'
    assert outcome_of(error=SimpleNamespace(operation={'unknown_outcome': True}))[0] == 'unknown'
    assert outcome_of(error=RuntimeError('x'))[0] == 'unknown'
    compared = {'matched': False, 'difference_count': 1, 'differences': ['table a: 2 rows now, 1 restored']}
    assert outcome_of({'provider_result': {'driver_observation': compared}}) == (
        'failed', '1 differences: table a: 2 rows now, 1 restored')


def test_records_are_kept_per_user_and_the_estate_shows_the_newest(tmp_path):
    records = BackupRecords(WorkStore(tmp_path / 'work.fdb'))
    records.add(1, 7, 'backup', 'passed', database='sales', happened_at='2026-12-01T10:00:00Z')
    records.add(1, 7, 'backup', 'failed', happened_at='2026-12-02T10:00:00Z')
    records.add(1, 7, 'restore_test', 'passed', source='outside', detail='copy compared')
    records.add(2, 7, 'backup', 'passed')
    assert [row['result'] for row in records.list(1, 7) if row['kind'] == 'backup'] == ['failed', 'passed']
    for bad in ({'kind': 'dump'}, {'result': 'ok'}, {'happened_at': 'yesterday'}):
        with pytest.raises(WorkStoreError):
            records.add(1, 7, **{'kind': 'backup', 'result': 'passed', **bad})
    server = SimpleNamespace(id=7, name='Shop', endpoint_profile=SimpleNamespace(
        profile_id='mariadb-native', runtime_identity=SimpleNamespace(verified_runtime_version='10.6.9')))
    other = SimpleNamespace(id=8, name='Plain', endpoint_profile=None)
    rows = estate_rows([server, other], records.latest(1), TODAY)
    assert [(row['name'], row['support']['state'], row['last_backup']['result'], row['last_restore_test']['source'])
            for row in rows[:1]] == [('Shop', 'ended', 'failed', 'outside')]
    assert [(row['name'], row['engine'], row['version'], row['support']['state']) for row in rows[1:]] == [
        ('Plain', 'postgresql', None, 'unknown')]


def test_an_applied_backup_operation_is_recorded_from_its_declaration(tmp_path, monkeypatch):
    import config  # noqa: F401 - the workspace service imports the application models.
    from pgadmin.cdeadmin.estate import records as module
    from pgadmin.cdeadmin.workspace.service import ProviderWorkspaceService
    store = WorkStore(tmp_path / 'work.fdb')
    monkeypatch.setattr(module, 'WorkStore', lambda: store)
    service = object.__new__(ProviderWorkspaceService)
    service._principal_id = lambda server: 1
    server, context = SimpleNamespace(id=7), SimpleNamespace(profile_id='mariadb-native')

    def applied(kind, name, **result):
        operation = {'resource_kind': kind, 'operation_kind': name, 'target_display_name': 'shop'}
        service._record_backup_proof(server, context, result={'control_operation': operation, **result})

    applied('database', 'backup_logical')
    applied('table', 'create')                      # not declared with "records": nothing is kept
    service._record_backup_proof(server, context, error=SimpleNamespace(operation={
        'resource_kind': 'database', 'operation_kind': 'restore_logical', 'unknown_outcome': False}))
    kept = sorted((row['kind'], row['result'], row['database_name']) for row in BackupRecords(store).list(1))
    assert kept == [('backup', 'passed', 'shop'), ('restore', 'failed', '')]


def test_a_real_sqlite_backup_through_the_apply_path_is_recorded(tmp_path, monkeypatch):
    """Draft, plan and apply on a real file, then the workspace's own apply method with that provider."""
    import sqlite3
    from dataclasses import replace
    import config  # noqa: F401
    sys.path.insert(0, str(ROOT / 'tools'))
    from ui_descriptor_roundtrip import engine_operations, operation_draft
    from pgadmin.cdeadmin.estate import records as module
    from pgadmin.cdeadmin.providers.sqlite.provider import ADMINISTRATION, _create_client, _resources
    from pgadmin.cdeadmin.workspace.service import ProviderWorkspaceService

    path = tmp_path / 'shop.sqlite'
    with sqlite3.connect(path) as seed:
        seed.execute('CREATE TABLE owner(id INTEGER PRIMARY KEY)')
    route = {'database': str(path), 'filesystem_root': str(tmp_path), 'timeout': .05}
    client = _create_client()
    client.config = replace(client.config, profile=replace(client.config.profile, exact_version=sqlite3.sqlite_version))
    connection = client.open_session({'route': route})
    store = WorkStore(tmp_path / 'work.fdb')
    monkeypatch.setattr(module, 'WorkStore', lambda: store)
    try:
        with sqlite3.connect(path) as observer:
            database = next(row for row in _resources(observer, {'route': route}) if row['resource_kind'] == 'database')

        def apply(payload):
            planned = ADMINISTRATION.plan(payload)
            return {'long_running': False, 'provider_result': ADMINISTRATION.apply(client, planned, connection=connection),
                    'control_operation': {'resource_kind': 'database', 'operation_kind': payload['operation_id'],
                                          'target_display_name': database['display_name']}}

        service = object.__new__(ProviderWorkspaceService)
        context = SimpleNamespace(profile_id='sqlite-native')
        service._prepare_visual_admin_call = lambda server, method, request: (context, apply, request)
        service._principal_id = lambda server: 1
        service._record_visual_admin_audit = lambda *args: None
        service.resource_service = SimpleNamespace(invalidate=lambda context: None)
        copy = tmp_path / 'copy.sqlite'
        draft = operation_draft(engine_operations('sqlite')['backup@database'],
                                {'backup_path': str(copy), 'overwrite': True}, confirmation=str(path))
        service.apply_visual_admin(SimpleNamespace(id=7), {
            'resource_kind': 'database', 'operation_id': 'backup', 'target_resource': database,
            '_provider_route': route, 'draft': draft})
    finally:
        client.close()
    assert copy.exists()
    row, = BackupRecords(store).list(1)
    assert (row['server_id'], row['kind'], row['result'], row['source']) == (7, 'backup', 'passed', 'robin')
    assert row['database_name'] == database['display_name']


def test_an_open_inherited_postgresql_connection_shows_the_version_it_reports():
    inherited = SimpleNamespace(id=1, name='main', endpoint_profile=None)
    closed = SimpleNamespace(id=2, name='idle', endpoint_profile=None)
    profile = SimpleNamespace(profile_id='mariadb-native', runtime_identity=SimpleNamespace(verified_runtime_version='12.3.1'))
    registered = SimpleNamespace(id=3, name='maria', endpoint_profile=profile)
    reported = {1: 180003, 2: None}
    rows = {row['name']: row for row in estate_rows([inherited, closed, registered], {}, TODAY, connected_version=lambda server: pg_version_text(reported.get(server.id)))}
    assert (rows['main']['version'], rows['main']['support']['state']) == ('18.3', 'supported')
    assert (rows['idle']['version'], rows['idle']['support']['state']) == (None, 'unknown')  # not connected: not verified
    assert rows['maria']['version'] == '12.3.1'  # a provider's own verified version is never replaced by this
    assert pg_version_text(140012) == '14.12' and estate_rows([inherited], {}, TODAY, connected_version=lambda s: pg_version_text(140012))[0]['support']['state'] == 'ended'
    for bad in (None, True, 90624, '180003', 12):
        assert pg_version_text(bad) is None
