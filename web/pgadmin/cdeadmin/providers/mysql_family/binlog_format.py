"""Clean-room reader for the MySQL and MariaDB binary-log event format (UT-07).

Inputs are the public format documentation and the behaviour of the live
servers; no vendor tool source was read.  The module has no I/O of its own
beyond the file objects it is given, so the same decoder serves archived
files and the replication stream.

Scope: every event is framed, its CRC-32 is verified and its header decoded.
Payload decoding covers what the product needs: format description, rotate,
query (with status variables), GTID (MySQL and MariaDB), previous GTIDs,
MariaDB GTID list, XID, intvar, rand, user variable, table map and the row
events' table id.  Row images are not decoded into values; replay hands them
to the server's own ``BINLOG`` statement.  Anything that cannot be decoded
exactly raises :class:`BinlogFormatError`; nothing is skipped silently.
"""
from dataclasses import dataclass, field
import struct
import zlib

MAGIC = b'\xfebin'
HEADER_LENGTH = 19
_HEADER = struct.Struct('<IBIIIH')

CHECKSUM_NONE = 0
CHECKSUM_CRC32 = 1

EVENT_NAMES = {
    0: 'UNKNOWN', 1: 'START_V3', 2: 'QUERY', 3: 'STOP', 4: 'ROTATE', 5: 'INTVAR', 6: 'LOAD', 7: 'SLAVE',
    8: 'CREATE_FILE', 9: 'APPEND_BLOCK', 10: 'EXEC_LOAD', 11: 'DELETE_FILE', 12: 'NEW_LOAD', 13: 'RAND',
    14: 'USER_VAR', 15: 'FORMAT_DESCRIPTION', 16: 'XID', 17: 'BEGIN_LOAD_QUERY', 18: 'EXECUTE_LOAD_QUERY',
    19: 'TABLE_MAP', 20: 'PRE_GA_WRITE_ROWS', 21: 'PRE_GA_UPDATE_ROWS', 22: 'PRE_GA_DELETE_ROWS',
    23: 'WRITE_ROWS_V1', 24: 'UPDATE_ROWS_V1', 25: 'DELETE_ROWS_V1', 26: 'INCIDENT', 27: 'HEARTBEAT',
    28: 'IGNORABLE', 29: 'ROWS_QUERY', 30: 'WRITE_ROWS', 31: 'UPDATE_ROWS', 32: 'DELETE_ROWS', 33: 'GTID',
    34: 'ANONYMOUS_GTID', 35: 'PREVIOUS_GTIDS', 36: 'TRANSACTION_CONTEXT', 37: 'VIEW_CHANGE',
    38: 'XA_PREPARE', 39: 'PARTIAL_UPDATE_ROWS', 40: 'TRANSACTION_PAYLOAD', 41: 'HEARTBEAT_V2',
    42: 'GTID_TAGGED',
    160: 'ANNOTATE_ROWS', 161: 'BINLOG_CHECKPOINT', 162: 'MARIADB_GTID', 163: 'MARIADB_GTID_LIST',
    164: 'START_ENCRYPTION', 165: 'QUERY_COMPRESSED', 166: 'WRITE_ROWS_COMPRESSED_V1',
    167: 'UPDATE_ROWS_COMPRESSED_V1', 168: 'DELETE_ROWS_COMPRESSED_V1', 169: 'WRITE_ROWS_COMPRESSED',
    170: 'UPDATE_ROWS_COMPRESSED', 171: 'DELETE_ROWS_COMPRESSED',
}
ROWS_EVENTS = {20, 21, 22, 23, 24, 25, 30, 31, 32, 39, 166, 167, 168, 169, 170, 171}
GTID_START_EVENTS = {33, 34, 42, 162}


class BinlogFormatError(ValueError):
    """The bytes are not a valid binary-log stream for the stated format."""


@dataclass(frozen=True)
class FormatDescription:
    binlog_version: int
    server_version: str
    created: int
    header_length: int
    post_header_lengths: tuple
    checksum: int
    engine: str


