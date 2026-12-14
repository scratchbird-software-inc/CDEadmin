"""UT-03 verification suite: Firebird lock table decoded natively (docs/UT-03_FIREBIRD_LOCK_TABLE_NATIVE.md)."""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import uuid

import pytest

from pgadmin.cdeadmin.providers.firebird import lock_print as lp
from pgadmin.cdeadmin.providers.firebird import lock_table as lt
from pgadmin.cdeadmin.providers.firebird.host_runtime_grant import current_boot_id

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / '.devstate/firebird-runtime/5.0.4'
UTILITY = RUNTIME / 'bin/fb_lock_print'
needs_runtime = pytest.mark.skipif(
    not (UTILITY.is_file() and (RUNTIME / 'lib/libfbclient.so.5.0.4').is_file()),
    reason='Firebird 5.0.4 runtime with fb_lock_print not present: not run')

HOLDER = r'''
import sys, time, threading, os
from pathlib import Path
import firebird.driver as fb
rt, db, seconds = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3])
fb.driver_config.fb_client_library.value = str(rt / 'lib/libfbclient.so.5.0.4')
cfg = fb.driver_config.register_database('h')
cfg.database.value = db
cfg.config.value = 'ServerMode = SuperClassic\nProviders = Engine13'
if not os.path.exists(db):
    c = fb.create_database('h', user='SYSDBA')
    c.execute_immediate('create table t(id int primary key, v int)'); c.commit()
    c.execute_immediate('insert into t values(1,1)'); c.commit(); c.close()
c1 = fb.connect('h', user='SYSDBA'); c2 = fb.connect('h', user='SYSDBA')
t1 = c1.transaction_manager(); t1.begin(); t1.cursor().execute('update t set v=2 where id=1')
def waiter():
    t2 = c2.transaction_manager(default_tpb=fb.TPB(lock_timeout=60).get_buffer()); t2.begin()
    try: t2.cursor().execute('update t set v=3 where id=1')
    except Exception: pass
th = threading.Thread(target=waiter); th.start()
print('ready', flush=True)
time.sleep(seconds)
t1.rollback(); th.join()
'''

BUSY = r'''
import sys, time, os
from pathlib import Path
import firebird.driver as fb
rt, db, seconds = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3])
fb.driver_config.fb_client_library.value = str(rt / 'lib/libfbclient.so.5.0.4')
cfg = fb.driver_config.register_database('b')
cfg.database.value = db
cfg.config.value = 'ServerMode = SuperClassic\nProviders = Engine13'
c = fb.create_database('b', user='SYSDBA')
c.execute_immediate('create table t(id int primary key, v int)'); c.commit()
print('ready', flush=True)
end = time.time() + seconds; i = 0
while time.time() < end:
    i += 1
    c.execute_immediate(f'insert into t values({i}, {i})'); c.commit()
c.close()
'''


