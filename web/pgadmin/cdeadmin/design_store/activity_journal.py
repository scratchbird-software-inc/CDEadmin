##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The activity journal (foundation F4; docs/PROJECT_MANAGER.md PM-D12, 8.2).

A per-user record of what the user did in Studio: queries run, reviewed changes
applied, connections used or dropped, jobs run, attachments changed. It exists
so an incident timeline, an access review and a report can say what happened
without each module keeping its own account of it.

The rules, all from the owner's decisions:

* **Always on, for the user's own activity** (PM-D12). There is no switch to turn
  it off and no way to write an entry for someone else's activity.
* **Kept 90 days, changeable** per user, 1 to 365 (PM-D12). An entry inside a
  window that was shared with an incident is kept until the share is removed, so
  the incident's timeline can be rebuilt.
* **Visible only to that user and to incident reports they start** (PM-D12). No
  read takes another user's id on the caller's say-so; a report reads through a
  share the owner made.
* **No SQL text, parameter values, credentials or row data by default** (8.2). An
  entry says that a statement ran, on which engine and database, how long it took
  and how it ended, never what it said. The user may include one specific
  statement; doing so is itself an entry. A statement that carries a credential is
  refused, with the same patterns the SQL history uses.
* **An outcome is honest**: ``ok``, ``failed``, ``cancelled``, ``info`` or
  ``unknown`` (the outcome was not learned; it is never turned into ok or failed).

