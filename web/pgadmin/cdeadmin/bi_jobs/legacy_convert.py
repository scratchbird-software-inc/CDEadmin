##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Conversion of the earlier BI questions and dashboards into a job (docs/BI_JOB_MODEL.md, "Existing content").

The first-pass BI module kept questions and dashboards as separate designs.  In the job model everything lives in a job, so this
converts them into datasources, displays and dashboards of one job, with the same loss report the importers give: a structured question
over one relation becomes a display over a cached datasource, a dashboard becomes a dashboard of those displays.  The earlier designs are
read only and stay untouched.  The caller chooses the job connection to read the data through, because a question's endpoint belongs to
the old module, not to a Data Navigator connection.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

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


def _question_display(q: Mapping, label: str, report: Report) -> dict | None:
    """The table, columns, aggregate and chart type of one old question; ``None`` (reported) when it cannot become a display."""
    query = q.get('query') or {}
    if query.get('kind') == 'sql':
        report.add('question', label, 'saved SQL question not imported; a datasource is a table, view or procedure', 'skipped')
        return None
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
        if len(measures) > 1:
            report.add('question', label, f'{len(measures) - 1} additional measure(s) not converted')
    if len(columns) > 1 and out.get('aggregate'):
        report.add('question', label, f'additional grouping columns not converted: {", ".join(columns[1:4])}')
    if sb.get('joins'):
        report.add('question', label, 'joins were not converted; the display uses the first table only')
    if sb.get('filters') or sb.get('where'):
        report.add('question', label, 'question filters were not converted')
    if sb.get('windows') or sb.get('having') or sb.get('order_by') or sb.get('order'):
        report.add('question', label, 'windows, having and sorting were not converted')
    if q.get('parameters'):
        report.add('question', label, 'question parameters were not converted')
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
        made = _question_display(item['model'], label, report)
        if made:
            drafts[item['design_id']] = (item['model'], made, label)

    wanted: dict[str, list] = {}
    for _, made, _ in drafts.values():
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

    displays: dict[str, dict] = {}
    for design_id, (_, made, label) in drafts.items():
        source = sources.get(made['table'])
        if source is None:
            report.add('question', label, 'its table was not converted; question not converted', 'skipped')
            continue
        cols = {c['name'] for c in source['columns']}
        agg = made.get('aggregate')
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
        shown, bands, cols_used = [], {}, set()
        card_display: dict[str, str] = {}
        text_cards = missing = 0
        for card in cards:
            if card.get('type') != 'question':
                text_cards += 1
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
                band = ((card.get('tab_id') or ''), (card.get('layout') or {}).get('y', 0))
                bands[band] = bands.get(band, 0) + 1
                card_display[card['id']] = shown_display['name']
                cols_used |= {c['name'] for s in sources.values() if s['name'] in shown_display['datasources'] for c in s['columns']}
        if text_cards:
            report.add('dashboard', label, f'{text_cards} text or metric panel card(s) are not converted')
        if missing:
            report.add('dashboard', label, f'{missing} question(s) were not converted and are missing from the dashboard')
        if len(model.get('tabs') or []) > 1:
            report.add('dashboard', label, 'tabs are flattened into one page')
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
        if model.get('links') or model.get('action_buttons'):
            report.add('dashboard', label, 'links and action buttons are not converted')
        try:
            boards.append(normalize_dashboard({
                'name': clean_name(label, 'dashboard', taken_board, NAME, True), 'title': label, 'displays': shown,
                'columns': max(1, min(max(bands.values() or [1]), 4)), 'filters': filters}, shown))
        except BIJobError as exc:
            report.add('dashboard', label, f'not converted: {exc}', 'skipped')
    return {'datasources': list(sources.values()), 'displays': list(displays.values()), 'dashboards': boards, 'report': report.items}
