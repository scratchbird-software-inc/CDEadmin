"""UT-05: PostgreSQL native base backup and backup verification, verified live.

The vendor ``pg_basebackup`` / ``pg_verifybackup`` / ``pg_combinebackup`` are ORACLES only (run inside
the disposable server container); the code under test never starts a process.

Needs a disposable PostgreSQL 18 server whose work directory is mounted at the same path as on the host:
    docker run -d --name ut05-pg -e POSTGRES_PASSWORD=ut05pw -p 127.0.0.1:56020:5432 \
        -v $WORK:$WORK postgres:18.3 -c wal_level=replica -c max_wal_senders=10 -c summarize_wal=on
    docker exec ut05-pg bash -c "echo 'host replication all all scram-sha-256' >> /var/lib/postgresql/18/docker/pg_hba.conf"
(WORK is $UT05_WORK, default: the container's own same-path mount (see _shared_work_directory); tools/development/verify_all.sh starts this server.)  The tests create their own role, tablespace and tables.
"""
import os
import shutil
import subprocess
import threading
import time

import pytest

psycopg = pytest.importorskip('psycopg')

from pgadmin.cdeadmin.providers.postgresql import pg_native_basebackup as nb
from pgadmin.cdeadmin.providers.postgresql import pg_native_verifybackup as nv
from pgadmin.cdeadmin.providers.postgresql import pg_replication as pr
from pgadmin.cdeadmin.providers.postgresql import pg_tar_stream as pts
from pgadmin.cdeadmin.providers.postgresql import pg_wal_reader as pw
from pgadmin.cdeadmin.providers.postgresql.pg_crc32c import crc32c

CONTAINER = 'ut05-pg'
PORT = 56020


def _shared_work_directory():
    """The directory the ut05-pg container shares with the host, at the same path.

    The container is started by tools/development/verify_all.sh with UT05_WORK=$root/temp-workarea/ut05
    (inside the repository checkout), whereas an older default here was <workspace>/temp-workarea/ut05. With
    that mismatch the vendor oracles ran inside the container saw an unrelated directory ("backup_manifest: No
    such file", "PG_VERSION: No such file") and five tests failed although the code under test was right
    (investigated 2026-12-17: all 18 pass once both sides use the same path). So: honour UT05_WORK when set,
    otherwise use the container's own same-path bind mount, otherwise the old default.
    """
    if os.environ.get('UT05_WORK'):
        return os.environ['UT05_WORK']
    try:
        out = subprocess.run(
            ['docker', 'inspect', CONTAINER, '--format', '{{range .Mounts}}{{if eq .Source .Destination}}{{.Source}}{{"\\n"}}{{end}}{{end}}'],
            capture_output=True, text=True, timeout=20)
        mounts = [line for line in out.stdout.split() if line.endswith('/ut05')]
    except (OSError, subprocess.SubprocessError):
        mounts = []
    return mounts[0] if mounts else '/home/dcalford/SandBox/temp-workarea/ut05'


WORK = _shared_work_directory()
PARAMS = dict(host='127.0.0.1', port=PORT, user='ut05_repl', password='replpw')


def sh(*args, user=None, check=True):
    command = ['docker', 'exec'] + (['-u', user] if user else []) + [CONTAINER, *args]
    result = subprocess.run(command, capture_output=True, text=True)
    if check and result.returncode:
        raise AssertionError(' '.join(args) + '\n' + result.stdout + result.stderr)
    return result


def psql(sql, database='postgres'):
    return sh('psql', '-U', 'postgres', '-d', database, '-v', 'ON_ERROR_STOP=1', '-tAc', sql).stdout.strip()


def vendor(*args, check=True):
    # The daemon maps the host user to container root, so oracles run as root and their files belong to the host user.
    return sh(*args, check=check)


