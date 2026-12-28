##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The incident record (docs/PROJECT_MANAGER.md section 8.1, PM-INC, PM-D6, PM-D8), kept in ``work.fdb``.

An incident is started by a person (or from an alert they acknowledged), then worked through the states *acknowledged, investigating, mitigated,
resolved*. Every state change and note is an entry of its own timeline. The record holds no SQL text and no credential: a note that reads as either is
refused (8.2). It is local to the user who owns it (PM-D6); sharing across a team comes later.

Resolving the incident ends its window and calls ``on_resolved`` (the report triggers, ``report_templates/schedules.py`` ``emit``); a failing trigger never
undoes the resolution.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from pgadmin.cdeadmin.design_store.activity_journal import _SQL_START, _credential_in
from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound

STATES = ('acknowledged', 'investigating', 'mitigated', 'resolved')
SEVERITIES = ('low', 'medium', 'high', 'critical')
CAUSES = ('', 'change', 'capacity', 'hardware', 'software', 'network', 'security', 'human', 'third_party', 'unknown')
_TIME = '%Y-%m-%dT%H:%M:%SZ'
INCIDENT_COLUMNS = ('id', 'owner_id', 'title', 'severity', 'state', 'origin', 'alert_ref', 'server_id', 'asset', 'project', 'cause', 'started_at', 'acknowledged_at',
                    'mitigated_at', 'resolved_at', 'created_at', 'updated_at', 'version')
_STAMP_OF = {'acknowledged': 'acknowledged_at', 'mitigated': 'mitigated_at', 'resolved': 'resolved_at'}


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def _time(value, name):
    if value in (None, ''):
        return None
    try:
        datetime.strptime(str(value), _TIME)
    except ValueError:
        raise WorkStoreError('%s is written as 2026-12-11T10:00:00Z.' % name) from None
    return str(value)


def _line(value, name, limit, *, required=False, multiline=False):
    text = '' if value is None else str(value).strip()
    if required and not text:
        raise WorkStoreError('%s is needed.' % name)
    if len(text) > limit:
        raise WorkStoreError('%s is at most %d characters.' % (name, limit))
    if not multiline and '\n' in text:
        raise WorkStoreError('%s is one line.' % name)
    if text and (_SQL_START.match(text) or _credential_in(text)):
        raise WorkStoreError('%s cannot hold SQL text or a credential. Link to the statement\'s record instead.' % name)
    return text


def _seconds(a, b):
    if not a or not b:
        return None
    return int((datetime.strptime(b, _TIME) - datetime.strptime(a, _TIME)).total_seconds())


def present(row: Mapping) -> dict[str, Any]:
    """An incident with the figures worked out from its own times (PM-SUP-05): seconds to acknowledge, mitigate and resolve; none when the step has not happened."""
    out = {name: row[name] for name in INCIDENT_COLUMNS}
    out['durations'] = {'to_acknowledge': _seconds(row['started_at'], row['acknowledged_at']), 'to_mitigate': _seconds(row['started_at'], row['mitigated_at']),
                        'to_resolve': _seconds(row['started_at'], row['resolved_at'])}
    return out


