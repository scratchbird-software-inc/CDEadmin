##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The text of a monitoring dashboard: panels of measured rows, written as SBN.

A panel is ``{'id', 'title', 'rows'}``. A row is ``(measure, value, unit, rate)`` (the last ones may be left out) and is named after its panel and
place, or :func:`bound` to a name of its own. Values are data from a collector; the layout and labels never give the right to collect anything."""

import json
import math
import re

from ...ddn_render.data_surfaces import js_text, json_text
from .. import ddn_source as ddn

FILE = 'dashboard.sbnd'
COLUMNS = ('id', 'panel', 'measure', 'value', 'unit', 'rate')
TABLE = (('measure', 'Measure'), ('value', 'Value'), ('unit', 'Unit / meaning'), ('rate', 'Per second'))
PAGE = 12
MAX_BYTES = 512 * 1024
UNAVAILABLE = 'Unavailable'
NAME = re.compile(r'[a-z][a-z0-9_]{0,2047}')


def bound(name, *cells):
    return {'id': name, 'cells': cells}


def panel(name, title, rows):
    return {'id': name, 'title': title, 'rows': rows}


def at(value, *path):
    """The value at the end of a path of keys and places, or nothing."""
    for step in path:
        if isinstance(value, dict):
            value = value.get(step)
        elif isinstance(value, list) and isinstance(step, int) and -len(value) <= step < len(value):
            value = value[step]
        else:
            return None
    return value


def text(value):
    """A value as the browser wrote it: ``true``, ``15`` for 15.0, a list with commas."""
    if isinstance(value, list):
        return ','.join('' if item is None else text(item) for item in value)
    return '[object Object]' if isinstance(value, dict) else js_text(value)


def word(record, key):
    """A field inside a label; one that is not there reads ``undefined``, as before."""
    return text(record[key]) if key in record else 'undefined'


def written(value):
    """A value from a server: a list or a record as JSON."""
    return json_text(value) if isinstance(value, (dict, list)) else value


def hexed(value):
    return text(value).encode('utf-8', 'surrogatepass').hex()


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fresh(snapshot):
    """Whether the collector runs and its last sample is recent enough to show."""
    age, limit = at(snapshot, 'sample_age_seconds'), at(snapshot, 'stale_after_seconds')
    return at(snapshot, 'state') == 'collecting' and number(age) and number(limit) and 0 <= age <= limit


def observations(panels):
    """The rows of the ``observations`` table: name, panel, and four texts."""
    seen, found = set(), []
    for item in panels:
        for index, row in enumerate(item['rows']):
            name, cells = (row['id'], row['cells']) if isinstance(row, dict) else (f"{item['id']}_{index}", row)
            if not NAME.fullmatch(name) or name in seen:
                raise ValueError('Invalid dashboard binding identity.')
            seen.add(name)
            cells = (*cells, None, None, None, None)[:4]
            found.append([name, item['id']] + [ddn._display(text(missing if cell is None else cell))
                                               for cell, missing in zip(cells, (UNAVAILABLE, UNAVAILABLE, '', ''))])
    return found


def _view(name, title, profile, options):
    title = text(title)
    long_title = {'description': title} if len(title.encode('utf-16-le', 'surrogatepass')) > 2048 else {}
    return ddn.declaration('view', name, profile, {'title': ddn._label(title), **long_title, 'selection': {'include': []},
                                                   'projection': {'options': options}})


def files(panels, title, module):
    """The dashboard file: the feed, its table, a table view for every panel, and pages of twelve panels."""
    names, used = [], set()
    for index, item in enumerate(panels):
        name = item['id'] if len(item['id']) <= 256 else f'panel_long_{index}'
        while name in used:
            name += 'x'
        used.add(name)
        names.append(name)
    source = ddn.header(module) + ddn.declaration('source', 'metric_feed', 'host', {'channel': module + '.observations', 'update': 'keyed'})
    source += ddn.declaration('data', 'observations', None, {
        'columns': [{'id': name, 'type': 'text'} for name in COLUMNS], 'rows': observations(panels), 'source': ddn.ref('metric_feed'), 'key': 'id'})
    source += '\n'.join(_view(name, item['title'], 'table.records@1', {
        'columns': [{'id': key, 'label': label} for key, label in TABLE],
        'filter': [{'key': 'panel', 'op': 'eq', 'value': item['id']}], 'records': [ddn.ref('observations')]}) for name, item in zip(names, panels))
    source += '\n'.join(_view(name, title if not page else f'{title} — page {page + 1}', 'panels.composed@1', {'columns': 2, 'panels': [
        {'target': ddn.ref(names[index]), 'kind': 'view', 'title': ddn._label(text(panels[index]['title'])),
         'layout': {'row': place // 2, 'column': place % 2}}
        for place, index in enumerate(range(page * PAGE, min(len(panels), (page + 1) * PAGE)))]}) for page, name in enumerate(page_names(panels)))
    return {FILE: source}


def page_names(panels):
    return [f'dashboard_page_{page + 1}' if page else 'dashboard' for page in range(-(-len(panels) // PAGE))]


def too_large(source):
    return len(source[FILE].encode('utf-8', 'surrogatepass')) > MAX_BYTES


def plain(app, data):
    """The data as the browser receives it: JSON types only, keys in the order of the answer."""
    return json.loads(app.json.dumps(data))
