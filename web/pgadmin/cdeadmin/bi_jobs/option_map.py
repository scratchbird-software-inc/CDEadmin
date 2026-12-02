##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Display options (``display.options``) to and from the chart settings of Superset and Metabase.

Each function returns what it could carry and a list of plain-language notes for what it could not, so an import or export can put every
loss in its report.  Nothing here is guessed: a setting that has no equivalent is left out and named, never approximated silently.

* Superset keeps one number format per chart as a d3 format string (``,d``, ``,.2f``, ``$,.2f``, ``.2%``, ``.3s``) in ``y_axis_format`` or
  ``number_format``, the value labels in ``show_value`` and the sort of the x axis in ``x_axis_sort`` / ``x_axis_sort_asc``.
* Metabase keeps number formats per column in ``column_settings`` (``number_style``, ``decimals``, ``prefix``, ``suffix``, ``currency``), value
  labels in ``graph.show_values`` and one colour per series in ``series_settings``; sorting is in the question's ``order-by``.
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

_D3 = re.compile(r'^(?P<cur>\$)?(?P<comma>,)?(?:\.(?P<prec>\d+))?(?P<type>[dfs%r])?$')
_CURRENCY = {'USD': '$', 'EUR': '€', 'GBP': '£', 'JPY': '¥', 'CNY': '¥', 'INR': '₹', 'CAD': 'CA$', 'AUD': 'A$', 'CHF': 'CHF ', 'KRW': '₩', 'BRL': 'R$', 'MXN': 'MX$'}
_SMART = ('SMART_NUMBER', 'SMART_NUMBER_SIGNED', '~g', '')


def measure_name(aggregate: Mapping | None) -> str | None:
    """The name of a summary's measure column in a display's table: ``count``, or the function and the column (``sum_priority``)."""
    if not aggregate:
        return None
    return 'count' if aggregate['function'] == 'count' or not aggregate.get('value') else f'{aggregate["function"]}_{aggregate["value"]}'


MAX_TITLE = 80
_AXIS_CHARTS = ('bar', 'row', 'line', 'area', 'combo', 'waterfall', 'scatter')
_HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
_MB_OPS = {'<': '<', '>': '>', '<=': '<=', '>=': '>=', '=': '=', '!=': '!=', 'is-null': 'is_empty', 'not-null': 'not_empty', 'contains': 'contains',
           'starts-with': 'starts_with', 'ends-with': 'ends_with'}
_MB_OPS_OUT = {v: k for k, v in _MB_OPS.items()}
_SS_OPS = {'<': '<', '>': '>', '<=': '<=', '>=': '>=', '==': '=', '!=': '!='}
_SS_OPS_OUT = {v: k for k, v in _SS_OPS.items()}


# ---- d3 number formats (Superset) -----------------------------------------------------------------------------------------
def d3_to_format(fmt: Any) -> tuple[dict | None, str | None]:
    """A d3 format string as a ``number_format`` and a note when it was not carried exactly.  ``None`` means the default format."""
    text = str(fmt or '').strip()
    if text in _SMART:
        return None, None
    m = _D3.match(text)
    if not m or (not m['type'] and not m['prec'] and not m['cur'] and not m['comma']):
        return None, f'number format "{text}" has no equivalent and was not imported'
    kind, prec = m['type'], int(m['prec']) if m['prec'] is not None else None
    out: dict[str, Any] = {}
    note = None
    if kind == 'd':
        out['decimals'] = 0
    elif kind == 'f':
        out['decimals'] = prec if prec is not None else 6
    elif kind == '%':
        out['percent'] = True
        out['decimals'] = prec if prec is not None else 0
    elif kind == 's':                                      # SI prefix with N significant digits: close to the short form, not the same
        out['compact'] = True
        out['decimals'] = max((prec or 3) - 1, 0)
        note = f'number format "{text}" (SI prefixes) was imported as the short form (1.5k, 2M), which is close but not identical'
    elif kind == 'r':
        return None, f'number format "{text}" (significant digits) has no equivalent and was not imported'
    if m['cur']:
        out['prefix'] = '$'
    return out, note


