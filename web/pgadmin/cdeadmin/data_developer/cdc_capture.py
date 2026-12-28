##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Change capture by snapshot comparison: what each pass finds (docs/DATA_DEVELOPER.md DD-CDC, DD-D5, DD-D24, section 9.3).

A capture flow watches one table of a connected database through a **key**. Each pass reads the table and compares it with the last saved snapshot; the differences are the
events: ``insert``, ``update`` (with the values before and after) and ``delete``. This works on all six engines and needs nothing set up on the server, **but it reports what changed
between two passes, not every change made**: a row inserted and deleted between passes, or changed twice, is seen once or not at all, and a change made and reversed between passes is
not seen. A log-based method (the PostgreSQL logical decoding slot, the MySQL and MariaDB binary log) sees every change and is not built here.

Delivery is **at least once**, keyed: an event applied to a sink table is a delete or a delete-then-insert by key, so applying one again leaves the table as it was. Order is the pass order,
and within a pass deletes, then updates, then inserts, each by key order; the order within a pass is not the order the changes were made in.

Values are kept as text-safe JSON (a number stays a number; a decimal, date or time is its text). A column holding binary or structured data is not captured and must be left out.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from typing import Any, Mapping, Sequence

from .move_import import family

MAX_ROWS = 100_000
MAX_EVENTS_PER_PASS = 20_000
KINDS = ('insert', 'update', 'delete')


class CaptureRefused(ValueError):
    """The flow or the pass is refused; the message is written to be shown."""


def safe(value: Any) -> Any:
    """A value as JSON-safe text or number, the same way on every pass."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if value == value and value not in (float('inf'), float('-inf')) else str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat(sep=' ') if isinstance(value, dt.datetime) else value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise CaptureRefused('A column holds binary data, which a capture flow does not keep. Leave it out of the columns.')
    return json.dumps(value, sort_keys=True, default=str)


def validate(flow: Any) -> dict[str, Any]:
    if not isinstance(flow, Mapping):
        raise CaptureRefused('The capture flow is not valid.')

    def one(v, what, limit=200):
        if not isinstance(v, str) or not v.strip() or len(v) > limit or any(ord(c) < 32 for c in v):
            raise CaptureRefused('%s must be one line of text up to %d characters.' % (what, limit))
        return v

    def side(spec, what):
        if not isinstance(spec, Mapping) or not isinstance(spec.get('side'), Mapping):
            raise CaptureRefused('%s: choose a connected database.' % what)
        return {'side': {k: spec['side'].get(k) for k in ('sid', 'database_target_id', 'schema')}, 'label': one(spec.get('label') or '', '%s: the database name' % what),
                'table': one(spec.get('table'), '%s: the table' % what)}
    key = flow.get('key')
    if not isinstance(key, list) or not key or len(set(key)) != len(key) or len(key) > 8:
        raise CaptureRefused('Choose the key: one to eight columns that identify a row, each once.')
    columns = flow.get('columns') or []
    if not isinstance(columns, list) or len(set(columns)) != len(columns):
        raise CaptureRefused('The columns to capture are each named once, or left empty for all.')
    out = {'name': one(flow.get('name'), 'The flow name'), 'source': side(flow.get('source'), 'The source'), 'key': [one(k, 'A key column') for k in key],
           'columns': [one(c, 'A column') for c in columns], 'sink': None}
    if columns and any(k not in columns for k in key):
        raise CaptureRefused('The key columns must be among the columns captured.')
    method = flow.get('method', 'compare')
    if method not in ('compare', 'log'):
        raise CaptureRefused('The method is compare (read the table each pass) or log (follow the server\'s change log).')
    out['method'] = method
    if flow.get('sink'):
        out['sink'] = side(flow['sink'], 'The sink')
    return out


def schema_of(columns: Sequence[Mapping[str, Any]], wanted: Sequence[str], key: Sequence[str]) -> list[dict[str, str]]:
    """The tracked columns as ``[{'name', 'type'}]`` in the table's order, or a refusal."""
    by = {c['name']: c for c in columns}
    names = list(wanted) or [c['name'] for c in columns]
    for n in names + list(key):
        if n not in by:
            raise CaptureRefused('The table has no column %s.' % n)
    for n in names:
        if family(by[n]['type'])[0] == 'other':
            raise CaptureRefused('The column %s holds binary or structured data that a capture flow does not keep. Leave it out of the columns.' % n)
    return [{'name': n, 'type': str(by[n]['type'])} for n in [c['name'] for c in columns] if n in names]


def snapshot(columns: Sequence[str], rows: Sequence[Sequence[Any]], key: Sequence[str]) -> dict[str, list]:
    """``{key text: [values in column order]}``. A row without a key, or two rows with one key, refuses the pass."""
    index = [list(columns).index(k) for k in key]
    out: dict[str, list] = {}
    for number, row in enumerate(rows, 1):
        values = [safe(v) for v in row]
        parts = [values[i] for i in index]
        if any(p is None for p in parts):
            raise CaptureRefused('Row %d has no value in a key column. A key must identify every row; choose another key.' % number)
        text = json.dumps(parts, sort_keys=True)
        if text in out:
            raise CaptureRefused('Two rows have the same key. A key must identify one row; choose a key that does.')
        out[text] = values
    return out


def compare(columns: Sequence[str], before: Mapping[str, list], after: Mapping[str, list], key: Sequence[str]) -> list[dict[str, Any]]:
    """The events turning the ``before`` snapshot into the ``after`` one: deletes, then updates, then inserts, each by key."""
    events: list[dict[str, Any]] = []
    for k in sorted(before.keys() - after.keys()):
        events.append({'kind': 'delete', 'key': json.loads(k), 'before': dict(zip(columns, before[k])), 'after': None})
    for k in sorted(before.keys() & after.keys()):
        if before[k] != after[k]:
            events.append({'kind': 'update', 'key': json.loads(k), 'before': dict(zip(columns, before[k])), 'after': dict(zip(columns, after[k]))})
    for k in sorted(after.keys() - before.keys()):
        events.append({'kind': 'insert', 'key': json.loads(k), 'before': None, 'after': dict(zip(columns, after[k]))})
    if len(events) > MAX_EVENTS_PER_PASS:
        raise CaptureRefused('This pass found %d changes, more than one pass keeps (%d). Capture more often, or take a new baseline.' % (len(events), MAX_EVENTS_PER_PASS))
    return events


def schema_change(tracked: Sequence[Mapping[str, str]], current: Sequence[Mapping[str, str]], explicit: bool) -> dict[str, list] | None:
    """What differs between the columns the flow tracks and the table now. Columns the flow names are compared; with all columns tracked, new ones count too."""
    have = {c['name']: c['type'] for c in tracked}
    now = {c['name']: c['type'] for c in current}
    added = [n for n in now if n not in have] if not explicit else []
    removed = [n for n in have if n not in now]
    retyped = [n for n in have if n in now and now[n].lower() != have[n].lower()]
    return {'added': added, 'removed': removed, 'retyped': retyped} if added or removed or retyped else None


def apply_plan(events: Sequence[Mapping[str, Any]], key: Sequence[str]) -> list[tuple[str, dict[str, Any]]]:
    """The statements that apply events to a sink table: ``('delete', {key})`` and ``('insert', {values})``. Updates and inserts are delete-then-insert by key, so a repeat is harmless."""
    out: list[tuple[str, dict[str, Any]]] = []
    for e in events:
        out.append(('delete', dict(zip(key, e['key']))))
        if e['kind'] != 'delete':
            out.append(('insert', e['after']))
    return out
