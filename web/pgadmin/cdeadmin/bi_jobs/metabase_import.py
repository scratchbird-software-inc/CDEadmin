##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Import of Metabase questions and dashboards into a job (docs/ANALYTICS_JOB_MODEL.md, alpha scope).

Two inputs are read, both clean-room from the documented file shapes:

* a **serialization export** ZIP (YAML: ``collections/``, ``databases/<db>/schemas/<schema>/tables/<table>/fields/``), in which
  tables and fields are referenced by name, and
* **API JSON** (``/api/card``, ``/api/dashboard`` and optionally ``/api/database/<id>/metadata``), in which they are referenced by
  number and resolved through the metadata document.

Both the staged ("pMBQL") and the older ("legacy MBQL") query forms are read.  Questions over one table with at most one grouping and one
aggregation become displays over a cached datasource; dashboards keep card order, row layout and equality filters.  Native SQL
questions, questions built on other questions, joins, filters, custom columns and everything else are listed in a loss report; nothing is
dropped silently, and database connection details are never read.
"""

from __future__ import annotations

import json
import posixpath
from typing import Any, Mapping

from .datasource import normalize_datasource
from .display import normalize_dashboard, normalize_display
from .errors import BIJobError
from .option_map import measure_name, metabase_options
from .import_common import IDENT, MAX_TOTAL_BYTES, NAME, Report, clean_name, load_yaml, safe_zip

#: Metabase ``display`` to the job's display type; the second value is a note when the mapping is approximate.
DISPLAY = {
    'table': ('table', ''), 'object': ('table', ''), 'pivot': ('pivot', ''), 'bar': ('bar', ''), 'row': ('bar', 'drawn as a bar chart'),
    'line': ('line', ''), 'area': ('area', ''), 'scatter': ('scatter', ''), 'pie': ('pie', ''), 'scalar': ('kpi', ''),
    'smartscalar': ('kpi', 'the comparison with the previous period is not imported'), 'gauge': ('metric', ''),
    'progress': ('metric', ''), 'funnel': ('funnel', ''), 'combo': ('bar', 'drawn as a bar chart'), 'waterfall': ('bar', 'drawn as a bar chart'),
}
_AGG = {'count': 'count', 'sum': 'sum', 'avg': 'avg', 'min': 'min', 'max': 'max'}
_EQUALITY = {'string/=', 'number/=', 'id', 'category', 'location/city', 'location/state', 'location/zip_code', 'location/country'}


class Meta:
    """Names of tables and fields, from the serialization files or an API metadata document."""

    def __init__(self):
        self.tables_by_id: dict[Any, tuple] = {}
        self.fields_by_id: dict[Any, tuple] = {}
        self.fields_by_table: dict[tuple, list] = {}
        self.databases: list[str] = []

    def add_table(self, key: tuple, columns: list) -> None:
        self.fields_by_table.setdefault(key, [])
        have = {c['name'] for c in self.fields_by_table[key]}
        self.fields_by_table[key] += [c for c in columns if c['name'] not in have]

    def table(self, ref: Any) -> tuple | None:
        if isinstance(ref, (list, tuple)) and len(ref) in (2, 3):
            return (ref[0], None, ref[1]) if len(ref) == 2 else tuple(ref)
        return self.tables_by_id.get(ref)

    def field(self, ref: Any) -> tuple[tuple | None, str] | None:
        if isinstance(ref, (list, tuple)) and len(ref) >= 3:
            return self.table(list(ref[:-1])), str(ref[-1])
        return self.fields_by_id.get(ref)


def read_bundle(data: bytes) -> dict:
    """Read a serialization ZIP or API JSON into ``{cards, dashboards, meta, skipped}``.  Raises ``BIJobError`` for anything unsafe."""
    out: dict[str, Any] = {'cards': [], 'dashboards': [], 'meta': Meta(), 'skipped': []}
    head = data.lstrip()[:1]
    if head in (b'{', b'['):
        _read_json(data, out)
    else:
        _read_zip(data, out)
    if not out['cards'] and not out['dashboards']:
        raise BIJobError('no Metabase questions or dashboards were found in the file', path='bundle')
    return out


def _read_zip(data: bytes, out: dict) -> None:
    archive, names = safe_zip(data)
    meta: Meta = out['meta']
    seen_db = set()
    for path in sorted(names):
        if not path.endswith(('.yaml', '.yml')):
            continue
        doc = load_yaml(archive, names, path)
        if not isinstance(doc, Mapping):
            continue
        rel = path
        parts = path.split('/')
        if 'databases' in parts:
            at = parts.index('databases')
            if len(parts) > at + 1:
                seen_db.add(parts[at + 1])
            table_id = doc.get('table_id')
            if '/fields/' in f'/{path}' and isinstance(table_id, list) and doc.get('name'):
                key = tuple(table_id) if len(table_id) == 3 else (table_id[0], None, table_id[-1])
                meta.add_table(key, [{'name': str(doc['name']), 'type': str(doc.get('database_type') or doc.get('base_type') or ''),
                                      'position': doc.get('database_position', doc.get('position', 0))}])
            continue
        if 'dataset_query' in doc:
            out['cards'].append(dict(doc, _file=rel))
        elif 'dashcards' in doc:
            out['dashboards'].append(dict(doc, _file=rel))
        else:
            out['skipped'].append(posixpath.basename(path))
    meta.databases = sorted(seen_db)


def _read_json(data: bytes, out: dict) -> None:
    if len(data) > MAX_TOTAL_BYTES:
        raise BIJobError('the file is too large to import', path='bundle')
    try:
        doc = json.loads(data.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise BIJobError('the file is not valid JSON', path='bundle')
    meta: Meta = out['meta']
    items = doc if isinstance(doc, list) else [doc]
    stack = []
    for item in items:
        if isinstance(item, Mapping) and any(k in item for k in ('cards', 'dashboards', 'metadata')) and 'dataset_query' not in item:
            stack += (item.get('cards') or []) + (item.get('dashboards') or [])
            stack += item['metadata'] if isinstance(item.get('metadata'), list) else [item['metadata']] if item.get('metadata') else []
        else:
            stack.append(item)
    cards = {}
    for item in stack:
        if not isinstance(item, Mapping):
            continue
        if 'tables' in item:
            _add_api_metadata(item, meta)
        elif 'dashcards' in item or 'ordered_cards' in item:
            out['dashboards'].append(dict(item, dashcards=item.get('dashcards') or item.get('ordered_cards') or []))
        elif 'dataset_query' in item:
            cards.setdefault(item.get('id', len(cards)), item)
        else:
            out['skipped'].append(str(item.get('name') or 'item'))
    for board in out['dashboards']:                       # cards embedded in dashboard cards
        for dc in board['dashcards']:
            card = dc.get('card')
            if isinstance(card, Mapping) and 'dataset_query' in card:
                cards.setdefault(card.get('id', f'dc{len(cards)}'), card)
    out['cards'] = list(cards.values())


def _add_api_metadata(doc: Mapping, meta: Meta) -> None:
    db = str(doc.get('name') or doc.get('id') or 'database')
    meta.databases.append(db)
    for table in doc.get('tables') or []:
        key = (db, table.get('schema') or None, str(table.get('name')))
        meta.tables_by_id[table.get('id')] = key
        columns = []
        for f in table.get('fields') or []:
            meta.fields_by_id[f.get('id')] = (key, str(f.get('name')))
            columns.append({'name': str(f.get('name')), 'type': str(f.get('database_type') or f.get('base_type') or ''),
                            'position': f.get('database_position', f.get('position', 0))})
        meta.add_table(key, columns)


def _fieldref(expr: Any) -> tuple[Any, Mapping] | None:
    """A field reference in either query form as ``(reference, options)``; ``None`` when it is not a plain field."""
    if isinstance(expr, list) and len(expr) >= 2 and expr[0] == 'field':
        if isinstance(expr[1], Mapping):
            return (expr[2] if len(expr) > 2 else None), expr[1]
        return expr[1], (expr[2] if len(expr) > 2 and isinstance(expr[2], Mapping) else {})
    return None


def _aggregation(entry: Any) -> tuple[str, Any] | None:
    """An aggregation in either form as ``(operator, field expression or None)``."""
    if isinstance(entry, list) and entry and entry[0] == 'aggregation-options':
        return _aggregation(entry[1] if len(entry) > 1 else None)
    if not isinstance(entry, list) or not entry or not isinstance(entry[0], str):
        return None
    args = [a for a in entry[1:] if not isinstance(a, Mapping)]
    return entry[0], (args[0] if args else None)


def parse_query(card: Mapping) -> dict:
    """Normalise a card's query: ``{kind, reason, table, aggs, breakouts, notes}``; ``kind`` is ``mbql``, ``native`` or ``unsupported``."""
    dq = card.get('dataset_query') or {}
    if not isinstance(dq, Mapping):
        return {'kind': 'unsupported', 'reason': 'the question has no readable query'}
    if 'stages' in dq:
        stages = dq.get('stages') or []
        if len(stages) != 1:
            return {'kind': 'unsupported', 'reason': 'the question has several query stages'}
        stage = stages[0]
        if 'native' in stage:
            return {'kind': 'native'}
        filters = stage.get('filters')
    elif dq.get('type') == 'native' or 'native' in dq:
        return {'kind': 'native'}
    elif isinstance(dq.get('query'), Mapping):
        stage = dq['query']
        filters = stage.get('filter')
        if stage.get('source-query'):
            return {'kind': 'unsupported', 'reason': 'the question is built on a nested query'}
    else:
        return {'kind': 'unsupported', 'reason': 'the question has no readable query'}
    if stage.get('source-card') or str(stage.get('source-table', '')).startswith('card__'):
        return {'kind': 'unsupported', 'reason': 'the question is built on another question or model'}
    notes = []
    if filters:
        notes.append('question filters were not imported')
    if stage.get('joins'):
        notes.append('joins were not imported; the display uses the first table only')
    if stage.get('expressions'):
        notes.append('custom columns were not imported')
    return {'kind': 'mbql', 'table_ref': stage.get('source-table'), 'aggs': stage.get('aggregation') or [],
            'breakouts': stage.get('breakout') or [], 'limit': stage.get('limit'), 'order_by': stage.get('order-by') or [], 'notes': notes}


