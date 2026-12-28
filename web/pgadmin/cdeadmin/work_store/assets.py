##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The asset registry (docs/PROJECT_MANAGER.md section 7, PM-AST).

Types with typed fields, the assets of those types, their history, and the status their renewal
and expiry dates give them. What the rules are, from the owner's decisions:

* **A type can change and keep its data** (PM-AST-01). Dropping or retyping a field never deletes
  a stored value; a value with no field is reported as kept, and returns if the field does.
* **Every change is history** (PM-AST-09): who, when, what changed (old and new value) and the full
  state after it, so an asset can be restored to any earlier state. A restore is a new version.
* **Deleting is reversible.** A deleted asset leaves the lists and keeps its history until it is
  restored or, by a separate act, purged.
* **A change by someone else is never overwritten silently.** A write may carry the version the
  caller read; if the asset has moved on, the write is refused with the current version.
* **Status comes from the dates the user marked** (PM-AST-08, PM-D24): ok, due soon (within the
  warning window, 30 days unless set) or expired; an asset with no marked date shows "not tracked",
  never a blank. The worst of the asset's dates decides.
* **A cell is never blank, and a missing value is never zero**: an empty value is ``None``.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any, Iterable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .asset_fields import (
    MAX_NAME, AssetFieldError, clean_line, normalise_value, validate_fields, STARTER_TYPES,
)
from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound

DEFAULT_DUE_SOON_DAYS = 30
MAX_LIMIT = 1000
STATE_RANK = {'expired': 0, 'due_soon': 1, 'ok': 2, 'not_tracked': 3}
STATE_LABEL = {'expired': 'expired', 'due_soon': 'due soon', 'ok': 'ok', 'not_tracked': 'not tracked'}
HISTORY_ACTIONS = ('create', 'update', 'delete', 'restore', 'restore_version', 'import', 'bulk', 'import_undo')


