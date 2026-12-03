##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Export of a job as a Metabase serialization bundle (docs/ANALYTICS_JOB_MODEL.md, alpha scope).

The ZIP holds the YAML files of Metabase's serialization export: ``databases/`` (databases, tables and fields, referenced by name),
and one collection with its ``cards/`` and ``dashboards/``.  Questions use the older query form with name-path field references, which
every Metabase version reads.  Identifiers are derived from the job, so exporting twice gives the same entity ids.  The bundle holds no
credentials: databases carry no ``details`` and must be configured in Metabase.  Whatever Metabase cannot say is listed in the report.
"""

from __future__ import annotations

import base64
import hashlib
import io
import re
import uuid
import zipfile
from typing import Any, Mapping

import yaml

from .import_common import Report
from .option_map import measure_name, metabase_settings

#: The job's display type to Metabase's ``display``; the second value is a note when the mapping is approximate.
DISPLAY = {'table': ('table', ''), 'pivot': ('pivot', ''), 'bar': ('bar', ''), 'line': ('line', ''), 'area': ('area', ''),
           'scatter': ('scatter', ''), 'pie': ('pie', ''), 'kpi': ('scalar', ''), 'metric': ('gauge', ''), 'funnel': ('funnel', ''),
           'histogram': ('bar', 'a histogram is drawn as a bar chart in Metabase')}
ENGINE = {'sqlite': 'sqlite', 'postgresql': 'postgres', 'mysql': 'mysql', 'mariadb': 'mysql', 'duckdb': 'duckdb', 'firebird': 'firebird'}
_NS = uuid.UUID('b3f0a0d2-7c1e-4f55-8a0b-6d3c9e5a1f77')


def _entity(job_id: str, kind: str, name: str) -> str:
    """A 21-character entity id (Metabase's NanoID length), stable for a job's item."""
    digest = hashlib.sha256(f'{_NS}:{job_id}:{kind}:{name}'.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode('ascii')[:21]


def _slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_') or 'item'


def _base_type(db_type: str) -> str:
    t = (db_type or '').upper()
    if 'BIGINT' in t:
        return 'type/BigInteger'
    if any(k in t for k in ('INT', 'SERIAL')):
        return 'type/Integer'
    if any(k in t for k in ('DOUBLE', 'FLOAT', 'REAL')):
        return 'type/Float'
    if any(k in t for k in ('DECIMAL', 'NUMERIC')):
        return 'type/Decimal'
    if 'BOOL' in t:
        return 'type/Boolean'
    if 'TIMESTAMP' in t or 'DATETIME' in t:
        return 'type/DateTime'
    if t == 'DATE':
        return 'type/Date'
    if t.startswith('TIME'):
        return 'type/Time'
    return 'type/Text'


def _table_of(ds: Mapping) -> tuple[str | None, str]:
    name = str((ds.get('object') or {}).get('name') or '')
    schema, _, table = name.rpartition('.')
    return (schema or None), table or name


def _field(path: list, **opts) -> list:
    return ['field', path, opts or None]


def _query(display: Mapping, table_path: list, db_name: str, columns: list, report: Report) -> tuple[str, dict, dict]:
    """The Metabase ``display``, ``dataset_query`` and ``visualization_settings`` of a display, in the older query form."""
    chart = display['chart_type']
    kind, approx = DISPLAY[chart]
    name = display['name']
    if approx:
        report.add('display', name, approx, 'info')
    query: dict[str, Any] = {'source-table': table_path}
    agg = display.get('aggregate') or {}
    mapping = display.get('mapping') or {}
    col = lambda c: _field(table_path + [c])      # noqa: E731
    if agg:
        func = agg['function']
        query['aggregation'] = [['count']] if func == 'count' else [[func, col(agg['value'])]]
        if agg.get('group_by'):
            if kind in ('scalar', 'gauge'):
                report.add('display', name, 'a single-value chart has no grouping in Metabase; the grouping was left out')
            else:
                query['breakout'] = [col(agg['group_by'])] + ([col(agg['series_by'])] if agg.get('series_by') else [])
    elif kind not in ('table', 'pivot'):
        if mapping.get('x') and mapping.get('y') and kind not in ('pie', 'scalar', 'gauge', 'funnel'):
            query['aggregation'] = [['sum', col(mapping['y'])]]
            query['breakout'] = [col(mapping['x'])]
            report.add('display', name, f'the column mapping became a sum of {mapping["y"]} per {mapping["x"]} (Metabase charts summarise)', 'info')
        else:
            kind = 'table'
            report.add('display', name, 'it draws the rows as they are; Metabase charts need a grouping and an aggregation, so it was exported as a table', 'info')
    if display.get('row_limit'):
        query['limit'] = int(display['row_limit'])
    options = display.get('options') or {}
    sort = options.get('sort')
    if sort:
        grouped = query.get('breakout')
        if sort.startswith('value') and query.get('aggregation'):
            query['order-by'] = [[sort.split('_')[1], ['aggregation', 0]]]
        elif sort.startswith('label') and grouped:
            query['order-by'] = [[sort.split('_')[1], grouped[0]]]
        else:
            report.add('display', name, 'its sort needs a grouping column and an aggregation, and has none, so it was not exported')
    if options.get('top_n'):
        query['limit'] = int(options['top_n'])              # with the sort above, the limit is the top N
    settings, notes = metabase_settings(options, (query.get('aggregation') or [[None]])[0][0], measure_name(agg), bool(agg.get('series_by')) and kind == 'bar')
    for note in notes:
        report.add('display', name, note)
    return kind, {'type': 'query', 'database': db_name, 'query': query}, settings


def export_job(job: Mapping) -> tuple[bytes, dict]:
    """Return ``(zip bytes, {report, counts, filename})`` for a job as returned by the service (never contains credentials)."""
    report = Report()
    job_id = job['job_id']
    connections = {c['connection_ref']: c for c in job.get('connections', [])}
    files: dict[str, Any] = {}
    sources: dict[str, dict] = {}
    seen_db: dict[str, str] = {}
    for ds in job.get('datasources', []):
        if ds.get('mode') in ('local', 'joined') or not ds.get('object'):
            report.add('datasource', ds['name'], ('a joined datasource is computed locally' if ds.get('mode') == 'joined' else 'a local (cache-only) datasource has no table in a database') + '; it was not exported', 'skipped')
            continue
        conn = connections.get(ds['connection_ref'], {})
        db_name = str(conn.get('label') or conn.get('database_name') or 'database')
        engine = ENGINE.get(str(conn.get('engine') or '').lower())
        if db_name not in seen_db:
            seen_db[db_name] = ds['connection_ref']
            files[f'databases/{_slug(db_name)}/{_slug(db_name)}.yaml'] = {
                'name': db_name, 'engine': engine or 'postgres', 'is_sample': False, 'is_full_sync': True, 'auto_run_queries': True,
                'serdes/meta': [{'id': db_name, 'model': 'Database'}]}
            report.add('database', db_name, 'no connection details are included; configure the database in Metabase', 'info')
            if engine in (None, 'firebird'):
                report.add('database', db_name, f'Metabase has no built-in driver for {conn.get("engine") or "this engine"}; the engine was set to {engine or "postgres"}')
        schema, table = _table_of(ds)
        table_path = [db_name, schema, table]
        base = f'databases/{_slug(db_name)}' + (f'/schemas/{_slug(schema)}' if schema else '') + f'/tables/{_slug(table)}'
        chain = [{'id': db_name, 'model': 'Database'}] + ([{'id': schema, 'model': 'Schema'}] if schema else []) + [{'id': table, 'model': 'Table'}]
        files[f'{base}/{_slug(table)}.yaml'] = {'name': table, 'display_name': table, 'db_id': db_name, 'schema': schema, 'active': True,
                                                'field_order': 'database', 'serdes/meta': chain}
        for i, c in enumerate(ds.get('columns') or []):
            files[f'{base}/fields/{_slug(c["name"])}.yaml'] = {
                'name': c['name'], 'display_name': c['name'], 'visibility_type': 'normal', 'table_id': table_path,
                'database_type': c.get('type') or 'TEXT', 'base_type': _base_type(c.get('type')), 'effective_type': _base_type(c.get('type')),
                'position': i, 'database_position': i, 'serdes/meta': chain + [{'id': c['name'], 'model': 'Field'}]}
        sources[ds['name']] = {'ds': ds, 'db': db_name, 'path': table_path, 'columns': {c['name'] for c in ds.get('columns') or []}}

    collection_id = _entity(job_id, 'collection', job['name'])
    cslug = _slug(job['name'])
    root = f'collections/{collection_id}_{cslug}'
    files[f'{root}/{collection_id}_{cslug}.yaml'] = {
        'name': job['name'], 'entity_id': collection_id, 'slug': cslug, 'description': job.get('description') or None, 'archived': False,
        'parent_id': None, 'serdes/meta': [{'id': collection_id, 'label': cslug, 'model': 'Collection'}]}

    cards: dict[str, dict] = {}
    for display in job.get('displays', []):
        name = display['name']
        source = sources.get(display['datasources'][0])
        if display['chart_type'] not in DISPLAY:
            report.add('display', name, f'display type "{display["chart_type"]}" has no Metabase equivalent; not exported', 'skipped')
            continue
        if source is None:
            report.add('display', name, 'its datasource was not exported; the display was not exported', 'skipped')
            continue
        kind, dq, settings = _query(display, source['path'], source['db'], list(source['columns']), report)
        eid = _entity(job_id, 'card', name)
        title = display.get('title') or name
        files[f'{root}/cards/{eid}_{_slug(title)}.yaml'] = {
            'name': title, 'description': display.get('description') or None, 'entity_id': eid, 'collection_id': collection_id,
            'display': kind, 'type': 'question', 'archived': False, 'parameters': [], 'parameter_mappings': [], 'dataset_query': dq,
            'visualization_settings': settings, 'serdes/meta': [{'id': eid, 'label': _slug(title), 'model': 'Card'}]}
        cards[name] = {'id': eid, 'source': source}
    if job.get('parameters'):
        report.add('job', job['name'], 'job parameters are not part of a Metabase export and were not exported')

    exported_boards = 0
    for board in job.get('dashboards', []):
        shown = [(n, cards[n]) for n in board['displays'] if n in cards]
        if len(shown) != len(board['displays']):
            report.add('dashboard', board['name'], f'{len(board["displays"]) - len(shown)} display(s) were not exported and are missing')
        if not shown:
            report.add('dashboard', board['name'], 'no display of this dashboard could be exported; dashboard not exported', 'skipped')
            continue
        per_row = max(1, min(int(board.get('columns') or 2), 4))
        width, height = 24 // per_row, 6
        params = []
        for f in board.get('filters', []):
            targets = [c for _, c in shown if f['column'] in c['source']['columns']]
            if not targets:
                report.add('dashboard', board['name'], f'filter "{f["column"]}" matches no exported table; not exported')
                continue
            label = f.get('label') or f['column']
            params.append({'id': str(uuid.uuid5(_NS, f'{job_id}:param:{board["name"]}:{f["column"]}')), 'name': label, 'slug': _slug(label),
                           'type': 'string/=', 'column': f['column']})
        dashcards = []
        for i, (display_name, card) in enumerate(shown):
            mappings = [{'card_id': card['id'], 'parameter_id': p['id'],
                         'target': ['dimension', ['field', card['source']['path'] + [p['column']], None]]}
                        for p in params if p['column'] in card['source']['columns']]
            dashcards.append({'entity_id': _entity(job_id, 'dashcard', f'{board["name"]}:{display_name}'), 'card_id': card['id'],
                              'row': (i // per_row) * height, 'col': (i % per_row) * width, 'size_x': width, 'size_y': height,
                              'inline_parameters': [], 'parameter_mappings': mappings, 'series': [], 'visualization_settings': {}})
        eid = _entity(job_id, 'dashboard', board['name'])
        title = board.get('title') or board['name']
        files[f'{root}/dashboards/{eid}_{_slug(title)}.yaml'] = {
            'name': title, 'description': None, 'entity_id': eid, 'collection_id': collection_id, 'archived': False, 'width': 'fixed',
            'parameters': [{k: v for k, v in p.items() if k != 'column'} for p in params], 'dashcards': dashcards, 'tabs': [],
            'serdes/meta': [{'id': eid, 'label': _slug(title), 'model': 'Dashboard'}]}
        exported_boards += 1

    root_dir = f'metabase_export_{_slug(job["name"])}'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for path, doc in sorted(files.items()):
            z.writestr(f'{root_dir}/{path}', yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    tables = sum(1 for p in files if p.startswith('databases/') and '/tables/' in p and '/fields/' not in p)
    return buf.getvalue(), {'report': report.items, 'filename': f'{root_dir}.zip',
                            'counts': {'datasets': tables, 'charts': len(cards), 'dashboards': exported_boards}}
