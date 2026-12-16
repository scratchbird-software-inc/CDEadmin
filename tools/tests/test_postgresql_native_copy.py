"""G-4: the Import/Export dialog's COPY runs natively (no psql). Live part needs
CDEADMIN_ROUNDTRIP_POSTGRESQL (see tools/development/live_engines.sh)."""
import json
import os
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql import pg_native_cli  # noqa: E402
from pgadmin.cdeadmin.providers.postgresql.native_tools import cli_arguments  # noqa: E402

RAW = os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL')
SETTINGS = json.loads(RAW) if RAW else None
live_only = pytest.mark.skipif(SETTINGS is None, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set')


def test_launcher_accepts_copy():
    cmd, args = cli_arguments('copy')
    assert args[-1] == 'copy' and Path(args[0]).name == 'pg_native_launcher.py'


def test_the_statement_must_match_the_direction(tmp_path):
    base = ['--dbname', 'x', '--file', str(tmp_path / 'f')]
    with pytest.raises(pg_native_cli.Refused):
        pg_native_cli.run_copy(base + ['--copy-direction', 'from', '--copy-statement', 'COPY t TO STDOUT'])
    with pytest.raises(pg_native_cli.Refused):
        pg_native_cli.run_copy(base + ['--copy-direction', 'to', '--copy-statement', 'SELECT 1'])
    with pytest.raises(pg_native_cli.Refused):
        pg_native_cli.run_copy(['--dbname', 'x'])


@live_only
def test_export_then_import_round_trip(tmp_path, monkeypatch):
    psycopg = pytest.importorskip('psycopg')
    name = 'nc_' + uuid.uuid4().hex[:8]
    params = dict(host=SETTINGS['host'], port=SETTINGS['port'], user=SETTINGS['user'],
                  password=SETTINGS.get('password'), dbname=SETTINGS.get('database', 'postgres'))
    monkeypatch.setenv('PGPASSWORD', SETTINGS.get('password') or '')
    common = ['--host', str(SETTINGS['host']), '--port', str(SETTINGS['port']),
              '--username', SETTINGS['user'], '--dbname', params['dbname']]
    with psycopg.connect(**params, autocommit=True) as c:
        c.execute(f'CREATE TABLE public.{name} (id int, note text)')
        c.execute(f"INSERT INTO public.{name} VALUES (1,'a,b'),(2,NULL),(3,'café \"q\"')")
        try:
            out = tmp_path / 'out.csv'
            rc = pg_native_cli.run_copy(common + [
                '--file', str(out), '--copy-direction', 'to',
                '--copy-statement', f"COPY public.{name} (id, note) TO STDOUT WITH(FORMAT csv, HEADER)"])
            assert rc == 0
            assert out.read_text(encoding='utf8').splitlines()[0] == 'id,note'
            c.execute(f'TRUNCATE public.{name}')
            rc = pg_native_cli.run_copy(common + [
                '--file', str(out), '--copy-direction', 'from',
                '--copy-statement', f"COPY public.{name} (id, note) FROM STDIN WITH(FORMAT csv, HEADER)"])
            assert rc == 0
            rows = c.execute(f'SELECT id, note FROM public.{name} ORDER BY id').fetchall()
            assert rows == [(1, 'a,b'), (2, None), (3, 'café "q"')]
            # a server rejection is reported, not hidden
            bad = tmp_path / 'bad.csv'
            bad.write_text('x,y\n', encoding='utf8')
            with pytest.raises(Exception):
                pg_native_cli.run_copy(common + [
                    '--file', str(bad), '--copy-direction', 'from',
                    '--copy-statement', f"COPY public.{name} (id, note) FROM STDIN WITH(FORMAT csv)"])
        finally:
            c.execute(f'DROP TABLE IF EXISTS public.{name}')
