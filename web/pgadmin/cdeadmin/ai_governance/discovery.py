#########################################################################
#
# CDEadmin AI governance on the host: the Discovery index a model may search.
#
# The page has its own Discovery index for people; a model does not read that. The host keeps a small index of its own: the
# names and types of the tables and columns of the connectors, and nothing else, never a value. An administrator
# (``ai.admin``) refreshes it per connector. The host reads the connector's catalogue with ONE read-only statement chosen by
# dialect (``CATALOG_SQL``); a dialect with no statement is reported as not indexable, never guessed. The statement goes
# through the same query service as any other query, so every authorization check applies to it.
#
# A refresh is an event in the sealed log (``discovery.index``); the current index of a connector is its latest event.
# A model searches and describes only the entries of connectors the person may use (``visible``), and only the names.
#
#########################################################################

from __future__ import annotations

import re
from typing import Any, Callable

from .common import GovernanceError, platform_value
from .profiles import row_limit

KIND = 'discovery.index'
MAX_TABLES = 2000
MAX_COLUMNS = 200            # columns kept per table
MAX_HITS = 20
MAX_SHOWN_COLUMNS = 30       # columns listed in a search hit (a describe lists them all)

#: One read-only statement per dialect. Each returns rows of (schema, table, kind, column, type), and **every column has its own
#: alias**: a slice keys a row by column name, so two columns that share a name (``m.name`` and ``p.name``) would collapse.
CATALOG_SQL: dict[str, str] = {
    'postgresql': ("SELECT c.table_schema AS schema_name, c.table_name AS table_name, t.table_type AS table_kind, "
                   "c.column_name AS column_name, c.data_type AS data_type "
                   "FROM information_schema.columns c JOIN information_schema.tables t "
                   "ON t.table_schema = c.table_schema AND t.table_name = c.table_name "
                   "WHERE c.table_schema NOT IN ('pg_catalog', 'information_schema') "
                   "ORDER BY c.table_schema, c.table_name, c.ordinal_position"),
    'mysql': ("SELECT c.table_schema AS schema_name, c.table_name AS table_name, t.table_type AS table_kind, "
              "c.column_name AS column_name, c.data_type AS data_type "
              "FROM information_schema.columns c JOIN information_schema.tables t "
              "ON t.table_schema = c.table_schema AND t.table_name = c.table_name "
              "WHERE c.table_schema NOT IN ('mysql', 'sys', 'information_schema', 'performance_schema') "
              "ORDER BY c.table_schema, c.table_name, c.ordinal_position"),
    'sqlite': ("SELECT 'main' AS schema_name, m.name AS table_name, m.type AS table_kind, p.name AS column_name, "
               "p.type AS data_type FROM sqlite_master m, pragma_table_info(m.name) p "
               "WHERE m.type IN ('table', 'view') AND m.name NOT LIKE 'sqlite_%' ORDER BY m.name, p.cid"),
    'firebird': ("SELECT '' AS schema_name, TRIM(rf.RDB$RELATION_NAME) AS table_name, "
                 "CASE WHEN r.RDB$VIEW_BLR IS NULL THEN 'table' ELSE 'view' END AS table_kind, "
                 "TRIM(rf.RDB$FIELD_NAME) AS column_name, TRIM(rf.RDB$FIELD_SOURCE) AS data_type FROM RDB$RELATION_FIELDS rf "
                 "JOIN RDB$RELATIONS r ON r.RDB$RELATION_NAME = rf.RDB$RELATION_NAME "
                 "WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0 ORDER BY rf.RDB$RELATION_NAME, rf.RDB$FIELD_POSITION"),
}
#: Dialect ids (as a connector names them) that share a statement.
DIALECT_FAMILY = {'postgresql': 'postgresql', 'postgres': 'postgresql', 'cockroachdb': 'postgresql',
                  'yugabytedb': 'postgresql', 'mysql': 'mysql', 'mariadb': 'mysql', 'tidb': 'mysql', 'dolt': 'mysql',
                  'vitess': 'mysql', 'sqlite': 'sqlite', 'firebird': 'firebird'}


def catalog_sql(dialect_id: str) -> str:
    base = str(dialect_id or '').lower().replace('-sql', '')
    family = DIALECT_FAMILY.get(base)
    if family is None:
        raise GovernanceError('The host cannot index the catalogue of dialect %s.' % (dialect_id or 'unknown'))
    return CATALOG_SQL[family]


def entries_from_rows(rows) -> tuple[list[dict[str, Any]], bool]:
    """Group catalogue rows (schema, table, kind, column, type) into entries; the second value says whether a limit cut it."""
    tables: dict[tuple[str, str], dict[str, Any]] = {}
    cut = False
    for row in rows:
        if isinstance(row, dict):                      # a slice gives records keyed by the result's column names
            row = list(row.values())
        if not isinstance(row, (list, tuple)) or len(row) < 5:
            raise GovernanceError('A catalogue row has the wrong shape.')
        schema, name, kind, column, data_type = (str(item if item is not None else '') for item in row[:5])
        key = (schema, name)
        entry = tables.get(key)
        if entry is None:
            if len(tables) >= MAX_TABLES:
                cut = True
                continue
            entry = tables[key] = {'schema': schema, 'name': name, 'kind': 'view' if 'view' in kind.lower() else 'table',
                                   'columns': []}
        if len(entry['columns']) >= MAX_COLUMNS:
            cut = True
            continue
        entry['columns'].append({'name': column, 'type': data_type})
    return list(tables.values()), cut


