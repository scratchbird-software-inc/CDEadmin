"""The native ports of PostgreSQL utilities are held to the C programs (work queue item 17).

Each test runs the vendor binary (from ``CDEADMIN_POSTGRESQL_HOST_TOOL_TEST_BIN``, the PostgreSQL 18 client tools of the
live test environment) and our launcher on the same input and compares what they print, what they leave on disk and
their exit codes. Timings (``pg_test_timing``, ``pg_test_fsync``) can only be compared in shape.
"""
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.providers.postgresql.native_tools import NATIVE_TOOLS, bin_directory, launcher  # noqa: E402

BIN = os.environ.get('CDEADMIN_POSTGRESQL_HOST_TOOL_TEST_BIN')
pytestmark = pytest.mark.skipif(not BIN, reason='Explicit owned native host qualification required')


def run(tool, *args, native=False, env=None, timeout=120):
    command = ([sys.executable, launcher(tool)] if native else [str(Path(BIN) / tool)]) + [str(a) for a in args]
    done = subprocess.run(command, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})
    return done.returncode, done.stdout, done.stderr


def both(tool, *args, scrub=(), **kwargs):
    """Run vendor and native; return (vendor, native) with the program path and any scrub strings normalised."""
    results = []
    for native in (False, True):
        code, out, err = run(tool, *args, native=native, **kwargs)
        text = lambda value: re.sub(re.escape(str(Path(BIN) / tool)) + '|' + re.escape(launcher(tool)), tool,
                                    value) if value else value
        for old, new in scrub:
            out, err = out.replace(old, new), err.replace(old, new)
        results.append((code, text(out), text(err)))
    return results