def _sort_of(order_by: list, category: str | None, meta: Meta) -> tuple[str | None, str | None]:
    """The display sort of a question's first ``order-by`` (by its aggregation, or by its grouping column) and a note for what was not carried."""
    if not order_by:
        return None, None
    entry = order_by[0]
    if not isinstance(entry, list) or len(entry) < 2 or entry[0] not in ('asc', 'desc'):
        return None, 'the sorting could not be read and was not imported'
    expr = entry[-1]
    extra = ' (only the first sort is carried)' if len(order_by) > 1 else ''
    if isinstance(expr, list) and expr and expr[0] == 'aggregation':
        return f'value_{entry[0]}', extra and f'additional sorting was not imported{extra}'
    ref = _fieldref(expr)
    resolved = meta.field(ref[0]) if ref else None
    if resolved is not None and category is not None and resolved[1] == category:
        return f'label_{entry[0]}', extra and f'additional sorting was not imported{extra}'
    return None, f'sorting by {resolved[1] if resolved else "a column"} was not imported'


def _display_for(card: Mapping, query: dict, meta: Meta, label: str, report: Report) -> dict | None:
    """The aggregate, grouping and chart type of one MBQL question; ``None`` (reported) when it cannot become a display."""
    kind = str(card.get('display') or 'table')
    if kind not in DISPLAY:
        report.add('question', label, f'chart type "{kind}" is not supported; question not imported', 'skipped')
        return None
    chart, approx = DISPLAY[kind]
    if approx:
        report.add('question', label, approx, 'info')
    table = meta.table(query['table_ref'])
    if table is None:
        report.add('question', label, 'its table could not be found in the file (add the database metadata JSON); question not imported', 'skipped')
        return None
    out: dict[str, Any] = {'table': table, 'chart_type': chart, 'columns': []}
    aggs = [a for a in (_aggregation(e) for e in query['aggs']) if a]
    if len(aggs) != len(query['aggs']):
        report.add('question', label, 'an aggregation could not be read and was not imported')
    breakouts = []
    for expr in query['breakouts']:
        ref = _fieldref(expr)
        resolved = meta.field(ref[0]) if ref else None
        if resolved is None:
            report.add('question', label, 'a grouping column could not be resolved and was not imported')
            continue
        if ref[1].get('temporal-unit') or ref[1].get('binning'):
            report.add('question', label, f'date or number bucketing on {resolved[1]} was not imported; the raw column is used')
        breakouts.append(resolved[1])
    out['columns'] += breakouts
    if aggs:
        op, expr = aggs[0]
        resolved = meta.field(_fieldref(expr)[0]) if expr is not None and _fieldref(expr) else None
        if op not in _AGG or (op != 'count' and resolved is None):
            report.add('question', label, f'aggregation "{op}" is not supported; the display draws the rows as they are')
        else:
            out['aggregate'] = {**({'group_by': breakouts[0]} if breakouts else {}), 'function': _AGG[op],
                                **({'value': resolved[1]} if resolved and op != 'count' else {})}
            if resolved:
                out['columns'].append(resolved[1])
        if len(aggs) > 1:
            report.add('question', label, f'{len(aggs) - 1} additional aggregation(s) not imported')
    rest = breakouts[1:]
    if rest and out.get('aggregate') and out['chart_type'] in ('bar', 'line', 'area') and out['aggregate'].get('group_by'):
        out['aggregate']['series_by'] = rest[0]                      # the second breakout splits each category into series
        rest = rest[1:]
    if rest:
        report.add('question', label, f'additional grouping columns not imported: {", ".join(rest[:3])}')
    for note in query['notes']:
        report.add('question', label, note)
    if card.get('parameters'):
        report.add('question', label, 'question parameters were not imported')
    settings = card.get('visualization_settings') or {}
    agg_name = out.get('aggregate', {}).get('function')
    options, option_notes, used = metabase_options(settings, kind, agg_name, measure_name(out.get('aggregate')), bool((out.get('aggregate') or {}).get('series_by')))
    sort, sort_note = _sort_of(query.get('order_by') or [], breakouts[0] if breakouts else None, meta)
    for note in option_notes + ([sort_note] if sort_note else []):
        report.add('question', label, note)
    if sort:
        options['sort'] = sort
    if query.get('limit') and sort and sort.startswith('value') and out.get('aggregate'):
        options['top_n'] = min(int(query['limit']), 500)               # sorted by the aggregation, a limit is the top N of the groups
    elif query.get('limit'):
        out['row_limit'] = int(query['limit'])
    if options:
        out['options'] = options
    left = [k for k in settings if k not in used]
    if left:
        report.add('question', label, f'{len(left)} chart option(s) were not imported', 'info')
    return out