def format_to_d3(nf: Mapping | None) -> tuple[str | None, list[str]]:
    """A ``number_format`` as a d3 format string, and a note for each part a d3 string cannot say (``None``: nothing to write)."""
    if not nf:
        return None, []
    notes = []
    prefix, suffix = nf.get('prefix', ''), nf.get('suffix', '')
    cur = prefix == '$'
    if prefix and not cur:
        notes.append(f'the text "{prefix}" before the number cannot be written in a Superset number format')
    if suffix:
        notes.append(f'the text "{suffix}" after the number cannot be written in a Superset number format')
    decimals = nf.get('decimals')
    sign = '$' if prefix == '$' else ''
    if nf.get('percent'):
        return f',.{decimals if decimals is not None else 0}%', notes
    if nf.get('compact'):
        return f'.{(decimals if decimals is not None else 1) + 1}s', notes
    if decimals is None:
        return (f'{sign},.2f' if sign else None), notes               # no format chosen: the default, except that a currency sign needs digits
    return (f'{sign},d' if decimals == 0 else f'{sign},.{decimals}f'), notes


# ---- Superset --------------------------------------------------------------------------------------------------------------
SUPERSET_OPTION_KEYS = ('show_value', 'y_axis_format', 'number_format', 'x_axis_sort', 'x_axis_sort_asc', 'conditional_formatting', 'x_axis_title', 'y_axis_title', 'y_axis_bounds')


def superset_rules(entries: Any, names: Mapping[str, str]) -> tuple[list[dict], list[str]]:
    """Conditional formatting of a Superset table as rules, and a note for each entry that was not carried exactly."""
    rules: list[dict] = []
    notes: list[str] = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, Mapping):
            continue
        column, op = str(entry.get('column') or ''), str(entry.get('operator') or '')
        color = entry.get('colorScheme')
        if not column or not isinstance(color, str) or not _HEX.match(color):
            notes.append(f'a formatting rule on "{column or "?"}" uses a colour that is not a hex colour and was not imported')
            continue
        rule: dict[str, Any] = {'column': names.get(column, column), 'color': color.lower(), 'row': bool(entry.get('toAllRow'))}
        if op in _SS_OPS and entry.get('targetValue') is not None:
            rule.update(operator=_SS_OPS[op], value=entry['targetValue'])
        elif op == '<=x<=' and entry.get('targetValueLeft') is not None and entry.get('targetValueRight') is not None:
            rule.update(operator='between', value=entry['targetValueLeft'], value2=entry['targetValueRight'])
        else:
            notes.append(f'the formatting rule "{op}" on {column} has no equivalent and was not imported')
            continue
        if entry.get('toTextColor'):
            notes.append(f'a rule on {column} colours the text in Superset; it was imported as a cell colour')
        rules.append(rule)
    return rules, notes


def superset_rule_entries(rules: list, names: Mapping[str, str]) -> tuple[list[dict], list[str]]:
    """Rules as the ``conditional_formatting`` of a Superset table: it compares numbers only, so a text rule is named and left out."""
    out: list[dict] = []
    notes: list[str] = []
    for r in rules:
        column = names.get(r['column'], r['column'])
        entry: dict[str, Any] = {'column': column, 'colorScheme': r['color'], 'toAllRow': bool(r.get('row')), 'toTextColor': False}
        if r['operator'] in _SS_OPS_OUT and isinstance(r.get('value'), (int, float)):
            entry.update(operator=_SS_OPS_OUT[r['operator']], targetValue=r['value'])
        elif r['operator'] == 'between':
            entry.update(operator='<=x<=', targetValueLeft=r['value'], targetValueRight=r['value2'])
        else:
            notes.append(f'a formatting rule ({r["operator"]} on {r["column"]}) compares text, which Superset cannot colour, and was not exported')
            continue
        out.append(entry)
    return out, notes