@pytest.fixture(scope='module', autouse=True)
def server():
    if subprocess.run(['docker', 'inspect', CONTAINER], capture_output=True).returncode:
        pytest.skip('disposable PostgreSQL container %s is not running' % CONTAINER)
    sh('bash', '-c', 'mkdir -p /tmp/ts1 && chown postgres /tmp/ts1')
    if psql("select count(*) from pg_roles where rolname='ut05_repl'") == '0':
        psql("create role ut05_repl replication login password 'replpw'")
    if psql("select count(*) from pg_tablespace where spcname='ut05_ts'") == '0':
        psql("create tablespace ut05_ts location '/tmp/ts1'")
    psql('drop table if exists t1, t2')
    psql("create table t1(a int, b text)")
    psql("insert into t1 select g, repeat('x', 100) from generate_series(1, 50000) g")
    psql("create table t2(a int) tablespace ut05_ts")
    psql("insert into t2 select generate_series(1, 20000)")
    psql('checkpoint')
    shutil.rmtree(WORK + '/t', ignore_errors=True)
    os.makedirs(WORK + '/t')
    yield
    shutil.rmtree(WORK + '/t', ignore_errors=True)


def target(name):
    path = WORK + '/t/' + name
    shutil.rmtree(path, ignore_errors=True)
    shutil.rmtree(path + '_ts', ignore_errors=True)
    return path


def backup(name, **options):
    path = target(name)
    receipt = nb.base_backup(PARAMS, path, options, tablespaces=[('/tmp/ts1', path + '_ts')])
    return path, receipt


def start_from(path, label):
    """Start a server on a copy of a backup and return a `query(sql)` function.

    The copy lives inside a throwaway container because the host user is container root (the server refuses
    to run as root); the tablespace link is re-pointed at the copied tablespace directory.
    """
    name = 'ut05-restore-' + label
    subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
    script = (
        'set -e; cp -a "$SRC" /tmp/r; mkdir -p /tmp/r_ts; '
        'for l in /tmp/r/pg_tblspc/*; do [ -L "$l" ] || continue; d=$(readlink "$l"); cp -a "$d/." /tmp/r_ts/; ln -sfn /tmp/r_ts "$l"; done; '
        'chown -R postgres:postgres /tmp/r /tmp/r_ts; chmod 700 /tmp/r /tmp/r_ts; '
        'exec gosu postgres postgres -D /tmp/r -p 5499 -c unix_socket_directories=/tmp -c listen_addresses=')
    subprocess.run(['docker', 'run', '-d', '--name', name, '-e', 'SRC=' + path, '-v', WORK + ':' + WORK, 'postgres:18.3',
                    'bash', '-c', script], capture_output=True, check=True)
    for _ in range(90):
        if subprocess.run(['docker', 'exec', name, 'pg_isready', '-h', '/tmp', '-p', '5499'], capture_output=True).returncode == 0:
            break
        time.sleep(1)
    else:
        log = subprocess.run(['docker', 'logs', name], capture_output=True, text=True)
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
        raise AssertionError('server did not start from the backup:\n' + log.stdout[-1500:] + log.stderr[-1500:])

    def query(sql):
        return subprocess.run(['docker', 'exec', name, 'psql', '-h', '/tmp', '-p', '5499', '-U', 'postgres', '-tAc', sql],
                              capture_output=True, text=True).stdout.strip()
    query.stop = lambda: subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
    return query


def assert_serves_data(path, label):
    query = start_from(path, label)
    try:
        assert query('select count(*), sum(a) from t1') == '50000|1250025000'
        assert query('select count(*), sum(a) from t2') == '20000|200010000'
    finally:
        query.stop()


# ---------------------------------------------------------------------------------------------------- G1, G2

