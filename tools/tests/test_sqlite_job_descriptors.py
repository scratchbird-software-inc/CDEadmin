"""Job-family descriptor operations driven end to end: the dialog's draft is compiled, routed through the
workspace service's real SQLite capture/changeset job managers and the native effect observed (item 17).

The service object here is a thin stand-in for the application's workspace service: it supplies the
owner, the registered target and the durable store the managers need; the managers, the native session
helper, the retained connection and the artifact files are the real ones."""
import os
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_sqlite_extensions import native, libraries  # noqa: F401 (owned native fixture)
from pgadmin.cdeadmin.operations.store import JsonOperationStore
from pgadmin.cdeadmin.workspace import sqlite_capture_descriptors
from pgadmin.cdeadmin.workspace.sqlite_editor_operations import compile_request

TARGET = 'target-main'


@pytest.fixture
def jobs(native, tmp_path, monkeypatch):
    import config
    library = os.environ.get('CDEADMIN_SQLITE_SESSION_LIBRARY')
    if not library:
        pytest.skip('CDEADMIN_SQLITE_SESSION_LIBRARY requires SQLite 3.53.0+')
    monkeypatch.setattr(config, 'CDEADMIN_SQLITE_SESSION_LIBRARY', library)
    from flask import Flask
    app = Flask('jobs')
    app.config['CDEADMIN_SQLITE_SESSION_LIBRARY'] = library
    app.config['CDEADMIN_SQLITE_CAPTURE_ROOT'] = str(tmp_path / 'captures')
    n = native
    route = {'database': str(tmp_path / 'owned.sqlite'), 'filesystem_root': str(tmp_path)}
    endpoint = SimpleNamespace(id=n.context.endpoint_id, profile_id='sqlite-native', provider_id='org.cdeadmin.sqlite',
                               provider_version='0.1.0', profile_version='3.53.0', target_adapter_id='legacy',
                               target_adapter_version='0.1.0', pool_namespace=n.context.pool_namespace,
                               session_namespace=n.context.session_namespace, cache_namespace=n.context.cache_namespace,
                               diagnostic_namespace=str(uuid.uuid4()),
                               database_targets=[SimpleNamespace(id=TARGET, display_name='main', database=route['database'])])
    server = SimpleNamespace(endpoint_profile=endpoint)
    store = JsonOperationStore(tmp_path / 'operations.json')
    service = SimpleNamespace(
        _semantic_lock=threading.RLock(), operation_bus=SimpleNamespace(store=store), studio_service=n.studio,
        _principal_id=lambda _server: 1,
        endpoint_service=SimpleNamespace(
            _owned_database_target=lambda _endpoint, _target: endpoint.database_targets[0],
            _route_and_reference=lambda *_a, **_k: (route, None),
            _database_target_configuration=lambda _target: {},
            provider_registry=SimpleNamespace(admitted_permissions=lambda _context: {'execute', 'administer'}),
            workspace=lambda _server, database_target_id=None: (n.context, {}, None)))

    def sqlite_capture_export(_server, operation, request):
        from pgadmin.cdeadmin.workspace.sqlite_capture_service import action
        return action(service, _server, operation, request)

    def sqlite_changeset(_server, operation, request):
        from pgadmin.cdeadmin.workspace.sqlite_changeset_service import action
        return action(service, _server, operation, request)
    def language_tool_action(_server, action, data):
        if action == 'source_catalog':
            return n.studio.session_catalog(n.context, data.get('session_id'), include_system=data.get('include_system', False))
        from pgadmin.cdeadmin.workspace.sqlite_retained_service import serve
        return serve(service, _server, action, data)
    service.language_tool_action = language_tool_action
    service.endpoint_service._context = lambda _endpoint, _extra: n.context
    service.sqlite_capture_export = sqlite_capture_export
    service.sqlite_changeset = sqlite_changeset

    def run(identity, **draft):
        action, request = compile_request(identity, draft)
        if action == 'sqlite_native_sessions':
            return n.studio.sqlite_native_session_action(n.context, n.session.session_id, request)
        return sqlite_capture_descriptors.dispatch(service, server, action, request, TARGET, n.session.session_id)
    with app.app_context():
        yield SimpleNamespace(n=n, run=run, service=service, server=server, tmp=tmp_path, app=app)
        for manager in list(getattr(service, 'sqlite_capture_jobs', {}).values()) + \
                list(getattr(service, 'sqlite_changeset_jobs', {}).values()):
            manager.close()


def settle(run, status_identity, job_id, seconds=15):
    deadline = time.monotonic() + seconds
    while True:
        receipt = run(status_identity, job_id=job_id)
        if receipt['state'] not in {'reviewed', 'active', 'dispatching', 'publishing', 'cancel_requested',
                                    'committing'}:
            return receipt
        assert time.monotonic() < deadline, receipt
        time.sleep(.05)


