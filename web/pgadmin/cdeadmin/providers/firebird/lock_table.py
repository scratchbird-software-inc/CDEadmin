##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Native decoder for the Firebird 5.0.4 lock table (UT-03).

Replaces ``fb_lock_print``. Reads the shared-memory lock file read-only,
never takes the table's mutex, and works on a private copy that is checked
for consistency with the table's ``lhb_acquires`` counter. Layouts are those
of Firebird ``lock_proto.h`` (64-bit Linux, layout 19); see
docs/UT-03_FIREBIRD_LOCK_TABLE_NATIVE.md.

Thread safety: nothing here shares mutable state between callers except the
``LockSampler`` result, which is guarded by an explicit lock (the Python in
use is a free-threaded build with real threads).
"""

from __future__ import annotations

import ctypes
from datetime import datetime, timedelta
import errno
import mmap
import os
from pathlib import Path
import stat
import struct
import threading
import time

TABLE_VERSION = 128 | 19  # platform flag for 64-bit | layout version
HEADER_VERSION = 2
MAX_COPY_TRIES = 8
MAX_QUEUE_WALK = 1 << 20
MAX_TABLE_BYTES = 1 << 30

TYPE_LHB, TYPE_LRQ, TYPE_LBL, TYPE_OWN = 1, 2, 3, 6
LCK_MAX = 7
MAX_SERIES = 7

# Series numbers of the engine (src/jrd/lck.h), not the stale copy in the utility.
LCK_DATABASE, LCK_RELATION, LCK_BDB, LCK_TRA, LCK_REL_EXIST, LCK_IDX_EXIST, LCK_ATTACHMENT = 1, 2, 3, 4, 5, 6, 7
LCK_EXPRESSION, LCK_MONITOR, LCK_CANCEL, LCK_BTR_DONT_GC, LCK_REL_GC, LCK_RECORD_GC = 10, 19, 21, 22, 23, 30

# compatibility[requested][held] (lock.cpp)
COMPATIBILITY = (
    (1, 1, 1, 1, 1, 1, 1),
    (1, 1, 1, 1, 1, 1, 1),
    (1, 1, 1, 1, 1, 1, 0),
    (1, 1, 1, 1, 0, 0, 0),
    (1, 1, 1, 0, 1, 0, 0),
    (1, 1, 1, 0, 0, 0, 0),
    (1, 1, 0, 0, 0, 0, 0),
)

LRQ_PENDING = 2


class LockTableError(ValueError):
    """The lock table cannot be read; the message is safe to show."""


# ---- block layouts (natural alignment, little endian) -------------------

class _Srq(ctypes.Structure):
    _fields_ = [('forward', ctypes.c_int32), ('backward', ctypes.c_int32)]


class _MemoryHeader(ctypes.Structure):
    _fields_ = [('type', ctypes.c_uint16), ('header_version', ctypes.c_uint16),
                ('version', ctypes.c_uint16), ('flags', ctypes.c_uint16),
                ('ts_date', ctypes.c_int32), ('ts_time', ctypes.c_uint32),
                ('mutex', ctypes.c_uint8 * 64)]


class _Lhb(ctypes.Structure):
    _fields_ = [
        ('header', _MemoryHeader),
        ('lhb_type', ctypes.c_uint16), ('lhb_secondary', ctypes.c_int32),
        ('lhb_active_owner', ctypes.c_int32),
        ('lhb_owners', _Srq), ('lhb_processes', _Srq), ('lhb_free_processes', _Srq),
        ('lhb_free_owners', _Srq), ('lhb_free_locks', _Srq), ('lhb_free_requests', _Srq),
        ('lhb_length', ctypes.c_uint32), ('lhb_used', ctypes.c_uint32),
        ('lhb_hash_slots', ctypes.c_uint16), ('lhb_history', ctypes.c_int32),
        ('lhb_scan_interval', ctypes.c_uint32), ('lhb_acquire_spins', ctypes.c_uint32),
        ('lhb_acquires', ctypes.c_uint64), ('lhb_acquire_blocks', ctypes.c_uint64),
        ('lhb_acquire_retries', ctypes.c_uint64), ('lhb_retry_success', ctypes.c_uint64),
        ('lhb_enqs', ctypes.c_uint64), ('lhb_converts', ctypes.c_uint64),
        ('lhb_downgrades', ctypes.c_uint64), ('lhb_deqs', ctypes.c_uint64),
        ('lhb_read_data', ctypes.c_uint64), ('lhb_write_data', ctypes.c_uint64),
        ('lhb_query_data', ctypes.c_uint64),
        ('lhb_operations', ctypes.c_uint64 * MAX_SERIES),
        ('lhb_waits', ctypes.c_uint64), ('lhb_denies', ctypes.c_uint64),
        ('lhb_timeouts', ctypes.c_uint64), ('lhb_blocks', ctypes.c_uint64),
        ('lhb_wakeups', ctypes.c_uint64), ('lhb_scans', ctypes.c_uint64),
        ('lhb_deadlocks', ctypes.c_uint64),
        ('lhb_data', _Srq * MAX_SERIES),
        ('lhb_hash', _Srq * 1),
    ]


class _Event(ctypes.Structure):
    _fields_ = [('count', ctypes.c_int32), ('pid', ctypes.c_int32),
                ('mutex', ctypes.c_uint8 * 40), ('cond', ctypes.c_uint8 * 48)]


class _Own(ctypes.Structure):
    _fields_ = [
        ('own_type', ctypes.c_uint8), ('own_owner_type', ctypes.c_uint8), ('own_count', ctypes.c_int16),
        ('own_owner_id', ctypes.c_uint64),
        ('own_lhb_owners', _Srq), ('own_prc_owners', _Srq), ('own_requests', _Srq),
        ('own_blocks', _Srq), ('own_pending', _Srq),
        ('own_process', ctypes.c_int32), ('own_thread_id', ctypes.c_int32),
        ('own_acquire_time', ctypes.c_uint64), ('own_waits', ctypes.c_uint16),
        ('own_ast_count', ctypes.c_uint16), ('own_wakeup', _Event), ('own_flags', ctypes.c_uint16),
    ]


class _Prc(ctypes.Structure):
    _fields_ = [('prc_type', ctypes.c_uint8), ('prc_process_id', ctypes.c_int32),
                ('prc_lhb_processes', _Srq), ('prc_owners', _Srq),
                ('prc_blocking', _Event), ('prc_flags', ctypes.c_uint16)]


class _Lrq(ctypes.Structure):
    _fields_ = [
        ('lrq_type', ctypes.c_uint8), ('lrq_requested', ctypes.c_uint8), ('lrq_state', ctypes.c_uint8),
        ('lrq_flags', ctypes.c_uint16), ('lrq_owner', ctypes.c_int32), ('lrq_lock', ctypes.c_int32),
        ('lrq_data', ctypes.c_int64),
        ('lrq_own_requests', _Srq), ('lrq_lbl_requests', _Srq),
        ('lrq_own_blocks', _Srq), ('lrq_own_pending', _Srq),
        ('lrq_ast_routine', ctypes.c_uint64), ('lrq_ast_argument', ctypes.c_uint64),
    ]


class _Lbl(ctypes.Structure):
    _fields_ = [
        ('lbl_type', ctypes.c_uint8), ('lbl_state', ctypes.c_uint8),
        ('lbl_size', ctypes.c_uint8), ('lbl_length', ctypes.c_uint8),
        ('lbl_requests', _Srq), ('lbl_lhb_hash', _Srq), ('lbl_lhb_data', _Srq),
        ('lbl_data', ctypes.c_int64), ('lbl_series', ctypes.c_uint8), ('lbl_flags', ctypes.c_uint8),
        ('lbl_pending_lrq_count', ctypes.c_uint16), ('lbl_counts', ctypes.c_uint16 * LCK_MAX),
        ('lbl_key', ctypes.c_uint8 * 1),
    ]


def _field_offset(structure, name):
    return getattr(structure, name).offset


# ---- discovery and copying ----------------------------------------------

def lock_file_name(database_path):
    """``fb_lock_<id>``: device then inode, each 8 little-endian bytes in hex."""
    info = os.stat(database_path)
    return 'fb_lock_' + (struct.pack('<Q', info.st_dev) + struct.pack('<Q', info.st_ino)).hex()


def _open_readonly(path):
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0))
    return descriptor


def read_snapshot(lock_directory, database_path):
    """Return ``(copy, consistent)`` or ``None`` when no lock file exists.

    ``copy`` is a private ``bytes`` copy of the used part of the table.
    """
    path = Path(lock_directory) / lock_file_name(database_path)
    try:
        descriptor = _open_readonly(str(path))
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise LockTableError('The lock table file cannot be opened: ' + exc.strerror) from None
    with os.fdopen(descriptor, 'rb', closefd=True) as handle:
        size = os.fstat(handle.fileno()).st_size
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise LockTableError('The lock table path is not a regular file')
        if size == 0:
            return None
        if size < ctypes.sizeof(_Lhb) or size > MAX_TABLE_BYTES:
            raise LockTableError('The lock table file has an impossible size')
        view = mmap.mmap(handle.fileno(), size, mmap.MAP_SHARED, mmap.PROT_READ)
        try:
            acquires_at = _field_offset(_Lhb, 'lhb_acquires')
            used_at = _field_offset(_Lhb, 'lhb_used')
            copy = b''
            consistent = False
            for _ in range(MAX_COPY_TRIES):
                before = struct.unpack_from('<Q', view, acquires_at)[0]
                used = struct.unpack_from('<I', view, used_at)[0]
                span = size if used < ctypes.sizeof(_Lhb) or used > size else used
                copy = bytes(view[:span])
                after = struct.unpack_from('<Q', view, acquires_at)[0]
                if before == after:
                    consistent = True
                    break
            return copy, consistent
        finally:
            view.close()


# ---- decoding -------------------------------------------------------------

class _Table:
    """Bounds-checked access to one copy of the table."""

    def __init__(self, data):
        self.data = data
        self.size = len(data)
        self.buffer = bytearray(data)

    def at(self, structure, offset):
        if offset < 0 or offset + ctypes.sizeof(structure) > self.size:
            raise LockTableError('A block lies outside the lock table')
        return structure.from_buffer(self.buffer, offset)

    def queue(self, head_offset, link_field_offset, structure, type_tag=None):
        """Offsets of blocks on the queue whose head is at ``head_offset``."""
        head = self.at(_Srq, head_offset)
        seen = set()
        result = []
        node = head.forward
        while node != head_offset:
            if len(result) >= MAX_QUEUE_WALK or node in seen:
                raise LockTableError('A lock table queue does not end')
            seen.add(node)
            block_offset = node - link_field_offset
            block = self.at(structure, block_offset)
            if type_tag is not None and getattr(block, structure._fields_[0][0]) != type_tag:
                raise LockTableError('A lock table queue holds a block of the wrong kind')
            result.append(block_offset)
            node = self.at(_Srq, node).forward
        return result


def _format_timestamp(date, time_value):
    stamp = datetime(1858, 11, 17) + timedelta(days=date, seconds=time_value // 10000)
    return stamp.strftime('%Y-%m-%d %H:%M:%S')


def _pid_state(pid):
    try:
        os.kill(pid, 0)
    except OSError as exc:
        return 'Dead' if exc.errno == errno.ESRCH else 'Alive'
    return 'Alive'


def format_key(series, raw):
    """Key text as ``fb_lock_print`` writes it, with the engine's series numbers."""
    length = len(raw)
    if series in (LCK_BDB, LCK_BTR_DONT_GC) and length == 8:
        page, space = struct.unpack('<II', raw)
        return '%04d:%06d' % (space, page)
    if series in (LCK_RELATION, LCK_REL_GC) and length == 12:
        rel_id, instance = struct.unpack('<Iq', raw)
        return '%04d:%09d' % (rel_id, instance)
    if series in (LCK_TRA, LCK_ATTACHMENT, LCK_MONITOR, LCK_CANCEL) and length == 8:
        return '%09d' % struct.unpack('<q', raw)
    if series == LCK_RECORD_GC and length == 8:
        key = struct.unpack('<q', raw)[0]
        return '%06d:%04d' % (key >> 16, key & 0xFFFF)
    if series in (LCK_IDX_EXIST, LCK_EXPRESSION) and length == 4:
        key = struct.unpack('<i', raw)[0]
        return '%04d:%04d' % (key >> 16, key & 0xFFFF)
    if length == 4:
        return '%06d' % struct.unpack('<i', raw)
    if length == 0:
        return '<none>'
    out = []
    for byte in raw:
        ch = chr(byte)
        out.append(ch if (ch.isascii() and ch.isalnum()) or ch == '/' else '<%d>' % byte)
    return ''.join(out)


