# SPDX-License-Identifier: PostgreSQL
"""Per-user trash allowance for the BI library, and the trash can operations.

A user's trash holds the items that user trashed (a collection trash charges
the user who trashed it).  The allowance is measured in bytes of saved design
text and counts only trashed items; live items are never limited.  When a
trash action would take a user over the limit it is refused, and nothing is
ever deleted without the user (or a manager) choosing to empty the trash.

The limit of a user is, in order: the user's own limit in the project, the
project default, then ``DEFAULT_TRASH_LIMIT_BYTES``.  User ``0`` in
``library_trash_limit`` stands for the project default.
"""

from __future__ import annotations

from typing import Any

from .service import (
    DesignStore,
    DesignStoreConflict,
    DesignStoreError,
    _utc_now,
)

DEFAULT_TRASH_LIMIT_BYTES = 256 * 1024 * 1024
PROJECT_DEFAULT_USER = 0


class TrashQuotaExceeded(DesignStoreConflict):
    """A trash action would take the user over the trash allowance."""


def design_bytes(conn, design_ids: list[str]) -> int:
    """Bytes of saved design text held by the given designs."""
    total = 0
    for design_id in design_ids:
        row = conn.execute(
            'SELECT COALESCE(SUM(OCTET_LENGTH(ddn_text)), 0) AS n '
            'FROM design_version WHERE design_id = ?', (design_id,)).fetchone()
        total += int(row['n'] or 0)
    return total


def limit_for(conn, project_id: str, user_id: int) -> int:
    for who in (user_id, PROJECT_DEFAULT_USER):
        row = conn.execute(
            'SELECT limit_bytes FROM library_trash_limit '
            'WHERE project_id = ? AND user_id = ?', (project_id, who)).fetchone()
        if row is not None:
            return int(row['limit_bytes'])
    return DEFAULT_TRASH_LIMIT_BYTES


def used_by(conn, project_id: str, user_id: int) -> tuple[int, int]:
    """(bytes, item count) of the items this user has in the trash."""
    ids = [r['design_id'] for r in conn.execute(
        'SELECT design_id FROM library_item WHERE project_id = ? '
        'AND trashed_by = ? AND trashed_at IS NOT NULL',
        (project_id, user_id)).fetchall()]
    return design_bytes(conn, ids), len(ids)


def check_quota(conn, project_id: str, user_id: int, extra_bytes: int) -> None:
    """Raise TrashQuotaExceeded when ``extra_bytes`` more would not fit."""
    used, _items = used_by(conn, project_id, user_id)
    limit = limit_for(conn, project_id, user_id)
    if used + extra_bytes > limit:
        raise TrashQuotaExceeded(
            f'Not enough trash space: {used + extra_bytes} bytes would be used '
            f'of {limit}. Empty the trash or restore something first.')


class TrashCan:
    """Usage, limits, and emptying of the trash of one project."""

    def __init__(self, store: DesignStore):
        self.store = store

    def usage(self, project_id: str, user_id: int) -> dict[str, Any]:
        with self.store._lock:
            conn = self.store._connect()
            try:
                used, items = used_by(conn, project_id, user_id)
                collections = conn.execute(
                    'SELECT COUNT(*) AS n FROM library_collection WHERE project_id = ? '
                    'AND trashed_by = ? AND trashed_at IS NOT NULL',
                    (project_id, user_id)).fetchone()['n']
                return {'user_id': user_id, 'used_bytes': used,
                        'limit_bytes': limit_for(conn, project_id, user_id),
                        'items': items, 'collections': int(collections)}
            finally:
                conn.close()

    def usage_by_user(self, project_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            conn = self.store._connect()
            try:
                users = sorted({r['u'] for r in conn.execute(
                    'SELECT trashed_by AS u FROM library_item WHERE project_id = ? '
                    'AND trashed_at IS NOT NULL AND trashed_by IS NOT NULL '
                    'UNION SELECT trashed_by FROM library_collection WHERE '
                    'project_id = ? AND trashed_at IS NOT NULL AND trashed_by IS NOT NULL',
                    (project_id, project_id)).fetchall()})
            finally:
                conn.close()
        return [self.usage(project_id, u) for u in users]

    def set_limit(self, project_id: str, *, user_id: int | None,
                  limit_bytes: int | None, actor_id: int) -> dict[str, Any]:
        """Set a user's limit, or the project default when ``user_id`` is None.

        ``limit_bytes`` of None removes the override.
        """
        who = PROJECT_DEFAULT_USER if user_id is None else int(user_id)
        if limit_bytes is not None and (
                isinstance(limit_bytes, bool) or not isinstance(limit_bytes, int)
                or limit_bytes < 0):
            raise DesignStoreError('limit_bytes must be a whole number of bytes, 0 or more')
        with self.store._lock:
            conn = self.store._connect()
            try:
                if limit_bytes is None:
                    conn.execute('DELETE FROM library_trash_limit WHERE project_id = ? '
                                 'AND user_id = ?', (project_id, who))
                else:
                    conn.upsert('library_trash_limit',
                                {'project_id': project_id, 'user_id': who},
                                {'limit_bytes': limit_bytes, 'updated_by': actor_id,
                                 'updated_at': _utc_now()})
                conn.commit()
                return {'project_id': project_id, 'user_id': user_id,
                        'limit_bytes': limit_for(conn, project_id, who)}
            finally:
                conn.close()

    def empty(self, project_id: str, *, user_id: int) -> dict[str, Any]:
        """Permanently delete what ``user_id`` has in the trash of the project.

        Items go first, then the collections that user trashed.  Cannot be undone.
        """
        with self.store._lock:
            conn = self.store._connect()
            try:
                design_ids = [r['design_id'] for r in conn.execute(
                    'SELECT design_id FROM library_item WHERE project_id = ? '
                    'AND trashed_by = ? AND trashed_at IS NOT NULL',
                    (project_id, user_id)).fetchall()]
                collection_ids = [r['id'] for r in conn.execute(
                    'SELECT id FROM library_collection WHERE project_id = ? '
                    'AND trashed_by = ? AND trashed_at IS NOT NULL',
                    (project_id, user_id)).fetchall()]
                freed = design_bytes(conn, design_ids)
            finally:
                conn.close()
        for design_id in design_ids:
            self.store.delete_design(design_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                removed = 0
                # Children before parents; a collection that still holds live
                # items or live children stays (it was only partly trashed).
                for cid in reversed(collection_ids):
                    busy = conn.execute(
                        'SELECT COUNT(*) AS n FROM library_item WHERE collection_id = ?',
                        (cid,)).fetchone()['n'] + conn.execute(
                        'SELECT COUNT(*) AS n FROM library_collection WHERE parent_id = ?',
                        (cid,)).fetchone()['n']
                    if busy:
                        continue
                    conn.execute('DELETE FROM library_collection WHERE id = ?', (cid,))
                    removed += 1
                if collection_ids:
                    conn.commit()
            finally:
                conn.close()
        return {'items': len(design_ids), 'collections': removed, 'freed_bytes': freed}