def test_native_plain_backup_passes_vendor_verifybackup_and_starts():
    path, receipt = backup('plain_stream', sync=True)
    assert receipt['native'] and receipt['format'] == 'plain' and receipt['wal_method'] == 'stream'
    assert receipt['wal_stream']['segments'] and receipt['timeline'] == 1
    assert 'tablespace_map' not in os.listdir(path)
    assert os.path.islink(path + '/pg_tblspc/' + [t['oid'] for t in receipt['tablespaces'] if t['location']][0])
    assert 'backup successfully verified' in vendor('pg_verifybackup', path).stdout + vendor('pg_verifybackup', path).stderr
    assert nv.verify_backup(path)['ok']
    assert_serves_data(path, 'plain')


def test_vendor_backups_pass_the_native_verifier_plain_and_tar():
    for fmt, name in (('p', 'vendor_plain'), ('t', 'vendor_tar')):
        path = target(name)
        extra = ['-T', '/tmp/ts1=' + path + '_ts'] if fmt == 'p' else []
        sh('env', 'PGPASSWORD=ut05pw', 'pg_basebackup', '-h', '127.0.0.1', '-U', 'ut05_repl', '-D', path, '-F' + fmt,
           '-X', 'stream', '-c', 'fast', *extra)
        report = nv.verify_backup(path, format='plain' if fmt == 'p' else 'tar')
        assert report['ok'], report['problems']
        assert report['files_checked'] > 0 and (fmt == 't' or report['wal'])


def test_manifest_checksum_algorithms_all_verify():
    for algorithm in ('CRC32C', 'SHA224', 'SHA384', 'SHA512', 'NONE'):
        path, _ = backup('alg_' + algorithm, manifest_checksums=algorithm, sync=False)
        report = nv.verify_backup(path)
        assert report['ok'], (algorithm, report['problems'])
        if algorithm in ('SHA512', 'CRC32C'):
            assert vendor('pg_verifybackup', path, check=False).returncode == 0


# ---------------------------------------------------------------------------------------------------- G3 formats

def test_tar_formats_and_compression_verify_with_both_verifiers():
    cases = [('tar_none', {'format': 'tar'}), ('tar_cgzip', {'format': 'tar', 'compression': 'client-gzip:5'}),
             ('tar_szstd', {'format': 'tar', 'compression': 'server-zstd', 'wal_method': 'fetch'}),
             ('tar_slz4', {'format': 'tar', 'compression': 'server-lz4', 'wal_method': 'fetch'}),
             ('tar_clz4', {'format': 'tar', 'compression': 'client-lz4'}), ('tar_czstd', {'format': 'tar', 'compression': 'client-zstd:3'})]
    for name, options in cases:
        path, receipt = backup(name, sync=False, **options)
        report = nv.verify_backup(path, format='tar')
        assert report['ok'], (name, report['problems'])
        assert receipt['archives'] and any(a['name'].startswith('base') for a in receipt['archives'])
        vendor_result = vendor('pg_verifybackup', '-F', 't', '-n', path, check=False)
        assert vendor_result.returncode == 0, (name, vendor_result.stdout, vendor_result.stderr)


def test_plain_with_server_side_compression_and_fetch_wal():
    for name, options in (('plain_szstd', {'compression': 'server-zstd'}), ('plain_sgzip', {'compression': 'server-gzip:4'}),
                          ('plain_fetch', {'wal_method': 'fetch'}), ('plain_nowal', {'wal_method': 'none'})):
        path, _ = backup(name, sync=False, **options)
        report = nv.verify_backup(path, parse_wal=options.get('wal_method') != 'none')
        assert report['ok'], (name, report['problems'])
    with pytest.raises(nb.BackupError):
        backup('plain_client_comp', compression='client-gzip')