def _decode_header(table):
    lhb = table.at(_Lhb, 0)
    h = lhb.header
    if h.header_version != HEADER_VERSION:
        raise LockTableError('Unable to read lock table header version %d' % h.header_version)
    if h.version != TABLE_VERSION:
        raise LockTableError('Unable to read lock table version %d:%d' % (h.header_version, h.version))
    if h.flags & 1:
        raise LockTableError('The lock table file has been deleted')
    if lhb.lhb_type != TYPE_LHB:
        raise LockTableError('The lock table does not start with a lock header block')
    return lhb


def decode(data, consistent, options, include_raw_keys=False):
    """Decode one copy. ``options``: owners, locks, requests, pending_only, series."""
    table = _Table(data)
    lhb = _decode_header(table)
    own_links = [_field_offset(_Own, 'own_lhb_owners'), _field_offset(_Own, 'own_requests'),
                 _field_offset(_Own, 'own_pending')]
    lrq_own_requests = _field_offset(_Lrq, 'lrq_own_requests')
    lrq_own_pending = _field_offset(_Lrq, 'lrq_own_pending')
    lrq_lbl_requests = _field_offset(_Lrq, 'lrq_lbl_requests')
    lbl_hash = _field_offset(_Lbl, 'lbl_lhb_hash')
    heads = {'owners': _field_offset(_Lhb, 'lhb_owners')}

    owner_offsets = table.queue(heads['owners'], own_links[0], _Own, TYPE_OWN)
    acquires, blocks_waited = lhb.lhb_acquires, lhb.lhb_acquire_blocks
    header = {
        'version': lhb.header.version,
        'creation_timestamp': _format_timestamp(lhb.header.ts_date, lhb.header.ts_time),
        'active_owner': lhb.lhb_active_owner,
        'length_bytes': lhb.lhb_length,
        'used_bytes': lhb.lhb_used,
        'enqueues': lhb.lhb_enqs,
        'converts': lhb.lhb_converts,
        'rejects': lhb.lhb_denies,
        'blocks': lhb.lhb_blocks,
        'deadlock_scans': lhb.lhb_scans,
        'deadlocks': lhb.lhb_deadlocks,
        'scan_interval': lhb.lhb_scan_interval,
        'acquires': acquires,
        'acquire_blocks': blocks_waited,
        'spin_count': lhb.lhb_acquire_spins,
        'mutex_wait_percent': round(100.0 * blocks_waited / acquires, 1) if blocks_waited else 0.0,
        'hash_slots': lhb.lhb_hash_slots,
        'owners_count': len(owner_offsets),
    }

    pending_only = bool(options.get('pending_only'))
    series_filter = options.get('series')
    owners, locks, requests = [], [], []

    def request_block(offset):
        return table.at(_Lrq, offset)

    process_cache = {}
    for offset in owner_offsets:
        own = table.at(_Own, offset)
        own_requests = table.queue(offset + _field_offset(_Own, 'own_requests'), lrq_own_requests, _Lrq, TYPE_LRQ)
        own_pending = table.queue(offset + _field_offset(_Own, 'own_pending'), lrq_own_pending, _Lrq, TYPE_LRQ)
        own_blocks = table.queue(offset + _field_offset(_Own, 'own_blocks'),
                                 _field_offset(_Lrq, 'lrq_own_blocks'), _Lrq, TYPE_LRQ)
        waits_on = []
        for pending_offset in own_pending:
            pending = request_block(pending_offset)
            lock_offset = pending.lrq_lock
            lock = table.at(_Lbl, lock_offset)
            conversion = pending.lrq_state > 1  # LCK_null
            for other_offset in table.queue(lock_offset + _field_offset(_Lbl, 'lbl_requests'),
                                            lrq_lbl_requests, _Lrq, TYPE_LRQ):
                other = request_block(other_offset)
                if conversion:
                    if other_offset == pending_offset:
                        continue
                    if COMPATIBILITY[pending.lrq_requested][other.lrq_state]:
                        continue
                else:
                    if other_offset == pending_offset:
                        break
                    state = max(other.lrq_state, other.lrq_requested)
                    if COMPATIBILITY[pending.lrq_requested][state]:
                        continue
                if other.lrq_owner != offset and other.lrq_owner not in waits_on:
                    waits_on.append(other.lrq_owner)
        pid = process_cache.get(own.own_process)
        if pid is None:
            pid = table.at(_Prc, own.own_process).prc_process_id
            process_cache[own.own_process] = pid
        entry = {
            'offset': offset,
            'owner_id': str(own.own_owner_id),
            'owner_type': own.own_owner_type,
            'pid': pid,
            'process_state': _pid_state(pid),
            'thread_id': own.own_thread_id,
            'flags': '0x%02X' % own.own_flags,
            'requests_count': len(own_requests),
            'pending_count': len(own_pending),
            'waits_on_offsets': waits_on,
            'is_waiting': bool(waits_on or own_pending),
        }
        if options.get('owners') and (not pending_only or own_pending):
            owners.append(entry)
            if options.get('requests'):
                for req_offset in (own_pending if pending_only else own_requests):
                    request = request_block(req_offset)
                    requests.append({
                        'offset': req_offset,
                        'owner_offset': request.lrq_owner,
                        'lock_offset': request.lrq_lock,
                        'state': request.lrq_state,
                        'mode': request.lrq_requested,
                        'flags': '0x%02X' % request.lrq_flags,
                        'ast_pointers_redacted': True,
                    })

    if options.get('locks') or series_filter is not None:
        hash_at = _field_offset(_Lhb, 'lhb_hash')
        for slot in range(lhb.lhb_hash_slots):
            head = hash_at + slot * ctypes.sizeof(_Srq)
            for lock_offset in table.queue(head, lbl_hash, _Lbl, TYPE_LBL):
                lbl = table.at(_Lbl, lock_offset)
                if series_filter is not None and lbl.lbl_series != series_filter:
                    continue
                if pending_only and not lbl.lbl_pending_lrq_count:
                    continue
                key_at = lock_offset + _field_offset(_Lbl, 'lbl_key')
                if key_at + lbl.lbl_length > table.size:
                    raise LockTableError('A lock key lies outside the lock table')
                raw = bytes(table.data[key_at:key_at + lbl.lbl_length])
                lock_requests = []
                for req_offset in table.queue(lock_offset + _field_offset(_Lbl, 'lbl_requests'),
                                              lrq_lbl_requests, _Lrq, TYPE_LRQ):
                    request = request_block(req_offset)
                    lock_requests.append({
                        'request_offset': req_offset,
                        'owner_offset': request.lrq_owner,
                        'granted_state': request.lrq_state,
                        'requested_state': request.lrq_requested,
                        'flags': '0x%02X' % request.lrq_flags,
                    })
                locks.append({
                    'offset': lock_offset,
                    'series': lbl.lbl_series,
                    'state': lbl.lbl_state,
                    'size': lbl.lbl_size,
                    'key_length': lbl.lbl_length,
                    'key': format_key(lbl.lbl_series, raw) if include_raw_keys else '[redacted]',
                    'key_redacted': not include_raw_keys,
                    'flags': '0x%02X' % lbl.lbl_flags,
                    'pending_request_count': lbl.lbl_pending_lrq_count,
                    'requests': lock_requests,
                })

    return {
        'lock_table_state': 'active',
        'header': header,
        'owners': owners,
        'locks': locks,
        'requests': requests,
        'interactive_samples': [],
        'interactive_average': None,
        'consistent': consistent,
        'engine': 'native',
    }


