"""Turn archived binary-log files into executable statements (UT-07).

Replaces ``mysqlbinlog`` decoding for replay, clean-room: the statements are
built from the documented event layouts and run through the connector.  Row
events are not decoded; the pair (TABLE_MAP, ROWS) is handed to the server's
own ``BINLOG '<base64>'`` statement, exactly the contract that statement exists
for.

Selection semantics (defined here, verified against live replay):

* ``start_position`` applies to the first file: events that start before it are
  not replayed (it must be an event boundary).
* ``stop_position`` applies to the last file: the first event that starts at or
  after it ends the replay.  For group-boundary stops, pass the position of the
  next group's GTID event.
* ``exclude_gtids`` drops every MySQL transaction group whose GTID is in the
  set; MariaDB groups are dropped when the ``domain-server-sequence`` string is
  in ``exclude_mariadb``.

Every event kind that cannot be replayed exactly raises
:class:`ReplayUnsupported`; nothing is skipped silently.  Statement-format
LOAD DATA, incidents, XA and compressed MariaDB events are in that set.
"""
import base64
from dataclasses import dataclass
import re
import struct

from . import binlog_format as fmt
from .binlog_format import BinlogFormatError, EventDecoder, GtidSet


class ReplayUnsupported(BinlogFormatError):
    """The log holds an event this reader cannot replay exactly."""


@dataclass(frozen=True)
class Statement:
    sql: bytes
    file: str
    position: int
    kind: str           # 'session', 'statement', 'rows', 'format', 'group_begin', 'group_end'


_UNSUPPORTED = {
    6: 'legacy LOAD', 8: 'CREATE_FILE', 9: 'statement-format LOAD DATA (APPEND_BLOCK)', 10: 'EXEC_LOAD',
    11: 'DELETE_FILE', 12: 'NEW_LOAD', 17: 'statement-format LOAD DATA (BEGIN_LOAD_QUERY)',
    18: 'statement-format LOAD DATA (EXECUTE_LOAD_QUERY)', 26: 'INCIDENT', 38: 'XA_PREPARE',
    42: 'tagged GTID', 165: 'compressed query', 166: 'compressed rows', 167: 'compressed rows',
    168: 'compressed rows', 169: 'compressed rows', 170: 'compressed rows', 171: 'compressed rows',
    20: 'pre-GA rows', 21: 'pre-GA rows', 22: 'pre-GA rows',
}
_INFORMATIONAL = {4, 3, 27, 41, 28, 29, 35, 36, 37, 160, 161, 163, 164}
_STMT_END = 0x0001
# The event's database is the writer's default database.  CREATE/DROP DATABASE
# name their own target, which may not exist at replay time, so no USE precedes
# them (observed: the writer records the named database in the event).
_DATABASE_DDL = re.compile(rb'\A(?:\s|/\*.*?\*/)*(?:CREATE|DROP)\s+(?:OR\s+REPLACE\s+)?(?:DATABASE|SCHEMA)\b',
                           re.IGNORECASE | re.DOTALL)


def _lenenc(data, offset):
    first = data[offset]
    if first < 251:
        return first, offset + 1
    if first == 252:
        return int.from_bytes(data[offset + 1:offset + 3], 'little'), offset + 3
    if first == 253:
        return int.from_bytes(data[offset + 1:offset + 4], 'little'), offset + 4
    if first == 254:
        return int.from_bytes(data[offset + 1:offset + 9], 'little'), offset + 9
    raise BinlogFormatError('Invalid length-encoded integer')


def _binlog_statement(*raw_events):
    return b"BINLOG '" + base64.b64encode(b''.join(raw_events)) + b"'"


def quote(name):
    return b'`' + name.replace(b'`', b'``') + b'`'


