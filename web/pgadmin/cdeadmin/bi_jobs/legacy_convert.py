##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Conversion of the earlier BI questions and dashboards into a job (docs/ANALYTICS_JOB_MODEL.md, "Existing content").

The first-pass BI module kept questions and dashboards as separate designs.  In the job model everything lives in a job, so this
converts them into datasources, displays and dashboards of one job, with the same loss report the importers give: a structured question
over one relation becomes a display over a cached datasource, a dashboard becomes a dashboard of those displays.  The earlier designs are
read only and stay untouched.  The caller chooses the job connection to read the data through, because a question's endpoint belongs to
the old module, not to a Data Navigator connection.

Phase 7 (docs/ANALYTICS_MODULE.md AN-MIG, AD-15) widens it to every question: a question over one table with at most one grouping and one measure stays a
display over a cached table datasource (nothing is lost); anything richer (joins, filters, windows, having, sorting, several measures or groupings, saved SQL)
becomes a *query datasource* whose structured query is the question read as ``sqlmodel@2`` (``design_store.sqlmodel_migration``), which expresses what the earlier
form did and now also CTEs and windows.  What cannot be carried over is named in the report, and is never rewritten on a guess.
"""

from __future__ import annotations

import re

from typing import Any, Mapping, Sequence

from pgadmin.cdeadmin.design_store.bi_ddn import DesignStoreError
from pgadmin.cdeadmin.design_store.sqlmodel_migration import migrate_query

from .datasource import normalize_datasource
from .display import normalize_dashboard, normalize_display
from .errors import BIJobError
from .import_common import IDENT, NAME, Report, clean_name

_FUNCTIONS = {'count': 'count', 'sum': 'sum', 'avg': 'avg', 'min': 'min', 'max': 'max'}
_EQUALITY = {'eq', 'in', '='}


def _target_column(target: Mapping) -> str | None:
    """The column a dashboard filter target names (``field`` as text or as an object with ``column``)."""
    field = target.get('field')
    if isinstance(field, Mapping):
        field = field.get('column') or field.get('field')
    return str(field) if field else None


_ROW_LIMIT = 100000


def _is_simple(q: Mapping) -> bool:
    """One table, at most one grouping column and one supported measure, nothing else: the form the earlier converter already carried over without loss."""
    query = q.get('query') or {}
    if query.get('kind') == 'sql':
        return False
    sb = query.get('sbsql') or {}
    if not (sb.get('from') or {}).get('relation'):
        return False
    measures = sb.get('measures') or []
    if len(measures) > 1 or any(str(m.get('function')) not in _FUNCTIONS for m in measures):
        return False
    if len(sb.get('columns') or []) > 1 and measures:
        return False
    group = sb.get('group_by') or {}
    implicit = not group or (group.get('kind') == 'columns' and [list(c) for c in group.get('columns') or []] == [list(c.get('column') or []) for c in sb.get('columns') or []])
    return implicit and not (sb.get('joins') or sb.get('filters') or sb.get('where') or sb.get('windows') or sb.get('having') or sb.get('order_by') or sb.get('order')
                             or sb.get('with') or sb.get('distinct') or q.get('parameters'))


def _output_columns(sb: Mapping) -> list[str]:
    """The names of the columns a structured question returns: its columns, then measures, then windows, by alias."""
    names = []
    for item in list(sb.get('columns') or []) + list(sb.get('measures') or []) + list(sb.get('windows') or []):
        name = item.get('alias') or ((item.get('column') or [None])[-1] if isinstance(item.get('column'), (list, tuple)) else item.get('column'))
        if name:
            names.append(str(name))
    return list(dict.fromkeys(names))


def _rich_question(q: Mapping, label: str, connection_ref: str, taken_ds: set, report: Report) -> dict | None:
    """A question that is more than one table, one grouping and one measure, as a query datasource and the chart over it; ``None`` (reported) when it cannot be held."""
    query = q.get('query') or {}
    is_sql = query.get('kind') == 'sql'
    try:
        migrated = migrate_query({'sql': query.get('raw_sql') or query.get('sql') or ''} if is_sql else {'sbsql': query.get('sbsql') or {}})
    except (DesignStoreError, KeyError, TypeError, ValueError) as exc:
        report.add('question', label, f'the question could not be read as a structured query: {exc}', 'skipped')
        return None
    for loss in migrated['loss']:
        report.add('question', label, f'part of the query has no place in the new form and was left out: {loss}')
    if is_sql:
        columns: list[str] = []
        obj: dict[str, Any] = {'kind': 'query', 'sql': migrated['sql']}
        report.add('question', label, 'saved SQL became a query datasource; its columns are known after the first refresh', 'info')
    else:
        columns = _output_columns(query.get('sbsql') or {})
        obj = {'kind': 'query', 'model': migrated['sqlmodel']}
        report.add('question', label, 'converted to a query datasource: the question is read as a structured query (joins, filters, windows and sorting kept)', 'info')
    params = []
    for p in q.get('parameters') or []:
        name = str((p or {}).get('name') or (p or {}).get('id') or '')
        if IDENT.match(name):
            params.append({'name': name, 'type': str(p.get('type') or 'string'), 'binding': {'kind': 'fixed'}, 'default': p.get('default')})
        else:
            report.add('question', label, f'a parameter whose name the job model cannot hold was left out: {name[:40]}')
    if params:
        report.add('question', label, f'{len(params)} parameter(s) kept as fixed values; bind them to dashboard filters in the editor', 'info')
    raw = {'name': clean_name(label, 'datasource', taken_ds, IDENT, False), 'mode': 'cached', 'connection_ref': connection_ref, 'object': obj,
           'columns': [{'name': c, 'type': ''} for c in columns if IDENT.match(c)], 'parameters': params}
    sb_limit = (query.get('sbsql') or {}).get('limit')
    try:
        source = normalize_datasource(raw)
    except BIJobError as exc:
        report.add('question', label, f'not converted: {exc}', 'skipped')
        return None
    vis = q.get('visualization') or {}
    settings = vis.get('settings') or {}
    names = [c['name'] for c in source['columns']]
    mapping = {k: str(settings[k]) for k in ('x', 'y') if settings.get(k) and str(settings[k]) in names}
    chart = vis.get('type') or 'table'
    if not mapping and chart not in ('table', 'pivot') and len(names) >= 2:
        mapping = {'x': names[0], 'y': names[-1]}                         # the query already grouped: first column across, last measure up
    return {'kind': 'query', 'source': source, 'chart_type': chart, 'mapping': mapping, 'row_limit': int(sb_limit) if sb_limit else None}


def _question_display(q: Mapping, label: str, report: Report) -> dict | None:
    """The table, columns, aggregate and chart type of one old question; ``None`` (reported) when it cannot become a display."""
    query = q.get('query') or {}
    sb = query.get('sbsql') or {}
    relation = (sb.get('from') or {}).get('relation') or []
    if not relation:
        report.add('question', label, 'the question has no table; question not converted', 'skipped')
        return None
    table = '.'.join(str(p) for p in relation)
    columns = [c['column'][-1] for c in sb.get('columns') or [] if c.get('column')]
    measures = sb.get('measures') or []
    out: dict[str, Any] = {'table': table, 'columns': list(columns),
                           'chart_type': (q.get('visualization') or {}).get('type') or 'bar'}
    if measures:
        m = measures[0]
        fn = _FUNCTIONS.get(str(m.get('function')))
        value = (m.get('column') or [None])[-1]
        if fn is None:
            report.add('question', label, f'measure "{m.get("function")}" is not supported; the display draws the rows as they are')
        else:
            out['aggregate'] = {**({'group_by': columns[0]} if columns else {}), 'function': fn, **({'value': value} if value and fn != 'count' else {})}
            if value:
                out['columns'].append(value)
    if sb.get('limit'):
        out['row_limit'] = int(sb['limit'])
    settings = (q.get('visualization') or {}).get('settings') or {}
    mapping = {k: str(settings[k]) for k in ('x', 'y') if settings.get(k)}
    if mapping and not out.get('aggregate'):
        out['mapping'] = mapping
        out['columns'] += list(mapping.values())
    return out


def plan_conversion(questions: Sequence[Mapping], dashboards: Sequence[Mapping], connection_ref: str,
                    existing: Mapping | None = None) -> dict:
    """Convert old question and dashboard models (as ``{design_id, name, model}``) to ``{datasources, displays, dashboards, report}``."""
    existing = existing or {}
    report = Report()
    taken_ds = {n.lower() for n in existing.get('datasources', [])}
    taken_display = {n.lower() for n in existing.get('displays', [])}
    taken_board = {n.lower() for n in existing.get('dashboards', [])}
    report.add('module', 'alerts, subscriptions and embeds', 'these runtime items are not part of a job and were not converted', 'info')

    drafts: dict[str, tuple[Mapping, dict, str]] = {}
    for item in questions:
        label = str(item.get('name') or item['design_id'])
        made = _question_display(item['model'], label, report) if _is_simple(item['model']) else _rich_question(item['model'], label, connection_ref, taken_ds, report)
        if made:
            drafts[item['design_id']] = (item['model'], made, label)

    wanted: dict[str, list] = {}
    for _, made, _ in drafts.values():
        if made.get('kind') != 'query':
            wanted.setdefault(made['table'], []).extend(made['columns'])
    sources: dict[str, dict] = {}
    for table, cols in wanted.items():
        names = [c for c in dict.fromkeys(cols) if IDENT.match(c)]
        skipped = [c for c in dict.fromkeys(cols) if not IDENT.match(c)]
        if skipped:
            report.add('table', table, f'columns with names the job model cannot hold were left out: {", ".join(skipped[:8])}')
        report.add('table', table, 'only the columns the questions use are listed; refresh the datasource from its table to see them all', 'info')
        raw = {'name': clean_name(table.rpartition('.')[2], 'datasource', taken_ds, IDENT, False), 'mode': 'cached', 'connection_ref': connection_ref,
               'object': {'kind': 'table', 'name': table}, 'columns': [{'name': n, 'type': ''} for n in names]}
        try:
            sources[table] = normalize_datasource(raw)
        except BIJobError as exc:
            report.add('table', table, f'not converted: {exc}', 'skipped')

    for design_id, (_, made, _label) in drafts.items():
        if made.get('kind') == 'query':
            sources[f'#{design_id}'] = made['source']                       # so a dashboard filter can name a column of a query too
    displays: dict[str, dict] = {}
    for design_id, (_, made, label) in drafts.items():
        source = made['source'] if made.get('kind') == 'query' else sources.get(made['table'])
        if source is None:
            report.add('question', label, 'its table was not converted; question not converted', 'skipped')
            continue
        cols = {c['name'] for c in source['columns']}
        agg = None if made.get('kind') == 'query' else made.get('aggregate')
        if agg and any(agg.get(k) and agg[k] not in cols for k in ('group_by', 'value')):
            report.add('question', label, 'a grouping column cannot be held by the datasource; grouping not converted')
            agg = None
        raw = {'name': clean_name(label, 'display', taken_display, NAME, True), 'title': label, 'chart_type': made['chart_type'],
               'datasources': [source['name']], **({'aggregate': agg} if agg else {}), **({'mapping': made['mapping']} if made.get('mapping') else {}),
               **({'row_limit': made['row_limit']} if made.get('row_limit') else {})}
        try:
            displays[design_id] = normalize_display(raw, [source['name']])
        except BIJobError as exc:
            report.add('question', label, f'not converted: {exc}', 'skipped')

    boards = []
    for item in dashboards:
        model = item['model']
        label = str(item.get('name') or model.get('name') or item['design_id'])
        cards = sorted(model.get('cards') or [], key=lambda c: (c.get('tab_id') or '', (c.get('layout') or {}).get('y', 0), (c.get('layout') or {}).get('x', 0)))
        shown, cols_used = [], set()
        new_cards: list[dict] = []
        tab_ids = {}
        tabs = []
        for t in model.get('tabs') or []:
            tid = re.sub(r'[^a-z0-9_-]+', '-', str(t.get('id') or t.get('name') or 'tab').lower()).strip('-')[:24] or 'tab'
            if tid not in {x['id'] for x in tabs} and len(tabs) < 16:
                tabs.append({'id': tid, 'title': str(t.get('name') or t.get('title') or tid)[:80]})
                tab_ids[str(t.get('id'))] = tid
        first_tab = tabs[0]['id'] if tabs else 'main'

        def at(card, **extra):
            lay = card.get('layout') or {}
            where = {k: int(lay[k]) for k in ('x', 'y', 'w', 'h') if isinstance(lay.get(k), (int, float))}
            return {**where, 'tab': tab_ids.get(str(card.get('tab_id')), first_tab), **extra}
        missing = html_cleaned = metric_rows = live_bound = 0
        for card in cards:
            if card.get('type') == 'text':
                markdown = str((card.get('text') or {}).get('markdown') or '').strip()
                if markdown:
                    clean = re.sub(r'<(?=[A-Za-z/!?])', '&lt;', markdown)[:20000]
                    html_cleaned += clean != markdown
                    new_cards.append({'kind': 'text', 'text': clean, **at(card)})
                continue
            if card.get('type') == 'metric_panel':
                panel = card.get('metric_panel') or {}
                live_bound += panel.get('snapshot_mode') == 'collector_read_only'
                for row in (panel.get('rows') or [])[:12]:
                    values = list(row.values()) if isinstance(row, dict) else list(row)
                    if len(values) >= 2:
                        metric_rows += 1                      # a metric panel is a static snapshot, one card per measure (owner decision 2026-11-10)
                        new_cards.append({'kind': 'metric', 'title': str(values[0])[:80], 'value': str(values[1])[:40], 'source': 'imported monitoring snapshot',
                                          'tab': tab_ids.get(str(card.get('tab_id')), first_tab)})
                continue
            if card.get('type') != 'question':
                continue
            qid = (card.get('question') or {}).get('question_design_id')
            base = displays.get(qid)
            if base is None:
                missing += 1
                continue
            shown_display = base
            vis = (card.get('visualization') or {}).get('type')
            if vis and vis != base['chart_type']:           # the card draws the question differently: a display of its own
                raw = {**{k: v for k, v in base.items() if k not in ('id', 'name', 'kind')}, 'name': clean_name(f'{base["title"]} - {label}', 'display', taken_display, NAME, True),
                       'chart_type': vis}
                try:
                    shown_display = normalize_display(raw, base['datasources'])
                    displays[f'{qid}#{card["id"]}'] = shown_display
                except BIJobError:
                    shown_display = base
            if shown_display['name'] not in shown:
                shown.append(shown_display['name'])
            new_cards.append({'kind': 'display', 'display': shown_display['name'], **at(card)})
            cols_used |= {c['name'] for s in sources.values() if s['name'] in shown_display['datasources'] for c in s['columns']}
        if html_cleaned:
            report.add('dashboard', label, f'raw HTML in {html_cleaned} text card(s) was kept as plain text')
        if metric_rows:
            report.add('dashboard', label, f'{metric_rows} monitoring measure(s) became static metric cards (snapshots, not live values)', 'info')
        if live_bound:
            report.add('dashboard', label, f'{live_bound} live collector binding(s) were not converted; the snapshot values were kept')
        if missing:
            report.add('dashboard', label, f'{missing} question(s) were not converted and are missing from the dashboard')
        if not shown:
            report.add('dashboard', label, 'no question of this dashboard could be converted; dashboard not converted', 'skipped')
            continue
        filters = []
        for f in model.get('filters') or []:
            column = next((c for c in (_target_column(t) for t in f.get('targets') or []) if c in cols_used), None)
            if f.get('operator', 'eq') in _EQUALITY and column and column not in [x['column'] for x in filters]:
                filters.append({'column': column, 'label': str(f.get('name') or column)})
            else:
                report.add('dashboard', label, f'filter "{f.get("name") or f.get("id")}" was not converted')
        links = [{'label': str(l.get('label') or l.get('title') or l.get('url') or l.get('href'))[:80], 'href': str(l.get('url') or l.get('href'))}
                 for l in (model.get('links') or []) if isinstance(l, dict) and re.match(r'^https?://', str(l.get('url') or l.get('href') or ''))][:64]
        if len(links) != len(model.get('links') or []):
            report.add('dashboard', label, 'a link that is not an http or https address was not converted')
        if model.get('action_buttons'):
            report.add('dashboard', label, 'action buttons are not converted')
        spec = {'name': clean_name(label, 'dashboard', taken_board, NAME, True), 'title': label, 'tabs': tabs or None, 'cards': new_cards,
                'filters': filters, 'links': links}
        try:
            try:
                boards.append(normalize_dashboard(spec, shown))
            except BIJobError as exc:
                if 'overlap' not in str(exc) and 'ends at column' not in str(exc):
                    raise
                report.add('dashboard', label, 'the earlier card positions could not be kept; the cards were placed again')
                boards.append(normalize_dashboard(dict(spec, cards=[{k: v for k, v in c.items() if k not in ('x', 'y', 'w', 'h')} for c in new_cards]), shown))
        except BIJobError as exc:
            report.add('dashboard', label, f'not converted: {exc}', 'skipped')
    used = {d['datasources'][0] for d in displays.values()}
    kept = [d for d in sources.values() if d['object'].get('kind') != 'query' or d['name'] in used]       # a query nothing draws is not left behind
    return {'datasources': kept, 'displays': list(displays.values()), 'dashboards': boards, 'report': report.items}