@dataclass(frozen=True)
class Event:
    position: int            # offset of the event in its file; None for a stream event
    type_code: int
    name: str
    timestamp: int
    server_id: int
    size: int
    end_position: int        # the header's log_pos field
    flags: int
    body: bytes              # between header and checksum
    raw: bytes               # header + body + checksum, exactly as stored
    checksum_ok: object = None   # True/False, None when the stream has no checksums


def _version_tuple(text):
    digits = []
    for part in text.split('-')[0].split('.')[:3]:
        number = ''.join(char for char in part if char.isdigit())
        digits.append(int(number or 0))
    while len(digits) < 3:
        digits.append(0)
    return tuple(digits)


def parse_header(data):
    if len(data) < HEADER_LENGTH:
        raise BinlogFormatError('Binary-log event header is truncated')
    timestamp, kind, server_id, size, end_position, flags = _HEADER.unpack_from(data)
    return timestamp, kind, server_id, size, end_position, flags


def parse_format_description(raw):
    """Decode a FORMAT_DESCRIPTION event (``raw`` is the whole event)."""
    _timestamp, kind, _server, size, _end, _flags = parse_header(raw)
    if kind != 15 or size != len(raw):
        raise BinlogFormatError('Event is not a complete format description')
    body = raw[HEADER_LENGTH:]
    if len(body) < 57:
        raise BinlogFormatError('Format description is truncated')
    version, = struct.unpack_from('<H', body)
    server_version = body[2:52].split(b'\0', 1)[0].decode('ascii', 'replace')
    created, header_length = struct.unpack_from('<IB', body, 52)
    if version != 4 or header_length != HEADER_LENGTH:
        raise BinlogFormatError('Only binary-log format version 4 with 19-byte headers is supported')
    rest = body[57:]
    checksum = CHECKSUM_NONE
    lengths = rest
    if _version_tuple(server_version) >= (5, 6, 1):
        # Observed on both servers: the event ends with the algorithm byte and a
        # four-byte footer, also when the algorithm is off (the footer is then
        # not a checksum of later events and is not verified).
        if len(rest) < 5 or rest[-5] not in (CHECKSUM_NONE, CHECKSUM_CRC32):
            raise BinlogFormatError('Format description checksum algorithm is not recognised')
        checksum = rest[-5]
        lengths = rest[:-5]
        if checksum == CHECKSUM_CRC32 and struct.unpack('<I', rest[-4:])[0] != zlib.crc32(raw[:-4]) & 0xFFFFFFFF:
            raise BinlogFormatError('Format description checksum mismatch')
    engine = 'mariadb' if 'mariadb' in server_version.lower() else 'mysql'
    return FormatDescription(version, server_version, created, header_length, tuple(lengths), checksum, engine)


class EventDecoder:
    """Turns raw events (file or stream) into :class:`Event` records.

    The first event must be the format description (the replication stream's
    artificial ROTATE precedes it; pass ``allow_fake_rotate=True`` there).
    """

    def __init__(self, *, verify=True, allow_fake_rotate=False, fake_rotate_checksum=None):
        self.format = None
        self.verify = verify
        self.allow_fake_rotate = allow_fake_rotate
        # The artificial ROTATE precedes the format description, so the stream's
        # checksum algorithm (the server's binlog_checksum) must be told.
        self.fake_rotate_checksum = fake_rotate_checksum

    def decode(self, raw, position=None):
        timestamp, kind, server_id, size, end_position, flags = parse_header(raw)
        if size != len(raw):
            raise BinlogFormatError('Binary-log event length differs from its header')
        if self.format is None:
            if kind == 4 and self.allow_fake_rotate:
                return self._build(raw, position, self.fake_rotate_checksum)
            if kind != 15:
                raise BinlogFormatError('A binary log must start with a format description event')
            self.format = parse_format_description(raw)
        return self._build(raw, position, self.format.checksum if self.format else None)

    def _build(self, raw, position, algorithm):
        timestamp, kind, server_id, size, end_position, flags = parse_header(raw)
        ok = None
        body = raw[HEADER_LENGTH:]
        if algorithm == CHECKSUM_CRC32:
            if len(raw) < HEADER_LENGTH + 4:
                raise BinlogFormatError('Binary-log event is too short for its checksum')
            stored, = struct.unpack('<I', raw[-4:])
            ok = stored == zlib.crc32(raw[:-4]) & 0xFFFFFFFF
            body = raw[HEADER_LENGTH:-4]
            if self.verify and not ok:
                raise BinlogFormatError('Binary-log checksum mismatch at position %s' % (position,))
        return Event(position, kind, EVENT_NAMES.get(kind, 'UNKNOWN_%d' % kind), timestamp, server_id, size,
                     end_position, flags, bytes(body), bytes(raw), ok)


