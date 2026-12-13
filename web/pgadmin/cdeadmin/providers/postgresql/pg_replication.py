"""Native PostgreSQL replication-protocol client (libpq through `psycopg.pq`).

Opens a `replication=true` connection and runs walsender commands
(`IDENTIFY_SYSTEM`, `SHOW`, `CREATE_REPLICATION_SLOT`, `UPLOAD_MANIFEST`,
`BASE_BACKUP`, `START_REPLICATION`).  A walsender answers with several result
sets and COPY streams per command, which the ordinary cursor API cannot
follow, so this module drives libpq's result loop directly.  `WalStreamer` is a
real thread with its own connection: it receives write-ahead log into segment
files while the base backup is copied on the calling thread.
"""
import os
import select
import struct
import threading
import time

from psycopg import pq
from psycopg.conninfo import make_conninfo

EPOCH_OFFSET_US = 946684800 * 1000000       # 1970-01-01 to 2000-01-01
_U64 = struct.Struct('>Q')
_WAL_HEAD = struct.Struct('>QQQ')
_STATUS = struct.Struct('>cQQQQB')


class ReplicationError(RuntimeError):
    """The server refused a replication command, or the stream broke."""

    def __init__(self, message, sqlstate=None):
        super().__init__(message)
        self.sqlstate = sqlstate


def literal(value):
    """Quote a replication-grammar string literal (only the quote is special)."""
    text = str(value)
    if '\x00' in text:
        raise ReplicationError('Replication option values cannot contain NUL')
    return "'" + text.replace("'", "''") + "'"


def identifier(value):
    text = str(value)
    if '\x00' in text:
        raise ReplicationError('Replication identifiers cannot contain NUL')
    return '"' + text.replace('"', '""') + '"'


def _text(value):
    return None if value is None else bytes(value).decode('utf8')


def _error(result, fallback):
    message = result.error_message.decode('utf8', 'replace').strip() if result is not None else fallback
    state = result.error_field(pq.DiagnosticField.SQLSTATE) if result is not None else None
    return ReplicationError(message or fallback, state.decode('ascii') if state else None)


class ReplicationConnection:
    def __init__(self, parameters, *, application_name='ScratchRobin native backup', connect_timeout=15):
        values = {key: value for key, value in dict(parameters).items()
                  if key not in {'service', 'passfile', 'replication', 'fallback_application_name', 'dbname'} and value not in (None, '')}
        values.setdefault('connect_timeout', connect_timeout)
        values['application_name'] = application_name
        self.conninfo = make_conninfo('', replication='true', **{key: str(value) for key, value in values.items()})
        self.pgconn = pq.PGconn.connect(self.conninfo.encode('utf8'))
        if self.pgconn.status != pq.ConnStatus.OK:
            message = self.pgconn.error_message.decode('utf8', 'replace').strip()
            self.pgconn.finish()
            raise ReplicationError('Replication connection failed: ' + message)
        self.server_version = self.pgconn.server_version
        self._cancel = threading.Lock()

    def close(self):
        if self.pgconn.status != pq.ConnStatus.BAD:
            self.pgconn.finish()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def request_cancel(self):
        """Ask the server to abandon the running command (safe from another thread)."""
        with self._cancel:
            try:
                self.pgconn.get_cancel().cancel()
            except Exception:
                pass

    def send(self, command):
        self.pgconn.send_query(command.encode('utf8'))

    def results(self):
        """Yield libpq results of the command in flight until it is finished."""
        while True:
            result = self.pgconn.get_result()
            if result is None:
                return
            yield result

    def simple(self, command):
        """Run a command returning one tuple result; rows are lists of text values."""
        self.send(command)
        rows = []
        failure = None
        for result in self.results():
            status = result.status
            if status == pq.ExecStatus.TUPLES_OK:
                rows = [[_text(result.get_value(row, column)) for column in range(result.nfields)] for row in range(result.ntuples)]
            elif status in (pq.ExecStatus.FATAL_ERROR, pq.ExecStatus.BAD_RESPONSE):
                failure = _error(result, command.split()[0] + ' failed')
        if failure:
            raise failure
        return rows

    def identify(self):
        row = self.simple('IDENTIFY_SYSTEM')[0]
        return {'system_identifier': row[0], 'timeline': int(row[1]), 'xlogpos': row[2], 'dbname': row[3]}

    def show(self, name):
        return self.simple('SHOW ' + name)[0][0]

    def copy_chunks(self, cancelled=None):
        """Yield the data messages of the COPY OUT in flight until its end."""
        while True:
            if cancelled is not None and cancelled():
                self.request_cancel()
                raise ReplicationError('The operation was cancelled')
            size, data = self.pgconn.get_copy_data(0)
            if size == -1:
                return
            if size < 0:
                raise ReplicationError('Replication stream failed: ' + self.pgconn.error_message.decode('utf8', 'replace').strip())
            yield bytes(data)

    def upload(self, command, payload, chunk=65536):
        """Run an `UPLOAD_MANIFEST`-style command that expects COPY IN data."""
        self.send(command)
        result = self.pgconn.get_result()
        if result is None or result.status != pq.ExecStatus.COPY_IN:
            raise _error(result, 'The server did not accept the upload')
        for start in range(0, len(payload), chunk):
            self.pgconn.put_copy_data(payload[start:start + chunk])
        self.pgconn.put_copy_end()
        failure = None
        for finished in self.results():
            if finished.status in (pq.ExecStatus.FATAL_ERROR, pq.ExecStatus.BAD_RESPONSE):
                failure = _error(finished, 'The uploaded manifest was refused')
        if failure:
            raise failure