class Incidents:
    def __init__(self, store: WorkStore | None = None, *, on_resolved: Callable[[dict], Any] | None = None, clock: Callable[[], str] | None = None, journal=None, access=None):
        self.store = store or WorkStore()
        self.access = access                        # who else may see and change an incident (access.py); none: only its owner
        self.on_resolved = on_resolved
        self._clock = clock or _now
        self.journal = journal                      # the activity journal: the owner's activity in the incident's window is shared with it (8.2)

    def _share(self, row: Mapping) -> None:
        """Share the owner's journal entries from the incident's start to now (or to its resolution) with the incident, so its timeline can show what they did (PM-INC-02). The
        window is replaced each time; a journal that cannot be reached leaves the incident's own entries standing."""
        if self.journal is None:
            return
        try:
            end = row.get('resolved_at') or self._clock()
            self.journal.share(row['owner_id'], 'incident', row['id'], datetime.strptime(row['started_at'], _TIME).replace(tzinfo=timezone.utc),
                               datetime.strptime(max(end, row['started_at']), _TIME).replace(tzinfo=timezone.utc, microsecond=999999))
        except Exception:  # noqa: BLE001
            pass

    def activity(self, incident_id) -> list[dict[str, Any]]:
        """The owner's journal entries inside the incident's window, oldest first, without statement text."""
        if self.journal is None:
            return []
        try:
            return [{'at': e.get('occurred_at'), 'kind': e.get('kind'), 'outcome': e.get('outcome'), 'summary': e.get('summary'), 'source': e.get('source')}
                    for e in self.journal.shared_entries('incident', str(incident_id)) if e.get('kind') != 'journal.shared']
        except Exception:  # noqa: BLE001
            return []

    def _row(self, conn, user_id, incident_id, need='view'):
        row = conn.execute(f'SELECT {", ".join(INCIDENT_COLUMNS)} FROM incident WHERE id = ?', (str(incident_id),)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That incident was not found.')
        found = {name: row[i] for i, name in enumerate(INCIDENT_COLUMNS)}
        if int(found['owner_id']) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That incident was not found.')
            self.access.require(user_id, 'incident', found['id'], found['owner_id'], need)
        return found

    @staticmethod
    def _event(conn, incident_id, at, actor, kind, text='', state=''):
        conn.execute('INSERT INTO incident_event (id, incident_id, occurred_at, actor_id, kind, state, text) VALUES (?, ?, ?, ?, ?, ?, ?)',
                     (str(uuid7()), incident_id, at, int(actor), kind, state, text))

    def start(self, user_id, title, *, severity='medium', started_at=None, alert=None, server_id=None, asset='', project='') -> dict[str, Any]:
        """Start an incident by hand, or (``alert`` set) from an alert the person acknowledged. ``started_at`` may be earlier than now: "I started before I pressed the button"."""
        if severity not in SEVERITIES:
            raise WorkStoreError('A severity is one of: %s.' % ', '.join(SEVERITIES))
        now = self._clock()
        began = _time(started_at, 'The start time') or now
        if began > now:
            raise WorkStoreError('An incident cannot start in the future.')
        from_alert = bool(alert)
        state = 'acknowledged' if from_alert else 'investigating'
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'title': _line(title, 'A title', 200, required=True), 'severity': severity, 'state': state,
               'origin': 'alert' if from_alert else 'manual', 'alert_ref': _line(alert, 'The alert reference', 200), 'server_id': None if server_id in (None, '') else int(server_id),
               'asset': _line(asset, 'The asset', 200), 'project': _line(project, 'The project', 80), 'cause': '', 'started_at': began,
               'acknowledged_at': now if from_alert else None, 'mitigated_at': None, 'resolved_at': None, 'created_at': now, 'updated_at': now, 'version': 1}

        def write(conn):
            conn.execute(f'INSERT INTO incident ({", ".join(INCIDENT_COLUMNS)}) VALUES ({", ".join("?" * len(INCIDENT_COLUMNS))})', tuple(row[n] for n in INCIDENT_COLUMNS))
            self._event(conn, row['id'], began, user_id, 'state', 'Started' + (' from an acknowledged alert' if from_alert else ' by hand'), state)
        self.store.run(write, write=True)
        self._share(row)
        return present(row)

    def from_alert(self, user_id, alert_ref, title, *, severity='medium', server_id=None, asset='', project='') -> dict[str, Any]:
        """Start an incident because the person acknowledged an alert (PM-D8). One that is still open for the same alert is returned instead of a second (``created`` says which)."""
        alert_ref = _line(alert_ref, 'The alert reference', 200, required=True)
        found = self.store.run(lambda c: c.execute(f"SELECT {', '.join(INCIDENT_COLUMNS)} FROM incident WHERE owner_id = ? AND alert_ref = ? AND state <> 'resolved' ROWS 1",
                                                   (int(user_id), alert_ref)).fetchone())
        if found is not None:
            return {**present({n: found[i] for i, n in enumerate(INCIDENT_COLUMNS)}), 'created': False}
        return {**self.start(user_id, title, severity=severity, alert=alert_ref, server_id=server_id, asset=asset, project=project), 'created': True}

    def move_start(self, user_id, incident_id, started_at) -> dict[str, Any]:
        """"I started before I pressed the button": bring the start earlier (never later), so earlier activity joins the timeline and the figures count from the true start."""
        began = _time(started_at, 'The start time')
        if not began:
            raise WorkStoreError('Give the earlier start time.')
        now = self._clock()

        def write(conn):
            row = self._row(conn, user_id, incident_id, 'edit')
            if began >= row['started_at']:
                raise WorkStoreError('The start can only be moved earlier than %s.' % row['started_at'])
            conn.execute('UPDATE incident SET started_at = ?, updated_at = ?, version = version + 1 WHERE id = ?', (began, now, row['id']))
            self._event(conn, row['id'], now, user_id, 'note', 'Start moved earlier, from %s to %s' % (row['started_at'], began))
            return {**row, 'started_at': began}
        self._share(self.store.run(write, write=True))
        return self.get(user_id, incident_id)

    def set_state(self, user_id, incident_id, state, *, version=None, note='') -> dict[str, Any]:
        if state not in STATES:
            raise WorkStoreError('A state is one of: %s.' % ', '.join(STATES))
        note = _line(note, 'A note', 2000, multiline=True)
        now = self._clock()

        def write(conn):
            row = self._row(conn, user_id, incident_id, 'edit')
            if version is not None and int(version) != row['version']:
                raise WorkStoreConflict('The incident changed since you read it.')
            if row['state'] == 'resolved':
                raise WorkStoreError('A resolved incident is closed. Start a new one for a recurrence.')
            if state == row['state']:
                raise WorkStoreError('The incident is already %s.' % state)
            stamp = _STAMP_OF.get(state)
            sets = {'state': state, 'updated_at': now, 'version': row['version'] + 1}
            if stamp and not row[stamp]:
                sets[stamp] = now
            if state == 'resolved' and not row['mitigated_at']:
                sets['mitigated_at'] = now                    # resolving implies the harm stopped; the figure is the same instant, never earlier
            conn.execute('UPDATE incident SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row['id']))
            self._event(conn, row['id'], now, user_id, 'state', note, state)
            return {**row, **sets}
        changed = self.store.run(write, write=True)
        self._share(changed)
        done = present(changed)
        if state == 'resolved' and self.on_resolved:
            try:
                done['triggers'] = self.on_resolved(done)
            except Exception as error:  # noqa: BLE001 - the incident is resolved either way; a trigger that failed is said so
                done['triggers'] = {'error': type(error).__name__}
        return done

    def add_note(self, user_id, incident_id, text, *, link=False) -> dict[str, Any]:
        text = _line(text, 'A note', 2000, required=True, multiline=True)
        now = self._clock()

        def write(conn):
            row = self._row(conn, user_id, incident_id, 'edit')
            self._event(conn, row['id'], now, user_id, 'link' if link else 'note', text)
            conn.execute('UPDATE incident SET updated_at = ?, version = version + 1 WHERE id = ?', (now, row['id']))
            return row
        self._share(self.store.run(write, write=True))
        return self.get(user_id, incident_id)

    def set_cause(self, user_id, incident_id, cause) -> dict[str, Any]:
        """The cause as a choice, so reports can be counted by it (PM-SUP-03)."""
        if cause not in CAUSES:
            raise WorkStoreError('A cause is one of: %s.' % ', '.join(c for c in CAUSES if c))
        now = self._clock()

        def write(conn):
            row = self._row(conn, user_id, incident_id, 'edit')
            conn.execute('UPDATE incident SET cause = ?, updated_at = ?, version = version + 1 WHERE id = ?', (cause, now, row['id']))
            self._event(conn, row['id'], now, user_id, 'note', 'Cause recorded as %s' % (cause or 'not set'))
        self.store.run(write, write=True)
        return self.get(user_id, incident_id)

    def list(self, user_id, *, state=None, days=None, limit=500) -> list[dict[str, Any]]:
        clause, values = 'owner_id = ?', [int(user_id)]
        if self.access is not None:                                       # and what others have shared with the person: all of an owner's, or one by one
            wide = self.access.owners_visible(user_id, 'incident')
            single = self.access.granted_ids(user_id, 'incident')
            parts = ['owner_id = ?'] + ['owner_id = ?' for _ in wide] + ['id = ?' for _ in single]
            clause = '(%s)' % ' OR '.join(parts)
            values = [int(user_id), *wide, *[rid for _o, rid in single]]
        if state == 'open':
            clause += " AND state <> 'resolved'"
        elif state in STATES:
            clause += ' AND state = ?'
            values.append(state)
        if days:
            from datetime import timedelta
            clause += ' AND started_at >= ?'
            values.append((datetime.now(timezone.utc) - timedelta(days=int(days))).strftime(_TIME))
        found = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join(INCIDENT_COLUMNS)} FROM incident WHERE {clause} ORDER BY started_at DESC, id DESC ROWS {int(limit)}', tuple(values)).fetchall())
        return [present({name: row[i] for i, name in enumerate(INCIDENT_COLUMNS)}) for row in found]

    def timeline(self, user_id, incident_id) -> list[dict[str, Any]]:
        def read(conn):
            self._row(conn, user_id, incident_id)
            return conn.execute('SELECT occurred_at, actor_id, kind, state, text FROM incident_event WHERE incident_id = ? ORDER BY occurred_at, id', (str(incident_id),)).fetchall()
        return [{'at': r[0], 'actor_id': r[1], 'kind': r[2], 'state': r[3], 'text': r[4]} for r in self.store.run(read)]

    def get(self, user_id, incident_id) -> dict[str, Any]:
        found = present(self.store.run(lambda c: self._row(c, user_id, incident_id)))
        found['timeline'] = self.timeline(user_id, incident_id)
        found['activity'] = self.activity(found['id'])
        return found