def read_events(stream, *, verify=True, offset=None, decoder=None):
    """Yield events from a binary-log file object.

    The format description is always read first (it fixes the checksum
    algorithm); ``offset`` then skips to an event boundary, and only events at
    or after it are yielded (the format description is always yielded).  Truncation raises; a file that ends on an event
    boundary is complete as far as framing goes (a crash-closed file has no
    final ROTATE or STOP).
    """
    if stream.read(4) != MAGIC:
        raise BinlogFormatError('Binary-log magic number differs')
    decoder = decoder or EventDecoder(verify=verify)
    position = 4
    skipped = False
    while True:
        header = stream.read(HEADER_LENGTH)
        if not header:
            return
        if len(header) != HEADER_LENGTH:
            raise BinlogFormatError('Binary-log event header is truncated')
        size = struct.unpack_from('<I', header, 9)[0]
        if size < HEADER_LENGTH:
            raise BinlogFormatError('Binary-log event length is below its header size')
        rest = stream.read(size - HEADER_LENGTH)
        if len(rest) != size - HEADER_LENGTH:
            raise BinlogFormatError('Binary-log event is truncated')
        event = decoder.decode(header + rest, position)
        if offset is None or position >= offset or event.type_code == 15:
            yield event
        position += size
        if offset is not None and not skipped and decoder.format is not None and position < offset:
            skipped = True
            stream.seek(offset)
            position = offset


def verify_stream(stream, *, cancel=None):
    """Frame and checksum every event; return a summary dict."""
    count = 0
    last = None
    size = 4
    checksum = None
    decoder = EventDecoder(verify=True)
    for event in read_events(stream, decoder=decoder):
        if cancel is not None and cancel.is_set():
            raise InterruptedError('Binary-log verification cancelled')
        count += 1
        last = event.type_code
        size = event.position + event.size
        checksum = decoder.format.checksum
    if not count:
        raise BinlogFormatError('Binary log has no format description event')
    return {'events': count, 'bytes': size, 'last_event_type': last,
            'checksum': 'crc32' if checksum == CHECKSUM_CRC32 else 'none',
            'server_version': decoder.format.server_version}


# ---------------------------------------------------------------- payloads

def decode_rotate(event):
    position, = struct.unpack_from('<Q', event.body)
    return {'position': position, 'name': event.body[8:].decode('utf8')}


# Fixed-size status variables.  Sizes come from the documented layouts and, where the
# documentation is silent (21, 128-131), from the bytes the live servers write; the
# decoder must consume the whole block exactly, which the live corpus tests check.
_QUERY_STATUS_FIXED = {0: 4, 1: 8, 3: 4, 4: 6, 7: 2, 8: 2, 9: 8, 10: 4, 13: 3, 14: 4, 15: 8, 16: 1, 17: 8,
                       18: 2, 19: 1, 20: 1, 21: 1, 128: 3, 129: 8, 130: 1}
_QUERY_STATUS_NAMES = {0: 'flags2', 1: 'sql_mode', 3: 'auto_increment', 4: 'charset', 7: 'lc_time_names',
                       8: 'charset_database', 9: 'table_map_for_update', 10: 'master_data_written',
                       13: 'microseconds', 14: 'commit_ts', 15: 'commit_ts2', 16: 'explicit_defaults_for_timestamp',
                       17: 'ddl_logged_with_xid', 18: 'default_collation_for_utf8mb4',
                       19: 'sql_require_primary_key', 20: 'default_table_encryption', 21: 'status_21', 128: 'hrnow',
                       129: 'xid', 130: 'gtid_flags3'}


