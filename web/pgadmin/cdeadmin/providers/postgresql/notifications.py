"""PostgreSQL LISTEN/NOTIFY on the editor's retained session (docs/en_US/sql_editor_notifications.rst).

The retained connection owns every ``LISTEN``. A handler registered on it only appends to a bounded, memory-only
buffer (NTF-04, NTF-06). A read may also drain an idle connection without blocking (NTF-05). Payloads are data from
other sessions: nothing here logs, journals or truncates them (NTF-07).
"""
import collections
import threading
import time

MAX_ENTRIES = 500
MAX_PAYLOAD_BYTES = 7999  # PostgreSQL rejects 8000 bytes or more.
MAX_CHANNEL_BYTES = 63    # PostgreSQL's identifier limit; longer names are truncated silently by the server.


class NotificationBuffer:
    """Thread-safe ring of received notifications. The handler runs on whichever thread reads the socket."""

    def __init__(self, limit=MAX_ENTRIES):
        self._lock = threading.Lock()
        self._entries = collections.deque()
        self._limit = limit
        self._sequence = 0
        self.dropped = 0
        self.channels = []
        self.channels_known = False

    def append(self, notification):
        entry = {'sequence': 0, 'received_at': time.time(), 'channel': notification.channel,
                 'payload': notification.payload, 'sender_pid': notification.pid}
        with self._lock:
            self._sequence += 1
            entry['sequence'] = self._sequence
            self._entries.append(entry)
            while len(self._entries) > self._limit:
                self._entries.popleft()
                self.dropped += 1

    __call__ = append

    def read(self, after_sequence=0):
        with self._lock:
            return ([dict(entry) for entry in self._entries if entry['sequence'] > after_sequence],
                    self._sequence, self.dropped)

    def clear(self):
        with self._lock:
            self._entries.clear()

    def reset(self):
        """Session lost: the buffer and the listens are gone. Sequence numbers are never reused."""
        with self._lock:
            self._entries.clear()
            self.channels, self.channels_known = [], False


def attach(state):
    """Register the buffer on the state's native connection once. Never raises into the caller."""
    if getattr(state, 'notifications', None) is not None:
        return state.notifications
    try:
        connection = state.connection.conn
        buffer = NotificationBuffer()
        connection.add_notify_handler(buffer)
    except Exception:
        return None
    state.notifications = buffer
    return buffer


def drain(connection):
    """Read pending notifications from an idle connection without waiting. The handler receives them."""
    from psycopg.generators import notifies
    with connection.lock:
        connection.wait(notifies(connection.pgconn), interval=0)


def listening_channels(connection):
    """The session's current listens, or None when asking would start a transaction or disturb one."""
    from psycopg.pq import TransactionStatus
    if connection.info.transaction_status != TransactionStatus.IDLE or not connection.autocommit:
        return None
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_catalog.pg_listening_channels()', binary=False)
        return sorted(row[0] for row in cursor.fetchall())


def read(state, after_sequence, *, executing):
    """The ``notifications_read`` answer for one retained session. ``executing`` is True while a statement owns it."""
    buffer = attach(state)
    if buffer is None:
        return {'entries': [], 'last_sequence': 0, 'dropped': 0, 'channels': [], 'channels_known': False,
                'session_state': 'lost', 'drained': False}
    connection = state.connection.conn
    lost = bool(getattr(state, 'uncertain', False)) or bool(getattr(connection, 'closed', False))
    if lost:
        buffer.reset()
        return {'entries': [], 'last_sequence': buffer.read(0)[1], 'dropped': buffer.dropped, 'channels': [],
                'channels_known': False, 'session_state': 'lost', 'drained': False}
    drained = False
    if not executing:
        try:
            drain(connection)
            drained = True
            found = listening_channels(connection)
            if found is not None:
                buffer.channels, buffer.channels_known = found, True
        except Exception:
            # A failed drain leaves the buffer as it was; the caller reports the failure.
            raise RuntimeError('PostgreSQL notifications could not be read from this session') from None
    entries, last, dropped = buffer.read(after_sequence)
    return {'entries': entries, 'last_sequence': last, 'dropped': dropped, 'channels': list(buffer.channels),
            'channels_known': buffer.channels_known, 'session_state': 'executing' if executing else 'idle',
            'drained': drained}


def clear(state):
    buffer = attach(state)
    if buffer is not None:
        buffer.clear()
    return {'cleared': buffer is not None}
