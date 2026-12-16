##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Command-line front end of the native dump and restore (UT-04) for the inherited Backup and Restore dialogs.

The dialogs build a ``pg_dump`` / ``pg_restore`` / ``psql`` command line and run it as a background job (process
log, progress, cancel). This module accepts those same arguments and runs the native code instead, so a database
is backed up and restored without any PostgreSQL client program installed:

    python native_tools/bin/pg_native_launcher.py dump    ARGS...     what the dialog would give pg_dump
    python native_tools/bin/pg_native_launcher.py restore ARGS...     what the dialog would give pg_restore
    python native_tools/bin/pg_native_launcher.py sql     ARGS...     what the dialog would give psql (plain script)

The launcher lives in its own directory: this package has modules named like standard-library ones (``types``), so it
must not be the script's directory.

An option the native code does not implement is refused with a message and exit status 1; it is never ignored,
so a backup cannot silently differ from what the dialog asked for. The password comes from ``PGPASSWORD``, as
for the vendor programs.
"""

import argparse
import os
import sys
from pathlib import Path

class Refused(Exception):
    """The command line asks for something the native code does not do."""


def split_identifier(text):
    """``"My Schema"."t"`` -> ['My Schema', 't']; a plain ``schema.table`` -> ['schema', 'table']."""
    parts, current, quoted, index = [], [], False, 0
    while index < len(text):
        char = text[index]
        if quoted:
            if char == '"':
                if text[index + 1:index + 2] == '"':
                    current.append('"')
                    index += 1
                else:
                    quoted = False
            else:
                current.append(char)
        elif char == '"':
            quoted = True
        elif char == '.':
            parts.append(''.join(current))
            current = []
        else:
            current.append(char)
        index += 1
    parts.append(''.join(current))
    return parts


def single_name(text):
    parts = split_identifier(text)
    if len(parts) != 1 or any(ch in parts[0] for ch in '*?[') and '"' not in text:
        raise Refused('The pattern %r is not an exact schema name; patterns are not supported natively' % text)
    return parts[0]


def table_name(text):
    parts = split_identifier(text)
    if len(parts) not in (1, 2) or any(any(ch in part for ch in '*?[') for part in parts) and '"' not in text:
        raise Refused('The pattern %r is not an exact table name; patterns are not supported natively' % text)
    return '.'.join(parts)


def _parser(prog, clean_flags=('--clean', '-c')):
    parser = argparse.ArgumentParser(prog=prog, allow_abbrev=False, add_help=False)
    parser.add_argument('--file', '-f')
    parser.add_argument('--host', '-h')
    parser.add_argument('--port', '-p')
    parser.add_argument('--username', '-U')
    parser.add_argument('--no-password', '-w', action='store_true')
    parser.add_argument('--dbname', '-d')
    parser.add_argument('--role')
    parser.add_argument('--verbose', '-v', action='store_true')
    parser.add_argument('--format', '-F')
    parser.add_argument('--jobs', '-j', type=int, default=1)
    parser.add_argument('--schema-only', '-s', action='store_true')
    parser.add_argument('--data-only', '-a', action='store_true')
    parser.add_argument(*clean_flags, dest='clean', action='store_true')
    parser.add_argument('--no-owner', '-O', action='store_true')
    parser.add_argument('--no-privileges', '--no-acl', '-x', action='store_true')
    parser.add_argument('--no-comments', action='store_true')
    parser.add_argument('--schema', '-n', action='append', default=[])
    parser.add_argument('--table', '-t', action='append', default=[])
    parser.add_argument('--exclude-schema', '-N', action='append', default=[])
    parser.add_argument('--exclude-table', '-T', action='append', default=[])
    return parser


# Options each tool accepts besides the shared ones above, and the ones that are harmless to accept because the
# native code already behaves that way. Anything else a dialog can send is refused by name.
_DUMP_EXTRA = (('--compress', '-Z'), ('--blobs', '--large-objects', '-b', '-B', '--no-blobs', '--no-large-objects'),
               ('--create', '-C'), ('--if-exists',), ('--encoding', '-E'), ('--lock-wait-timeout',))
_RESTORE_EXTRA = (('--create', '-C'), ('--if-exists',), ('--single-transaction', '-1'), ('--exit-on-error', '-e'),
                  ('--no-data-for-failed-tables',), ('--list', '-l'))


def _split(argv, extras):
    """Separate the known options from the rest, so the rest can be named in the refusal."""
    parser = _parser('native')
    for group in extras:
        kind = {'--compress': int, '--encoding': str, '--lock-wait-timeout': str}.get(group[0])
        flag = group[0]
        dest = flag.lstrip('-').replace('-', '_')
        if kind is None:
            parser.add_argument(*group, dest=dest, action='store_true')
        else:
            parser.add_argument(*group, dest=dest, type=kind)
    return parser.parse_known_args(argv)


def _connect_parameters(args):
    parameters = {'dbname': args.dbname or os.environ.get('PGDATABASE') or 'postgres'}
    for key, value in (('host', args.host), ('port', args.port), ('user', args.username)):
        if value:
            parameters[key] = value
    if os.environ.get('PGPASSWORD'):
        parameters['password'] = os.environ['PGPASSWORD']
    return parameters


def _opener(parameters, role=None):
    import psycopg
    from psycopg import sql

    def open_connection():
        connection = psycopg.connect(**parameters, connect_timeout=30)
        if role:
            connection.autocommit = True
            connection.execute(sql.SQL('SET ROLE {}').format(sql.Identifier(role)))
        return connection
    return open_connection


def _refuse_rest(rest, tool):
    leftover = [item for item in rest if item.startswith('-')]
    if leftover:
        raise Refused('%s does not support %s natively' % (tool, ', '.join(leftover)))


def run_dump(argv, out=sys.stdout):
    args, rest = _split(argv, _DUMP_EXTRA)
    # The dialog sends --section when only some sections are wanted; the native dump writes whole archives.
    sections = [item for item in rest if item.startswith('--section')]
    if sections:
        raise Refused('Choosing sections (%s) is not supported natively; use Only data or Only schema' % ', '.join(sections))
    _refuse_rest(rest, 'The native dump')
    # The database comes last on the line, as for pg_dump.
    positional = [item for item in rest if not item.startswith('-')]
    if positional:
        if args.dbname or len(positional) > 1:
            raise Refused('Only one database can be dumped')
        args.dbname = positional[0]
    if not args.file:
        raise Refused('A file name is required (--file)')
    format_name = {'c': 'custom', 'custom': 'custom', 'p': 'plain', 'plain': 'plain'}.get(args.format or 'p')
    if format_name is None:
        raise Refused('The %s archive format is not produced natively; use the custom or plain format' % {'t': 'tar', 'd': 'directory'}.get(args.format, args.format))
    for flag, wanted in (('create', 'Include CREATE DATABASE'), ('if_exists', 'Use IF EXISTS'), ('encoding', 'Choosing the dump encoding'),
                         ('lock_wait_timeout', 'The lock wait timeout')):
        if getattr(args, flag, None):
            raise Refused('%s is not supported by the native dump' % wanted)
    if args.schema_only and args.data_only:
        raise Refused('Only data and only schema exclude each other')
    from pgadmin.cdeadmin.providers.postgresql import pg_native_dump
    parameters = _connect_parameters(args)
    open_connection = _opener(parameters, args.role)
    compression = 'none' if args.compress == 0 else 'gzip'
    target = Path(args.file)
    if target.is_file():
        target.unlink()          # the file chooser has already asked the user whether to replace it
    with open_connection() as connection:
        outcome = pg_native_dump.dump_database(
            connection, str(target), format=format_name, compression=compression, jobs=args.jobs,
            connection_factory=open_connection, clean=args.clean,
            schemas=[single_name(item) for item in args.schema] or None,
            exclude_schemas=[single_name(item) for item in args.exclude_schema],
            tables=[table_name(item) for item in args.table] or None,
            exclude_tables=[table_name(item) for item in args.exclude_table],
            include_schema=not args.data_only, include_data=not args.schema_only,
            include_acl=not args.no_privileges, include_owner=not args.no_owner,
            include_comments=not args.no_comments)
    print('native dump of %s: %d entries, %d tables with data, %s format, %d job(s), written to %s' % (
        parameters['dbname'], outcome['entries'], outcome['tables_with_data'], format_name, outcome['jobs'], args.file), file=out)
    return 0


def run_restore(argv, out=sys.stdout):
    args, rest = _split(argv, _RESTORE_EXTRA)
    sections = [item for item in rest if item.startswith('--section')]
    if sections:
        raise Refused('Choosing sections (%s) is not supported natively; use Only data or Only schema' % ', '.join(sections))
    _refuse_rest(rest, 'The native restore')
    positional = [item for item in rest if not item.startswith('-')]
    if len(positional) != 1:
        raise Refused('Exactly one archive file is needed')
    path = positional[0]
    if args.format and args.format not in ('c', 'custom'):
        raise Refused('Only a custom-format archive is restored natively (plain scripts run through the SQL step)')
    from pgadmin.cdeadmin.providers.postgresql import pg_archive, pg_native_restore
    if args.list:
        reader = pg_archive.ArchiveReader.open(path)
        try:
            print('; Archive created for database %s, server %s\n; Entries: %d' % (reader.dbname, reader.remote_version, len(reader.toc)), file=out)
            for entry in reader.toc:
                print('%d; %s %s %s %s' % (entry.dump_id, entry.desc, entry.namespace or '-', entry.tag, entry.owner or '-'), file=out)
        finally:
            reader.close()
        return 0
    if args.if_exists and not args.clean:
        raise Refused('IF EXISTS applies only together with Clean before restore')
    parameters = _connect_parameters(args)
    open_connection = _opener(parameters, args.role)
    with open_connection() as connection:
        report = pg_native_restore.restore_archive(
            connection, path, clean=args.clean, schema_only=args.schema_only, data_only=args.data_only,
            no_owner=args.no_owner, no_acl=args.no_privileges, no_comments=args.no_comments,
            single_transaction=args.single_transaction, continue_on_error=not args.exit_on_error,
            schemas=[single_name(item) for item in args.schema] or None,
            tables=[table_name(item) for item in args.table] or None,
            create_database=bool(args.create), jobs=args.jobs, connection_factory=open_connection)
    print('native restore into %s: %d entries, %d statements executed, %d errors' % (
        parameters['dbname'], report['entries'], report['executed'], len(report['errors'])), file=out)
    for error in report['errors'][:50]:
        print('error: %s' % error, file=sys.stderr)
    return 1 if report['errors'] and args.exit_on_error else 0


def run_sql(argv, out=sys.stdout):
    """A plain script, as the dialog gives it to psql: ``--dbname D [-c \\restrict KEY] --file F --host H ...``."""
    parser = _parser('native', clean_flags=('--clean',))      # psql's -c is a command, not pg_dump's clean
    parser.add_argument('-c', action='append', default=[])
    args, rest = parser.parse_known_args(argv)
    _refuse_rest(rest, 'The native script run')
    if not args.file or not args.dbname:
        raise Refused('A database (--dbname) and a script (--file) are required')
    # ``\restrict`` is a psql meta-command that guards against a hostile script; the native runner has no meta-commands.
    commands = [item for item in args.c if not item.startswith('\\restrict ')]
    if commands:
        raise Refused('The native script run does not execute -c commands')
    from pgadmin.cdeadmin.providers.postgresql import pg_script
    open_connection = _opener(_connect_parameters(args), args.role)
    with open_connection() as connection:
        report = pg_script.run_script(connection, Path(args.file).read_text(encoding='utf8'),
                                      connect=_opener_for(_connect_parameters(args), args.role))
    print('native script run into %s: %d statements, %d copies' % (args.dbname, report['statements'], report['copies']), file=out)
    for error in report['errors'][:50]:
        print('error: %s' % error, file=sys.stderr)
    return 1 if report['errors'] else 0


def run_dumpall(argv, out=sys.stdout):
    """The Backup dialog's server and global-objects backups, as it would give them to ``pg_dumpall``."""
    parser = _parser('native', clean_flags=('--clean', '-c'))
    parser.add_argument('--database', dest='maintenance_db')
    for flag in ('--globals-only', '--roles-only', '--tablespaces-only', '--no-tablespaces', '--no-role-passwords',
                 '--no-security-labels', '--if-exists'):
        parser.add_argument(flag, action='store_true')
    args, rest = parser.parse_known_args(argv)
    sections = [item for item in rest if item.startswith('--section')]
    if sections:
        raise Refused('Choosing sections (%s) is not supported natively; use Only data or Only schema' % ', '.join(sections))
    _refuse_rest(rest, 'The native cluster dump')
    if [item for item in rest if not item.startswith('-')]:
        raise Refused('A cluster dump takes no database name; the maintenance database is --database')
    if not args.file:
        raise Refused('A file name is required (--file)')
    if args.schema_only and args.data_only:
        raise Refused('Only data and only schema exclude each other')
    if args.roles_only and args.tablespaces_only:
        raise Refused('Only roles and only tablespaces exclude each other')
    if args.if_exists and not args.clean:
        raise Refused('IF EXISTS applies only together with Clean')
    globals_only = args.globals_only or args.roles_only or args.tablespaces_only
    args.dbname = args.maintenance_db or args.dbname
    from pgadmin.cdeadmin.providers.postgresql import pg_native_dumpall
    parameters = _connect_parameters(args)
    open_connection = _opener(parameters, args.role)
    target = Path(args.file)
    if target.is_file():
        target.unlink()          # the file chooser has already asked the user whether to replace it
    with open_connection() as connection:
        report = pg_native_dumpall.dump_cluster(
            connection, str(target),
            open_database=_opener_for(parameters, args.role),
            include_roles=not args.tablespaces_only, include_tablespaces=not args.roles_only and not args.no_tablespaces,
            include_databases=not globals_only, include_schema=not args.data_only, include_data=not args.schema_only,
            include_owner=not args.no_owner, include_acl=not args.no_privileges, include_comments=not args.no_comments,
            include_security_labels=not args.no_security_labels, include_tablespace_clauses=not args.no_tablespaces,
            include_role_passwords=not args.no_role_passwords, clean=args.clean, if_exists=args.if_exists)
    print('native cluster dump: %d roles, %d tablespaces, %d databases, written to %s' % (
        report['roles'], report['tablespaces'], len(report['databases']), args.file), file=out)
    return 0


