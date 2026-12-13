"""Read and validate PostgreSQL write-ahead-log records from segment files.

This is the part of `pg_verifybackup` that parses WAL: for each required LSN
range every record header and CRC-32C is checked, previous-record links must
chain, and records must cover the range to its end.  Record contents are not
decoded.  Layout follows `access/xlog_internal.h` and `xlogrecord.h` (18.x).
"""
import os
import re
import struct

from .pg_crc32c import crc32c

PAGE_MAGICS = {0xD118}          # XLOG_PAGE_MAGIC of PostgreSQL 18
FIRST_IS_CONTRECORD, LONG_HEADER = 0x0001, 0x0002
SHORT_HEADER, LONG_HEADER_SIZE, RECORD_HEADER = 24, 40, 24
MAX_RECORD = 0x3FFFFFFF
_PAGE = struct.Struct('<HHIQI')
_LONG = struct.Struct('<QII')
_RECORD = struct.Struct('<IIQBBxxI')
SEGMENT_NAME = re.compile(r'^([0-9A-F]{8})([0-9A-F]{8})([0-9A-F]{8})$')


class WalError(ValueError):
    """The WAL does not contain a valid, complete record chain."""


def lsn_text(value):
    return '%X/%08X' % (value >> 32, value & 0xFFFFFFFF)


def parse_lsn(text):
    try:
        high, low = str(text).split('/')
        value = (int(high, 16) << 32) | int(low, 16)
    except ValueError:
        raise WalError('Invalid WAL location') from None
    if not 0 <= value < 2 ** 64:
        raise WalError('Invalid WAL location')
    return value