def test_incremental_backup_combined_by_vendor_serves_new_data():
    full, _ = backup('inc_full', sync=False)
    psql("insert into t1 select g, 'late' from generate_series(50001, 60000) g")
    psql('checkpoint')
    inc = target('inc_inc')
    receipt = nb.base_backup(PARAMS, inc, {'format': 'tar', 'sync': False, 'wal_method': 'fetch'}, tablespaces=[],
                             incremental_manifest=full + '/backup_manifest')
    assert receipt['incremental'] is True
    out = target('inc_out')
    try:
        # pg_combinebackup reads plain directories: materialise the incremental plainly.
        inc_plain = target('inc_plain')
        nb.base_backup(PARAMS, inc_plain, {'sync': False, 'wal_method': 'stream'}, tablespaces=[('/tmp/ts1', inc_plain + '_ts')],
                       incremental_manifest=full + '/backup_manifest')
        vendor('pg_combinebackup', '-o', out, '-T', full + '_ts=' + out + '_ts', '-T', inc_plain + '_ts=' + out + '_ts', full, inc_plain)
        assert nv.verify_backup(out)['ok']
        query = start_from(out, 'inc')
        try:
            assert query('select count(*) from t1') == '60000'
        finally:
            query.stop()
    finally:
        psql('delete from t1 where a > 50000')
        psql('checkpoint')


# ---------------------------------------------------------------------------------------------------- G4 corruption

def _both(path, fmt='plain'):
    native = nv.verify_backup(path, format=fmt)
    vend = vendor('pg_verifybackup', path, check=False).returncode
    return native, vend


def test_corruption_is_detected_by_both_verifiers():
    path, _ = backup('corrupt', sync=False)
    assert _both(path)[0]['ok']
    relation = psql("select pg_relation_filepath('t1')")
    data = os.path.join(path, relation)
    with open(data, 'r+b') as stream:
        stream.seek(100)
        byte = stream.read(1)
        stream.seek(100)
        stream.write(bytes([byte[0] ^ 0xFF]))
    native, vend = _both(path)
    assert not native['ok'] and vend != 0
    assert {p['code'] for p in native['problems']} == {'checksum'} and native['problems'][0]['file'] == relation
    with open(data, 'r+b') as stream:
        stream.seek(100)
        stream.write(byte)
    assert _both(path)[0]['ok']
    open(os.path.join(path, 'base', 'stray.txt'), 'w').write('x')
    os.unlink(os.path.join(path, 'PG_VERSION'))
    native, vend = _both(path)
    assert vend != 0 and {(p['code'], p['file']) for p in native['problems']} == {('extra', 'base/stray.txt'), ('missing', 'PG_VERSION')}
    os.unlink(os.path.join(path, 'base', 'stray.txt'))
    with open(data, 'ab') as stream:
        stream.write(b'0')
    native, _ = _both(path)
    assert 'size' in {p['code'] for p in native['problems']}


def test_wal_damage_is_detected_by_both_verifiers():
    path, receipt = backup('walbad', sync=False)
    segment = os.path.join(path, 'pg_wal', receipt['wal_stream']['segments'][0])
    with open(segment, 'rb') as stream:
        original = stream.read(4096)
    with open(segment, 'r+b') as stream:
        stream.seek(0x70)
        stream.write(b'\xff' * 8)
    native, vend = _both(path)
    assert vend != 0 and [p['code'] for p in native['problems']] == ['wal'], native['problems']
    with open(segment, 'r+b') as stream:
        stream.seek(0)
        stream.write(original)
    assert _both(path)[0]['ok']
    os.unlink(segment)
    native, vend = _both(path)
    assert vend != 0 and native['problems'][0]['code'] == 'wal' and 'WAL files' in native['problems'][0]['message']
    assert nv.verify_backup(path, parse_wal=False)['ok']