def fetch_collations(connection):
    """``{collation id: (character set, collation)}`` as the target knows them."""
    cursor = connection.cursor()
    try:
        cursor.execute('SELECT ID, CHARACTER_SET_NAME, COLLATION_NAME FROM information_schema.COLLATIONS '
                       'WHERE ID IS NOT NULL')
        return {int(row[0]): (row[1], row[2]) for row in cursor.fetchall()}
    finally:
        cursor.close()


def _query_session(decoded, collations=None, unresolved='refuse', missed=None):
    """SET statements that reproduce the writer's session for one query.

    MySQL accepts collation ids in the session variables; MariaDB needs names, so
    pass ``collations`` (see :func:`fetch_collations`) for it.  An id the target
    cannot name (MariaDB 12 lists its UCA-14.0.0 collations without ids) is
    refused, or with ``unresolved='target_default'`` left to the target's own
    defaults and counted in ``missed`` so the receipt can say so.
    """
    parts = []
    status = decoded['status']
    if 'charset' in decoded:
        c = decoded['charset']
        if collations is None:
            parts.append(b'SET @@session.character_set_client=%d,@@session.collation_connection=%d,'
                         b'@@session.collation_server=%d' % (c['client'], c['connection'], c['server']))
        else:
            try:
                client, connection, server = (collations[c[key]] for key in ('client', 'connection', 'server'))
            except KeyError as error:
                if unresolved != 'target_default':
                    raise ReplayUnsupported('Collation id %s cannot be named on the target' % error.args[0]) from None
                if missed is not None:
                    missed.append(error.args[0])
            else:
                parts.append(("SET @@session.character_set_client='%s',@@session.collation_connection='%s',"
                              "@@session.collation_server='%s'" % (client[0], connection[1], server[1])).encode('ascii'))
    if 'sql_mode' in decoded:
        parts.append(b'SET @@session.sql_mode=%d' % decoded['sql_mode'])
    if 'flags2' in decoded:
        flags = decoded['flags2']
        parts.append(b'SET @@session.foreign_key_checks=%d,@@session.unique_checks=%d,'
                     b'@@session.sql_auto_is_null=%d' % (0 if flags & 0x04000000 else 1,
                                                          0 if flags & 0x08000000 else 1,
                                                          1 if flags & 0x00004000 else 0))
    if 'auto_increment' in decoded:
        increment, offset = decoded['auto_increment']
        parts.append(b'SET @@session.auto_increment_increment=%d,@@session.auto_increment_offset=%d' %
                     (increment, offset))
    if 'time_zone' in decoded:
        parts.append(b"SET @@session.time_zone='" + decoded['time_zone'].replace("'", "''").encode('ascii') + b"'")
    if 'default_collation_for_utf8mb4' in status:
        number, = struct.unpack('<H', status['default_collation_for_utf8mb4'])
        parts.append(b'SET @@session.default_collation_for_utf8mb4=%d' % number)
    return parts


def _user_var(event):
    body = event.body
    name_length, = struct.unpack_from('<I', body)
    name = body[4:4 + name_length]
    cursor = 4 + name_length
    is_null = body[cursor]
    cursor += 1
    target = b'@' + quote(name)
    if is_null:
        return b'SET ' + target + b':=NULL'
    kind = body[cursor]
    charset, length = struct.unpack_from('<II', body, cursor + 1)
    value = body[cursor + 9:cursor + 9 + length]
    if kind == 0:       # STRING
        return b'SET ' + target + b":=_binary X'" + value.hex().encode() + b"'" if charset == 63 else \
            b'SET ' + target + b":=CONVERT(X'" + value.hex().encode() + b"' USING " + b'utf8mb4)'
    if kind == 1 and length == 8:   # REAL
        number, = struct.unpack('<d', value)
        return b'SET ' + target + b':=' + repr(number).encode()
    if kind == 2 and length == 8:   # INT (flags byte says unsigned)
        flags = body[cursor + 9 + length] if len(body) > cursor + 9 + length else 0
        number, = struct.unpack('<Q' if flags & 1 else '<q', value)
        return b'SET ' + target + b':=%d' % number
    raise ReplayUnsupported('User variable of this type cannot be replayed exactly')