def segment_name(timeline, segment, segment_size):
    per_log = 0x100000000 // segment_size
    return '%08X%08X%08X' % (timeline, segment // per_log, segment % per_log)


def valid_resource_manager(identifier):
    return identifier <= 21 or identifier >= 128


class Source:
    """Random access to WAL bytes by LSN across segment files of one directory."""

    def __init__(self, directory, timeline, segment_size=None):
        self.directory, self.timeline, self.segment_size = directory, timeline, segment_size
        self.block_size = None
        self._open = {}

    def close(self):
        for stream in self._open.values():
            stream.close()
        self._open.clear()

    def _file(self, segment):
        stream = self._open.get(segment)
        if stream is None:
            size = self.segment_size or 16 * 1024 * 1024
            path = os.path.join(self.directory, segment_name(self.timeline, segment, size))
            try:
                stream = open(path, 'rb')
            except OSError:
                raise WalError('WAL file %s is missing' % os.path.basename(path)) from None
            if len(self._open) > 3:
                self._open.pop(next(iter(self._open))).close()
            self._open[segment] = stream
        return stream

    def read(self, lsn, length):
        if self.segment_size is None:
            self._learn()
        parts = []
        while length > 0:
            segment, offset = divmod(lsn, self.segment_size)
            take = min(length, self.segment_size - offset)
            stream = self._file(segment)
            stream.seek(offset)
            data = stream.read(take)
            if len(data) != take:
                raise WalError('WAL file ends before %s' % lsn_text(lsn + len(data)))
            parts.append(data)
            lsn += take
            length -= take
        return b''.join(parts)

    def _learn(self):
        """Segment and block size come from the long header of the first page read."""
        names = sorted(name for name in os.listdir(self.directory)
                       if SEGMENT_NAME.match(name) and int(name[:8], 16) == self.timeline)
        if not names:
            raise WalError('No WAL files exist for timeline %d' % self.timeline)
        with open(os.path.join(self.directory, names[0]), 'rb') as stream:
            head = stream.read(LONG_HEADER_SIZE)
        if len(head) < LONG_HEADER_SIZE:
            raise WalError('WAL file header is truncated')
        magic, info, _tli, _addr, _rem = _PAGE.unpack_from(head)
        if magic not in PAGE_MAGICS or not info & LONG_HEADER:
            raise WalError('WAL file header is not a PostgreSQL 18 long page header')
        _system, size, block = _LONG.unpack_from(head, SHORT_HEADER)
        if size & (size - 1) or not 1024 * 1024 <= size <= 1024 ** 3 or block not in (8192, 16384, 32768, 4096, 2048, 1024):
            raise WalError('WAL file header carries an invalid geometry')
        self.segment_size, self.block_size = size, block


def _page_header(source, page_lsn, system=None):
    raw = source.read(page_lsn, LONG_HEADER_SIZE if page_lsn % source.segment_size == 0 else SHORT_HEADER)
    magic, info, timeline, address, remaining = _PAGE.unpack_from(raw)
    if magic not in PAGE_MAGICS:
        raise WalError('Invalid WAL page magic at %s' % lsn_text(page_lsn))
    if address != page_lsn:
        raise WalError('WAL page at %s carries address %s' % (lsn_text(page_lsn), lsn_text(address)))
    if timeline != source.timeline:
        raise WalError('WAL page at %s belongs to timeline %d' % (lsn_text(page_lsn), timeline))
    long = bool(info & LONG_HEADER)
    if long != (page_lsn % source.segment_size == 0):
        raise WalError('WAL page header kind is wrong at %s' % lsn_text(page_lsn))
    identity = None
    if long:
        identity, size, block = _LONG.unpack_from(raw, SHORT_HEADER)
        if size != source.segment_size or block != source.block_size:
            raise WalError('WAL segment geometry changed at %s' % lsn_text(page_lsn))
    return info, remaining, identity, (LONG_HEADER_SIZE if long else SHORT_HEADER)


def _payload(source, lsn, length, total, done):
    """Read `length` record bytes from `lsn`, crossing pages and checking each continuation header."""
    parts, block = [], source.block_size
    while length > 0:
        offset = lsn % block
        if offset == 0:
            info, remaining, _identity, header = _page_header(source, lsn)
            if not info & FIRST_IS_CONTRECORD:
                raise WalError('Missing continuation flag on WAL page %s' % lsn_text(lsn))
            if remaining != total - done or remaining == 0:
                raise WalError('Wrong continuation length on WAL page %s' % lsn_text(lsn))
            lsn += header
            offset = lsn % block
        take = min(length, block - offset)
        parts.append(source.read(lsn, take))
        lsn += take
        length -= take
        done += take
    return b''.join(parts), lsn


def read_range(directory, timeline, start, end, segment_size=None):
    """Validate every record from `start` until a record ends at or after `end`.

    Returns a summary; raises `WalError` for any missing, short, corrupt or
    mis-chained record.
    """
    source = Source(directory, timeline, segment_size)
    try:
        if source.segment_size is None:
            source._learn()
        lsn = start
        first_page = lsn - lsn % source.block_size
        if lsn % source.block_size == 0:
            _info, _rem, _identity, header = _page_header(source, lsn)
            lsn += header
        else:
            _page_header(source, first_page)
        count = size_total = 0
        previous = None
        while True:
            lsn = (lsn + 7) & ~7
            if lsn % source.block_size == 0:
                info, remaining, _identity, header = _page_header(source, lsn)
                lsn += header
            position = lsn
            head, _after = _payload(source, position, RECORD_HEADER, RECORD_HEADER, 0) \
                if (position % source.block_size) + RECORD_HEADER <= source.block_size else (None, None)
            if head is None:
                # The header itself crosses a page; its total length is unknown yet.
                first = source.block_size - position % source.block_size
                head_a = source.read(position, first)
                next_page = position + first
                info, remaining, _identity, header = _page_header(source, next_page)
                if not info & FIRST_IS_CONTRECORD:
                    raise WalError('Missing continuation flag on WAL page %s' % lsn_text(next_page))
                head = head_a + source.read(next_page + header, RECORD_HEADER - first)
            total, _xid, prev, _info, resource, crc = _RECORD.unpack(head)
            if total == 0:
                raise WalError('WAL ends at %s before %s' % (lsn_text(position), lsn_text(end)))
            if total < RECORD_HEADER or total > MAX_RECORD:
                raise WalError('Invalid WAL record length at %s' % lsn_text(position))
            if not valid_resource_manager(resource):
                raise WalError('Invalid WAL resource manager at %s' % lsn_text(position))
            if previous is None:
                if not prev < position:
                    raise WalError('Invalid WAL previous link at %s' % lsn_text(position))
            elif prev != previous:
                raise WalError('WAL record at %s does not follow its predecessor' % lsn_text(position))
            body, record_end = _payload(source, position, total, total, 0)
            check = crc32c(body[RECORD_HEADER:])
            check = crc32c(body[:20], check)
            if check != crc:
                raise WalError('WAL record at %s fails its checksum' % lsn_text(position))
            count += 1
            size_total += total
            previous = position
            lsn = record_end
            if record_end >= end:
                return {'timeline': timeline, 'start': lsn_text(start), 'end': lsn_text(end),
                        'last_record_end': lsn_text(record_end), 'records': count, 'record_bytes': size_total,
                        'segment_size': source.segment_size}
    finally:
        source.close()
