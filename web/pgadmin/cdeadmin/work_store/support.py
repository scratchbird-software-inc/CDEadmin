##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Support manager capabilities (docs/PROJECT_MANAGER.md section 8.4, PM-SUP-01, 02), kept in ``work.fdb``: runbooks on an alert, an on-call rotation and the handover log.

* **Runbooks (PM-SUP-01).** A runbook is a project asset (a Markdown document or a notebook) that is *linked*, never copied, to an alert type, a connection or an asset.
  Several can be linked to one target, one of them the default. When an incident starts, the runbooks for its alert type, connection and asset are listed with the
  default first, so the screen can open them beside it. The link holds the project and asset identifiers and a title; the text stays in the project.
* **On call (PM-SCH-02).** Shifts say who is on call from when to when. The people are names: the store is local (PM-D6), nothing pages anyone, and a person who is
  not a Robin user can be on the rota. Shifts of one rota may not overlap, so "who is on call now" has one answer.
* **Handover log (PM-SUP-02).** What happened, what is still open and what the next person must know, written by the outgoing person. The incoming person sees the
  latest entries with the open incidents and their state.

No text holds SQL or a credential (8.2).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .incidents import _line, _time
from .store import WorkStore, WorkStoreError, WorkStoreNotFound

TARGET_KINDS = ('alert_type', 'connection', 'asset')
_TIME = '%Y-%m-%dT%H:%M:%SZ'


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def alert_type(alert_ref: str) -> str:
    """The alert's type: its reference without the last part (``health:service:db/disk`` is of type ``health:service``; ``alert:latency`` of ``alert``)."""
    ref = str(alert_ref or '')
    return ref.rpartition(':')[0] or ref


class Runbooks:
    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None):
        self.store = store or WorkStore()
        self._clock = clock or _now

    def link(self, user_id, target_kind, target, project_id, asset_id, title, *, default=False) -> dict[str, Any]:
        if target_kind not in TARGET_KINDS:
            raise WorkStoreError('A runbook is linked to one of: %s.' % ', '.join(TARGET_KINDS))
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'target_kind': target_kind, 'target': _line(target, 'The target', 200, required=True),
               'project_id': _line(project_id, 'The project', 80, required=True), 'asset_id': _line(asset_id, 'The runbook', 80, required=True),
               'title': _line(title, 'A title', 200, required=True), 'is_default': 1 if default else 0, 'created_at': self._clock()}

        def write(conn):
            if conn.execute('SELECT 1 FROM runbook_link WHERE owner_id = ? AND target_kind = ? AND target = ? AND project_id = ? AND asset_id = ?',
                            (row['owner_id'], target_kind, row['target'], row['project_id'], row['asset_id'])).fetchone():
                raise WorkStoreError('That runbook is already linked to this target.')
            if default:
                conn.execute('UPDATE runbook_link SET is_default = 0 WHERE owner_id = ? AND target_kind = ? AND target = ?', (row['owner_id'], target_kind, row['target']))
            elif not conn.execute('SELECT 1 FROM runbook_link WHERE owner_id = ? AND target_kind = ? AND target = ?', (row['owner_id'], target_kind, row['target'])).fetchone():
                row['is_default'] = 1                                   # the first runbook of a target is its default
            conn.execute('INSERT INTO runbook_link (id, owner_id, target_kind, target, project_id, asset_id, title, is_default, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                         tuple(row[k] for k in ('id', 'owner_id', 'target_kind', 'target', 'project_id', 'asset_id', 'title', 'is_default', 'created_at')))
        self.store.run(write, write=True)
        return {**row, 'is_default': bool(row['is_default'])}

    def unlink(self, user_id, link_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT target_kind, target, is_default FROM runbook_link WHERE id = ? AND owner_id = ?', (str(link_id), int(user_id))).fetchone()
            if found is None:
                raise WorkStoreNotFound('That runbook link was not found.')
            conn.execute('DELETE FROM runbook_link WHERE id = ?', (str(link_id),))
            if found[2]:                                                # the default went: the oldest left becomes the default
                nxt = conn.execute('SELECT id FROM runbook_link WHERE owner_id = ? AND target_kind = ? AND target = ? ORDER BY created_at, id ROWS 1', (int(user_id), found[0], found[1])).fetchone()
                if nxt:
                    conn.execute('UPDATE runbook_link SET is_default = 1 WHERE id = ?', (nxt[0],))
        self.store.run(write, write=True)
        return {'unlinked': str(link_id)}

    def list(self, user_id) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(
            'SELECT id, target_kind, target, project_id, asset_id, title, is_default, created_at FROM runbook_link WHERE owner_id = ? ORDER BY target_kind, target, is_default DESC, title',
            (int(user_id),)).fetchall())
        return [{'id': r[0], 'target_kind': r[1], 'target': r[2], 'project_id': r[3], 'asset_id': r[4], 'title': r[5], 'is_default': bool(r[6]), 'created_at': r[7]} for r in rows]

    def for_incident(self, user_id, incident) -> list[dict[str, Any]]:
        """The runbooks for an incident: those linked to its alert type, its connection and its asset, each once, the defaults first."""
        wanted = {('alert_type', alert_type(incident.get('alert_ref'))), ('connection', str(incident.get('server_id') or '')), ('asset', str(incident.get('asset') or ''))}
        seen, out = set(), []
        for link in self.list(user_id):
            key = (link['project_id'], link['asset_id'])
            if (link['target_kind'], link['target']) in wanted and key not in seen:
                seen.add(key)
                out.append(link)
        return sorted(out, key=lambda l: (not l['is_default'], l['title'].casefold()))


class OnCall:
    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None):
        self.store = store or WorkStore()
        self._clock = clock or _now

    def add_shift(self, user_id, person, starts_at, ends_at, note='') -> dict[str, Any]:
        start, end = _time(starts_at, 'The start'), _time(ends_at, 'The end')
        if not start or not end or end <= start:
            raise WorkStoreError('A shift has a start and an end after it.')
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'person': _line(person, 'The person', 80, required=True), 'starts_at': start, 'ends_at': end, 'note': _line(note, 'A note', 400)}

        def write(conn):
            clash = conn.execute('SELECT person FROM oncall_shift WHERE owner_id = ? AND starts_at < ? AND ends_at > ?', (row['owner_id'], end, start)).fetchone()
            if clash:
                raise WorkStoreError('That shift overlaps the shift of %s. End one before the other starts.' % clash[0])
            conn.execute('INSERT INTO oncall_shift (id, owner_id, person, starts_at, ends_at, note) VALUES (?, ?, ?, ?, ?, ?)', tuple(row[k] for k in ('id', 'owner_id', 'person', 'starts_at', 'ends_at', 'note')))
        self.store.run(write, write=True)
        return row

    def remove_shift(self, user_id, shift_id) -> dict[str, Any]:
        def write(conn):
            if conn.execute('SELECT 1 FROM oncall_shift WHERE id = ? AND owner_id = ?', (str(shift_id), int(user_id))).fetchone() is None:
                raise WorkStoreNotFound('That shift was not found.')
            conn.execute('DELETE FROM oncall_shift WHERE id = ?', (str(shift_id),))
        self.store.run(write, write=True)
        return {'removed': str(shift_id)}

    def shifts(self, user_id, *, since=None, limit=200) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(
            f'SELECT id, person, starts_at, ends_at, note FROM oncall_shift WHERE owner_id = ? AND ends_at >= ? ORDER BY starts_at ROWS {int(limit)}', (int(user_id), since or '0000')).fetchall())
        return [{'id': r[0], 'person': r[1], 'starts_at': r[2], 'ends_at': r[3], 'note': r[4]} for r in rows]

    def now(self, user_id, at=None) -> dict[str, Any]:
        """Who is on call, and who is next. ``person`` is None when nobody is, which is said, never guessed."""
        moment = at or self._clock()
        shifts = self.shifts(user_id, since=moment)
        current = next((s for s in shifts if s['starts_at'] <= moment < s['ends_at']), None)
        upcoming = next((s for s in shifts if s['starts_at'] > moment), None)
        return {'person': current['person'] if current else None, 'until': current['ends_at'] if current else None, 'next': upcoming, 'as_of': moment}


