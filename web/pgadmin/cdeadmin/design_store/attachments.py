##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Attachments: photos, documents and links on items (docs/ATTACHMENTS.md).

One service for every module (AT-D1). A module names the item an attachment
belongs to with an *owner kind* (for example ``hr.host`` or ``pm.asset``) and an
*owner id*; this service neither knows nor cares what the item is.

What it keeps to:

* Three kinds (AT-D2): an image, a document or other file, and a link.
* Files live in the design store's content-addressed blob table (AT-D6), each
  up to 50 MiB (AT-D5); the 16 MiB screenshot cap is a separate limit and is
  untouched (AT-D8). The same bytes attached twice are stored once.
* Never executed, never fetched, never sent (AT-D3): a file is only stored and
  read back; a link is only stored. A link's state is *not checked* until a
  person asks; this service records the result of such a check but does not make
  the request.
* Programs and scripts are refused by a deny list (AT-06), by name and by what
  the bytes are, never by the name alone. The list is a parameter so an
  administrator can change it.
* Sensitive attachments are hidden from a caller who may not see them (AT-10).
  Whether a caller may view, attach or remove is the caller's permission check
  (AT-11); this service takes the answer as an argument and defaults to the safe
  one.
* Replacing a file keeps the earlier version (AT-07); removing keeps the record
  and records who and when. Every change is an event for the activity journal.