Entries live in their own Firebird file (``activity_journal.fdb``) beside the
design store, so the high-volume record is kept apart from designs and from the
configuration database.
"""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from .firebird_connection import Connection, open_database, table_names
from .identifiers import uuid7
from .service import DesignStoreError, DesignStoreNotFound

SCHEMA_VERSION = 1
DEFAULT_RETENTION_DAYS = 90
MAX_RETENTION_DAYS = 365
OUTCOMES = ('ok', 'failed', 'cancelled', 'info', 'unknown')
MAX_SUMMARY = 300
MAX_ATTRS = 10
MAX_ATTR_VALUE = 200
MAX_STATEMENT_BYTES = 65536
DEFAULT_LIMIT = 200
MAX_LIMIT = 1000

_KIND = re.compile(r'^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$')
_NAME = re.compile(r'^[a-z][a-z0-9_]{0,40}$')
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
# Text that reads as a statement. A bare category word such as SELECT is fine
# (statement_kind); what is refused is the statement itself.
_SQL_START = re.compile(
    r'^\s*(?:select\s+[\*\w(]|insert\s+into|update\s+\S+\s+set|delete\s+from|'
    r'merge\s+into|(?:create|alter|drop|truncate)\s+(?:or\s+replace\s+)?'
    r'(?:temporary\s+|unique\s+|materialized\s+)?(?:table|database|schema|index|'
    r'view|user|role|sequence|trigger|procedure|function)\b|'
    r'grant\s+.+\s+(?:on|to)\b|revoke\s+.+\s+(?:on|from)\b|call\s+\w+\s*\(|'
    r'exec(?:ute)?\s+\w+|with\s+\w+\s+as\s*\(|explain\s+\S)', re.IGNORECASE | re.DOTALL)
_SECRET_NAME = re.compile(
    r'(pass|secret|token|credential|auth|key|cookie|session|bearer)',
    re.IGNORECASE)
_URI_CREDENTIAL = re.compile(r'\b[a-z][a-z0-9+.-]*://[^\s/@]+:[^\s/@]*@',
                             re.IGNORECASE)


class JournalError(DesignStoreError):
    """The entry or request is not accepted; the message says why."""

    code = 'journal_refused'


TABLES: tuple[tuple[str, str], ...] = (
    ('store_meta', """
    CREATE TABLE store_meta (
        meta_key    VARCHAR(80) NOT NULL PRIMARY KEY,
        meta_value  VARCHAR(400) NOT NULL
    )"""),
    ('journal_entry', f"""
    CREATE TABLE journal_entry (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        user_id       INTEGER NOT NULL,
        occurred_at   VARCHAR(40) NOT NULL,
        kind          VARCHAR(60) NOT NULL,
        source        VARCHAR(60) NOT NULL,
        subject_kind  VARCHAR(60),
        subject_id    VARCHAR(200),
        engine        VARCHAR(60),
        target        VARCHAR(300),
        duration_ms   INTEGER,
        outcome       VARCHAR(10) NOT NULL
                      CHECK (outcome IN ({', '.join(repr(o) for o in OUTCOMES)})),
        summary       VARCHAR({MAX_SUMMARY}) DEFAULT '' NOT NULL,
        reference     VARCHAR(200),
        attrs_json    BLOB SUB_TYPE TEXT
    )"""),
    ('journal_statement', """
    CREATE TABLE journal_statement (
        entry_id     VARCHAR(36) NOT NULL PRIMARY KEY
                     REFERENCES journal_entry(id) ON DELETE CASCADE,
        statement    BLOB SUB_TYPE TEXT NOT NULL,
        included_at  VARCHAR(40) NOT NULL
    )"""),
    ('journal_setting', """
    CREATE TABLE journal_setting (
        user_id         INTEGER NOT NULL PRIMARY KEY,
        retention_days  INTEGER NOT NULL
                        CHECK (retention_days >= 1 AND retention_days <= 365)
    )"""),
    ('journal_share', """
    CREATE TABLE journal_share (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        user_id       INTEGER NOT NULL,
        purpose_kind  VARCHAR(60) NOT NULL,
        purpose_id    VARCHAR(200) NOT NULL,
        window_start  VARCHAR(40) NOT NULL,
        window_end    VARCHAR(40) NOT NULL,
        created_at    VARCHAR(40) NOT NULL,
        UNIQUE (user_id, purpose_kind, purpose_id)
    )"""),
)

INDEXES: tuple[tuple[str, str], ...] = (
    ('idx_journal_user_time', 'CREATE INDEX idx_journal_user_time ON journal_entry(user_id, occurred_at)'),
    ('idx_journal_kind', 'CREATE INDEX idx_journal_kind ON journal_entry(user_id, kind, occurred_at)'),
    ('idx_journal_reference', 'CREATE INDEX idx_journal_reference ON journal_entry(reference)'),
    ('idx_journal_share_purpose', 'CREATE INDEX idx_journal_share_purpose ON journal_share(purpose_kind, purpose_id)'),
)


_SELECT = ('SELECT e.*, (SELECT COUNT(*) FROM journal_statement s '
           'WHERE s.entry_id = e.id) AS has_statement FROM journal_entry e')


def default_journal_path() -> str:
    """Resolve the default ``activity_journal.fdb`` beside the design store."""
    explicit = os.environ.get('CDEADMIN_JOURNAL_PATH')
    if explicit:
        return explicit
    from .service import default_store_path
    return str(Path(default_store_path()).with_name('activity_journal.fdb'))


def _apply_schema(conn: Connection) -> None:
    have = table_names(conn)
    for name, ddl in TABLES:
        if name not in have:
            conn.execute(ddl)
    conn.commit()
    existing = {str(r[0]).strip().lower() for r in conn.execute(
        'SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
    for name, ddl in INDEXES:
        if name not in existing:
            conn.execute(ddl)
    conn.commit()
    conn.upsert('store_meta', {'meta_key': 'schema_version'},
                {'meta_value': str(SCHEMA_VERSION)})
    conn.commit()


def utc_text(moment: datetime | None = None) -> str:
    """A UTC time as fixed-width text, so text order is time order."""
    moment = moment or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise JournalError('A time must carry its time zone.')
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _text(value, name, limit, *, required=False):
    if value is None:
        if required:
            raise JournalError('%s is required.' % name)
        return None
    if not isinstance(value, str):
        raise JournalError('%s must be text.' % name)
    if _CONTROL.search(value):
        raise JournalError('%s cannot contain control characters.' % name)
    value = value.strip()
    if required and not value:
        raise JournalError('%s is required.' % name)
    if len(value) > limit:
        raise JournalError('%s is at most %d characters.' % (name, limit))
    return value or None


def _user(user_id):
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise JournalError('A journal entry belongs to a signed-in user.')
    return user_id


def _credential_in(text):
    """Whether the text carries a credential, by the SQL history's own patterns."""
    from pgadmin.cdeadmin.workspace import query_history as h
    return bool(
        h.SENSITIVE.search(text) or h.FIREBIRD_CREDENTIAL_SOURCE.search(text)
        or h.POSTGRESQL_CREDENTIAL_URI.search(text)
        or h.MYSQL_CREDENTIAL_URI.search(text)
        or h.MARIADB_CREDENTIAL_URI.search(text)
        or h.MARIADB_AUTHENTICATION.search(text)
        or h.MYSQL_AUTHENTICATION.search(text) or _URI_CREDENTIAL.search(text))


