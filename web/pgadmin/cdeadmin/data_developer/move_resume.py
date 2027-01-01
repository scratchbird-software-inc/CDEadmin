##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Resumable, chunked transfers with progress (docs/DATA_DEVELOPER.md DD-IO-04): the logic, apart from the routes and the store.

A transfer is read in **chunks in key order** (keyset paging: ``WHERE key > last ORDER BY key``, no offsets), each chunk is written and **committed on its own**, and a checkpoint
(the last key written and the rows written) is saved so the transfer can stop and carry on. Each call to :func:`step` works for a bounded time and returns, so the page can show
progress and a person can stop by not asking again; nothing runs in the background.

* **The key** is chosen by the person for each table (columns that together identify a row). Before the transfer starts it is checked: no NULL in a key column and no repeated key,
  because paging on a key that repeats would skip rows without saying.
* **A chunk is recorded as pending before it is committed.** If the commit gets no answer, or the process goes away between the commit and the checkpoint, the chunk is **unknown**:
  it is never retried and nothing after it is written. Studio reads the target's row count and says which of the two possibilities it matches; the person settles it, and Studio refuses
  a settlement the count contradicts. The count is evidence only while nothing else writes to the table.
* **A chunk that fails with a confirmed rollback** is not unknown: nothing of it was written. The transfer stays resumable.
* The source is read as it is while the transfer runs: rows changed or added behind the paging are not promised. The count at the end is checked against what was written.
"""

from __future__ import annotations

import datetime as dt
import time
import uuid
from decimal import Decimal
from typing import Any, Callable, Mapping, Sequence

from .copier import CopyEndpoint, _count, _failure
from .move_import import family
from .move_transfer import bind

CHUNK_DEFAULT = 5000
CHUNK_MAX = 50_000
BUDGET_DEFAULT = 15.0
BUDGET_MAX = 25.0
MAX_KEY_COLUMNS = 4


class ResumeRefused(ValueError):
    """The request was not carried out; the message says why and is written to be shown."""


# -- key values in the checkpoint ------------------------------------------------------------------------------------------------------------------------

def encode_key(value: Any) -> list:
    """A key value as text the checkpoint can hold, tagged with its type."""
    if isinstance(value, bool):
        return ['bool', '1' if value else '0']
    if isinstance(value, int):
        return ['int', str(value)]
    if isinstance(value, Decimal):
        return ['dec', str(value)]
    if isinstance(value, float):
        return ['float', repr(value)]
    if isinstance(value, dt.datetime):
        return ['ts', value.isoformat()]
    if isinstance(value, dt.date):
        return ['date', value.isoformat()]
    if isinstance(value, dt.time):
        return ['time', value.isoformat()]
    if isinstance(value, uuid.UUID):
        return ['uuid', str(value)]
    if isinstance(value, str):
        return ['str', value]
    raise ResumeRefused('A key column holds a value of a kind that cannot be paged on (%s). Choose another key.' % type(value).__name__)


def decode_key(item: Sequence) -> Any:
    kind, text = item
    return {'bool': lambda t: t == '1', 'int': int, 'dec': Decimal, 'float': float, 'ts': dt.datetime.fromisoformat, 'date': dt.date.fromisoformat, 'time': dt.time.fromisoformat,
            'uuid': uuid.UUID, 'str': str}[kind](text)


# -- reading in key order --------------------------------------------------------------------------------------------------------------------------------

def key_condition(source: CopyEndpoint, key: Sequence[str], last: Sequence | None) -> tuple[str, list]:
    """``(' WHERE ...', params)`` selecting the rows after ``last`` in key order, or ``('', [])`` for the first chunk."""
    if not last:
        return '', []
    values = [decode_key(v) for v in last]
    marker = source.placeholders(1)
    clauses, params = [], []
    for i in range(len(key)):
        parts = ['%s = %s' % (source.name(key[j]), marker) for j in range(i)] + ['%s > %s' % (source.name(key[i]), marker)]
        clauses.append('(' + ' AND '.join(parts) + ')')
        params += values[:i] + [values[i]]
    return ' WHERE ' + ' OR '.join(clauses), params


def chunk_sql(engine: str, source: CopyEndpoint, table: str, names: Sequence[str], key: Sequence[str], last: Sequence | None, size: int) -> tuple[str, list]:
    where, params = key_condition(source, key, last)
    select = 'SELECT %s%s FROM %s%s ORDER BY %s' % ('FIRST %d ' % size if engine == 'firebird' else '', ', '.join(source.name(c) for c in names), source.table(table), where,
                                                    ', '.join(source.name(k) for k in key))
    return select + ('' if engine == 'firebird' else ' LIMIT %d' % size), params


def check_key(source: CopyEndpoint, table: str, columns: Sequence[Mapping[str, Any]], key: Any) -> list[str]:
    """The key columns for one table, checked against the table and its rows: they exist, none holds NULL, and no key repeats. Reads only."""
    names = [c['name'] for c in columns]
    if not isinstance(key, list) or not key or len(key) > MAX_KEY_COLUMNS or len(set(key)) != len(key) or any(not isinstance(k, str) for k in key):
        raise ResumeRefused('%s: choose one to %d columns that together identify a row, each once.' % (table, MAX_KEY_COLUMNS))
    for k in key:
        if k not in names:
            raise ResumeRefused('%s has no column %s.' % (table, k))
        kind = next(c['type'] for c in columns if c['name'] == k)
        if family(kind)[0] not in ('integer', 'decimal', 'text', 'date', 'time', 'timestamp') and 'uuid' not in str(kind).lower():
            raise ResumeRefused('%s.%s is of a kind that cannot be paged on. Choose another key.' % (table, k))
    cursor = source.cursor()
    try:
        cursor.execute('SELECT COUNT(*) FROM %s WHERE %s' % (source.table(table), ' OR '.join('%s IS NULL' % source.name(k) for k in key)))
        if int(cursor.fetchall()[0][0]):
            raise ResumeRefused('%s: a key column holds NULL in some rows. Choose a key that is always filled.' % table)
        cursor.execute('SELECT COUNT(*) FROM %s' % source.table(table))
        total = int(cursor.fetchall()[0][0])
        cursor.execute('SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s) d' % (', '.join(source.name(k) for k in key), source.table(table)))
        distinct = int(cursor.fetchall()[0][0])
    finally:
        source.release(cursor)
    if distinct != total:
        raise ResumeRefused('%s: the key repeats in %d row(s). Rows cannot be paged on a key that repeats without being skipped. Choose a key that is unique.' % (table, total - distinct))
    return list(key)


# -- the state of a transfer -----------------------------------------------------------------------------------------------------------------------------

def new_state(plans: Sequence[Mapping[str, Any]], keys: Mapping[str, list], totals: Mapping[str, int], before: Mapping[str, int], chunk: int) -> dict[str, Any]:
    if not isinstance(chunk, int) or isinstance(chunk, bool) or not 1 <= chunk <= CHUNK_MAX:
        raise ResumeRefused('A chunk is between 1 and %d rows.' % CHUNK_MAX)
    return {'chunk': chunk, 'created': [], 'tables': [{'table': p['table'], 'mode': p['mode'], 'key': keys[p['table']], 'columns': [{'name': c['name'], 'target': c['target'], 'type': c['type']} for c in p['columns']],
                                                         'before': int(before.get(p['table'], 0)), 'total': int(totals[p['table']]), 'rows': 0, 'last': None, 'state': 'pending', 'pending': None, 'error': None}
                                                        for p in plans]}


def status_of(state: Mapping[str, Any]) -> str:
    tables = state['tables']
    if any(t['state'] == 'unknown' for t in tables):
        return 'unknown'
    if all(t['state'] == 'done' for t in tables):
        return 'done'
    if any(t['state'] == 'failed' for t in tables):
        return 'failed'
    return 'in_progress'


def progress(state: Mapping[str, Any]) -> dict[str, Any]:
    done, total = sum(t['rows'] for t in state['tables']), sum(t['total'] for t in state['tables'])
    return {'rows': done, 'total': total, 'percent': 100 if not total else int(done * 100 / total), 'status': status_of(state),
            'tables': [{'table': t['table'], 'rows': t['rows'], 'total': t['total'], 'state': t['state'], 'error': t['error'], 'pending': t['pending']['rows'] if t['pending'] else None} for t in state['tables']]}


def step(source: CopyEndpoint, target: CopyEndpoint, s_engine: str, t_engine: str, state: dict, save: Callable[[dict], None], budget: float = BUDGET_DEFAULT,
         clock: Callable[[], float] = time.monotonic) -> dict:
    """Write chunks until the time is used or the transfer is done or stopped. ``save`` is called with the state **before** each commit (the chunk pending) and after it."""
    deadline = clock() + max(0.0, min(float(budget), BUDGET_MAX))
    for t in state['tables']:
        if t['state'] == 'done':
            continue
        if t['state'] == 'unknown':
            return state                                                         # nothing after an unknown chunk is written
        if t['pending']:                                                         # a previous call went away between marking a chunk and settling it
            t['state'], t['error'] = 'unknown', {'error_type': 'ChunkNotSettled', 'message': 'A chunk was being written when the previous call ended. Its outcome is not known.'}
            save(state)
            return state
        t['state'], t['error'] = 'running', None
        names = [c['name'] for c in t['columns']]
        groups = [family(c['type'])[0] for c in t['columns']]
        positions = [names.index(k) for k in t['key']]
        insert = 'INSERT INTO %s (%s) VALUES (%s)' % (target.table(t['table']), ', '.join(target.name(c['target']) for c in t['columns']), target.placeholders(len(names)))
        while True:
            sql, params = chunk_sql(s_engine, source, t['table'], names, t['key'], t['last'], state['chunk'])
            cursor = source.cursor()
            try:
                cursor.execute(sql, params)
                rows = cursor.fetchall()
            except Exception as error:  # noqa: BLE001
                t['state'], t['error'] = 'failed', {**_failure(error), 'stage': 'read'}
                save(state)
                return state
            finally:
                source.release(cursor)
            if not rows:
                got = _count(target, t['table']) - t['before']
                if got != t['rows']:
                    t['state'], t['error'] = 'failed', {'error_type': 'CountMismatch', 'message': '%s: the target holds %d new rows but %d were written.' % (t['table'], got, t['rows'])}
                else:
                    t['state'] = 'done'
                target.end('rollback')
                save(state)
                break
            after = [encode_key(rows[-1][i]) for i in positions]
            t['pending'] = {'rows': len(rows), 'last': after}
            save(state)                                                          # the intent is on record before the commit can happen
            cursor = target.cursor()
            try:
                cursor.executemany(insert, [tuple(bind(v, t_engine, g) for v, g in zip(row, groups)) for row in rows])
            except Exception as error:  # noqa: BLE001 - reported by class and code only: a driver's message can quote a value
                failure = _failure(error)
                target.release(cursor)
                try:
                    target.end('rollback')
                except Exception:  # noqa: BLE001
                    t['state'], t['error'] = 'unknown', {**failure, 'stage': 'rollback'}
                    save(state)
                    return state
                t['pending'], t['state'], t['error'] = None, 'failed', {**failure, 'stage': 'write'}
                save(state)
                return state
            target.release(cursor)
            try:
                inside = _count(target, t['table']) - t['before']
                if inside != t['rows'] + len(rows):
                    raise ResumeRefused('%s: the target has %d new rows in this chunk but %d were read.' % (t['table'], inside - t['rows'], len(rows)))
            except Exception as error:  # noqa: BLE001
                try:
                    target.end('rollback')
                except Exception:  # noqa: BLE001
                    t['state'], t['error'] = 'unknown', {'error_type': 'RollbackNotConfirmed', 'stage': 'rollback'}
                    save(state)
                    return state
                t['pending'], t['state'], t['error'] = None, 'failed', {'error_type': 'CountMismatch' if isinstance(error, ResumeRefused) else _failure(error)['error_type'], 'message': str(error)[:300] if isinstance(error, ResumeRefused) else '', 'stage': 'check'}
                save(state)
                return state
            try:
                target.end('commit')
            except Exception as error:  # noqa: BLE001 - a commit that did not answer may have happened
                t['state'], t['error'] = 'unknown', {**_failure(error), 'stage': 'commit'}
                save(state)
                return state
            t['rows'] += len(rows)
            t['last'], t['pending'] = after, None
            save(state)
            if clock() >= deadline:
                return state                                                     # the time is used: the next call carries on
        if t['state'] != 'done':
            return state
    return state


def evidence(target: CopyEndpoint, table: Mapping[str, Any]) -> dict[str, Any]:
    """What the target holds now, against the two possibilities for an unknown chunk."""
    now = _count(target, table['table']) - table['before']
    chunk = (table['pending'] or {}).get('rows', 0)
    return {'table': table['table'], 'target_rows': now, 'if_not_applied': table['rows'], 'if_applied': table['rows'] + chunk,
            'matches': 'applied' if chunk and now == table['rows'] + chunk else 'not_applied' if now == table['rows'] else None}


def settle(target: CopyEndpoint, state: dict, name: str, decision: str | None) -> dict[str, Any]:
    """Look at the target's row count for an unknown table and, if ``decision`` is given and the count agrees with it, settle the chunk. Returns the evidence."""
    table = next((t for t in state['tables'] if t['table'] == name), None)
    if table is None or table['state'] != 'unknown':
        raise ResumeRefused('That table has no unknown chunk to settle.')
    found = evidence(target, table)
    if decision is None:
        return found
    if decision not in ('applied', 'not_applied'):
        raise ResumeRefused('Say whether the chunk was applied or not applied.')
    if found['matches'] != decision:
        raise ResumeRefused('The target holds %d new rows; that is %s. Studio will not settle the chunk as %s. Nothing was changed.' % (
            found['target_rows'], {'applied': 'what a written chunk would leave', 'not_applied': 'what an unwritten chunk would leave', None: 'neither of the two possibilities (%d or %d)' % (found['if_not_applied'], found['if_applied'])}[found['matches']],
            decision.replace('_', ' ')))
    if decision == 'applied' and table['pending']:
        table['rows'] += table['pending']['rows']
        table['last'] = table['pending']['last']
    table['pending'], table['state'], table['error'] = None, 'running', None
    return {**found, 'settled': decision}