def _stamp(moment: datetime | None = None) -> str:
    return (moment or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def _user(user_id) -> int:
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise WorkStoreError('A change belongs to a signed-in user.')
    return user_id


def asset_status(fields, values, today: date, due_soon_days: int = DEFAULT_DUE_SOON_DAYS) -> dict[str, Any]:
    """The status of one asset from the renewal and expiry dates its type marks."""
    dated = []
    for field in fields:
        if field['type'] == 'date' and field.get('date_role') and values.get(field['key']):
            dated.append((date.fromisoformat(values[field['key']]), field))
    if not dated:
        return {'state': 'not_tracked', 'label': STATE_LABEL['not_tracked'], 'date': None, 'field': None, 'days': None}
    best = None
    for when, field in dated:
        days = (when - today).days
        state = 'expired' if days < 0 else 'due_soon' if days <= due_soon_days else 'ok'
        key = (STATE_RANK[state], when)
        if best is None or key < best[0]:
            best = (key, state, when, field, days)
    _, state, when, field, days = best
    return {'state': state, 'label': STATE_LABEL[state], 'date': when.isoformat(), 'field': field['key'], 'days': days,
            'date_role': field['date_role']}


class AssetRegistry:
    """Types and assets over a :class:`WorkStore`."""

    def __init__(self, store: WorkStore | None = None, clock=None, due_soon_days: int = DEFAULT_DUE_SOON_DAYS):
        self.store = store or WorkStore()
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self.due_soon_days = due_soon_days
        self._booted = False

    # -- plumbing -------------------------------------------------------------------------------------------
    def _today(self) -> date:
        return self._clock().astimezone(timezone.utc).date()

    def _boot(self):
        """Create the starter types the first time the store is used (PM-AST-02). A starter type the user
        deletes does not come back."""
        if self._booted:
            return
        if self.store.meta('starter_types_seeded') is None:
            now = _stamp(self._clock())

            def seed(conn):
                for name, description, fields in STARTER_TYPES:
                    if conn.execute('SELECT 1 FROM asset_type WHERE name_key = ?', (name.casefold(),)).fetchone():
                        continue
                    conn.execute(
                        'INSERT INTO asset_type (id, name, name_key, description, starter, fields_json, created_at, '
                        'updated_at, version) VALUES (?, ?, ?, ?, 1, ?, ?, ?, 1)',
                        (uuid7(), name, name.casefold(), description, _json(validate_fields(fields)), now, now))
                conn.upsert('store_meta', {'meta_key': 'starter_types_seeded'}, {'meta_value': now})
            self.store.run(seed, write=True)
        self._booted = True

    @staticmethod
    def _type(row, counts=None) -> dict[str, Any]:
        item = {
            'id': row['id'], 'name': row['name'], 'description': row['description'], 'starter': bool(row['starter']),
            'fields': json.loads(row['fields_json']), 'version': row['version'],
            'created_at': row['created_at'], 'updated_at': row['updated_at'],
        }
        if counts is not None:
            item['asset_count'] = counts.get(row['id'], 0)
        return item

    def _type_in(self, conn, type_id) -> dict[str, Any]:
        row = conn.execute('SELECT * FROM asset_type WHERE id = ?', (type_id,)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That asset type does not exist.')
        return self._type(row)

    # -- types ----------------------------------------------------------------------------------------------
    def list_types(self) -> list[dict[str, Any]]:
        self._boot()

        def read(conn):
            counts = {r[0]: r[1] for r in conn.execute(
                'SELECT type_id, COUNT(*) FROM asset WHERE deleted_at IS NULL GROUP BY type_id').fetchall()}
            return [self._type(row, counts) for row in conn.execute('SELECT * FROM asset_type ORDER BY name_key').fetchall()]
        return self.store.run(read)

    def get_type(self, type_id: str) -> dict[str, Any]:
        self._boot()
        return self.store.run(lambda conn: self._type_in(conn, type_id))

    def create_type(self, name, fields=None, description='') -> dict[str, Any]:
        self._boot()
        name = clean_line(name, 'The type name', 80, required=True)
        description = clean_line(description, 'The description', 400) or ''
        fields = validate_fields(fields or [])
        now, type_id = _stamp(self._clock()), uuid7()

        def write(conn):
            if conn.execute('SELECT 1 FROM asset_type WHERE name_key = ?', (name.casefold(),)).fetchone():
                raise WorkStoreError('An asset type called "%s" already exists.' % name)
            conn.execute(
                'INSERT INTO asset_type (id, name, name_key, description, starter, fields_json, created_at, updated_at, '
                'version) VALUES (?, ?, ?, ?, 0, ?, ?, ?, 1)',
                (type_id, name, name.casefold(), description, _json(fields), now, now))
            return self._type_in(conn, type_id)
        return self.store.run(write, write=True)

    def update_type(self, type_id, *, name=None, description=None, fields=None, expected_version=None) -> dict[str, Any]:
        """Change a type. Values already stored are kept whatever happens to their fields."""
        self._boot()
        now = _stamp(self._clock())

        def write(conn):
            current = self._type_in(conn, type_id)
            if expected_version is not None and expected_version != current['version']:
                raise WorkStoreConflict('The type changed since you read it (version %d, not %s).'
                                        % (current['version'], expected_version))
            new_name = clean_line(name, 'The type name', 80, required=True) if name is not None else current['name']
            new_description = (clean_line(description, 'The description', 400) or '') if description is not None \
                else current['description']
            new_fields = validate_fields(fields) if fields is not None else current['fields']
            if new_name.casefold() != current['name'].casefold() and conn.execute(
                    'SELECT 1 FROM asset_type WHERE name_key = ?', (new_name.casefold(),)).fetchone():
                raise WorkStoreError('An asset type called "%s" already exists.' % new_name)
            conn.execute(
                'UPDATE asset_type SET name = ?, name_key = ?, description = ?, fields_json = ?, updated_at = ?, '
                'version = version + 1 WHERE id = ?',
                (new_name, new_name.casefold(), new_description, _json(new_fields), now, type_id))
            result = self._type_in(conn, type_id)
            result['kept_values'] = self._orphans(conn, type_id, new_fields)
            return result
        return self.store.run(write, write=True)

    @staticmethod
    def _orphans(conn, type_id, fields) -> dict[str, int]:
        known = {field['key'] for field in fields}
        kept: dict[str, int] = {}
        for row in conn.execute('SELECT values_json FROM asset WHERE type_id = ? AND deleted_at IS NULL', (type_id,)).fetchall():
            for key in json.loads(row['values_json']):
                if key not in known:
                    kept[key] = kept.get(key, 0) + 1
        return kept

    def delete_type(self, type_id) -> None:
        """Delete a type that has no assets at all, deleted ones included."""
        self._boot()

        def write(conn):
            self._type_in(conn, type_id)
            live, gone = conn.execute(
                'SELECT COUNT(CASE WHEN deleted_at IS NULL THEN 1 END), COUNT(CASE WHEN deleted_at IS NOT NULL THEN 1 END) '
                'FROM asset WHERE type_id = ?', (type_id,)).fetchone()
            if live or gone:
                raise WorkStoreError(
                    'This type still has %d asset%s%s; delete them%s first.' % (
                        live + gone, '' if live + gone == 1 else 's',
                        ' (%d of them deleted)' % gone if gone else '', ' and purge the deleted ones' if gone else ''))
            conn.execute('DELETE FROM asset_import_batch WHERE type_id = ?', (type_id,))
            conn.execute('DELETE FROM asset_type WHERE id = ?', (type_id,))
        self.store.run(write, write=True)

    # -- assets ---------------------------------------------------------------------------------------------
    def _asset(self, conn, asset_id, *, fields=None, with_status=True) -> dict[str, Any]:
        row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That asset does not exist.')
        return self._asset_from(conn, row, fields, with_status)

    def _asset_from(self, conn, row, fields=None, with_status=True) -> dict[str, Any]:
        if fields is None:
            fields = json.loads(conn.execute('SELECT fields_json FROM asset_type WHERE id = ?', (row['type_id'],)).fetchone()[0])
        values = json.loads(row['values_json'])
        known = {field['key'] for field in fields}
        asset = {
            'id': row['id'], 'type_id': row['type_id'], 'name': row['name'],
            'values': {key: value for key, value in values.items() if key in known},
            'kept_values': {key: value for key, value in values.items() if key not in known},
            'version': row['version'], 'created_at': row['created_at'], 'created_by': row['created_by'],
            'updated_at': row['updated_at'], 'updated_by': row['updated_by'], 'deleted_at': row['deleted_at'],
        }
        if with_status:
            asset['status'] = asset_status(fields, values, self._today(), self.due_soon_days)
        return asset

    def _check_values(self, conn, fields, values, *, partial, current=None, self_id=None) -> dict[str, Any]:
        """The values to store: ``current`` with ``values`` applied, every one checked against its field."""
        by_key = {field['key']: field for field in fields}
        result = dict(current or {})
        if not isinstance(values, dict):
            raise AssetFieldError('Values are an object of field keys and values.')
        unknown = [key for key in values if key not in by_key]
        if unknown:
            raise AssetFieldError('This type has no field "%s".' % unknown[0])

        def link_exists(asset_id):
            return asset_id != self_id and conn.execute(
                'SELECT 1 FROM asset WHERE id = ? AND deleted_at IS NULL', (asset_id,)).fetchone() is not None
        for key, raw in values.items():
            stored = normalise_value(by_key[key], raw, link_exists=link_exists)
            if stored is None:
                result.pop(key, None)
            else:
                result[key] = stored
        for field in fields:
            if field.get('required') and result.get(field['key']) is None and (not partial or field['key'] in values):
                raise AssetFieldError('%s is required.' % field['label'])
        return result

    def _history(self, conn, asset_id, version, user_id, action, changes, name, values, deleted, batch_id=None):
        conn.execute(
            'INSERT INTO asset_history (id, asset_id, version, changed_at, changed_by, action, changes_json, '
            'snapshot_json, batch_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (uuid7(), asset_id, version, _stamp(self._clock()), user_id, action, _json(changes),
             _json({'name': name, 'values': values, 'deleted': deleted}), batch_id))

    def _create_in(self, conn, user_id, type_id, name, values, *, action='create', batch_id=None) -> str:
        atype = self._type_in(conn, type_id)
        name = clean_line(name, 'The asset name', MAX_NAME, required=True)
        asset_id = uuid7()
        stored = self._check_values(conn, atype['fields'], values or {}, partial=False, self_id=asset_id)
        now = _stamp(self._clock())
        conn.execute(
            'INSERT INTO asset (id, type_id, name, values_json, version, created_at, created_by, updated_at, updated_by) '
            'VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)', (asset_id, type_id, name, _json(stored), now, user_id, now, user_id))
        changes = {'name': [None, name], **{key: [None, value] for key, value in stored.items()}}
        self._history(conn, asset_id, 1, user_id, action, changes, name, stored, False, batch_id)
        return asset_id

    def _update_in(self, conn, user_id, asset_id, *, name=None, values=None, expected_version=None, action='update',
                   batch_id=None) -> tuple[bool, int]:
        row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That asset does not exist.')
        if row['deleted_at']:
            raise WorkStoreError('That asset is deleted; restore it to change it.')
        if expected_version is not None and expected_version != row['version']:
            raise WorkStoreConflict('"%s" changed since you read it (version %d, not %s).'
                                    % (row['name'], row['version'], expected_version))
        fields = self._type_in(conn, row['type_id'])['fields']
        old_values = json.loads(row['values_json'])
        new_name = clean_line(name, 'The asset name', MAX_NAME, required=True) if name is not None else row['name']
        new_values = self._check_values(conn, fields, values, partial=True, current=old_values, self_id=asset_id) \
            if values is not None else dict(old_values)
        changes = {}
        if new_name != row['name']:
            changes['name'] = [row['name'], new_name]
        for key in sorted(set(old_values) | set(new_values)):
            if old_values.get(key) != new_values.get(key):
                changes[key] = [old_values.get(key), new_values.get(key)]
        if not changes:
            return False, row['version']
        version = row['version'] + 1
        conn.execute('UPDATE asset SET name = ?, values_json = ?, version = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                     (new_name, _json(new_values), version, _stamp(self._clock()), user_id, asset_id))
        self._history(conn, asset_id, version, user_id, action, changes, new_name, new_values, False, batch_id)
        return True, version

    def create_asset(self, user_id, type_id, name, values=None) -> dict[str, Any]:
        self._boot()
        _user(user_id)

        def write(conn):
            asset_id = self._create_in(conn, user_id, type_id, name, values)
            return self._asset(conn, asset_id)
        return self.store.run(write, write=True)

    def get_asset(self, asset_id) -> dict[str, Any]:
        self._boot()
        return self.store.run(lambda conn: self._asset(conn, asset_id))

    def update_asset(self, user_id, asset_id, *, name=None, values=None, expected_version=None) -> dict[str, Any]:
        """Change an asset. ``values`` is partial: a key set to ``None`` clears it. No change, no new version."""
        self._boot()
        _user(user_id)

        def write(conn):
            changed, _ = self._update_in(conn, user_id, asset_id, name=name, values=values,
                                         expected_version=expected_version)
            asset = self._asset(conn, asset_id)
            asset['changed'] = changed
            return asset
        return self.store.run(write, write=True)

    def delete_asset(self, user_id, asset_id, expected_version=None) -> dict[str, Any]:
        self._boot()
        _user(user_id)

        def write(conn):
            row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
            if row is None:
                raise WorkStoreNotFound('That asset does not exist.')
            if row['deleted_at']:
                raise WorkStoreError('That asset is already deleted.')
            if expected_version is not None and expected_version != row['version']:
                raise WorkStoreConflict('"%s" changed since you read it (version %d, not %s).'
                                        % (row['name'], row['version'], expected_version))
            now, version = _stamp(self._clock()), row['version'] + 1
            conn.execute('UPDATE asset SET deleted_at = ?, version = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (now, version, now, user_id, asset_id))
            self._history(conn, asset_id, version, user_id, 'delete', {'deleted': [False, True]}, row['name'],
                          json.loads(row['values_json']), True)
            return self._asset(conn, asset_id)
        return self.store.run(write, write=True)

    def restore_asset(self, user_id, asset_id) -> dict[str, Any]:
        """Bring a deleted asset back as it was."""
        self._boot()
        _user(user_id)

        def write(conn):
            row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
            if row is None:
                raise WorkStoreNotFound('That asset does not exist.')
            if not row['deleted_at']:
                raise WorkStoreError('That asset is not deleted.')
            version = row['version'] + 1
            conn.execute('UPDATE asset SET deleted_at = NULL, version = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (version, _stamp(self._clock()), user_id, asset_id))
            self._history(conn, asset_id, version, user_id, 'restore', {'deleted': [True, False]}, row['name'],
                          json.loads(row['values_json']), False)
            return self._asset(conn, asset_id)
        return self.store.run(write, write=True)

    def purge_asset(self, asset_id) -> None:
        """Remove a deleted asset and its history for good. A live asset is refused."""
        self._boot()

        def write(conn):
            row = conn.execute('SELECT deleted_at FROM asset WHERE id = ?', (asset_id,)).fetchone()
            if row is None:
                raise WorkStoreNotFound('That asset does not exist.')
            if not row['deleted_at']:
                raise WorkStoreError('Only a deleted asset can be purged; delete it first.')
            linked = [r[0] for r in conn.execute('SELECT id, values_json FROM asset WHERE deleted_at IS NULL').fetchall()
                      if asset_id in r[1]]
            if linked:
                raise WorkStoreError('Another asset still points to this one; clear that link first.')
            conn.execute('DELETE FROM asset_history WHERE asset_id = ?', (asset_id,))
            conn.execute('DELETE FROM asset WHERE id = ?', (asset_id,))
        self.store.run(write, write=True)

    # -- reading --------------------------------------------------------------------------------------------
    def list_assets(self, type_id, *, query=None, status=None, filters=None, sort='name', descending=False,
                    limit=100, offset=0, include_deleted=False) -> dict[str, Any]:
        """A page of assets of one type, with the total that matched.

        ``query`` matches the name or any text value (case-insensitive); ``status`` is one of ok, due_soon,
        expired or not_tracked; ``filters`` maps a field key to the value it must equal (case-insensitive for
        text); ``sort`` is ``name``, ``status``, ``updated_at``, ``created_at`` or a field key (assets with no
        value go last)."""
        self._boot()
        if not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT or not isinstance(offset, int) or offset < 0:
            raise WorkStoreError('A page is from 1 to %d assets.' % MAX_LIMIT)
        if status is not None and status not in STATE_RANK:
            raise WorkStoreError('Status is one of: %s.' % ', '.join(STATE_RANK))

        def read(conn):
            fields = self._type_in(conn, type_id)['fields']
            keys = {field['key'] for field in fields}
            if sort not in ('name', 'status', 'updated_at', 'created_at') and sort not in keys:
                raise WorkStoreError('Cannot sort by "%s".' % sort)
            for key in (filters or {}):
                if key not in keys and key != 'name':
                    raise WorkStoreError('Cannot filter by "%s".' % key)
            sql = 'SELECT * FROM asset WHERE type_id = ?' + ('' if include_deleted else ' AND deleted_at IS NULL')
            assets = [self._asset_from(conn, row, fields) for row in conn.execute(sql, (type_id,)).fetchall()]
            needle = query.strip().casefold() if isinstance(query, str) and query.strip() else None

            def matches(asset):
                if status and asset['status']['state'] != status:
                    return False
                if needle and needle not in asset['name'].casefold() and not any(
                        needle in str(value).casefold() for value in asset['values'].values()):
                    return False
                for key, wanted in (filters or {}).items():
                    have = asset['name'] if key == 'name' else asset['values'].get(key)
                    if have is None or str(have).casefold() != str(wanted).casefold():
                        return False
                return True
            found = [asset for asset in assets if matches(asset)]

            present = [a for a in found if sort in ('name', 'status', 'updated_at', 'created_at') or a['values'].get(sort) is not None]
            absent = [a for a in found if a not in present]
            ordered = sorted(present, key=lambda a: self._sort_key(sort, a), reverse=descending) + sorted(
                absent, key=lambda a: a['name'].casefold())
            return {'type_id': type_id, 'total': len(ordered), 'limit': limit, 'offset': offset,
                    'assets': ordered[offset:offset + limit]}
        return self.store.run(read)

    @staticmethod
    def _sort_key(sort, asset):
        if sort == 'name':
            return (asset['name'].casefold(),)
        if sort == 'status':
            status = asset['status']
            return (STATE_RANK[status['state']], status['date'] or '9999', asset['name'].casefold())
        if sort in ('updated_at', 'created_at'):
            return (asset[sort], asset['name'].casefold())
        value = asset['values'].get(sort)
        return ((0, value) if isinstance(value, (int, float)) else (1, str(value).casefold()), asset['name'].casefold())

    def relationships(self, asset_id) -> dict[str, Any]:
        """What the asset points to and what points to it, through the fields of the kind ``link_asset``: ``{'links': [...],
        'linked_from': [...]}``, each ``{field, label, asset: {id, name, type_id, type}}``. Deleted assets are left out."""
        self._boot()

        def read(conn):
            row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
            if row is None:
                raise WorkStoreNotFound('That asset does not exist.')
            types = {r['id']: r for r in conn.execute('SELECT * FROM asset_type').fetchall()}

            def brief(other):
                return {'id': other['id'], 'name': other['name'], 'type_id': other['type_id'], 'type': types[other['type_id']]['name']}

            def link_fields(type_row):
                return [f for f in json.loads(type_row['fields_json']) if f['type'] == 'link_asset']
            links, linked_from = [], []
            values = json.loads(row['values_json'])
            for field in link_fields(types[row['type_id']]):
                target = values.get(field['key'])
                other = conn.execute('SELECT * FROM asset WHERE id = ? AND deleted_at IS NULL', (target,)).fetchone() if target else None
                if other is not None:
                    links.append({'field': field['key'], 'label': field['label'], 'asset': brief(other)})
            for other in conn.execute('SELECT * FROM asset WHERE deleted_at IS NULL AND id <> ?', (asset_id,)).fetchall():
                if asset_id not in other['values_json']:
                    continue
                other_values = json.loads(other['values_json'])
                for field in link_fields(types[other['type_id']]):
                    if other_values.get(field['key']) == asset_id:
                        linked_from.append({'field': field['key'], 'label': field['label'], 'asset': brief(other)})
            return {'asset_id': asset_id, 'links': links, 'linked_from': sorted(linked_from, key=lambda x: x['asset']['name'].casefold())}
        return self.store.run(read)

    def history(self, asset_id, *, limit=200) -> list[dict[str, Any]]:
        """The asset's history, newest first: who, when, what changed and the state after."""
        self._boot()

        def read(conn):
            if conn.execute('SELECT 1 FROM asset WHERE id = ?', (asset_id,)).fetchone() is None:
                raise WorkStoreNotFound('That asset does not exist.')
            rows = conn.execute('SELECT * FROM asset_history WHERE asset_id = ? ORDER BY version DESC', (asset_id,)).fetchall()
            return [{
                'version': r['version'], 'changed_at': r['changed_at'], 'changed_by': r['changed_by'],
                'action': r['action'], 'changes': json.loads(r['changes_json']),
                'snapshot': json.loads(r['snapshot_json']), 'batch_id': r['batch_id'],
            } for r in rows[:max(1, min(int(limit), 1000))]]
        return self.store.run(read)

    def restore_version(self, user_id, asset_id, version, *, expected_version=None) -> dict[str, Any]:
        """Set a live asset back to the state it had at ``version``. The restore is itself a new version."""
        self._boot()
        _user(user_id)

        def write(conn):
            row = conn.execute('SELECT * FROM asset WHERE id = ?', (asset_id,)).fetchone()
            if row is None:
                raise WorkStoreNotFound('That asset does not exist.')
            if row['deleted_at']:
                raise WorkStoreError('That asset is deleted; restore it first.')
            if expected_version is not None and expected_version != row['version']:
                raise WorkStoreConflict('"%s" changed since you read it (version %d, not %s).'
                                        % (row['name'], row['version'], expected_version))
            then = conn.execute('SELECT snapshot_json FROM asset_history WHERE asset_id = ? AND version = ?',
                                (asset_id, version)).fetchone()
            if then is None:
                raise WorkStoreNotFound('That asset has no version %s.' % version)
            snapshot = json.loads(then[0])
            old_values = json.loads(row['values_json'])
            changes = {}
            if snapshot['name'] != row['name']:
                changes['name'] = [row['name'], snapshot['name']]
            for key in sorted(set(old_values) | set(snapshot['values'])):
                if old_values.get(key) != snapshot['values'].get(key):
                    changes[key] = [old_values.get(key), snapshot['values'].get(key)]
            if changes:
                new_version = row['version'] + 1
                conn.execute('UPDATE asset SET name = ?, values_json = ?, version = ?, updated_at = ?, updated_by = ? '
                             'WHERE id = ?', (snapshot['name'], _json(snapshot['values']), new_version,
                                              _stamp(self._clock()), user_id, asset_id))
                self._history(conn, asset_id, new_version, user_id, 'restore_version',
                              {**changes, 'restored_from': [None, version]}, snapshot['name'], snapshot['values'], False)
            asset = self._asset(conn, asset_id)
            asset['changed'] = bool(changes)
            return asset
        return self.store.run(write, write=True)

    # -- bulk change with a preview (PM-AST-11) ---------------------------------------------------------------
    def bulk_preview(self, type_id, asset_ids: Iterable[str], values: dict[str, Any]) -> dict[str, Any]:
        """What setting these field values on these assets would change, with nothing written."""
        self._boot()
        return self.store.run(lambda conn: self._bulk(conn, None, type_id, list(asset_ids), values, apply=False))

    def bulk_apply(self, user_id, type_id, asset_ids: Iterable[str], values: dict[str, Any], *, expected_versions=None):
        """Apply a bulk change in one transaction: all of it or none. ``expected_versions`` maps asset id to the
        version the caller read; one that moved refuses the whole change."""
        self._boot()
        _user(user_id)
        return self.store.run(lambda conn: self._bulk(conn, user_id, type_id, list(asset_ids), values, apply=True,
                                                      expected_versions=expected_versions or {}), write=True)

    def _bulk(self, conn, user_id, type_id, asset_ids, values, *, apply, expected_versions=None):
        if not asset_ids or len(asset_ids) > 5000 or len(set(asset_ids)) != len(asset_ids):
            raise WorkStoreError('Choose from 1 to 5000 different assets.')
        if not isinstance(values, dict) or not values:
            raise WorkStoreError('Say which field values to set.')
        fields = self._type_in(conn, type_id)['fields']
        batch_id = uuid7()
        report = []
        for asset_id in asset_ids:
            row = conn.execute('SELECT * FROM asset WHERE id = ? AND type_id = ?', (asset_id, type_id)).fetchone()
            if row is None or row['deleted_at']:
                raise WorkStoreNotFound('An asset in the selection does not exist in this type.')
            old = json.loads(row['values_json'])
            new = self._check_values(conn, fields, values, partial=True, current=old, self_id=asset_id)
            diff = {k: [old.get(k), new.get(k)] for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)}
            report.append({'id': asset_id, 'name': row['name'], 'version': row['version'], 'changes': diff})
            if apply and diff:
                self._update_in(conn, user_id, asset_id, values=values, action='bulk', batch_id=batch_id,
                                expected_version=expected_versions.get(asset_id))
        return {'type_id': type_id, 'applied': apply, 'batch_id': batch_id if apply else None, 'assets': report,
                'changed': sum(1 for item in report if item['changes']),
                'unchanged': sum(1 for item in report if not item['changes'])}

    # -- dates that matter (PM-AST-08) ----------------------------------------------------------------------------
    def due_assets(self, *, within_days: int | None = None) -> list[dict[str, Any]]:
        """Assets that are expired or due soon, soonest first, for the dashboard and the attention feed."""
        self._boot()
        window = self.due_soon_days if within_days is None else within_days

        def read(conn):
            types = {r['id']: json.loads(r['fields_json']) for r in conn.execute('SELECT * FROM asset_type').fetchall()}
            names = {r['id']: r['name'] for r in conn.execute('SELECT * FROM asset_type').fetchall()}
            due = []
            for row in conn.execute('SELECT * FROM asset WHERE deleted_at IS NULL').fetchall():
                status = asset_status(types[row['type_id']], json.loads(row['values_json']), self._today(), window)
                if status['state'] in ('expired', 'due_soon'):
                    due.append({'id': row['id'], 'name': row['name'], 'type_id': row['type_id'],
                                'type': names[row['type_id']], 'status': status})
            due.sort(key=lambda item: (item['status']['date'], item['name'].casefold()))
            return due
        return self.store.run(read)

    def post_reminders(self, feed, user_id) -> dict[str, int]:
        """Put the expired and due-soon assets into the user's attention feed, and clear the items of assets that
        are no longer due. One open item per asset, so running it again changes nothing."""
        due = self.due_assets()
        keys = set()
        for item in due:
            status = item['status']
            key = 'asset:%s' % item['id']
            keys.add(key)
            days = status['days']
            what = status['date_role']
            if status['state'] == 'expired':
                message = '%s (%s) %s %d day%s ago' % (item['name'], item['type'], 'expired' if what == 'expiry' else 'was due',
                                                      -days, '' if -days == 1 else 's')
            else:
                message = '%s (%s) %s %s' % (item['name'], item['type'], 'expires' if what == 'expiry' else 'renews',
                                             'today' if days == 0 else 'in %d day%s' % (days, '' if days == 1 else 's'))
            feed.post(user_id, key=key, source='assets', severity='critical' if status['state'] == 'expired' else 'warning',
                      message=message[:200], subject={'kind': 'asset', 'id': item['id']},
                      action={'open': 'asset', 'id': item['id']})
        cleared = 0
        for existing in feed.items(user_id, 200):
            if existing['key'].startswith('asset:') and not existing.get('cleared_at') and existing['key'] not in keys:
                feed.clear(user_id, existing['key'], 'No longer due')
                cleared += 1
        return {'posted': len(due), 'cleared': cleared}

    # -- CSV (PM-AST-04, PM-AST-05, PM-D23) ---------------------------------------------------------------------
    def export_csv(self, type_id, *, include_deleted=False) -> str:
        from . import asset_csv
        return asset_csv.export_csv(self, type_id, include_deleted=include_deleted)

    def export_xlsx(self, type_id, *, include_deleted=False) -> bytes:
        from . import asset_xlsx
        return asset_xlsx.export_xlsx(self, type_id, include_deleted=include_deleted)

    def import_preview(self, type_id, text, mapping=None, key_column=None, date_format=None) -> dict[str, Any]:
        from . import asset_csv
        return asset_csv.import_preview(self, type_id, text, mapping, key_column, date_format)

    def import_apply(self, user_id, type_id, text, mapping, key_column, date_format, digest) -> dict[str, Any]:
        from . import asset_csv
        return asset_csv.import_apply(self, user_id, type_id, text, mapping, key_column, date_format, digest)

    def import_batches(self, type_id=None) -> list[dict[str, Any]]:
        from . import asset_csv
        return asset_csv.import_batches(self, type_id)

    def undo_import(self, user_id, batch_id) -> dict[str, Any]:
        from . import asset_csv
        return asset_csv.undo_import(self, user_id, batch_id)