def decode_query(event):
    body = event.body
    if len(body) < 13:
        raise BinlogFormatError('Query event is truncated')
    thread_id, elapsed, db_length, error_code, status_length = struct.unpack_from('<IIBHH', body)
    start = 13
    status = body[start:start + status_length]
    if len(status) != status_length:
        raise BinlogFormatError('Query status variables are truncated')
    variables = {}
    cursor = 0
    while cursor < len(status):
        code = status[cursor]
        cursor += 1
        if code in _QUERY_STATUS_FIXED:
            length = _QUERY_STATUS_FIXED[code]
            value = status[cursor:cursor + length]
        elif code == 2:      # catalog (length-prefixed, zero terminated)
            length = status[cursor] + 2
            value = status[cursor + 1:cursor + length - 1]
        elif code == 5:      # time zone
            length = status[cursor] + 1
            value = status[cursor + 1:cursor + length]
        elif code == 6:      # catalog_nz
            length = status[cursor] + 1
            value = status[cursor + 1:cursor + length]
        elif code == 11:     # invoker: user and host, each length-prefixed
            user_length = status[cursor]
            host_length = status[cursor + 1 + user_length]
            length = 2 + user_length + host_length
            value = (status[cursor + 1:cursor + 1 + user_length],
                     status[cursor + 2 + user_length:cursor + 2 + user_length + host_length])
        elif code == 131:    # MariaDB character-set/collation map: count, then 4 bytes per entry
            length = 1 + 4 * status[cursor]
            value = status[cursor:cursor + length]
        elif code == 12:     # updated db names
            count = status[cursor]
            names = []
            offset = cursor + 1
            # 254 marks "more databases than the event lists" (DROP DATABASE writes it); no names follow.
            for _ in range(0 if count == 254 else count):
                end = status.index(b'\0', offset)
                names.append(status[offset:end])
                offset = end + 1
            length = offset - cursor
            value = names
        else:
            raise BinlogFormatError('Unknown query status variable %d' % code)
        if isinstance(value, bytes) and len(value) != length and code not in {2, 5, 6}:
            raise BinlogFormatError('Query status variable %d is truncated' % code)
        variables[_QUERY_STATUS_NAMES.get(code, {2: 'catalog', 5: 'time_zone', 6: 'catalog_nz', 11: 'invoker',
                                               12: 'updated_db_names', 131: 'charset_collations'}.get(code))] = value
        cursor += length
    database = body[start + status_length:start + status_length + db_length]
    text = body[start + status_length + db_length + 1:]
    if len(database) != db_length:
        raise BinlogFormatError('Query database name is truncated')
    decoded = {'thread_id': thread_id, 'elapsed': elapsed, 'database': database, 'error_code': error_code,
               'sql': text, 'status': variables}
    if 'charset' in variables:
        client, connection, server = struct.unpack('<HHH', variables['charset'])
        decoded['charset'] = {'client': client, 'connection': connection, 'server': server}
    if 'sql_mode' in variables:
        decoded['sql_mode'] = struct.unpack('<Q', variables['sql_mode'])[0]
    if 'flags2' in variables:
        decoded['flags2'] = struct.unpack('<I', variables['flags2'])[0]
    if 'auto_increment' in variables:
        decoded['auto_increment'] = struct.unpack('<HH', variables['auto_increment'])
    if 'microseconds' in variables or 'hrnow' in variables:
        raw = variables.get('microseconds') or variables['hrnow']
        decoded['microseconds'] = int.from_bytes(raw, 'little')
    if 'time_zone' in variables:
        decoded['time_zone'] = variables['time_zone'].decode('ascii', 'replace')
    return decoded


def _uuid(raw):
    hexed = raw.hex()
    return '-'.join((hexed[:8], hexed[8:12], hexed[12:16], hexed[16:20], hexed[20:]))