def superset_options(params: Mapping, chart: str, category: str | None, metric_label: str | None, measure: str | None = None,
                     split: bool = False) -> tuple[dict, list[str], set]:
    """Options from a Superset chart's ``params``: ``(options, notes, keys used)``.  ``category`` is the grouping column of the display."""
    options: dict[str, Any] = {}
    notes: list[str] = []
    used: set[str] = set()
    if chart in _AXIS_CHARTS:
        for key, name in (('x_title', 'x_axis_title'), ('y_title', 'y_axis_title')):
            used.add(name) if name in params else None
            if isinstance(params.get(name), str) and params[name].strip():
                options[key] = params[name].strip()[:MAX_TITLE]
    if split and chart in ('bar', 'line', 'area'):
        stack = params.get('stack', params.get('bar_stacked'))
        used |= {k for k in ('stack', 'bar_stacked', 'show_legend') if k in params}
        if chart == 'bar':
            kind = 'percent' if stack == 'Expand' else 'stacked' if stack in (True, 'Stack', 'Stream') else 'grouped'
            if kind != 'stacked':
                options['stack'] = kind
        if params.get('show_legend') is False:
            options['legend'] = False
    bounds = params.get('y_axis_bounds')
    if chart in _AXIS_CHARTS and isinstance(bounds, (list, tuple)) and len(bounds) == 2:
        used.add('y_axis_bounds')
        low, high = (b if isinstance(b, (int, float)) and not isinstance(b, bool) else None for b in bounds)
        if low is not None:
            options['y_min'] = low
        if high is not None and (low is None or high > low):
            options['y_max'] = high
    if params.get('conditional_formatting') and chart in ('table', 'pivot'):
        used.add('conditional_formatting')
        rules, rule_notes = superset_rules(params['conditional_formatting'], {metric_label: measure} if metric_label and measure else {})
        notes += rule_notes
        if rules:
            options['conditional_formatting'] = rules
    if chart in ('bar', 'line', 'area', 'scatter') and 'show_value' in params:
        used.add('show_value')
        options['show_values'] = bool(params['show_value'])
    elif chart in ('bar', 'line', 'area', 'scatter'):
        options['show_values'] = False                      # Superset shows no value labels unless asked; this card shows them unless told not to
    fmt = params.get('number_format') if chart in ('pie', 'funnel') else params.get('y_axis_format')
    if 'y_axis_format' in params:
        used.add('y_axis_format')
    if 'number_format' in params:
        used.add('number_format')
    if fmt:
        parsed, note = d3_to_format(fmt)
        if parsed:
            options['number_format'] = parsed
        if note:
            notes.append(note)
    sort_key = params.get('x_axis_sort')
    if sort_key is not None:
        used |= {'x_axis_sort', 'x_axis_sort_asc'}
        ascending = bool(params.get('x_axis_sort_asc', True))
        if metric_label and str(sort_key) == metric_label:
            options['sort'] = 'value_asc' if ascending else 'value_desc'
        elif category and str(sort_key) == category:
            options['sort'] = 'label_asc' if ascending else 'label_desc'
        else:
            notes.append(f'sorting by "{sort_key}" was not imported')
    return options, notes, used


def superset_params(options: Mapping, chart: str, metric_label: str | None, category: str | None, measure: str | None = None,
                    split: bool = False) -> tuple[dict, list[str]]:
    """Chart ``params`` for a display's options, and a note for each option a Superset chart cannot hold."""
    params: dict[str, Any] = {}
    notes: list[str] = []
    if options.get('conditional_formatting'):
        if chart in ('table', 'pivot'):
            entries, rule_notes = superset_rule_entries(options['conditional_formatting'], {measure: metric_label} if measure and metric_label else {})
            notes += rule_notes
            if entries:
                params['conditional_formatting'] = entries
        else:
            notes.append('conditional formatting applies to tables, and this chart type has none')
    if chart in ('bar', 'line', 'area', 'scatter'):
        params['show_value'] = options.get('show_values', True)
    fmt, lost = format_to_d3(options.get('number_format'))
    notes += lost
    if fmt:
        params['number_format' if chart in ('pie', 'funnel') else 'y_axis_format'] = fmt
    sort = options.get('sort')
    if sort and chart in ('bar', 'line', 'area', 'scatter'):
        target = metric_label if sort.startswith('value') else category
        if target:
            params['x_axis_sort'] = target
            params['x_axis_sort_asc'] = sort.endswith('asc')
        else:
            notes.append('its sort needs a grouping column and a metric to name, and has none')
    elif sort and chart in ('pie', 'funnel'):
        if sort.startswith('value'):
            params['sort_by_metric'] = True
        else:
            notes.append('a pie chart cannot be sorted by its labels in Superset')
    elif sort:
        notes.append('this chart type cannot be sorted in Superset')
    if options.get('top_n'):
        params['row_limit'] = int(options['top_n'])         # with the sort above, the row limit is the top N
    if chart in _AXIS_CHARTS:
        for key, name in (('x_title', 'x_axis_title'), ('y_title', 'y_axis_title')):
            if options.get(key):
                params[name] = options[key]
        if 'y_min' in options or 'y_max' in options:
            params['y_axis_bounds'] = [options.get('y_min'), options.get('y_max')]
    if split and chart in ('bar', 'line', 'area'):
        if chart == 'bar':
            params['stack'] = {'stacked': 'Stack', 'percent': 'Expand'}.get(options.get('stack', 'stacked'))
        if options.get('legend') is False:
            params['show_legend'] = False
    if options.get('goal'):
        notes.append('a goal line is an annotation layer in Superset and was not exported')
    if options.get('color'):
        notes.append('a single colour for the chart cannot be written (Superset charts use named colour schemes)')
    if options.get('show_values') is False and chart not in ('bar', 'line', 'area', 'scatter'):
        notes.append('hiding the value labels is not carried for this chart type')
    return params, notes