def _empty_state(state, reason=None):
    result = {
        'lock_table_state': state, 'header': None, 'owners': [], 'locks': [], 'requests': [],
        'interactive_samples': [], 'interactive_average': None, 'consistent': False, 'engine': 'native',
    }
    if reason:
        result['reason'] = reason
    return result


def decode_table(lock_directory, database_path, options, include_raw_keys=False):
    """Decode the live lock table of ``database_path``. Never raises for a bad table."""
    try:
        snapshot = read_snapshot(lock_directory, database_path)
        if snapshot is None:
            return _empty_state('unmapped_no_active_attachments')
        data, consistent = snapshot
        return decode(data, consistent, options, include_raw_keys)
    except LockTableError as exc:
        return _empty_state('unreadable', str(exc))
    except (OSError, ValueError) as exc:
        return _empty_state('unreadable', 'The lock table could not be read: ' + str(exc))


# ---- counters and the threaded sampler ------------------------------------

COLUMN_GROUPS = {
    'a': ('acquire/s', 'acqwait/s', '%acqwait', 'acqrtry/s', 'rtrysuc/s'),
    'o': ('enqueue/s', 'convert/s', 'downgrd/s', 'dequeue/s', 'readata/s', 'wrtdata/s', 'qrydata/s'),
    't': ('dblop/s', 'rellop/s', 'pagelop/s', 'tranlop/s', 'relxlop/s', 'idxxlop/s', 'misclop/s'),
    'w': ('wait/s', 'reject/s', 'timeout/s', 'blckast/s', 'wakeup/s', 'dlkscan/s', 'deadlck/s'),
}


