"""UT-02 verification suite: Firebird managed runtime without gstat/gbak (docs/UT-02_FIREBIRD_RUNTIME_NATIVE.md)."""
from contextlib import closing
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import uuid

import pytest

from pgadmin.cdeadmin.providers.firebird import ods
from pgadmin.cdeadmin.providers.firebird import runtime_lifecycle as rl
from pgadmin.cdeadmin.providers.firebird.host_runtime_grant import current_boot_id

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / '.devstate/firebird-runtime/5.0.4'
IMAGES = {'3': 'firebirdsql/firebird:3', '4': 'firebirdsql/firebird:4', '5': 'firebirdsql/firebird:5.0.4'}
EXPECTED_ODS = {'3': (12, 0), '4': (13, 0), '5': (13, 1)}
SQL = """
create table people(id integer not null primary key, name varchar(40), born date, note blob sub_type text);
insert into people values(1,'Ada','1815-12-10','first');
insert into people values(2,'Grace','1906-12-09',null);
insert into people values(3,'Linus','1969-12-28','x');
create view named as select id, name from people where name is not null;
set term ^ ;
create procedure count_people returns (n integer) as begin select count(*) from people into :n; suspend; end^
set term ; ^
commit;
"""


def docker_ok(image):
    if not shutil.which('docker'):
        return False
    return subprocess.run(['docker', 'image', 'inspect', image], capture_output=True).returncode == 0


def run(*cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, check=kw.pop('check', True), **kw)


@pytest.fixture(scope='session')
def old_fixtures(tmp_path_factory):
    """Database file and gbak backup made by the real Firebird 3, 4 and 5.0.4 servers."""
    base = tmp_path_factory.mktemp('fbfix')
    made = {}
    for key, image in IMAGES.items():
        if not docker_ok(image):
            continue
        name = f'ut02-{key}-{uuid.uuid4().hex[:6]}'
        run('docker', 'run', '-d', '--name', name, '-e', 'FIREBIRD_ROOT_PASSWORD=masterkey',
            '-e', 'FIREBIRD_DATABASE=t.fdb', '-e', 'FIREBIRD_USER=u', '-e', 'FIREBIRD_PASSWORD=p', image)
        try:
            for _ in range(60):
                if run('docker', 'exec', name, 'ls', '/var/lib/firebird/data/t.fdb', check=False).returncode == 0:
                    break
                time.sleep(1)
            (base / f'{key}.sql').write_text(SQL)
            run('docker', 'cp', str(base / f'{key}.sql'), f'{name}:/tmp/f.sql')
            run('docker', 'exec', name, 'bash', '-c',
                'sleep 2; /opt/firebird/bin/isql -user SYSDBA -password masterkey -i /tmp/f.sql /var/lib/firebird/data/t.fdb')
            run('docker', 'exec', name, 'bash', '-c',
                '/opt/firebird/bin/gbak -b -user SYSDBA -password masterkey /var/lib/firebird/data/t.fdb /var/lib/firebird/data/t.fbk')
            gstat = run('docker', 'exec', name, '/opt/firebird/bin/gstat', '-h', '/var/lib/firebird/data/t.fdb').stdout
            run('docker', 'exec', name, 'bash', '-c', 'cp /var/lib/firebird/data/t.fdb /tmp/c.fdb')
            run('docker', 'cp', f'{name}:/tmp/c.fdb', str(base / f'{key}.fdb'))
            run('docker', 'cp', f'{name}:/var/lib/firebird/data/t.fbk', str(base / f'{key}.fbk'))
            made[key] = {'fdb': base / f'{key}.fdb', 'fbk': base / f'{key}.fbk',
                         'gstat_ods': tuple(int(x) for x in re.search(r'ODS version\s+(\d+)\.(\d+)', gstat).groups())}
        finally:
            run('docker', 'rm', '-f', name, check=False)
    return made


# G1
@pytest.mark.parametrize('key', ['3', '4', '5'])
def test_header_matches_gstat(old_fixtures, key):
    if key not in old_fixtures:
        pytest.skip(f'Docker image {IMAGES[key]} not available: not run')
    fixture = old_fixtures[key]
    header = ods.read_ods(fixture['fdb'])
    assert (header['major'], header['minor']) == fixture['gstat_ods'] == EXPECTED_ODS[key]
    assert header['page_size'] == 8192