def _opener_for(parameters, role=None):
    """``open(name)``: a context-managed connection to another database of the same server."""
    return lambda name: _opener({**parameters, 'dbname': name}, role)()


def run_psql(argv, out=sys.stdout):
    """The PSQL tool's terminal: ``CONNECTION_STRING`` (the password in ``PGPASSWORD``), run natively."""
    from pgadmin.cdeadmin.providers.postgresql import pg_native_psql
    return pg_native_psql.main(argv)


def run_copy(argv, out=sys.stdout):
    """The Import/Export dialog's psql ``\\copy``, run natively: ``--dbname D --file F --copy-direction from|to
    --copy-statement "COPY ... STDIN|STDOUT WITH (...)"``. The file is on this (client) side, as ``\\copy`` has it."""
    parser = _parser('native')
    parser.add_argument('--copy-direction', choices=('from', 'to'))
    parser.add_argument('--copy-statement')
    args, rest = parser.parse_known_args(argv)
    _refuse_rest(rest, 'The native copy')
    if not args.file or not args.dbname or not args.copy_direction or not args.copy_statement:
        raise Refused('A database, a file, a direction and a COPY statement are required')
    statement = args.copy_statement.strip().rstrip(';')
    marker = 'STDIN' if args.copy_direction == 'from' else 'STDOUT'
    if not statement.upper().startswith('COPY ') or marker not in statement.upper():
        raise Refused('The statement must be COPY ... %s ...' % marker)
    open_connection = _opener(_connect_parameters(args), args.role)
    count = 0
    with open_connection() as connection:
        with connection.cursor() as cursor:
            if args.copy_direction == 'from':
                with open(args.file, 'rb') as source, cursor.copy(statement) as copy:
                    while True:
                        chunk = source.read(1 << 20)
                        if not chunk:
                            break
                        copy.write(chunk)
            else:
                with open(args.file, 'wb') as target, cursor.copy(statement) as copy:
                    for chunk in copy:
                        target.write(bytes(chunk))
            count = cursor.rowcount
    print('native copy %s %s: %s rows' % (args.copy_direction, args.dbname, count if count is not None and count >= 0 else 'n/a'), file=out)
    return 0


COMMANDS = {'dump': run_dump, 'dumpall': run_dumpall, 'restore': run_restore, 'sql': run_sql, 'copy': run_copy, 'psql': run_psql}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in COMMANDS:
        print('usage: pg_native_cli.py dump|dumpall|restore|sql|copy|psql ARGS...', file=sys.stderr)
        return 2
    try:
        return COMMANDS[argv[0]](argv[1:])
    except Refused as refusal:
        print('error: %s' % refusal, file=sys.stderr)
        return 1
    except Exception as error:      # noqa: BLE001 - reported as the job's output
        print('error: %s' % (str(error).strip() or type(error).__name__), file=sys.stderr)
        return 1