def _datasource(table: tuple, wanted: list, meta: Meta, connection_ref: str, taken: set, report: Report) -> dict | None:
    db, schema, name = table
    known = sorted(meta.fields_by_table.get(table, []), key=lambda c: (c.get('position') or 0))
    columns, dropped = [], []
    for c in known or [{'name': n, 'type': ''} for n in dict.fromkeys(wanted)]:
        (columns if IDENT.match(c['name']) else dropped).append({'name': c['name'], 'type': c.get('type', '')} if IDENT.match(c['name']) else c['name'])
    if dropped:
        report.add('table', name, f'columns with names the job model cannot hold were left out: {", ".join(dropped[:8])}')
    if not known:
        report.add('table', name, 'its columns were not in the file; only the columns the questions use are listed, so check the datasource', 'info')
    raw = {'name': clean_name(name, 'datasource', taken, IDENT, False), 'mode': 'cached', 'connection_ref': connection_ref,
           'object': {'kind': 'table', 'name': f'{schema}.{name}' if schema else str(name)}, 'columns': columns}
    try:
        return normalize_datasource(raw)
    except BIJobError as exc:
        report.add('table', name, f'not imported: {exc}', 'skipped')
        return None


def plan_import(bundle: Mapping, connection_ref: str, existing: Mapping | None = None) -> dict:
    """Map a read bundle to ``{datasources, displays, dashboards, report}``; nothing is applied."""
    existing = existing or {}
    meta: Meta = bundle['meta']
    report = Report()
    for name in meta.databases:
        report.add('database', name, 'connection details are not imported; the datasources use the connection you chose', 'info')
    if bundle['skipped']:
        report.add('file', f'{len(bundle["skipped"])} other item(s)', 'collections, documents and other items are not imported', 'info')
    taken_ds = {n.lower() for n in existing.get('datasources', [])}
    taken_display = {n.lower() for n in existing.get('displays', [])}
    taken_board = {n.lower() for n in existing.get('dashboards', [])}

    drafts: list[tuple[Mapping, dict, str]] = []
    for card in bundle['cards']:
        label = str(card.get('name') or card.get('_file') or card.get('id'))
        if card.get('type') in ('model', 'metric'):
            report.add('question', label, f'{card["type"]}s are not imported', 'skipped')
            continue
        query = parse_query(card)
        if query['kind'] == 'native':
            report.add('question', label, 'native SQL question not imported; a datasource is a table, view or procedure', 'skipped')
        elif query['kind'] == 'unsupported':
            report.add('question', label, f'{query["reason"]}; question not imported', 'skipped')
        else:
            made = _display_for(card, query, meta, label, report)
            if made:
                drafts.append((card, made, label))

    wanted: dict[tuple, list] = {}
    for _, made, _ in drafts:
        wanted.setdefault(made['table'], []).extend(made['columns'])
    sources: dict[tuple, dict] = {}
    for table, columns in wanted.items():
        ds = _datasource(table, columns, meta, connection_ref, taken_ds, report)
        if ds:
            sources[table] = ds

    displays: dict[Any, dict] = {}
    for card, made, label in drafts:
        source = sources.get(made['table'])
        if source is None:
            report.add('question', label, 'its table was not imported; question not imported', 'skipped')
            continue
        if made.get('aggregate') and any(made['aggregate'].get(k) and made['aggregate'][k] not in {c['name'] for c in source['columns']}
                                         for k in ('group_by', 'series_by', 'value')):
            report.add('question', label, 'a column used for grouping is not a column of the datasource; grouping not imported')
            made.pop('aggregate')
        raw = {'name': clean_name(label, 'display', taken_display, NAME, True), 'title': label, 'chart_type': made['chart_type'],
               'datasources': [source['name']], **({'aggregate': made['aggregate']} if made.get('aggregate') else {}),
               **({'row_limit': made['row_limit']} if made.get('row_limit') else {}),
               **({'options': made['options']} if made.get('options') else {}),
               **({'description': str(card['description'])} if card.get('description') else {})}
        try:
            shown = normalize_display(raw, [source['name']])
        except BIJobError as exc:
            report.add('question', label, f'not imported: {exc}', 'skipped')
            continue
        shown['_columns'] = {c['name'] for c in source['columns']}
        for key in (card.get('entity_id'), card.get('id')):
            if key is not None:
                displays[key] = shown

    dashboards = []
    for board in bundle['dashboards']:
        label = str(board.get('name') or board.get('_file') or board.get('id'))
        tabs = board.get('tabs') or []
        tab_order = {t.get('entity_id', t.get('id')): t.get('position', i) for i, t in enumerate(tabs)}

        def tab_rank(dc):
            tab = dc.get('dashboard_tab_id')
            return tab_order.get(tab[-1] if isinstance(tab, list) and tab else tab, 0)

        cards = sorted(board['dashcards'], key=lambda dc: (tab_rank(dc), dc.get('row', 0), dc.get('col', 0)))
        shown, rows, virtual, missing = [], {}, 0, 0
        used_columns: set = set()
        for dc in cards:
            key = dc.get('card_id') if dc.get('card_id') is not None else (dc.get('card') or {}).get('id')
            if key is None:
                virtual += 1
                continue
            display = displays.get(key)
            if display is None:
                missing += 1
                continue
            if display['name'] not in shown:
                shown.append(display['name'])
                rows[(tab_rank(dc), dc.get('row', 0))] = rows.get((tab_rank(dc), dc.get('row', 0)), 0) + 1
                used_columns |= display['_columns']
        if virtual:
            report.add('dashboard', label, f'{virtual} text, heading or link card(s) are not imported')
        if missing:
            report.add('dashboard', label, f'{missing} question(s) were not imported and are missing from the dashboard')
        if len(tabs) > 1:
            report.add('dashboard', label, 'tabs are flattened into one page')
        if not shown:
            report.add('dashboard', label, 'no question of this dashboard could be imported; dashboard not imported', 'skipped')
            continue
        filters = []
        for param in board.get('parameters') or []:
            column = None
            if param.get('type') in _EQUALITY:
                for dc in board['dashcards']:
                    for pm in dc.get('parameter_mappings') or []:
                        target = pm.get('target') or []
                        ref = _fieldref(target[1]) if pm.get('parameter_id') == param.get('id') and len(target) > 1 and target[0] == 'dimension' else None
                        resolved = meta.field(ref[0]) if ref else None
                        if resolved and resolved[1] in used_columns and column is None:
                            column = resolved[1]
            if column and column not in [f['column'] for f in filters]:
                filters.append({'column': column, 'label': str(param.get('name') or column)})
            else:
                report.add('dashboard', label, f'filter "{param.get("name") or param.get("id")}" ({param.get("type")}) was not imported')
        try:
            dashboards.append(normalize_dashboard({
                'name': clean_name(label, 'dashboard', taken_board, NAME, True), 'title': label, 'displays': shown,
                'columns': max(1, min(max(rows.values() or [1]), 4)), 'filters': filters}, shown))
        except BIJobError as exc:
            report.add('dashboard', label, f'not imported: {exc}', 'skipped')
    unique = {id(d): d for d in displays.values()}.values()
    for d in unique:
        d.pop('_columns', None)
    return {'datasources': list(sources.values()), 'displays': list(unique), 'dashboards': dashboards, 'report': report.items}
