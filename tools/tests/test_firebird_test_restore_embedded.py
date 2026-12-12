"""Firebird Test restore on an embedded database (DM-OPS-06). Needs the Firebird 5 runtime (tools/development/firebird_runtime.py)."""
import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / '.devstate/firebird-runtime/5.0.4'
if not RUNTIME.is_dir():
    pytest.skip('the Firebird 5 runtime is not installed', allow_module_level=True)
firebird = pytest.importorskip('firebird.driver')
sys.path[:0] = [str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools')]

from tools.cdeadmin_firebird_object_live_orchestrator import _stage_runtime  # noqa: E402
from tools.cdeadmin_relational_provider_live_verify import _context, _permissions  # noqa: E402
from ui_descriptor_roundtrip import engine_operations, operation_draft  # noqa: E402
from pgadmin.cdeadmin.estate.records import outcome_of  # noqa: E402
from pgadmin.cdeadmin.providers.firebird import embedded_provider as embedded  # noqa: E402
from pgadmin.cdeadmin.providers.firebird.provider import _configure_client_library, _resources  # noqa: E402
from pgadmin.cdeadmin.security import EndpointSecretService  # noqa: E402

OPERATIONS = engine_operations('firebird')


@pytest.fixture
def local(tmp_path, monkeypatch):
    runtime = tmp_path / 'runtime'
    _stage_runtime(RUNTIME.resolve(), runtime)
    (runtime / 'firebird.conf').write_text(f'Providers = Engine13\nSecurityDatabase = {runtime / "security5.fdb"}\n')
    (runtime / 'databases.conf').write_text('')
    monkeypatch.setenv('FIREBIRD', str(runtime))
    monkeypatch.setenv('FIREBIRD_LOCK', str(runtime / 'lock'))
    monkeypatch.setenv('CDEADMIN_FIREBIRD_CLIENT_LIBRARY', str(runtime / 'lib/libfbclient.so.5.0.4'))
    _configure_client_library(firebird)
    context = replace(_context(embedded.PROFILE), target_adapter_id='firebird-embedded-client')
    provider = embedded.create_provider(context, _permissions(context, EndpointSecretService()))
    files = tmp_path / 'data'
    files.mkdir()
    route = {'attachment_mode': 'embedded', 'filesystem_root': str(files), 'database': str(files / 'o.fdb'), 'user': 'SYSDBA'}
    provider.create_initial_database({'route': route})
    client = provider.client

    def sql(statement):
        connection = client._connect({'route': route})
        connection.execute_immediate(statement)
        connection.commit()
        client._forget_and_close(connection)
    sql('CREATE TABLE T(ID INTEGER)')
    sql('INSERT INTO T VALUES (1)')

    def run(operation, values):
        connection = client._connect({'route': route})
        target = next(row for row in _resources(connection, {}) if row['resource_kind'] == 'database')
        client._forget_and_close(connection)
        request = {'resource_kind': 'database', 'operation_id': operation, 'target_resource': target, '_provider_route': route,
                   'draft': operation_draft(OPERATIONS[f'{operation}@database'], values, confirmation=route['database'])}
        errors = client.validate_admin_operation(request)['errors']
        assert errors == [], errors
        return client.apply_admin_operation(client.plan_admin_operation(request))
    yield files, sql, run
    provider.close()


def test_matching_backup_passes_and_the_scratch_file_is_removed(local):
    files, _sql, run = local
    run('backup_logical', {'backup_file': str(files / 'b.fbk')})
    result = run('test_restore', {'backup_file': str(files / 'b.fbk'), 'scratch_database': str(files / 'scratch.fdb')})
    seen = result['driver_observation']
    assert seen['matched'] is True and seen['scratch_dropped'] is True and seen['tables_compared'] == 1
    assert not (files / 'scratch.fdb').exists()
    assert outcome_of({'provider_result': result}) == ('passed', '')


def test_a_change_since_the_backup_fails(local):
    files, sql, run = local
    run('backup_logical', {'backup_file': str(files / 'b.fbk')})
    sql('INSERT INTO T VALUES (2)')
    result = run('test_restore', {'backup_file': str(files / 'b.fbk'), 'scratch_database': str(files / 'scratch.fdb')})
    assert result['driver_observation']['matched'] is False
    assert outcome_of({'provider_result': result})[0] == 'failed'
    assert not (files / 'scratch.fdb').exists()


def test_an_existing_file_is_never_used_as_the_scratch_database(local):
    files, _sql, run = local
    run('backup_logical', {'backup_file': str(files / 'b.fbk')})
    (files / 'mine.fdb').write_bytes(b'not a database, and not ours to remove')
    with pytest.raises(Exception, match='already exists|unavailable|Existing'):
        run('test_restore', {'backup_file': str(files / 'b.fbk'), 'scratch_database': str(files / 'mine.fdb')})
    assert (files / 'mine.fdb').read_bytes() == b'not a database, and not ours to remove'
