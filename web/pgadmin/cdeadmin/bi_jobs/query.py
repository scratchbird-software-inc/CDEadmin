##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read-only SELECT statements for a datasource, per engine, with bound parameters (docs/ANALYTICS_JOB_MODEL.md section 5).

The datasource definition is the shared structured form (object, columns, filter, sort, limit); this module turns it into
dialect SQL.  Names are quoted, never spliced as typed; every value is a bound parameter; the only statement produced is a
SELECT.  A datasource filter is ``{'all': [...]}`` or ``{'any': [...]}`` of conditions
``{'column', 'op', 'value'}`` or ``{'column', 'op', 'param'}`` with ops eq, ne, gt, gte, lt, lte, like, in, between,
is_null, not_null.
"""

from __future__ import annotations

from typing import Any, Mapping

from .errors import BIJobError

DIALECTS = ('postgresql', 'mysql', 'mariadb', 'firebird', 'sqlite', 'duckdb')
_QUOTE = {'mysql': '`', 'mariadb': '`'}
_MARKER = {'postgresql': '%s', 'mysql': '%s', 'mariadb': '%s', 'firebird': '?', 'sqlite': '?', 'duckdb': '?'}
_OPS = {'eq': '=', 'ne': '<>', 'gt': '>', 'gte': '>=', 'lt': '<', 'lte': '<=', 'like': 'LIKE'}
SELECTABLE_PROCEDURES = ('postgresql', 'firebird')


def quote(dialect: str, name: str) -> str:
    q = _QUOTE.get(dialect, '"')
    if not name or any(ch in name for ch in ('\x00', '\n', '\r', ';')) or q in name:
        raise BIJobError(f'unsafe name {name!r}')
    return q + name + q


def qualified(dialect: str, name: str) -> str:
    """``schema.table`` as separately quoted parts."""
    parts = [p for p in str(name).split('.') if p != '']
    if not parts:
        raise BIJobError('an object name is required')
    return '.'.join(quote(dialect, p) for p in parts)


def _condition(dialect, cond, params, values):
    col = quote(dialect, str(cond.get('column') or ''))
    op = cond.get('op')
    mark = _MARKER[dialect]
    if op in ('is_null', 'not_null'):
        return f'{col} IS {"NOT " if op == "not_null" else ""}NULL'
    value = cond.get('value')
    if 'param' in cond:
        name = cond['param']
        if name not in values:
            raise BIJobError(f'parameter {name} has no value')
        value = values[name]
    if op in _OPS:
        params.append(value)
        return f'{col} {_OPS[op]} {mark}'
    if op == 'in':
        items = list(value or [])
        if not items:
            return '1 = 0'
        params.extend(items)
        return f'{col} IN (' + ', '.join(mark for _ in items) + ')'
    if op == 'between':
        low, high = list(value or [None, None])[:2]
        params.extend([low, high])
        return f'{col} BETWEEN {mark} AND {mark}'
    raise BIJobError(f'unsupported filter operator {op!r}')


def _where(dialect, flt, params, values):
    if not flt:
        return ''
    if 'all' in flt or 'any' in flt:
        join = ' AND ' if 'all' in flt else ' OR '
        parts = [_where(dialect, c, params, values) if ('all' in c or 'any' in c) else _condition(dialect, c, params, values)
                 for c in (flt.get('all') or flt.get('any') or [])]
        parts = [p for p in parts if p]
        return '(' + join.join(parts) + ')' if len(parts) > 1 else (parts[0] if parts else '')
    return _condition(dialect, flt, params, values)


def build_select(ds: Mapping, dialect: str, *, columns: list[str] | None = None, since: Any = None, limit: int | None = None,
                 values: Mapping | None = None, offset: int | None = None, order_by: list[str] | None = None) -> tuple[str, list]:
    """The SELECT for a datasource: (sql, bound parameters in order).

    ``offset`` pages the result (with ``limit`` as the page size); a page needs a stable order, so ``order_by`` (key columns)
    is used when the datasource has no sort, and the first column otherwise.
    """
    if dialect not in DIALECTS:
        raise BIJobError(f'unsupported engine {dialect!r}')
    obj = ds.get('object') or {}
    if not obj:
        raise BIJobError('a local datasource has no remote object to query')
    values = dict(values or {})
    cols = columns or [c['name'] for c in ds.get('columns') or [] if not c.get('hidden') and not c.get('redacted')]
    select_list = ', '.join(quote(dialect, c) for c in cols) if cols else '*'
    params: list = []
    if obj['kind'] == 'query':
        # The query itself was written by the one generator (or is the author's read-only SQL) and arrives as text with its
        # bound values: ``written`` = (sql, params).  It is read as a derived table, so filter, sort and paging apply to it
        # like to a table.
        written = obj.get('written')
        if not written:
            raise BIJobError('a query datasource is written for its connection before it is read')
        params.extend(written[1])
        source = f'({written[0]}) {quote(dialect, "q")}'
    elif obj['kind'] == 'procedure':
        if dialect not in SELECTABLE_PROCEDURES:
            raise BIJobError(f'{dialect} has no selectable procedures; use a view or a table')
        args = []
        for p in ds.get('parameters') or []:
            name = p['name']
            if name in values:
                args.append(values[name])
            elif p.get('default') is not None:
                args.append(p['default'])
            else:
                raise BIJobError(f'procedure parameter {name} has no value')
        params.extend(args)
        source = f'{qualified(dialect, obj["name"])}(' + ', '.join(_MARKER[dialect] for _ in args) + ')'
    else:
        source = qualified(dialect, obj['name'])
    where = _where(dialect, ds.get('filter'), params, values)
    if since is not None and ds.get('cache', {}) and ds['cache']['refresh'].get('incremental_column'):
        incr = quote(dialect, ds['cache']['refresh']['incremental_column'])
        params.append(since)
        where = f'({where}) AND {incr} > {_MARKER[dialect]}' if where else f'{incr} > {_MARKER[dialect]}'
    order = ', '.join(f'{quote(dialect, s["column"])} {"DESC" if s["direction"] == "desc" else "ASC"}' for s in ds.get('sort') or [])
    if offset is not None and not order:
        order = ', '.join(quote(dialect, c) for c in order_by) if order_by else '1'
    cap = limit if limit is not None else ds.get('limit')
    sql = f'SELECT {"FIRST " + str(int(cap)) + " " if cap and dialect == "firebird" and offset is None else ""}{select_list} FROM {source}'
    if where:
        sql += f' WHERE {where}'
    if order:
        sql += f' ORDER BY {order}'
    if offset is not None:
        if dialect == 'firebird':
            sql += f' OFFSET {int(offset)} ROWS' + (f' FETCH NEXT {int(cap)} ROWS ONLY' if cap else '')
        else:
            sql += (f' LIMIT {int(cap)}' if cap else (' LIMIT -1' if dialect == 'sqlite' else ' LIMIT 18446744073709551615')) + f' OFFSET {int(offset)}'
    elif cap and dialect != 'firebird':
        sql += f' LIMIT {int(cap)}'
    return sql, params
