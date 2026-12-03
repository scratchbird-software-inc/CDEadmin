##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local query of a joined datasource (docs/ANALYTICS_JOB_MODEL.md, "Joins across connections").

A join across connections runs in the local BI database over the cached copies, written in FirebirdSQL.  The text is produced here, in
one place, so the beta change to SBsql touches this module only.  Every identifier comes from the job's own datasource and column names
and is checked against the known schema of its table and quoted; no value is ever spliced into the text.
"""

from __future__ import annotations

from typing import Callable, Mapping, Sequence

from .errors import BIJobError
from .local_store import quote

_JOIN = {'inner': 'INNER JOIN', 'left': 'LEFT JOIN', 'right': 'RIGHT JOIN', 'full': 'FULL JOIN'}


def build_join_sql(derived: Mapping, schema_of: Callable[[str], Sequence[str]], table_of: Callable[[str], str], *,
                   readable: bool = False, limit: int | None = None) -> str:
    """The FirebirdSQL of a join definition.

    ``schema_of(source)`` lists the column names of an input and ``table_of(source)`` names its local table.  With ``readable`` the
    datasource names stand in for tables and aliases, which is the text the join builder shows.
    """
    base = derived['base']
    sources = [base] + [j['source'] for j in derived['joins']]
    alias = {s: (s if readable else f'S{i}') for i, s in enumerate(sources)}

    def column(side: Mapping) -> str:
        names = list(schema_of(side['source']))
        if side['column'] not in names:
            raise BIJobError(f'column {side["column"]} is not in datasource {side["source"]}', path=f'{side["source"]}.{side["column"]}')
        return f'{quote(alias[side["source"]])}.{quote(side["column"])}'

    select = ', '.join(f'{column(c)} AS {quote(c["as"])}' for c in derived['select'])
    sql = f'SELECT {select}\nFROM {quote(table_of(base))} {quote(alias[base])}'
    for j in derived['joins']:
        cond = ' AND '.join(f'{column(c["right"])} = {column(c["left"])}' for c in j['on'])
        sql += f'\n{_JOIN[j["type"]]} {quote(table_of(j["source"]))} {quote(alias[j["source"]])} ON {cond}'
    if limit:
        sql += f'\nFETCH FIRST {int(limit)} ROWS ONLY'
    return sql


def right_key_sql(join: Mapping, schema_of: Callable[[str], Sequence[str]], table_of: Callable[[str], str]) -> str:
    """Counts the key values of the joined (right) side that occur more than once: a join on them repeats rows of the left side."""
    names = list(schema_of(join['source']))
    keys = [c['right']['column'] for c in join['on']]
    for k in keys:
        if k not in names:
            raise BIJobError(f'column {k} is not in datasource {join["source"]}', path=f'{join["source"]}.{k}')
    cols = ', '.join(quote(k) for k in keys)
    return f'SELECT COUNT(*) FROM (SELECT {cols} FROM {quote(table_of(join["source"]))} GROUP BY {cols} HAVING COUNT(*) > 1)'
