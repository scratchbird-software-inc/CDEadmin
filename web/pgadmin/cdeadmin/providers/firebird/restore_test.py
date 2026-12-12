"""Firebird "Test restore" (DM-OPS-06, DM-D20): restore a logical backup into a scratch database, compare, drop it.

The backup is restored with the reviewed service path into a scratch file the user names. The restore uses CREATE, never REPLACE, so a
file that already exists is refused by the server and nothing of the user's is overwritten. The scratch database is then compared with
the database as it is now (the same objects and the same number of rows in every table) and is always dropped again. A scratch file
that cannot be dropped is reported with its path and the test cannot pass.
"""

import os
import re
import stat
import time
from collections.abc import Mapping

from pgadmin.cdeadmin.sdk.relational import RelationalClientError
from ..restore_compare import compare

_ABSOLUTE = re.compile(r'^(?:/|[A-Za-z]:[\\/]|\\\\)')
OPTIONS = frozenset({'backup_file', 'scratch_database', 'confirmation'})  # the typed-name confirmation is checked by the review step

# User objects only: system objects, and the implicit domains of columns, are left out.
_OBJECTS = (
    ("table", "SELECT TRIM(RDB$RELATION_NAME) FROM RDB$RELATIONS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$VIEW_BLR IS NULL"),
    ("view", "SELECT TRIM(RDB$RELATION_NAME) FROM RDB$RELATIONS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$VIEW_BLR IS NOT NULL"),
    ("procedure", "SELECT TRIM(RDB$PROCEDURE_NAME) FROM RDB$PROCEDURES WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$PACKAGE_NAME IS NULL"),
    ("function", "SELECT TRIM(RDB$FUNCTION_NAME) FROM RDB$FUNCTIONS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$PACKAGE_NAME IS NULL"),
    ("package", "SELECT TRIM(RDB$PACKAGE_NAME) FROM RDB$PACKAGES WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0"),
    ("trigger", "SELECT TRIM(RDB$TRIGGER_NAME) FROM RDB$TRIGGERS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0"),
    ("generator", "SELECT TRIM(RDB$GENERATOR_NAME) FROM RDB$GENERATORS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0"),
    ("exception", "SELECT TRIM(RDB$EXCEPTION_NAME) FROM RDB$EXCEPTIONS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0"),
    ("domain", "SELECT TRIM(RDB$FIELD_NAME) FROM RDB$FIELDS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$FIELD_NAME NOT STARTING WITH 'RDB$'"),
)


def check_options(options, database):
    """The reviewed options, or ``RelationalClientError`` saying what is wrong. Nothing is touched."""
    if not isinstance(options, Mapping) or set(options) - OPTIONS:
        raise RelationalClientError('A Firebird test restore takes a backup file and a scratch database only')
    backup, scratch = options.get('backup_file'), options.get('scratch_database')
    for label, value in (('backup file', backup), ('scratch database', scratch)):
        if not isinstance(value, str) or not value.strip() or not _ABSOLUTE.match(value.strip()):
            raise RelationalClientError(f'The {label} is a full path on the server')
    backup, scratch = backup.strip(), scratch.strip()
    if scratch == backup:
        raise RelationalClientError('The scratch database cannot be the backup file')
    if scratch == str(database or '').strip():
        raise RelationalClientError('The scratch database cannot be the database being tested')
    return {'backup_file': backup, 'scratch_database': scratch}


def _contents(connection):
    """Every user object, and the number of rows in each table, as the open attachment sees them."""
    cursor = connection.cursor()
    objects, rows = [], {}
    try:
        for kind, statement in _OBJECTS:
            cursor.execute(statement)
            objects += [(kind, name) for (name,) in cursor.fetchall()]
        for kind, name in objects:
            if kind != 'table':
                continue
            try:
                cursor.execute('SELECT COUNT(*) FROM "' + name.replace('"', '""') + '"')
                rows[name] = cursor.fetchone()[0]
            except Exception:  # noqa: BLE001 - say it could not be counted, never zero
                rows[name] = None
    finally:
        cursor.close()
    connection.rollback()
    return objects, rows


