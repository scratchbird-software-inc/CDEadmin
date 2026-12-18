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
        if ('-q' in mode or '--quiet' in mode) and vendor != native:
            # PostgreSQL 18.3's pg_walsummary printed the ': limit N' lines even under --quiet; later minors (18.7
            # checked 2026-12-17) are silent. Native follows the current minor. Accept the older oracle only when it
            # shows exactly that defect (limit lines and nothing else), never a different difference.
            assert native == (0, '', ''), mode
            assert vendor[0] == 0 and vendor[2] == '' and vendor[1], mode
            assert all(': limit ' in line for line in vendor[1].splitlines()), mode
            continue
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


# -- pgbench ------------------------------------------------------------------------------------------------
@pytest.fixture(scope='module')
def pgbench_server(tmp_path_factory):
    """A trust-authentication server that logs every statement, with three empty databases."""
    psycopg = pytest.importorskip('psycopg')
    root = tmp_path_factory.mktemp('native-pgbench')
    path = root / 'c'
    subprocess.run([str(Path(BIN) / 'initdb'), '-D', str(path), '--auth=trust', '--no-locale', '--encoding=UTF8'],
                   check=True, capture_output=True, timeout=120)
    port = free_port()
    with open(path / 'postgresql.conf', 'a') as conf:
        conf.write("fsync = off\nlisten_addresses = '127.0.0.1'\nport = %d\nunix_socket_directories = '%s'\n"
                   "log_statement = 'all'\nlogging_collector = off\n" % (port, root))
    pg_ctl = str(Path(BIN) / 'pg_ctl')
    user = os.environ.get('USER') or subprocess.run(['whoami'], capture_output=True, text=True).stdout.strip()
    subprocess.run([pg_ctl, '-D', str(path), '-l', str(root / 'log'), '-w', 'start'], check=True, capture_output=True,
                   timeout=60)
    try:
        def connect(dbname):
            return psycopg.connect(host='127.0.0.1', port=port, dbname=dbname, user=user, autocommit=True)
        with connect('postgres') as c:
            for name in ('native', 'vendor', 'work'):
                c.execute('CREATE DATABASE %s' % name)
        yield SimpleNamespace(port=port, user=user, connect=connect, log=root / 'log')
    finally:
        subprocess.run([pg_ctl, '-D', str(path), '-m', 'fast', '-w', 'stop'], capture_output=True, timeout=60)


def pgb(server, database, *arguments, native=True, **kwargs):
    base = ['-h', '127.0.0.1', '-p', str(server.port), '-U', server.user, '-d', database]
    return run('pgbench', *base, *arguments, native=native, **kwargs)


TIMING = re.compile(r'^(latency average|initial connection time|tps) = .*$\n?', re.M)


def pgb_normal(text):
    text = TIMING.sub('', text)
    text = re.sub(r'^pgbench \(.*\)$', 'pgbench (VERSION)', text, flags=re.M)
    text = re.sub(r'\d+\.\d+ s', 'N s', text)
    text = re.sub(r'(?m)^(?:[^\n]*/)?pgbench: ', 'pgbench: ', text)
    # 18.3 spells the option '-c/--clients' in this message, 18.6 '-c/--client' (the real long option); the native port follows 18.6.
    text = text.replace('-c/--clients must', '-c/--client must')
    return text


