##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""BI library: collections, item placement, tags and trash.

Owner decisions, 2026-11-29: the library has both a collection hierarchy and
cross-cutting tags; deleted items go to a trash and are removed for good only
by a typed permanent delete; the hierarchy lives in the design store, beside
the design and version tables (``designs.fdb``).

A design is an item of at most one collection (none means the root).  The
library never changes a design's DDN or versions: placing, tagging or trashing
an item is library state, not a design save.  Permanent deletion hands the
design to ``DesignStore.delete_design``, which already removes its versions,
bindings and unreferenced blobs.
"""

from __future__ import annotations

from typing import Any, Iterable

from .ddn_elements import inspect_ddn_text
from .identifiers import uuid7
from .library_trash import check_quota, design_bytes
from .service import (
    DesignStore,
    DesignStoreConflict,
    DesignStoreError,
    DesignStoreNotFound,
    _utc_now,
)

MAX_NAME = 200
MAX_TAG = 100


def _clean(value: Any, label: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DesignStoreError(f'{label} is required')
    text = value.strip()
    if len(text) > limit:
        raise DesignStoreError(f'{label} is longer than {limit} characters')
    return text


def _actor(actor_id: Any) -> int:
    if isinstance(actor_id, bool) or not isinstance(actor_id, int):
        raise DesignStoreError('actor_id must be an integer user ID')
    return actor_id


class LibraryService:
    """Collections, placement, tags and trash for one design store."""

    def __init__(self, store: DesignStore):
        self.store = store

    # ------------------------------------------------------------------
    # Collections
    # ------------------------------------------------------------------

    @staticmethod
    def _collection(conn, collection_id: str):
        row = conn.execute(
            'SELECT * FROM library_collection WHERE id = ?', (collection_id,)
        ).fetchone()
        if row is None:
            raise DesignStoreNotFound(f'Collection {collection_id!r} was not found')
        return row

    def get_collection(self, collection_id: str) -> dict[str, Any]:
        with self.store._lock:
            conn = self.store._connect()
            try:
                return dict(self._collection(conn, collection_id))
            finally:
                conn.close()

    def design_project(self, design_id: str) -> str:
        """The project a design belongs to (for access checks by id)."""
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = conn.execute(
                    'SELECT project_id FROM design WHERE id = ?', (design_id,)
                ).fetchone()
                if row is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                return row['project_id']
            finally:
                conn.close()

    @staticmethod
    def _sibling_exists(conn, project_id, parent_id, name, exclude=None) -> bool:
        sql = (
            'SELECT 1 FROM library_collection WHERE project_id = ? '
            'AND name = ? AND trashed_at IS NULL '
        )
        params: list[Any] = [project_id, name]
        if parent_id is None:
            sql += 'AND parent_id IS NULL'
        else:
            sql += 'AND parent_id = ?'
            params.append(parent_id)
        if exclude:
            sql += ' AND id <> ?'
            params.append(exclude)
        return conn.execute(sql, params).fetchone() is not None

    def create_collection(
        self,
        *,
        project_id: str,
        name: str,
        actor_id: int,
        parent_id: str | None = None,
        description: str = '',
        kind: str = 'shared',
        owner_user_id: int | None = None,
    ) -> dict[str, Any]:
        project = _clean(project_id, 'project_id', 100)
        title = _clean(name, 'Collection name', MAX_NAME)
        actor = _actor(actor_id)
        if kind not in ('shared', 'personal'):
            raise DesignStoreError('Collection kind must be shared or personal')
        if kind == 'personal' and owner_user_id is None:
            raise DesignStoreError('A personal collection needs an owner')
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                if parent_id is not None:
                    parent = self._collection(conn, parent_id)
                    if parent['project_id'] != project:
                        raise DesignStoreError('Parent is in another project')
                    if parent['trashed_at']:
                        raise DesignStoreConflict('Parent collection is in the trash')
                if self._sibling_exists(conn, project, parent_id, title):
                    raise DesignStoreConflict(
                        f'A collection named {title!r} already exists here'
                    )
                new_id = uuid7()
                conn.execute(
                    'INSERT INTO library_collection (id, project_id, parent_id, '
                    'name, description, kind, owner_user_id, created_by, '
                    'created_at, updated_by, updated_at) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (new_id, project, parent_id, title, description or '',
                     kind, owner_user_id, actor, now, actor, now),
                )
                conn.commit()
                return dict(self._collection(conn, new_id))
            finally:
                conn.close()

    def update_collection(
        self,
        collection_id: str,
        *,
        actor_id: int,
        name: str | None = None,
        description: str | None = None,
        parent_id: str | None = ...,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Rename, re-describe or move a collection (``parent_id=None`` = root)."""
        actor = _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = self._collection(conn, collection_id)
                if row['trashed_at']:
                    raise DesignStoreConflict('Restore the collection first')
                new_name = (
                    _clean(name, 'Collection name', MAX_NAME)
                    if name is not None else row['name']
                )
                new_parent = row['parent_id'] if parent_id is ... else parent_id
                if new_parent is not None:
                    parent = self._collection(conn, new_parent)
                    if parent['project_id'] != row['project_id']:
                        raise DesignStoreError('Parent is in another project')
                    if parent['trashed_at']:
                        raise DesignStoreConflict('Parent collection is in the trash')
                    cursor = new_parent
                    while cursor is not None:  # a collection cannot move into itself
                        if cursor == collection_id:
                            raise DesignStoreConflict(
                                'A collection cannot be moved into itself'
                            )
                        cursor = conn.execute(
                            'SELECT parent_id FROM library_collection WHERE id = ?',
                            (cursor,),
                        ).fetchone()['parent_id']
                if self._sibling_exists(
                    conn, row['project_id'], new_parent, new_name, exclude=collection_id
                ):
                    raise DesignStoreConflict(
                        f'A collection named {new_name!r} already exists there'
                    )
                conn.execute(
                    'UPDATE library_collection SET name = ?, description = ?, '
                    'parent_id = ?, updated_by = ?, updated_at = ? WHERE id = ?',
                    (new_name,
                     row['description'] if description is None else description,
                     new_parent, actor, _utc_now(), collection_id),
                )
                conn.commit()
                return dict(self._collection(conn, collection_id))
            finally:
                conn.close()

    def list_collections(
        self, project_id: str, *, include_trashed: bool = False
    ) -> list[dict[str, Any]]:
        """All collections of a project, each with its live item count."""
        sql = (
            'SELECT c.*, (SELECT COUNT(*) FROM library_item i '
            'WHERE i.collection_id = c.id AND i.trashed_at IS NULL) AS item_count '
            'FROM library_collection c WHERE c.project_id = ?'
        )
        if not include_trashed:
            sql += ' AND c.trashed_at IS NULL'
        sql += ' ORDER BY c.sort_order, c.name'
        with self.store._lock:
            conn = self.store._connect()
            try:
                return [dict(r) for r in conn.execute(sql, (project_id,)).fetchall()]
            finally:
                conn.close()

    def collection_tree(self, project_id: str) -> list[dict[str, Any]]:
        """The live collections as a nested ``children`` tree."""
        rows = self.list_collections(project_id)
        by_id = {r['id']: {**r, 'children': []} for r in rows}
        roots: list[dict[str, Any]] = []
        for node in by_id.values():
            parent = by_id.get(node['parent_id'])
            (parent['children'] if parent else roots).append(node)
        return roots

    @staticmethod
    def _subtree_ids(conn, collection_id: str) -> list[str]:
        found = [collection_id]
        frontier = [collection_id]
        while frontier:
            marks = ','.join('?' for _ in frontier)
            children = [
                r['id'] for r in conn.execute(
                    f'SELECT id FROM library_collection WHERE parent_id IN ({marks})',
                    frontier,
                ).fetchall()
            ]
            found.extend(children)
            frontier = children
        return found

    def trash_collection(self, collection_id: str, *, actor_id: int) -> dict[str, Any]:
        """Move a collection, its sub-collections and their items to the trash."""
        actor = _actor(actor_id)
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = self._collection(conn, collection_id)
                if row['trashed_at']:
                    raise DesignStoreConflict('The collection is already in the trash')
                ids = [
                    i for i in self._subtree_ids(conn, collection_id)
                    if conn.execute(
                        'SELECT trashed_at FROM library_collection WHERE id = ?', (i,)
                    ).fetchone()['trashed_at'] is None
                ]
                held = [r['design_id'] for cid in ids for r in conn.execute(
                    'SELECT design_id FROM library_item WHERE collection_id = ? '
                    'AND trashed_at IS NULL', (cid,)).fetchall()]
                check_quota(conn, row['project_id'], actor, design_bytes(conn, held))
                items = 0
                for cid in ids:
                    conn.execute(
                        'UPDATE library_collection SET trashed_at = ?, '
                        'trashed_by = ?, trashed_with = ? WHERE id = ?',
                        (now, actor, collection_id, cid),
                    )
                    items += conn.execute(
                        'UPDATE library_item SET trashed_at = ?, trashed_by = ?, '
                        'trashed_from = collection_id, trashed_with = ? '
                        'WHERE collection_id = ? AND trashed_at IS NULL',
                        (now, actor, collection_id, cid),
                    ).rowcount
                conn.commit()
                return {'collection_id': collection_id,
                        'collections': len(ids), 'items': items}
            finally:
                conn.close()

    def restore_collection(self, collection_id: str, *, actor_id: int) -> dict[str, Any]:
        """Bring back a trashed collection, its sub-collections and their items.

        Only what went to the trash together with it is restored.  If its
        parent is still in the trash it returns to the root.
        """
        _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = self._collection(conn, collection_id)
                if not row['trashed_at']:
                    raise DesignStoreConflict('The collection is not in the trash')
                parent = row['parent_id']
                if parent is not None and self._collection(conn, parent)['trashed_at']:
                    parent = None
                if self._sibling_exists(
                    conn, row['project_id'], parent, row['name'], exclude=collection_id
                ):
                    raise DesignStoreConflict(
                        'A collection with this name already exists in the place '
                        'it would return to; rename one first'
                    )
                group = row['trashed_with']
                ids = [
                    cid for cid in self._subtree_ids(conn, collection_id)
                    if self._collection(conn, cid)['trashed_with'] == group
                ]
                items = 0
                for cid in ids:
                    conn.execute(
                        'UPDATE library_collection SET trashed_at = NULL, '
                        'trashed_by = NULL, trashed_with = NULL WHERE id = ?', (cid,),
                    )
                    items += conn.execute(
                        'UPDATE library_item SET trashed_at = NULL, trashed_by = NULL, '
                        'trashed_from = NULL, trashed_with = NULL '
                        'WHERE collection_id = ? AND trashed_with = ?', (cid, group),
                    ).rowcount
                conn.execute(
                    'UPDATE library_collection SET parent_id = ? WHERE id = ?',
                    (parent, collection_id),
                )
                conn.commit()
                return {'collection_id': collection_id,
                        'collections': len(ids), 'items': items}
            finally:
                conn.close()

    def delete_collection_permanently(
        self, collection_id: str, *, confirm_name: str, actor_id: int
    ) -> dict[str, Any]:
        """Remove a trashed collection tree and the designs filed in it for good.

        The caller must type the collection's exact name; the collection must
        already be in the trash.  This cannot be undone.
        """
        _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = self._collection(conn, collection_id)
                if not row['trashed_at']:
                    raise DesignStoreConflict('Move the collection to the trash first')
                if confirm_name != row['name']:
                    raise DesignStoreError(
                        'Type the collection name exactly to delete it permanently'
                    )
                ids = self._subtree_ids(conn, collection_id)
                design_ids: list[str] = []
                for cid in ids:
                    design_ids += [
                        r['design_id'] for r in conn.execute(
                            'SELECT design_id FROM library_item WHERE collection_id = ?',
                            (cid,),
                        ).fetchall()
                    ]
            finally:
                conn.close()
        for design_id in design_ids:
            self.store.delete_design(design_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                for cid in reversed(ids):  # children before parents
                    conn.execute('DELETE FROM library_collection WHERE id = ?', (cid,))
                conn.commit()
            finally:
                conn.close()
        return {'collections': len(ids), 'designs': len(design_ids)}

    # ------------------------------------------------------------------
    # Items
    # ------------------------------------------------------------------

    def place_item(
        self,
        design_id: str,
        *,
        collection_id: str | None,
        actor_id: int,
        pinned: bool | None = None,
    ) -> dict[str, Any]:
        """File a design in a collection (``None`` = the root); idempotent."""
        _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                design = conn.execute(
                    'SELECT id, project_id FROM design WHERE id = ?', (design_id,)
                ).fetchone()
                if design is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                if collection_id is not None:
                    coll = self._collection(conn, collection_id)
                    if coll['project_id'] != design['project_id']:
                        raise DesignStoreError('Collection is in another project')
                    if coll['trashed_at']:
                        raise DesignStoreConflict('The collection is in the trash')
                current = conn.execute(
                    'SELECT * FROM library_item WHERE design_id = ?', (design_id,)
                ).fetchone()
                if current is not None and current['trashed_at']:
                    raise DesignStoreConflict('Restore the item from the trash first')
                conn.upsert(
                    'library_item',
                    {'design_id': design_id},
                    {
                        'collection_id': collection_id,
                        **({} if pinned is None else {'pinned': 1 if pinned else 0}),
                    },
                    insert_only={'project_id': design['project_id']},
                )
                conn.commit()
                return dict(conn.execute(
                    'SELECT * FROM library_item WHERE design_id = ?', (design_id,)
                ).fetchone())
            finally:
                conn.close()

    def list_items(
        self,
        project_id: str,
        *,
        collection_id: str | None = ...,  # type: ignore[assignment]
        kinds: Iterable[str] | None = None,
        tag: str | None = None,
        include_unplaced: bool = True,
        trashed: bool = False,
        user_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Items of a project: one collection, the root, a tag, or the trash.

        Designs never placed are shown at the root when ``include_unplaced``.
        """
        sql = (
            'SELECT d.id, d.kind, d.key, d.title, d.head_version, d.active_version, '
            'd.updated_at, i.collection_id, COALESCE(i.pinned, 0) AS pinned, '
            'i.trashed_at, i.trashed_by, i.trashed_from '
            'FROM design d LEFT JOIN library_item i ON i.design_id = d.id '
            'WHERE d.project_id = ?'
        )
        params: list[Any] = [project_id]
        if trashed:
            sql += ' AND i.trashed_at IS NOT NULL'
        else:
            sql += ' AND i.trashed_at IS NULL'
        if collection_id is not ...:
            if collection_id is None:
                sql += (' AND (i.collection_id IS NULL)' if include_unplaced
                        else ' AND i.design_id IS NOT NULL AND i.collection_id IS NULL')
            else:
                sql += ' AND i.collection_id = ?'
                params.append(collection_id)
        kinds = list(kinds or [])
        if kinds:
            sql += ' AND d.kind IN (' + ','.join('?' for _ in kinds) + ')'
            params += kinds
        if tag:
            sql += (' AND EXISTS (SELECT 1 FROM library_item_tag it '
                    'JOIN library_tag t ON t.id = it.tag_id '
                    'WHERE it.design_id = d.id AND t.name = ?)')
            params.append(tag)
        sql += ' ORDER BY COALESCE(i.pinned, 0) DESC, d.title'
        with self.store._lock:
            conn = self.store._connect()
            try:
                rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
                tags: dict[str, list[str]] = {}
                for r in conn.execute(
                    'SELECT it.design_id, t.name FROM library_item_tag it '
                    'JOIN library_tag t ON t.id = it.tag_id '
                    'JOIN design d ON d.id = it.design_id '
                    'WHERE d.project_id = ? ORDER BY t.name', (project_id,)
                ).fetchall():
                    tags.setdefault(r['design_id'], []).append(r['name'])
                marked: set[str] = set()
                if user_id is not None:
                    marked = {r['design_id'] for r in conn.execute(
                        'SELECT b.design_id FROM library_bookmark b '
                        'JOIN design d ON d.id = b.design_id '
                        'WHERE d.project_id = ? AND b.user_id = ?',
                        (project_id, user_id)).fetchall()}
                for row in rows:
                    if trashed:
                        row['bytes'] = design_bytes(conn, [row['id']])
                    row['tags'] = tags.get(row['id'], [])
                    row['bookmarked'] = row['id'] in marked
                return rows
            finally:
                conn.close()

    def set_bookmark(self, design_id: str, *, user_id: int, on: bool = True) -> dict[str, Any]:
        """Bookmark (or un-bookmark) a design for one user; personal, not shared."""
        uid = _actor(user_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                if conn.execute('SELECT id FROM design WHERE id = ?', (design_id,)).fetchone() is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                if on:
                    conn.insert_if_absent(
                        'library_bookmark', {'design_id': design_id, 'user_id': uid},
                        {'created_at': _utc_now()})
                else:
                    conn.execute('DELETE FROM library_bookmark WHERE design_id = ? AND user_id = ?',
                                 (design_id, uid))
                conn.commit()
                return {'design_id': design_id, 'bookmarked': bool(on)}
            finally:
                conn.close()

    def duplicate_item(self, design_id: str, *, actor_id: int) -> dict[str, Any]:
        """Copy a design's head version into a new draft beside it in the library."""
        actor = _actor(actor_id)
        source = self.store.get_design(design_id)
        version = source.get('version') or source.get('head') or {}
        text = version.get('ddn_text') or source.get('ddn_text')
        if text is None:
            raise DesignStoreError('The design has no text to copy')
        base_key, title = source['key'], source['title']
        # Element identities are global, so the copy needs its own.
        for element in inspect_ddn_text(text)['elements']:
            text = text.replace(element['id'], uuid7())
        placed = next((r for r in self.list_items(source['project_id'])
                       if r['id'] == design_id), None)
        for n in range(1, 100):
            suffix = '-copy' if n == 1 else f'-copy-{n}'
            try:
                created = self.store.create_design(
                    project_id=source['project_id'], key=f'{base_key}{suffix}',
                    kind=source['kind'],
                    title=f'{title} (copy)' if n == 1 else f'{title} (copy {n})',
                    ddn_text=text, actor_id=actor, status='draft',
                    note=f'Duplicate of {title}')
            except DesignStoreConflict:
                continue
            new_id = created['id'] if 'id' in created else created['design_id']
            if placed and placed['collection_id']:
                self.place_item(new_id, collection_id=placed['collection_id'], actor_id=actor)
            return created
        raise DesignStoreConflict('Too many copies of this design already exist')

    def trash_item(self, design_id: str, *, actor_id: int) -> dict[str, Any]:
        actor = _actor(actor_id)
        now = _utc_now()
        with self.store._lock:
            conn = self.store._connect()
            try:
                design = conn.execute(
                    'SELECT id, project_id FROM design WHERE id = ?', (design_id,)
                ).fetchone()
                if design is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                item = conn.execute(
                    'SELECT * FROM library_item WHERE design_id = ?', (design_id,)
                ).fetchone()
                if item is not None and item['trashed_at']:
                    raise DesignStoreConflict('The item is already in the trash')
                check_quota(conn, design['project_id'], actor,
                            design_bytes(conn, [design_id]))
                conn.upsert(
                    'library_item',
                    {'design_id': design_id},
                    {
                        'trashed_at': now,
                        'trashed_by': actor,
                        'trashed_from': item['collection_id'] if item else None,
                        'trashed_with': None,
                    },
                    insert_only={'project_id': design['project_id']},
                )
                conn.commit()
                return {'design_id': design_id, 'trashed_at': now}
            finally:
                conn.close()

    def restore_item(self, design_id: str, *, actor_id: int) -> dict[str, Any]:
        """Return an item to the collection it came from, or the root if that is gone."""
        _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                item = conn.execute(
                    'SELECT * FROM library_item WHERE design_id = ?', (design_id,)
                ).fetchone()
                if item is None or not item['trashed_at']:
                    raise DesignStoreConflict('The item is not in the trash')
                target = item['trashed_from']
                if target is not None:
                    coll = conn.execute(
                        'SELECT trashed_at FROM library_collection WHERE id = ?',
                        (target,),
                    ).fetchone()
                    if coll is None or coll['trashed_at']:
                        target = None
                conn.execute(
                    'UPDATE library_item SET collection_id = ?, trashed_at = NULL, '
                    'trashed_by = NULL, trashed_from = NULL, trashed_with = NULL '
                    'WHERE design_id = ?', (target, design_id),
                )
                conn.commit()
                return {'design_id': design_id, 'collection_id': target}
            finally:
                conn.close()

    def delete_item_permanently(
        self, design_id: str, *, confirm_title: str, actor_id: int
    ) -> dict[str, Any]:
        """Delete a trashed design and all its versions for good (typed title)."""
        _actor(actor_id)
        with self.store._lock:
            conn = self.store._connect()
            try:
                row = conn.execute(
                    'SELECT d.title, i.trashed_at FROM design d '
                    'LEFT JOIN library_item i ON i.design_id = d.id WHERE d.id = ?',
                    (design_id,),
                ).fetchone()
                if row is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                if not row['trashed_at']:
                    raise DesignStoreConflict('Move the item to the trash first')
                if confirm_title != row['title']:
                    raise DesignStoreError(
                        'Type the item title exactly to delete it permanently'
                    )
            finally:
                conn.close()
        return self.store.delete_design(design_id)

    # ------------------------------------------------------------------
    # Tags
    # ------------------------------------------------------------------

    def tag_item(
        self, design_id: str, tag_name: str, *, project_id: str, actor_id: int
    ) -> dict[str, Any]:
        """Add a tag to a design, creating the tag when it is new."""
        actor = _actor(actor_id)
        name = _clean(tag_name, 'Tag', MAX_TAG)
        with self.store._lock:
            conn = self.store._connect()
            try:
                design = conn.execute(
                    'SELECT project_id FROM design WHERE id = ?', (design_id,)
                ).fetchone()
                if design is None:
                    raise DesignStoreNotFound(f'Design {design_id!r} was not found')
                if design['project_id'] != project_id:
                    raise DesignStoreError('Design is in another project')
                tag = conn.execute(
                    'SELECT id FROM library_tag WHERE project_id = ? AND name = ?',
                    (project_id, name),
                ).fetchone()
                tag_id = tag['id'] if tag else uuid7()
                if tag is None:
                    conn.execute(
                        'INSERT INTO library_tag (id, project_id, name, created_by, '
                        'created_at) VALUES (?, ?, ?, ?, ?)',
                        (tag_id, project_id, name, actor, _utc_now()),
                    )
                conn.insert_if_absent(
                    'library_item_tag', {'design_id': design_id, 'tag_id': tag_id}, {}
                )
                conn.commit()
                return {'design_id': design_id, 'tag_id': tag_id, 'name': name}
            finally:
                conn.close()

    def untag_item(self, design_id: str, tag_name: str, *, project_id: str) -> bool:
        with self.store._lock:
            conn = self.store._connect()
            try:
                cursor = conn.execute(
                    'DELETE FROM library_item_tag WHERE design_id = ? AND tag_id IN '
                    '(SELECT id FROM library_tag WHERE project_id = ? AND name = ?)',
                    (design_id, project_id, tag_name),
                )
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()

    def list_tags(self, project_id: str) -> list[dict[str, Any]]:
        """Tags of a project with the number of live items carrying each."""
        with self.store._lock:
            conn = self.store._connect()
            try:
                return [dict(r) for r in conn.execute(
                    'SELECT t.id, t.name, (SELECT COUNT(*) FROM library_item_tag it '
                    'LEFT JOIN library_item i ON i.design_id = it.design_id '
                    'WHERE it.tag_id = t.id AND i.trashed_at IS NULL) AS item_count '
                    'FROM library_tag t WHERE t.project_id = ? ORDER BY t.name',
                    (project_id,),
                ).fetchall()]
            finally:
                conn.close()

    def rename_tag(self, project_id: str, old: str, new: str) -> dict[str, Any]:
        name = _clean(new, 'Tag', MAX_TAG)
        with self.store._lock:
            conn = self.store._connect()
            try:
                tag = conn.execute(
                    'SELECT id FROM library_tag WHERE project_id = ? AND name = ?',
                    (project_id, old),
                ).fetchone()
                if tag is None:
                    raise DesignStoreNotFound(f'Tag {old!r} was not found')
                if conn.execute(
                    'SELECT 1 FROM library_tag WHERE project_id = ? AND name = ?',
                    (project_id, name),
                ).fetchone():
                    raise DesignStoreConflict(f'A tag named {name!r} already exists')
                conn.execute('UPDATE library_tag SET name = ? WHERE id = ?', (name, tag['id']))
                conn.commit()
                return {'id': tag['id'], 'name': name}
            finally:
                conn.close()

    def delete_tag(self, project_id: str, name: str) -> bool:
        """Delete a tag and its links; no design is touched."""
        with self.store._lock:
            conn = self.store._connect()
            try:
                cursor = conn.execute(
                    'DELETE FROM library_tag WHERE project_id = ? AND name = ?',
                    (project_id, name),
                )
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()