class Handover:
    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None):
        self.store = store or WorkStore()
        self._clock = clock or _now

    def write(self, user_id, author, happened, still_open='', next_person='') -> dict[str, Any]:
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'author': _line(author, 'The author', 80, required=True), 'written_at': self._clock(),
               'happened': _line(happened, 'What happened', 2000, multiline=True), 'still_open': _line(still_open, 'What is still open', 2000, multiline=True),
               'next_person': _line(next_person, 'What the next person must know', 2000, multiline=True)}
        if not (row['happened'] or row['still_open'] or row['next_person']):
            raise WorkStoreError('Write what happened, what is still open or what the next person must know.')
        self.store.run(lambda c: c.execute('INSERT INTO handover_entry (id, owner_id, author, written_at, happened, still_open, next_person) VALUES (?, ?, ?, ?, ?, ?, ?)',
                                           tuple(row[k] for k in ('id', 'owner_id', 'author', 'written_at', 'happened', 'still_open', 'next_person'))), write=True)
        return row

    def entries(self, user_id, limit=20) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(
            f'SELECT id, author, written_at, happened, still_open, next_person FROM handover_entry WHERE owner_id = ? ORDER BY written_at DESC, id DESC ROWS {int(limit)}', (int(user_id),)).fetchall())
        return [{'id': r[0], 'author': r[1], 'written_at': r[2], 'happened': r[3], 'still_open': r[4], 'next_person': r[5]} for r in rows]

    def for_incoming(self, user_id, incidents, on_call: OnCall) -> dict[str, Any]:
        """What the incoming person sees: who is on call, the latest log entries and the open incidents with their state."""
        return {'on_call': on_call.now(user_id), 'entries': self.entries(user_id, 5),
                'open_incidents': [{'id': i['id'], 'title': i['title'], 'severity': i['severity'], 'state': i['state'], 'started_at': i['started_at']} for i in incidents.list(user_id, state='open')]}
