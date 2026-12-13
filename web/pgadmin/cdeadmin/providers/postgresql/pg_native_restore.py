"""PostgreSQL restore, native (UT-04): what ``pg_restore`` does for a custom-format archive.

Reads archives written by this product or by ``pg_dump -Fc`` and runs them
against a database through psycopg.  Entries run in table-of-contents order
(which ``pg_dump`` and :mod:`pg_native_dump` already sort into pre-data, data
and post-data); each runs under the search path of its schema, its owner is
set as ``ALTER ... OWNER TO``, table data is loaded with ``COPY ... FROM
STDIN``.  Options mirror the ones the product's dialogs offer: schema only,
data only, clean, if-exists, no owner, no privileges, no comments,
single transaction, selected schemas and tables, continue on error, dry run.

With ``jobs`` > 1 the table data is loaded by real threads, each on its own
connection, once the pre-data entries are in.
"""
import threading

from . import pg_archive as pa
from .pg_native_dump import owner_statement, search_path_value

DATA_DESCS = {'TABLE DATA'}
SKIP_WITHOUT_SCHEMA = {'ENCODING', 'STDSTRINGS', 'SEARCHPATH'}


class RestoreError(RuntimeError):
    """A statement failed, or the archive cannot be restored as asked."""

    def __init__(self, message, entry=None):
        super().__init__(message)
        self.entry = entry


def default_options():
    return {'schema_only': False, 'data_only': False, 'clean': False, 'no_owner': False,
            'no_acl': False, 'no_comments': False, 'single_transaction': False, 'schemas': None, 'tables': None,
            'continue_on_error': False, 'dry_run': False, 'jobs': 1, 'create_database': False}


def selected_entries(toc, options):
    schemas = set(options['schemas']) if options['schemas'] else None
    tables = set(options['tables']) if options['tables'] else None
    chosen = []
    for entry in toc:
        desc = entry.desc
        if desc in ('DATABASE', 'DATABASE PROPERTIES'):
            continue                      # databases are created and connected to outside the archive
        is_data = desc in DATA_DESCS or desc in ('SEQUENCE SET', 'BLOBS', 'BLOB COMMENTS') or desc.endswith(' DATA')
        if options['schema_only'] and is_data:
            continue
        if options['data_only'] and not is_data and desc not in SKIP_WITHOUT_SCHEMA:
            continue
        if options['no_acl'] and desc == 'ACL':
            continue
        if options['no_comments'] and desc == 'COMMENT':
            continue
        if schemas is not None and desc not in SKIP_WITHOUT_SCHEMA:
            name = entry.tag if desc == 'SCHEMA' else entry.namespace
            if name not in schemas:
                continue
        if tables is not None and desc in ('TABLE', 'TABLE DATA', 'TABLE ATTACH', 'INDEX', 'CONSTRAINT', 'FK CONSTRAINT', 'TRIGGER', 'RULE'):
            base = entry.tag.split(' ')[0] if desc in ('CONSTRAINT', 'FK CONSTRAINT', 'TRIGGER', 'RULE') else entry.tag
            if base not in tables and (entry.namespace + '.' + base) not in tables:
                continue
        chosen.append(entry)
    return chosen


from .pg_native_dump import CLEAN_DESCS, tolerant_drop as drop_statement


def clean_phase(cursor, entries, report):
    """Drop what the archive will recreate, in reverse table-of-contents order (dependents first).

    Indexes, constraints, triggers, rules and comments go with their table, as in ``pg_restore --clean``.
    """
    for entry in reversed(entries):
        if entry.desc in CLEAN_DESCS and entry.drop_stmt:
            cursor.execute(drop_statement(entry))
            report['executed'] += 1


def run_entry(cursor, archive, entry, options, *, load_data=True):
    """Execute one entry; returns the number of statements run."""
    count = 0
    if entry.desc in SKIP_WITHOUT_SCHEMA:
        cursor.execute(entry.defn)
        return 1
    cursor.execute("SELECT pg_catalog.set_config('search_path', %s, false)", (search_path_value(entry.namespace),))
    if entry.defn:
        cursor.execute(entry.defn)
        count += 1
    if entry.had_dumper and entry.copy_stmt and load_data:
        copy_data(cursor, archive, entry)
        count += 1
    if not options['no_owner'] and entry.owner and entry.defn:
        statement = owner_statement(entry)
        if statement:
            cursor.execute(statement)
            count += 1
    return count


def copy_data(cursor, archive, entry):
    with cursor.copy(entry.copy_stmt.rstrip().rstrip(';').replace('FROM stdin', 'FROM STDIN')) as copy:
        tail = b''
        for piece in archive.iter_data(entry):
            data = tail + piece
            # keep the last bytes: the terminator ``\.`` and blank lines are not data
            tail = data[-8:]
            body = data[:-8]
            if body:
                copy.write(body)
        final = tail
        for marker in (b'\\.\n\n\n', b'\\.\n\n', b'\\.\n'):
            if final.endswith(marker) and (len(final) == len(marker) or final[-len(marker) - 1:-len(marker)] == b'\n'):
                final = final[:-len(marker)]
                break
        else:
            if final.endswith(b'\\.'):
                final = final[:-2]
        if final:
            copy.write(final)