def test_tar_corruption_and_manifest_tampering_are_detected():
    path, _ = backup('tarbad', format='tar', sync=False)
    assert nv.verify_backup(path, format='tar')['ok']
    base = path + '/base.tar'
    with open(base, 'r+b') as stream:
        stream.seek(os.path.getsize(base) // 2)
        byte = stream.read(1)
        stream.seek(os.path.getsize(base) // 2)
        stream.write(bytes([byte[0] ^ 0xFF]))
    assert not nv.verify_backup(path, format='tar')['ok']
    path2, _ = backup('manbad', sync=False)
    manifest = open(path2 + '/backup_manifest', 'rb').read()
    open(path2 + '/backup_manifest', 'wb').write(manifest.replace(b'"Last-Modified": "20', b'"Last-Modified": "21', 1))
    report = nv.verify_backup(path2)
    assert not report['ok'] and report['problems'][0]['code'] == 'manifest_checksum'


# ---------------------------------------------------------------------------------------------------- G5 slots, standby

def test_slot_policy_and_recovery_configuration():
    slot = 'ut05_slot'
    psql("select pg_drop_replication_slot('%s') from pg_replication_slots where slot_name='%s'" % (slot, slot))
    path, receipt = backup('slot', slot=slot, create_slot=True, write_recovery_conf=True, sync=False)
    try:
        assert receipt['slot_created'] == slot and 'temporary_slot' not in receipt
        assert psql("select slot_type from pg_replication_slots where slot_name='%s'" % slot) == 'physical'
        assert os.path.exists(path + '/standby.signal')
        conf = open(path + '/postgresql.auto.conf').read()
        assert "primary_slot_name = 'ut05_slot'" in conf and 'primary_conninfo' in conf and 'replpw' not in conf
        assert receipt['recovery_conf']['primary_conninfo_password'] == 'omitted'
        assert nv.verify_backup(path)['ok']
    finally:
        psql("select pg_drop_replication_slot('%s')" % slot)
    _, receipt = backup('tempslot', sync=False)
    assert receipt['temporary_slot'].startswith('scratchrobin_basebackup_')
    for _ in range(20):
        if psql("select count(*) from pg_replication_slots where slot_name like 'scratchrobin_basebackup_%'") == '0':
            break
        time.sleep(0.5)
    else:
        raise AssertionError('the temporary slot outlived its backup')


def test_option_and_destination_refusals():
    path = target('refuse')
    for options in ({'format': 'tar', 'write_recovery_conf': True}, {'format': 'zip'}, {'compression': 'brotli'},
                    {'wal_method': 'none', 'slot': 'x'}):
        with pytest.raises(nb.BackupError):
            nb.base_backup(PARAMS, path, options, tablespaces=[('/tmp/ts1', path + '_ts')])
    os.makedirs(path)
    open(path + '/x', 'w').write('x')
    with pytest.raises(nb.BackupError, match='empty'):
        nb.base_backup(PARAMS, path, {}, tablespaces=[('/tmp/ts1', path + '_ts')])
    assert os.path.exists(path + '/x')                                  # a refused destination is left alone
    with pytest.raises(nb.BackupError, match='Map tablespace'):
        nb.base_backup(PARAMS, target('unmapped'), {'sync': False})
    assert not os.path.exists(WORK + '/t/unmapped')                     # and a failed backup cleans up after itself
    with pytest.raises(nb.BackupError):
        nb.base_backup(dict(PARAMS, password='wrong'), target('badpw'), {}, tablespaces=[])


def test_cancellation_stops_the_backup_and_cleans_up():
    path = target('cancel')
    signal = threading.Event()

    def progress(_):
        signal.set()

    with pytest.raises((nb.BackupError, pr.ReplicationError)):
        nb.base_backup(PARAMS, path, {'sync': False, 'max_rate_kib': 1024}, tablespaces=[('/tmp/ts1', path + '_ts')],
                       on_progress=progress, cancel_signal=signal)
    assert signal.is_set() and not os.path.exists(path)
    assert psql("select count(*) from pg_stat_activity where backend_type='walsender'") == '0'


# ---------------------------------------------------------------------------------------------------- G6 threads, no process

def test_wal_streaming_and_verification_use_real_threads(monkeypatch):
    seen = {}
    real_start = threading.Thread.start

    def spy(self):
        seen[self.name] = self
        return real_start(self)

    monkeypatch.setattr(threading.Thread, 'start', spy)
    path, _ = backup('threads', sync=False)
    assert 'pg-wal-stream' in seen
    idents = set()
    real = nv._digest

    def wrapped(*args):
        idents.add(threading.get_ident())
        time.sleep(0.002)
        return real(*args)

    monkeypatch.setattr(nv, '_digest', wrapped)
    assert nv.verify_backup(path, jobs=4)['ok']
    assert len(idents) > 1 and threading.get_ident() not in idents


def test_no_vendor_process_is_started(monkeypatch):
    calls = []
    real = subprocess.Popen

    def guard(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(subprocess, 'Popen', guard)
    path, _ = backup('noproc', sync=False)
    assert nv.verify_backup(path)['ok']
    assert calls == []


# ---------------------------------------------------------------------------------------------------- units

def test_crc32c_known_vectors():
    assert crc32c(b'123456789') == 0xE3069283
    assert crc32c(b'6789', crc32c(b'12345')) == 0xE3069283 and crc32c(b'') == 0
    assert crc32c(b'\0' * 32) == 0x8A9136AA


def test_tar_extractor_refuses_unsafe_members(tmp_path):
    import io
    import tarfile

    def archive(build):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w', format=tarfile.USTAR_FORMAT) as tar:
            build(tar)
        return buffer.getvalue()

    def member(name, data=b'x', kind=tarfile.REGTYPE, link=''):
        info = tarfile.TarInfo(name)
        info.size = len(data) if kind == tarfile.REGTYPE else 0
        info.type, info.linkname = kind, link
        return info, io.BytesIO(data)

    for index, (name, kind, link) in enumerate((('/etc/passwd', tarfile.REGTYPE, ''), ('a/../../x', tarfile.REGTYPE, ''),
                                                 ('evil', tarfile.SYMTYPE, '/etc'), ('pg_tblspc/1', tarfile.SYMTYPE, '/etc'))):
        data = archive(lambda tar: tar.addfile(*member(name, kind=kind, link=link)))
        with pytest.raises(pts.TarError):
            pts.TarExtractor(str(tmp_path / ('r%d' % index))).feed(data)
    good = archive(lambda tar: (tar.addfile(*member('dir/file.txt', b'hello')), tar.addfile(*member('pg_tblspc/7', kind=tarfile.SYMTYPE, link='/srv/orig'))))
    extractor = pts.TarExtractor(str(tmp_path / 'ok'), links={'pg_tblspc/7': str(tmp_path / 'mapped')})
    for start in range(0, len(good), 77):                                  # arbitrary chunk boundaries
        extractor.feed(good[start:start + 77])
    extractor.close()
    assert (tmp_path / 'ok' / 'dir' / 'file.txt').read_text() == 'hello'
    assert os.readlink(tmp_path / 'ok' / 'pg_tblspc' / '7') == str(tmp_path / 'mapped')


def test_wal_reader_rejects_a_damaged_record_and_short_range(tmp_path):
    path, receipt = backup('walunit', sync=False)
    wal = os.path.join(path, 'pg_wal')
    start, end = pw.parse_lsn(receipt['start_lsn']), pw.parse_lsn(receipt['end_lsn'])
    summary = pw.read_range(wal, receipt['timeline'], start, end)
    assert summary['records'] >= 1
    with pytest.raises(pw.WalError):
        pw.read_range(wal, receipt['timeline'], start, end + 10 ** 7)       # beyond what was received
    with pytest.raises(pw.WalError):
        pw.read_range(wal, receipt['timeline'] + 1, start, end)


def test_recovery_settings_keep_the_application_name_and_never_the_password():
    text = nb.recovery_settings({'host': 'h', 'port': 5432, 'user': 'u', 'password': 'secret', 'application_name': 'sr_ha_standby_1',
                                 'sslpassword': 'key-secret', 'dbname': 'x'}, 'slot_a')
    assert "application_name=sr_ha_standby_1" in text and 'secret' not in text and 'dbname' not in text
    assert "primary_slot_name = 'slot_a'" in text
    assert 'application_name=walreceiver' in nb.recovery_settings({'host': 'h'}, None)