# G2
def test_header_refusals(tmp_path):
    good = bytearray(128)
    good[0] = 1
    struct.pack_into('<HH', good, 16, 8192, 0x800D)
    struct.pack_into('<H', good, 64, 1)
    ok = tmp_path / 'ok.fdb'
    ok.write_bytes(bytes(good))
    assert ods.read_ods(ok) == {'major': 13, 'minor': 1, 'page_size': 8192}

    def refused(name, data, match):
        f = tmp_path / name
        f.write_bytes(data)
        with pytest.raises(ods.OdsError, match=match):
            ods.read_ods(f)
    refused('empty.fdb', b'', 'too short')
    refused('short.fdb', bytes(good[:100]), 'too short')
    refused('text.fdb', b'hello world, not a database' * 20, 'header page')
    noflag = bytearray(good)
    struct.pack_into('<H', noflag, 18, 0x000D)
    refused('noflag.fdb', bytes(noflag), 'not a Firebird')
    big = bytearray(good)
    big[18:20] = bytes([0x80, 0x0D])
    refused('big.fdb', bytes(big), 'byte order')
    for bad in (0, 100, 1000, 3000, 65535):
        pg = bytearray(good)
        struct.pack_into('<H', pg, 16, bad)
        refused(f'ps{bad}.fdb', bytes(pg), 'page size')
    with pytest.raises(ods.OdsError, match='does not exist'):
        ods.read_ods(tmp_path / 'missing.fdb')
    with pytest.raises(ods.OdsError, match='regular file'):
        ods.read_ods(tmp_path)
    link = tmp_path / 'link.fdb'
    link.symlink_to(ok)
    with pytest.raises(ods.OdsError, match='symbolic link'):
        ods.read_ods(link)


def scope(tmp_path, staging=None):
    lock = tmp_path / 'lock'
    lock.mkdir(exist_ok=True)
    return {'boot_id': current_boot_id(), 'firebird_runtime_root': str(RUNTIME),
            'firebird_lock_directory': str(lock), 'staging_directory': str(staging or tmp_path)}


def forbid_vendor_executables(monkeypatch):
    real_run, real_popen = subprocess.run, subprocess.Popen

    def guard(cmd):
        exe = os.path.basename(str(cmd[0]))
        if exe not in {os.path.basename(sys.executable), 'python3', 'python'}:
            raise AssertionError(f'vendor executable started: {cmd[0]}')

    def run_(cmd, *a, **k):
        guard(cmd)
        return real_run(cmd, *a, **k)

    def popen_(cmd, *a, **k):
        guard(cmd)
        return real_popen(cmd, *a, **k)
    monkeypatch.setattr(subprocess, 'run', run_)
    monkeypatch.setattr(subprocess, 'Popen', popen_)


# G3
@pytest.mark.parametrize('major,minor,compat,route', [
    (12, 0, 'requires_gbak_backup_restore', 'gbak_backup_restore'),
    (13, 0, 'compatible_minor_upgrade_or_gbak', 'ods13_minor_upgrade'),
    (13, 1, 'current_native_5_0', None),
    (14, 0, 'unsupported_newer_ods', None),
])
def test_inspect_without_gstat(tmp_path, monkeypatch, major, minor, compat, route):
    head = bytearray(128)
    head[0] = 1
    struct.pack_into('<HH', head, 16, 8192, 0x8000 | major)
    struct.pack_into('<H', head, 64, minor)
    db = tmp_path / 'x.fdb'
    db.write_bytes(bytes(head))
    runtime = tmp_path / 'rt'
    (runtime / 'bin').mkdir(parents=True)  # a runtime with no gstat in it
    forbid_vendor_executables(monkeypatch)
    sc = {'firebird_runtime_root': str(runtime), 'firebird_lock_directory': str(tmp_path / 'lock')}
    out = rl.inspect_database_ods(sc, str(db))
    assert out['ods_text'] == f'{major}.{minor}'
    assert out['compatibility'] == compat and out['recommended_migration_route'] == route
    assert set(out) == {'database', 'ods_major', 'ods_minor', 'ods_text', 'compatibility',
                        'recommended_migration_route', 'sha256'}


needs_runtime = pytest.mark.skipif(not (RUNTIME / 'lib/libfbclient.so.5.0.4').is_file(),
                                   reason='Firebird 5.0.4 runtime not present: not run')


def migrate(tmp_path, monkeypatch, source, route='gbak_backup_restore', name='out.fdb'):
    sc = scope(tmp_path)
    target = tmp_path / name
    review = rl.prepare_runtime_review(sc, {
        'operation': 'migrate_database', 'migration_route': route, 'source_path': str(source),
        'target_database_path': str(target), 'confirmation': name})
    forbid_vendor_executables(monkeypatch)
    try:
        return rl.apply_runtime_operation({'payload': review}), target
    finally:
        monkeypatch.undo()