# ---- Metabase --------------------------------------------------------------------------------------------------------------
def _column_setting(settings: Mapping, agg_name: str | None) -> Mapping | None:
    """The ``column_settings`` entry of the aggregation column (keys are JSON text such as ``["name","sum"]``)."""
    entries = settings.get('column_settings') or {}
    if not isinstance(entries, Mapping):
        return None
    for key, value in entries.items():
        try:
            parsed = json.loads(key)
        except (TypeError, ValueError):
            continue
        if isinstance(parsed, list) and len(parsed) == 2 and parsed[0] == 'name' and parsed[1] == agg_name and isinstance(value, Mapping):
            return value
    return None


def metabase_rules(entries: Any, names: Mapping[str, str]) -> tuple[list[dict], list[str]]:
    """``table.column_formatting`` of a Metabase table as rules, and a note for each entry that was not carried."""
    rules: list[dict] = []
    notes: list[str] = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, Mapping):
            continue
        columns = [str(c) for c in entry.get('columns') or []]
        if entry.get('type') != 'single':
            notes.append(f'a colour range on {", ".join(columns) or "columns"} (a gradient) was not imported')
            continue
        op = _MB_OPS.get(str(entry.get('operator')))
        color = entry.get('color')
        if op is None or not isinstance(color, str) or not _HEX.match(color):
            notes.append(f'a formatting rule ({entry.get("operator")}) on {", ".join(columns) or "columns"} has no equivalent and was not imported')
            continue
        for column in columns:
            rule: dict[str, Any] = {'column': names.get(column, column), 'operator': op, 'color': color.lower(), 'row': bool(entry.get('highlight_row'))}
            if op not in ('is_empty', 'not_empty'):
                rule['value'] = entry.get('value')
            rules.append(rule)
    return rules, notes


def metabase_rule_entries(rules: list, names: Mapping[str, str]) -> tuple[list[dict], list[str]]:
    """Rules as Metabase's ``table.column_formatting``; a range test (between) has no single-rule form there, so it is named and left out."""
    out: list[dict] = []
    notes: list[str] = []
    for r in rules:
        op = _MB_OPS_OUT.get(r['operator'])
        if op is None:
            notes.append(f'a formatting rule (between on {r["column"]}) has no equivalent in a Metabase table and was not exported')
            continue
        entry: dict[str, Any] = {'type': 'single', 'columns': [names.get(r['column'], r['column'])], 'operator': op, 'color': r['color'],
                                 'highlight_row': bool(r.get('row'))}
        if r['operator'] not in ('is_empty', 'not_empty'):
            entry['value'] = r['value']
        out.append(entry)
    return out, notes


