# Native PostgreSQL command-line utilities: shared helpers.
#
# These utilities are Python ports of PostgreSQL 18.3 client programs
# (src/bin/pg_controldata, pg_test_timing, pg_test_fsync, pg_archivecleanup,
# pg_walsummary, pg_checksums, pg_amcheck and the dry-run part of pg_resetwal). They are standard-library only so that the
# sandboxed host-tool runner can start them with a scrubbed environment, and they
# keep the originals' command lines, output formats and exit codes so the same
# host-tool pipeline and tests accept either.
#
# Portions Copyright (c) 1996-2026, PostgreSQL Global Development Group
# Portions Copyright (c) 1994, The Regents of the University of California
#
# Permission to use, copy, modify, and distribute this software and its
# documentation for any purpose, without fee, and without a written agreement is
# hereby granted, provided that the above copyright notice and this paragraph and
# the following two paragraphs appear in all copies. (PostgreSQL Licence; see
# the COPYRIGHT file of the PostgreSQL distribution these programs were ported from.)

import ctypes
import getopt
import os
import sys

PG_VERSION = '18.3'
PG_CONTROL_VERSION = 1800
MOCK_AUTH_NONCE_LEN = 32
PG_CONTROL_FILE = 'global/pg_control'
BLCKSZ = 8192

_BAD = object()


class Fatal(Exception):
    """pg_fatal(): print "<program>: error: ..." and exit 1."""


def progname(argv):
    return os.path.basename(argv[0]) if argv and argv[0] else 'native-tool'


def log_error(name, message):
    sys.stdout.flush()
    sys.stderr.write('%s: error: %s\n' % (name, message))


def log_warning(name, message):
    sys.stdout.flush()
    sys.stderr.write('%s: warning: %s\n' % (name, message))


def log_detail(name, message):
    sys.stdout.flush()
    sys.stderr.write('%s: detail: %s\n' % (name, message))


def log_hint(name, message):
    sys.stdout.flush()
    sys.stderr.write('%s: hint: %s\n' % (name, message))


def parse(argv, short, long_options):
    """getopt_long(): returns ([(opt, value)], remaining); None after printing the complaint."""
    try:
        return getopt.gnu_getopt(argv[1:], short, long_options)
    except getopt.GetoptError as error:
        # Say it the way glibc's getopt_long does, with argv[0] as given.
        option = error.opt
        text = str(error)
        if 'not recognized' in text:
            message = "unrecognized option '--%s'" % option if len(option) > 1 else "invalid option -- '%s'" % option
        elif 'requires argument' in text:
            message = ("option '--%s' requires an argument" % option if len(option) > 1
                       else "option requires an argument -- '%s'" % option)
        elif 'must not have an argument' in text:
            message = "option '--%s' doesn't allow an argument" % option
        elif 'not a unique prefix' in text:
            message = "option '--%s' is ambiguous" % option
        else:
            message = text
        sys.stderr.write('%s: %s\n' % (argv[0], message))
        return None


# -- CRC-32C (Castagnoli), the algorithm of src/include/port/pg_crc32c.h ----------------------------
def _crc_table():
    table = []
    for index in range(256):
        value = index
        for _ in range(8):
            value = (value >> 1) ^ 0x82F63B78 if value & 1 else value >> 1
        table.append(value)
    return table


_CRC = _crc_table()


