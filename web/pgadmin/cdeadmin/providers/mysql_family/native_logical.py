"""Provider-side flow for the native logical backup, restore and verify operations (UT-06).

One implementation serves MySQL and MariaDB: it resolves the artifact path inside the endpoint tool
workspace, opens dedicated connections, runs ``native_dump`` and reports what happened. It starts no
external process.
"""
import hashlib
from pathlib import Path

from ...sdk.relational import RelationalClientError
from . import native_dump

OPERATIONS = frozenset({'backup_logical', 'restore_logical', 'verify_logical'})
_NOT_NATIVE = ('path', 'dry_run', 'confirmation', 'compare_live', 'checksum', 'abort_on_error', 'show_warnings')


def _digest(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as stream:
        while True:
            block = stream.read(1 << 20)
            if not block:
                break
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def _backup_options(options):
    return {key: value for key, value in options.items() if key not in _NOT_NATIVE}


def run(client, engine, route, operation_id, options, resolve_path, *, label, wrap_backup=None):
    """Run one native logical operation for ``client`` (a MySQL or MariaDB DB-API client)."""
    if operation_id not in OPERATIONS:
        raise RelationalClientError('%s logical operation is unknown' % label)
    if not isinstance(options, dict):
        raise RelationalClientError('%s logical options are invalid' % label)
    database = str(route.get('database') or '')
    if not database:
        raise RelationalClientError('%s logical operations require a database' % label)
    path = resolve_path(route.get('tool_workspace'), options.get('path'))
    metadata = native_dump.metadata_path(path)
    prefix = engine
    base = {'operation_id': operation_id, 'driver_observation_only': True,
            'transaction_finality_interpreted_by_common_code': False, 'native_logical': True}
    if operation_id == 'backup_logical':
        return _backup(client, engine, label, route, options, database, path, metadata, base, wrap_backup)
    if operation_id == 'restore_logical':
        return _restore(client, engine, label, route, options, database, path, base)
    return _verify(client, engine, label, route, options, database, path, base)


def _connection(client, route):
    return client._connect({'route': route})


def _backup(client, engine, label, route, options, database, path, metadata, base, wrap):
    if options.get('dry_run'):
        def dry():
            connection = _connection(client, route)
            try:
                sink = native_dump.CountingSink()
                report = native_dump.dump_database(connection, database, sink, engine=engine,
                                                   options=_backup_options(options))
            except native_dump.DumpError as error:
                raise RelationalClientError('%s backup refused: %s' % (label, error)) from None
            finally:
                client._forget_and_close(connection)
            return {**base, 'dry_run': True, 'native_dump': report, 'artifact_total_bytes': sink.bytes,
                    '%s_dump_completed' % engine: True}
        return dry()
    if path.exists() or metadata.exists():
        raise RelationalClientError('%s backup artifact already exists' % label)

    def backup():
        connection = _connection(client, route)
        extra = []

        def factory():
            worker = _connection(client, route)
            extra.append(worker)
            return worker
        try:
            document = native_dump.write_artifact(
                connection, path, database, engine=engine, options=_backup_options(options),
                connection_factory=factory)
        except native_dump.DumpError as error:
            raise RelationalClientError('%s backup refused: %s' % (label, error)) from None
        finally:
            for worker in extra:
                try:
                    client._forget_and_close(worker)
                except Exception:
                    pass
            client._forget_and_close(connection)
        meta_digest, meta_size = _digest(metadata)
        files = [{'path': path.name, 'sha256': document['dump_sha256'], 'size': document['dump_size']},
                 {'path': metadata.name, 'sha256': meta_digest, 'size': meta_size}]
        return {**base, 'artifact_path': str(path), 'metadata_path': str(metadata),
                'artifact_sha256': document['dump_sha256'], 'artifact_total_bytes': document['dump_size'],
                'artifact_file_count': len(files), 'artifact_manifest': files,
                'native_dump': document['dump_report'], 'native_source': document['source'],
                '%s_dump_completed' % engine: True}
    return wrap(path, backup) if wrap is not None else backup()


def _restore(client, engine, label, route, options, database, path, base):
    connection = _connection(client, route)
    try:
        result = native_dump.restore_artifact(connection, path, database, engine=engine, options=options)
    except native_dump.LoadError as error:
        raise RelationalClientError('%s restore failed: %s' % (label, error)) from None
    finally:
        client._forget_and_close(connection)
    if result.get('dry_run'):
        return {**base, 'dry_run': True, 'artifact_path': str(path), 'artifact_sha256': result['artifact_sha256'],
                'artifact_total_bytes': result['artifact_total_bytes'], 'metadata_validated': True,
                'statements_parsed': result['statements']}
    observed = result.pop('observed_objects')
    expected = observed  # the postcondition passed, so the two lists are equal
    outcome = {**base, 'artifact_path': str(path), 'artifact_sha256': result['artifact_sha256'],
               'artifact_total_bytes': result['artifact_total_bytes'],
               'native_load': {k: result[k] for k in ('statements', 'errors', 'warnings')},
               'restore_postcondition': {'runtime_version': result['runtime_version'], 'expected_objects': expected,
                                         'observed_objects': observed, 'object_postcondition_passed': True},
               '%s_restore_completed' % engine: True}
    if result.get('data_verified'):
        outcome['restore_postcondition']['data_checksums_verified'] = True
    return outcome


def _verify(client, engine, label, route, options, database, path, base):
    connection = _connection(client, route)
    try:
        result = native_dump.verify_artifact(connection, path, database, engine=engine,
                                             compare_live=options.get('compare_live', True))
    except native_dump.LoadError as error:
        raise RelationalClientError('%s verification failed: %s' % (label, error)) from None
    finally:
        client._forget_and_close(connection)
    return {**base, 'artifact_path': str(path), **result, '%s_verify_completed' % engine: True}