def metabase_options(settings: Mapping, display: str, agg_name: str | None, measure: str | None = None,
                     split: bool = False) -> tuple[dict, list[str], set]:
    """Options from a Metabase question's ``visualization_settings``: ``(options, notes, keys used)``."""
    options: dict[str, Any] = {}
    notes: list[str] = []
    used: set[str] = set()
    if settings.get('table.column_formatting') and display in ('table', 'pivot', 'object'):
        used.add('table.column_formatting')
        rules, rule_notes = metabase_rules(settings['table.column_formatting'], {agg_name: measure} if agg_name and measure else {})
        notes += rule_notes
        if rules:
            options['conditional_formatting'] = rules
    if display in _AXIS_CHARTS:
        for key, name in (('x_title', 'graph.x_axis.title_text'), ('y_title', 'graph.y_axis.title_text')):
            used.add(name) if name in settings else None
            if isinstance(settings.get(name), str) and settings[name].strip():
                options[key] = settings[name].strip()[:MAX_TITLE]
    if split and display == 'bar':
        if 'stackable.stack_type' in settings:
            used.add('stackable.stack_type')
            kind = {'stacked': 'stacked', 'normalized': 'percent', None: 'grouped'}.get(settings['stackable.stack_type'])
            if kind and kind != 'stacked':
                options['stack'] = kind
    if display in _AXIS_CHARTS:
        for key, name in (('y_min', 'graph.y_axis.min'), ('y_max', 'graph.y_axis.max')):
            value = settings.get(name)
            if name in settings:
                used.add(name)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and settings.get('graph.y_axis.auto_range') is False:
                options[key] = value
        if 'graph.y_axis.auto_range' in settings:
            used.add('graph.y_axis.auto_range')
        if 'y_min' in options and 'y_max' in options and options['y_min'] >= options['y_max']:
            del options['y_max']
        if settings.get('graph.show_goal') and isinstance(settings.get('graph.goal_value'), (int, float)):
            options['goal'] = {'value': settings['graph.goal_value']}
            if isinstance(settings.get('graph.goal_label'), str) and settings['graph.goal_label'].strip():
                options['goal']['label'] = settings['graph.goal_label'].strip()[:MAX_TITLE]
        used |= {k for k in ('graph.show_goal', 'graph.goal_value', 'graph.goal_label') if k in settings}
    if display in ('bar', 'row', 'line', 'area', 'combo', 'waterfall', 'scatter'):
        used.add('graph.show_values')
        options['show_values'] = bool(settings.get('graph.show_values'))      # Metabase shows no value labels unless asked
    series = settings.get('series_settings')
    if isinstance(series, Mapping) and agg_name in series and isinstance(series[agg_name], Mapping):
        color = series[agg_name].get('color')
        used.add('series_settings')
        if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color) and display not in ('pie', 'funnel'):
            options['color'] = color.lower()
    column = _column_setting(settings, agg_name)
    if column:
        used.add('column_settings')
        nf: dict[str, Any] = {}
        style = column.get('number_style')
        if style == 'percent':
            nf['percent'] = True
        elif style == 'scientific':
            notes.append('scientific number notation was not imported')
        elif style == 'currency':
            code = str(column.get('currency') or 'USD')
            symbol = _CURRENCY.get(code)
            if symbol is None:
                nf['prefix'] = f'{code} '
            elif column.get('currency_style', 'symbol') == 'symbol':
                nf['prefix'] = symbol
            else:
                nf['prefix'] = f'{code} '
        if isinstance(column.get('decimals'), int) and not isinstance(column['decimals'], bool) and 0 <= column['decimals'] <= 6:
            nf['decimals'] = column['decimals']
        for key in ('prefix', 'suffix'):
            if column.get(key):
                nf[key] = str(column[key])[:8 if key == 'prefix' else 12]
        if column.get('scale') not in (None, 1, 1.0):
            notes.append('the number scale of the format was not imported')
        if nf:
            options['number_format'] = nf
    if settings.get('scalar.compact_primary_number') in (True, 'true'):
        used.add('scalar.compact_primary_number')
        options.setdefault('number_format', {})['compact'] = True
    return options, notes, used


def metabase_settings(options: Mapping, agg_name: str | None, measure: str | None = None, split: bool = False) -> tuple[dict, list[str]]:
    """``visualization_settings`` for a display's options, and a note for each option a Metabase question cannot hold in them."""
    settings: dict[str, Any] = {}
    notes: list[str] = []
    if options.get('conditional_formatting'):
        entries, rule_notes = metabase_rule_entries(options['conditional_formatting'], {measure: agg_name} if measure and agg_name else {})
        notes += rule_notes
        if entries:
            settings['table.column_formatting'] = entries
    for key, name in (('x_title', 'graph.x_axis.title_text'), ('y_title', 'graph.y_axis.title_text')):
        if options.get(key):
            settings[name] = options[key]
    if split:
        settings['stackable.stack_type'] = {'stacked': 'stacked', 'percent': 'normalized', 'grouped': None}[options.get('stack', 'stacked')]
        if options.get('legend') is False:
            notes.append('hiding the legend is not carried to Metabase')
    if 'y_min' in options or 'y_max' in options:
        settings['graph.y_axis.auto_range'] = False
        if 'y_min' in options:
            settings['graph.y_axis.min'] = options['y_min']
        if 'y_max' in options:
            settings['graph.y_axis.max'] = options['y_max']
    if options.get('goal'):
        settings['graph.show_goal'] = True
        settings['graph.goal_value'] = options['goal']['value']
        if options['goal'].get('label'):
            settings['graph.goal_label'] = options['goal']['label']
    if 'show_values' in options:
        settings['graph.show_values'] = bool(options['show_values'])
    if options.get('color') and agg_name:
        settings['series_settings'] = {agg_name: {'color': options['color']}}
    nf = options.get('number_format')
    if nf and agg_name:
        column: dict[str, Any] = {}
        if nf.get('percent'):
            column['number_style'] = 'percent'
        if nf.get('decimals') is not None:
            column['decimals'] = nf['decimals']
        if nf.get('prefix'):
            column['prefix'] = nf['prefix']
        if nf.get('suffix'):
            column['suffix'] = nf['suffix']
        if column:
            settings['column_settings'] = {json.dumps(['name', agg_name]): column}
        if nf.get('compact'):
            settings['scalar.compact_primary_number'] = True
    return settings, notes
