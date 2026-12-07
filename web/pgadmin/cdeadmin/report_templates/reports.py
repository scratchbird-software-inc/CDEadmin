##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Generated reports: their store, editing, regeneration, review and sign-off (docs/REPORTING.md RP-RPT, RP-D9 to RP-D11, RP-D17 to RP-D19).

A report is generated from a template (``generate.build_parts``) as the signed-in person and kept in ``reports.fdb`` with the template as it was
(a frozen copy, so a later change of the template never changes a report), the parameters, one data time, and its **parts** (generated, edited and
written text kept apart). The status words are the template's: WIP, DRAFT, PENDING (awaiting sign-off), APPROVED (signed off). Rules:

* **Edit** (a heading's or a paragraph's text, a prompted answer, a paragraph or heading the person writes) is allowed in WIP and DRAFT. PENDING is not
  edited: an approver asks for changes (back to DRAFT with a note) or approves. **Any edit of an approved report clears the approvals and starts the next
  version at WIP** (RP-D18, RP-D19); the approved version stays readable.
* **Regenerate** (WIP and DRAFT) re-runs the template and merges: edits are kept, a changed text under an edit is a conflict the person resolves (RP-D10).
  Regenerating some blocks only keeps the rest as they were and flags the report **mixed** (RP-D17). A report in review never refreshes itself.
* **Sign-off** is in order (RP-D11): the approvers are those named in the template's sign-off block, plus any the person adds to the report; each records
  person, time and the exact version; an approver can approve or ask for changes (no delegation); the person who generated the report may not approve it
  unless the template says so. When the last has approved, the report is APPROVED and frozen.
* Every change carries the revision read; a stale one is refused. A report may be at most 50 MB.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from . import generate as gen
from .model import STATUSES, TemplateError, normalize
from .store import (ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportStoreNotFound, ReportTemplates, _stamp, _user)

MAX_REPORT_BYTES = 50 * 1024 * 1024
MAX_APPROVERS = 12
_STEPS = {('WIP', 'DRAFT'), ('DRAFT', 'WIP'), ('DRAFT', 'PENDING')}