def start_engine_process(script, tmp, name, seconds, lock_dir):
    path = tmp / f'{name}.py'
    path.write_text(script)
    db = tmp / f'{name}.fdb'
    env = dict(os.environ, FIREBIRD=str(RUNTIME), FIREBIRD_LOCK=str(lock_dir),
               LD_LIBRARY_PATH=str(RUNTIME / 'lib'))
    proc = subprocess.Popen([sys.executable, str(path), str(RUNTIME), str(db), str(seconds)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    line = proc.stdout.readline()
    assert line.strip() == 'ready', line
    time.sleep(1.5)
    return proc, db


@pytest.fixture(scope='module')
def live(tmp_path_factory):
    if not UTILITY.is_file():
        pytest.skip('Firebird 5.0.4 runtime not present: not run')
    tmp = tmp_path_factory.mktemp('lockt')
    lock_dir = tmp / 'lock'
    lock_dir.mkdir()
    proc, db = start_engine_process(HOLDER, tmp, 'hold', 240, lock_dir)
    yield {'lock': str(lock_dir), 'db': str(db), 'tmp': tmp}
    proc.kill()
    proc.wait()


# ---- oracle: the vendor utility, used only here ----------------------------

def run_utility(live, *flags):
    env = dict(os.environ, FIREBIRD=str(RUNTIME), FIREBIRD_LOCK=live['lock'], LD_LIBRARY_PATH=str(RUNTIME / 'lib'))
    return subprocess.run([str(UTILITY), '-d', live['db'], *flags], env=env, capture_output=True, text=True).stdout


def parse_utility(text):
    header = {}
    for key, pat in {
            'version': r'Version:\s*(\d+)', 'creation_timestamp': r'Creation timestamp:\s*([^\r\n]+)',
            'active_owner': r'Active owner:\s*(\d+)', 'length_bytes': r'Length:\s*(\d+)', 'used_bytes': r'Used:\s*(\d+)',
            'enqueues': r'Enqs:\s*(\d+)', 'converts': r'Converts:\s*(\d+)', 'rejects': r'Rejects:\s*(\d+)',
            'blocks': r'Blocks:\s*(\d+)', 'deadlock_scans': r'Deadlock scans:\s*(\d+)', 'deadlocks': r'Deadlocks:\s*(\d+)',
            'scan_interval': r'Scan interval:\s*(\d+)', 'acquires': r'Acquires:\s*(\d+)',
            'acquire_blocks': r'Acquire blocks:\s*(\d+)', 'spin_count': r'Spin count:\s*(\d+)',
            'mutex_wait_percent': r'Mutex wait:\s*([0-9.]+)%', 'hash_slots': r'Hash slots:\s*(\d+)',
            'owners_count': r'Owners\s*\((\d+)\):'}.items():
        m = re.search(pat, text)
        header[key] = (m.group(1).strip() if key == 'creation_timestamp'
                       else float(m.group(1)) if key == 'mutex_wait_percent' else int(m.group(1)))
    blocks = re.split(r'\n(?=[A-Z_]+ BLOCK\b)', text)
    owners, locks, requests, waits = {}, {}, {}, {}
    for blk in blocks:
        if blk.startswith('OWNER BLOCK'):
            off = int(re.match(r'OWNER BLOCK\s+(\d+)', blk).group(1))
            oid = re.search(r'Owner id:\s*(\d+),\s*Type:\s*(\d+)', blk)
            pid = re.search(r'Process id:\s*(\d+)\s*\(([^)]+)\),\s*Thread id:\s*(\d+)', blk)
            owners[off] = {
                'owner_id': oid.group(1), 'owner_type': int(oid.group(2)), 'pid': int(pid.group(1)),
                'process_state': pid.group(2), 'thread_id': int(pid.group(3)),
                'flags': re.search(r'Flags:\s*(0x[0-9A-Fa-f]+)', blk).group(1),
                'requests_count': int((re.search(r'Requests\s*\((\d+)\)', blk) or [0, 0])[1]),
                'pending_count': int((re.search(r'Pending\s*\((\d+)\)', blk) or [0, 0])[1])}
            lines = blk.splitlines()
            at = next((i for i, ln in enumerate(lines) if re.match(rf'^ +{off} waits on', ln)), None)
            found = []
            if at is not None:
                inner = len(lines[at]) - len(lines[at].lstrip()) + 4
                for ln in lines[at + 1:]:
                    m = re.match(rf'^ {{{inner}}}(\d+) waits on', ln)
                    if m:
                        found.append(int(m.group(1)))
                    elif ln.strip():
                        break
            waits[off] = sorted(set(found))
        elif blk.startswith('LOCK BLOCK'):
            off = int(re.match(r'LOCK BLOCK\s+(\d+)', blk).group(1))
            meta = re.search(r'Series:\s*(\d+),\s*State:\s*(\d+),\s*Size:\s*(\d+),\s*Length:\s*(\d+),\s*Data:\s*(-?\d+)', blk)
            key = re.search(r'Key:\s*(<none>|[^,\r\n]*?),?\s*(?:Flags:\s*(0x[0-9A-Fa-f]+),\s*Pending request count:\s*(\d+))', blk)
            reqs = [{'request_offset': int(a), 'owner_offset': int(b), 'granted_state': int(c),
                     'requested_state': int(d), 'flags': e}
                    for a, b, c, d, e in re.findall(
                        r'Request\s+(\d+),\s*Owner:\s*(\d+),\s*State:\s*(\d+)\s*\((\d+)\),\s*Flags:\s*(0x[0-9A-Fa-f]+)', blk)]
            locks[off] = {'series': int(meta.group(1)), 'state': int(meta.group(2)), 'size': int(meta.group(3)),
                          'key_length': int(meta.group(4)), 'key': key.group(1).strip().rstrip(','),
                          'flags': key.group(2), 'pending_request_count': int(key.group(3)), 'requests': reqs}
        elif blk.startswith('REQUEST BLOCK'):
            off = int(re.match(r'REQUEST BLOCK\s+(\d+)', blk).group(1))
            m = re.search(r'Owner:\s*(\d+),\s*Lock:\s*(\d+),\s*State:\s*(\d+),\s*Mode:\s*(\d+),\s*Flags:\s*(0x[0-9A-Fa-f]+)', blk)
            requests[off] = {'owner_offset': int(m.group(1)), 'lock_offset': int(m.group(2)),
                             'state': int(m.group(3)), 'mode': int(m.group(4)), 'flags': m.group(5)}
    return header, owners, locks, requests, waits


FULL = {'owners': True, 'locks': True, 'requests': True}


@pytest.fixture(scope='module')
def pair(live):
    """Native decode and utility output taken back to back on the idle table."""
    text = run_utility(live, '-c', '-o', '-l', '-r', '-w')
    mine = lt.decode_table(live['lock'], live['db'], FULL, include_raw_keys=True)
    return mine, parse_utility(text)


# G1
@needs_runtime
def test_header_matches_utility(pair):
    mine, (header, *_rest) = pair
    assert mine['lock_table_state'] == 'active' and mine['engine'] == 'native'
    assert mine['header'] == header


# G2
@needs_runtime
def test_owners_match_utility(pair):
    mine, (_h, owners, _l, _r, _w) = pair
    got = {o['offset']: {k: v for k, v in o.items() if k not in ('offset', 'waits_on_offsets', 'is_waiting')}
           for o in mine['owners']}
    assert got == owners
    assert len(owners) >= 3 and all(o['process_state'] == 'Alive' for o in owners.values())


# G3
@needs_runtime
def test_locks_match_utility(pair):
    mine, (_h, _o, locks, _r, _w) = pair
    got = {x['offset']: x for x in mine['locks']}
    assert set(got) == set(locks) and len(locks) > 50
    different_keys = []
    for off, ref in locks.items():
        mine_lock = got[off]
        for field in ('series', 'state', 'size', 'key_length', 'flags', 'pending_request_count'):
            assert mine_lock[field] == ref[field], (off, field)
        assert mine_lock['requests'] == ref['requests'], off
        if mine_lock['key'] != ref['key']:
            different_keys.append((ref['series'], ref['key'], mine_lock['key']))
    # fb_lock_print carries a stale copy of the engine's lock series numbers; its key text is
    # correct for series 1-22 and 30 only. Anything else is allowed to differ, and nothing else.
    assert all(series > 22 and series != 30 for series, *_ in different_keys), different_keys
    assert len(different_keys) < len(locks) // 2


# G4
@needs_runtime
def test_requests_match_utility(pair):
    mine, (_h, _o, _l, requests, _w) = pair
    got = {r['offset']: {k: v for k, v in r.items() if k not in ('offset', 'ast_pointers_redacted')}
           for r in mine['requests']}
    assert got == requests and len(requests) > 100


# G5
@needs_runtime
def test_waiting_owner(pair):
    mine, (_h, _o, _l, _r, waits) = pair
    waiting = [o for o in mine['owners'] if o['is_waiting']]
    assert len(waiting) == 1 and waiting[0]['pending_count'] == 1
    holder = waiting[0]['waits_on_offsets']
    assert len(holder) == 1
    assert waits[waiting[0]['offset']] == holder
    others = [o for o in mine['owners'] if not o['is_waiting']]
    assert all(o['waits_on_offsets'] == [] for o in others)


# G6
@needs_runtime
def test_redaction(live):
    redacted = lt.decode_table(live['lock'], live['db'], FULL)
    assert redacted['locks'] and all(x['key'] == '[redacted]' and x['key_redacted'] for x in redacted['locks'])
    raw = lt.decode_table(live['lock'], live['db'], FULL, include_raw_keys=True)
    assert any(x['key'] != '[redacted]' for x in raw['locks']) and not any(x['key_redacted'] for x in raw['locks'])
    for result in (redacted, raw):
        text = json.dumps(result)
        assert 'lrq_ast' not in text and all(r['ast_pointers_redacted'] for r in result['requests'])
        assert not any('ast' in k for r in result['requests'] for k in r if k != 'ast_pointers_redacted')
    pending = lt.decode_table(live['lock'], live['db'], {'owners': True, 'locks': True, 'pending_only': True})
    assert len(pending['owners']) == 1 and all(x['pending_request_count'] for x in pending['locks'])
    series = lt.decode_table(live['lock'], live['db'], {'series': 4})
    assert series['locks'] and {x['series'] for x in series['locks']} == {4} and series['owners'] == []


# G7
@needs_runtime
def test_read_only(live):
    source = Path(lt.__file__).read_text()
    for forbidden in ('PROT_WRITE', 'O_RDWR', 'O_WRONLY', "'wb'", "'r+b'", "'ab'", 'pthread', 'flock', 'lockf'):
        assert forbidden not in source, forbidden
    path = Path(live['lock']) / lt.lock_file_name(live['db'])
    before = lt.read_snapshot(live['lock'], live['db'])[0]
    stamp = path.stat().st_mtime_ns
    for _ in range(5):
        lt.decode_table(live['lock'], live['db'], FULL, include_raw_keys=True)
    after = lt.read_snapshot(live['lock'], live['db'])[0]
    off = lt._field_offset(lt._Lhb, 'lhb_acquires')
    assert before[off:off + 8] == after[off:off + 8], 'a decode took the table mutex'
    assert before == after and path.stat().st_mtime_ns == stamp


# G8
@needs_runtime
def test_refusals(live, tmp_path):
    good, _ok = lt.read_snapshot(live['lock'], live['db'])
    dummy_db = tmp_path / 'd.fdb'
    dummy_db.write_bytes(b'x')
    lock_dir = tmp_path / 'lk'
    lock_dir.mkdir()
    target = lock_dir / lt.lock_file_name(dummy_db)

    def state(data):
        target.write_bytes(data)
        out = lt.decode_table(str(lock_dir), str(dummy_db), FULL)
        return out['lock_table_state'], out.get('reason', '')
    assert lt.decode_table(str(lock_dir), str(dummy_db), FULL)['lock_table_state'] == 'unmapped_no_active_attachments'
    assert state(b'') == ('unmapped_no_active_attachments', '')
    assert state(good)[0] == 'active'

    def mutate(offset, fmt, value):
        data = bytearray(good)
        struct.pack_into(fmt, data, offset, value)
        return bytes(data)
    cases = {
        'header version': mutate(2, '<H', 3),
        'table version': mutate(4, '<H', 146),
        'deleted': mutate(6, '<H', 1),
        'block type': mutate(lt._field_offset(lt._Lhb, 'lhb_type'), '<H', 9),
        'owners offset outside': mutate(lt._field_offset(lt._Lhb, 'lhb_owners'), '<i', len(good) + 5000),
        'owners offset negative': mutate(lt._field_offset(lt._Lhb, 'lhb_owners'), '<i', -4),
        'truncated header': good[:100],
        'truncated half': good[:len(good) // 2],
        'random': os.urandom(len(good)),
        'zeros': bytes(len(good)),
    }
    for name, data in cases.items():
        outcome = state(data)
        assert outcome[0] == 'unreadable' and outcome[1], (name, outcome)
    # a queue that never returns to its head
    data = bytearray(good)
    first = struct.unpack_from('<i', data, lt._field_offset(lt._Lhb, 'lhb_owners'))[0]
    struct.pack_into('<i', data, first, first)  # the first owner's queue node points to itself
    outcome = state(bytes(data))
    assert outcome[0] == 'unreadable' and 'does not end' in outcome[1]


# G9
@needs_runtime
def test_concurrent_writes(tmp_path):
    lock_dir = tmp_path / 'lock'
    lock_dir.mkdir()
    proc, db = start_engine_process(BUSY, tmp_path, 'busy', 12, lock_dir)
    try:
        outcomes = []
        end = time.time() + 6
        while time.time() < end:
            out = lt.decode_table(str(lock_dir), str(db), FULL)
            outcomes.append((out['lock_table_state'], out['consistent']))
        assert outcomes and {s for s, _c in outcomes} <= {'active', 'unreadable'}
        assert any(s == 'active' for s, _c in outcomes)
        assert all(not (s == 'unreadable' and c) for s, c in outcomes)
    finally:
        proc.kill()
        proc.wait()


# G10
@needs_runtime
def test_discovery(live, tmp_path):
    name = lt.lock_file_name(live['db'])
    assert re.fullmatch(r'fb_lock_[0-9a-f]{32}', name)
    assert (Path(live['lock']) / name).is_file()
    info = os.stat(live['db'])
    assert name == 'fb_lock_' + struct.pack('<QQ', info.st_dev, info.st_ino).hex()
    other = tmp_path / 'no_attachment.fdb'
    other.write_bytes(b'x')
    out = lt.decode_table(live['lock'], str(other), FULL)
    assert out['lock_table_state'] == 'unmapped_no_active_attachments' and out['header'] is None


def host_scope(live, runtime=None):
    st = os.stat(live['db'])
    return {'attachment_mode': 'embedded', 'platform': 'linux', 'boot_id': current_boot_id(), 'hostname': 'local',
            'engine_version': '5.0.4', 'firebird_runtime_root': str(runtime or RUNTIME),
            'firebird_lock_directory': live['lock'], 'database': live['db'],
            'database_identity': {'device': str(st.st_dev), 'inode': str(st.st_ino)}, 'grant_manifest_sha256': None}


# G11
@needs_runtime
def test_execute_without_binary(live, tmp_path, monkeypatch):
    bare = tmp_path / 'rt'
    (bare / 'bin').mkdir(parents=True)  # a runtime with no fb_lock_print
    real_popen = subprocess.Popen

    def refuse(*a, **k):
        raise AssertionError('external process started')
    monkeypatch.setattr(subprocess, 'Popen', refuse)
    monkeypatch.setattr(subprocess, 'run', refuse)
    opts = lp.normalize_options({'owners': True, 'locks': True, 'requests': True})
    res = lp.execute_lock_print(host_scope(live, bare), opts)
    assert res['state'] == 'completed' and res['native_dispatched'] is True
    assert {'state', 'native_dispatched', 'timed_out', 'started_at', 'completed_at', 'source_authority',
            'published_as_default_metric', 'output_truncated', 'parsed'} <= set(res)
    assert res['parsed']['lock_table_state'] == 'active' and res['parsed']['header']['version'] == 147
    assert all(x['key'] == '[redacted]' for x in res['parsed']['locks'])
    # the host identity checks still hold
    bad = dict(host_scope(live, bare), boot_id='other')
    assert lp.execute_lock_print(bad, opts)['state'] == 'rejected'
    # a decode that never finishes is reported as timed out and does not hang the caller
    monkeypatch.setattr(lt, 'decode_table', lambda *a, **k: time.sleep(5))
    slow = lp.normalize_options({'owners': True, 'timeout_seconds': 1})
    started = time.monotonic()
    out = lp.execute_lock_print(host_scope(live, bare), slow)
    assert out['state'] == 'timed_out' and time.monotonic() - started < 3
    monkeypatch.undo()
    inter = lp.normalize_options({'interactive_seconds': 2, 'interactive_interval': 1, 'interactive_counters': 'ao'})
    res = lp.execute_lock_print(host_scope(live, bare), inter)
    assert res['state'] == 'completed' and res['parsed']['lock_table_state'] == 'interactive_sampled'
    assert len(res['parsed']['interactive_samples']) == 2
    assert real_popen is subprocess.Popen


# G12
def test_rates_arithmetic():
    names = ['acquires', 'acquire_blocks', 'acquire_retries', 'retry_success', 'enqs', 'converts', 'downgrades',
             'deqs', 'read_data', 'write_data', 'query_data', 'op_database', 'op_relation', 'op_bdb', 'op_tra',
             'op_rel_exist', 'op_idx_exist', 'op_misc', 'waits', 'denies', 'timeouts', 'blocks', 'wakeups',
             'scans', 'deadlocks']
    before = {n: 100 for n in names}
    after = {n: 100 + 7 * (i + 1) for i, n in enumerate(names)}
    out = lt.rates(before, after, 3, 'aotw')
    assert out['acquire/s'] == 7 // 3 and out['acqwait/s'] == 14 // 3
    assert out['%acqwait'] == (100 * 14) // 7 and out['enqueue/s'] == 35 // 3 and out['misclop/s'] == 126 // 3
    assert set(out) == {c for g in lt.COLUMN_GROUPS.values() for c in g}
    assert lt.rates(before, after, 1, 'a').keys() == set(lt.COLUMN_GROUPS['a'])
    same = lt.rates(before, before, 2, 'a')
    assert same['%acqwait'] == 0


@needs_runtime
def test_sampler_samples_and_average(live):
    sampler = lt.LockSampler(live['lock'], live['db'], 1, 3, 'ao').start()
    assert sampler.join(10)
    res = sampler.result()
    assert res['lock_table_state'] == 'interactive_sampled' and len(res['interactive_samples']) == 3
    wanted = set(lt.COLUMN_GROUPS['a']) | set(lt.COLUMN_GROUPS['o'])
    assert all(set(s['metrics']) == wanted and re.fullmatch(r'\d\d:\d\d:\d\d', s['time']) for s in res['interactive_samples'])
    assert set(res['interactive_average']) == wanted


@needs_runtime
def test_sampler_cancel_and_vanishing_table(live, tmp_path):
    sampler = lt.LockSampler(live['lock'], live['db'], 1, 60, 'a').start()
    time.sleep(1.2)
    started = time.monotonic()
    sampler.cancel()
    assert sampler.join(1.5) and time.monotonic() - started < 1.5
    res = sampler.result()
    assert res['lock_table_state'] == 'cancelled' and len(res['interactive_samples']) >= 1
    # the table disappears mid-run
    dummy = tmp_path / 'v.fdb'
    dummy.write_bytes(b'x')
    lock_dir = tmp_path / 'vlock'
    lock_dir.mkdir()
    copy, _ok = lt.read_snapshot(live['lock'], live['db'])
    path = lock_dir / lt.lock_file_name(dummy)
    path.write_bytes(copy)
    sampler = lt.LockSampler(str(lock_dir), str(dummy), 1, 10, 'a').start()
    time.sleep(1.5)
    path.unlink()
    assert sampler.join(4)
    res = sampler.result()
    assert res['lock_table_state'] == 'interactive_sampled' and res.get('reason') == 'Lock table is empty'


@needs_runtime
def test_sampler_does_not_block_other_work(live):
    started = time.monotonic()
    samplers = [lt.LockSampler(live['lock'], live['db'], 1, 3, 'aotw').start() for _ in range(2)]
    errors, decoded, finished = [], [], [0.0, 0.0]

    def watch(index):
        samplers[index].join(60)
        finished[index] = time.monotonic()
    watchers = [threading.Thread(target=watch, args=(i,)) for i in range(2)]
    for w in watchers:
        w.start()

    def decode_loop():
        try:
            for _ in range(20):
                out = lt.decode_table(live['lock'], live['db'], FULL)
                decoded.append(out['lock_table_state'])
        except Exception as exc:
            errors.append(exc)
    threads = [threading.Thread(target=decode_loop) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not errors and decoded.count('active') == 16 * 20
    for w in watchers:
        w.join(60)
    for s in samplers:
        assert s.join(30)
    # Two 3 s samplers that ran together finish together; one after the other, about 3 s apart. The finish
    # times are compared (not the total run time) so that a busy host does not decide the outcome.
    assert abs(finished[0] - finished[1]) < 2.0, finished
    assert max(finished) - started < 30
    assert all(len(s.result()['interactive_samples']) == 3 for s in samplers)


# G13
def test_sampler_state_guarded():
    tree = ast.parse(Path(lt.__file__).read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'LockSampler')
    shared = {'_samples', '_average', '_state', '_reason'}
    for method in (m for m in cls.body if isinstance(m, ast.FunctionDef) and m.name != '__init__'):
        guarded = set()
        for node in ast.walk(method):
            if isinstance(node, ast.With) and any(
                    isinstance(i.context_expr, ast.Attribute) and i.context_expr.attr == '_lock' for i in node.items):
                guarded.update(id(n) for n in ast.walk(node))
        for node in ast.walk(method):
            if isinstance(node, ast.Attribute) and node.attr in shared and isinstance(node.value, ast.Name) \
                    and node.value.id == 'self':
                assert id(node) in guarded, f'{method.name}: unguarded self.{node.attr} (line {node.lineno})'