def crc32c(data, crc=0xFFFFFFFF):
    for byte in data:
        crc = _CRC[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc


def crc32c_final(crc):
    return crc ^ 0xFFFFFFFF


# -- pg_control (src/include/catalog/pg_control.h, PG_CONTROL_VERSION 1800) -------------------------
class FullTransactionId(ctypes.Structure):
    _fields_ = [('value', ctypes.c_uint64)]


class CheckPoint(ctypes.Structure):
    _fields_ = [
        ('redo', ctypes.c_uint64), ('ThisTimeLineID', ctypes.c_uint32), ('PrevTimeLineID', ctypes.c_uint32),
        ('fullPageWrites', ctypes.c_bool), ('wal_level', ctypes.c_int), ('nextXid', FullTransactionId),
        ('nextOid', ctypes.c_uint32), ('nextMulti', ctypes.c_uint32), ('nextMultiOffset', ctypes.c_uint32),
        ('oldestXid', ctypes.c_uint32), ('oldestXidDB', ctypes.c_uint32), ('oldestMulti', ctypes.c_uint32),
        ('oldestMultiDB', ctypes.c_uint32), ('time', ctypes.c_int64), ('oldestCommitTsXid', ctypes.c_uint32),
        ('newestCommitTsXid', ctypes.c_uint32), ('oldestActiveXid', ctypes.c_uint32)]


class ControlFileData(ctypes.Structure):
    _fields_ = [
        ('system_identifier', ctypes.c_uint64), ('pg_control_version', ctypes.c_uint32),
        ('catalog_version_no', ctypes.c_uint32), ('state', ctypes.c_int), ('time', ctypes.c_int64),
        ('checkPoint', ctypes.c_uint64), ('checkPointCopy', CheckPoint), ('unloggedLSN', ctypes.c_uint64),
        ('minRecoveryPoint', ctypes.c_uint64), ('minRecoveryPointTLI', ctypes.c_uint32),
        ('backupStartPoint', ctypes.c_uint64), ('backupEndPoint', ctypes.c_uint64),
        ('backupEndRequired', ctypes.c_bool), ('wal_level', ctypes.c_int), ('wal_log_hints', ctypes.c_bool),
        ('MaxConnections', ctypes.c_int), ('max_worker_processes', ctypes.c_int),
        ('max_wal_senders', ctypes.c_int), ('max_prepared_xacts', ctypes.c_int),
        ('max_locks_per_xact', ctypes.c_int), ('track_commit_timestamp', ctypes.c_bool),
        ('maxAlign', ctypes.c_uint32), ('floatFormat', ctypes.c_double), ('blcksz', ctypes.c_uint32),
        ('relseg_size', ctypes.c_uint32), ('xlog_blcksz', ctypes.c_uint32), ('xlog_seg_size', ctypes.c_uint32),
        ('nameDataLen', ctypes.c_uint32), ('indexMaxKeys', ctypes.c_uint32),
        ('toast_max_chunk_size', ctypes.c_uint32), ('loblksize', ctypes.c_uint32),
        ('float8ByVal', ctypes.c_bool), ('data_checksum_version', ctypes.c_uint32),
        ('default_char_signedness', ctypes.c_bool), ('mock_authentication_nonce', ctypes.c_ubyte * MOCK_AUTH_NONCE_LEN),
        ('crc', ctypes.c_uint32)]


DB_STATES = ('starting up', 'shut down', 'shut down in recovery', 'shutting down', 'in crash recovery',
             'in archive recovery', 'in production')
CONTROL_SIZE = ctypes.sizeof(ControlFileData)
CRC_OFFSET = ControlFileData.crc.offset


def control_crc(raw):
    return crc32c_final(crc32c(raw[:CRC_OFFSET]))


def get_controlfile(data_dir, name='native-tool'):
    """get_controlfile(): returns (ControlFileData, crc_ok); the frontend retries a torn read."""
    path = os.path.join(data_dir, PG_CONTROL_FILE)
    last = None
    for attempt in range(10):
        try:
            with open(path, 'rb') as handle:
                raw = handle.read(CONTROL_SIZE)
        except OSError as error:
            raise Fatal('could not open file "%s" for reading: %s' % (path, error.strerror))
        if len(raw) != CONTROL_SIZE:
            raise Fatal('could not read file "%s": read %d of %d' % (path, len(raw), CONTROL_SIZE))
        crc = control_crc(raw)
        control = ControlFileData.from_buffer_copy(raw)
        if crc == control.crc:
            return control, True
        if last is not None and crc == last:
            return control, False          # the same wrong value twice: not a torn read
        last = crc
        import time
        time.sleep(0.1)
    return control, False


def is_valid_wal_segsize(size):
    return size >= 1024 * 1024 and size <= 1024 * 1024 * 1024 and size & (size - 1) == 0


def xlog_file_name(tli, segno, segsize):
    per_id = 0x100000000 // segsize
    return '%08X%08X%08X' % (tli, segno // per_id, segno % per_id)