"""

from __future__ import annotations

import mimetypes
import re
from typing import Any
from urllib.parse import urlsplit

from .identifiers import uuid7
from .schema import MAX_ATTACHMENT_BYTES
from .service import (
    DesignStore, DesignStoreError, DesignStoreNotFound, _utc_now,
)

KINDS = ('image', 'document', 'file', 'link')
LINK_STATES = ('not_checked', 'reachable', 'moved', 'not_found')
MAX_TITLE = 300
MAX_NOTE = 2000
MAX_URL = 2000

#: Extensions refused by default: programs, installers and scripts (AT-06).
DEFAULT_DENY_EXTENSIONS = frozenset({
    'exe', 'dll', 'com', 'bat', 'cmd', 'msi', 'scr', 'pif', 'cpl', 'msc',
    'ps1', 'psm1', 'vbs', 'vbe', 'js', 'jse', 'wsf', 'wsh', 'hta', 'reg',
    'lnk', 'jar', 'sh', 'bash', 'zsh', 'csh', 'py', 'pyc', 'rb', 'pl', 'php',
    'app', 'apk', 'ipa', 'dmg', 'pkg', 'deb', 'rpm', 'appimage', 'run', 'bin',
    'so', 'dylib', 'sys', 'drv', 'ocx', 'gadget',
})

_OWNER_KIND = re.compile(r'^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$')
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_IMAGE_TYPES = frozenset({
    'image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/bmp',
    'image/tiff',
})
_DOCUMENT_TYPES = frozenset({
    'application/pdf', 'application/rtf', 'application/msword',
    'application/vnd.ms-excel', 'application/vnd.ms-powerpoint',
})
_DOCUMENT_PREFIXES = (
    'application/vnd.openxmlformats-officedocument.',
    'application/vnd.oasis.opendocument.',
)
_PLAIN_DOCUMENTS = frozenset({'text/plain', 'text/markdown', 'text/csv'})
_MACHO_MAGICS = (b'\xfe\xed\xfa\xce', b'\xfe\xed\xfa\xcf', b'\xce\xfa\xed\xfe',
                 b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe')


class AttachmentRefused(DesignStoreError):
    """The attachment is not accepted; the message says why in plain words."""

    code = 'attachment_refused'


def _clean_text(value, name, limit, required=False):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise AttachmentRefused('%s must be text.' % name)
    if _CONTROL.search(value.replace('\n', ' ')):
        raise AttachmentRefused('%s cannot contain control characters.' % name)
    value = value.strip()
    if required and not value:
        raise AttachmentRefused('%s is required.' % name)
    if len(value) > limit:
        raise AttachmentRefused('%s is at most %d characters.' % (name, limit))
    return value


def clean_file_name(name):
    """The file name only, with no folder part and no control characters."""
    if not isinstance(name, str):
        raise AttachmentRefused('A file name is required.')
    name = re.split(r'[\\/]', name.replace('\x00', ''))[-1].strip()
    name = _CONTROL.sub('', name)
    if not name or name in ('.', '..'):
        raise AttachmentRefused('A file name is required.')
    return name[:MAX_TITLE]


def _is_pe(data):
    if len(data) < 64 or data[:2] != b'MZ':
        return False
    offset = int.from_bytes(data[60:64], 'little')
    return data[offset:offset + 4] == b'PE\x00\x00'


def program_reason(file_name, data, deny_extensions=DEFAULT_DENY_EXTENSIONS):
    """Why the file is a program or script, or ``None`` if it is not one."""
    extension = file_name.rsplit('.', 1)[-1].lower() if '.' in file_name else ''
    if extension in deny_extensions:
        return 'files ending in .%s are programs or scripts' % extension
    head = bytes(data[:4])
    if _is_pe(data):
        return 'the file is a Windows program'
    if head == b'\x7fELF':
        return 'the file is a Linux program'
    if head in _MACHO_MAGICS and extension != 'class':
        return 'the file is a macOS program'
    if data[:2] == b'#!':
        return 'the file is a script'
    if data[:4] == b'L\x00\x00\x00' and data[4:20] == (
            b'\x01\x14\x02\x00\x00\x00\x00\x00\xc0\x00\x00\x00\x00\x00\x00F'):
        return 'the file is a Windows shortcut'
    return None


def sniff_media_type(file_name, data):
    """What the bytes are, not what the name claims."""
    head = bytes(data[:16])
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if head[:6] in (b'GIF87a', b'GIF89a'):
        return 'image/gif'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    if head.startswith(b'%PDF-'):
        return 'application/pdf'
    guess, _ = mimetypes.guess_type(file_name)
    if guess is None:
        return 'application/octet-stream'
    if guess in _IMAGE_TYPES or guess == 'image/svg+xml':
        # The name says picture but the bytes are not one we recognise: keep it
        # as a file, never show it as an image (a page can hide in an SVG).
        return 'application/octet-stream'
    return guess


def kind_for(media_type):
    if media_type in _IMAGE_TYPES:
        return 'image'
    if (media_type in _DOCUMENT_TYPES or media_type in _PLAIN_DOCUMENTS
            or media_type.startswith(_DOCUMENT_PREFIXES)):
        return 'document'
    return 'file'


def clean_link(url):
    if not isinstance(url, str):
        raise AttachmentRefused('A link needs a web address.')
    url = url.strip()
    if not url or len(url) > MAX_URL or re.search(r'[\x00-\x20\x7f<>"\\]', url):
        raise AttachmentRefused(
            'A link is a web address of up to %d characters with no spaces.'
            % MAX_URL)
    parts = urlsplit(url)
    if parts.scheme.lower() not in ('http', 'https') or not parts.netloc:
        raise AttachmentRefused(
            'A link must start with http:// or https:// and name a site.')
    return url


def _owner(owner_kind, owner_id):
    if not isinstance(owner_kind, str) or not _OWNER_KIND.match(owner_kind):
        raise AttachmentRefused(
            'The owner kind is a module and an item, for example hr.host.')
    if (not isinstance(owner_id, str) or not owner_id.strip()
            or len(owner_id) > 200 or _CONTROL.search(owner_id)):
        raise AttachmentRefused('The owner id is required.')
    return owner_kind, owner_id.strip()


class AttachmentService:
    """Attach, list, read, replace and remove attachments on items."""

    def __init__(self, store: DesignStore, *,
                 max_bytes: int = MAX_ATTACHMENT_BYTES,
                 max_item_bytes: int | None = None,
                 deny_extensions=DEFAULT_DENY_EXTENSIONS):
        if not 0 < max_bytes <= MAX_ATTACHMENT_BYTES:
            raise ValueError(
                'The limit is between 1 byte and %d bytes (50 MiB); it can be '
                'lowered, not raised.' % MAX_ATTACHMENT_BYTES)
        self.store = store
        self.max_bytes = max_bytes
        self.max_item_bytes = max_item_bytes
        self.deny_extensions = frozenset(deny_extensions)

    # -- adding --------------------------------------------------------------

    def add_file(self, owner_kind, owner_id, file_name, data, *, user_id,
                 title=None, note='', sensitive=False, taken_at=None,
                 replaces=None) -> dict[str, Any]:
        owner_kind, owner_id = _owner(owner_kind, owner_id)
        file_name = clean_file_name(file_name)
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise AttachmentRefused('The file must be bytes.')
        raw = bytes(data)
        if not raw:
            raise AttachmentRefused('The file is empty.')
        if len(raw) > self.max_bytes:
            raise AttachmentRefused(
                'The file is %.1f MiB; the limit is %.0f MiB.'
                % (len(raw) / 1048576, self.max_bytes / 1048576))
        reason = program_reason(file_name, raw, self.deny_extensions)
        if reason:
            raise AttachmentRefused(
                'This file is not accepted: %s, and attachments are never '
                'run.' % reason)
        title = _clean_text(title if title else file_name, 'The title',
                            MAX_TITLE, required=True)
        note = _clean_text(note, 'The note', MAX_NOTE)
        media_type = sniff_media_type(file_name, raw)
        kind = kind_for(media_type)
        if self.max_item_bytes is not None:
            used = self.usage(owner_kind, owner_id)['bytes']
            if replaces:
                used -= int(self._row(replaces)['size'] or 0)
            if used + len(raw) > self.max_item_bytes:
                raise AttachmentRefused(
                    'This item can hold %.0f MiB of attachments in all.'
                    % (self.max_item_bytes / 1048576))
        blob = self.store.put_blob(media_type, raw, limit=self.max_bytes)
        return self._insert(
            owner_kind, owner_id, kind, title, note, user_id,
            file_name=file_name, media_type=media_type, sha256=blob['sha256'],
            size=len(raw), sensitive=sensitive, taken_at=taken_at,
            replaces_id=replaces)

    def add_link(self, owner_kind, owner_id, url, title, *, user_id, note='',
                 sensitive=False) -> dict[str, Any]:
        owner_kind, owner_id = _owner(owner_kind, owner_id)
        url = clean_link(url)
        title = _clean_text(title, 'The title', MAX_TITLE, required=True)
        note = _clean_text(note, 'The note', MAX_NOTE)
        return self._insert(owner_kind, owner_id, 'link', title, note, user_id,
                            url=url, sensitive=sensitive)

    def replace_file(self, attachment_id, file_name, data, *, user_id,
                     title=None, note=None) -> dict[str, Any]:
        """A newer file; the earlier version is kept (AT-07)."""
        old = self._row(attachment_id)
        if old['kind'] == 'link' or old['removed_at'] or not self._is_head(
                attachment_id):
            raise AttachmentRefused(
                'Only the current version of a file can be replaced.')
        return self.add_file(
            old['owner_kind'], old['owner_id'], file_name, data,
            user_id=user_id, title=title if title is not None else old['title'],
            note=note if note is not None else old['note'],
            sensitive=bool(old['is_sensitive']), replaces=attachment_id)

    # -- reading -------------------------------------------------------------

    def list(self, owner_kind, owner_id, *,
             can_view_sensitive=False) -> list[dict[str, Any]]:
        """The item's current attachments, oldest first, without file bytes."""
        owner_kind, owner_id = _owner(owner_kind, owner_id)
        sql = ('SELECT * FROM attachment a WHERE a.owner_kind = ? '
               'AND a.owner_id = ? AND a.removed_at IS NULL '
               'AND NOT EXISTS (SELECT 1 FROM attachment r '
               'WHERE r.replaces_id = a.id AND r.removed_at IS NULL) ')
        if not can_view_sensitive:
            sql += 'AND a.is_sensitive = 0 '
        sql += 'ORDER BY a.added_at, a.id'
        return [self._record(r) for r in self._query(sql, (owner_kind, owner_id))]

    def get(self, attachment_id, *, can_view_sensitive=False):
        row = self._row(attachment_id)
        if row['is_sensitive'] and not can_view_sensitive:
            raise DesignStoreNotFound('Attachment not found')
        return self._record(row)

    def read_file(self, attachment_id, *, can_view_sensitive=False):
        """The record and the file's bytes. Reading is the only thing done."""
        record = self.get(attachment_id, can_view_sensitive=can_view_sensitive)
        if record['kind'] == 'link':
            raise AttachmentRefused('A link has no file to read.')
        blob = self.store.get_blob(record['sha256'])
        return record, blob['bytes']

    def history(self, attachment_id, *, can_view_sensitive=False):
        """Every version of a file, newest first (AT-07)."""
        chain = []
        current = self._row(attachment_id)
        while current is not None:
            chain.append(current)
            current = (self._row(current['replaces_id'])
                       if current['replaces_id'] else None)
        if any(r['is_sensitive'] for r in chain) and not can_view_sensitive:
            raise DesignStoreNotFound('Attachment not found')
        return [self._record(r) for r in chain]

    def events(self, attachment_id):
        """What happened to it, for the activity journal."""
        rows = self._query(
            'SELECT * FROM attachment_event WHERE attachment_id = ? '
            'ORDER BY occurred_at, id', (attachment_id,))
        return [dict(r) for r in rows]

    def usage(self, owner_kind, owner_id):
        """How many current attachments the item has and their bytes."""
        owner_kind, owner_id = _owner(owner_kind, owner_id)
        rows = self._query(
            'SELECT COUNT(*) AS n, COALESCE(SUM(a.size), 0) AS bytes '
            'FROM attachment a WHERE a.owner_kind = ? AND a.owner_id = ? '
            'AND a.removed_at IS NULL AND NOT EXISTS (SELECT 1 FROM attachment r '
            'WHERE r.replaces_id = a.id AND r.removed_at IS NULL)',
            (owner_kind, owner_id))
        return {'count': int(rows[0]['n']), 'bytes': int(rows[0]['bytes'])}

    # -- changing ------------------------------------------------------------

    def remove(self, attachment_id, *, user_id):
        """Remove the attachment and every earlier version of it; the record
        stays, with who and when (AT-07)."""
        head = self._row(attachment_id)
        if head['removed_at']:
            return self._record(head)
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                current = head
                while current is not None:
                    conn.execute(
                        'UPDATE attachment SET removed_at = ?, removed_by = ? '
                        'WHERE id = ? AND removed_at IS NULL',
                        (now, user_id, current['id']))
                    current = (self._row(current['replaces_id'], conn)
                               if current['replaces_id'] else None)
                self._event(conn, attachment_id, 'removed', now, user_id)
                conn.commit()
            finally:
                conn.close()
        self._journal(user_id, 'removed', attachment_id, head)
        return self._record(self._row(attachment_id))

    def set_sensitive(self, attachment_id, sensitive, *, user_id):
        row = self._row(attachment_id)
        flag = 1 if sensitive else 0
        if row['is_sensitive'] == flag:
            return self._record(row)
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                conn.execute(
                    'UPDATE attachment SET is_sensitive = ? WHERE id = ?',
                    (flag, attachment_id))
                self._event(conn, attachment_id,
                            'marked_sensitive' if flag else 'unmarked_sensitive',
                            now, user_id)
                conn.commit()
            finally:
                conn.close()
        self._journal(user_id, 'marked_sensitive' if flag else 'unmarked_sensitive', attachment_id, row)
        return self._record(self._row(attachment_id))

    def record_link_check(self, attachment_id, state, *, user_id):
        """Record the result of a check a person asked for. This service never
        makes the request itself (AT-05)."""
        if state not in LINK_STATES or state == 'not_checked':
            raise AttachmentRefused(
                'A checked link is reachable, moved or not found.')
        row = self._row(attachment_id)
        if row['kind'] != 'link':
            raise AttachmentRefused('Only a link can be checked.')
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                conn.execute(
                    'UPDATE attachment SET link_state = ?, link_checked_at = ? '
                    'WHERE id = ?', (state, now, attachment_id))
                self._event(conn, attachment_id, 'link_checked', now, user_id)
                conn.commit()
            finally:
                conn.close()
        self._journal(user_id, 'link_checked', attachment_id, row)
        return self._record(self._row(attachment_id))

    # -- internals -----------------------------------------------------------

    def _insert(self, owner_kind, owner_id, kind, title, note, user_id, *,
                file_name=None, media_type=None, sha256=None, size=None,
                url=None, sensitive=False, taken_at=None, replaces_id=None):
        new_id = uuid7()
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                conn.execute(
                    'INSERT INTO attachment (id, owner_kind, owner_id, kind, '
                    'title, note, file_name, media_type, sha256, size, url, '
                    'taken_at, is_sensitive, added_by, added_at, replaces_id) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (new_id, owner_kind, owner_id, kind, title, note, file_name,
                     media_type, sha256, size, url, taken_at,
                     1 if sensitive else 0, user_id, now, replaces_id))
                self._event(conn, new_id,
                            'replaced' if replaces_id else 'added', now, user_id)
                conn.commit()
            finally:
                conn.close()
        self._journal(user_id, 'replaced' if replaces_id else 'added', new_id, {'owner_kind': owner_kind, 'kind': kind})
        return self._record(self._row(new_id))

    @staticmethod
    def _journal(user_id, action, attachment_id, row):
        """Note the change in the person's own activity journal, after it is committed; best effort, and without the title or note."""
        try:
            from pgadmin.cdeadmin.workspace import activity_hooks
            activity_hooks.attachment_changed(user_id, action, attachment_id, owner_kind=row['owner_kind'], attachment_kind=row['kind'])
        except Exception:  # noqa: BLE001
            pass

    def _event(self, conn, attachment_id, action, when, user_id):
        conn.execute(
            'INSERT INTO attachment_event (id, attachment_id, action, '
            'occurred_at, by_user_id) VALUES (?, ?, ?, ?, ?)',
            (uuid7(), attachment_id, action, when, user_id))

    def _query(self, sql, params=()):
        with self.store._lock:
            conn = self.store._connect()
            try:
                return conn.execute(sql, params).fetchall()
            finally:
                conn.close()

    def _row(self, attachment_id, conn=None):
        if conn is not None:
            row = conn.execute('SELECT * FROM attachment WHERE id = ?',
                               (attachment_id,)).fetchone()
        else:
            rows = self._query('SELECT * FROM attachment WHERE id = ?',
                               (attachment_id,))
            row = rows[0] if rows else None
        if row is None:
            raise DesignStoreNotFound('Attachment not found')
        return row

    def _is_head(self, attachment_id):
        rows = self._query(
            'SELECT 1 FROM attachment WHERE replaces_id = ? '
            'AND removed_at IS NULL', (attachment_id,))
        return not rows

    @staticmethod
    def _record(row):
        record = dict(row)
        record['sensitive'] = bool(record.pop('is_sensitive'))
        return record
