##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The report template store, ``reports.fdb`` (docs/REPORTING.md RP-TPL-11, RP-TPL-13, RP-D13, RP-D18, RP-D19).

A separate local Firebird file beside the design store (like ``work.fdb``), holding templates, their status and version, the frozen content of each
approved version, and a short event trail. It holds no credentials. Git never holds it: a template is exported and imported as a file instead.

**Status and version (RP-D19).** A template has an integer version and a status: WIP, DRAFT, PENDING, APPROVED. It moves WIP to DRAFT to PENDING and
back one step at a time; only PENDING to APPROVED needs the approve permission, and the approver cannot be the person who last changed it when
``self_approval`` is refused. Approving freezes that version's content. **Editing an approved template starts the next version at WIP** (the
approved content stays readable as that version); a template in review (PENDING) is not edited: it is sent back first. Every change carries the
revision the caller read and is refused when the template has moved on, so nobody's change is overwritten without their knowing.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.firebird_connection import Connection, open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .model import STATUSES, TemplateError, blank, normalize

SCHEMA_VERSION = 1
MAX_TEMPLATES = 500
_ALLOWED = {('WIP', 'DRAFT'), ('DRAFT', 'WIP'), ('DRAFT', 'PENDING'), ('PENDING', 'DRAFT'), ('PENDING', 'APPROVED'), ('APPROVED', 'WIP')}


class ReportStoreError(Exception):
    code = 'report_store_refused'


class ReportStoreNotFound(ReportStoreError):
    code = 'report_store_not_found'


class ReportStoreConflict(ReportStoreError):
    code = 'report_store_conflict'


class ReportStoreForbidden(ReportStoreError):
    code = 'report_store_forbidden'