def decode_gtid(event):
    """MySQL GTID / ANONYMOUS_GTID, or MariaDB GTID, as a dict."""
    body = event.body
    if event.type_code == 162:
        sequence, domain, flags = struct.unpack_from('<QIB', body)
        return {'engine': 'mariadb', 'domain': domain, 'server_id': event.server_id, 'sequence': sequence,
                'flags': flags, 'text': '%d-%d-%d' % (domain, event.server_id, sequence)}
    if event.type_code == 42:
        raise BinlogFormatError('Tagged GTID events are not supported by this reader')
    if event.type_code not in (33, 34):
        raise BinlogFormatError('Event is not a GTID event')
    flags = body[0]
    sid = _uuid(body[1:17])
    number, = struct.unpack_from('<Q', body, 17)
    decoded = {'engine': 'mysql', 'flags': flags, 'uuid': sid, 'number': number,
               'text': None if event.type_code == 34 else '%s:%d' % (sid, number), 'anonymous': event.type_code == 34}
    if len(body) >= 42 and body[25] == 2:
        decoded['last_committed'], decoded['sequence_number'] = struct.unpack_from('<qq', body, 26)
    return decoded


def decode_previous_gtids(event):
    """MySQL PREVIOUS_GTIDS as ``{uuid: [(first, last_inclusive), ...]}``."""
    body = event.body
    if len(body) < 8:
        raise BinlogFormatError('Previous-GTIDs event is truncated')
    count, = struct.unpack_from('<Q', body)
    cursor = 8
    result = {}
    for _ in range(count):
        if cursor + 24 > len(body):
            raise BinlogFormatError('Previous-GTIDs layout is not the classic untagged form')
        sid = _uuid(body[cursor:cursor + 16])
        intervals, = struct.unpack_from('<Q', body, cursor + 16)
        cursor += 24
        if intervals > (len(body) - cursor) // 16 or sid in result:
            raise BinlogFormatError('Previous-GTIDs layout is not the classic untagged form')
        ranges = []
        for _ in range(intervals):
            first, after = struct.unpack_from('<QQ', body, cursor)
            if first < 1 or after <= first:
                raise BinlogFormatError('Previous-GTIDs interval is invalid')
            ranges.append((first, after - 1))
            cursor += 16
        result[sid] = ranges
    if cursor != len(body):
        raise BinlogFormatError('Previous-GTIDs layout is not the classic untagged form')
    return result


def decode_mariadb_gtid_list(event):
    count = struct.unpack_from('<I', event.body)[0] & 0x0FFFFFFF
    out = []
    for index in range(count):
        domain, server, sequence = struct.unpack_from('<IIQ', event.body, 4 + 16 * index)
        out.append('%d-%d-%d' % (domain, server, sequence))
    return out


def decode_xid(event):
    return struct.unpack_from('<Q', event.body)[0]


def decode_table_map(event):
    body = event.body
    table_id = int.from_bytes(body[:6], 'little')
    flags, schema_length = struct.unpack_from('<HB', body, 6)
    schema = body[9:9 + schema_length]
    cursor = 9 + schema_length + 1
    table_length = body[cursor]
    table = body[cursor + 1:cursor + 1 + table_length]
    return {'table_id': table_id, 'flags': flags, 'schema': schema, 'table': table}


def rows_table_id(event):
    if event.type_code not in ROWS_EVENTS:
        raise BinlogFormatError('Event is not a row event')
    return int.from_bytes(event.body[:6], 'little')


# ---------------------------------------------------------------- GTID sets

@dataclass
class GtidSet:
    """MySQL GTID set (``uuid:1-5:7,uuid2:3``) with membership tests."""
    ranges: dict = field(default_factory=dict)

    @classmethod
    def parse(cls, text):
        result = cls()
        for chunk in (text or '').replace('\n', '').split(','):
            chunk = chunk.strip()
            if not chunk:
                continue
            parts = chunk.split(':')
            sid = parts[0].lower()
            if len(sid) != 36:
                raise BinlogFormatError('GTID set holds an invalid UUID')
            for part in parts[1:]:
                low, _, high = part.partition('-')
                if not low.isdigit() or (high and not high.isdigit()):
                    raise BinlogFormatError('GTID set holds an invalid interval')
                result.ranges.setdefault(sid, []).append((int(low), int(high or low)))
        return result

    def contains(self, sid, number):
        return any(low <= number <= high for low, high in self.ranges.get(sid.lower(), ()))

    def __bool__(self):
        return bool(self.ranges)


def gtid_set_from_previous(decoded):
    result = GtidSet()
    for sid, ranges in decoded.items():
        result.ranges[sid] = list(ranges)
    return result
