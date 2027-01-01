##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Log-based change capture for PostgreSQL (docs/DATA_DEVELOPER.md DD-CDC): logical decoding of one table with the built-in ``pgoutput`` plugin.

What it does, stated plainly:

* Studio creates **one publication and one replication slot** for the flow, on the person's say (the source database's name typed), and removes both on request. A slot holds WAL on the
  server until it is read, so a flow that is not read fills the server's disk; the pass reports how far behind the slot is and warns past a limit. Studio never changes ``wal_level`` and never
  changes the table (no ``REPLICA IDENTITY``): a table without a usable identity is refused with what to do.
* A pass **peeks** the slot, saves the complete transactions it found with the position of the last (one transaction in the store), and only then **advances** the slot. A pass that dies between
  the two finds the same transactions again and skips those at or before the saved position, so no change is lost and none is kept twice.
* The events are the changes as they were made, in commit order: an insert, an update, a delete. An update that changed the key is a delete of the old key and an insert of the new. The values
  before an update are kept only when the table's identity is FULL; otherwise an update has no *before*. A truncate, or a change of the table's columns, stops the flow for a person to decide.
* Values come as the server's text and are kept as JSON: integers and booleans as such, floating point as numbers, everything else (including numeric, dates and times) as the server's text.

Everything here is pure (bytes in, events out) except the functions that take a cursor.
"""

from __future__ import annotations

import re
import struct
from typing import Any, Mapping, Sequence

from .cdc_capture import CaptureRefused

SLOT_PREFIX = 'sr_cdc_'
PEEK_CHANGES = 5000
WARN_LAG_BYTES = 1 << 30
INT_OIDS = {20, 21, 23, 26}
FLOAT_OIDS = {700, 701}
BOOL_OID = 16


class LogStop(CaptureRefused):
    """The log shows something a flow cannot go on through; the flow stops and a person decides."""

    def __init__(self, message: str, change: Mapping[str, Any] | None = None):
        super().__init__(message)
        self.change = dict(change or {})


def lsn_value(text: str) -> int:
    high, low = text.split('/')
    return (int(high, 16) << 32) | int(low, 16)


def lsn_text(value: int) -> str:
    return '%X/%X' % (value >> 32, value & 0xFFFFFFFF)


def names_for(flow_id: str) -> str:
    """The slot and publication name: ``sr_cdc_`` and twelve characters of the flow's id (lower case letters and digits only)."""
    tail = re.sub(r'[^0-9a-f]', '', flow_id.lower())[-12:]
    return SLOT_PREFIX + tail


# ---- pgoutput messages ----------------------------------------------------------------------------------------------------------------------------

class _Reader:
    def __init__(self, data: bytes):
        self.data, self.at = bytes(data), 0

    def take(self, n: int) -> bytes:
        if self.at + n > len(self.data):
            raise LogStop('The change log holds a message Studio could not read.')
        out = self.data[self.at:self.at + n]
        self.at += n
        return out

    def int8(self):
        return self.take(1)[0]

    def int16(self):
        return struct.unpack('>H', self.take(2))[0]

    def int32(self):
        return struct.unpack('>I', self.take(4))[0]

    def int64(self):
        return struct.unpack('>Q', self.take(8))[0]

    def char(self):
        return self.take(1).decode('ascii', 'replace')

    def cstring(self):
        end = self.data.index(b'\x00', self.at)
        out = self.data[self.at:end].decode('utf-8', 'replace')
        self.at = end + 1
        return out

    def tuple(self) -> list:
        """``[('n',) | ('u',) | ('t', text)]`` for each column."""
        out = []
        for _ in range(self.int16()):
            kind = self.char()
            if kind in ('n', 'u'):
                out.append((kind,))
            elif kind in ('t', 'b'):
                size = self.int32()
                raw = self.take(size)
                if kind == 'b':
                    raise LogStop('A column arrived as binary, which a capture flow does not keep.')
                out.append(('t', raw.decode('utf-8', 'replace')))
            else:
                raise LogStop('The change log holds a value Studio could not read.')
        return out


