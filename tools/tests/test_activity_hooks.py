"""The activity journal producers in the workspace service (PM-D12; docs/PROJECT_MANAGER.md 8.2a).

Runs against a real embedded Firebird journal file, like the journal's own tests.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.design_store import ActivityJournal  # noqa: E402
from pgadmin.cdeadmin.workspace import activity_hooks  # noqa: E402


@pytest.fixture()
def journal(tmp_path, monkeypatch):
    found = ActivityJournal(db_path=tmp_path / 'activity_journal.fdb')
    monkeypatch.setattr(activity_hooks, '_journal', lambda: found)
    activity_hooks._seen.clear()
    return found


def server(user_id=7, profile='postgresql-native', identifier=3):
    return SimpleNamespace(user_id=user_id, id=identifier, endpoint_profile=SimpleNamespace(profile_id=profile))


def test_the_category_of_a_statement_is_a_word_from_a_fixed_list_and_never_the_text():
    for source, word in (('select 1', 'SELECT'), ('  /* note */ Insert into t values (1)', 'INSERT'),
                         ('-- first\nDELETE FROM t', 'DELETE'), ('WITH a AS (select 1) select * from a', 'WITH')):
        assert activity_hooks.statement_category(source) == word
    for source in ('frobnicate the table', '', '   ', None, 42):
        assert activity_hooks.statement_category(source) is None
    assert activity_hooks.engine_of(server(profile='firebird-embedded')) == 'firebird'
    assert activity_hooks.engine_of(SimpleNamespace()) is None


def test_an_accepted_request_is_unknown_and_a_refused_one_failed_and_the_text_is_never_kept(journal):
    secret = "select * from accounts where card = '4111111111111111'"
    activity_hooks.query_request(server(), 'sales', secret, 'unknown', duration_ms=12)
    activity_hooks.query_request(server(), 'sales', 'drop table x', 'failed')
    first, second = journal.entries(7, newest_first=False)
    assert (first['kind'], first['outcome'], first['engine'], first['target'], first['duration_ms']) == (
        'query.run', 'unknown', 'postgresql', 'sales', 12)
    assert first['attrs'] == {'statement_kind': 'SELECT', 'phase': 'requested'} and second['outcome'] == 'failed'
    assert '4111' not in str(journal.entries(7)) and 'accounts' not in str(journal.entries(7))
    assert journal.entries(8) == []                                     # only the owner's own journal


def test_a_server_without_a_user_or_a_journal_that_fails_writes_nothing_and_raises_nothing(journal, monkeypatch):
    activity_hooks.query_request(SimpleNamespace(user_id=None), 't', 'select 1', 'unknown')
    activity_hooks.query_request(SimpleNamespace(user_id=True), 't', 'select 1', 'unknown')
    assert journal.entries(1) == []
    monkeypatch.setattr(activity_hooks, '_journal', lambda: (_ for _ in ()).throw(RuntimeError('store is down')))
    activity_hooks.query_request(server(), 't', 'select 1', 'unknown')
    activity_hooks.operation_audit(server(), {'stage': 'closed', 'operation_id': 'op-x'})
    activity_hooks.job_refresh(server(), 'j', {'outcome': 'ok'}, 1)


def test_an_operation_is_recorded_once_when_a_stage_ends_it_with_the_outcome_the_provider_gave(journal):
    record = {'operation_id': 'op-1', 'operation_kind': 'database.create', 'resource_kind': 'database', 'engine_id': 'mysql',
              'target_resource_id': 'sales', 'stage': 'provider_active', 'provider_result': None}
    activity_hooks.operation_audit(server(), record)                                   # still running: nothing
    assert journal.entries(7) == []
    done = {**record, 'stage': 'provider_disposition_recorded', 'provider_result': {'accepted': True}}
    activity_hooks.operation_audit(server(), done)
    activity_hooks.operation_audit(server(), done)                                     # the same record again: not twice
    entries = journal.entries(7)
    assert len(entries) == 1 and entries[0]['kind'] == 'operation.applied' and entries[0]['outcome'] == 'ok'
    assert entries[0]['reference'] == 'op-1' and entries[0]['engine'] == 'mysql'
    activity_hooks.operation_audit(server(), {**record, 'operation_id': 'op-2', 'stage': 'closed',
                                              'provider_result': {'accepted': False}})
    activity_hooks.operation_audit(server(), {**record, 'operation_id': 'op-3', 'stage': 'unknown_outcome',
                                              'unknown_outcome': True})
    activity_hooks.operation_audit(server(), {**record, 'operation_id': 'op-4', 'stage': 'closed'})   # no answer: not ok
    outcomes = {e['reference']: e['outcome'] for e in journal.entries(7)}
    assert outcomes == {'op-1': 'ok', 'op-2': 'failed', 'op-3': 'unknown', 'op-4': 'unknown'}


def test_a_refresh_of_a_cached_datasource_is_a_job_run_and_only_a_finished_one(journal):
    activity_hooks.job_refresh(server(), 'job-9', {'outcome': 'ok'}, 340)
    activity_hooks.job_refresh(server(), 'job-9', {'outcome': 'failed'}, 90)
    activity_hooks.job_refresh(server(), 'job-9', {'outcome': 'something-else'}, 1)
    activity_hooks.job_refresh(server(), 'job-9', None, 1)
    entries = journal.entries(7, newest_first=False)
    assert [(e['kind'], e['subject_id'], e['outcome']) for e in entries] == [
        ('job.refresh', 'job-9', 'ok'), ('job.refresh', 'job-9', 'failed')]


def test_the_request_path_notes_every_statement_the_workspace_is_asked_to_run(journal):
    from pgadmin.cdeadmin.workspace.service import ProviderWorkspaceService
    calls = []

    class Fake:
        _record_history_request = lambda self, server, target, dialect, source, sensitive, kind, execute: execute()  # noqa: E731
    method = ProviderWorkspaceService._record_query_request
    assert method(Fake(), server(), 'sales', 1, 'update t set a = 1', False, 'statement', lambda: calls.append('ran') or {'state': 'accepted'}) == {'state': 'accepted'}

    def boom():
        raise RuntimeError('native request refused')
    with pytest.raises(RuntimeError):
        method(Fake(), server(), 'sales', 1, 'select 1', False, 'statement', boom)
    entries = journal.entries(7, newest_first=False)
    assert [(e['outcome'], e['attrs']['statement_kind']) for e in entries] == [('unknown', 'UPDATE'), ('failed', 'SELECT')]
    assert calls == ['ran']


def _occurrence(identifier, *, complete, payload=None, state='provider_terminal'):
    result = None if complete is None else {'complete': complete, 'extensions': {'postgresql': {'payload': payload or {}}}}
    return {'occurrence_id': identifier, 'lifecycle_state': state, 'result': result}


def _statement_rows(journal, user=7):
    return [row for row in journal.entries(user, limit=50) if row['kind'] == 'query.run']


def test_a_statement_is_recorded_when_requested_and_again_when_a_poll_sees_how_it_ended(journal):
    activity_hooks._pending.clear()
    activity_hooks.query_request(server(), 'db1', 'select secret from t', 'unknown', duration_ms=3, occurrence_id='occ-1')
    activity_hooks.query_finished(_occurrence('occ-1', complete=False))                      # still running: nothing yet
    assert len(_statement_rows(journal)) == 1
    activity_hooks.query_finished(_occurrence('occ-1', complete=True, payload={'error': None}))
    activity_hooks.query_finished(_occurrence('occ-1', complete=True, payload={'error': None}))   # polled again: still one end
    rows = _statement_rows(journal)
    assert sorted((r['attrs']['phase'], r['outcome']) for r in rows) == [('finished', 'ok'), ('requested', 'unknown')]
    assert {r['reference'] for r in rows} == {'occ-1'}
    assert all(r['attrs'].get('statement_kind') == 'SELECT' for r in rows)
    assert 'secret' not in repr(rows)


def test_a_provider_error_is_a_failed_end_and_an_engine_without_an_error_field_is_unknown_never_ok(journal):
    activity_hooks._pending.clear()
    activity_hooks.query_request(server(), 'db1', 'delete from t', 'unknown', occurrence_id='occ-2')
    activity_hooks.query_finished(_occurrence('occ-2', complete=True, payload={'error': {'sqlstate': '23503'}}))
    activity_hooks.query_request(server(), 'db1', 'select 1', 'unknown', occurrence_id='occ-3')
    activity_hooks.query_finished(_occurrence('occ-3', complete=True, payload={'rows': []}))
    ends = {r['reference']: r['outcome'] for r in _statement_rows(journal) if r['attrs'].get('phase') == 'finished'}
    assert ends == {'occ-2': 'failed', 'occ-3': 'unknown'}


def test_an_occurrence_that_was_never_requested_here_or_has_no_user_writes_nothing(journal):
    activity_hooks._pending.clear()
    activity_hooks.query_finished(_occurrence('stranger', complete=True, payload={'error': None}))
    activity_hooks.query_request(server(user_id=None), 'db1', 'select 1', 'unknown', occurrence_id='occ-4')
    activity_hooks.query_finished(_occurrence('occ-4', complete=True, payload={'error': None}))
    activity_hooks.query_finished('not an occurrence')
    assert _statement_rows(journal) == []


def test_a_failed_submission_ends_failed(journal):
    activity_hooks._pending.clear()
    activity_hooks.query_request(server(), 'db1', 'select 1', 'unknown', occurrence_id='occ-5')
    activity_hooks.query_finished(_occurrence('occ-5', complete=None, state='submission_failed'))
    assert [r['outcome'] for r in _statement_rows(journal) if r['attrs'].get('phase') == 'finished'] == ['failed']


def _payload_occurrence(payload, complete=True):
    return {'occurrence_id': 'x', 'lifecycle_state': 'provider_terminal',
            'result': {'complete': complete, 'extensions': {'engine': {'payload': payload}}}}


def test_every_engines_way_of_stating_the_end_is_read():
    outcome = activity_hooks.result_outcome
    # PostgreSQL, MySQL, MariaDB, SQLite, DuckDB: an error field, empty on success.
    assert outcome(_payload_occurrence({'rows': [], 'error': None, 'cancelled': False})) == 'ok'
    assert outcome(_payload_occurrence({'error': {'sqlstate': '42P01'}})) == 'failed'
    # a statement the person cancelled is cancelled even though the server reports an error for it
    assert outcome(_payload_occurrence({'error': {'errno': 1317}, 'cancelled': True})) == 'cancelled'
    # Firebird: an execution state, with no error field on success
    assert outcome(_payload_occurrence({'rows': [], 'execution_state': 'succeeded'})) == 'ok'
    assert outcome(_payload_occurrence({'execution_state': 'failed', 'error': {'message': 'x'}})) == 'failed'
    assert outcome(_payload_occurrence({'execution_state': 'cancelled', 'error': {'message': 'x'}})) == 'cancelled'
    assert outcome(_payload_occurrence({'execution_state': 'running'}, complete=False)) is None
    # an engine that says nothing is unknown, never ok
    assert outcome(_payload_occurrence({'rows': []})) == 'unknown'
