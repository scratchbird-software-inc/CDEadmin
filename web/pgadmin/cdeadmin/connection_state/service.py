##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Where each connection stands, and what changed (foundation F2).

A *connection* is one engine instance as the engine defines it (DM-CONN-06): one
per Firebird database, one per MySQL or MariaDB host and port, one per SQLite or
DuckDB file. This service keeps the live state of every defined connection, turns
the events other parts of Studio report into state changes, and answers the three
questions the rest of the product asks:

* **Summary:** how many are defined, connected, dropped, failed or need
  verification, and by engine, for the user dashboard's Connections tile.
* **Change events:** an ordered stream, so a listener (the attention feed, the
  activity journal, a viewer) learns of a change once and a late listener can ask
  for what it missed.
* **Attention items:** a dropped or failed connection as one item with a stable
  id, so it is raised once, updated, and cleared when the connection returns
  (DM-D16): a *warning*, or *critical* when the connection is tagged Production.

States (words as in ``docs/UI_PATTERNS.md`` section 8a, "A connection"):

``not_connected``      verified or defined, no session open
``connected``          a session is open
``dropped``            an open session was lost; ``reconnecting`` says whether
                       Studio is trying to get it back
``failed``             an attempt to connect failed
``needs_verification`` Studio cannot say what this connection reaches until it is
                       verified again (credentials missing, runtime changed)

The state is live: it is not stored, and a restart starts every connection at
``not_connected`` or ``needs_verification`` from its verification state. Nothing
here opens a connection or reads a credential; other parts report what happened.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional

STATES = ('not_connected', 'connected', 'dropped', 'failed',
          'needs_verification')
EVENTS = ('verified', 'verification_lost', 'verification_failed', 'opened',
          'closed', 'dropped', 'reconnecting', 'recovered', 'gave_up',
          'failed')
ATTENTION_KIND = 'connection.attention'
# Events that come from the session layer. Until one has been reported nothing
# knows which connections have a session open, so the summary says it does not
# know instead of counting zero connected.
SESSION_EVENTS = frozenset({'opened', 'closed', 'dropped', 'reconnecting',
                            'recovered', 'gave_up', 'failed'})
MAX_ERROR = 500
EVENT_BUFFER = 1000
_STATE_AFTER = {
    'verified': 'not_connected',
    'verification_lost': 'needs_verification',
    'verification_failed': 'needs_verification',
    'opened': 'connected',
    'closed': 'not_connected',
    'dropped': 'dropped',
    'reconnecting': 'dropped',
    'recovered': 'connected',
    'gave_up': 'dropped',
    'failed': 'failed',
}


class ConnectionStateError(ValueError):
    """The request is not valid; the message says why."""


def state_after_verification(verification_state):
    """A connection's starting state from its stored verification state."""
    return 'not_connected' if verification_state == 'verified' \
        else 'needs_verification'


def _now():
    return datetime.now(timezone.utc)


def _stamp(moment):
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _clean_error(error):
    if error is None:
        return None
    text = ' '.join(str(error).split())
    return text[:MAX_ERROR] or None


@dataclass
class _Connection:
    connection_id: str
    engine: str
    name: str
    user_id: Optional[int]
    environment_tag: Optional[str]
    state: str
    reconnecting: bool = False
    since: str = ''
    last_error: Optional[str] = None
    dropped_at: Optional[str] = None


@dataclass(frozen=True)
class ChangeEvent:
    seq: int
    connection_id: str
    event: str
    previous: str
    current: str
    at: str
    engine: str
    name: str
    user_id: Optional[int]
    environment_tag: Optional[str]
    error: Optional[str] = None
    reconnecting: bool = False
    attention: Optional[dict] = field(default=None)   # {'action', 'item'}