def _restore(client, route, backup, scratch):
    """The reviewed logical restore into the scratch file (create only)."""
    options = {'backup_file': backup, 'restore_database': scratch, 'replace_existing': False, 'verbose': False}
    if route.get('attachment_mode') != 'embedded':
        client.run_server_operation({'route': dict(route)}, 'restore_logical', scratch, options)
        return
    # The embedded provider pins the backup and the destination by file identity: only its own reviewed restore is accepted.
    from .provider import _resources
    connection = client._connect({'route': dict(route)})
    try:
        target = next(row for row in _resources(connection, {}) if row['resource_kind'] == 'database')
    finally:
        client._forget_and_close(connection)
    request = {'resource_kind': 'database', 'operation_id': 'restore_logical', 'target_resource': target,
               '_provider_route': dict(route), 'draft': options}
    problems = client.validate_admin_operation(request)['errors']
    if problems:
        raise RelationalClientError('The restore was not accepted: ' + '; '.join(str(item.get('message')) for item in problems))
    result = client.apply_admin_operation(client.plan_admin_operation(request))
    if not result.get('accepted'):
        raise RelationalClientError('The restore was not accepted')


def run(client, route, options):
    """Restore, compare and drop. Returns the observation recorded for the operation."""
    database = route.get('database')
    values = check_options(options, database)
    scratch, backup = values['scratch_database'], values['backup_file']
    scratch_route = {**route, 'database': scratch}
    # A scratch file that is already there is never ours to drop: refuse before anything is restored or removed.
    if _exists(client, scratch_route):
        raise RelationalClientError('The scratch database already exists on the server; choose a name that is not in use')
    started = time.time()
    restored = False
    made = None
    leftover = None
    try:
        # CREATE only: the server refuses a scratch file that exists, so nothing is overwritten.
        _restore(client, route, backup, scratch)
        restored = True
        made = _identity(scratch, route)
        copy = client._connect({'route': scratch_route})
        try:
            objects_copy, rows_copy = _contents(copy)
        finally:
            client._forget_and_close(copy)
    finally:
        # Only what this run created is dropped: the scratch file did not exist above, so one that exists now is a restore's.
        if restored or _exists(client, scratch_route):
            try:
                _drop(client, route, scratch_route, scratch, made if restored else None)
            except Exception as error:  # noqa: BLE001 - report it; the test cannot pass with a file left behind
                leftover = f'{type(error).__name__}: {error}'[:300]
    now = client._connect({'route': dict(route)})
    try:
        objects_now, rows_now = _contents(now)
    finally:
        client._forget_and_close(now)
    result = {'operation': 'firebird-test-restore', 'backup_file': backup, 'scratch_database': scratch,
              'scratch_dropped': leftover is None, 'driver_returned': True,
              'seconds': round(time.time() - started, 1), **compare(objects_now, objects_copy, rows_now, rows_copy)}
    if leftover is not None:
        result.update(matched=False, leftover_scratch=scratch, scratch_drop_error=leftover,
                      difference_count=result['difference_count'] + 1,
                      differences=[f'scratch database {scratch} could not be dropped and is still on the server: {leftover}',
                                   *result['differences']][:20])
    return result


def _exists(client, route):
    """Whether the scratch database can be attached (a failed restore may have left a partial file)."""
    try:
        connection = client._connect({'route': route})
    except Exception:  # noqa: BLE001
        return False
    client._forget_and_close(connection)
    return True


def _identity(path, route):
    """The scratch file's identity as the restore left it (embedded only: the server owns the file otherwise)."""
    if route.get('attachment_mode') != 'embedded':
        return None
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise RelationalClientError('The restored scratch database is not a regular file')
    return (info.st_dev, info.st_ino)


def _drop(client, route, scratch_route, scratch, made):
    """Remove the scratch database: through the server, or for an embedded file this run created, the file itself."""
    if route.get('attachment_mode') != 'embedded':
        client.drop_database({'route': scratch_route}, scratch, 'firebird-drop-database')
        return
    # The embedded provider has no file deleter. This run created the file and is still its owner: delete it only if it is
    # still that same regular file (never a replacement, link or directory put there since).
    now = os.lstat(scratch) if os.path.lexists(scratch) else None
    if now is None:
        return
    if made is None or not stat.S_ISREG(now.st_mode) or (now.st_dev, now.st_ino) != made:
        raise RelationalClientError('The scratch database is no longer the file the restore made; it was left alone')
    os.unlink(scratch)