def row_facts(path):
    import firebird.driver as fb
    fb.driver_config.fb_client_library.value = str(RUNTIME / 'lib/libfbclient.so.5.0.4')
    cfg = fb.driver_config.register_database('ut02_check_' + uuid.uuid4().hex[:6])
    cfg.database.value = str(path)
    cfg.config.value = 'ServerMode = SuperClassic\nProviders = Engine13'
    with closing(fb.connect(cfg.name, user='SYSDBA', charset='UTF8')) as con:
        cur = con.cursor()
        cur.execute('select id, name, cast(born as varchar(10)) from people order by id')
        rows = cur.fetchall()
        cur.execute('select count(*) from named')
        view = cur.fetchone()[0]
        cur.execute('select n from count_people')
        proc = cur.fetchone()[0]
    return rows, view, proc


# G4
@needs_runtime
@pytest.mark.parametrize('key', ['3', '4'])
def test_migrate_old_backup(old_fixtures, tmp_path, monkeypatch, key):
    if key not in old_fixtures:
        pytest.skip(f'Docker image {IMAGES[key]} not available: not run')
    staged = tmp_path / 'in.fbk'
    shutil.copy2(old_fixtures[key]['fbk'], staged)
    result, target = migrate(tmp_path, monkeypatch, staged)
    assert result['state'] == 'migrated', result
    assert result['verified_ods'] == [13, 1] and result['verified_engine_version'] == '5.0.4'
    assert result['verified_row_counts'] == {'PEOPLE': 3}
    assert result['verified_views'] == ['NAMED'] and result['verified_procedures'] == ['COUNT_PEOPLE']
    assert ods.read_ods(target)['minor'] == 1
    rows, view, proc = row_facts(target)
    assert [r[:2] for r in rows] == [(1, 'Ada'), (2, 'Grace'), (3, 'Linus')]
    assert rows[0][2] == '1815-12-10' and view == 3 and proc == 3
    assert result['source_preserved_unchanged'] is True


# G5
@needs_runtime
def test_migrate_bad_backup(tmp_path, monkeypatch):
    bad = tmp_path / 'bad.fbk'
    bad.write_bytes(b'this is not a firebird backup' * 100)
    result, target = migrate(tmp_path, monkeypatch, bad)
    assert result['state'] == 'failed' and result['native_dispatched'] is True
    assert result['partial_target_exists'] is False and not target.exists()
    assert result['reason']


# G6
def test_migrate_refusals(tmp_path):
    sc = scope(tmp_path)
    src = tmp_path / 'in.fbk'
    src.write_bytes(b'x')
    existing = tmp_path / 'there.fdb'
    existing.write_bytes(b'y')
    with pytest.raises(ValueError, match='non-existing'):
        rl.prepare_runtime_review(sc, {'operation': 'migrate_database', 'migration_route': 'gbak_backup_restore',
                                       'source_path': str(src), 'target_database_path': str(existing),
                                       'confirmation': 'there.fdb'})
    review = rl.prepare_runtime_review(sc, {'operation': 'migrate_database', 'migration_route': 'gbak_backup_restore',
                                            'source_path': str(src), 'target_database_path': str(tmp_path / 'o.fdb'),
                                            'confirmation': 'o.fdb'})
    src.write_bytes(b'changed')
    out = rl.apply_runtime_operation({'payload': review})
    assert out['state'] == 'rejected' and 'changed since review' in out['reason']
    (tmp_path / 'o.fdb').write_bytes(b'z')
    src.write_bytes(b'x')
    review['expected_source_sha256'] = rl.file_sha256(src)
    out = rl.apply_runtime_operation({'payload': review})
    assert out['state'] == 'rejected' and 'already exists' in out['reason']


# G7
@needs_runtime
def test_minor_upgrade(old_fixtures, tmp_path, monkeypatch):
    if '4' not in old_fixtures:
        pytest.skip('Docker image firebirdsql/firebird:4 not available: not run')
    staged = tmp_path / 'in.fdb'
    shutil.copy2(old_fixtures['4']['fdb'], staged)
    result, target = migrate(tmp_path, monkeypatch, staged, route='ods13_minor_upgrade')
    assert result['state'] == 'migrated', result
    assert result['verified_ods'] == [13, 1]
    assert ods.read_ods(target)['minor'] == 1 and ods.read_ods(staged)['minor'] == 0


# G8
def test_no_client_binaries_named():
    source = (ROOT / 'web/pgadmin/cdeadmin/providers/firebird/runtime_lifecycle.py').read_text()
    for name in ('gbak', 'gstat'):
        assert f"bin/{name}" not in source
    lines = [ln for ln in source.splitlines() if re.search(r"\bgstat\b", ln) and 'REQUIRED_BINARIES' not in ln]
    assert not lines, lines