def default_report_path() -> str:
    explicit = os.environ.get('CDEADMIN_REPORT_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('reports.fdb'))


TABLES: tuple[tuple[str, str], ...] = (
    ('store_meta', "CREATE TABLE store_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)"),
    ('report_template', """
    CREATE TABLE report_template (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        name         VARCHAR(120) NOT NULL,
        name_key     VARCHAR(120) NOT NULL UNIQUE,
        status       VARCHAR(10) NOT NULL,
        version      INTEGER NOT NULL,
        revision     INTEGER NOT NULL,
        owner_id     INTEGER NOT NULL,
        created_at   VARCHAR(40) NOT NULL,
        updated_at   VARCHAR(40) NOT NULL,
        updated_by   INTEGER NOT NULL,
        deleted_at   VARCHAR(40),
        content_json BLOB SUB_TYPE TEXT NOT NULL
    )"""),
    ('report_template_version', """
    CREATE TABLE report_template_version (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        template_id  VARCHAR(36) NOT NULL REFERENCES report_template(id),
        version      INTEGER NOT NULL,
        approved_at  VARCHAR(40) NOT NULL,
        approved_by  INTEGER NOT NULL,
        content_json BLOB SUB_TYPE TEXT NOT NULL,
        UNIQUE (template_id, version)
    )"""),
    ('report_template_event', """
    CREATE TABLE report_template_event (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        template_id  VARCHAR(36) NOT NULL REFERENCES report_template(id),
        occurred_at  VARCHAR(40) NOT NULL,
        by_user_id   INTEGER NOT NULL,
        action       VARCHAR(20) NOT NULL,
        from_status  VARCHAR(10),
        to_status    VARCHAR(10),
        version      INTEGER NOT NULL
    )"""),
)
TABLES += (
    ('report', """
    CREATE TABLE report (
        id               VARCHAR(36) NOT NULL PRIMARY KEY,
        template_id      VARCHAR(36) NOT NULL REFERENCES report_template(id),
        template_version INTEGER NOT NULL,
        name             VARCHAR(160) NOT NULL,
        status           VARCHAR(10) NOT NULL,
        version          INTEGER NOT NULL,
        revision         INTEGER NOT NULL,
        owner_id         INTEGER NOT NULL,
        as_of            VARCHAR(40) NOT NULL,
        created_at       VARCHAR(40) NOT NULL,
        updated_at       VARCHAR(40) NOT NULL,
        updated_by       INTEGER NOT NULL,
        deleted_at       VARCHAR(40),
        params_json      BLOB SUB_TYPE TEXT NOT NULL,
        template_json    BLOB SUB_TYPE TEXT NOT NULL,
        parts_json       BLOB SUB_TYPE TEXT NOT NULL,
        signoff_json     BLOB SUB_TYPE TEXT NOT NULL
    )"""),
    ('report_event', """
    CREATE TABLE report_event (
        id           VARCHAR(36) NOT NULL PRIMARY KEY,
        report_id    VARCHAR(36) NOT NULL REFERENCES report(id),
        occurred_at  VARCHAR(40) NOT NULL,
        by_user_id   INTEGER NOT NULL,
        action       VARCHAR(24) NOT NULL,
        from_status  VARCHAR(10),
        to_status    VARCHAR(10),
        version      INTEGER NOT NULL,
        detail       VARCHAR(400)
    )"""),
    ('report_send', """
    CREATE TABLE report_send (
        id              VARCHAR(36) NOT NULL PRIMARY KEY,
        report_id       VARCHAR(36) NOT NULL REFERENCES report(id),
        report_version  INTEGER NOT NULL,
        sent_at         VARCHAR(40) NOT NULL,
        sent_by         INTEGER NOT NULL,
        channel         VARCHAR(10) NOT NULL,
        outcome         VARCHAR(30) NOT NULL,
        request_key     VARCHAR(80) NOT NULL UNIQUE,
        detail_json     BLOB SUB_TYPE TEXT NOT NULL
    )"""),
    ('report_setting', "CREATE TABLE report_setting (setting_key VARCHAR(60) NOT NULL PRIMARY KEY, setting_value BLOB SUB_TYPE TEXT NOT NULL)"),
    ('report_group', """
    CREATE TABLE report_group (
        id          VARCHAR(36) NOT NULL PRIMARY KEY,
        name        VARCHAR(80) NOT NULL,
        name_key    VARCHAR(80) NOT NULL UNIQUE,
        owner_id    INTEGER NOT NULL,
        addresses   BLOB SUB_TYPE TEXT NOT NULL,
        updated_at  VARCHAR(40) NOT NULL
    )"""),
    ('report_schedule', """
    CREATE TABLE report_schedule (
        id            VARCHAR(36) NOT NULL PRIMARY KEY,
        name          VARCHAR(120) NOT NULL,
        template_id   VARCHAR(36) NOT NULL REFERENCES report_template(id),
        owner_id      INTEGER NOT NULL,
        kind          VARCHAR(10) NOT NULL,
        enabled       SMALLINT NOT NULL,
        next_run_at   VARCHAR(40),
        last_run_at   VARCHAR(40),
        last_outcome  VARCHAR(20),
        revision      INTEGER NOT NULL,
        deleted_at    VARCHAR(40),
        definition    BLOB SUB_TYPE TEXT NOT NULL
    )"""),
)
INDEXES = (('idx_report_event', 'CREATE INDEX idx_report_event ON report_event(report_id, occurred_at)'),
           ('idx_report_send', 'CREATE INDEX idx_report_send ON report_send(report_id, sent_at)'),
           ('idx_report_template_event', 'CREATE INDEX idx_report_template_event ON report_template_event(template_id, occurred_at)'),)


def _apply_schema(conn: Connection) -> None:
    have = table_names(conn)
    for name, ddl in TABLES:
        if name not in have:
            conn.execute(ddl)
    conn.commit()
    existing = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
    for name, ddl in INDEXES:
        if name not in existing:
            conn.execute(ddl)
    conn.commit()
    conn.upsert('store_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
    conn.commit()


def _stamp(moment: datetime | None = None) -> str:
    return (moment or datetime.now(timezone.utc)).strftime('%Y-%m-%dT%H:%M:%SZ')


def _user(user_id: Any) -> int:
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        raise ReportStoreError('A change is made by a signed-in user.')
    return user_id


class ReportTemplates:
    def __init__(self, db_path: str | Path | None = None, clock: Callable[[], datetime] | None = None):
        self.db_path = str(db_path) if db_path is not None else default_report_path()
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.RLock()
        self._ready = False

    def _run(self, work: Callable[[Connection], Any], *, write: bool = False) -> Any:
        with self._lock:
            conn, _created = open_database(self.db_path)
            try:
                if not self._ready:
                    _apply_schema(conn)
                    self._ready = True
                result = work(conn)
                if write:
                    conn.commit()
                return result
            except Exception:
                try:
                    conn.rollback()
                except Exception:  # noqa: BLE001
                    pass
                raise
            finally:
                conn.close()

    # -- reading -----------------------------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _summary(row) -> dict[str, Any]:
        content = json.loads(row['content_json'])
        return {'id': row['id'], 'name': row['name'], 'status': row['status'], 'version': row['version'], 'revision': row['revision'],
                'owner_id': row['owner_id'], 'created_at': row['created_at'], 'updated_at': row['updated_at'], 'updated_by': row['updated_by'],
                'description': content.get('description', ''), 'blocks': len(content.get('blocks', [])), 'classification': content.get('classification')}

    def _row(self, conn, template_id, *, deleted=False):
        row = conn.execute('SELECT * FROM report_template WHERE id = ?', (template_id,)).fetchone()
        if row is None or (row['deleted_at'] and not deleted):
            raise ReportStoreNotFound('That template does not exist.')
        return row

    def list(self) -> list[dict[str, Any]]:
        return self._run(lambda c: [self._summary(r) for r in c.execute(
            'SELECT * FROM report_template WHERE deleted_at IS NULL ORDER BY name_key').fetchall()])

    def get(self, template_id: str) -> dict[str, Any]:
        def read(conn):
            row = self._row(conn, template_id)
            out = self._summary(row)
            out['template'] = json.loads(row['content_json'])
            out['versions'] = [{'version': v['version'], 'approved_at': v['approved_at'], 'approved_by': v['approved_by']} for v in conn.execute(
                'SELECT version, approved_at, approved_by FROM report_template_version WHERE template_id = ? ORDER BY version DESC', (template_id,)).fetchall()]
            return out
        return self._run(read)

    def get_version(self, template_id: str, version: int) -> dict[str, Any]:
        def read(conn):
            self._row(conn, template_id)
            row = conn.execute('SELECT * FROM report_template_version WHERE template_id = ? AND version = ?', (template_id, version)).fetchone()
            if row is None:
                raise ReportStoreNotFound('That version was not approved, so it is not kept.')
            return {'version': row['version'], 'approved_at': row['approved_at'], 'approved_by': row['approved_by'], 'template': json.loads(row['content_json'])}
        return self._run(read)

    def events(self, template_id: str) -> list[dict[str, Any]]:
        def read(conn):
            self._row(conn, template_id)
            return [{'at': e['occurred_at'], 'by': e['by_user_id'], 'action': e['action'], 'from': e['from_status'], 'to': e['to_status'], 'version': e['version']}
                    for e in conn.execute('SELECT * FROM report_template_event WHERE template_id = ? ORDER BY occurred_at DESC, id DESC', (template_id,)).fetchall()]
        return self._run(read)

    # -- changing --------------------------------------------------------------------------------------------------------------------------------------------
    def _event(self, conn, template_id, user_id, action, before, after, version):
        conn.execute('INSERT INTO report_template_event (id, template_id, occurred_at, by_user_id, action, from_status, to_status, version) '
                     'VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (uuid7(), template_id, _stamp(self._clock()), user_id, action, before, after, version))

    def _name_free(self, conn, name: str, own_id: str | None = None) -> None:
        row = conn.execute('SELECT id FROM report_template WHERE name_key = ?', (name.casefold(),)).fetchone()
        if row is not None and row['id'] != own_id:
            raise ReportStoreConflict('A template with that name already exists.')

    def create(self, user_id, name: str | None = None, content: dict | None = None, *, action: str = 'create') -> dict[str, Any]:
        """A new template at version 1, status WIP, owned by the caller: a blank one, or the given (imported or copied) content."""
        user_id = _user(user_id)
        stored = normalize(content) if content is not None else blank(name or '')
        if name:
            stored = normalize({**stored, 'name': name})
        template_id = uuid7()

        def write(conn):
            if conn.execute('SELECT COUNT(*) FROM report_template WHERE deleted_at IS NULL').fetchone()[0] >= MAX_TEMPLATES:
                raise ReportStoreError('There are already %d templates.' % MAX_TEMPLATES)
            self._name_free(conn, stored['name'])
            now = _stamp(self._clock())
            conn.execute('INSERT INTO report_template (id, name, name_key, status, version, revision, owner_id, created_at, updated_at, updated_by, content_json) '
                         "VALUES (?, ?, ?, 'WIP', 1, 1, ?, ?, ?, ?, ?)",
                         (template_id, stored['name'], stored['name'].casefold(), user_id, now, now, user_id, json.dumps(stored, sort_keys=True)))
            self._event(conn, template_id, user_id, action, None, 'WIP', 1)
        self._run(write, write=True)
        return self.get(template_id)

    def update(self, user_id, template_id: str, content: dict, expected_revision: int) -> dict[str, Any]:
        """Save the content. WIP and DRAFT are edited in place; APPROVED starts the next version at WIP; PENDING is refused (send it back first)."""
        user_id = _user(user_id)
        stored = normalize(content)

        def write(conn):
            row = self._row(conn, template_id)
            if row['revision'] != expected_revision:
                raise ReportStoreConflict('This template changed since you read it (now revision %d). Reload it before saving.' % row['revision'])
            status, version = row['status'], row['version']
            if status == 'PENDING':
                raise ReportStoreForbidden('A template in review is not edited: send it back to DRAFT first.')
            self._name_free(conn, stored['name'], template_id)
            action = 'edit'
            if status == 'APPROVED':
                status, version, action = 'WIP', version + 1, 'new_version'
            if json.loads(row['content_json']) == stored and status == row['status']:
                return                                                         # nothing changed: no new revision
            conn.execute('UPDATE report_template SET name = ?, name_key = ?, status = ?, version = ?, revision = ?, updated_at = ?, updated_by = ?, content_json = ? '
                         'WHERE id = ?', (stored['name'], stored['name'].casefold(), status, version, row['revision'] + 1, _stamp(self._clock()), user_id,
                                          json.dumps(stored, sort_keys=True), template_id))
            self._event(conn, template_id, user_id, action, row['status'], status, version)
        self._run(write, write=True)
        return self.get(template_id)

    def set_status(self, user_id, template_id: str, to: str, expected_revision: int, *, can_approve: bool = False,
                   self_approval: bool = False) -> dict[str, Any]:
        """Move one step. Only PENDING to APPROVED needs ``can_approve``; the person who last changed the template may approve it only if ``self_approval``."""
        user_id = _user(user_id)
        if to not in STATUSES:
            raise ReportStoreError('The status is one of: %s.' % ', '.join(STATUSES))

        def write(conn):
            row = self._row(conn, template_id)
            if row['revision'] != expected_revision:
                raise ReportStoreConflict('This template changed since you read it (now revision %d). Reload it before changing its status.' % row['revision'])
            before, version = row['status'], row['version']
            if (before, to) not in _ALLOWED:
                raise ReportStoreError('A template cannot go from %s to %s.' % (before, to))
            if to == 'APPROVED':
                if not can_approve:
                    raise ReportStoreForbidden('Approving a template needs the permission to approve templates.')
                if row['updated_by'] == user_id and not self_approval:
                    raise ReportStoreForbidden('The person who last changed a template cannot approve it.')
                conn.execute('INSERT INTO report_template_version (id, template_id, version, approved_at, approved_by, content_json) VALUES (?, ?, ?, ?, ?, ?)',
                             (uuid7(), template_id, version, _stamp(self._clock()), user_id, row['content_json']))
            if before == 'APPROVED' and to == 'WIP':
                version += 1                                                     # the next version starts here; the approved one stays as it was
            conn.execute('UPDATE report_template SET status = ?, version = ?, revision = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (to, version, row['revision'] + 1, _stamp(self._clock()), user_id, template_id))
            self._event(conn, template_id, user_id, 'status', before, to, version)
        self._run(write, write=True)
        return self.get(template_id)

    def duplicate(self, user_id, template_id: str, name: str) -> dict[str, Any]:
        """A copy owned by the caller, at version 1 and WIP (RP-D13): it has its own life."""
        source = self.get(template_id)
        return self.create(user_id, name, source['template'], action='duplicate')

    def delete(self, user_id, template_id: str, expected_revision: int) -> dict[str, Any]:
        """Remove a template that is not approved (an approved one is retired by making a new version instead)."""
        user_id = _user(user_id)

        def write(conn):
            row = self._row(conn, template_id)
            if row['revision'] != expected_revision:
                raise ReportStoreConflict('This template changed since you read it (now revision %d).' % row['revision'])
            if row['status'] in ('APPROVED', 'PENDING'):
                raise ReportStoreForbidden('A template that is approved or in review is not deleted.')
            conn.execute('UPDATE report_template SET deleted_at = ?, name_key = ? WHERE id = ?', (_stamp(self._clock()), 'deleted:' + template_id, template_id))
            self._event(conn, template_id, user_id, 'delete', row['status'], None, row['version'])
        self._run(write, write=True)
        return {'deleted': template_id}

    def export(self, template_id: str, version: int | None = None) -> tuple[str, str]:
        """``(file name, JSON text)`` of the current content, or of an approved version."""
        found = self.get_version(template_id, version) if version is not None else self.get(template_id)
        name = found['template']['name']
        safe = ''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in name).strip('_') or 'template'
        return '%s.report-template.json' % safe, json.dumps(found['template'], indent=2, sort_keys=True, ensure_ascii=False) + '\n'

    def import_text(self, user_id, text: str, name: str | None = None) -> dict[str, Any]:
        """A template from an exported file, as a new WIP template; the file is checked exactly as a saved template is."""
        if not isinstance(text, str) or len(text) > 2 * 1024 * 1024:
            raise ReportStoreError('The file is text of at most 2 MB.')
        try:
            data = json.loads(text)
        except ValueError:
            raise TemplateError('The file is not a template: it is not JSON.') from None
        return self.create(user_id, name, data, action='import')