def test_export_family_review_start_status_files_reconcile_list_and_remove(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE t(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    capture = jobs.run('editor_capture_open', database='main')['capture']['capture_id']
    jobs.run('editor_capture_attach', capture_id=capture, table_name='t')
    n.connection.execute("INSERT INTO t VALUES(1, 'one')")
    n.connection.execute("INSERT INTO t VALUES(2, 'two')")
    reviewed = jobs.run('editor_export_review', capture_id=capture, kind='changeset')
    job_id = reviewed['job_id']
    started = jobs.run('editor_export_start', job_id=job_id, review_digest=reviewed['review_digest'], confirmed=True)
    assert started['state'] in {'active', 'dispatching', 'completed', 'publishing'}, started
    receipt = settle(jobs.run, 'editor_export_status', job_id)
    assert receipt['state'] == 'completed', receipt
    assert receipt['result']['artifact']['native_record_count'] == '2'
    assert n.connection.in_transaction                      # the capture never settles the caller's transaction
    listed = jobs.run('editor_export_list')
    assert job_id in {row['job_id'] for row in listed['jobs']}
    files = jobs.run('editor_export_files', job_id=job_id)['files']
    assert any(row['path'] == 'capture.changeset' for row in files)
    reconciled = jobs.run('editor_export_reconcile', job_id=job_id)
    assert reconciled['state'] == 'artifact_verified'
    with pytest.raises(Exception):                          # a wrong confirmation is refused, artifact kept
        jobs.run('editor_export_remove_artifact', job_id=job_id, confirmation='not it')
    assert jobs.run('editor_export_files', job_id=job_id)['files']
    removed = jobs.run('editor_export_remove_artifact', job_id=job_id, confirmation=job_id)
    assert removed.get('artifact_removed') or jobs.run('editor_export_status', job_id=job_id).get('artifact_removed')
    jobs.run('editor_capture_close', capture_id=capture, confirmed=True)


def test_export_cancel_before_dispatch_prevents_the_export(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE c(id INTEGER PRIMARY KEY)')
    n.connection.commit()
    capture = jobs.run('editor_capture_open', database='main')['capture']['capture_id']
    jobs.run('editor_capture_attach', capture_id=capture, table_name='c')
    reviewed = jobs.run('editor_export_review', capture_id=capture, kind='patchset')
    cancelled = jobs.run('editor_export_cancel', job_id=reviewed['job_id'])
    assert cancelled['state'] == 'cancelled' and not cancelled.get('native_dispatched')
    # A cancelled review is final: starting it again must not run the export or produce an artifact.
    again = jobs.run('editor_export_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'],
                     confirmed=True)
    assert again['state'] == 'cancelled'
    assert jobs.run('editor_export_status', job_id=reviewed['job_id'])['state'] == 'cancelled'
    assert not (jobs.run('editor_export_files', job_id=reviewed['job_id']).get('files') or [])
    jobs.run('editor_capture_close', capture_id=capture, confirmed=True)


def test_capture_diff_reports_the_attached_table_difference(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE d(id INTEGER PRIMARY KEY, v TEXT)')
    n.connection.execute("INSERT INTO d VALUES(1, 'a')")
    n.connection.commit()
    n.connection.execute("ATTACH DATABASE ':memory:' AS other")
    n.connection.execute('CREATE TABLE other.d(id INTEGER PRIMARY KEY, v TEXT)')
    n.connection.execute("INSERT INTO other.d VALUES(1, 'b')")
    n.connection.commit()
    capture = jobs.run('editor_capture_open', database='main')['capture']['capture_id']
    jobs.run('editor_capture_attach', capture_id=capture, table_name='d')
    result = jobs.run('editor_capture_diff', capture_id=capture, source_database='other', table_name='d')
    assert result['capture']['empty'] is False             # the capture now holds the difference
    reviewed = jobs.run('editor_export_review', capture_id=capture, kind='changeset')
    jobs.run('editor_export_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_export_status', reviewed['job_id'])
    assert receipt['state'] == 'completed' and receipt['result']['artifact']['native_record_count'] == '1'
    jobs.run('editor_capture_close', capture_id=capture, confirmed=True)


def export_changes(jobs, table, statements):
    """Capture ``statements`` on the retained connection and export them; leave the connection rolled back
    so the main database file does not yet hold the changes. Returns the export job id."""
    n = jobs.n
    capture = jobs.run('editor_capture_open', database='main')['capture']['capture_id']
    jobs.run('editor_capture_attach', capture_id=capture, table_name=table)
    for statement in statements:
        n.connection.execute(statement)
    reviewed = jobs.run('editor_export_review', capture_id=capture, kind='changeset')
    jobs.run('editor_export_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_export_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    n.connection.rollback()
    jobs.run('editor_capture_close', capture_id=capture, confirmed=True)
    return reviewed['job_id']


def file_rows(jobs, sql):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(jobs.tmp / 'owned.sqlite')) as observer:
        return observer.execute(sql).fetchall()


def test_apply_family_catalog_sources_review_start_status_files_reconcile_list_and_remove(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE a(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'a', ["INSERT INTO a VALUES(1, 'one')", "INSERT INTO a VALUES(2, 'two')"])
    assert file_rows(jobs, 'SELECT * FROM a') == []
    catalog = jobs.run('editor_apply_catalog')
    assert catalog['helper_available'] and TARGET in {row['target_id'] for row in catalog['targets']}
    sources = jobs.run('editor_apply_sources', source_database_target_id=TARGET, source_kind='capture')
    assert source in {row['job_id'] for row in sources['jobs']}
    reviewed = jobs.run('editor_apply_review', source_database_target_id=TARGET, source_job_id=source,
                        path='capture.changeset')
    started = jobs.run('editor_apply_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'],
                       confirmed=True)
    assert started['state'] in {'dispatching', 'active', 'committing', 'completed'}, started
    receipt = settle(jobs.run, 'editor_apply_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    assert receipt['commit_returned']
    assert file_rows(jobs, 'SELECT id, body FROM a ORDER BY id') == [(1, 'one'), (2, 'two')]
    assert reviewed['job_id'] in {row['job_id'] for row in jobs.run('editor_apply_list')['jobs']}
    reconciled = jobs.run('editor_apply_reconcile', job_id=reviewed['job_id'])
    assert reconciled['output_artifact_verified']
    files = jobs.run('editor_apply_files', job_id=reviewed['job_id'])['files']
    assert files
    with pytest.raises(Exception):
        jobs.run('editor_apply_remove_artifact', job_id=reviewed['job_id'], confirmation='not it')
    jobs.run('editor_apply_remove_artifact', job_id=reviewed['job_id'], confirmation=reviewed['job_id'])
    assert file_rows(jobs, 'SELECT count(*) FROM a') == [(2,)]       # removing the report never touches the data


def test_apply_cancel_before_dispatch_leaves_the_database_unchanged(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE b(id INTEGER PRIMARY KEY)')
    n.connection.commit()
    source = export_changes(jobs, 'b', ['INSERT INTO b VALUES(7)'])
    reviewed = jobs.run('editor_apply_review', source_database_target_id=TARGET, source_job_id=source,
                        path='capture.changeset')
    cancelled = jobs.run('editor_apply_cancel', job_id=reviewed['job_id'])
    assert cancelled['state'] == 'cancelled'
    again = jobs.run('editor_apply_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'],
                     confirmed=True)
    assert again['state'] == 'cancelled'
    assert file_rows(jobs, 'SELECT count(*) FROM b') == [(0,)]


def wait_for(jobs, identity, job_id, predicate, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = jobs.run(identity, job_id=job_id)
        if predicate(value):
            return value
        time.sleep(.05)
    raise AssertionError(value)


def test_apply_conflict_and_decide_reach_the_live_native_callback(jobs):
    import sqlite3
    from contextlib import closing
    n = jobs.n
    n.connection.execute('CREATE TABLE k(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'k', ["INSERT INTO k VALUES(5, 'incoming')"])
    with closing(sqlite3.connect(jobs.tmp / 'owned.sqlite')) as writer:
        writer.execute("INSERT INTO k VALUES(5, 'target')")
        writer.commit()
    reviewed = jobs.run('editor_apply_review', source_database_target_id=TARGET, source_job_id=source,
                        path='capture.changeset', interactive_conflicts=True)
    jobs.run('editor_apply_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    waiting = wait_for(jobs, 'editor_apply_status', reviewed['job_id'],
                       lambda row: row.get('pending_conflict', {}).get('waiting'))
    challenge = waiting['pending_conflict']['challenge']
    event = jobs.run('editor_apply_conflict', job_id=reviewed['job_id'], challenge=challenge)['event']
    assert event['kind_name'] == 'conflict'
    assert event['current_values'][1]['preview_text'] == 'target'
    assert event['incoming']['new_values'][1]['preview_text'] == 'incoming'
    assert file_rows(jobs, 'SELECT body FROM k') == [('target',)]          # nothing is applied while it waits
    jobs.run('editor_apply_decide', job_id=reviewed['job_id'], challenge=challenge, choice='replace')
    done = settle(jobs.run, 'editor_apply_status', reviewed['job_id'])
    assert done['state'] == 'completed' and done['commit_returned'], done
    assert file_rows(jobs, 'SELECT body FROM k') == [('incoming',)]
    with pytest.raises(Exception):                                        # a decision is final
        jobs.run('editor_apply_decide', job_id=reviewed['job_id'], challenge=challenge, choice='abort')


def apply_job(jobs, source, path='capture.changeset', source_kind='capture', **options):
    reviewed = jobs.run('editor_apply_review', source_database_target_id=TARGET, source_job_id=source,
                        path=path, source_kind=source_kind, **options)
    jobs.run('editor_apply_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_apply_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    return reviewed['job_id']


def test_transform_family_invert_is_a_real_changeset_that_undoes_the_apply(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE x(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'x', ["INSERT INTO x VALUES(1, 'one')", "INSERT INTO x VALUES(2, 'two')"])
    apply_job(jobs, source)
    assert file_rows(jobs, 'SELECT id FROM x ORDER BY id') == [(1,), (2,)]
    catalog = jobs.run('editor_transform_catalog')
    assert catalog['helper_available'] and catalog['database_mutation'] is False
    schemas = jobs.run('editor_transform_schemas')
    assert any(row['filename'].endswith('owned.sqlite') for row in schemas['schemas'])
    retained = jobs.run('editor_transform_schemas', session_id=jobs.n.session.session_id)
    assert retained['session_id'] == jobs.n.session.session_id and retained['schemas']
    sources = jobs.run('editor_transform_sources', source_database_target_id=TARGET, kind='capture')
    assert source in {row['job_id'] for row in sources['jobs']}
    inputs = [{'database_target_id': TARGET, 'kind': 'capture', 'job_id': source, 'path': 'capture.changeset'}]
    reviewed = jobs.run('editor_transform_review', inputs=inputs, transform_operation='invert')
    jobs.run('editor_transform_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_transform_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    assert reviewed['job_id'] in {row['job_id'] for row in jobs.run('editor_transform_list')['jobs']}
    files = jobs.run('editor_transform_files', job_id=reviewed['job_id'])['files']
    assert files
    assert jobs.run('editor_transform_reconcile', job_id=reviewed['job_id'])['state'] in {'artifact_verified', 'completed'}
    output = receipt['result']['artifact']['input_name']
    # The effect: the inverted changeset, applied, removes exactly the rows the original added.
    apply_job(jobs, reviewed['job_id'], path=output, source_kind='transform')
    assert file_rows(jobs, 'SELECT count(*) FROM x') == [(0,)]
    with pytest.raises(Exception):
        jobs.run('editor_transform_remove_artifact', job_id=reviewed['job_id'], confirmation='not it')
    jobs.run('editor_transform_remove_artifact', job_id=reviewed['job_id'], confirmation=reviewed['job_id'])


def test_transform_cancel_before_dispatch_produces_no_output(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE y(id INTEGER PRIMARY KEY)')
    n.connection.commit()
    source = export_changes(jobs, 'y', ['INSERT INTO y VALUES(1)'])
    inputs = [{'database_target_id': TARGET, 'kind': 'capture', 'job_id': source, 'path': 'capture.changeset'}]
    reviewed = jobs.run('editor_transform_review', inputs=inputs, transform_operation='invert')
    assert jobs.run('editor_transform_cancel', job_id=reviewed['job_id'])['state'] == 'cancelled'
    again = jobs.run('editor_transform_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'],
                     confirmed=True)
    assert again['state'] == 'cancelled'
    assert not (jobs.run('editor_transform_files', job_id=reviewed['job_id']).get('files') or [])


def exported_bytes(jobs, job_id, path='capture.changeset'):
    import hashlib
    manager = next(iter(jobs.service.sqlite_capture_jobs.values()))
    with manager.download(job_id, 1, jobs.n.context.endpoint_id, path) as (stream, _row):
        return stream.read()


def test_inspection_family_pages_cells_and_extracts_the_real_changeset(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE i(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'i', ["INSERT INTO i VALUES(1, 'first')", "INSERT INTO i VALUES(2, 'second')"])
    catalog = jobs.run('editor_inspection_catalog')
    assert catalog['helper_available'] is True and catalog['database_mutation'] is False and catalog['apply_input'] is False
    base = dict(input_database_target_id=TARGET, input_kind='capture', input_job_id=source,
                input_path='capture.changeset')
    reviewed = jobs.run('editor_inspection_review_page', **base)
    jobs.run('editor_inspection_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_inspection_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    result = jobs.run('editor_inspection_result', job_id=reviewed['job_id'])
    text = str(result)
    assert 'first' in text and 'second' in text, text[:500]
    assert 'INSERT' in text.upper() or 'insert' in text, text[:300]
    assert reviewed['job_id'] in {row['job_id'] for row in jobs.run('editor_inspection_list')['jobs']}
    assert jobs.run('editor_inspection_reconcile', job_id=reviewed['job_id'])['state'] in {'artifact_verified', 'completed'}
    jobs.run('editor_inspection_files', job_id=reviewed['job_id'])
    cell = jobs.run('editor_inspection_review_cell', **base, record_number='1', column_index=1, side='new')
    jobs.run('editor_inspection_start', job_id=cell['job_id'], review_digest=cell['review_digest'], confirmed=True)
    assert settle(jobs.run, 'editor_inspection_status', cell['job_id'])['state'] == 'completed'
    cell_result = jobs.run('editor_inspection_result', job_id=cell['job_id'])['inspection']
    assert cell_result['preview_text'] == 'first' and cell_result['hex'] == '6669727374'
    extract = jobs.run('editor_inspection_review_extract', **base, record_number='2', column_index=1, side='new')
    jobs.run('editor_inspection_start', job_id=extract['job_id'], review_digest=extract['review_digest'], confirmed=True)
    done = settle(jobs.run, 'editor_inspection_status', extract['job_id'])
    assert done['state'] == 'completed', done
    files = jobs.run('editor_inspection_files', job_id=extract['job_id'])['files']
    assert files, 'the extracted value is kept as a file'
    cancelled = jobs.run('editor_inspection_review_page', **base)
    assert jobs.run('editor_inspection_cancel', job_id=cancelled['job_id'])['state'] == 'cancelled'
    with pytest.raises(Exception):
        jobs.run('editor_inspection_remove_artifact', job_id=extract['job_id'], confirmation='not it')
    jobs.run('editor_inspection_remove_artifact', job_id=extract['job_id'], confirmation=extract['job_id'])


def test_upload_family_receives_a_changeset_in_chunks_and_the_apply_uses_it(jobs):
    import base64
    import hashlib
    n = jobs.n
    n.connection.execute('CREATE TABLE u(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'u', ["INSERT INTO u VALUES(1, 'uploaded')"])
    payload = exported_bytes(jobs, source)
    catalog = jobs.run('editor_upload_catalog')
    assert catalog['helper_available'] is True and catalog['database_mutation'] is False
    assert catalog['chunk_bytes'] > 0
    # No application limit configured: the catalog says so rather than inventing one.
    assert catalog['maximum_upload_bytes'] is None
    created = jobs.run('editor_upload_create', filename='in.changeset', length=str(len(payload)),
                       expected_sha256=hashlib.sha256(payload).hexdigest())
    job_id = created['job_id']
    middle = len(payload) // 2
    for offset, part in ((0, payload[:middle]), (middle, payload[middle:])):
        jobs.run('editor_upload_chunk', job_id=job_id, offset=str(offset),
                 data_base64=base64.b64encode(part).decode(), sha256=hashlib.sha256(part).hexdigest())
    with pytest.raises(Exception):                         # a chunk that does not match its digest is refused
        jobs.run('editor_upload_chunk', job_id=job_id, offset='0',
                 data_base64=base64.b64encode(b'x').decode(), sha256='0' * 64)
    sealed = jobs.run('editor_upload_seal', job_id=job_id)
    done = settle(jobs.run, 'editor_upload_status', job_id)
    assert done['state'] in {'completed', 'artifact_verified'}, (sealed, done)
    assert job_id in {row['job_id'] for row in jobs.run('editor_upload_list')['jobs']}
    assert jobs.run('editor_upload_files', job_id=job_id)['files']
    assert jobs.run('editor_upload_reconcile', job_id=job_id)['state'] in {'artifact_verified', 'completed'}
    name = done['result']['artifact']['input_name']
    apply_job(jobs, job_id, path=name, source_kind='upload')
    assert file_rows(jobs, 'SELECT body FROM u') == [('uploaded',)]          # the uploaded bytes really applied
    cancelled = jobs.run('editor_upload_create', filename='x.changeset', length='10')
    assert jobs.run('editor_upload_cancel', job_id=cancelled['job_id'])['state'] == 'cancelled'
    with pytest.raises(Exception):
        jobs.run('editor_upload_remove_artifact', job_id=job_id, confirmation='not it')
    jobs.run('editor_upload_remove_artifact', job_id=job_id, confirmation=job_id)


def test_diff_family_compares_two_schemas_into_a_changeset(jobs):
    n = jobs.n
    n.connection.execute('CREATE TABLE f(id INTEGER PRIMARY KEY, v TEXT)')
    n.connection.execute("INSERT INTO f VALUES(1, 'main')")
    n.connection.commit()
    n.connection.execute("ATTACH DATABASE ':memory:' AS other")
    n.connection.execute('CREATE TABLE other.f(id INTEGER PRIMARY KEY, v TEXT)')
    n.connection.execute("INSERT INTO other.f VALUES(1, 'other')")
    n.connection.commit()
    catalog = jobs.run('editor_diff_catalog')
    assert catalog['helper_available'] is True
    assert {'main', 'other'} <= {row['name'] for row in catalog['schemas']}
    tables = jobs.run('editor_diff_tables', database='main')
    assert [row['name'] for row in tables['tables']] == ['f'] and tables['database'] == 'main'
    reviewed = jobs.run('editor_diff_review', database='main', source_database='other', table_name='f')
    jobs.run('editor_diff_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    receipt = settle(jobs.run, 'editor_diff_status', reviewed['job_id'])
    assert receipt['state'] == 'completed', receipt
    assert receipt['result']['artifact']['native_record_count'] == '1'
    assert reviewed['job_id'] in {row['job_id'] for row in jobs.run('editor_diff_list')['jobs']}
    assert jobs.run('editor_diff_files', job_id=reviewed['job_id'])['files']
    assert jobs.run('editor_diff_reconcile', job_id=reviewed['job_id'])['state'] in {'artifact_verified', 'completed'}
    cancelled = jobs.run('editor_diff_review', database='main', source_database='other', table_name='f')
    assert jobs.run('editor_diff_cancel', job_id=cancelled['job_id'])['state'] == 'cancelled'
    with pytest.raises(Exception):
        jobs.run('editor_diff_remove_artifact', job_id=reviewed['job_id'], confirmation='not it')
    jobs.run('editor_diff_remove_artifact', job_id=reviewed['job_id'], confirmation=reviewed['job_id'])


def deliver(jobs, identity, **draft):
    """Compile the delivery draft through the adapter's own ``serve`` and return the planned POST."""
    from pgadmin.cdeadmin.workspace.sqlite_editor_operations import serve
    return serve(jobs.service, jobs.server, {'database_target_id': TARGET, 'session_id': jobs.n.session.session_id,
                                              'request': {'operation_id': identity, 'draft': draft}})['binary_delivery']


def fetch(jobs, module, delivery, function='download'):
    """Run the workspace's download for a planned delivery and return the streamed bytes and the response."""
    payload = {key: value for key, value in delivery['payload'].items() if key != 'operation'}
    with jobs.app.test_request_context():
        response = getattr(module, function)(jobs.service, jobs.server, payload)
        try:
            return b''.join(response.response), response
        finally:
            response.close()


def test_delivery_family_streams_each_verified_artifact_exactly_once_per_request(jobs):
    import hashlib
    from pgadmin.cdeadmin.workspace import (sqlite_capture_service, sqlite_changeset_service, sqlite_diff_service,
                                            sqlite_inspection_service, sqlite_transform_service, sqlite_upload_service)
    n = jobs.n
    n.connection.execute('CREATE TABLE v(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    export = export_changes(jobs, 'v', ["INSERT INTO v VALUES(1, 'deliver')"])
    apply = apply_job(jobs, export)
    inputs = [{'database_target_id': TARGET, 'kind': 'capture', 'job_id': export, 'path': 'capture.changeset'}]
    reviewed = jobs.run('editor_transform_review', inputs=inputs, transform_operation='invert')
    jobs.run('editor_transform_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    assert settle(jobs.run, 'editor_transform_status', reviewed['job_id'])['state'] == 'completed'
    base = dict(input_database_target_id=TARGET, input_kind='capture', input_job_id=export, input_path='capture.changeset')
    page = jobs.run('editor_inspection_review_page', **base)
    jobs.run('editor_inspection_start', job_id=page['job_id'], review_digest=page['review_digest'], confirmed=True)
    assert settle(jobs.run, 'editor_inspection_status', page['job_id'])['state'] == 'completed'
    n.connection.execute("ATTACH DATABASE ':memory:' AS other")
    n.connection.execute('CREATE TABLE other.v(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.execute("INSERT INTO other.v VALUES(9, 'x')")
    n.connection.commit()
    diff = jobs.run('editor_diff_review', database='main', source_database='other', table_name='v')
    jobs.run('editor_diff_start', job_id=diff['job_id'], review_digest=diff['review_digest'], confirmed=True)
    assert settle(jobs.run, 'editor_diff_status', diff['job_id'])['state'] == 'completed'
    import base64
    payload = exported_bytes(jobs, export)
    upload = jobs.run('editor_upload_create', filename='d.changeset', length=str(len(payload)),
                      expected_sha256=hashlib.sha256(payload).hexdigest())
    jobs.run('editor_upload_chunk', job_id=upload['job_id'], offset='0', data_base64=base64.b64encode(payload).decode(),
             sha256=hashlib.sha256(payload).hexdigest())
    jobs.run('editor_upload_seal', job_id=upload['job_id'])
    assert settle(jobs.run, 'editor_upload_status', upload['job_id'])['state'] in {'completed', 'artifact_verified'}
    cases = [('export', export, sqlite_capture_service), ('apply', apply, sqlite_changeset_service),
             ('transform', reviewed['job_id'], sqlite_transform_service),
             ('inspection', page['job_id'], sqlite_inspection_service),
             ('diff', diff['job_id'], sqlite_diff_service), ('upload', upload['job_id'], sqlite_upload_service)]
    for family, job_id, module in cases:
        files = jobs.run(f'editor_{family}_files', job_id=job_id)['files']
        assert files, family
        row = files[0]
        delivery = deliver(jobs, f'editor_delivery_{family}', job_id=job_id, path=row['path'])
        assert delivery['method'] == 'POST' and delivery['requires_authenticated_workspace'] is True, family
        data, response = fetch(jobs, module, delivery)
        assert hashlib.sha256(data).hexdigest() == row['sha256'] and len(data) == int(row['size']), family
        assert 'no-store' in response.headers['Cache-Control'] and response.headers['X-Content-Type-Options'] == 'nosniff'
    with pytest.raises(Exception):                         # a path that is not one of the verified files is refused
        fetch(jobs, sqlite_capture_service, deliver(jobs, 'editor_delivery_export', job_id=export, path='../../etc/passwd'))


def test_delivery_conflict_value_streams_the_exact_current_bytes_of_a_waiting_conflict(jobs):
    import sqlite3
    from contextlib import closing
    from pgadmin.cdeadmin.workspace import sqlite_changeset_service
    n = jobs.n
    n.connection.execute('CREATE TABLE w(id INTEGER PRIMARY KEY, body TEXT)')
    n.connection.commit()
    source = export_changes(jobs, 'w', ["INSERT INTO w VALUES(3, 'incoming')"])
    with closing(sqlite3.connect(jobs.tmp / 'owned.sqlite')) as writer:
        writer.execute("INSERT INTO w VALUES(3, 'current value')")
        writer.commit()
    reviewed = jobs.run('editor_apply_review', source_database_target_id=TARGET, source_job_id=source,
                        path='capture.changeset', interactive_conflicts=True)
    jobs.run('editor_apply_start', job_id=reviewed['job_id'], review_digest=reviewed['review_digest'], confirmed=True)
    waiting = wait_for(jobs, 'editor_apply_status', reviewed['job_id'],
                       lambda row: row.get('pending_conflict', {}).get('waiting'))
    challenge = waiting['pending_conflict']['challenge']
    delivery = deliver(jobs, 'editor_delivery_conflict_value', job_id=reviewed['job_id'], challenge=challenge,
                       side='current', column_index=1)
    data, response = fetch(jobs, sqlite_changeset_service, delivery, 'download_conflict_value')
    assert data == b'current value' and 'no-store' in response.headers['Cache-Control']
    jobs.run('editor_apply_decide', job_id=reviewed['job_id'], challenge=challenge, choice='abort')
    settle(jobs.run, 'editor_apply_status', reviewed['job_id'])


def test_schema_source_catalog_and_receipt_lifecycle_through_the_adapter(jobs):
    import json
    from pgadmin.cdeadmin.workspace.sqlite_editor_operations import serve
    n = jobs.n
    n.connection.execute('CREATE TABLE original(id INTEGER PRIMARY KEY)')
    n.connection.execute('BEGIN')                     # retained DDL needs the caller's open transaction
    n.connection.execute('INSERT INTO original VALUES(1)')
    n.connection.execute('SAVEPOINT caller')

    def adapter(identity, **draft):
        return serve(jobs.service, jobs.server, {'database_target_id': TARGET, 'session_id': n.session.session_id,
                                                  'request': {'operation_id': identity, 'draft': draft}})
    captured = adapter('editor_schema_capture')
    resource = next(row['resource_id'] for row in captured['resources']
                    if row['resource_kind'] == 'table' and row['display_name'] == 'original')
    baseline = json.dumps(captured['document']['snapshot'])
    changes = [{'action': 'rename-table', 'resource_id': resource, 'name': 'renamed'}]
    altered = adapter('editor_schema_alter', baseline=baseline, alterations=changes)
    desired = json.dumps(altered['snapshot'])
    preview = adapter('editor_schema_preview', baseline=baseline, desired=desired, alterations=changes)
    reviewed = adapter('editor_schema_review', baseline=baseline, desired=desired,
                       execution_sha256=preview['execution_sha256'], alterations=changes)
    review_id = reviewed['review_id']
    assert review_id in {row['review_id'] for row in adapter('editor_schema_receipt_list')['receipts']}
    receipt = adapter('editor_schema_receipt_receipt', review_id=review_id)
    assert receipt['state'] == 'reviewed' and receipt['archived_read_only'] and not receipt['native_sql_requested']
    # Cancelling a review that has no active worker is a no-op by design; a running worker is cancelled in
    # test_schema_receipt_cancel_stops_a_running_worker_at_its_next_stage_and_rolls_the_stage_back.
    unchanged = adapter('editor_schema_receipt_cancel', review_id=review_id)
    assert unchanged['state'] == 'reviewed'
    started = adapter('editor_schema_start', review_id=review_id, review_digest=reviewed['review_digest'], confirmed=True)
    deadline = time.monotonic() + 10
    value = started
    while value.get('worker_active') or value['state'] in {'reviewed', 'unknown_outcome'}:
        assert time.monotonic() < deadline, value
        time.sleep(.02)
        value = adapter('editor_schema_receipt_receipt', review_id=review_id)
    assert value['state'] == 'applied_pending_caller_transaction', value
    assert n.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [('renamed',)]
    n.connection.execute('ROLLBACK TO caller')
    n.connection.execute('RELEASE caller')
    assert n.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [('original',)]
    with pytest.raises(ValueError):                             # removal needs the explicit confirmation
        adapter('editor_schema_receipt_remove', review_id=review_id, confirmed=False)
    adapter('editor_schema_receipt_remove', review_id=review_id, confirmed=True)
    assert review_id not in {row['review_id'] for row in adapter('editor_schema_receipt_list')['receipts']}


def test_schema_receipt_cancel_stops_a_running_worker_at_its_next_stage_and_rolls_the_stage_back(jobs, monkeypatch):
    """The dialog's cancel draft reaches a worker that is really running the reviewed DDL.

    The worker is held at a stage boundary (inside the first stage's preparation, before any DDL is sent) so the
    cancel always lands while it is active; it is then released and must stop before its next stage, roll back
    only its own savepoint and leave the caller's transaction and rows alone."""
    import json
    from pgadmin.cdeadmin.providers.sqlite import ddl_prepare
    from pgadmin.cdeadmin.workspace.sqlite_editor_operations import serve
    n = jobs.n
    n.connection.execute('CREATE TABLE original(id INTEGER PRIMARY KEY)')
    n.connection.execute('CREATE TABLE second(id INTEGER PRIMARY KEY)')
    n.connection.execute('BEGIN')
    n.connection.execute('INSERT INTO original VALUES(1)')
    n.connection.execute('SAVEPOINT caller')

    def adapter(identity, **draft):
        return serve(jobs.service, jobs.server, {'database_target_id': TARGET, 'session_id': n.session.session_id,
                                                  'request': {'operation_id': identity, 'draft': draft}})
    captured = adapter('editor_schema_capture')
    resources = {row['display_name']: row['resource_id'] for row in captured['resources']
                 if row['resource_kind'] == 'table'}
    baseline = json.dumps(captured['document']['snapshot'])
    changes = [{'action': 'rename-table', 'resource_id': resources['original'], 'name': 'renamed'},
               {'action': 'rename-table', 'resource_id': resources['second'], 'name': 'renamed_second'}]
    altered = adapter('editor_schema_alter', baseline=baseline, alterations=changes)
    desired = json.dumps(altered['snapshot'])
    preview = adapter('editor_schema_preview', baseline=baseline, desired=desired, alterations=changes)
    reviewed = adapter('editor_schema_review', baseline=baseline, desired=desired,
                       execution_sha256=preview['execution_sha256'], alterations=changes)
    review_id = reviewed['review_id']

    entered, release, calls = threading.Event(), threading.Event(), []
    real_prepare = ddl_prepare.prepare

    def held(*arguments, **options):
        calls.append(1)
        if len(calls) == 1:
            entered.set()
            assert release.wait(15), 'the test never released the held worker'
        return real_prepare(*arguments, **options)
    monkeypatch.setattr(ddl_prepare, 'prepare', held)
    try:
        adapter('editor_schema_start', review_id=review_id, review_digest=reviewed['review_digest'], confirmed=True)
        assert entered.wait(15), 'the worker never reached its first stage'
        running = adapter('editor_schema_receipt_receipt', review_id=review_id)
        assert running['worker_active'] and running['state'] == 'unknown_outcome', running
        cancelled = adapter('editor_schema_receipt_cancel', review_id=review_id)
        assert cancelled['worker_active'] and cancelled.get('cancel_requested_at'), cancelled
    finally:
        release.set()
    deadline = time.monotonic() + 15
    value = cancelled
    while value.get('worker_active') or value['state'] in {'reviewed', 'unknown_outcome'}:
        assert time.monotonic() < deadline, value
        time.sleep(.02)
        value = adapter('editor_schema_receipt_receipt', review_id=review_id)
    outcome = value['outcome']
    assert value['state'] == 'rolled_back_to_savepoint', value
    assert outcome['error_type'] == 'InterruptedError' and outcome['completed_statements'] == 1, outcome
    assert outcome['savepoint_cleanup_confirmed'] and outcome['caller_transaction_active'], outcome
    assert not outcome['native_ddl_acknowledged'] and not outcome['commit_dispatched']
    # Only the worker's own savepoint was rolled back: the schema is as it was and the caller's work remains.
    assert sorted(n.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()) == \
        [('original',), ('second',)]
    assert n.connection.execute('SELECT id FROM original').fetchall() == [(1,)] and n.connection.in_transaction
    # A second cancel against the finished worker is the no-op it always was.
    again = adapter('editor_schema_receipt_cancel', review_id=review_id)
    assert again['state'] == 'rolled_back_to_savepoint' and not again['worker_active']
    n.connection.execute('ROLLBACK TO caller')
    n.connection.execute('RELEASE caller')
    adapter('editor_schema_receipt_remove', review_id=review_id, confirmed=True)
    assert review_id not in {row['review_id'] for row in adapter('editor_schema_receipt_list')['receipts']}