class Reports:
    def __init__(self, store: ReportTemplates):
        self.store = store
        self._clock = store._clock

    # -- reading -------------------------------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _summary(row) -> dict[str, Any]:
        parts = json.loads(row['parts_json'])
        signoff = json.loads(row['signoff_json'])
        return {'id': row['id'], 'template_id': row['template_id'], 'template_version': row['template_version'], 'name': row['name'], 'status': row['status'],
                'version': row['version'], 'revision': row['revision'], 'owner_id': row['owner_id'], 'as_of': row['as_of'], 'created_at': row['created_at'],
                'updated_at': row['updated_at'], 'updated_by': row['updated_by'], 'parts': len(parts), 'mixed': gen.is_mixed(parts),
                'conflicts': sum(1 for p in parts if p.get('conflict')), 'unfilled_prompts': len(gen.unfilled_prompts(parts)),
                'approvals': {'done': sum(1 for e in signoff if e['state'] == 'approved'), 'total': len(signoff)}}

    def _row(self, conn, report_id, *, deleted=False):
        row = conn.execute('SELECT * FROM report WHERE id = ?', (report_id,)).fetchone()
        if row is None or (row['deleted_at'] and not deleted):
            raise ReportStoreNotFound('That report does not exist.')
        return row

    def list(self, *, template_id: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        def read(conn):
            sql, params = 'SELECT * FROM report WHERE deleted_at IS NULL', []
            if template_id:
                sql += ' AND template_id = ?'
                params.append(template_id)
            if status:
                sql += ' AND status = ?'
                params.append(status)
            return [self._summary(r) for r in conn.execute(sql + ' ORDER BY updated_at DESC, id DESC', tuple(params)).fetchall()]
        return self.store._run(read)

    def get(self, report_id: str) -> dict[str, Any]:
        def read(conn):
            row = self._row(conn, report_id)
            out = self._summary(row)
            out.update(params=json.loads(row['params_json']), parts=json.loads(row['parts_json']), signoff=json.loads(row['signoff_json']),
                       template=json.loads(row['template_json']))
            return out
        return self.store._run(read)

    def events(self, report_id: str) -> list[dict[str, Any]]:
        def read(conn):
            self._row(conn, report_id)
            return [{'at': e['occurred_at'], 'by': e['by_user_id'], 'action': e['action'], 'from': e['from_status'], 'to': e['to_status'], 'version': e['version'],
                     'detail': e['detail']} for e in conn.execute('SELECT * FROM report_event WHERE report_id = ? ORDER BY occurred_at DESC, id DESC',
                                                                   (report_id,)).fetchall()]
        return self.store._run(read)

    # -- helpers -------------------------------------------------------------------------------------------------------------------------------------------------
    def _event(self, conn, report_id, user_id, action, before, after, version, detail=None):
        conn.execute('INSERT INTO report_event (id, report_id, occurred_at, by_user_id, action, from_status, to_status, version, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                     (uuid7(), report_id, _stamp(self._clock()), user_id, action, before, after, version, (detail or '')[:400] or None))

    @staticmethod
    def _signoff_from(template: dict) -> list[dict]:
        """The approvers named in the template's sign-off blocks, in order, each pending."""
        found: list[dict] = []

        def walk(blocks):
            for block in blocks:
                if block['type'] == 'sign_off':
                    for a in block['approvers']:
                        found.append({'name': a['name'], 'role': a['role'], 'state': 'pending', 'at': None, 'version': None, 'note': None, 'by': None,
                                      'added': False, 'self_approval': bool(block.get('self_approval'))})
                walk(block.get('blocks', []))
        walk(template['blocks'])
        return found

    def _write_parts(self, conn, row, user_id, parts, *, action, detail=None, extra: dict | None = None, signoff=None, status=None, version=None):
        """Save new parts under the rules: PENDING is not edited; an approved report starts the next version at WIP and clears its approvals."""
        before, ver = row['status'], row['version']
        if before == 'PENDING':
            raise ReportStoreForbidden('A report awaiting sign-off is not edited: an approver asks for changes first.')
        after = status or before
        sign = signoff if signoff is not None else json.loads(row['signoff_json'])
        if before == 'APPROVED':
            after, ver = 'WIP', ver + 1
            sign = [dict(e, state='pending', at=None, version=None, note=None, by=None) for e in sign]
            action = 'new_version'
        if version is not None:
            ver = version
        blob = json.dumps(parts, sort_keys=True)
        if len(blob.encode('utf-8')) > MAX_REPORT_BYTES:
            raise ReportStoreError('The report is larger than %d MB.' % (MAX_REPORT_BYTES // (1024 * 1024)))
        fields = {'status': after, 'version': ver, 'revision': row['revision'] + 1, 'updated_at': _stamp(self._clock()), 'updated_by': user_id,
                  'parts_json': blob, 'signoff_json': json.dumps(sign, sort_keys=True), **(extra or {})}
        conn.execute('UPDATE report SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in fields), tuple(fields.values()) + (row['id'],))
        self._event(conn, row['id'], user_id, action, before, after, ver, detail)

    def _guard(self, conn, report_id, expected_revision):
        row = self._row(conn, report_id)
        if row['revision'] != expected_revision:
            raise ReportStoreConflict('This report changed since you read it (now revision %d). Reload it before changing it.' % row['revision'])
        return row

    # -- generating ------------------------------------------------------------------------------------------------------------------------------------------------
    def generate(self, user_id, template_id: str, parameters: dict | None, provider, *, charts=None, author: str | None = None, name: str | None = None) -> dict[str, Any]:
        """A new report from a template as the signed-in person: version 1, WIP, one data time. Raises ``TemplateError`` if the parameters do not fit."""
        user_id = _user(user_id)
        found = self.store.get(template_id)
        template = found['template']
        now = self._clock()
        parts, info = gen.build_parts(template, parameters, provider, now=now, author=author, version=found['version'], charts=charts)
        from .preview import clean_parameters
        params = clean_parameters(normalize(template), parameters)
        title = (name or '%s, %s' % (template['name'], now.strftime('%Y-%m-%d'))).strip()[:160] or template['name']
        report_id = uuid7()

        def write(conn):
            stamp = _stamp(now)
            blob = json.dumps(parts, sort_keys=True)
            if len(blob.encode('utf-8')) > MAX_REPORT_BYTES:
                raise ReportStoreError('The report is larger than %d MB.' % (MAX_REPORT_BYTES // (1024 * 1024)))
            conn.execute('INSERT INTO report (id, template_id, template_version, name, status, version, revision, owner_id, as_of, created_at, updated_at, updated_by, '
                         "params_json, template_json, parts_json, signoff_json) VALUES (?, ?, ?, ?, 'WIP', 1, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (report_id, template_id, found['version'], title, user_id, stamp, _stamp(self._clock()), _stamp(self._clock()), user_id,
                          json.dumps(params, sort_keys=True), json.dumps(template, sort_keys=True), blob, json.dumps(self._signoff_from(template), sort_keys=True)))
            self._event(conn, report_id, user_id, 'generate', None, 'WIP', 1, 'from %s version %d' % (template['name'], found['version']))
        self.store._run(write, write=True)
        return dict(self.get(report_id), found=info)

    def regenerate(self, user_id, report_id: str, expected_revision: int, provider, *, charts=None, author: str | None = None, only: set | None = None) -> dict[str, Any]:
        """Run the template again and merge (RP-D10). ``only`` (template block ids) refreshes those blocks alone and flags the report mixed (RP-D17)."""
        user_id = _user(user_id)
        current = self.get(report_id)
        if current['status'] in ('PENDING', 'APPROVED'):
            raise ReportStoreForbidden('A report in review or approved never refreshes by itself: make a new draft version to bring in newer data.'
                                       if current['status'] == 'PENDING' else
                                       'An approved report is not refreshed; edit it to start the next version, or generate a new report.')
        now = self._clock()
        parts, info = gen.build_parts(current['template'], current['params'], provider, now=now, author=author, version=current['template_version'], charts=charts)
        if only:
            parts = gen.refresh_selected(current['parts'], parts, set(only))
        merged, summary = gen.merge(current['parts'], parts)

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            extra = {} if only else {'as_of': _stamp(now)}
            self._write_parts(conn, row, user_id, merged, action='regenerate', extra=extra,
                              detail=('%d block(s) only; ' % len(only) if only else '') + '%d conflict(s), %d edit(s) kept' % (summary['conflicts'], summary['kept_edits']))
        self.store._run(write, write=True)
        return dict(self.get(report_id), found=info, merge=summary)

    # -- editing ---------------------------------------------------------------------------------------------------------------------------------------------------
    def _edit(self, user_id, report_id, expected_revision, action, change: Callable[[list], list], detail=None):
        user_id = _user(user_id)

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            try:
                parts = change(json.loads(row['parts_json']))
            except gen.EditError as error:
                raise ReportStoreError(str(error)) from None
            self._write_parts(conn, row, user_id, parts, action=action, detail=detail)
        self.store._run(write, write=True)
        return self.get(report_id)

    def edit_part(self, user_id, report_id, expected_revision, key, content):
        return self._edit(user_id, report_id, expected_revision, 'edit', lambda p: gen.edit_part(p, key, content))

    def revert_part(self, user_id, report_id, expected_revision, key):
        return self._edit(user_id, report_id, expected_revision, 'revert', lambda p: gen.revert_part(p, key))

    def add_written(self, user_id, report_id, expected_revision, after, kind, content):
        return self._edit(user_id, report_id, expected_revision, 'write', lambda p: gen.add_written(p, after, kind, content, 'w' + uuid7()[:12]))

    def edit_written(self, user_id, report_id, expected_revision, key, content):
        return self._edit(user_id, report_id, expected_revision, 'edit', lambda p: gen.edit_part_written(p, key, content))

    def remove_written(self, user_id, report_id, expected_revision, key):
        return self._edit(user_id, report_id, expected_revision, 'remove', lambda p: gen.remove_written(p, key))

    def move_written(self, user_id, report_id, expected_revision, key, delta):
        return self._edit(user_id, report_id, expected_revision, 'move', lambda p: gen.move_written(p, key, delta))

    def resolve_conflict(self, user_id, report_id, expected_revision, key, choice):
        return self._edit(user_id, report_id, expected_revision, 'resolve', lambda p: gen.resolve_conflict(p, key, choice), detail=choice)

    def rename(self, user_id, report_id, expected_revision, name):
        user_id = _user(user_id)
        if not isinstance(name, str) or not name.strip() or len(name) > 160 or '\n' in name:
            raise ReportStoreError('A report name is one line of up to 160 characters.')

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            if row['status'] == 'PENDING':
                raise ReportStoreForbidden('A report awaiting sign-off is not changed.')
            conn.execute('UPDATE report SET name = ?, revision = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (name.strip(), row['revision'] + 1, _stamp(self._clock()), user_id, report_id))
            self._event(conn, report_id, user_id, 'rename', row['status'], row['status'], row['version'])
        self.store._run(write, write=True)
        return self.get(report_id)

    # -- review and sign-off ----------------------------------------------------------------------------------------------------------------------------------------
    def set_status(self, user_id, report_id: str, to: str, expected_revision: int) -> dict[str, Any]:
        """WIP to DRAFT, DRAFT back to WIP, DRAFT to PENDING (sent for sign-off; refused with unresolved conflicts, an unfilled needed prompt or no approver)."""
        user_id = _user(user_id)
        if to not in STATUSES:
            raise ReportStoreError('The status is one of: %s.' % ', '.join(STATUSES))

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            before = row['status']
            if (before, to) not in _STEPS:
                raise ReportStoreError('A report cannot go from %s to %s here (approval is by the approvers, one after another).' % (before, to))
            if to == 'PENDING':
                parts = json.loads(row['parts_json'])
                sign = json.loads(row['signoff_json'])
                if any(p.get('conflict') for p in parts):
                    raise ReportStoreError('Resolve the conflicts first: some text you edited changed in the newly generated text.')
                if gen.unfilled_prompts(parts):
                    raise ReportStoreError('Fill the prompted fields that are needed before sign-off.')
                if not sign:
                    raise ReportStoreError('Name at least one approver before sending the report for sign-off.')
                sign = [dict(e, state='pending', at=None, version=None, note=None, by=None) for e in sign]
                conn.execute('UPDATE report SET signoff_json = ? WHERE id = ?', (json.dumps(sign, sort_keys=True), report_id))
            conn.execute('UPDATE report SET status = ?, revision = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (to, row['revision'] + 1, _stamp(self._clock()), user_id, report_id))
            self._event(conn, report_id, user_id, 'status', before, to, row['version'])
        self.store._run(write, write=True)
        return self.get(report_id)

    def add_approver(self, user_id, report_id: str, expected_revision: int, name: str, role: str = '') -> dict[str, Any]:
        """An approver added to this report only (RP-D18); the template's own stay."""
        user_id = _user(user_id)
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not isinstance(role, str) or len(role) > 80:
            raise ReportStoreError('An approver has a name and, if you like, a role.')

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            if row['status'] not in ('WIP', 'DRAFT'):
                raise ReportStoreForbidden('Approvers are added before the report is sent for sign-off.')
            sign = json.loads(row['signoff_json'])
            if len(sign) >= MAX_APPROVERS:
                raise ReportStoreError('A report has at most %d approvers.' % MAX_APPROVERS)
            sign.append({'name': name.strip(), 'role': role.strip(), 'state': 'pending', 'at': None, 'version': None, 'note': None, 'by': None, 'added': True,
                         'self_approval': False})
            conn.execute('UPDATE report SET signoff_json = ?, revision = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (json.dumps(sign, sort_keys=True), row['revision'] + 1, _stamp(self._clock()), user_id, report_id))
            self._event(conn, report_id, user_id, 'approver', row['status'], row['status'], row['version'], name.strip())
        self.store._run(write, write=True)
        return self.get(report_id)

    def sign(self, user_id, report_id: str, expected_revision: int, decision: str, *, username: str | None = None, can_sign: bool = False, is_admin: bool = False,
             note: str = '', known_users: frozenset = frozenset()) -> dict[str, Any]:
        """The next approver in order approves or asks for changes (RP-D11, RP-D18). ``can_sign`` is the permission to sign off; ``username`` is the signed-in
        name. An approver named after a person (a name in ``known_users``) is signed by that person or an Administrator; any other name is a name from the
        local list of the single-user release, and anyone with the permission may sign it, recorded under who they are."""
        user_id = _user(user_id)
        if decision not in ('approve', 'changes'):
            raise ReportStoreError('A sign-off decision is approve or changes.')
        if not can_sign:
            raise ReportStoreForbidden('Signing off needs the permission to sign off reports.')
        note = (note or '').strip()
        if decision == 'changes' and not note:
            raise ReportStoreError('Say what needs to change.')
        if len(note) > 400:
            raise ReportStoreError('A note is at most 400 characters.')

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            if row['status'] != 'PENDING':
                raise ReportStoreError('Only a report awaiting sign-off is signed.')
            sign = json.loads(row['signoff_json'])
            index = next((i for i, e in enumerate(sign) if e['state'] == 'pending'), None)
            if index is None:
                raise ReportStoreError('Every approver has already decided.')
            entry = sign[index]
            named = (username or '').casefold() == entry['name'].casefold()
            if entry['name'].casefold() in known_users and not (named or is_admin):
                raise ReportStoreForbidden('The next approver is %s.' % entry['name'])
            if decision == 'approve' and row['owner_id'] == user_id and not entry.get('self_approval'):
                raise ReportStoreForbidden('The person who generated a report cannot approve it (the template does not allow it).')
            entry.update(state='approved' if decision == 'approve' else 'changes_requested', at=_stamp(self._clock()), version=row['version'], note=note or None, by=user_id)
            status = 'PENDING'
            if decision == 'changes':
                status = 'DRAFT'
            elif all(e['state'] == 'approved' for e in sign):
                status = 'APPROVED'
            conn.execute('UPDATE report SET signoff_json = ?, status = ?, revision = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (json.dumps(sign, sort_keys=True), status, row['revision'] + 1, _stamp(self._clock()), user_id, report_id))
            self._event(conn, report_id, user_id, 'approve' if decision == 'approve' else 'changes', 'PENDING', status, row['version'], '%s%s' % (entry['name'], ': ' + note if note else ''))
        self.store._run(write, write=True)
        return self.get(report_id)

    def delete(self, user_id, report_id: str, expected_revision: int) -> dict[str, Any]:
        user_id = _user(user_id)

        def write(conn):
            row = self._guard(conn, report_id, expected_revision)
            if row['status'] in ('PENDING', 'APPROVED'):
                raise ReportStoreForbidden('A report that is awaiting sign-off or approved is not deleted.')
            if conn.execute('SELECT 1 FROM report_send WHERE report_id = ?', (report_id,)).fetchone():
                raise ReportStoreForbidden('A report that was sent is kept with its send log.')
            conn.execute('UPDATE report SET deleted_at = ? WHERE id = ?', (_stamp(self._clock()), report_id))
            self._event(conn, report_id, user_id, 'delete', row['status'], None, row['version'])
        self.store._run(write, write=True)
        return {'deleted': report_id}

    # -- the document ------------------------------------------------------------------------------------------------------------------------------------------
    def document(self, report_id: str):
        """``(Document, report)`` for the writers: parts plus the recorded sign-off, with the report's own facts in the header and footer."""
        from ..report_engine import Meta
        report = self.get(report_id)
        t = report['template']
        def human(stamp):
            return stamp.replace('T', ' ')[:16] + ' UTC'
        meta = Meta(title=report['name'], template_name=t['name'], template_version=report['template_version'], generated_at=human(report['created_at']),
                    as_of=human(report['as_of']), author=None, classification=t.get('classification'))
        return gen.parts_to_document(report['parts'], meta, signoff=report['signoff'] or None), report