def read_counters(lock_directory, database_path):
    """The cumulative counters, or ``None`` when the table is gone."""
    snapshot = read_snapshot(lock_directory, database_path)
    if snapshot is None:
        return None
    table = _Table(snapshot[0])
    lhb = _decode_header(table)
    if lhb.lhb_processes.forward == _field_offset(_Lhb, 'lhb_processes'):
        return None  # no processes: "Lock table is empty"
    ops = lhb.lhb_operations
    return {
        'acquires': lhb.lhb_acquires, 'acquire_blocks': lhb.lhb_acquire_blocks,
        'acquire_retries': lhb.lhb_acquire_retries, 'retry_success': lhb.lhb_retry_success,
        'enqs': lhb.lhb_enqs, 'converts': lhb.lhb_converts, 'downgrades': lhb.lhb_downgrades,
        'deqs': lhb.lhb_deqs, 'read_data': lhb.lhb_read_data, 'write_data': lhb.lhb_write_data,
        'query_data': lhb.lhb_query_data,
        'op_database': ops[LCK_DATABASE], 'op_relation': ops[LCK_RELATION], 'op_bdb': ops[LCK_BDB],
        'op_tra': ops[LCK_TRA], 'op_rel_exist': ops[LCK_REL_EXIST], 'op_idx_exist': ops[LCK_IDX_EXIST],
        'op_misc': ops[0],
        'waits': lhb.lhb_waits, 'denies': lhb.lhb_denies, 'timeouts': lhb.lhb_timeouts,
        'blocks': lhb.lhb_blocks, 'wakeups': lhb.lhb_wakeups, 'scans': lhb.lhb_scans,
        'deadlocks': lhb.lhb_deadlocks,
    }


