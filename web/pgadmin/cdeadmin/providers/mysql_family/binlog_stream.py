"""Binary-log retrieval over the replication protocol (UT-07), no vendor tool.

``COM_BINLOG_DUMP`` and ``COM_BINLOG_DUMP_GTID`` are sent on a dedicated
connection made by the pure-Python MySQL connector, whose authenticated socket
carries the command packets.  Authentication, TLS and compression are therefore
the connector's.  The connection is single-purpose: after the dump command the
server owns it until the stream ends or the connection is closed.

Real threads: :class:`BinlogReceiver` runs its stream on its own thread and is
stopped by closing the socket, which unblocks the reader at once.
"""
import os
import socket
import struct
import threading

from .binlog_format import (BinlogFormatError, CHECKSUM_CRC32, CHECKSUM_NONE, EventDecoder, MAGIC, GtidSet,
                            decode_rotate)

COM_BINLOG_DUMP = 0x12
COM_BINLOG_DUMP_GTID = 0x1E
BINLOG_DUMP_NON_BLOCK = 1
BINLOG_THROUGH_GTID = 4
BINLOG_SEND_ANNOTATE_ROWS = 2        # MariaDB: ask for ANNOTATE_ROWS events (the file has them)
DEFAULT_MAX_PACKET = 0xFFFFFF


class BinlogStreamError(RuntimeError):
    """The server refused the dump or the stream ended abnormally."""

    def __init__(self, message, code=None, sqlstate=None):
        super().__init__(message)
        self.code = code
        self.sqlstate = sqlstate


def connect(**options):
    """Open a pure-Python connector connection suitable for a dump."""
    from mysql.connector import connect as native_connect
    options = dict(options)
    options['use_pure'] = True
    options.setdefault('autocommit', True)
    return native_connect(**options)


def _error(payload):
    code, = struct.unpack_from('<H', payload, 1)
    state = ''
    text = payload[3:]
    if text[:1] == b'#':
        state = text[1:6].decode('ascii', 'replace')
        text = text[6:]
    return BinlogStreamError(text.decode('utf8', 'replace'), code, state or None)


def _payload(socket_):
    packet = socket_.recv()
    return bytes(packet[4:])


def prepare_session(connection, engine, *, gtid_state=None):
    """Session settings the server expects before a dump."""
    cursor = connection.cursor()
    try:
        cursor.execute('SET @master_binlog_checksum=@@global.binlog_checksum')
        if engine == 'mariadb':
            cursor.execute('SET @mariadb_slave_capability=4')
            if gtid_state:
                cursor.execute("SET @slave_connect_state='" + gtid_state.replace("'", "''") + "'")
                cursor.execute("SET @slave_gtid_strict_mode=1")
    finally:
        cursor.close()


def closed_logs(connection):
    cursor = connection.cursor()
    try:
        cursor.execute('SHOW BINARY LOGS')
        return [(row[0], int(row[1])) for row in cursor.fetchall()]
    finally:
        cursor.close()


def encode_gtid_set(gtids):
    """Binary GTID set for COM_BINLOG_DUMP_GTID (classic untagged encoding)."""
    out = [struct.pack('<Q', len(gtids.ranges))]
    for sid, ranges in sorted(gtids.ranges.items()):
        out.append(bytes.fromhex(sid.replace('-', '')))
        out.append(struct.pack('<Q', len(ranges)))
        for low, high in ranges:
            out.append(struct.pack('<QQ', low, high + 1))
    return b''.join(out)


class BinlogStream:
    """One dump of one server, iterated as raw events.

    ``server_id`` must be unique among the server's replicas.  ``non_block``
    ends the stream at the current end of the log instead of waiting.
    """

    def __init__(self, connection, engine, file_name, position=4, *, server_id, non_block=True,
                 gtid=None, cancel=None):
        if engine not in {'mysql', 'mariadb'}:
            raise ValueError('Select the mysql or mariadb engine')
        if not isinstance(server_id, int) or not 1 <= server_id <= 0xFFFFFFFF:
            raise ValueError('Select a replica server id between 1 and 4294967295')
        self.connection = connection
        self.engine = engine
        self.file_name = file_name
        self.position = position
        self.server_id = server_id
        self.non_block = non_block
        self.gtid = gtid
        self.cancel = cancel
        self._socket = None
        cursor = connection.cursor()
        try:
            cursor.execute('SELECT @@global.binlog_checksum')
            self.checksum = CHECKSUM_NONE if str(cursor.fetchone()[0]).upper() == 'NONE' else CHECKSUM_CRC32
        finally:
            cursor.close()

    def decoder(self, *, verify=True):
        return EventDecoder(verify=verify, allow_fake_rotate=True, fake_rotate_checksum=self.checksum)

    def _send_dump(self):
        flags = BINLOG_DUMP_NON_BLOCK if self.non_block else 0
        if self.engine == 'mariadb':
            flags |= BINLOG_SEND_ANNOTATE_ROWS
        name = self.file_name.encode('utf8')
        if self.engine == 'mysql' and self.gtid is not None:
            data = encode_gtid_set(self.gtid)
            command = struct.pack('<BHII', COM_BINLOG_DUMP_GTID, flags | BINLOG_THROUGH_GTID, self.server_id,
                                  len(name)) + name + struct.pack('<QI', self.position, len(data)) + data
        else:
            command = struct.pack('<BIHI', COM_BINLOG_DUMP, self.position, flags, self.server_id) + name
        self._socket.send(command, 0)

    def close(self):
        connection, self.connection = self.connection, None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass

    def abort(self):
        """Wake a reader blocked in another thread, then drop the connection.

        Shutting the socket down makes the blocked read fail at once; a plain
        ``close`` would wait behind the reader.
        """
        connection = self.connection
        if connection is not None:
            try:
                connection._socket.sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
        self.close()

    def raw_events(self):
        """Yield ``bytes`` for every event the server sends, in order."""
        self._socket = self.connection._socket
        self._send_dump()
        while True:
            if self.cancel is not None and self.cancel.is_set():
                raise InterruptedError('Binary-log stream cancelled')
            payload = _payload(self._socket)
            lead = payload[:1]
            if lead == b'\xff':
                raise _error(payload)
            if lead == b'\xfe' and len(payload) < 9:
                return
            if lead != b'\x00':
                raise BinlogStreamError('Unexpected replication packet')
            yield payload[1:]

    def events(self, *, verify=True):
        decoder = self.decoder(verify=verify)
        for raw in self.raw_events():
            yield decoder.decode(raw)


