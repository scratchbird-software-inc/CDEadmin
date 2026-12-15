"""G2: the Backup and Restore dialogs (database, schema and table menus) run the native dump and restore.

The dialogs build a ``pg_dump`` / ``pg_restore`` / ``psql`` command line and run it as a background job. The jobs now
start ``pg_native_launcher.py`` with that same command line, so no PostgreSQL client program is needed. Proved here:

* the routes start the native launcher, never ask for a utility path, and never touch ``pg_dump``, ``pg_restore`` or
  ``psql`` (the manager's ``utility`` raises if asked for one of them);
* the argument builders of the dialogs produce command lines the native front end accepts, for the options it supports,
  and it refuses with a message, never ignores, the ones it does not;
* a live round trip (dump, restore, plain script) runs with an empty ``PATH``, and the archive is readable by the
  vendor ``pg_restore`` when one is installed.
"""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]

from pgadmin.cdeadmin.providers.postgresql import native_tools, pg_native_cli  # noqa: E402

LAUNCHER = Path(native_tools.bin_directory()) / 'pg_native_launcher.py'
LIVE = os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL')
live = pytest.mark.skipif(not LIVE, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set: not run')


def settings():
    return json.loads(LIVE)


def run(*argv, password=None):
    """The launcher as the background job starts it: this interpreter, an environment with no PATH."""
    env = {'PATH': '/nonexistent'}
    if password:
        env['PGPASSWORD'] = password
    return subprocess.run([sys.executable, str(LAUNCHER), *argv], env=env, capture_output=True, text=True, timeout=300)


class Quoting:
    """What ``driver.qtIdent`` does: quote a name that needs it."""

    @staticmethod
    def qtIdent(_conn, *names):
        def one(name):
            return name if name.isidentifier() and name == name.lower() else '"%s"' % name.replace('"', '""')
        return '.'.join(one(name) for name in names)


def manager(version=180003):
    def utility(operation):
        raise AssertionError('the dialog asked for the %r utility; it must not need one' % operation)
    return SimpleNamespace(use_ssh_tunnel=False, user='postgres', version=version, utility=utility,
                           local_bind_host=None, local_bind_port=None)


# ---------------------------------------------------------------- the routes


def test_backup_route_starts_the_native_dump_without_a_utility(monkeypatch, tmp_path):
    import flask
    from pgadmin.tools import backup as module
    started = {}

    class Process:
        def __init__(self, desc, cmd, args, manager_obj):
            started.update(cmd=cmd, args=args)
            self.id, self.desc = 'job1', SimpleNamespace(message='native backup')

        def set_env_variables(self, _server):
            pass

        def start(self):
            started['started'] = True

    server = SimpleNamespace(id=1, host='127.0.0.1', port=5432, username='postgres', maintenance_db='postgres', name='s', service=None)
    mgr = manager()
    mgr.connection = lambda: SimpleNamespace(connected=lambda: True)
    monkeypatch.setattr(module, 'BatchProcess', Process)
    monkeypatch.setattr(module, 'get_server', lambda _sid: server)
    monkeypatch.setattr(module, 'filename_with_file_manager_path', lambda path, _check: path)
    import pgadmin.utils.driver as drivers
    monkeypatch.setattr(drivers, 'get_driver', lambda _name: SimpleNamespace(connection_manager=lambda _sid: mgr, qtIdent=Quoting.qtIdent))
    route = module.create_backup_objects_job
    while hasattr(route, '__wrapped__'):
        route = route.__wrapped__
    body = {'file': str(tmp_path / 'a.dump'), 'format': 'custom', 'ratio': '6', 'blobs': True, 'database': 'appdb',
            'schemas': ['public'], 'tables': [], 'type': 'objects'}
    with flask.Flask('t').test_request_context(data=json.dumps(body)):
        response = route(1)
    assert json.loads(response.get_data())['data']['Success'] == 1
    assert started['cmd'] == 'python' and started['started'] is True
    assert started['args'][0] == str(LAUNCHER) and started['args'][1] == 'dump'
    assert 'appdb' in started['args'] and '--format=c' in started['args']


def test_restore_routes_start_the_native_restore_and_script_run(monkeypatch):
    from pgadmin.tools import restore as module
    server = SimpleNamespace(id=1, host='127.0.0.1', port=5432, username='postgres')
    mgr = manager()
    for fmt, command in (('custom', 'restore'), ('plain', 'sql')):
        data = {'format': fmt, 'database': 'appdb', 'no_of_jobs': 1}
        if fmt == 'plain':
            error, utility, args = module.use_sql_utility(data, mgr, server, '/x/a.sql')
        else:
            error, utility, args = module.use_restore_utility(data, mgr, server, Quoting, None, '/x/a.dump')
        assert error is None and utility == 'python'
        assert args[0] == str(LAUNCHER) and args[1] == command
    # The "is the utility there?" probes of both dialogs answer yes without a path.
    probe = module.check_utility_exists
    while hasattr(probe, '__wrapped__'):
        probe = probe.__wrapped__
    import flask
    with flask.Flask('t').test_request_context():
        monkeypatch.setattr(module, 'get_server', lambda _sid: server)
        import pgadmin.utils.driver as drivers
        monkeypatch.setattr(drivers, 'get_driver', lambda _name: SimpleNamespace(connection_manager=lambda _sid: mgr))
        assert json.loads(probe(1).get_data())['success'] == 1


def test_the_dialog_command_lines_are_accepted_or_refused_by_name(monkeypatch, tmp_path):
    from pgadmin.tools import backup as module
    import pgadmin.utils.driver as drivers
    monkeypatch.setattr(drivers, 'get_driver', lambda _name: SimpleNamespace(qtIdent=Quoting.qtIdent))
    server = SimpleNamespace(host='h', port=5432, maintenance_db='postgres')

    def line(**options):
        base = {'file': str(tmp_path / 'f'), 'format': 'custom', 'database': 'db'}
        return module._get_args_params_values({**base, **options}, None, 'objects', str(tmp_path / 'f'), server, manager())

    # Accepted: the options the dump implements.
    accepted = line(ratio='6', blobs=True, no_of_jobs='2', only_schema=True, dns_owner=True, dns_privilege=True, dns_comments=True,
                    include_drop_database=True, schemas=['My S'], tables=[['public', 'u']])
    args, rest = pg_native_cli._split(accepted + ['db'], pg_native_cli._DUMP_EXTRA)
    assert [item for item in rest if item.startswith('-')] == []
    assert args.jobs == 2 and args.compress == 6 and args.schema_only and args.no_owner and args.no_privileges and args.clean
    assert pg_native_cli.single_name(args.schema[0]) == 'My S' and pg_native_cli.table_name(args.table[0]) == 'public.u'
    # Refused, by name.
    for options, word in (({'format': 'tar'}, 'tar'), ({'format': 'directory'}, 'directory'), ({'pre_data': True}, '--section'),
                          ({'use_insert_commands': True}, '--inserts'), ({'include_create_database': True}, 'CREATE DATABASE'),
                          ({'encoding': 'UTF8'}, 'encoding'), ({'dqoute': True}, '--quote-all-identifiers')):
        out = subprocess.run([sys.executable, str(LAUNCHER), 'dump', *line(**options), 'db'], env={'PATH': '/nonexistent'},
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 1 and word in out.stderr, (options, out.stderr)


# ---------------------------------------------------------------- live round trip


@pytest.fixture()
def databases():
    conf = settings()
    names = ('g2src_' + uuid.uuid4().hex[:8], 'g2dst_' + uuid.uuid4().hex[:8])
    base = dict(host=conf['host'], port=conf['port'], user=conf['user'], password=conf['password'])
    with psycopg.connect(dbname='postgres', autocommit=True, **base) as admin:
        for name in names:
            admin.execute('CREATE DATABASE "%s"' % name)
    with psycopg.connect(dbname=names[0], autocommit=True, **base) as source:
        source.execute('CREATE SCHEMA "My S"')
        source.execute('CREATE TABLE "My S".t(id int PRIMARY KEY, v text)')
        source.execute("INSERT INTO \"My S\".t SELECT g, 'v' || g FROM generate_series(1, 50) g")
        source.execute('CREATE TABLE public.w(id serial PRIMARY KEY, n int, u int UNIQUE)')
        source.execute('CREATE INDEX w_n ON public.w(n)')
        source.execute('INSERT INTO public.w(n, u) VALUES (1, 1), (2, 2)')
    yield base, names
    with psycopg.connect(dbname='postgres', autocommit=True, **base) as admin:
        for name in names:
            admin.execute('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % name)


def connection_args(base):
    return ['--host', base['host'], '--port', str(base['port']), '--username', base['user'], '--no-password']


def count(base, database, relation):
    with psycopg.connect(dbname=database, **base) as connection:
        return connection.execute('SELECT count(*) FROM %s' % relation).fetchone()[0]


@live
def test_custom_archive_round_trip_with_no_vendor_program(databases, tmp_path):
    base, (source, target) = databases
    archive = tmp_path / 'a.dump'
    done = run('dump', '--file', str(archive), *connection_args(base), '--format=c', '--blobs', '--compress', '6',
               '--schema', '"My S"', source, password=base['password'])
    assert done.returncode == 0, done.stderr
    vendor = os.environ.get('CDEADMIN_POSTGRESQL_HOST_TOOL_TEST_BIN')
    if vendor and (Path(vendor) / 'pg_restore').is_file():
        listing = subprocess.run([str(Path(vendor) / 'pg_restore'), '-l', str(archive)], capture_output=True, text=True)
        assert listing.returncode == 0 and 'TABLE "My S" t' in listing.stdout.replace('TABLE My S', 'TABLE "My S"')
    done = run('restore', *connection_args(base), '--dbname', target, str(archive), password=base['password'])
    assert done.returncode == 0, done.stderr
    assert count(base, target, '"My S".t') == 50
    listed = run('restore', '--list', str(archive))
    assert listed.returncode == 0 and 'Entries:' in listed.stdout


@live
def test_a_table_dump_holds_that_table_and_what_belongs_to_it_only(databases, tmp_path):
    base, (source, target) = databases
    archive = tmp_path / 'w.dump'
    assert run('dump', '--file', str(archive), *connection_args(base), '--format=c', '--table', 'public.w', source,
               password=base['password']).returncode == 0
    listing = run('restore', '--list', str(archive)).stdout
    assert 'SCHEMA' not in listing and 'My S' not in listing          # no schemas, no other tables, as pg_dump -t
    assert 'SEQUENCE public w_id_seq' in listing and 'INDEX public w_n ' in listing
    assert run('restore', *connection_args(base), '--dbname', target, str(archive), password=base['password']).returncode == 0
    assert count(base, target, 'public.w') == 2
    with psycopg.connect(dbname=target, **base) as connection:
        assert connection.execute('INSERT INTO public.w(n, u) VALUES (3, 3) RETURNING id').fetchone()[0] == 3


@live
def test_plain_script_dump_and_run(databases, tmp_path):
    base, (source, target) = databases
    script = tmp_path / 's.sql'
    assert run('dump', '--file', str(script), *connection_args(base), '--format=p', '--table', 'public.w', source,
               password=base['password']).returncode == 0
    done = run('sql', '--dbname', target, '-c', '\\restrict abc', '--file', str(script), *connection_args(base)[:-1],
               password=base['password'])
    assert done.returncode == 0, done.stderr
    assert count(base, target, 'public.w') == 2


@live
def test_an_existing_target_file_is_replaced_as_the_dialog_confirmed(databases, tmp_path):
    base, (source, _target) = databases
    archive = tmp_path / 'again.dump'
    archive.write_bytes(b'old')
    assert run('dump', '--file', str(archive), *connection_args(base), '--format=c', source, password=base['password']).returncode == 0
    assert archive.read_bytes()[:5] == b'PGDMP'
