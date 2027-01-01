##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""CSV import and export of assets (docs/PROJECT_MANAGER.md PM-AST-04, PM-AST-05, PM-D23).

Export gives the person their data back as a file a spreadsheet opens: one header row of the type's
labels, with the asset's id first, so leaving Studio is never a risk and a re-import matches.

Import follows PM-D23:

* one sheet, a header row, the delimiter detected (comma, semicolon, tab or bar);
* the person **maps** each column to the asset name or a field, or ignores it;
* the person picks a **key column** to match rows to existing assets: matched rows **update**, the rest
  are **added**; a blank cell never clears a stored value; **duplicate keys inside the file are reported
  and skipped**;
* a **preview** shows every row's outcome (add, update with what changes, unchanged, duplicate, error)
  before anything is written, and applying refuses if what it would do is not what was previewed;
* the **date format is detected and confirmed**: if the file's dates fit more than one format (01/02/2027)
  the person must say which;
* each import is **one batch**, written all-or-nothing, and can be **undone** while none of the assets it
  touched has been changed since.

A spreadsheet can run a formula from a cell, so on export any text that starts with = + - @ (or a tab or
carriage return) is written with a leading apostrophe, and the apostrophe is removed again on import.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .asset_fields import MAX_NAME, AssetFieldError, clean_line, normalise_value
from .store import WorkStoreConflict, WorkStoreError, WorkStoreNotFound

MAX_CHARS = 5 * 1024 * 1024
MAX_ROWS = 20000
MAX_COLUMNS = 100
DELIMITERS = ',;\t|'
FORMULA_START = ('=', '+', '-', '@', '\t', '\r')
DATE_FORMATS = (
    '%Y-%m-%d', '%Y/%m/%d', '%d/%m/%Y', '%m/%d/%Y', '%d.%m.%Y', '%d-%m-%Y', '%m-%d-%Y', '%d %b %Y', '%d %B %Y',
    '%b %d, %Y', '%B %d, %Y',
)
ID_COLUMN, NAME_COLUMN, STATUS_COLUMN = 'Asset ID', 'Name', 'Status'


def _safe(text: str) -> str:
    return "'" + text if text.startswith(FORMULA_START) else text


def _unsafe(text: str) -> str:
    return text[1:] if text.startswith("'") and text[1:].startswith(FORMULA_START) else text


# -- export -----------------------------------------------------------------------------------------------------

def export_csv(registry, type_id: str, *, include_deleted: bool = False) -> str:
    """The type's assets as CSV text (without the byte order mark; the route adds it for spreadsheets)."""
    atype = registry.get_type(type_id)
    fields = atype['fields']
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\r\n')
    writer.writerow([ID_COLUMN, NAME_COLUMN, *[field['label'] for field in fields], STATUS_COLUMN])
    offset = 0
    while True:
        page = registry.list_assets(type_id, limit=1000, offset=offset, include_deleted=include_deleted)
        for asset in page['assets']:
            cells = [asset['id'], _safe(asset['name'])]
            for field in fields:
                value = asset['values'].get(field['key'])
                if value is None:
                    cells.append('')
                elif isinstance(value, str):
                    cells.append(_safe(value))
                else:
                    cells.append(repr(value) if isinstance(value, float) else str(value))
            cells.append(asset['status']['label'])
            writer.writerow(cells)
        offset += 1000
        if offset >= page['total']:
            break
    return out.getvalue()


# -- reading a file ---------------------------------------------------------------------------------------------