def _words(text: str) -> list[str]:
    return [word for word in re.split(r'[^0-9a-z]+', str(text).lower()) if word]


class DiscoveryIndex:
    def __init__(self, events):
        self._events = events

    def store(self, project: str, user_id, connector_id: str, dialect_id: str, rows, *, truncated=False) -> dict[str, Any]:
        project = platform_value(project, 'AI discovery project', 256)
        connector = platform_value(connector_id, 'AI discovery connector', 256)
        entries, cut = entries_from_rows(rows)
        self._events.append(KIND, user_id, subject_id=project, ref_id=connector, payload={
            'connectorId': connector, 'dialectId': str(dialect_id or ''), 'entries': entries,
            'truncated': bool(cut or truncated)})
        return {'projectKey': project, 'connectorId': connector, 'tables': len(entries), 'truncated': bool(cut or truncated)}

    def _current(self, project: str) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for record in self._events.by_subject(str(project), KIND):
            latest[record['ref_id']] = record['payload']
        return latest

    def status(self, project: str) -> list[dict[str, Any]]:
        return [{'connectorId': key, 'dialectId': value['dialectId'], 'tables': len(value['entries']),
                 'truncated': value['truncated']} for key, value in sorted(self._current(project).items())]

    def search(self, project: str, text: str, *, visible: Callable[[str], bool], limit: int = MAX_HITS) -> dict[str, Any]:
        words = _words(text)
        if not words:
            raise GovernanceError('A Discovery search needs some text.')
        limit = max(1, min(int(limit), MAX_HITS))
        hits = []
        for connector, index in self._current(project).items():
            if not visible(connector):
                continue
            for entry in index['entries']:
                name_words = set(_words(entry['name'] + ' ' + entry['schema']))
                score, matched = 0, []
                for word in words:
                    if word in name_words:
                        score += 3
                    elif any(word in part for part in name_words):
                        score += 2
                for column in entry['columns']:
                    column_words = _words(column['name'])
                    if any(word in column_words or any(word in part for part in column_words) for word in words):
                        score += 1
                        matched.append(column['name'])
                if score:
                    hits.append((score, connector, entry, matched))
        hits.sort(key=lambda item: (-item[0], item[1], item[2]['schema'], item[2]['name']))
        return {'schema': 'cdeadmin.ai-discovery-search.v1', 'query': str(text)[:200], 'total': len(hits), 'hits': [
            {'connectorId': connector, 'schema': entry['schema'], 'name': entry['name'], 'kind': entry['kind'],
             'score': score, 'matchedColumns': matched[:MAX_SHOWN_COLUMNS],
             'columns': [column['name'] for column in entry['columns'][:MAX_SHOWN_COLUMNS]]}
            for score, connector, entry, matched in hits[:limit]]}

    def describe(self, project: str, connector_id: str, name: str, *, visible: Callable[[str], bool],
                 schema: str | None = None) -> dict[str, Any]:
        index = self._current(project).get(str(connector_id))
        if index is None or not visible(str(connector_id)):                    # the same answer for both
            raise GovernanceError('No indexed table %s.' % name)
        found = [entry for entry in index['entries'] if entry['name'].lower() == str(name).lower()
                 and (schema is None or entry['schema'].lower() == str(schema).lower())]
        if len(found) != 1:
            raise GovernanceError('No indexed table %s.' % name if not found else
                                  'Several tables are named %s; name the schema.' % name)
        return {'schema': 'cdeadmin.ai-discovery-entry.v1', 'connectorId': str(connector_id), **found[0],
                'truncated': index['truncated']}


def refresh(index: DiscoveryIndex, *, queries, handles, project: str, user_id, connector_id: str, dialect_id: str,
            environment: str, context: dict[str, Any], page: int = 500) -> dict[str, Any]:
    """Read one connector's catalogue through the query service (every authorization check applies) and store it.

    The statement is ours, never the caller's. The rows are read back from the result handle the query made and the handle
    is revoked. A result the provider cut at the budget's row limit is stored as truncated."""
    source = catalog_sql(dialect_id)
    query_id = 'discovery-%s' % connector_id
    review = queries.compile({'queryId': query_id, 'connectorId': connector_id, 'dialectId': dialect_id, 'source': source,
                              'requestedResourceRefs': [], 'accessSurfaceRefs': [], 'requestExplain': False,
                              'estimatedBudget': {}, 'environment': environment}, context)
    if review['queryClassification'] != 'read_only':
        raise GovernanceError('The catalogue statement was not classified as a read.')
    done = queries.execute(user_id, query_id, context)
    handle = done.get('resultHandle')
    if done.get('kind') != 'result_handle' or not isinstance(handle, dict):
        raise GovernanceError('The catalogue read did not return a result.')
    try:
        rows, offset, total = [], 0, handle.get('rowCount') or 0
        while offset < total:
            cut = handles.slice(handle['handleId'], user_id, offset=offset, limit=page)
            rows.extend(cut['values'])
            offset += page
        limit = row_limit(context.get('budgetPolicy') or {}, context.get('dataPolicy') or {})
        return index.store(project, user_id, connector_id, dialect_id, rows, truncated=bool(limit and total >= limit))
    finally:
        try:
            handles.revoke(handle['handleId'], user_id)
        except GovernanceError:
            pass