def describe_pgbench(server, database):
    """Everything the initialization steps decide, read back from the catalogs."""
    with server.connect(database) as c:
        tables = c.execute(
            "SELECT c.relname, c.relpersistence, coalesce(c.reloptions::text, ''), "
            "(SELECT string_agg(a.attname || ':' || format_type(a.atttypid, a.atttypmod) || ':' || a.attnotnull, ',' "
            "ORDER BY a.attnum) FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped) "
            "FROM pg_class c WHERE c.relname LIKE 'pgbench_%' AND c.relkind = 'r' ORDER BY 1").fetchall()
        constraints = c.execute(
            "SELECT conrelid::regclass::text, conname, contype FROM pg_constraint WHERE conrelid::regclass::text "
            "LIKE 'pgbench_%' ORDER BY 1, 2").fetchall()
        counts = [c.execute('SELECT count(*) FROM %s' % t[0]).fetchone()[0] for t in tables]
        sums = c.execute("SELECT (SELECT coalesce(sum(abalance), 0) FROM pgbench_accounts), "
                         "(SELECT coalesce(sum(tbalance), 0) FROM pgbench_tellers), "
                         "(SELECT coalesce(sum(bbalance), 0) FROM pgbench_branches)").fetchone() if tables else None
        rows = c.execute("SELECT md5(string_agg(t::text, ',' ORDER BY aid)) FROM pgbench_accounts t").fetchone() \
            if tables else None
    return tables, constraints, counts, sums, rows


PGBENCH_INIT_CASES = ['-i', '-i -s 2', '-i -n', '-i -I dt', '-i -I dtG', '-i -I dtGp', '-i -I dtgvpf', '-i --foreign-keys',
                      '-i --unlogged-tables', '-i -F 50', '-i -q', '-i -I d', '-i -I "d t g"']


def test_pgbench_initialization_builds_the_same_tables_and_rows_as_the_original(pgbench_server):
    import shlex
    different = []
    for case in PGBENCH_INIT_CASES:
        arguments = shlex.split(case)
        results = {}
        for native, database in ((False, 'vendor'), (True, 'native')):
            for other in ('native', 'vendor'):
                with pgbench_server.connect(other) as c:
                    c.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public')
            code, out, err = pgb(pgbench_server, database, *arguments, native=native)
            results[native] = (code, pgb_normal(out), pgb_normal(err), describe_pgbench(pgbench_server, database))
        if results[False] != results[True]:
            different.append((case, [(a, b) for a, b in zip(results[False], results[True]) if a != b]))
    assert not different, different[:1]


def test_pgbench_initialization_reports_bad_steps_and_options_in_the_same_words(pgbench_server):
    different = []
    for case in (['-i', '-I', 'xyz'], ['-i', '-I', ''], ['-i', '-S'], ['-i', '-t', '5'], ['-i', '-F', '5'],
                 ['-i', '-s', '0'], ['-i', '-s', 'x'], ['-F', '50'], ['-i', 'one', 'two']):
        vendor = pgb(pgbench_server, 'vendor', *case, native=False)
        native = pgb(pgbench_server, 'native', *case)
        if tuple(map(pgb_normal, vendor[1:])) != tuple(map(pgb_normal, native[1:])) or vendor[0] != native[0]:
            different.append((case, vendor, native))
    assert not different, different[:1]


@pytest.mark.parametrize('script', ['tpcb-like', 'simple-update', 'select-only'])
@pytest.mark.parametrize('mode', ['simple', 'extended', 'prepared'])
def test_pgbench_runs_every_built_in_scenario_and_protocol_like_the_original(pgbench_server, script, mode):
    server = pgbench_server
    clients, each = 3, 20
    arguments = ['-c', str(clients), '-j', '2', '-t', str(each), '-b', script, '-M', mode]
    code, _, err = pgb(server, 'work', '-i', '-s', '2', '-q')
    assert code == 0, err
    vendor = pgb(server, 'work', *arguments, native=False)
    native = pgb(server, 'work', *arguments)
    assert vendor[0] == native[0] == 0, (vendor, native)
    assert pgb_normal(vendor[1]) == pgb_normal(native[1]), (vendor[1], native[1])
    assert pgb_normal(vendor[2]) == pgb_normal(native[2]), (vendor[2], native[2])
    assert 'number of transactions actually processed: %d/%d' % (clients * each, clients * each) in native[1]


