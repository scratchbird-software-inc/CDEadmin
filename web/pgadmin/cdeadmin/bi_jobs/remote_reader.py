##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The remote reader: pulls a datasource's rows and catalog from a connection.

It speaks to the engine only through ``run(sql, params) -> {'columns': [...], 'rows': [...]}``, a callable the caller builds
over a session of the user's open connection (the workspace layer wraps the Data Studio session).  No credential and no
connection object ever reaches this module, so the same reader serves the datasource dialog (catalog, preview) and the cache
engine (refresh).
"""

from __future__ import annotations

from typing import Any, Callable, Iterator, Mapping

from . import catalog
from .errors import BIJobError
from .query import build_select

Run = Callable[[str, list], Mapping[str, Any]]
PREVIEW_ROWS = 5
MAX_PREVIEW_ROWS = 200
WINDOW = 5000                      # rows per query: the typed result boundary admits at most 10,000 records


def list_objects(run: Run, dialect: str) -> list[dict]:
    sql, params = catalog.objects_sql(dialect)
    return catalog.normalize_objects(run(sql, params)['rows'])


def describe_object(run: Run, dialect: str, schema: str, name: str) -> list[dict]:
    sql, params = catalog.columns_sql(dialect, schema, name)
    cols = catalog.normalize_columns(dialect, run(sql, params)['rows'])
    if not cols:
        raise BIJobError(f'{name} has no columns or does not exist')
    return cols


def split_name(qualified: str) -> tuple[str, str]:
    parts = [p for p in str(qualified).split('.') if p]
    return ('.'.join(parts[:-1]), parts[-1]) if len(parts) > 1 else ('', parts[0])


def preview(run: Run, ds: Mapping, dialect: str, *, limit: int = PREVIEW_ROWS, values: Mapping | None = None) -> dict:
    """The first rows of a datasource, read-only, for the dialog."""
    limit = max(1, min(int(limit), MAX_PREVIEW_ROWS))
    sql, params = build_select(ds, dialect, limit=limit, values=values)
    result = run(sql, params)
    return {'columns': list(result['columns']), 'rows': [list(r) for r in result['rows']][:limit], 'limit': limit}


class QueryReader:
    """``RemoteReader`` (see ``cache_engine``) over a ``run`` callable."""

    def __init__(self, run: Run, dialect: str, *, values: Mapping | None = None, window: int = WINDOW):
        self.run, self.dialect, self.values, self.window = run, dialect, dict(values or {}), int(window)

    def columns(self, ds: Mapping) -> list[dict]:
        obj = ds['object']
        if obj['kind'] == 'query':
            # The columns of a query are what it returns: ask for none of its rows and read the result's own description.
            sql, params = self._query_shape(ds)
            result = self.run(sql, params)
            names = list(result['columns'])
            types = list(result.get('types') or [])
            declared = {c['name']: c for c in ds.get('columns') or []}
            return [{'name': n, 'type': (declared.get(n) or {}).get('type') or (types[i] if i < len(types) else ''),
                     'hidden': False, 'redacted': False, 'nullable': True, 'primary_key': bool((declared.get(n) or {}).get('primary_key'))}
                    for i, n in enumerate(names)]
        if obj['kind'] == 'procedure':                       # no catalog columns for a procedure: use the declared list
            declared = [c for c in ds.get('columns') or [] if c.get('type')]
            if not declared:
                raise BIJobError('declare the output columns (name and type) of a procedure datasource')
            return [dict(c) for c in declared]
        schema, name = split_name(obj['name'])
        return describe_object(self.run, self.dialect, schema, name)

    def _query_shape(self, ds: Mapping) -> tuple[str, list]:
        """``SELECT * FROM (<query>) q WHERE 1 = 0``: no rows, but the result's column description."""
        from .query import quote
        written = ds['object'].get('written')
        if not written:
            raise BIJobError('a query datasource is written for its connection before it is read')
        return f'SELECT * FROM ({written[0]}) {quote(self.dialect, "q")} WHERE 1 = 0', list(written[1])

    def rows(self, ds: Mapping, *, columns: list[str], since: Any = None, limit: int | None = None) -> Iterator[dict]:
        """Every row, read in windows so a large table never exceeds what one result may hold.

        A window may come back with fewer rows than asked for when the result boundary cuts it short (a 5000-row window of a 300-row
        table returned 44), so a short window is not the end: the next one starts after the rows received, and an empty one ends it.
        """
        cache = ds.get('cache') or {}
        keys = list(cache.get('refresh', {}).get('key') or []) or [c['name'] for c in ds.get('columns') or [] if c.get('primary_key')]
        keys = [k for k in keys if k in columns] or None
        fetched = 0
        while True:
            want = self.window if not limit else min(self.window, limit - fetched)
            if want <= 0:
                return
            sql, params = build_select(ds, self.dialect, columns=columns, since=since, limit=want, offset=fetched,
                                       values=self.values, order_by=keys)
            rows = self.run(sql, params)['rows']
            for row in rows:
                yield dict(zip(columns, row))
            fetched += len(rows)
            if not rows:                    # only an empty page ends the table: a result may hold fewer rows than asked for (its own size limit)
                return
