##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Runbook authoring (PM-SUP-01, PM-D33; owner direction 2026-12-28).

A **runbook** written here is a title, a summary and an ordered list of **steps**. A step is text and, optionally, what the person should see when it worked (``expect``). A step
**never runs anything** (PM-D33): it is an instruction to a person. Writing ``[[kind:name]]`` in a step names something in the project (a connection, an asset, a design); the references are
listed so the screen can show them as links, and a reference is only text until the person follows it.

Status: ``draft`` (being written), ``published`` (the one to follow; only a published runbook is linked to an alert type, a connection or an asset) and ``retired``. Saving carries the version
read, so two people never overwrite each other. A runbook belongs to its owner and is shared as the *runbook* kind (``access.py``). A runbook can be written out as Markdown, and the
link to an alert type, connection or asset is the existing ``Runbooks.link`` with the project ``local`` and the runbook's id.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound
from .support import Runbooks, _Scoped

STATUSES = ('draft', 'published', 'retired')
MAX_STEPS = 200
LOCAL_PROJECT = 'local'
_REF = re.compile(r'\[\[([a-z_]{1,20}):([^\[\]]{1,120})\]\]')
HEAD = ('id', 'owner_id', 'title', 'summary', 'status', 'created_at', 'updated_at', 'version')


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _text(value, name, limit, *, required=False, lines=False) -> str:
    raw = str(value or '').replace('\r\n', '\n').replace('\x00', '').strip()
    text = raw if lines else ' '.join(raw.split())
    if required and not text:
        raise WorkStoreError('%s is needed.' % name)
    if len(text) > limit:
        raise WorkStoreError('%s is at most %d characters.' % (name, limit))
    return text


def references(text: str) -> list[dict[str, str]]:
    return [{'kind': k, 'name': n.strip()} for k, n in _REF.findall(text or '')]