class WalStreamer(threading.Thread):
    """Receive WAL on its own connection into `<directory>/<segment>` files.

    The streamer starts at the beginning of the segment holding `start`, as
    `pg_basebackup` does, and stops once WAL through the position given to
    `stop_at` has been written and flushed.
    """

    def __init__(self, parameters, directory, *, start, timeline, segment_size, slot=None, sync=True, temporary_slot=False):
        super().__init__(name='pg-wal-stream', daemon=True)
        self.parameters, self.directory = parameters, directory
        self.start_lsn = start - start % segment_size
        self.timeline, self.segment_size, self.slot, self.sync = timeline, segment_size, slot, sync
        self.temporary_slot = temporary_slot
        self.written = self.start_lsn
        self.error = None
        self.segments = []
        self._stop_at = None
        self._abort = threading.Event()
        self.connection = None

    def stop_at(self, lsn):
        self._stop_at = lsn

    def abort(self):
        self._abort.set()
        if self.connection is not None:
            self.connection.request_cancel()

    def _segment_path(self, segment):
        from .pg_wal_reader import segment_name
        return os.path.join(self.directory, segment_name(self.timeline, segment, self.segment_size))

    def _open(self, segment):
        path = self._segment_path(segment)
        stream = open(path, 'wb')
        stream.truncate(self.segment_size)
        self.segments.append(os.path.basename(path))
        return stream

    def _status(self, connection, flush, reply):
        now = int(time.time() * 1000000) - EPOCH_OFFSET_US
        connection.pgconn.put_copy_data(_STATUS.pack(b'r', flush, flush, flush, now, 1 if reply else 0))
        connection.pgconn.flush()

    def run(self):
        try:
            self._stream()
        except BaseException as error:    # reported to the owner thread
            self.error = error
        finally:
            if self.connection is not None:
                self.connection.close()

    def _stream(self):
        self.connection = connection = ReplicationConnection(self.parameters, application_name='ScratchRobin native backup WAL')
        if self.temporary_slot:
            connection.simple('CREATE_REPLICATION_SLOT %s TEMPORARY PHYSICAL (RESERVE_WAL)' % identifier(self.slot))
        slot = (' SLOT ' + identifier(self.slot)) if self.slot else ''
        connection.send('START_REPLICATION%s PHYSICAL %X/%X TIMELINE %d' % (
            slot, self.start_lsn >> 32, self.start_lsn & 0xFFFFFFFF, self.timeline))
        result = connection.pgconn.get_result()
        if result is None or result.status != pq.ExecStatus.COPY_BOTH:
            raise _error(result, 'The server refused to stream WAL')
        os.makedirs(self.directory, exist_ok=True)
        current, stream, finishing = None, None, False
        pgconn = connection.pgconn
        try:
            while True:
                if self._abort.is_set():
                    raise ReplicationError('The WAL stream was cancelled')
                pgconn.consume_input()
                size, data = pgconn.get_copy_data(1)
                if size == 0:
                    if finishing:
                        pass
                    select.select([pgconn.socket], [], [], 0.25)
                    if self._stop_at is not None and not finishing and self.written >= self._stop_at:
                        pgconn.put_copy_end()
                        pgconn.flush()
                        finishing = True
                    continue
                if size == -1:
                    break
                if size < 0:
                    raise ReplicationError('WAL stream failed: ' + pgconn.error_message.decode('utf8', 'replace').strip())
                data = bytes(data)
                kind = data[:1]
                if kind == b'k':
                    if data[17] and not finishing:
                        self._status(connection, self.written, False)
                elif kind == b'w':
                    position, _sender, _clock = _WAL_HEAD.unpack_from(data, 1)
                    body = memoryview(data)[25:]
                    while len(body):
                        segment, offset = divmod(position, self.segment_size)
                        if current != segment:
                            if stream is not None:
                                self._close(stream)
                            stream = self._open(segment)
                            current = segment
                        take = min(len(body), self.segment_size - offset)
                        stream.seek(offset)
                        stream.write(body[:take])
                        position += take
                        body = body[take:]
                    if position > self.written:
                        self.written = position
                    if self._stop_at is not None and self.written >= self._stop_at and not finishing:
                        pgconn.put_copy_end()
                        pgconn.flush()
                        finishing = True
            for result in connection.results():
                if result.status in (pq.ExecStatus.FATAL_ERROR, pq.ExecStatus.BAD_RESPONSE):
                    raise _error(result, 'WAL streaming ended with an error')
        finally:
            if stream is not None:
                self._close(stream)

    def _close(self, stream):
        stream.flush()
        if self.sync:
            os.fsync(stream.fileno())
        stream.close()