def dump_closed_log(connection, engine, file_name, destination, *, server_id, expected_size=None, cancel=None,
                    verify=True):
    """Retrieve one complete closed log (the connection is consumed) into ``destination`` byte-exactly.

    The stream opens with an artificial ROTATE, then the real FORMAT_DESCRIPTION
    and the rest of the file.  The artificial event is not part of the file and
    is dropped.  The file is written with the magic number first and is complete
    only when the stream reaches the next artificial rotate (or its end) and the
    written size matches ``expected_size`` (from ``SHOW BINARY LOGS``, minus the encryption header for
    encrypted MySQL logs).
    """
    stream = BinlogStream(connection, engine, file_name, 4, server_id=server_id, non_block=True, cancel=cancel)
    decoder = stream.decoder(verify=verify)
    written = 4
    counted = 0
    with open(destination, 'xb') as out:
        os.chmod(destination, 0o600)
        out.write(MAGIC)
        first = True
        for raw in stream.raw_events():
            event = decoder.decode(raw)
            if first:
                first = False
                if event.type_code != 4 or event.timestamp != 0:
                    raise BinlogStreamError('The server did not open the stream with its artificial rotate')
                continue
            if event.type_code == 4 and event.timestamp == 0:
                # The server moves on to the next log with a new artificial rotate:
                # this file is complete.  The connection is consumed by the dump.
                break
            out.write(raw)
            written += len(raw)
            counted += 1
        out.flush()
        os.fsync(out.fileno())
    if decoder.format is None:
        raise BinlogStreamError('The stream held no format description')
    if expected_size is not None and written != expected_size:
        raise BinlogStreamError('Retrieved log length %d differs from the server file length %d' %
                                (written, expected_size))
    return {'bytes': written, 'events': counted + 0, 'checksum_algorithm': decoder.format.checksum,
            'server_version': decoder.format.server_version}


class BinlogReceiver(threading.Thread):
    """Continuous receiver: tails the server and writes files as it goes.

    Runs on its own thread.  ``stop()`` closes the connection, which wakes the
    blocked read.  The file set it produces matches the server's: one file per
    server log, named as the server names it, each starting with magic and the
    real format description.
    """

    def __init__(self, connection, engine, start_file, directory, *, server_id, on_event=None, position=4):
        super().__init__(name='binlog-receiver', daemon=True)
        self.stream = BinlogStream(connection, engine, start_file, position, server_id=server_id, non_block=False)
        self.directory = directory
        self.on_event = on_event
        self.error = None
        self.files = []
        self._lock = threading.Lock()
        self._stopped = threading.Event()

    def stop(self):
        self._stopped.set()
        self.stream.abort()

    def run(self):
        decoder = self.stream.decoder()
        out = None
        current = None
        try:
            for raw in self.stream.raw_events():
                event = decoder.decode(raw)
                if event.type_code == 4 and event.timestamp == 0:
                    name = decode_rotate(event)['name']
                    if out is not None:
                        out.close()
                    current = os.path.join(self.directory, name)
                    out = open(current, 'xb')
                    os.chmod(current, 0o600)
                    out.write(MAGIC)
                    with self._lock:
                        self.files.append(name)
                    continue
                if out is None:
                    raise BinlogStreamError('The stream wrote an event before naming its file')
                out.write(raw)
                out.flush()
                if self.on_event is not None:
                    self.on_event(event, current)
        except Exception as error:     # noqa: BLE001 - surfaced through .error
            if not self._stopped.is_set():
                self.error = error
        finally:
            if out is not None:
                out.close()

    def published(self):
        with self._lock:
            return list(self.files)