def _payload_events(event):
    """Decompress a TRANSACTION_PAYLOAD event into its inner raw events."""
    body = event.body
    cursor = 0
    compression = None
    stored = None
    while True:
        kind, cursor = _lenenc(body, cursor)
        if kind == 0:
            break
        length, cursor = _lenenc(body, cursor)
        value = body[cursor:cursor + length]
        cursor += length
        if kind == 1:
            stored = int.from_bytes(value, 'little')
        elif kind == 2:
            compression, _ = _lenenc(value, 0)
    payload = body[cursor:]
    if stored is not None and stored != len(payload):
        raise BinlogFormatError('Transaction payload length differs from its header')
    if compression == 0:
        from compression import zstd
        payload = zstd.decompress(payload)
    elif compression != 255:
        raise ReplayUnsupported('Unknown transaction payload compression')
    offset = 0
    while offset < len(payload):
        size, = struct.unpack_from('<I', payload, offset + 9)
        yield payload[offset:offset + size]
        offset += size
    if offset != len(payload):
        raise BinlogFormatError('Transaction payload holds a partial event')


class Replayer:
    """Statement generator over an ordered list of archived files."""

    def __init__(self, paths, *, start_position=None, stop_position=None, exclude_gtids=None,
                 exclude_mariadb=(), emit_anonymous_gtid_next=False, collations=None, unresolved_collations='refuse', cancel=None):
        if not paths:
            raise ValueError('Select at least one binary-log file')
        self.paths = list(paths)
        self.start_position = start_position
        self.stop_position = stop_position
        self.exclude = exclude_gtids if isinstance(exclude_gtids, GtidSet) else GtidSet.parse(exclude_gtids)
        self.exclude_mariadb = set(exclude_mariadb)
        self.emit_anonymous = emit_anonymous_gtid_next
        self.collations = collations
        self.unresolved_collations = unresolved_collations
        self.unresolved_collation_ids = []
        self.cancel = cancel
        self.groups = 0
        self.skipped_groups = 0
        self.events = 0

    # -------------------------------------------------------------- files
    def statements(self):
        last = len(self.paths) - 1
        state = {'skip': False, 'pending': [], 'in_group': False, 'gtid_set': False}
        for index, path in enumerate(self.paths):
            with open(path, 'rb') as stream:
                offset = self.start_position if index == 0 else None
                yield from self._file(stream, str(path), offset, self.stop_position if index == last else None,
                                      state)
        if state['pending']:
            raise BinlogFormatError('Row events end without a statement-end flag')
        if state['gtid_set']:
            yield Statement(b'SET @@SESSION.GTID_NEXT=AUTOMATIC', str(self.paths[-1]), -1, 'group_end')

    def _file(self, stream, name, offset, stop, state):
        decoder = EventDecoder(verify=True)
        for event in fmt.read_events(stream, offset=offset, decoder=decoder):
            if self.cancel is not None and self.cancel.is_set():
                raise InterruptedError('Binary-log replay cancelled')
            if stop is not None and event.position >= stop and event.type_code != 15:
                break
            self.events += 1
            yield from self._event(event, name, state, decoder)

    def _event(self, event, name, state, decoder):
        code = event.type_code
        if code == 15:
            yield Statement(_binlog_statement(event.raw), name, event.position, 'format')
            return
        if code in _UNSUPPORTED:
            raise ReplayUnsupported('Cannot replay %s at %s:%d' % (_UNSUPPORTED[code], name, event.position))
        if code in _INFORMATIONAL:
            return
        if code in (33, 34, 162):
            yield from self._start_group(event, name, state)
            return
        if state['skip']:
            return
        if code == 2:
            yield from self._query(event, name)
        elif code == 16:
            yield Statement(b'COMMIT', name, event.position, 'statement')
        elif code == 5:
            kind, value = struct.unpack_from('<BQ', event.body)
            variable = {1: b'LAST_INSERT_ID', 2: b'INSERT_ID'}.get(kind)
            if variable is None:
                raise BinlogFormatError('Unknown INTVAR kind')
            yield Statement(b'SET ' + variable + b'=%d' % value, name, event.position, 'session')
        elif code == 13:
            first, second = struct.unpack_from('<QQ', event.body)
            yield Statement(b'SET @@RAND_SEED1=%d,@@RAND_SEED2=%d' % (first, second), name, event.position, 'session')
        elif code == 14:
            yield Statement(_user_var(event), name, event.position, 'session')
        elif code == 19:
            state['pending'].append(event.raw)
        elif code in fmt.ROWS_EVENTS:
            state['pending'].append(event.raw)
            flags, = struct.unpack_from('<H', event.body, 6)
            if flags & _STMT_END:
                yield Statement(_binlog_statement(*state['pending']), name, event.position, 'rows')
                state['pending'] = []
        elif code == 40:
            inner = EventDecoder(verify=False)
            inner.format = decoder.format and fmt.FormatDescription(
                decoder.format.binlog_version, decoder.format.server_version, decoder.format.created,
                decoder.format.header_length, decoder.format.post_header_lengths, fmt.CHECKSUM_NONE,
                decoder.format.engine)
            for raw in _payload_events(event):
                yield from self._event(inner.decode(raw, event.position), name, state, inner)
        else:
            raise ReplayUnsupported('Cannot replay event %s at %s:%d' % (event.name, name, event.position))

    def _start_group(self, event, name, state):
        if state['gtid_set']:
            yield Statement(b'SET @@SESSION.GTID_NEXT=AUTOMATIC', name, event.position, 'group_end')
        state['in_group'] = True
        state['gtid_set'] = False
        decoded = fmt.decode_gtid(event) if event.type_code != 42 else None
        self.groups += 1
        state['skip'] = False
        if event.type_code == 162:
            if decoded['text'] in self.exclude_mariadb:
                state['skip'] = True
                self.skipped_groups += 1
                return
            yield Statement(b'SET @@session.gtid_domain_id=%d,@@session.server_id=%d,@@session.gtid_seq_no=%d' %
                            (decoded['domain'], decoded['server_id'], decoded['sequence']),
                            name, event.position, 'group_begin')
            return
        if decoded['anonymous']:
            if self.emit_anonymous:
                yield Statement(b"SET @@SESSION.GTID_NEXT='ANONYMOUS'", name, event.position, 'group_begin')
                state['gtid_set'] = True
            return
        if self.exclude.contains(decoded['uuid'], decoded['number']):
            state['skip'] = True
            self.skipped_groups += 1
            return
        state['gtid_set'] = True
        yield Statement(b"SET @@SESSION.GTID_NEXT='" + decoded['text'].encode('ascii') + b"'", name,
                        event.position, 'group_begin')

    def _query(self, event, name):
        decoded = fmt.decode_query(event)
        stamp = b'SET TIMESTAMP=%d' % event.timestamp
        if decoded.get('microseconds'):
            stamp += b'.%06d' % decoded['microseconds']
        yield Statement(stamp, name, event.position, 'session')
        for text in _query_session(decoded, self.collations, self.unresolved_collations, self.unresolved_collation_ids):
            yield Statement(text, name, event.position, 'session')
        if decoded['database'] and not _DATABASE_DDL.match(decoded['sql']):
            yield Statement(b'USE ' + quote(decoded['database']), name, event.position, 'session')
        yield Statement(decoded['sql'], name, event.position, 'statement')


def render_script(statements):
    """Plain text script for review or the SQL tab (``DELIMITER`` guarded)."""
    lines = ['DELIMITER /*!*/;']
    for item in statements:
        if item.sql:
            lines.append(item.sql.decode('utf8', 'backslashreplace') + '/*!*/;')
    lines.append('DELIMITER ;')
    return '\n'.join(lines) + '\n'