@pytest.mark.parametrize('script', ['tpcb-like', 'simple-update', 'select-only'])
@pytest.mark.parametrize('mode', ['simple', 'extended', 'prepared'])
def test_pgbench_native_run_does_exactly_the_work_of_its_scenario_over_its_protocol(pgbench_server, script, mode):
    server = pgbench_server
    clients, each = 3, 20
    code, _, err = pgb(server, 'work', '-i', '-s', '2', '-q')
    assert code == 0, err
    log_before = server.log.stat().st_size
    code, out, err = pgb(server, 'work', '-c', str(clients), '-j', '2', '-t', str(each), '-b', script, '-M', mode)
    assert code == 0, err
    done = clients * each
    with server.connect('work') as c:
        accounts, tellers, branches = c.execute(
            "SELECT (SELECT coalesce(sum(abalance), 0) FROM pgbench_accounts), "
            "(SELECT coalesce(sum(tbalance), 0) FROM pgbench_tellers), "
            "(SELECT coalesce(sum(bbalance), 0) FROM pgbench_branches)").fetchone()
        history, deltas = c.execute('SELECT count(*), coalesce(sum(delta), 0) FROM pgbench_history').fetchone()
        ids = c.execute('SELECT count(*) FROM pgbench_history WHERE aid BETWEEN 1 AND 200000 AND tid BETWEEN 1 AND 20 '
                        'AND bid BETWEEN 1 AND 2').fetchone()[0]
    if script == 'tpcb-like':      # every transaction moves one delta through the account, teller and branch
        assert (history, ids) == (done, done) and accounts == tellers == branches == deltas
    elif script == 'simple-update':   # accounts and history only
        assert (history, ids) == (done, done) and accounts == deltas and tellers == branches == 0
    else:                           # reads change nothing
        assert (history, accounts, tellers, branches) == (0, 0, 0, 0)
    log = server.log.read_bytes()[log_before:].decode('utf-8', 'replace')
    reads = 'SELECT abalance FROM pgbench_accounts WHERE aid = '
    if mode == 'simple':
        assert len(re.findall(r'statement: ' + reads + r'\d+', log)) == done
    elif mode == 'extended':
        assert len(re.findall(r'execute <unnamed>: ' + reads + r'\$1', log)) == done
    else:     # one parse per client and statement, then only executes of the named statement
        assert len(re.findall(r'execute P\d+: ' + reads + r'\$1', log)) == done
        assert len(re.findall(r'parse P\d+|statement: SELECT abalance', log)) <= clients * 4


def test_pgbench_timed_run_reports_a_duration_and_a_positive_rate(pgbench_server):
    code, out, err = pgb(pgbench_server, 'work', '-i', '-q')
    assert code == 0, err
    code, out, err = pgb(pgbench_server, 'work', '-n', '-T', '2', '-c', '2', '-S')
    assert code == 0, err
    assert 'duration: 2 s\n' in out and re.search(r'number of transactions actually processed: [1-9]\d*\n', out)
    assert re.search(r'tps = [1-9][0-9.]* \(without initial connection time\)', out)
    assert 'number of failed transactions: 0 (0.000%)' in out


def test_pgbench_run_errors_read_like_the_original(pgbench_server):
    code, _, err = pgb(pgbench_server, 'work', '-i')
    assert code == 0, err
    with pgbench_server.connect('postgres') as c:
        c.execute('DROP DATABASE IF EXISTS bare')
        c.execute('CREATE DATABASE bare')
    different = []
    for database, case in (('work', ['-t', '5', '-T', '5']), ('work', ['-c', '0']), ('work', ['-M', 'bogus']),
                           ('work', ['-b', 'nosuch']), ('work', ['-b', 'list']), ('work', ['-t', 'x']),
                           ('work', ['-j', '0']), ('work', ['-s', '9', '-n', '-t', '1', '-c', '1']),
                           ('work', ['-I', 'dt', '-t', '1']), ('work', ['--show-script', 'select-only']),
                           ('work', ['--show-script', 'x']), ('work', ['-x']), ('work', ['--bogus']),
                           ('bare', ['-n', '-t', '1']), ('work', ['-c']), ('work', ['one', 'two']),
                           ('work', ['-b', 't', '-n', '-t', '2']),
                           ('work', ['-b', 's', '-t', '1'])):
        vendor = pgb(pgbench_server, database, *case, native=False)
        native = pgb(pgbench_server, database, *case)
        if (vendor[0], pgb_normal(vendor[1]), pgb_normal(vendor[2])) != (native[0], pgb_normal(native[1]),
                                                                          pgb_normal(native[2])):
            different.append((case, vendor, native))
    assert not different, different[:1]