def _attrs(attrs):
    if attrs is None:
        return None
    if not isinstance(attrs, dict) or len(attrs) > MAX_ATTRS:
        raise JournalError('Details are up to %d short name and value pairs.'
                           % MAX_ATTRS)
    clean = {}
    for key, value in attrs.items():
        if not isinstance(key, str) or not _NAME.match(key):
            raise JournalError('A detail name is lower case letters, digits '
                               'and underscores.')
        if _SECRET_NAME.search(key):
            raise JournalError(
                'A detail named "%s" could carry a secret; the journal never '
                'keeps passwords, keys or tokens.' % key)
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise JournalError('A detail value is text, a number or yes/no.')
        if isinstance(value, str):
            if len(value) > MAX_ATTR_VALUE or _CONTROL.search(value):
                raise JournalError('A detail value is at most %d characters.'
                                   % MAX_ATTR_VALUE)
            if _credential_in(value) or _SQL_START.match(value):
                raise JournalError(
                    'The journal records that something ran, not what it said: '
                    'a detail cannot hold SQL text or a credential.')
        clean[key] = value
    return clean


_SHARED: dict[str, 'ActivityJournal'] = {}
_SHARED_LOCK = threading.Lock()


def shared_journal() -> 'ActivityJournal':
    """The one journal of this process for the default path (the producers write through it)."""
    path = default_journal_path()
    with _SHARED_LOCK:
        found = _SHARED.get(path)
        if found is None:
            found = _SHARED[path] = ActivityJournal(db_path=path)
        return found