def parse_csv(text: str) -> dict[str, Any]:
    """The header, the rows and the delimiter of a CSV text. Raises with what is wrong."""
    if not isinstance(text, str):
        raise WorkStoreError('The file is not text.')
    text = text.lstrip('﻿')
    if len(text) > MAX_CHARS:
        raise WorkStoreError('The file is larger than %d MB.' % (MAX_CHARS // (1024 * 1024)))
    if not text.strip():
        raise WorkStoreError('The file is empty.')
    try:
        delimiter = csv.Sniffer().sniff(text[:8192], delimiters=DELIMITERS).delimiter
    except csv.Error:
        delimiter = ','
    try:
        records = list(csv.reader(io.StringIO(text, newline=''), delimiter=delimiter))
    except csv.Error as error:
        raise WorkStoreError('The file is not valid CSV: %s.' % error)
    records = [row for row in records if any(cell.strip() for cell in row)]
    if len(records) < 1:
        raise WorkStoreError('The file has no header row.')
    header = [cell.strip() for cell in records[0]]
    if not 1 <= len(header) <= MAX_COLUMNS or any(not cell for cell in header):
        raise WorkStoreError('The header row needs a name for each of from 1 to %d columns.' % MAX_COLUMNS)
    seen: dict[str, int] = {}
    for index, cell in enumerate(header):
        seen[cell.casefold()] = seen.get(cell.casefold(), 0) + 1
        if seen[cell.casefold()] > 1:
            header[index] = '%s (%d)' % (cell, seen[cell.casefold()])
    rows = records[1:]
    if len(rows) > MAX_ROWS:
        raise WorkStoreError('The file has more than %d rows.' % MAX_ROWS)
    return {'columns': header, 'rows': rows, 'delimiter': delimiter}


def suggest_mapping(columns: list[str], atype: dict[str, Any]) -> dict[str, str | None]:
    """A first guess for each column: by label or key, else not imported. The person confirms or changes it."""
    targets = {ID_COLUMN.casefold(): 'id', NAME_COLUMN.casefold(): 'name', 'asset name': 'name'}
    for field in atype['fields']:
        targets[field['label'].casefold()] = field['key']
        targets.setdefault(field['key'].replace('_', ' ').casefold(), field['key'])
    mapping, used = {}, set()
    for column in columns:
        target = targets.get(column.casefold())
        mapping[column] = target if target and target not in used else None
        if mapping[column]:
            used.add(target)
    return mapping


def detect_date_formats(values: list[str]) -> list[str]:
    """The formats every non-empty value parses under, best first. One means unambiguous; several mean the person
    must say (01/02/2027 is 1 February or 2 January); none means the dates are not a form we read."""
    values = [value.strip() for value in values if value and value.strip()]
    if not values:
        return []
    fits = []
    for fmt in DATE_FORMATS:
        try:
            for value in values:
                datetime.strptime(value, fmt)
        except ValueError:
            continue
        fits.append(fmt)
    return fits


def _parse_date(text: str, fmt: str | None) -> str:
    text = text.strip()
    if fmt:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            raise AssetFieldError('"%s" is not a date in the format %s.' % (text[:40], fmt))
    return text


def _cell_value(field: dict[str, Any], cell: str, date_format: str | None):
    cell = _unsafe(cell.strip())
    if not cell:
        return None
    if field['type'] == 'date':
        cell = _parse_date(cell, date_format)
    elif field['type'] == 'number':
        try:
            Decimal(cell)
        except InvalidOperation:
            raise AssetFieldError('%s must be a plain number, not "%s".' % (field['label'], cell[:40]))
    return cell


# -- planning ---------------------------------------------------------------------------------------------------

def plan_import(registry, conn, type_id: str, parsed: dict[str, Any], mapping: dict[str, str | None],
                key_column: str | None, date_format: str | None) -> dict[str, Any]:
    """What importing this file would do, row by row, with nothing written. Runs on ``conn``."""
    atype = registry._type_in(conn, type_id)
    fields = {field['key']: field for field in atype['fields']}
    columns = parsed['columns']
    if not isinstance(mapping, dict) or set(mapping) - set(columns):
        raise WorkStoreError('The mapping names a column the file does not have.')
    targets = [target for target in mapping.values() if target]
    for target in targets:
        if target not in fields and target not in ('id', 'name'):
            raise WorkStoreError('"%s" is not a field of %s.' % (target, atype['name']))
    if len(set(targets)) != len(targets):
        raise WorkStoreError('Two columns are mapped to the same field.')
    if 'name' not in targets:
        raise WorkStoreError('Map one column to the asset name.')
    if key_column is not None:
        if key_column not in columns or not mapping.get(key_column):
            raise WorkStoreError('The key column must be a column that is mapped.')
    column_of = {target: column for column, target in mapping.items() if target}
    index_of = {column: i for i, column in enumerate(columns)}

    date_columns = [column_of[key] for key, field in fields.items() if field['type'] == 'date' and key in column_of]
    date_values = [row[index_of[c]] if index_of[c] < len(row) else '' for c in date_columns for row in parsed['rows']]
    candidates = detect_date_formats([_unsafe(v.strip()) for v in date_values]) if date_columns else []
    needs_confirmation = bool(date_columns) and date_format is None and len(candidates) != 1
    effective_format = date_format if date_format is not None else (candidates[0] if len(candidates) == 1 else None)

    existing: dict[str, list[dict[str, Any]]] = {}
    if key_column is not None:
        target = mapping[key_column]
        for row in conn.execute('SELECT * FROM asset WHERE type_id = ? AND deleted_at IS NULL', (type_id,)).fetchall():
            asset = registry._asset_from(conn, row, atype['fields'], with_status=False)
            have = asset['id'] if target == 'id' else asset['name'] if target == 'name' else asset['values'].get(target)
            if have is not None:
                existing.setdefault(str(have).strip().casefold(), []).append(asset)

    seen_keys: dict[str, int] = {}
    rows, counts = [], {'add': 0, 'update': 0, 'unchanged': 0, 'duplicate': 0, 'error': 0}
    for number, raw in enumerate(parsed['rows'], start=1):
        cells = list(raw) + [''] * (len(columns) - len(raw))
        entry: dict[str, Any] = {'row': number, 'action': None, 'name': None, 'asset_id': None, 'changes': {},
                                 'values': {}, 'error': None}
        try:
            if len(raw) > len(columns):
                raise AssetFieldError('The row has more cells (%d) than the header (%d).' % (len(raw), len(columns)))
            name = clean_line(_unsafe(cells[index_of[column_of['name']]]), 'The asset name', MAX_NAME)
            entry['name'] = name
            values = {}
            for key, field in fields.items():
                if key in column_of:
                    cell = _cell_value(field, cells[index_of[column_of[key]]], effective_format)
                    if cell is not None:
                        values[key] = cell
            key_text = None
            if key_column is not None:
                key_text = _unsafe(cells[index_of[key_column]]).strip().casefold()
                if not key_text:
                    raise AssetFieldError('The key cell is empty.')
                if key_text in seen_keys:
                    entry.update(action='duplicate', error='Same key as row %d; skipped.' % seen_keys[key_text])
                    counts['duplicate'] += 1
                    rows.append(entry)
                    continue
                seen_keys[key_text] = number
            matches = existing.get(key_text, []) if key_text is not None else []
            if len(matches) > 1:
                raise AssetFieldError('The key matches %d assets; it must match one.' % len(matches))
            if matches:
                asset = matches[0]
                entry['asset_id'] = asset['id']
                stored = registry._check_values(conn, atype['fields'], values, partial=True, current=asset['values'],
                                                self_id=asset['id'])
                changes = {key: [asset['values'].get(key), stored.get(key)]
                           for key in sorted(set(stored) | set(asset['values'])) if stored.get(key) != asset['values'].get(key)}
                if name and name != asset['name']:
                    changes['name'] = [asset['name'], name]
                entry.update(action='update' if changes else 'unchanged', changes=changes,
                             values={key: stored[key] for key in values if key in stored},
                             name=name or asset['name'])
            else:
                if not name:
                    raise AssetFieldError('The asset name is empty.')
                stored = registry._check_values(conn, atype['fields'], values, partial=False)
                entry.update(action='add', values=stored,
                             changes={'name': [None, name], **{key: [None, value] for key, value in stored.items()}})
            counts[entry['action']] += 1
        except AssetFieldError as error:
            entry.update(action='error', error=str(error))
            counts['error'] += 1
        rows.append(entry)

    canonical = json.dumps([[r['row'], r['action'], r['asset_id'], r['name'], r['values'], r['changes']] for r in rows],
                           sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return {
        'type_id': type_id, 'columns': columns, 'delimiter': parsed['delimiter'], 'mapping': mapping,
        'key_column': key_column, 'date_format': effective_format, 'date_format_candidates': candidates,
        'needs_date_format_confirmation': needs_confirmation, 'rows': rows, 'counts': counts,
        'digest': hashlib.sha256(canonical.encode('utf-8')).hexdigest(),
    }


def import_preview(registry, type_id: str, text: str, mapping=None, key_column=None, date_format=None) -> dict[str, Any]:
    """Read the file and say what an import would do. With no mapping it returns the suggestion and plans with it."""
    registry._boot()
    parsed = parse_csv(text)
    atype = registry.get_type(type_id)
    suggested = suggest_mapping(parsed['columns'], atype)
    chosen = suggested if mapping is None else mapping

    def read(conn):
        return plan_import(registry, conn, type_id, parsed, chosen, key_column, date_format)
    plan = registry.store.run(read)
    plan['suggested_mapping'] = suggested
    plan['row_count'] = len(parsed['rows'])
    return plan


def import_apply(registry, user_id: int, type_id: str, text: str, mapping, key_column, date_format, digest: str):
    """Write the previewed import as one batch, all or nothing. Refuses if the plan is not the one previewed."""
    from .assets import _stamp, _user, uuid7
    registry._boot()
    _user(user_id)
    parsed = parse_csv(text)

    def write(conn):
        plan = plan_import(registry, conn, type_id, parsed, mapping, key_column, date_format)
        if plan['needs_date_format_confirmation']:
            raise WorkStoreError('Say which date format the file uses before importing.')
        if plan['digest'] != digest:
            raise WorkStoreConflict('The import is no longer what you previewed (the file, the mapping or the assets '
                                    'changed). Preview it again.')
        batch_id = uuid7()
        added = updated = 0
        for row in plan['rows']:
            if row['action'] == 'add':
                registry._create_in(conn, user_id, type_id, row['name'], row['values'], action='import', batch_id=batch_id)
                added += 1
            elif row['action'] == 'update':
                registry._update_in(conn, user_id, row['asset_id'], values=row['values'],
                                    name=row['changes'].get('name', [None, None])[1], action='import', batch_id=batch_id)
                updated += 1
        counts = plan['counts']
        skipped = counts['duplicate'] + counts['error']
        conn.execute(
            'INSERT INTO asset_import_batch (id, type_id, imported_at, imported_by, key_column, added, updated, skipped) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (batch_id, type_id, _stamp(registry._clock()), user_id, key_column, added, updated, skipped))
        return {'batch_id': batch_id, 'added': added, 'updated': updated, 'unchanged': counts['unchanged'],
                'skipped': skipped, 'not_imported': [{'row': r['row'], 'action': r['action'], 'error': r['error']}
                                                    for r in plan['rows'] if r['action'] in ('error', 'duplicate')]}
    return registry.store.run(write, write=True)


# -- batches ----------------------------------------------------------------------------------------------------

def import_batches(registry, type_id: str | None = None) -> list[dict[str, Any]]:
    registry._boot()

    def read(conn):
        sql = 'SELECT * FROM asset_import_batch' + (' WHERE type_id = ?' if type_id else '') + ' ORDER BY imported_at DESC'
        return [{'id': r['id'], 'type_id': r['type_id'], 'imported_at': r['imported_at'], 'imported_by': r['imported_by'],
                 'key_column': r['key_column'], 'added': r['added'], 'updated': r['updated'], 'skipped': r['skipped'],
                 'undone_at': r['undone_at']} for r in conn.execute(sql, (type_id,) if type_id else ()).fetchall()]
    return registry.store.run(read)


def undo_import(registry, user_id: int, batch_id: str) -> dict[str, Any]:
    """Take an import back: assets it added are removed, assets it changed return to what they were. All or nothing, and
    refused while any asset it touched has changed since (the refusal names them)."""
    from .assets import _stamp, _user, _json
    registry._boot()
    _user(user_id)

    def write(conn):
        batch = conn.execute('SELECT * FROM asset_import_batch WHERE id = ?', (batch_id,)).fetchone()
        if batch is None:
            raise WorkStoreNotFound('That import does not exist.')
        if batch['undone_at']:
            raise WorkStoreError('That import was already undone.')
        history = conn.execute('SELECT * FROM asset_history WHERE batch_id = ? ORDER BY version', (batch_id,)).fetchall()
        moved, added_ids, updated = [], [], []
        for h in history:
            asset = conn.execute('SELECT name, version, deleted_at FROM asset WHERE id = ?', (h['asset_id'],)).fetchone()
            if asset is None or asset['version'] != h['version'] or asset['deleted_at']:
                moved.append(asset['name'] if asset else h['asset_id'])
                continue
            (added_ids if h['version'] == 1 else updated).append(h)
        if moved:
            raise WorkStoreConflict('Cannot undo: %d asset%s changed since the import (%s).' % (
                len(moved), '' if len(moved) == 1 else 's', ', '.join(sorted(set(moved))[:5])))
        gone = {h['asset_id'] for h in added_ids}
        if gone:
            for r in conn.execute('SELECT name, values_json FROM asset WHERE deleted_at IS NULL').fetchall():
                if any(asset_id in r['values_json'] for asset_id in gone):
                    raise WorkStoreConflict('Cannot undo: "%s" now points to an asset this import added.' % r['name'])
        for h in updated:
            before = conn.execute('SELECT snapshot_json FROM asset_history WHERE asset_id = ? AND version = ?',
                                  (h['asset_id'], h['version'] - 1)).fetchone()
            snapshot = json.loads(before[0])
            old = conn.execute('SELECT * FROM asset WHERE id = ?', (h['asset_id'],)).fetchone()
            version = old['version'] + 1
            conn.execute('UPDATE asset SET name = ?, values_json = ?, version = ?, updated_at = ?, updated_by = ? WHERE id = ?',
                         (snapshot['name'], _json(snapshot['values']), version, _stamp(registry._clock()), user_id, h['asset_id']))
            registry._history(conn, h['asset_id'], version, user_id, 'import_undo',
                              {key: [new, old_value] for key, (old_value, new) in json.loads(h['changes_json']).items()},
                              snapshot['name'], snapshot['values'], False)
        for asset_id in gone:
            conn.execute('DELETE FROM asset_history WHERE asset_id = ?', (asset_id,))
            conn.execute('DELETE FROM asset WHERE id = ?', (asset_id,))
        conn.execute('UPDATE asset_import_batch SET undone_at = ? WHERE id = ?', (_stamp(registry._clock()), batch_id))
        return {'batch_id': batch_id, 'removed': len(gone), 'restored': len(updated)}
    return registry.store.run(write, write=True)