def test_pgbench_refuses_what_it_does_not_port_by_name_and_changes_nothing(pgbench_server):
    code, _, err = pgb(pgbench_server, 'work', '-i')
    assert code == 0, err
    before = describe_pgbench(pgbench_server, 'work')
    for option, reason in ((['-f', 'x.sql'], 'custom script files'), (['-D', 'a=1'], 'script variables'),
                           (['-R', '10'], 'rate limiting'), (['-L', '5'], 'latency limits'),
                           (['-P', '1'], 'progress reports'), (['-l'], 'transaction logging'),
                           (['-r'], 'per-command reports'), (['-C'], 'connection per transaction'),
                           (['--tablespace=x'], 'tablespaces'), (['--partitions=2'], 'partitioning'),
                           (['--max-tries=3'], 'retries'), (['-b', 'select-only@2'], 'weights'),
                           (['-b', 'select-only', '-N'], 'one built-in script')):
        code, out, err = pgb(pgbench_server, 'work', '-n', '-t', '1', *option)
        assert code == 1 and 'native pgbench' in err and reason in err and not out.strip(), (option, out, err)
    assert describe_pgbench(pgbench_server, 'work') == before


def test_pgbench_a_missing_database_and_a_refused_connection_read_like_the_original(pgbench_server):
    different = []
    for arguments in (['-h', '127.0.0.1', '-p', str(pgbench_server.port), '-U', pgbench_server.user, 'nosuchdb'],
                      ['-h', '127.0.0.1', '-p', '1', '-U', pgbench_server.user, 'work'],
                      ['-i', '-h', '127.0.0.1', '-p', '1', '-U', pgbench_server.user, 'work']):
        vendor = run('pgbench', *arguments, native=False)
        native = run('pgbench', *arguments, native=True)
        if (vendor[0], pgb_normal(vendor[1]), pgb_normal(vendor[2])) != (native[0], pgb_normal(native[1]),
                                                                          pgb_normal(native[2])):
            different.append((arguments, vendor, native))
    assert not different, different[:1]


def test_the_wire_client_runs_extended_prepared_and_copy_statements(pgbench_server):
    sys.path.insert(0, str(bin_directory()))
    import pgnative_wire as wire
    connection = wire.Connection('127.0.0.1', pgbench_server.port, pgbench_server.user, 'work', 'wire-test')
    try:
        assert connection.query('CREATE TEMP TABLE w(a int, b text)').status == 'command'
        result = connection.copy_in('copy w from stdin', [b'1\tone\n2\t\\N\n', b'3\tthree\n'])
        assert result.tag == 'COPY 3'
        result = connection.query_params('SELECT a, b FROM w WHERE a >= $1 ORDER BY a', [2])
        assert result.status == 'tuples' and result.rows == [['2', None], ['3', 'three']]
        assert connection.prepare('p1', 'SELECT b FROM w WHERE a = $1').status != 'error'
        for key, expected in (('1', 'one'), ('3', 'three')):
            assert connection.query_prepared('p1', [key]).rows == [[expected]]
        # an error in the extended protocol leaves the session usable and says what libpq would
        failed = connection.query_params('SELECT $1::int', ['x'])
        assert failed.status == 'error' and failed.error_field('C') == '22P02'
        assert connection.error_message.startswith('ERROR:  invalid input syntax for type integer')
        assert connection.query('SELECT 1').rows == [['1']]
        failed = connection.copy_in('copy w from stdin', [b'bad\trow\n'])
        assert failed.status == 'error' and connection.query('SELECT count(*) FROM w').rows == [['3']]
    finally:
        connection.close()