def restore_archive(connection, path, *, connection_factory=None, **given):
    """Restore a custom-format archive into the connected database.  Returns a report dict."""
    options = default_options()
    unknown = set(given) - set(options)
    if unknown:
        raise RestoreError('Unknown restore options: ' + ', '.join(sorted(unknown)))
    options.update(given)
    if options['schema_only'] and options['data_only']:
        raise RestoreError('Schema only and data only exclude each other')
    jobs = options['jobs']
    if jobs < 1 or jobs > 32:
        raise RestoreError('Select between 1 and 32 jobs')
    if jobs > 1 and (connection_factory is None or options['single_transaction']):
        raise RestoreError('Parallel restore needs a connection factory and cannot be a single transaction')
    archive = pa.ArchiveReader.open(path)
    try:
        entries = selected_entries(archive.toc, options)
        report = {'entries': len(entries), 'executed': 0, 'errors': [], 'dry_run': options['dry_run'], 'jobs': jobs,
                  'source': {'database': archive.dbname, 'server': archive.remote_version, 'dump': archive.dump_version}}
        if options['dry_run']:
            report['plan'] = [{'id': e.dump_id, 'type': e.desc, 'tag': e.tag, 'schema': e.namespace} for e in entries]
            return report
        connection.autocommit = not options['single_transaction']
        cursor = connection.cursor()
        try:
            if options['single_transaction']:
                cursor.execute('BEGIN')
            if options['clean']:
                try:
                    clean_phase(cursor, entries, report)
                except Exception as error:
                    raise RestoreError('Clean failed: %s' % error) from error
            data = [e for e in entries if e.had_dumper and e.copy_stmt] if jobs > 1 else []
            first_data = next((i for i, e in enumerate(entries) if e in data), None) if data else None
            for index, entry in enumerate(entries):
                if first_data is not None and entry in data:
                    continue
                if first_data is not None and index > first_data and entry.section == pa.SECTION_POST_DATA and not report.get('data_done'):
                    _parallel_load(archive, data, options, jobs, connection_factory, report)
                    report['data_done'] = True
                _run(cursor, archive, entry, options, report)
            if data and not report.get('data_done'):
                _parallel_load(archive, data, options, jobs, connection_factory, report)
            if options['single_transaction']:
                cursor.execute('COMMIT')
        except BaseException:
            if options['single_transaction']:
                try:
                    cursor.execute('ROLLBACK')
                except Exception:
                    pass
            raise
        finally:
            cursor.close()
        report.pop('data_done', None)
        return report
    finally:
        archive.close()


def _run(cursor, archive, entry, options, report):
    try:
        report['executed'] += run_entry(cursor, archive, entry, options)
    except Exception as error:
        if options['single_transaction'] or not options['continue_on_error']:
            raise RestoreError('Entry %d (%s %s) failed: %s' % (entry.dump_id, entry.desc, entry.tag, error), entry) from error
        report['errors'].append({'id': entry.dump_id, 'type': entry.desc, 'tag': entry.tag, 'error': str(error)})
        try:
            cursor.connection.rollback()
        except Exception:
            pass


def _parallel_load(archive, entries, options, jobs, factory, report):
    """Load table data with real threads; the archive is read under a lock, the COPY runs per connection."""
    lock = threading.Lock()
    queue = list(entries)
    errors = []

    def worker():
        connection = factory()
        connection.autocommit = True
        try:
            cursor = connection.cursor()
            while True:
                with lock:
                    if errors or not queue:
                        return
                    entry = queue.pop(0)
                    pieces = list(archive.iter_data(entry))       # read under the lock: one file position
                cursor.execute("SELECT pg_catalog.set_config('search_path', %s, false)", (search_path_value(entry.namespace),))
                with cursor.copy(entry.copy_stmt.rstrip().rstrip(';').replace('FROM stdin', 'FROM STDIN')) as copy:
                    copy.write(_strip_terminator(b''.join(pieces)))
                with lock:
                    report['executed'] += 1
        except BaseException as error:      # noqa: BLE001 - reported below
            with lock:
                errors.append(error)
        finally:
            try:
                connection.close()
            except Exception:
                pass

    threads = [threading.Thread(target=worker, name='pg-restore-%d' % n) for n in range(min(jobs, max(1, len(entries))))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        raise RestoreError('Parallel data load failed: %s' % errors[0]) from errors[0]


def _strip_terminator(data):
    for marker in (b'\\.\n\n\n', b'\\.\n\n', b'\\.\n'):
        if data.endswith(marker) and (len(data) == len(marker) or data[-len(marker) - 1:-len(marker)] == b'\n'):
            return data[:-len(marker)]
    return data