class ActivityJournal:
    """Record, read, keep and share a user's activity."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path is not None else default_journal_path()
        self._lock = threading.RLock()
        self._initialized = False

    def _connect(self) -> Connection:
        conn, _created = open_database(self.db_path)
        if not self._initialized:
            try:
                _apply_schema(conn)
            except Exception:
                conn.close()
                raise
            self._initialized = True
        return conn

    def _run(self, work, *, write=False):
        with self._lock:
            conn = self._connect()
            try:
                result = work(conn)
                if write:
                    conn.commit()
                return result
            finally:
                conn.close()

    # -- writing -------------------------------------------------------------

    def record(self, user_id, kind, source, *, summary='', subject_kind=None,
               subject_id=None, engine=None, target=None, duration_ms=None,
               outcome='ok', reference=None, attrs=None,
               occurred_at: datetime | None = None) -> dict[str, Any]:
        """Add one entry to the user's own journal."""
        user_id = _user(user_id)
        if not isinstance(kind, str) or not _KIND.match(kind):
            raise JournalError(
                'The kind names a module and what happened, for example '
                'query.run.')
        source = _text(source, 'The source', 60, required=True)
        summary = _text(summary, 'The summary', MAX_SUMMARY) or ''
        if summary and (_SQL_START.match(summary) or _credential_in(summary)):
            raise JournalError(
                'The summary says what happened, not what the statement said, '
                'and never holds a credential.')
        if outcome not in OUTCOMES:
            raise JournalError('The outcome is one of: %s.' % ', '.join(OUTCOMES))
        if duration_ms is not None and (
                not isinstance(duration_ms, int) or isinstance(duration_ms, bool)
                or duration_ms < 0 or duration_ms > 2**31 - 1):
            raise JournalError('The duration is whole milliseconds.')
        fields = dict(
            subject_kind=_text(subject_kind, 'The subject kind', 60),
            subject_id=_text(subject_id, 'The subject id', 200),
            engine=_text(engine, 'The engine', 60),
            target=_text(target, 'The target', 300),
            reference=_text(reference, 'The reference', 200))
        attrs = _attrs(attrs)
        entry_id = uuid7()
        when = utc_text(occurred_at)

        def insert(conn):
            conn.execute(
                'INSERT INTO journal_entry (id, user_id, occurred_at, kind, '
                'source, subject_kind, subject_id, engine, target, duration_ms, '
                'outcome, summary, reference, attrs_json) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (entry_id, user_id, when, kind, source, fields['subject_kind'],
                 fields['subject_id'], fields['engine'], fields['target'],
                 duration_ms, outcome, summary, fields['reference'],
                 json.dumps(attrs, sort_keys=True, separators=(',', ':'))
                 if attrs else None))
        self._run(insert, write=True)
        return self._get(entry_id)

    # Convenience writers: the common events, spelled one way everywhere. -------

    def query_run(self, user_id, engine, target, duration_ms, outcome, *,
                  endpoint_id=None, statement_kind=None, reference=None,
                  phase=None):
        """A statement ran. ``statement_kind`` is a category such as SELECT,
        never the text. ``reference`` is the occurrence the request and its
        end share; ``phase`` is ``requested`` or ``finished``."""
        attrs = {'statement_kind': statement_kind.upper()[:20]} \
            if statement_kind else {}
        if phase in ('requested', 'finished'):
            attrs['phase'] = phase
        return self.record(
            user_id, 'query.run', 'sql_editor', engine=engine, target=target,
            duration_ms=duration_ms, outcome=outcome, subject_kind='connection',
            subject_id=endpoint_id, attrs=attrs or None, reference=reference,
            summary='A statement ran on %s' % (target or engine or 'a database'))

    def operation_applied(self, user_id, operation_id, resource_kind, outcome, *,
                          engine=None, target=None, receipt_id=None):
        """A reviewed change reached a database (the receipt has the detail)."""
        return self.record(
            user_id, 'operation.applied', 'native_operations', engine=engine,
            target=target, outcome=outcome, reference=receipt_id,
            subject_kind=resource_kind, attrs={'operation': operation_id},
            summary='%s on %s' % (operation_id, resource_kind))

    def connection_event(self, user_id, event, endpoint_id, *, engine=None,
                         target=None, outcome='info', reason=None):
        """A connection opened, closed, dropped or recovered."""
        if event not in ('opened', 'closed', 'dropped', 'recovered', 'failed'):
            raise JournalError(
                'A connection event is opened, closed, dropped, recovered or '
                'failed.')
        return self.record(
            user_id, 'connection.' + event, 'connections', engine=engine,
            target=target, outcome=outcome, subject_kind='connection',
            subject_id=endpoint_id, summary=(reason or '')[:MAX_SUMMARY])

    def job_run(self, user_id, job_kind, job_id, outcome, *, duration_ms=None,
                summary=''):
        """A job, refresh, pipeline or capture flow ran."""
        if not isinstance(job_kind, str) or not _NAME.match(job_kind):
            raise JournalError('A job kind is lower case letters and digits.')
        return self.record(
            user_id, 'job.' + job_kind, 'jobs', outcome=outcome,
            duration_ms=duration_ms, subject_kind='job', subject_id=job_id,
            summary=summary)

    def report_sent(self, user_id, channel, export_format, outcome, *,
                    reference=None):
        """A report export was handed to a delivery channel. The recipients and
        the file name are not kept; the delivery occurrence has them."""
        attrs = {}
        if channel:
            attrs['channel'] = str(channel)[:40]
        if export_format:
            attrs['format'] = str(export_format)[:16]
        return self.record(
            user_id, 'report.send', 'reporting', outcome=outcome,
            subject_kind='report_delivery', subject_id=reference,
            reference=reference, attrs=attrs or None,
            summary='A report was sent by %s' % (channel or 'a channel'))

    def attachment_event(self, user_id, action, attachment_id, *,
                         owner_kind=None, attachment_kind=None):
        """An attachment was added, replaced, removed, marked or checked. The
        title, note and file name are not kept."""
        if not isinstance(action, str) or not _NAME.match(action):
            raise JournalError('An attachment action is lower case letters.')
        attrs = {}
        if owner_kind:
            attrs['owner_kind'] = str(owner_kind)[:40]
        if attachment_kind:
            attrs['attachment_kind'] = str(attachment_kind)[:40]
        return self.record(
            user_id, 'attachment.' + action, 'attachments', outcome='ok',
            subject_kind='attachment', subject_id=attachment_id,
            attrs=attrs or None,
            summary='An attachment was %s' % action.replace('_', ' '))

    # -- the optional statement ---------------------------------------------------

    def include_statement(self, user_id, entry_id, statement):
        """Keep the statement text of one entry, by the user's own choice.

        Refused when the text carries a credential or is over 64 KiB. Including a
        statement is itself an entry, so it can be seen later."""
        user_id = _user(user_id)
        entry = self._owned(user_id, entry_id)
        if not isinstance(statement, str) or not statement.strip():
            raise JournalError('The statement is required.')
        if len(statement.encode('utf-8')) > MAX_STATEMENT_BYTES:
            raise JournalError('A statement is at most 64 KiB.')
        if _credential_in(statement):
            raise JournalError(
                'This statement carries a credential, so it is not kept.')
        when = utc_text()

        def put(conn):
            conn.upsert('journal_statement', {'entry_id': entry['id']},
                        {'statement': statement, 'included_at': when})
        self._run(put, write=True)
        self.record(user_id, 'journal.statement_included', 'journal',
                    reference=entry['id'], subject_kind='journal_entry',
                    subject_id=entry['id'],
                    summary='A statement was kept with an entry')
        return self._get(entry['id'])

    def statement(self, user_id, entry_id):
        """The statement the user chose to keep, or ``None``. Owner only."""
        entry = self._owned(_user(user_id), entry_id)
        rows = self._run(lambda c: c.execute(
            'SELECT statement FROM journal_statement WHERE entry_id = ?',
            (entry['id'],)).fetchall())
        return rows[0]['statement'] if rows else None

    # -- reading ----------------------------------------------------------------------

    def entries(self, user_id, *, since=None, until=None, kinds=None,
                subject_kind=None, subject_id=None, outcome=None,
                reference=None, limit=DEFAULT_LIMIT, newest_first=True):
        """The user's own entries. There is no way to ask for another user's."""
        user_id = _user(user_id)
        sql, params = [_SELECT + ' WHERE e.user_id = ?'], [user_id]
        self._filters(sql, params, since, until, kinds, subject_kind,
                      subject_id, outcome, reference)
        limit = max(1, min(int(limit), MAX_LIMIT))
        order = 'DESC' if newest_first else 'ASC'
        text = ' AND '.join(sql) + ' ORDER BY e.occurred_at %s, e.id %s ROWS ?' % (
            order, order)
        rows = self._run(lambda c: c.execute(text, params + [limit]).fetchall())
        return [self._record(r) for r in rows]

    def retention_days(self, user_id):
        user_id = _user(user_id)
        rows = self._run(lambda c: c.execute(
            'SELECT retention_days FROM journal_setting WHERE user_id = ?',
            (user_id,)).fetchall())
        return int(rows[0]['retention_days']) if rows else DEFAULT_RETENTION_DAYS

    def set_retention(self, user_id, days):
        user_id = _user(user_id)
        if (not isinstance(days, int) or isinstance(days, bool)
                or not 1 <= days <= MAX_RETENTION_DAYS):
            raise JournalError(
                'The journal is kept for 1 to %d days.' % MAX_RETENTION_DAYS)
        self._run(lambda c: c.upsert(
            'journal_setting', {'user_id': user_id},
            {'retention_days': days}), write=True)
        return days

    # -- sharing with an incident -----------------------------------------------------

    def share(self, user_id, purpose_kind, purpose_id, window_start,
              window_end):
        """Let one incident report (or similar) read this user's entries in a
        time window. Only the owner can make a share; the window's entries are
        kept while it exists."""
        user_id = _user(user_id)
        kind = _text(purpose_kind, 'The purpose', 60, required=True)
        purpose = _text(purpose_id, 'The purpose id', 200, required=True)
        start, end = utc_text(window_start), utc_text(window_end)
        if end < start:
            raise JournalError('The window ends before it starts.')
        row_id, now = uuid7(), utc_text()

        def put(conn):
            conn.upsert(
                'journal_share',
                {'user_id': user_id, 'purpose_kind': kind,
                 'purpose_id': purpose},
                {'window_start': start, 'window_end': end},
                {'id': row_id, 'created_at': now})
        self._run(put, write=True)
        self.record(user_id, 'journal.shared', 'journal',
                    subject_kind=kind, subject_id=purpose,
                    summary='Activity from %s to %s was shared' % (start, end))
        return {'purpose_kind': kind, 'purpose_id': purpose,
                'window_start': start, 'window_end': end}

    def unshare(self, user_id, purpose_kind, purpose_id):
        user_id = _user(user_id)

        def drop(conn):
            conn.execute(
                'DELETE FROM journal_share WHERE user_id = ? AND '
                'purpose_kind = ? AND purpose_id = ?',
                (user_id, purpose_kind, purpose_id))
        self._run(drop, write=True)

    def shared_entries(self, purpose_kind, purpose_id):
        """What was shared with this purpose: the owner's entries inside the
        window, without any statement text, oldest first."""
        shares = self._run(lambda c: c.execute(
            'SELECT * FROM journal_share WHERE purpose_kind = ? AND '
            'purpose_id = ?', (purpose_kind, purpose_id)).fetchall())
        out = []
        for share in shares:
            rows = self._run(lambda c, s=share: c.execute(
                _SELECT + ' WHERE e.user_id = ? AND '
                'e.occurred_at >= ? AND e.occurred_at <= ? '
                'ORDER BY e.occurred_at, e.id',
                (s['user_id'], s['window_start'], s['window_end'])).fetchall())
            out.extend(self._record(r) for r in rows)
        return sorted(out, key=lambda e: (e['occurred_at'], e['id']))

    # -- keeping --------------------------------------------------------------------

    def purge(self, now: datetime | None = None) -> int:
        """Delete entries older than each user's retention, except those inside
        a window shared with an incident. Returns how many were deleted."""
        now = now or datetime.now(timezone.utc)

        def work(conn):
            users = [r['user_id'] for r in conn.execute(
                'SELECT DISTINCT user_id FROM journal_entry').fetchall()]
            removed = 0
            for user in users:
                days = self._days(conn, user)
                cutoff = utc_text(now - timedelta(days=days))
                cursor = conn.execute(
                    'DELETE FROM journal_entry e WHERE e.user_id = ? AND '
                    'e.occurred_at < ? AND NOT EXISTS (SELECT 1 FROM '
                    'journal_share s WHERE s.user_id = e.user_id AND '
                    'e.occurred_at >= s.window_start AND '
                    'e.occurred_at <= s.window_end)', (user, cutoff))
                removed += cursor.rowcount or 0
            return removed
        return self._run(work, write=True)

    # -- internals --------------------------------------------------------------------

    @staticmethod
    def _days(conn, user_id):
        rows = conn.execute(
            'SELECT retention_days FROM journal_setting WHERE user_id = ?',
            (user_id,)).fetchall()
        return int(rows[0]['retention_days']) if rows else DEFAULT_RETENTION_DAYS

    @staticmethod
    def _filters(sql, params, since, until, kinds, subject_kind, subject_id,
                 outcome, reference):
        if since is not None:
            sql.append('e.occurred_at >= ?')
            params.append(utc_text(since))
        if until is not None:
            sql.append('e.occurred_at <= ?')
            params.append(utc_text(until))
        if kinds:
            kinds = list(kinds)
            sql.append('e.kind IN (%s)' % ', '.join('?' for _ in kinds))
            params.extend(kinds)
        for column, value in (('subject_kind', subject_kind),
                              ('subject_id', subject_id),
                              ('outcome', outcome), ('reference', reference)):
            if value is not None:
                sql.append('e.%s = ?' % column)
                params.append(value)

    def _get(self, entry_id):
        rows = self._run(lambda c: c.execute(
            _SELECT + ' WHERE e.id = ?', (entry_id,)).fetchall())
        if not rows:
            raise DesignStoreNotFound('Journal entry not found')
        return self._record(rows[0])

    def _owned(self, user_id, entry_id):
        entry = self._get(entry_id)
        if entry['user_id'] != user_id:
            # Another user's entry is not there at all, as far as this user knows.
            raise DesignStoreNotFound('Journal entry not found')
        return entry

    @staticmethod
    def _record(row):
        record = dict(row)
        attrs = record.pop('attrs_json', None)
        record['attrs'] = json.loads(attrs) if attrs else {}
        record['has_statement'] = bool(record['has_statement'])
        return record