class RunbookDocs(_Scoped):
    kind = 'runbook'

    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None, access=None):
        self.store = store or WorkStore()
        self._clock = clock or _now
        self.access = access

    def _head(self, conn, user_id, doc_id, need='view') -> dict[str, Any]:
        row = conn.execute(f'SELECT {", ".join(HEAD)} FROM runbook_doc WHERE id = ?', (str(doc_id),)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That runbook was not found.')
        head = dict(zip(HEAD, row))
        if int(head['owner_id']) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That runbook was not found.')
            self.access.require(user_id, 'runbook', head['id'], head['owner_id'], need)
        return head

    @staticmethod
    def _steps(conn, doc_id) -> list[dict[str, Any]]:
        rows = conn.execute('SELECT id, seq, body, expect FROM runbook_step WHERE runbook_id = ? ORDER BY seq', (doc_id,)).fetchall()
        return [{'id': r[0], 'position': r[1], 'body': r[2], 'expect': r[3], 'references': references(r[2] + ' ' + r[3])} for r in rows]

    def list(self, user_id, *, status=None) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        clause, values = [f'owner_id IN ({self._marks(owners)})'], list(owners)
        if status:
            clause.append('status = ?')
            values.append(status)

        def read(conn):
            rows = conn.execute(f'SELECT {", ".join(HEAD)}, (SELECT COUNT(*) FROM runbook_step s WHERE s.runbook_id = runbook_doc.id) FROM runbook_doc WHERE {" AND ".join(clause)} ORDER BY title',
                                tuple(values)).fetchall()
            return [{**dict(zip(HEAD, r)), 'steps': r[len(HEAD)]} for r in rows]
        return self.store.run(read)

    def get(self, user_id, doc_id) -> dict[str, Any]:
        def read(conn):
            head = self._head(conn, user_id, doc_id)
            return {**head, 'steps': self._steps(conn, head['id'])}
        return self.store.run(read)

    def create(self, user_id, title, summary='', steps=None, *, owner_id=None) -> dict[str, Any]:
        owner = self._owner_for_write(user_id, owner_id)
        now = self._clock()
        doc_id = str(uuid7())
        clean = self._clean(steps or [])
        row = (doc_id, owner, _text(title, 'A title', 200, required=True), _text(summary, 'The summary', 1000, lines=True), 'draft', now, now, 1)

        def write(conn):
            conn.execute(f'INSERT INTO runbook_doc ({", ".join(HEAD)}) VALUES ({", ".join("?" * len(HEAD))})', row)
            self._put(conn, doc_id, clean)
        self.store.run(write, write=True)
        return self.get(owner, doc_id)

    def _clean(self, steps) -> list[tuple[str, str]]:
        if not isinstance(steps, (list, tuple)) or len(steps) > MAX_STEPS:
            raise WorkStoreError('A runbook has at most %d steps.' % MAX_STEPS)
        out = []
        for n, step in enumerate(steps, 1):
            if isinstance(step, str):
                step = {'body': step}
            if not isinstance(step, dict):
                raise WorkStoreError('Step %d is text.' % n)
            out.append((_text(step.get('body'), 'Step %d' % n, 2000, required=True, lines=True), _text(step.get('expect', ''), 'What to expect at step %d' % n, 500, lines=True)))
        return out

    @staticmethod
    def _put(conn, doc_id, clean):
        conn.execute('DELETE FROM runbook_step WHERE runbook_id = ?', (doc_id,))
        for position, (body, expect) in enumerate(clean, 1):
            conn.execute('INSERT INTO runbook_step (id, runbook_id, seq, body, expect) VALUES (?, ?, ?, ?, ?)', (str(uuid7()), doc_id, position, body, expect))

    def save(self, user_id, doc_id, *, version, title=None, summary=None, steps=None, status=None) -> dict[str, Any]:
        """Change the title, summary, steps (all of them, in order) or status. A step list replaces the old one."""
        clean = None if steps is None else self._clean(steps)
        if status is not None and status not in STATUSES:
            raise WorkStoreError('A status is one of: %s.' % ', '.join(STATUSES))

        def write(conn):
            head = self._head(conn, user_id, doc_id, 'edit')
            if version is None or int(version) != head['version']:
                raise WorkStoreConflict('The runbook changed since you read it.')
            new_title = head['title'] if title is None else _text(title, 'A title', 200, required=True)
            new_summary = head['summary'] if summary is None else _text(summary, 'The summary', 1000, lines=True)
            new_status = head['status'] if status is None else status
            if new_status == 'published' and not (clean if clean is not None else self._steps(conn, head['id'])):
                raise WorkStoreError('Write at least one step before publishing.')
            conn.execute('UPDATE runbook_doc SET title = ?, summary = ?, status = ?, updated_at = ?, version = ? WHERE id = ?', (new_title, new_summary, new_status, self._clock(), head['version'] + 1, head['id']))
            if clean is not None:
                self._put(conn, head['id'], clean)
        self.store.run(write, write=True)
        return self.get(user_id, doc_id)

    def delete(self, user_id, doc_id, *, version) -> dict[str, Any]:
        def write(conn):
            head = self._head(conn, user_id, doc_id, 'manage')
            if version is None or int(version) != head['version']:
                raise WorkStoreConflict('The runbook changed since you read it.')
            conn.execute('DELETE FROM runbook_link WHERE project_id = ? AND asset_id = ?', (LOCAL_PROJECT, head['id']))
            conn.execute('DELETE FROM runbook_step WHERE runbook_id = ?', (head['id'],))
            conn.execute('DELETE FROM runbook_doc WHERE id = ?', (head['id'],))
        self.store.run(write, write=True)
        return {'deleted': str(doc_id)}

    def link(self, user_id, doc_id, target_kind, target, *, default=False) -> dict[str, Any]:
        """Link a published runbook to an alert type, connection or asset (the existing runbook link, with the project ``local``)."""
        doc = self.get(user_id, doc_id)
        if doc['status'] != 'published':
            raise WorkStoreError('Only a published runbook is linked; this one is %s.' % doc['status'])
        return Runbooks(self.store, self._clock, self.access).link(user_id, target_kind, target, LOCAL_PROJECT, doc['id'], doc['title'], default=default)

    def markdown(self, user_id, doc_id) -> str:
        doc = self.get(user_id, doc_id)
        lines = ['# %s' % doc['title'], '']
        if doc['summary']:
            lines += [doc['summary'], '']
        for step in doc['steps']:
            body = step['body'].split('\n')
            lines.append('%d. %s' % (step['position'], body[0]))
            lines += ['   %s' % extra for extra in body[1:]]
            if step['expect']:
                lines.append('   *Expect:* %s' % step['expect'].replace('\n', ' '))
        return '\n'.join(lines) + '\n'