def parse(rows: Sequence[Sequence[Any]]) -> list[dict[str, Any]]:
    """Group the rows of ``pg_logical_slot_*_binary_changes`` (lsn, xid, data) into transactions:
    ``{'xid', 'commit_lsn', 'end_lsn', 'changes': [{'op', 'relation', 'old_kind', 'old', 'new'}], 'relations': {id: {...}}}``. Rows of a transaction that has not committed in the rows are dropped."""
    relations: dict[int, dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for _lsn, xid, data in rows:
        r = _Reader(data)
        kind = r.char()
        if kind == 'B':
            r.int64()
            r.int64()
            current = {'xid': str(xid), 'changes': [], 'commit_lsn': None, 'end_lsn': None}
        elif kind == 'C':
            r.int8()
            commit, end = r.int64(), r.int64()
            if current is not None:
                current['commit_lsn'], current['end_lsn'] = commit, end
                current['relations'] = relations
                out.append(current)
            current = None
        elif kind == 'R':
            rid = r.int32()
            schema, name = r.cstring(), r.cstring()
            identity = r.char()
            columns = []
            for _ in range(r.int16()):
                flags = r.int8()
                columns.append({'name': r.cstring(), 'oid': r.int32(), 'mod': struct.unpack('>i', r.take(4))[0], 'key': bool(flags & 1)})
            relations[rid] = {'schema': schema, 'name': name, 'identity': identity, 'columns': columns}
        elif kind == 'I' and current is not None:
            rid = r.int32()
            r.char()
            current['changes'].append({'op': 'insert', 'relation': rid, 'old_kind': None, 'old': None, 'new': r.tuple()})
        elif kind == 'U' and current is not None:
            rid = r.int32()
            marker, old = r.char(), None
            old_kind = None
            if marker in ('K', 'O'):
                old_kind, old = marker, r.tuple()
                marker = r.char()
            current['changes'].append({'op': 'update', 'relation': rid, 'old_kind': old_kind, 'old': old, 'new': r.tuple()})
        elif kind == 'D' and current is not None:
            rid = r.int32()
            marker = r.char()
            current['changes'].append({'op': 'delete', 'relation': rid, 'old_kind': marker, 'old': r.tuple(), 'new': None})
        elif kind == 'T' and current is not None:
            current['changes'].append({'op': 'truncate', 'relation': None, 'old_kind': None, 'old': None, 'new': None})
        # 'Y' (type) and 'O' (origin) carry nothing a flow keeps
    return out


def typed(text: str | None, oid: int):
    """One value as the flow keeps it: integers, booleans and floating point as such, anything else as the server's text."""
    if text is None:
        return None
    try:
        if oid in INT_OIDS:
            return int(text)
        if oid == BOOL_OID:
            return text == 't'
        if oid in FLOAT_OIDS:
            number = float(text)
            return number if number == number and number not in (float('inf'), float('-inf')) else text
    except ValueError:
        return text
    return text


def schema_check(relation: Mapping[str, Any], tracked: Sequence[Mapping[str, str]], oids: Mapping[str, int], explicit: bool) -> dict[str, list] | None:
    """What differs between the columns the flow tracks (with the type identity recorded at setup) and the relation as the log describes it."""
    have = {c['name']: oids.get(c['name']) for c in tracked}
    now = {c['name']: c['oid'] for c in relation['columns']}
    added = [n for n in now if n not in have] if not explicit else []
    removed = [n for n in have if n not in now]
    retyped = [n for n in have if n in now and have[n] is not None and now[n] != have[n]]
    return {'added': added, 'removed': removed, 'retyped': retyped} if added or removed or retyped else None


def events_of(transactions: Sequence[Mapping[str, Any]], *, schema: str, table: str, tracked: Sequence[Mapping[str, str]], oids: Mapping[str, int], explicit: bool,
              key: Sequence[str], after_lsn: int, limit: int = 20000) -> tuple[list[dict[str, Any]], int, int, bool]:
    """``(events, last end lsn, transactions kept, more)`` of the transactions after ``after_lsn``; whole transactions only, and no more once ``limit`` events are kept (``more`` says so). Raises ``LogStop`` for a truncate or a change of columns."""
    names = [c['name'] for c in tracked]
    events: list[dict[str, Any]] = []
    last, kept, more = after_lsn, 0, False
    for txn in transactions:
        if txn['end_lsn'] <= after_lsn:
            continue
        if len(events) >= limit:
            more = True
            break
        for change in txn['changes']:
            if change['op'] == 'truncate':
                raise LogStop('The table was truncated. A truncate has no rows to follow, so the flow stopped: take the sink as it should be, then set the log up again.', {'truncated': True})
            relation = txn['relations'][change['relation']]
            if relation['schema'] != schema or relation['name'] != table:
                continue
            difference = schema_check(relation, tracked, oids, explicit)
            if difference:
                raise LogStop('The table\'s columns changed.', difference)
            columns = relation['columns']

            def row(tuple_, previous=None):
                values = {}
                for column, item in zip(columns, tuple_):
                    if column['name'] not in names:
                        continue
                    if item[0] == 'u':                                                      # an unchanged large value is not sent: the old row has it, or the flow cannot know it
                        if previous is not None and column['name'] in previous:
                            values[column['name']] = previous[column['name']]
                            continue
                        raise LogStop('A large value was not sent with the change, so the flow cannot keep the row whole. Set the table\'s replica identity to FULL, or leave that column out.')
                    values[column['name']] = typed(item[1] if item[0] == 't' else None, column['oid'])
                return values
            old = row(change['old']) if change['old'] is not None else None
            new = row(change['new'], old) if change['new'] is not None else None
            if change['op'] == 'insert':
                events.append({'kind': 'insert', 'key': [new[k] for k in key], 'before': None, 'after': new})
            elif change['op'] == 'delete':
                missing = [k for k in key if old is None or old.get(k) is None]
                if missing:
                    raise LogStop('A delete did not carry the key column %s. The flow\'s key must be in the table\'s replica identity.' % missing[0])
                events.append({'kind': 'delete', 'key': [old[k] for k in key], 'before': old if change['old_kind'] == 'O' else None, 'after': None})
            else:
                new_key = [new[k] for k in key]
                if old is not None and all(old.get(k) is not None for k in key) and [old[k] for k in key] != new_key:
                    events.append({'kind': 'delete', 'key': [old[k] for k in key], 'before': old if change['old_kind'] == 'O' else None, 'after': None})
                    events.append({'kind': 'insert', 'key': new_key, 'before': None, 'after': new})
                else:
                    events.append({'kind': 'update', 'key': new_key, 'before': old if change['old_kind'] == 'O' else None, 'after': new})
        last, kept = max(last, txn['end_lsn']), kept + 1
    return events, last, kept, more


# ---- the server -----------------------------------------------------------------------------------------------------------------------------------

def _all(endpoint, sql, params=()):
    cursor = endpoint.cursor()
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        endpoint.release(cursor)


def _run(endpoint, sql, params=()):
    cursor = endpoint.cursor()
    try:
        cursor.execute(sql, params)
    finally:
        endpoint.release(cursor)


def check_ready(endpoint, schema: str, table: str, key: Sequence[str]) -> dict[str, Any]:
    """Whether this server and table can be captured by the log, as refusals that say what to do. Returns ``{'oids': {column: type oid}, 'identity': 'd'|'f'|'i'}``."""
    got = _all(endpoint, "SELECT current_setting('wal_level'), (SELECT rolreplication OR rolsuper FROM pg_roles WHERE rolname = current_user), "
                         "current_setting('max_replication_slots')::int - (SELECT count(*) FROM pg_replication_slots), pg_is_in_recovery()")[0]
    if got[0] != 'logical':
        raise CaptureRefused('The server\'s wal_level is "%s". Log capture needs "logical", which a server administrator sets and which takes a restart. Studio does not change it.' % got[0])
    if got[3]:
        raise CaptureRefused('This server is a standby, which cannot hold the slot. Use the primary.')
    if not got[1]:
        raise CaptureRefused('The account needs the REPLICATION privilege (or to be a superuser) to create the slot.')
    if int(got[2]) < 1:
        raise CaptureRefused('The server has no free replication slot (max_replication_slots).')
    rel = _all(endpoint, 'SELECT c.oid, c.relreplident, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s', (schema, table))
    if not rel:
        raise CaptureRefused('The table %s.%s was not found.' % (schema, table))
    oid, identity, relkind = rel[0]
    if relkind not in ('r', 'p'):
        raise CaptureRefused('Log capture follows a table, not a view or other relation.')
    if identity == 'n':
        raise CaptureRefused('The table\'s replica identity is NOTHING, so updates and deletes cannot be followed. A table owner can change it; Studio does not.')
    if identity == 'f':
        identity_columns = None
    else:
        sql = ("SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) WHERE i.indrelid = %s AND "
               + ('i.indisprimary' if identity == 'd' else 'i.indisreplident'))
        identity_columns = [r[0] for r in _all(endpoint, sql, (oid,))]
        if not identity_columns:
            raise CaptureRefused('The table has no primary key and no replica identity, so once it is published an update or delete of it would be refused by the server. Give it a primary key or set its '
                                 'replica identity first; Studio does not change the table.')
        if any(k not in identity_columns for k in key):
            raise CaptureRefused('The flow\'s key must be among the columns the server sends with a delete (%s). Choose that as the key, or set the table\'s replica identity to FULL.' % ', '.join(identity_columns))
    oids = {r[0]: int(r[1]) for r in _all(endpoint, 'SELECT attname, atttypid FROM pg_attribute WHERE attrelid = %s AND attnum > 0 AND NOT attisdropped', (oid,))}
    return {'oids': oids, 'identity': identity}


def exists(endpoint, name: str) -> dict[str, bool]:
    return {'slot': bool(_all(endpoint, 'SELECT 1 FROM pg_replication_slots WHERE slot_name = %s', (name,))),
            'publication': bool(_all(endpoint, 'SELECT 1 FROM pg_publication WHERE pubname = %s', (name,)))}


def create_publication(endpoint, name: str, schema: str, table: str) -> None:
    _run(endpoint, 'CREATE PUBLICATION %s FOR TABLE %s.%s WITH (publish = \'insert, update, delete, truncate\')' % (endpoint.name(name), endpoint.name(schema), endpoint.name(table)))


def create_slot(endpoint, name: str) -> str:
    return str(_all(endpoint, "SELECT lsn::text FROM pg_create_logical_replication_slot(%s, 'pgoutput')", (name,))[0][0])


def drop_slot(endpoint, name: str) -> None:
    if _all(endpoint, 'SELECT 1 FROM pg_replication_slots WHERE slot_name = %s', (name,)):
        _run(endpoint, 'SELECT pg_drop_replication_slot(%s)', (name,))


def drop_publication(endpoint, name: str) -> None:
    if _all(endpoint, 'SELECT 1 FROM pg_publication WHERE pubname = %s', (name,)):
        _run(endpoint, 'DROP PUBLICATION %s' % endpoint.name(name))


def peek(endpoint, slot: str, publication: str, limit: int = PEEK_CHANGES) -> list:
    return _all(endpoint, "SELECT lsn::text, xid::text, data FROM pg_logical_slot_peek_binary_changes(%s, NULL, %s, 'proto_version', '1', 'publication_names', %s)", (slot, limit, publication))


def advance(endpoint, slot: str, end_lsn: int) -> None:
    _run(endpoint, 'SELECT pg_replication_slot_advance(%s, %s::pg_lsn)', (slot, lsn_text(end_lsn)))


def slot_lag(endpoint, slot: str) -> int | None:
    rows = _all(endpoint, 'SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), confirmed_flush_lsn)::bigint FROM pg_replication_slots WHERE slot_name = %s', (slot,))
    return int(rows[0][0]) if rows and rows[0][0] is not None else None
