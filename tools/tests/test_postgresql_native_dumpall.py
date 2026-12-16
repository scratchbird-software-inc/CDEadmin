"""G-4: the Backup dialog's server and global-object backups run natively (no pg_dumpall).

Structural tests always run. The live round trip needs CDEADMIN_ROUNDTRIP_POSTGRESQL (a superuser; see
tools/development/live_engines.sh): it creates a role, a tablespace-free database with settings, privileges and
data, dumps the cluster natively, drops them and replays the script with ``\\connect`` support.
"""
import json
import os
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql import pg_native_cli, pg_native_dumpall as da, pg_script  # noqa: E402
from pgadmin.cdeadmin.providers.postgresql.native_tools import cli_arguments  # noqa: E402

RAW = os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL')
SETTINGS = json.loads(RAW) if RAW else None
live_only = pytest.mark.skipif(SETTINGS is None, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set')


def test_launcher_accepts_dumpall():
    assert cli_arguments('dumpall')[1][-1] == 'dumpall'


def test_setting_statements_quote_lists_and_values():
    assert da.setting_statement('ALTER ROLE r', 'work_mem=64MB') == "ALTER ROLE r SET work_mem TO '64MB';\n"
    assert da.setting_statement('ALTER ROLE r', 'search_path="my schema", public') == \
        "ALTER ROLE r SET search_path TO 'my schema', 'public';\n"
    assert da.setting_statement('ALTER DATABASE d', "application_name=it's") == "ALTER DATABASE d SET application_name TO 'it''s';\n"


@pytest.mark.parametrize('flags, message', [
    (['--section=data'], 'sections'),
    (['--encoding', 'UTF8'], '--encoding'),
    (['--inserts'], '--inserts'),
    (['--roles-only', '--tablespaces-only'], 'exclude'),
    (['--data-only', '--schema-only'], 'exclude'),
    (['--if-exists'], 'IF EXISTS'),
])
def test_unsupported_or_contradictory_options_are_refused_by_name(tmp_path, flags, message):
    with pytest.raises(pg_native_cli.Refused, match='(?i)' + message):
        pg_native_cli.run_dumpall(['--file', str(tmp_path / 'x.sql'), '--database', 'postgres', *flags])


def test_connect_lines_parse_and_run_only_when_allowed():
    text = '\\connect "we""ird"\nSELECT 1;\n\\c other\nSELECT 2;\n'
    assert [i for i in pg_script.iter_script(text, allow_connect=True)] == [
        ('connect', 'we"ird'), ('sql', 'SELECT 1;'), ('connect', 'other'), ('sql', 'SELECT 2;')]
    with pytest.raises(pg_script.ScriptError, match='connect'):
        list(pg_script.iter_script(text))
    with pytest.raises(pg_script.ScriptError):
        list(pg_script.iter_script('\\connect a b\n', allow_connect=True))


@live_only
def test_cluster_dump_and_replay_round_trip(tmp_path, monkeypatch):
    psycopg = pytest.importorskip('psycopg')
    tag = uuid.uuid4().hex[:8]
    role, grantee, database = f'dall_r_{tag}', f'dall_g_{tag}', f'dall_db_{tag}'
    params = dict(host=SETTINGS['host'], port=SETTINGS['port'], user=SETTINGS['user'],
                  password=SETTINGS.get('password'), dbname=SETTINGS.get('database', 'postgres'))
    monkeypatch.setenv('PGPASSWORD', SETTINGS.get('password') or '')
    common = ['--host', str(SETTINGS['host']), '--port', str(SETTINGS['port']), '--username', SETTINGS['user'],
              '--database', params['dbname']]

    def connect(dbname=None):
        return psycopg.connect(**{**params, 'dbname': dbname or params['dbname']}, autocommit=True)

    def cleanup():
        with connect() as c:
            c.execute(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')
            c.execute(f'DROP ROLE IF EXISTS "{role}"')
            c.execute(f'DROP ROLE IF EXISTS "{grantee}"')

    cleanup()
    try:
        with connect() as c:
            c.execute(f'CREATE ROLE "{grantee}" NOLOGIN')
            c.execute(f"CREATE ROLE \"{role}\" LOGIN CREATEDB CONNECTION LIMIT 7 PASSWORD 'pw-{tag}'")
            c.execute(f'GRANT "{grantee}" TO "{role}"')
            c.execute(f"COMMENT ON ROLE \"{role}\" IS 'it''s a role'")
            c.execute(f'ALTER ROLE "{role}" SET search_path TO \'my schema\', public')
            c.execute(f'CREATE DATABASE "{database}" OWNER "{role}"')
            c.execute(f'ALTER DATABASE "{database}" SET work_mem TO \'12MB\'')
            c.execute(f'REVOKE ALL ON DATABASE "{database}" FROM PUBLIC')
            c.execute(f'GRANT CONNECT ON DATABASE "{database}" TO "{grantee}"')
            c.execute(f"COMMENT ON DATABASE \"{database}\" IS 'dall db'")
        with connect(database) as c:
            c.execute('CREATE TABLE public.t (id int primary key, note text)')
            c.execute("INSERT INTO public.t VALUES (1,'one'),(2,NULL)")
        script = tmp_path / 'cluster.sql'
        assert pg_native_cli.run_dumpall(['--file', str(script), *common]) == 0
        text = script.read_text(encoding='utf8')
        assert f'CREATE ROLE "{role}";' in text and f'CREATE DATABASE "{database}"' in text
        assert f'\\connect "{database}"' in text
        assert f'GRANT "{grantee}" TO "{role}" WITH ADMIN FALSE' in text
        assert 'it\'\'s a role' in text and 'CONNECTION LIMIT 7' in text
        # globals only: no database section
        only = tmp_path / 'globals.sql'
        assert pg_native_cli.run_dumpall(['--file', str(only), '--globals-only', *common]) == 0
        assert '\\connect' not in only.read_text(encoding='utf8') and f'CREATE ROLE "{role}";' in only.read_text(encoding='utf8')
        # no role passwords
        bare = tmp_path / 'bare.sql'
        assert pg_native_cli.run_dumpall(['--file', str(bare), '--roles-only', '--no-role-passwords', *common]) == 0
        assert f'pw-{tag}' not in bare.read_text(encoding='utf8') and 'SCRAM-SHA-256' not in bare.read_text(encoding='utf8')
        assert 'CREATE TABLESPACE' not in bare.read_text(encoding='utf8')
        # drop what was dumped, then replay only this test's objects out of the script
        cleanup()
        # replay the roles section and the database blocks of this test (the script also holds the whole
        # cluster, whose existing roles and databases would be created again)
        sections = text.split('--\n-- Database ')
        roles_part = sections[0]
        role_lines = [line for line in roles_part.splitlines()
                      if (role in line or grantee in line) and not line.startswith('--')]
        block = next(part for part in sections[1:] if part.startswith(f'"{database}"'))
        replay = '\n'.join(role_lines) + '\n--\n-- Database ' + block.split('\n--\n-- Database ')[0]
        with connect() as c:
            report = pg_script.run_script(c, replay, connect=lambda name: connect(name))
        assert report['errors'] == [] and report['connections'] == 1
        with connect(database) as c:
            assert c.execute('SELECT id, note FROM public.t ORDER BY id').fetchall() == [(1, 'one'), (2, None)]
        with connect() as c:
            row = c.execute('SELECT rolcreatedb, rolconnlimit, rolcanlogin FROM pg_roles WHERE rolname = %s', (role,)).fetchone()
            assert row == (True, 7, True)
            assert c.execute('SELECT pg_has_role(%s, %s, %s)', (role, grantee, 'MEMBER')).fetchone()[0] is True
            assert c.execute("SELECT setconfig FROM pg_db_role_setting s JOIN pg_database d ON d.oid=s.setdatabase "
                             "WHERE d.datname=%s AND s.setrole=0", (database,)).fetchone()[0] == ['work_mem=12MB']
            assert c.execute('SELECT has_database_privilege(%s, %s, %s)', (grantee, database, 'CONNECT')).fetchone()[0] is True
            assert c.execute('SELECT shobj_description(oid, %s) FROM pg_database WHERE datname=%s', ('pg_database', database)).fetchone()[0] == 'dall db'
    finally:
        cleanup()