@pytest.fixture(scope='module')
def cluster(tmp_path_factory):
    path = tmp_path_factory.mktemp('native-tools') / 'cluster'
    done = subprocess.run([str(Path(BIN) / 'initdb'), '-D', str(path), '--auth=trust', '--no-locale', '--encoding=UTF8',
                           '--no-data-checksums'], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return path


def test_every_ported_tool_has_an_executable_launcher_and_a_version():
    for tool in NATIVE_TOOLS:
        assert launcher(tool), tool
        code, out, _ = run(tool, '--version', native=True)
        assert code == 0 and re.fullmatch(r'%s \(PostgreSQL\) 18\.\d+\n' % tool, out), (tool, out)
        code, out, _ = run(tool, '--help', native=True)
        assert code == 0 and out.strip(), tool


def test_pg_controldata_is_identical_in_every_locale(cluster):
    for locale in ('C', 'C.UTF-8', 'en_US.UTF-8'):
        vendor, native = both('pg_controldata', cluster, env={'LC_ALL': locale})
        assert vendor == native, locale
    assert vendor[0] == 0 and 'Database cluster state' in vendor[1]


def test_pg_controldata_reports_the_same_corruption_warning_and_missing_file(cluster, tmp_path):
    broken = tmp_path / 'broken'
    shutil.copytree(cluster, broken)
    control = broken / 'global/pg_control'
    data = bytearray(control.read_bytes())
    data[100] ^= 0xFF
    control.write_bytes(data)
    vendor, native = both('pg_controldata', broken)
    assert vendor == native and 'CRC checksum does not match' in vendor[2]
    vendor, native = both('pg_controldata', tmp_path / 'absent', scrub=[(str(tmp_path), '')])
    assert vendor == native and vendor[0] == 1


def test_pg_archivecleanup_removes_and_lists_exactly_what_the_original_does(tmp_path):
    names = ['000000010000000000000008', '000000010000000000000009', '00000001000000000000000A',
             '00000001000000000000000A.partial', '00000001000000000000000B',
             '000000010000000000000009.00000028.backup', '000000020000000000000007', '000000020000000000000007.gz',
             'notes.txt']
    cases = [('-n', '{d}', '00000001000000000000000A'), ('-n', '-b', '{d}', '00000001000000000000000A'),
             ('-n', '-x', '.gz', '{d}', '00000001000000000000000A.gz'),
             ('-n', '{d}', '00000001000000000000000A.partial'),
             ('-n', '-b', '{d}', '000000010000000000000009.00000028.backup'),
             ('-n', '-d', '{d}', '00000001000000000000000A'), ('-n', '{d}', 'bogus'), ('-n',), (),
             ('-n', str(tmp_path / 'absent'), '00000001000000000000000A')]
    for case in cases:
        outcome = []
        for native in (False, True):
            directory = tmp_path / ('n' if native else 'v')
            shutil.rmtree(directory, ignore_errors=True)
            directory.mkdir()
            for name in names:
                (directory / name).touch()
            code, out, err = run('pg_archivecleanup', *[a.replace('{d}', str(directory)) for a in case], native=native)
            clean = lambda text: '\n'.join(sorted(text.replace(str(directory), 'DIR').replace(str(tmp_path), 'T')
                                                  .replace(str(Path(BIN) / 'pg_archivecleanup'), 'pg_archivecleanup')
                                                  .replace(launcher('pg_archivecleanup'), 'pg_archivecleanup')
                                                  .splitlines()))
            outcome.append((code, clean(out), clean(err), sorted(os.listdir(directory))))
        assert outcome[0] == outcome[1], case
    # and the real removal
    for native in (False, True):
        directory = tmp_path / ('rn' if native else 'rv')
        directory.mkdir()
        for name in names:
            (directory / name).touch()
        assert run('pg_archivecleanup', directory, '00000001000000000000000A', native=native)[0] == 0
    assert sorted(os.listdir(tmp_path / 'rv')) == sorted(os.listdir(tmp_path / 'rn'))
    assert '000000010000000000000008' not in os.listdir(tmp_path / 'rn')


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.fixture(scope='module')
def populated(tmp_path_factory):
    """A cluster with data and WAL summaries, then cleanly shut down."""
    psycopg = pytest.importorskip('psycopg')
    root = tmp_path_factory.mktemp('native-populated')
    path = root / 'c'
    done = subprocess.run([str(Path(BIN) / 'initdb'), '-D', str(path), '--auth=trust', '--no-locale', '--encoding=UTF8',
                           '--no-data-checksums'], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    port = free_port()
    with open(path / 'postgresql.conf', 'a') as conf:
        conf.write("summarize_wal = on\nfsync = off\nlisten_addresses = '127.0.0.1'\nport = %d\n"
                   "unix_socket_directories = '%s'\n" % (port, root))
    pg_ctl = str(Path(BIN) / 'pg_ctl')
    subprocess.run([pg_ctl, '-D', str(path), '-l', str(root / 'log'), '-w', 'start'], check=True, capture_output=True,
                   timeout=60)
    try:
        with psycopg.connect(host='127.0.0.1', port=port, dbname='postgres', user=os.environ.get('USER', 'postgres'),
                             autocommit=True) as connection:
            connection.execute("CREATE TABLE t(i int primary key, b text)")
            connection.execute("INSERT INTO t SELECT g, repeat('x', 100) FROM generate_series(1, 30000) g")
            connection.execute("DELETE FROM t WHERE i % 7 = 0")
            connection.execute('CHECKPOINT')
            connection.execute('SELECT pg_sleep(1.5)')
            connection.execute("INSERT INTO t SELECT g + 100000, 'y' FROM generate_series(1, 100000) g")
            connection.execute('CHECKPOINT')
            connection.execute('SELECT pg_sleep(2)')
    finally:
        subprocess.run([pg_ctl, '-D', str(path), '-m', 'fast', '-w', 'stop'], check=True, capture_output=True, timeout=60)
    return path


def test_pg_walsummary_matches_on_real_summaries_in_every_mode(populated, tmp_path):
    files = sorted(str(p) for p in (populated / 'pg_wal/summaries').glob('*.summary'))
    assert files
    for mode in ((), ('-i',), ('-q',), ('--individual', '--quiet')):
        vendor, native = both('pg_walsummary', *mode, *files)
        assert vendor == native, mode
    assert vendor[0] == 0
    vendor, native = both('pg_walsummary', *files[:1], '-i')
    assert vendor == native and 'FORK main' in vendor[1]


def test_pg_walsummary_reports_the_same_damage(populated, tmp_path):
    files = sorted((populated / 'pg_wal/summaries').glob('*.summary'))
    truncated = tmp_path / 'trunc.summary'
    truncated.write_bytes(files[0].read_bytes()[:100])
    junk = tmp_path / 'bad.summary'
    junk.write_bytes(b'junkjunkjunk')
    flipped = tmp_path / 'flip.summary'
    data = bytearray(files[1].read_bytes())
    data[-6] ^= 0xFF
    flipped.write_bytes(data)
    for target in (truncated, junk, flipped, tmp_path / 'absent.summary'):
        vendor, native = both('pg_walsummary', target, scrub=[(str(tmp_path) + '/', '')])
        assert vendor == native and vendor[0] == 1, target
    assert both('pg_walsummary')[0] == both('pg_walsummary')[1]


def data_files(root):
    return {str(p.relative_to(root)): p.read_bytes() for sub in ('base', 'global') for p in (root / sub).rglob('*')
            if p.is_file() and p.name != 'pg_control'}


def test_pg_checksums_enable_check_corruption_and_disable_match_the_original(populated, tmp_path):
    vendor_dir, native_dir = tmp_path / 'v', tmp_path / 'n'
    shutil.copytree(populated, vendor_dir, ignore=shutil.ignore_patterns('postmaster.pid', 'summaries'))
    shutil.copytree(populated, native_dir, ignore=shutil.ignore_patterns('postmaster.pid', 'summaries'))
    scrub = lambda d: [(str(d), 'D')]
    vendor = run('pg_checksums', '-e', '-D', vendor_dir)
    native = run('pg_checksums', '-e', '-D', native_dir, native=True)
    norm = lambda r, d: (r[0], r[1], r[2].replace(str(d), 'D'))
    assert norm(vendor, vendor_dir)[:2] == norm(native, native_dir)[:2] and vendor[0] == 0
    assert 'Blocks written: ' in vendor[1]
    assert data_files(vendor_dir) == data_files(native_dir), 'every relation page must be byte-identical'
    # each tool verifies the other's cluster
    for directory in (vendor_dir, native_dir):
        for use_native in (False, True):
            code, out, _ = run('pg_checksums', '-c', '-D', directory, native=use_native)
            assert code == 0 and 'Bad checksums:  0' in out
    # corruption is found identically
    target = next(p for p in sorted((native_dir / 'base').rglob('*')) if p.is_file() and p.stat().st_size > 8192 * 3
                  and p.name.isdigit())
    data = bytearray(target.read_bytes())
    data[8192 * 2 + 4000] ^= 0x55
    target.write_bytes(data)
    mirror = vendor_dir / target.relative_to(native_dir)
    mirror.write_bytes(data)
    vendor_bad = run('pg_checksums', '-c', '-D', vendor_dir)
    native_bad = run('pg_checksums', '-c', '-D', native_dir, native=True)
    assert vendor_bad[0] == native_bad[0] == 1
    assert vendor_bad[1] == native_bad[1]
    assert vendor_bad[2].replace(str(vendor_dir), 'D') == native_bad[2].replace(str(native_dir), 'D')
    assert 'checksum verification failed' in native_bad[2]
    # filenode selection and refusals
    node = target.name
    assert run('pg_checksums', '-c', '-f', node, '-D', vendor_dir)[1] == \
        run('pg_checksums', '-c', '-f', node, '-D', native_dir, native=True)[1]
    for args in (['-e'], ['-e', '-f', '1'], ['-f', 'abc'], ['--sync-method=zzz']):
        v = run('pg_checksums', *args, '-D', vendor_dir)
        n = run('pg_checksums', *args, '-D', native_dir, native=True)
        assert (v[0], v[1], v[2].replace(str(vendor_dir), 'D')) == (n[0], n[1], n[2].replace(str(native_dir), 'D')), args
    # disable: equivalent control state
    for directory, use_native in ((vendor_dir, False), (native_dir, True)):
        assert run('pg_checksums', '-d', '-D', directory, native=use_native)[0] == 0
    fields = lambda d: [line for line in run('pg_controldata', d)[1].splitlines() if 'last modified' not in line]
    assert fields(vendor_dir) == fields(native_dir) and 'Data page checksum version:           0' in fields(native_dir)


def test_pg_test_timing_and_pg_test_fsync_keep_the_original_shape(tmp_path):
    vendor, native = both('pg_test_timing', '-d', '1')
    assert vendor[0] == native[0] == 0
    shape = lambda text: re.sub(r'[0-9.]+', 'N', text).splitlines()[:1] + re.sub(r'[0-9. ]+', ' ', text).splitlines()[2:3]
    assert shape(vendor[1]) == shape(native[1])
    assert native[1].splitlines()[1].startswith('Per loop time including overhead: ')
    assert 'not comparable' in native[2]                  # the Python overhead is disclosed, never hidden
    for args in (['-d', '0'], ['-d', 'x'], ['extra'], ['--bogus'], ['-x'], ['-d']):
        v, n = both('pg_test_timing', *args)
        assert v == n, args
    v, n = both('pg_test_fsync', '-s', '1', '-f', str(tmp_path / 'f.out'), scrub=[(str(tmp_path), 'T')])
    assert v[0] == n[0] == 0
    norm = lambda text: [re.sub(r'\s+[0-9.]+ ops/sec\s+[0-9]+ usecs/op', ' OPS', re.sub(r'\s+n/a\*?$', ' NA', line))
                         for line in text.splitlines()]
    assert norm(v[1]) == norm(n[1])
    assert not (tmp_path / 'f.out').exists()              # the scratch file is removed
    for args in (['-s', '0'], ['-s', 'x'], ['extra'], ['--bogus']):
        v, n = both('pg_test_fsync', *args)
        assert v == n, args


@pytest.fixture(scope='module')
def amcheck_server(tmp_path_factory):
    """A running server with amcheck data in two databases, then deliberate heap, btree and TOAST corruption."""
    psycopg = pytest.importorskip('psycopg')
    root = tmp_path_factory.mktemp('native-amcheck')
    path = root / 'c'
    subprocess.run([str(Path(BIN) / 'initdb'), '-D', str(path), '--auth=trust', '--no-locale', '--encoding=UTF8',
                    '--data-checksums'], check=True, capture_output=True, timeout=120)
    port = free_port()
    with open(path / 'postgresql.conf', 'a') as conf:
        conf.write("fsync = off\nlisten_addresses = '127.0.0.1'\nport = %d\nunix_socket_directories = '%s'\n" % (port, root))
    pg_ctl = str(Path(BIN) / 'pg_ctl')
    user = os.environ.get('USER') or subprocess.run(['whoami'], capture_output=True, text=True).stdout.strip()

    def start():
        subprocess.run([pg_ctl, '-D', str(path), '-l', str(root / 'log'), '-w', 'start'], check=True,
                       capture_output=True, timeout=60)

    def stop():
        subprocess.run([pg_ctl, '-D', str(path), '-m', 'fast', '-w', 'stop'], check=True, capture_output=True, timeout=60)

    def connect(dbname):
        return psycopg.connect(host='127.0.0.1', port=port, dbname=dbname, user=user, autocommit=True)
    start()
    try:
        with connect('postgres') as c:
            for statement in (
                    'CREATE EXTENSION amcheck', 'CREATE SCHEMA s1', 'CREATE SCHEMA "Mixed"',
                    'CREATE TABLE s1.t1(id int primary key, b text)',
                    "INSERT INTO s1.t1 SELECT g, repeat('abc', 2000) FROM generate_series(1, 2000) g",
                    'CREATE INDEX t1_b ON s1.t1 (md5(b))',
                    'CREATE TABLE public.t2(id serial primary key, j jsonb)',
                    "INSERT INTO public.t2(j) SELECT jsonb_build_object('k', g) FROM generate_series(1, 500) g",
                    'CREATE TABLE "Mixed"."Odd$Name"(x int unique)', 'INSERT INTO "Mixed"."Odd$Name" SELECT generate_series(1, 100)',
                    'CREATE MATERIALIZED VIEW s1.mv AS SELECT * FROM s1.t1 WHERE id < 50', 'CREATE INDEX ON s1.mv(id)',
                    'CREATE TABLE s1.h(a int)', 'CREATE INDEX h_hash ON s1.h USING hash(a)',
                    'CREATE TABLE public.big(id int primary key, v text)',
                    "INSERT INTO public.big SELECT g, (SELECT string_agg(md5(random()::text || x::text), '') "
                    "FROM generate_series(1, 200) x) || g::text FROM generate_series(1, 60) g",
                    'VACUUM', 'CHECKPOINT'):
                c.execute(statement)
            files = {name: c.execute("SELECT pg_relation_filepath(%s::regclass)", (name,)).fetchone()[0]
                     for name in ('public.t2', 's1.t1_pkey', 's1.t1')}
            files['toast'] = c.execute("SELECT pg_relation_filepath(reltoastrelid) FROM pg_class "
                                       "WHERE oid = 'public.big'::regclass").fetchone()[0]
        with connect('postgres') as c:
            c.execute('CREATE DATABASE other')
            c.execute('CREATE DATABASE bare')
        with connect('other') as c:
            c.execute('CREATE EXTENSION amcheck')
            c.execute('CREATE TABLE o1(i int primary key)')
            c.execute('INSERT INTO o1 SELECT generate_series(1, 100)')
        stop()

        def flip(relative, page, offset, mask):
            data = bytearray((path / relative).read_bytes())
            data[page * 8192 + offset] ^= mask
            (path / relative).write_bytes(data)
        flip(files['public.t2'], 0, 8000, 0x0F)
        flip(files['public.t2'], 1, 30, 0xFF)
        flip(files['s1.t1_pkey'], 2, 100, 0xFF)
        flip(files['s1.t1'], 2, 8100, 0xAA)
        toast_pages = (path / files['toast']).stat().st_size // 8192
        flip(files['toast'], toast_pages // 2, 600, 0xFF)
        start()
        subprocess.run([str(Path(BIN) / 'pg_amcheck'), '-h', '127.0.0.1', '-p', str(port), '-U', user, 'postgres'],
                       capture_output=True, timeout=60)               # the first scan after a start reports wider ranges
        yield SimpleNamespace(port=port, user=user)
    finally:
        try:
            stop()
        except subprocess.CalledProcessError:
            pass


from types import SimpleNamespace  # noqa: E402

AMCHECK_CASES = [
    'postgres', '-e postgres', '-v postgres', '-a', '-a -v', "-d '*'", "-d 'ot*' -d postgres", '-D other -a',
    '-s s1 postgres', '-s Mixed postgres', "-s '\"Mixed\"' postgres", "-t 't*' postgres", '-t s1.t1 postgres',
    "-i '*t1*' postgres", "-r 'postgres.s1.*' postgres", '-T t1 postgres', '-I t1_b postgres', '-S s1 postgres',
    "-R 's1.*' postgres", '--no-dependent-indexes postgres', '--no-dependent-toast postgres',
    '--no-dependent-indexes --no-dependent-toast postgres', '--heapallindexed postgres', '--parent-check postgres',
    '--rootdescend postgres', '--checkunique postgres', '--skip=all-visible postgres',
    '--skip=all-frozen --on-error-stop postgres', '--startblock=1 --endblock=3 postgres',
    '--exclude-toast-pointers postgres', 'other', 'bare', '-t nosuch postgres', '-t nosuch --no-strict-names postgres',
    '-s nosuch postgres', '-i nosuch postgres', '-d nosuchdb', '-e -v -t t2 postgres', '--maintenance-db=other -a',
    '-a postgres', '-d x postgres', '-t a.b.c.d postgres', '-D a.b -a', '--skip=bogus postgres',
    '--startblock=x postgres', '--startblock=5 --endblock=2 postgres', 'postgres extra', '-j 0 postgres',
    '-j x postgres', '--bogus']


def amcheck_both(server, arguments):
    import shlex
    base = ['-h', '127.0.0.1', '-p', str(server.port), '-U', server.user] + shlex.split(arguments)
    return both('pg_amcheck', *base)


def test_pg_amcheck_matches_the_original_on_damaged_and_healthy_objects(amcheck_server):
    different = []
    for arguments in AMCHECK_CASES:
        vendor, native = amcheck_both(amcheck_server, arguments)
        if vendor != native:
            different.append((arguments, vendor, native))
    assert not different, different[:2]
    vendor, native = amcheck_both(amcheck_server, 'postgres')
    assert vendor[0] == native[0] == 2                      # corruption found: exit status 2
    assert 'heap table "postgres.s1.t1"' in native[1] and 'btree index "postgres.s1.t1_pkey"' in native[1]
    assert 'pg_toast.pg_toast_' in native[1]                # the damaged TOAST table is reached through the table
    healthy, native_healthy = amcheck_both(amcheck_server, 'other')
    assert healthy[0] == native_healthy[0] == 0 and healthy[1] == ''


def test_pg_amcheck_parallel_jobs_and_progress_report_the_same_findings(amcheck_server):
    for arguments in ('-j 3 postgres', '-j 3 --heapallindexed postgres', '-P postgres', '-P -v postgres'):
        vendor, native = amcheck_both(amcheck_server, arguments)
        # Findings arrive in completion order with several jobs, and progress is throttled by the clock.
        keep = lambda text: sorted(line for line in text.splitlines() if 'relations (' not in line)
        findings = lambda text: sorted(block for block in re.split(r'\n(?=\S)', text.strip()))
        assert vendor[0] == native[0] == 2, arguments
        assert findings(vendor[1]) == findings(native[1]), arguments
        assert keep(vendor[2]) == keep(native[2]), arguments


def test_pg_amcheck_connection_failures_read_like_the_originals(amcheck_server):
    user = amcheck_server.user
    for arguments in (['-h', '127.0.0.1', '-p', '1', '-U', user, 'postgres'],
                      ['-h', '127.0.0.1', '-p', str(amcheck_server.port), '-U', user, 'nosuchdatabase'],
                      ['-h', '127.0.0.1', '-p', str(amcheck_server.port), '-U', 'nosuchrole', 'postgres']):
        vendor, native = both('pg_amcheck', *arguments)
        assert vendor == native and vendor[0] == 1, arguments


# -- pg_resetwal: the native port only previews ---------------------------------------------------------------
@pytest.fixture(scope='module')
def reset_clusters(tmp_path_factory):
    """A clean cluster and the damaged or unusual variants a WAL reset has to describe or refuse."""
    root = tmp_path_factory.mktemp('native-resetwal')
    base = root / 'base'
    subprocess.run([str(Path(BIN) / 'initdb'), '-D', str(base), '--auth=trust', '--no-locale', '--encoding=UTF8'],
                   check=True, capture_output=True, timeout=120)
    variants = {'base': base}

    def copy(name):
        target = root / name
        shutil.copytree(base, target)
        variants[name] = target
        return target
    crc = copy('crc')
    data = bytearray((crc / 'global/pg_control').read_bytes())
    data[100] ^= 0xFF
    (crc / 'global/pg_control').write_bytes(data)
    (copy('nocontrol') / 'global/pg_control').unlink()
    (copy('pid') / 'postmaster.pid').write_text('1234\n')
    (copy('badver') / 'PG_VERSION').write_text('17\n')
    (copy('shortctl') / 'global/pg_control').write_bytes((base / 'global/pg_control').read_bytes()[:100])
    # an unclean shutdown: a server killed hard
    psycopg = pytest.importorskip('psycopg')
    unclean = copy('unclean')
    port = free_port()
    with open(unclean / 'postgresql.conf', 'a') as conf:
        conf.write("fsync = off\nlisten_addresses = '127.0.0.1'\nport = %d\nunix_socket_directories = '%s'\n" % (port, root))
    subprocess.run([str(Path(BIN) / 'pg_ctl'), '-D', str(unclean), '-l', str(root / 'u.log'), '-w', 'start'],
                   check=True, capture_output=True, timeout=60)
    user = os.environ.get('USER') or subprocess.run(['whoami'], capture_output=True, text=True).stdout.strip()
    with psycopg.connect(host='127.0.0.1', port=port, dbname='postgres', user=user, autocommit=True) as c:
        c.execute('CREATE TABLE z AS SELECT generate_series(1, 100000) g')
        c.execute('CHECKPOINT')
        c.execute('INSERT INTO z SELECT generate_series(1, 50000)')
    pid = int((unclean / 'postmaster.pid').read_text().splitlines()[0])
    os.kill(pid, 9)
    time.sleep(1)
    (unclean / 'postmaster.pid').unlink()
    walseg = copy('walseg')
    (walseg / 'pg_wal/000000010000000000000050').touch()
    (walseg / 'pg_wal/000000010000000000000051.partial').touch()
    return variants


def tree_state(root):
    """Every file's path, size and content hash: a dry run must leave all of it alone."""
    import hashlib
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and p.name != 'postmaster.pid'}


RESETWAL_CASES = [
    'base|-n DIR', 'base|--dry-run DIR', 'base|-n -D DIR', 'base|-n --pgdata=DIR', 'base|-n -x 5000 DIR',
    'base|-n -e 3 DIR', 'base|-n -u 700 DIR', 'base|-n -o 99999 DIR', 'base|-n -m 100,50 DIR', 'base|-n -m 100,0 DIR',
    'base|-n -O 777 DIR', 'base|-n -c 10,20 DIR', 'base|-n -c 0,0 DIR', 'base|-n -l 000000020000000000000099 DIR',
    'base|-n -l 000000010000000000000003 DIR', 'base|-n --wal-segsize=64 DIR', 'base|-n --char-signedness=unsigned DIR',
    'base|-n --char-signedness=signed DIR', 'base|-n -x 0x1f4 -o 010 DIR',
    'base|-n -x 5000 -o 20000 -m 9,3 -O 5 -e 2 -u 10 -c 5,6 -l 000000010000000000000010 --wal-segsize=32 '
    '--char-signedness=unsigned DIR',
    'base|-n -f DIR', 'base|-n -x 1 DIR', 'base|-n -x 2 DIR', 'base|-n -x abc DIR', 'base|-n -e -1 DIR',
    'base|-n -u 1 DIR', 'base|-n -c 1,5 DIR', 'base|-n -c 5 DIR', 'base|-n -o 0 DIR', 'base|-n -m 5 DIR',
    'base|-n -m 0,0 DIR', 'base|-n -m 5,0 DIR', 'base|-n -O -1 DIR', 'base|-n -O 4294967296 DIR',
    'base|-n -l 000000010000000000000G DIR', 'base|-n -l 0000000100000000000000010 DIR', 'base|-n --wal-segsize=3 DIR',
    'base|-n --wal-segsize=2048 DIR', 'base|-n --wal-segsize=x DIR', 'base|-n --char-signedness=maybe DIR', 'base|-n',
    'base|-n DIR extra', 'base|-n /nonexistent', 'base|', 'base|--bogus DIR', 'base|-x DIR',
    'crc|-n DIR', 'crc|-n -f DIR', 'nocontrol|-n DIR', 'shortctl|-n DIR', 'shortctl|-n -f DIR', 'pid|-n DIR',
    'badver|-n DIR', 'unclean|-n DIR', 'unclean|DIR', 'unclean|-f -n DIR', 'walseg|-n DIR',
    'walseg|-n -l 000000010000000000000099 DIR']


def test_pg_resetwal_dry_run_matches_the_original_and_changes_nothing(reset_clusters, tmp_path):
    import shlex
    different = []
    for case in RESETWAL_CASES:
        variant, arguments = case.split('|', 1)
        results = []
        for native in (False, True):
            work = tmp_path / ('n' if native else 'v')
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(reset_clusters[variant], work)
            before = tree_state(work)
            code, out, err = run('pg_resetwal', *[a.replace('DIR', str(work)) for a in shlex.split(arguments)],
                                 native=native)
            if variant in ('nocontrol', 'shortctl'):          # a guessed system identifier comes from the clock
                out = re.sub(r'(Database system identifier: +)\d+', r'\1ID', out)
            clean = lambda text: (text.replace(str(work), 'D').replace(str(Path(BIN) / 'pg_resetwal'), 'pg_resetwal')
                                  .replace(launcher('pg_resetwal'), 'pg_resetwal'))
            if native:
                assert tree_state(work) == before, ('the native port must never write', case)
            results.append((code, clean(out), clean(err)))
        if results[0] != results[1]:
            different.append((case, results))
    assert not different, different[:2]


def test_native_pg_resetwal_refuses_a_real_reset_and_leaves_the_cluster_alone(reset_clusters, tmp_path):
    for variant, arguments in (('base', []), ('unclean', ['-f']), ('base', ['-f'])):
        work = tmp_path / ('r-' + variant + ''.join(arguments))
        shutil.copytree(reset_clusters[variant], work)
        before = tree_state(work)
        code, out, err = run('pg_resetwal', *arguments, work, native=True)
        assert code == 1 and 'only previews a reset' in err and 'vendor pg_resetwal' in err, (variant, arguments, err)
        assert tree_state(work) == before
    # the vendor tool, by contrast, really resets a clean cluster
    work = tmp_path / 'vendor-reset'
    shutil.copytree(reset_clusters['base'], work)
    before = tree_state(work)
    assert run('pg_resetwal', work)[0] == 0
    assert tree_state(work) != before


def test_a_real_wal_reset_is_bound_to_the_vendor_tool_and_a_preview_to_the_native_one(tmp_path):
    from pgadmin.cdeadmin.providers.postgresql.continuity import ContinuityError
    from pgadmin.cdeadmin.providers.postgresql.host_tools import HostTools, OPERATIONS
    from pgadmin.cdeadmin.providers.postgresql.native_tools import resolve_paths
    paths = resolve_paths(OPERATIONS.values(), BIN, 'native')
    vendor = resolve_paths(OPERATIONS.values(), BIN, 'vendor')
    tools = HostTools(paths, vendor)
    assert tools.paths['pg_resetwal'] == launcher('pg_resetwal')
    assert tools.bind('host_pg_resetwal', {'dry_run': True}) is tools
    assert tools.bind('host_pg_controldata', {}) is tools
    bound = tools.bind('host_pg_resetwal', {'dry_run': False})
    assert bound.paths['pg_resetwal'] == vendor['pg_resetwal'] and bound.paths['pg_controldata'] == paths['pg_controldata']
    with pytest.raises(ContinuityError, match='needs the vendor pg_resetwal'):
        HostTools(paths).bind('host_pg_resetwal', {'dry_run': False})