class ConnectionStateService:
    """Live state of every defined connection, with change events."""

    def __init__(self, clock: Callable[[], datetime] = _now):
        self._clock = clock
        self._lock = threading.RLock()
        self._connections: dict[str, _Connection] = {}
        self._events: deque[ChangeEvent] = deque(maxlen=EVENT_BUFFER)
        self._seq = 0
        self._sessions_reported = False
        self._listeners: list[Callable[[ChangeEvent], None]] = []

    # -- what is defined -----------------------------------------------------------

    def define(self, connection_id, engine, name, *, user_id=None,
               environment_tag=None, verification_state='unverified'):
        """Add a connection, or update its name, engine or tag if it is known.

        A new connection starts ``not_connected`` if it is verified and
        ``needs_verification`` otherwise."""
        if not connection_id or not isinstance(connection_id, str):
            raise ConnectionStateError('A connection has an id.')
        if not engine or not isinstance(engine, str):
            raise ConnectionStateError('A connection has an engine.')
        with self._lock:
            known = self._connections.get(connection_id)
            if known is None:
                self._connections[connection_id] = _Connection(
                    connection_id, engine, name or connection_id, user_id,
                    environment_tag,
                    state_after_verification(verification_state),
                    since=_stamp(self._clock()))
                return
            known.engine, known.name = engine, name or known.name
            known.user_id = user_id if user_id is not None else known.user_id
            self._set_tag_locked(known, environment_tag)

    def set_environment_tag(self, connection_id, environment_tag):
        """A new tag can change the severity of an open attention item."""
        with self._lock:
            known = self._require(connection_id)
            self._set_tag_locked(known, environment_tag)

    def remove(self, connection_id):
        """Forget a connection; an open attention item for it is cleared."""
        with self._lock:
            known = self._connections.pop(connection_id, None)
            if known is None:
                return None
            if self._is_attention(known):
                event = self._emit(known, 'closed', known.state,
                                   'not_connected', attention_action='clear')
                return event
        return None

    def sync(self, definitions):
        """Make the defined set match ``definitions`` (dicts with
        connection_id, engine, name, user_id, environment_tag and
        verification_state): add what is new, update what changed, remove what
        is gone. Live state of what stays is kept."""
        wanted = {}
        for item in definitions:
            wanted[item['connection_id']] = item
        with self._lock:
            for connection_id in [c for c in self._connections
                                  if c not in wanted]:
                self.remove(connection_id)
            for item in wanted.values():
                self.define(
                    item['connection_id'], item['engine'], item.get('name'),
                    user_id=item.get('user_id'),
                    environment_tag=item.get('environment_tag'),
                    verification_state=item.get('verification_state',
                                                'unverified'))

    # -- what happened -------------------------------------------------------------

    def report(self, connection_id, event, *, error=None,
               at: datetime | None = None) -> ChangeEvent | None:
        """Say what happened to a connection.

        Returns the change event, or ``None`` when the state did not change (the
        error of a repeated drop is still kept). ``recovered`` for a connection
        that was not dropped, and ``closed`` for one that was not connected, are
        ignored."""
        if event not in EVENTS:
            raise ConnectionStateError(
                'A connection event is one of: %s.' % ', '.join(EVENTS))
        with self._lock:
            known = self._require(connection_id)
            if event in SESSION_EVENTS:
                self._sessions_reported = True      # even if it changes nothing
            if event == 'recovered' and known.state != 'dropped':
                return None
            if event == 'closed' and known.state not in (
                    'connected', 'dropped'):
                return None
            if event == 'reconnecting' and known.state != 'dropped':
                return None
            if event == 'verified' and known.state == 'connected':
                return None            # verifying a live connection ends nothing
            target = _STATE_AFTER[event]
            reconnecting = event in ('dropped', 'reconnecting')
            if event in ('dropped', 'failed', 'gave_up',
                         'verification_failed') and error is not None:
                known.last_error = _clean_error(error)
            if target == known.state and (
                    target != 'dropped' or known.reconnecting == reconnecting):
                return None
            previous = known.state
            known.state = target
            known.reconnecting = reconnecting if target == 'dropped' else False
            known.since = _stamp(at or self._clock())
            if event == 'dropped':
                known.dropped_at = known.since
            change = self._emit(
                known, event, previous, target,
                attention_action=self._attention_action(previous, known),
                error=known.last_error if target in (
                    'dropped', 'failed', 'needs_verification') else None)
            if target in ('connected', 'not_connected'):
                known.last_error = None
                known.dropped_at = None
            return change

    # -- reading -------------------------------------------------------------------

    def state(self, connection_id):
        with self._lock:
            return self._view(self._require(connection_id))

    def snapshot(self, user_id=None):
        """Every connection's state, optionally one user's."""
        with self._lock:
            return [self._view(c) for c in self._connections.values()
                    if user_id is None or c.user_id in (None, user_id)]

    def summary(self, user_id=None):
        """The counts the Connections tile shows (DM-CONN-06)."""
        rows = self.snapshot(user_id)
        counts = {state: 0 for state in STATES}
        by_engine: dict[str, dict[str, int]] = {}
        for row in rows:
            counts[row['state']] += 1
            engine = by_engine.setdefault(
                row['engine'], {state: 0 for state in STATES})
            engine[row['state']] += 1
        return {
            'defined': len(rows),
            **counts,
            'engines_in_use': len(by_engine),
            # False until the session layer has reported anything: then
            # connected, dropped and failed are not known, not zero.
            'sessions_reported': self._sessions_reported,
            'needs_attention': (counts['dropped'] + counts['failed']
                                + counts['needs_verification']),
            'by_engine': by_engine,
            'as_of': _stamp(self._clock()),
        }

    def attention_items(self, user_id=None):
        """The dropped and failed connections as they stand now (DM-D16)."""
        with self._lock:
            return [self._item(c, self._seq) for c in self._connections.values()
                    if self._is_attention(c)
                    and (user_id is None or c.user_id in (None, user_id))]

    def events_after(self, seq=0):
        """The change events after ``seq``, oldest first, for a late listener."""
        with self._lock:
            return [e for e in self._events if e.seq > seq]

    def subscribe(self, listener):
        """Call ``listener(event)`` for every change; returns a function that
        stops it. A listener that raises does not stop the others."""
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe():
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)
        return unsubscribe

    # -- internals -----------------------------------------------------------------

    def _require(self, connection_id):
        known = self._connections.get(connection_id)
        if known is None:
            raise ConnectionStateError('The connection is not defined.')
        return known

    @staticmethod
    def _is_attention(connection):
        return connection.state in ('dropped', 'failed')

    def _attention_action(self, previous, known):
        was = previous in ('dropped', 'failed')
        now = known.state in ('dropped', 'failed')
        if now and not was:
            return 'raise'
        if now and was:
            return 'update'
        if was and not now:
            return 'clear'
        return None

    def _set_tag_locked(self, known, tag):
        tag = (tag.strip() or None) if isinstance(tag, str) else None
        if tag == known.environment_tag:
            return
        known.environment_tag = tag
        if self._is_attention(known):
            self._emit(known, 'environment_tag_changed', known.state,
                       known.state, attention_action='update',
                       error=known.last_error)

    def _severity(self, connection):
        tag = (connection.environment_tag or '').casefold()
        return 'critical' if tag == 'production' else 'warning'

    def _item(self, connection, seq):
        """The attention item (DM-D16): who, what, when, why, how bad."""
        dropped = connection.state == 'dropped'
        verb = 'dropped its connection' if dropped else 'could not connect'
        return {
            'id': 'connection:%s' % connection.connection_id,
            'kind': ATTENTION_KIND,
            'severity': self._severity(connection),
            'connection_id': connection.connection_id,
            'name': connection.name,
            'engine': connection.engine,
            'environment_tag': connection.environment_tag,
            'state': connection.state,
            'reconnecting': connection.reconnecting,
            'since': connection.dropped_at if dropped and connection.dropped_at
            else connection.since,
            'last_error': connection.last_error,
            'as_of': _stamp(self._clock()),
            'message': '%s %s' % (connection.name, verb),
            'user_id': connection.user_id,
            'seq': seq,
        }

    def _view(self, c):
        return {
            'connection_id': c.connection_id, 'engine': c.engine,
            'name': c.name, 'user_id': c.user_id,
            'environment_tag': c.environment_tag, 'state': c.state,
            'reconnecting': c.reconnecting, 'since': c.since,
            'last_error': c.last_error,
        }

    def _emit(self, known, event, previous, current, *, attention_action=None,
              error=None):
        self._seq += 1
        attention = None
        if attention_action:
            attention = {'action': attention_action,
                         'item': self._item(known, self._seq)}
        change = ChangeEvent(
            seq=self._seq, connection_id=known.connection_id, event=event,
            previous=previous, current=current, at=_stamp(self._clock()),
            engine=known.engine, name=known.name, user_id=known.user_id,
            environment_tag=known.environment_tag, error=error,
            reconnecting=known.reconnecting, attention=attention)
        self._events.append(change)
        for listener in list(self._listeners):
            try:
                listener(change)
            except Exception:  # noqa: BLE001 - one listener never stops others
                pass
        return change


def journal_listener(journal):
    """A listener that writes each change that reached or left a session into the
    user's activity journal (PM-D12). Changes without a user are not journaled:
    the journal is per user."""
    mapping = {'opened': 'opened', 'closed': 'closed', 'dropped': 'dropped',
               'recovered': 'recovered', 'failed': 'failed'}

    def listen(change):
        event = mapping.get(change.event)
        if event is None or change.user_id is None:
            return
        outcome = 'failed' if event in ('dropped', 'failed') else 'info'
        journal.connection_event(
            change.user_id, event, change.connection_id, engine=change.engine,
            target=change.name, outcome=outcome,
            reason=change.error if event in ('dropped', 'failed') else None)
    return listen