def rates(before, after, seconds, groups):
    """Per-second values for the chosen column groups (``prt_lock_activity`` arithmetic)."""
    def d(name):
        return after[name] - before[name]
    out = {}
    if 'a' in groups:
        acquires = d('acquires')
        out.update({'acquire/s': acquires // seconds, 'acqwait/s': d('acquire_blocks') // seconds,
                    '%acqwait': (100 * d('acquire_blocks')) // acquires if acquires else 0,
                    'acqrtry/s': d('acquire_retries') // seconds, 'rtrysuc/s': d('retry_success') // seconds})
    if 'o' in groups:
        out.update({'enqueue/s': d('enqs') // seconds, 'convert/s': d('converts') // seconds,
                    'downgrd/s': d('downgrades') // seconds, 'dequeue/s': d('deqs') // seconds,
                    'readata/s': d('read_data') // seconds, 'wrtdata/s': d('write_data') // seconds,
                    'qrydata/s': d('query_data') // seconds})
    if 't' in groups:
        out.update({'dblop/s': d('op_database') // seconds, 'rellop/s': d('op_relation') // seconds,
                    'pagelop/s': d('op_bdb') // seconds, 'tranlop/s': d('op_tra') // seconds,
                    'relxlop/s': d('op_rel_exist') // seconds, 'idxxlop/s': d('op_idx_exist') // seconds,
                    'misclop/s': d('op_misc') // seconds})
    if 'w' in groups:
        out.update({'wait/s': d('waits') // seconds, 'reject/s': d('denies') // seconds,
                    'timeout/s': d('timeouts') // seconds, 'blckast/s': d('blocks') // seconds,
                    'wakeup/s': d('wakeups') // seconds, 'dlkscan/s': d('scans') // seconds,
                    'deadlck/s': d('deadlocks') // seconds})
    return out


class LockSampler:
    """Samples the counters in its own real thread (UT-03 goal G12).

    ``start()`` returns at once. ``result()`` and ``cancel()`` may be called
    from any thread. All shared state is under ``self._lock``; the thread
    does not hold it while it sleeps or reads the file.
    """

    def __init__(self, lock_directory, database_path, seconds, intervals, groups='aotw', clock=time.monotonic):
        self._directory, self._database = lock_directory, database_path
        self._seconds, self._intervals, self._groups = int(seconds), int(intervals), groups
        self._clock = clock
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._samples = []
        self._average = None
        self._state = 'new'
        self._reason = None

    def start(self):
        with self._lock:
            if self._state != 'new':
                raise RuntimeError('The sampler was already started')
            self._state = 'running'
        self._thread = threading.Thread(target=self._run, name='firebird-lock-sampler', daemon=True)
        self._thread.start()
        return self

    def cancel(self):
        self._stop.set()

    def join(self, timeout=None):
        if self._thread is not None:
            self._thread.join(timeout)
        return not self._thread.is_alive() if self._thread is not None else True

    def _sleep(self, seconds):
        """Wait up to ``seconds``; True when cancelled."""
        return self._stop.wait(seconds)

    def _run(self):
        state, reason = 'interactive_sampled', None
        samples, average = [], None
        try:
            first = prior = read_counters(self._directory, self._database)
            if first is None:
                state = 'unmapped_no_active_attachments'
            else:
                for _ in range(self._intervals):
                    cancelled = False
                    for _second in range(self._seconds):
                        if self._sleep(1.0):
                            cancelled = True
                            break
                    if cancelled:
                        state = 'cancelled'
                        break
                    current = read_counters(self._directory, self._database)
                    if current is None:
                        state, reason = 'interactive_sampled', 'Lock table is empty'
                        break
                    stamp = time.strftime('%H:%M:%S')
                    metrics = rates(prior, current, self._seconds, self._groups)
                    prior = current
                    with self._lock:
                        self._samples.append({'time': stamp, 'metrics': metrics})
                    samples = None
                with self._lock:
                    taken = list(self._samples)
                if taken or state == 'interactive_sampled':
                    factor = max(self._seconds * self._intervals, 1)
                    last = prior
                    average = rates(first, last, factor, self._groups)
        except LockTableError as exc:
            state, reason = 'unreadable', str(exc)
        except Exception as exc:  # the thread must always finish with a result
            state, reason = 'unreadable', 'The sampler failed: ' + type(exc).__name__
        with self._lock:
            self._average = average
            self._state = state
            self._reason = reason

    def result(self):
        with self._lock:
            return {
                'lock_table_state': self._state,
                'header': None, 'owners': [], 'locks': [], 'requests': [],
                'interactive_samples': list(self._samples),
                'interactive_average': None if self._average is None else dict(self._average),
                'consistent': True, 'engine': 'native',
                **({'reason': self._reason} if self._reason else {}),
            }

    @property
    def running(self):
        with self._lock:
            return self._state in ('new', 'running')
