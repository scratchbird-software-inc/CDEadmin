##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The data surfaces: ``matrix.*``, ``panels.*``, ``canvas.*``, ``timeline.basic@1`` and ``decision.rules@1``.

ScratchBird Studio's own implementation of what the SBN reference tools draw for these profiles (``data-surfaces.ts``); SBN has no written rendering chapter for
them, so every measure here is read from the reference drawing code and is reported to SBN as unspecified. A surface draws through
:class:`datascene.DataScene` like a chart: ``draw`` returns the items and the size of the frame.

Where this module differs from the reference (each is also a diagnostic where a view is affected):

* ``decision.rules@1`` draws the coverage badge and footer from the bounded partition analysis of :mod:`decision_analysis` (the reference's ``analyzeProfile``).
* A composed panel that holds a child view needs a callback that projects that view (``project_child``); without it the panel reports the same error the
  reference reports when its adapter is missing.
* The text colour and font of the view's effective style are not applied (the data scene always draws ``sans`` in the standard ink).
"""
from __future__ import annotations

import calendar as _calendar
import dataclasses
import datetime
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from . import fonts, jsmath, parse
from . import gantt as gantt_module
from . import grid as grid_module
from .chart import numeric_date
from .decision_analysis import analyze_view
from .datascene import (COLORS, DataScene, Datum, box, ellipse, finite, items_of, iso_day, js_number, label, number_label, path, points_path, scale, value_at, _n)

DAY = 86400000
ALLOCATED = {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 590.0}
MATRIX_PROFILES = ('matrix.raci@1', 'matrix.crud@1', 'matrix.relations@1', 'matrix.heatmap@1', 'matrix.bcg@1', 'matrix.ansoff@1', 'matrix.tows@1', 'matrix.storymap@1')
PANEL_PROFILES = ('panels.basic@1', 'panels.composed@1', 'panels.journey@1', 'panels.pyramid@1', 'panels.venn@1', 'canvas.bmc@1', 'canvas.lean@1', 'canvas.pest@1',
                  'canvas.pestle@1', 'canvas.porter5@1', 'canvas.empathy@1', 'canvas.scorecard@1')
TIMELINE_PROFILES = ('timeline.basic@1', 'timeline.gantt@1')
DECISION_PROFILES = ('decision.rules@1',)
PROFILES = MATRIX_PROFILES + PANEL_PROFILES + TIMELINE_PROFILES + DECISION_PROFILES
FAMILIES = ('matrix.', 'panels.', 'canvas.', 'timeline.', 'decision.')

MATRIX_HEADINGS = {'matrix.raci@1': 'ACTIVITY / RESPONSIBILITY', 'matrix.crud@1': 'PROCESS / DATA ACCESS', 'matrix.relations@1': 'RELATIONSHIP MATRIX',
                   'matrix.heatmap@1': 'DECLARED CELL ENCODING', 'matrix.bcg@1': 'GROWTH / SHARE MATRIX', 'matrix.ansoff@1': 'PRODUCT / MARKET MATRIX',
                   'matrix.tows@1': 'TOWS STRATEGY MATRIX', 'matrix.storymap@1': 'RELEASE / BACKBONE STORY MAP'}
MATRIX_CAPTIONS = {
    'matrix.raci@1': 'R responsible · A accountable · C consulted · I informed. One A and at least one R per row.',
    'matrix.crud@1': 'C create · R read · U update · D delete. Cells are shared relationship records.',
    'matrix.bcg@1': 'Rows: market growth (high/low) · Columns: relative share (high/low) · Cells are declared items, not computed positions.',
    'matrix.ansoff@1': 'Rows: markets · Columns: products (existing/new) · Cells are declared strategy items.',
    'matrix.tows@1': 'Rows: internal strengths/weaknesses · Columns: external opportunities/threats · Cells are declared strategy notes.',
    'matrix.storymap@1': 'Rows are releases (top ships first) · columns are backbone activities · cells are declared analysis.task stories.',
    'matrix.relations@1': 'Cells derive from declared relationships; an empty cell is not an invented relation.',
    'matrix.heatmap@1': 'Colours encode declared values; a missing cell is no record, not zero.'}

# columns, then (id, title, row, column, colspan, rowspan) for each panel of a canvas
TEMPLATES: dict[str, tuple[int, list[tuple[str, str, int, int, int, int]]]] = {
    'canvas.bmc@1': (10, [('kp', 'Key partners', 0, 0, 2, 2), ('ka', 'Key activities', 0, 2, 2, 1), ('kr', 'Key resources', 1, 2, 2, 1), ('vp', 'Value proposition', 0, 4, 2, 2),
                          ('cr', 'Customer relationships', 0, 6, 2, 1), ('ch', 'Channels', 1, 6, 2, 1), ('cs', 'Customer segments', 0, 8, 2, 2), ('cost', 'Cost structure', 2, 0, 5, 1),
                          ('rev', 'Revenue streams', 2, 5, 5, 1)]),
    'canvas.lean@1': (10, [('problem', 'Problem', 0, 0, 2, 2), ('solution', 'Solution', 0, 2, 2, 1), ('keymetrics', 'Key metrics', 1, 2, 2, 1),
                           ('uvp', 'Unique value proposition', 0, 4, 2, 2), ('unfair', 'Unfair advantage', 0, 6, 2, 1), ('channels', 'Channels', 1, 6, 2, 1),
                           ('segments', 'Customer segments', 0, 8, 2, 2), ('cost', 'Cost structure', 2, 0, 5, 1), ('revenue', 'Revenue streams', 2, 5, 5, 1)]),
    'canvas.pest@1': (4, [(n, n, 0, i, 1, 1) for i, n in enumerate(('political', 'economic', 'social', 'technological'))]),
    'canvas.pestle@1': (3, [(n, n, i // 3, i % 3, 1, 1) for i, n in enumerate(('political', 'economic', 'social', 'technological', 'legal', 'environmental'))]),
    'canvas.porter5@1': (3, [('entrants', 'New entrants', 0, 1, 1, 1), ('supplier', 'Supplier power', 1, 0, 1, 1), ('rivalry', 'Competitive rivalry', 1, 1, 1, 1),
                             ('buyer', 'Buyer power', 1, 2, 1, 1), ('substitutes', 'Substitutes', 2, 1, 1, 1)]),
    'canvas.empathy@1': (3, [('says', 'Says', 0, 0, 1, 1), ('thinks', 'Thinks', 0, 2, 1, 1), ('persona', 'Persona', 0, 1, 1, 2), ('does', 'Does', 1, 0, 1, 1),
                             ('feels', 'Feels', 1, 2, 1, 1)]),
    'canvas.scorecard@1': (1, [(n, n, i, 0, 1, 1) for i, n in enumerate(('financial', 'customer', 'internal', 'learning'))])}


class SurfaceError(Exception):
    """An error the reference reports in a diagnostic: the message alone."""


class SurfaceRangeError(SurfaceError):
    """A ``RangeError`` of the reference runtime (an invalid time zone)."""


# -- values ----------------------------------------------------------------------------------------------------------------------------------------------
def listify(value: Any) -> list[Any]:
    """A property list as a Python list: ``item`` children, a plain list, or ``empty list`` (which the parser reads as two words)."""
    if isinstance(value, Mapping):
        value = value.get('items') if 'items' in value else None
        if isinstance(value, Mapping):                                    # a list property whose only child is an item list
            return listify(value)
    if value is None or value == ['empty', 'list']:
        return []
    return list(value) if isinstance(value, list) else []


def mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def text_of(value: Any, default: str = '') -> str:
    return value if isinstance(value, str) else default


def number(value: Any, default: float = 0.0) -> float:
    return float(value) if finite(value) else default


def js_text(value: Any) -> str:
    """JavaScript's ``String(value)`` for the scalars a record holds."""
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return js_number(value)
    return str(value)


def json_text(value: Any) -> str:
    """JavaScript's ``JSON.stringify`` of a parsed value: no spaces, numbers as JavaScript writes them (``2.0`` is ``2``), non-finite numbers ``null``."""
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return js_number(value) if finite(value) else 'null'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, Mapping):
        return '{' + ','.join('%s:%s' % (json.dumps(str(k), ensure_ascii=False), json_text(v)) for k, v in value.items()) + '}'
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(json_text(v) for v in value) + ']'
    return json.dumps(value, ensure_ascii=False)


def path_value(value: Any, dotted: str) -> Any:
    node = value
    for part in dotted.split('.'):
        node = node.get(part) if isinstance(node, Mapping) else None
    return node


def unique_values(values: Sequence[Any]) -> list[Any]:
    out: list[Any] = []
    for value in values:
        if not any(type(value) is type(o) and value == o for o in out):
            out.append(value)
    return out


def total(values: Sequence[float]) -> float:
    return float(sum(values))


def rid(record: parse.Record) -> str:
    """The identity a reference names: the ``id`` property, else the declared name."""
    value = record.props.get('id')
    return value if isinstance(value, str) and value else record.id


def title_of(record: parse.Record) -> str:
    """The text drawn for a record: an explicit title (even an empty one), else its name, else a placeholder naming its role."""
    title = record.props.get('title')
    if isinstance(title, str):
        return title
    name = text_of(record.props.get('name')) or record.id
    if name:
        return name
    return '<table>' if record.role in ('entity', 'table') else '<%s>' % (record.role or 'item')


def wrap_cell(value: Any, width: float, measure: Callable[[str], float], max_lines: int = 6) -> list[str]:
    """A text cut into lines between words (or after a slash); a word wider than the width stands alone on its line. U+2028 starts a new line."""
    text = '' if value is None else (json_text(value) if isinstance(value, (dict, list)) else js_text(value))
    if ' ' in text:
        lines = [l for part in text.split(' ') for l in wrap_cell(part, width, measure, 10 ** 9)]
        cap = max(1, int(max_lines))
        if len(lines) <= cap:
            return lines
        kept = lines[:cap]
        last = kept[cap - 1]
        while last and measure(last + '…') > width:
            last = last[:-1]
        kept[cap - 1] = last + '…'
        return kept
    normalized = re.sub(r'\r\n?|\n', ' ', text)
    output: list[str] = []
    line = ''
    for word in re.findall(r'[^\s/]*/\s*|[^\s/]+\s*|\s+', normalized) or ['']:
        if line and measure((line + word).rstrip()) > width:
            output.append(line.rstrip())
            line = ''
        if not line and not word.strip():
            continue
        line += word
    if line or not output:
        output.append(line.rstrip())
    cap = max(1, int(max_lines))
    lines = output[:cap]
    if len(output) > cap:
        last = lines[cap - 1]
        while last and measure(last + '…') > width:
            last = last[:-1]
        lines[cap - 1] = last + '…'
    return lines


def contrast(fill: str) -> str:
    normalized = '#' + ''.join(c + c for c in fill[1:]) if re.fullmatch(r'#[0-9a-fA-F]{3}', fill) else fill
    hexed = re.fullmatch(r'#([0-9a-fA-F]{6})', normalized)
    rgb = re.fullmatch(r'rgb\((\d+),\s*(\d+),\s*(\d+)\)', fill)
    channels = [int(hexed.group(1)[i:i + 2], 16) for i in (0, 2, 4)] if hexed else [int(g) for g in rgb.groups()] if rgb else []
    return '#ffffff' if channels and channels[0] * .299 + channels[1] * .587 + channels[2] * .114 < 145 else '#243449'


# -- the scene ---------------------------------------------------------------------------------------------------------------------------------------------
class SurfaceScene(DataScene):
    """A :class:`DataScene` that also knows the relations and views, the view's own record and the drawing helpers every surface shares."""

    def __init__(self, props: Mapping[str, Any], records: Mapping[str, parse.Record], bounds: Mapping[str, float], ratio: float, selection: Sequence[str],
                 project_child: Callable[[parse.Record, Mapping[str, float]], Any] | None = None, selections: Mapping[str, parse.Record] | None = None) -> None:
        options = dict(mapping(mapping(props.get('projection')).get('options')))
        if 'records' in options:
            options['records'] = listify(options['records'])
        for key in ('filter', 'order'):
            if key in options:
                options[key] = listify(options[key])
        super().__init__(options, records, selection, bounds, ratio)
        self.props = props
        self.selections: Mapping[str, parse.Record] = selections or {}      # the document's named selection rules, by name
        self.view = parse.Record('view', text_of(props.get('id')), text_of(props.get('profile')), dict(props))
        self.profile = text_of(props.get('profile'))
        self.project_child = project_child
        by_id: dict[str, parse.Record] = {}
        for record in records.values():
            by_id.setdefault(rid(record), record)
        self.by_id = by_id

    # records
    def lookup(self, reference: Any) -> parse.Record | None:
        if isinstance(reference, str):
            return next((r for r in self.records.values() if r.id == reference or rid(r) == reference), None)
        ref = mapping(reference)
        if isinstance(ref.get('id'), str) and ref['id']:
            return self.by_id.get(ref['id'])
        if isinstance(ref.get('name'), str) and ref['name']:
            return next((r for r in self.records.values() if r.id == ref['name']), None)
        return None

    def setting(self, key: str) -> Any:
        return self.settings.get(key)

    # drawing helpers
    def scale_factor(self) -> float:
        return self.ratio

    def lines(self, text: str, width: float, size: float) -> list[str]:
        out: list[str] = []
        for paragraph in re.split(r'\r?\n', text):
            out.extend(wrap_cell(paragraph, max(1.0, width), lambda value: self.measure(value, size), 500) if paragraph else [''])
        return out

    def surface_bounds(self, width: float, height: float) -> dict[str, float]:
        """The surface takes the size of its content, never less than the size the view asks for; this replaces the allocated size."""
        self.extent_w = max(width, number(self.settings.get('width')))
        self.extent_h = max(height, number(self.settings.get('height')))
        return {'x': self.bounds['x'], 'y': self.bounds['y'], 'width': self.extent_w, 'height': self.extent_h}


def block(lines: Sequence[str], x: float, baseline: float, size: float, line_height: float, **paint: Any) -> list[dict[str, Any]]:
    return [label(value, x, baseline + index * line_height, size, **paint) for index, value in enumerate(lines)]


def _b(x: float, y: float, width: float, height: float) -> dict[str, float]:
    return {'x': x, 'y': y, 'width': width, 'height': height}


# -- matrix ----------------------------------------------------------------------------------------------------------------------------------------------------
def threshold_index(encoding: Mapping[str, Any], value: float, values: Sequence[Any]) -> int:
    boundaries = [b for b in listify(encoding.get('boundaries')) if finite(b)]
    rng = mapping(encoding.get('range'))
    numeric = [v for v in values if finite(v)]
    if boundaries:
        if value == boundaries[-1]:
            return len(boundaries) - 2
        return next((i for i, b in enumerate(boundaries) if i < len(boundaries) - 1 and b <= value < boundaries[i + 1]), -1)
    low = number(rng.get('min'), number(mapping(encoding.get('domain')).get('min'), min([*numeric, 0.0])))
    high = number(rng.get('max'), number(mapping(encoding.get('domain')).get('max'), max([*numeric, 1.0])))
    return 0 if value < low else 1 if value < high else 2


def matrix_encoding(encoding: Mapping[str, Any], values: Sequence[Any]) -> Callable[[Any], str]:
    """The colour of a heatmap cell; a missing value never has a colour (never zero)."""
    mode = text_of(encoding.get('mode'), 'numeric')
    palette = [c for c in listify(encoding.get('colors')) if isinstance(c, str)]
    named = text_of(encoding.get('scale'), 'blue')
    if mode not in ('numeric', 'categorical', 'threshold'):
        raise SurfaceError('Heatmap mode must be numeric, categorical or threshold.')
    if any(not isinstance(c, str) or not re.fullmatch(r'#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})', c) for c in listify(encoding.get('colors'))):
        raise SurfaceError('Heatmap colors must be #rgb or #rrggbb.')
    if named not in ('blue', 'diverging', 'linear'):
        raise SurfaceError('Heatmap scale must be blue, diverging or linear.')
    numeric = [v for v in values if finite(v)]
    domain = mapping(encoding.get('domain'))
    has_domain = bool(domain)
    if has_domain and (not finite(domain.get('min')) or not finite(domain.get('max')) or domain['min'] >= domain['max']):
        raise SurfaceError('Heatmap numeric domain must be finite and increasing.')
    minimum = number(domain.get('min'), min([*numeric, 0.0]))
    maximum = number(domain.get('max'), max([*numeric, 1.0]))

    def ramp(fraction: float) -> str:
        steps = palette if len(palette) >= 2 else (['#2166ac', '#f7f7f7', '#b2182b'] if named == 'diverging' else ['#E5F0FB', '#225784'])
        position = max(0.0, min(1.0, fraction)) * (len(steps) - 1)
        index = min(len(steps) - 2, math.floor(position))
        ratio = position - index

        def parse_colour(colour: str) -> list[int] | None:
            full = '#' + ''.join(c + c for c in colour[1:]) if re.fullmatch(r'#[0-9a-fA-F]{3}', colour) else colour
            return [int(full[o:o + 2], 16) for o in (1, 3, 5)] if re.fullmatch(r'#[0-9a-fA-F]{6}', full) else None
        a, b = parse_colour(steps[index]), parse_colour(steps[index + 1])
        if not a or not b:
            return steps[_js_round(position)]
        return 'rgb(%s)' % ','.join(str(_js_round(a[c] * (1 - ratio) + b[c] * ratio)) for c in range(3))
    if mode == 'categorical':
        given = encoding.get('labels')
        labels = listify(given) if isinstance(given, (list, Mapping)) else unique_values(values)
        if (not labels or len(labels) > 12 or any(not isinstance(v, (str, bool)) and not finite(v) for v in labels) or len(unique_values(labels)) != len(labels)):
            raise SurfaceError('Categorical heatmaps require 1..12 distinct finite scalar labels.')

        def categorical(value: Any) -> str:
            index = next((i for i, l in enumerate(labels) if type(l) is type(value) and l == value), -1)
            if index < 0:
                raise SurfaceError('Heatmap value is outside the declared labels.')
            return palette[index % len(palette)] if palette else ramp(.5 if len(labels) == 1 else index / (len(labels) - 1))
        return categorical
    boundaries = listify(encoding.get('boundaries'))
    if boundaries and (len(boundaries) < 2 or len(boundaries) > 13 or any(not finite(v) or (i > 0 and v <= boundaries[i - 1]) for i, v in enumerate(boundaries))):
        raise SurfaceError('Threshold boundaries require 2..13 strictly increasing finite numbers.')
    rng = mapping(encoding.get('range'))
    if mode == 'threshold' and not boundaries and rng and (not finite(rng.get('min')) or not finite(rng.get('max')) or rng['min'] >= rng['max']):
        raise SurfaceError('Threshold range must be finite and increasing.')

    def colour(value: Any) -> str:
        if not finite(value):
            raise SurfaceError('Numeric and threshold heatmap cells require finite values.')
        if has_domain and (value < minimum or value > maximum):
            raise SurfaceError('Heatmap value is outside the declared domain.')
        if mode == 'numeric':
            return ramp(.5 if minimum == maximum else scale([minimum, maximum], [0, 1])(value))
        if boundaries:
            if value < boundaries[0] or value > boundaries[-1]:
                raise SurfaceError('Heatmap value is outside the declared boundaries.')
            index = len(boundaries) - 2 if value == boundaries[-1] else next(i for i, b in enumerate(boundaries) if i < len(boundaries) - 1 and b <= value < boundaries[i + 1])
            return palette[index] if index < len(palette) else ramp(.5 if len(boundaries) == 2 else index / (len(boundaries) - 2))
        index = 0 if value < number(rng.get('min'), minimum) else 1 if value < number(rng.get('max'), maximum) else 2
        return palette[index] if index < len(palette) else ramp(index / 2)
    return colour


def _js_round(value: float) -> int:
    return math.floor(value + 0.5)


def draw_matrix(scene: SurfaceScene) -> None:
    settings, profile = scene.settings, scene.profile
    row_refs, column_refs = listify(settings.get('rows')), listify(settings.get('columns'))
    rows = [scene.lookup(r) for r in row_refs]
    columns = [scene.lookup(r) for r in column_refs]
    if any(r is None for r in rows) or any(c is None for c in columns) or not rows or not columns:
        scene.issue('Matrix requires ordered, resolved row and column references.')
        return
    if len(columns) > 40 or len(rows) * len(columns) > 5000:
        scene.issue('Matrix exceeds 40 columns or 5,000 cells.')
        return
    if len({rid(r) for r in rows}) != len(rows) or len({rid(c) for c in columns}) != len(columns):
        scene.issue('Matrix axes cannot repeat references.')
        return
    relation_role = text_of(settings.get('relation'))
    if not relation_role:
        scene.issue('Choose the matrix relation role.')
        return
    cells: dict[tuple[int, int], list[parse.Record]] = {}
    for relation in [r for r in scene.records.values() if r.kind == 'relation' and r.role == relation_role]:
        ends = [scene.lookup({'id': e}) for e in relation.endpoints]
        if len(ends) < 2 or not ends[0] or not ends[1]:
            continue
        row = next((i for i, r in enumerate(rows) if rid(r) == rid(ends[0])), -1)
        column = next((i for i, c in enumerate(columns) if rid(c) == rid(ends[1])), -1)
        if row < 0 or column < 0:
            continue
        cells.setdefault((row, column), []).append(relation)
    strategy = profile in ('matrix.bcg@1', 'matrix.ansoff@1', 'matrix.tows@1')
    duplicate_mode = text_of(settings.get('duplicates'), 'join' if strategy or profile == 'matrix.storymap@1' else 'error')
    if profile in ('matrix.raci@1', 'matrix.crud@1') and duplicate_mode != 'error':
        scene.issue('Responsibility and CRUD cells cannot merge duplicate assignments.')
        return
    if strategy and (len(rows) != 2 or len(columns) != 2):
        scene.issue('Strategy matrices require exactly two rows and two columns.')
        return
    value_key = text_of(settings.get('value'), 'value')

    def raw_value(relation: parse.Record) -> Any:
        extra = path_value(relation.props, 'metadata.x_record')
        return value_at({**relation.props, **(extra if isinstance(extra, Mapping) else {})}, value_key)
    values = [raw_value(r) for rs in cells.values() for r in rs]
    encoding = mapping(settings.get('encoding'))
    used_stories: set[str] = set()
    heatmap = profile == 'matrix.heatmap@1'
    heat_colour: Callable[[Any], str] = lambda value: '#f1f5f9'
    if heatmap:
        try:
            if any(len(c) > 1 for c in cells.values()):
                raise SurfaceError('Encoded heatmap cells require exactly one contribution.')
            heat_colour = matrix_encoding(encoding, values)
        except SurfaceError as error:
            scene.issue(str(error))
            return
    texts: list[list[str]] = []
    failed: set[str] = set()                                                  # the cells with an error: they are outlined in red
    for ri, row in enumerate(rows):
        accountable = responsible = 0
        row_texts: list[str] = []
        for ci in range(len(columns)):
            contributors = cells.get((ri, ci), [])
            fail = lambda ri=ri, ci=ci: failed.add('%d:%d' % (ri, ci))
            if len(contributors) > 1 and duplicate_mode == 'error':
                fail()
                scene.issue('Duplicate matrix assignments are not permitted.', 'SBN-MATRIX-DUPLICATE', 'error', rid(contributors[1]))
            result: list[str] = []
            for relation in contributors:
                metadata = mapping(relation.props.get('metadata'))
                raw = path_value(metadata, 'x_assignment.code') if profile in ('matrix.raci@1', 'matrix.crud@1') else raw_value(relation)
                if profile == 'matrix.raci@1':
                    if text_of(raw) not in ('R', 'A', 'C', 'I'):
                        fail()
                        scene.issue('RACI assignment must be R, A, C or I.')
                    if raw == 'A':
                        accountable += 1
                    if raw == 'R':
                        responsible += 1
                if profile == 'matrix.crud@1' and (not isinstance(raw, str) or not re.fullmatch(r'[CRUD]+', raw) or len(set(raw)) != len(raw)):
                    fail()
                    scene.issue('CRUD assignment contains invalid or repeated letters.')
                if profile == 'matrix.storymap@1':
                    story = scene.lookup(path_value(metadata, 'x_story.task'))
                    if not story or story.role != 'analysis.task':
                        fail()
                        scene.issue('Story cells must reference an analysis.task.')
                        result.append('')
                        continue
                    if rid(story) in used_stories:
                        fail()
                        scene.issue('A story appears in more than one cell or release.')
                    used_stories.add(rid(story))
                    result.append(title_of(story))
                    continue
                if heatmap and encoding.get('mode') == 'threshold' and finite(raw):
                    band = (listify(encoding.get('labels')) + [None] * 64)[threshold_index(encoding, raw, values)]
                    if isinstance(band, str):
                        result.append('%s · %s' % (band, js_text(raw)))
                        continue
                result.append(title_of(relation) if raw is None else json_text(raw) if isinstance(raw, (dict, list)) else js_text(raw))
            if duplicate_mode == 'first':
                result = result[:1]
            elif duplicate_mode == 'last':
                result = result[-1:]
            elif duplicate_mode == 'sum' and contributors:
                raw_values = [raw_value(r) for r in contributors]
                if any(not finite(v) for v in raw_values):
                    fail()
                    scene.issue('Summed matrix cells require finite numbers without string coercion.')
                    result = ['—']
                else:
                    result = [js_text(total([v for v in raw_values if finite(v)]))]
            row_texts.append(' / '.join(result) or ('— no record' if heatmap else '—'))
        if profile == 'matrix.raci@1' and (accountable != 1 or responsible < 1):
            scene.issue('RACI row %s needs exactly one A and at least one R.' % title_of(row), 'SBN-RACI-COMPLETE', 'warning', rid(row))
        texts.append(row_texts)
    s = scene.ratio
    cell_size = 13 if profile == 'matrix.relations@1' or heatmap else 17
    read = grid_module.read_grid(settings.get('grid'), s, grid_module.GridDefaults(
        padding={'x': 12, 'y': 12}, gap=0, row_min=0, col_min=80, align='center', valign='middle', line_height=1.4,
        head_font=grid_module.GridFont(size=13, weight=600), row_header_font=grid_module.GridFont(size=13, weight=600), border_color='#cbd5e1'))
    if isinstance(read, str):
        scene.issue(read)
        return
    grid = read
    pad_l, pad_r, pad_t, pad_b = grid.pad_l, grid.pad_r, grid.pad_t, grid.pad_b
    body_size = grid.font.size if grid.font.size is not None else cell_size
    body_weight = grid.font.weight if grid.font.weight is not None else 600
    body_line = body_size * (grid.line_height if grid.line_height is not None else 1.4)
    head_font, row_font = grid.header.font, grid.row_header.font
    head_size = head_font.size if head_font.size is not None else 13
    head_weight = head_font.weight if head_font.weight is not None else 600
    row_size = row_font.size if row_font.size is not None else 13
    row_weight = row_font.weight if row_font.weight is not None else 600
    corner_size = max(8, head_size - 2)
    if any(index >= len(columns) for index in grid.columns):
        scene.issue('A grid column index is beyond the last column.')
        return
    if grid.fields:
        scene.issue('The columns of a matrix are named by their index.')
        return
    if grid_module.gantt_only(grid):
        scene.issue(grid_module.GANTT_ONLY)
        return
    # merged cells: a declared span of body cells; the cell shows the text of its top left cell
    merges: dict[str, tuple[int, int]] = {}
    covered: set[str] = set()
    for place, cell in grid.positional.items():
        r, c = (int(v) for v in place.split(':'))
        rowspan, colspan = cell.rowspan or 1, cell.colspan or 1
        if r >= len(rows) or c >= len(columns):
            scene.issue('A grid cell is outside the grid.')
            return
        if rowspan == 1 and colspan == 1:
            continue
        if r + rowspan > len(rows) or c + colspan > len(columns):
            scene.issue('A merged cell goes beyond the grid.')
            return
        for rr in range(r, r + rowspan):
            for cc in range(c, c + colspan):
                key = '%d:%d' % (rr, cc)
                if key in covered:
                    scene.issue('Merged cells overlap.')
                    return
                covered.add(key)
        merges[place] = (rowspan, colspan)
    head = 1 if grid.header.visible else 0
    heading = MATRIX_HEADINGS.get(profile, 'MATRIX')
    table_cells: list[grid_module.TableCell] = []
    cell_list: list[tuple[int, int, int, int, int]] = []
    if head:
        table_cells.append(grid_module.TableCell(0, 0, 1, 1, heading, corner_size, 600, corner_size + 6))
        for ci, column in enumerate(columns):
            own = grid.columns.get(ci)
            table_cells.append(grid_module.TableCell(0, ci + 1, 1, 1, own.title if own is not None and own.title is not None else title_of(column), head_size, head_weight, head_size + 6))
    for ri, row in enumerate(rows):
        table_cells.append(grid_module.TableCell(ri + head, 0, 1, 1, title_of(row), row_size, row_weight, row_size + 6))
    for ri in range(len(rows)):
        for ci in range(len(columns)):
            key = '%d:%d' % (ri, ci)
            merge = merges.get(key)
            if key in covered and merge is None:
                continue
            rowspan, colspan = merge if merge else (1, 1)
            cell_list.append((ri, ci, rowspan, colspan, len(table_cells)))
            own = grid.columns.get(ci)
            table_cells.append(grid_module.TableCell(ri + head, ci + 1, rowspan, colspan, texts[ri][ci], body_size, body_weight, body_line, own.wrap if own is not None else None))
    measure = lambda value, size=12, weight=400: fonts.text_width(value, 'sans', size * s, weight)
    available = number(settings.get('width'), scene.bounds['width'])
    specs = [grid.row_header_width, *[(grid.columns[i].width if i in grid.columns and grid.columns[i].width is not None else grid.column_width) for i in range(len(columns))]]

    def row_spec(row: int) -> grid_module.Size:
        if row < head:
            return grid.header.height
        own = grid.rows.get(row - head)
        return own.height if own is not None and own.height is not None else grid.row_height
    target = None if grid.width is None else grid.width.value if grid.width.mode == 'fixed' else available
    layout = grid_module.layout_table(measure, grid, grid_module.TableSpec(
        columns=len(columns) + 1, rows=len(rows) + head, cells=table_cells, specs=specs, row_spec=row_spec, target=target, pad_l=pad_l, pad_r=pad_r, pad_t=pad_t, pad_b=pad_b,
        gap_x=grid.gap_x, gap_y=grid.gap_y, min_height=number(settings.get('height'), 0) or None))
    x0, y0 = scene.bounds['x'], scene.bounds['y']
    col_x = lambda c: x0 + total(layout.widths[:c]) + grid.gap_x * c
    row_y = lambda r: y0 + total(layout.heights[:r]) + grid.gap_y * r
    span_width = lambda c, n: total(layout.widths[c:c + n]) + grid.gap_x * (n - 1)
    span_height = lambda r, n: total(layout.heights[r:r + n]) + grid.gap_y * (n - 1)
    width = span_width(0, len(columns) + 1)
    caption_text = MATRIX_CAPTIONS.get(profile, '')
    caption_width = max(width, min(320 * s, max([0.0, *[scene.measure(line, 11) for line in re.split(r'\r?\n', caption_text)]])) + 24 * s)
    caption = scene.lines(caption_text, caption_width - 24 * s, 11)
    grid_bottom = y0 + total(layout.heights) + grid.gap_y * max(0, len(rows) + head - 1)
    scene.surface_bounds(max(width, caption_width), grid_bottom - y0 + (len(caption) * 16 + 24) * s)
    make = lambda value, x, y, size, style: label(value, x, y, size, **style)

    def text_of_cell(box_: Mapping[str, float], line_list: Sequence[str], size: float, weight: float, line_height: float, align: str, valign: str, style: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The lines of a cell in its box: aligned across and down, the baseline a third of a size below the middle of its line."""
        block_height = len(line_list) * line_height
        offset = (box_['height'] - block_height) / 2 if valign == 'middle' else box_['height'] - block_height - pad_b if valign == 'bottom' else pad_t
        out: list[dict[str, Any]] = []
        for k, line in enumerate(line_list):
            out.extend(grid_module.aligned_line(measure, line, box_['x'] + pad_l, box_['width'] - (pad_l + pad_r), align, k == len(line_list) - 1,
                                                box_['y'] + max(0, offset) + k * line_height + line_height / 2 + size * .35, size, style, weight, make))
        return out
    outline = grid_module.outline_paint(grid)
    stroke = grid_module.outline_colour(grid)
    stripe = lambda ri: (grid.stripe_odd or '#ffffff') if ri % 2 == 0 else (grid.stripe_even or '#f5f7fb')
    if head:
        b = _b(col_x(0), row_y(0), layout.widths[0], layout.heights[0])
        scene.add('Matrix heading', b, [box(b, grid.header.background or '#f5f7fb', stroke, **outline),
                                        *text_of_cell(b, layout.lines[0], corner_size, 600, corner_size + 6, grid.header.align, grid.header.valign,
                                                      {**({'fill': head_font.color} if head_font.color else {}), 'font-weight': 600})])
        for ci, column in enumerate(columns):
            cb = _b(col_x(ci + 1), row_y(0), layout.widths[ci + 1], layout.heights[0])
            own = grid.columns.get(ci)
            scene.add(own.title if own is not None and own.title is not None else title_of(column), cb,
                      [box(cb, grid.header.background or '#f5f7fb', stroke, **outline),
                       *text_of_cell(cb, layout.lines[ci + 1], head_size, head_weight, head_size + 6, grid.header.align, grid.header.valign,
                                     {'font-weight': head_weight, **({'fill': head_font.color} if head_font.color else {})})], rid(column))
    for ri, row in enumerate(rows):
        rb = _b(col_x(0), row_y(ri + head), layout.widths[0], layout.heights[ri + head])
        index_of_row = next(i for i, c in enumerate(table_cells) if c.row == ri + head and c.column == 0)
        own_row = grid.rows.get(ri)
        row_fill = (own_row.background if own_row is not None else None) or grid.row_header.background or stripe(ri)
        scene.add(title_of(row), rb, [box(rb, row_fill, stroke, **outline),
                                      *text_of_cell(rb, layout.lines[index_of_row], row_size, row_weight, row_size + 6, grid.row_header.align, grid.row_header.valign,
                                                    {'font-weight': row_weight, **({'fill': row_font.color} if row_font.color else {})})], rid(row))
    for ri, ci, rowspan, colspan, index in cell_list:
        contributors = [r for dr in range(rowspan) for dc in range(colspan) for r in cells.get((ri + dr, ci + dc), [])]
        anchor = cells.get((ri, ci), [])
        b = _b(col_x(ci + 1), row_y(ri + head), span_width(ci + 1, colspan), span_height(ri + head, rowspan))
        place, column, row_override = grid.positional.get('%d:%d' % (ri, ci)), grid.columns.get(ci), grid.rows.get(ri)
        background = ((place.background if place else None) or (row_override.background if row_override else None) or (column.background if column else None) or stripe(ri))
        if heatmap and anchor:
            try:
                background = heat_colour(raw_value(anchor[0]))
            except SurfaceError as error:
                failed.add('%d:%d' % (ri, ci))
                scene.issue(str(error))
        align = (place.align if place and place.align else None) or (column.align if column and column.align else None) or grid.align
        valign = (place.valign if place and place.valign else None) or (column.valign if column and column.valign else None) or grid.valign
        ink = contrast(background) if heatmap and anchor else (place.color if place and place.color else None) or grid.font.color or '#243449'
        failed_cell = '%d:%d' % (ri, ci) in failed
        scene.add('%s / %s: %s' % (title_of(rows[ri]), title_of(columns[ci]), texts[ri][ci]), b,
                  [box(b, background, stroke, **outline),
                   *text_of_cell(b, layout.lines[index], body_size, body_weight, body_line, align, valign, {'fill': ink, 'font-weight': body_weight}),
                   *([box(_b(b['x'] + 1, b['y'] + 1, b['width'] - 2, b['height'] - 2), 'none', '#dc2626', **{'stroke-width': 2})] if failed_cell else [])],
                  rid(anchor[0]) if anchor else rid(rows[ri]), [rid(rows[ri]), rid(columns[ci]), *[rid(r) for r in contributors]],
                  'Row-to-column assignment; a missing cell is not zero or an implied relation.')
    legend_height = matrix_legend(scene, encoding, values, heat_colour, col_x(1), grid_bottom + 18 * s, width - layout.widths[0]) + 30 * s if heatmap else 0.0
    footer = _b(x0, grid_bottom + legend_height, max(width, caption_width), (len(caption) * 16 + 24) * s)
    scene.add('Matrix interpretation', footer, block(caption, x0 + 12 * s, footer['y'] + 20 * s, 11, 16 * s))


def matrix_legend(scene: SurfaceScene, encoding: Mapping[str, Any], values: Sequence[Any], colour: Callable[[Any], str], x: float, y: float, width: float) -> float:
    s = scene.ratio
    mode = text_of(encoding.get('mode'), 'numeric')
    numeric = [v for v in values if finite(v)]
    domain = mapping(encoding.get('domain'))
    minimum = number(domain.get('min'), min([*numeric, 0.0]))
    maximum = number(domain.get('max'), max([*numeric, 1.0]))
    prims: list[dict[str, Any]] = []
    height = 44 * s
    if mode == 'numeric':
        w = min(width - 12 * s, 360 * s)
        for i in range(64):
            prims.append(box(_b(x + i * w / 64, y, w / 64 + .1, 12 * s), _safe(colour, minimum + (maximum - minimum) * i / 63), 'none'))
        for i in range(5):
            value = minimum + (maximum - minimum) * i / 4
            tx = x + w * i / 4
            prims.append(path('M%s,%sv%s' % (_n(tx), _n(y + 12 * s), _n(5 * s))))
            prims.append(label(number_label(value), tx, y + 31 * s, 11, **{'text-anchor': 'start' if i == 0 else 'end' if i == 4 else 'middle'}))
    else:
        boundaries = [b for b in listify(encoding.get('boundaries')) if finite(b)]
        rng = mapping(encoding.get('range'))
        entries: list[tuple[Any, str]]
        labels = listify(encoding.get('labels'))
        if mode == 'categorical':
            entries = [(v, js_text(v)) for v in (labels if isinstance(encoding.get('labels'), (list, Mapping)) else unique_values(values))]
        elif boundaries:
            entries = []
            for i, b in enumerate(boundaries[:-1]):
                last = i == len(boundaries) - 2
                closing = ']' if last else ')'
                text = ('%s [%s, %s%s' % (labels[i], js_text(b), js_text(boundaries[i + 1]), closing) if i < len(labels) and isinstance(labels[i], str)
                        else '%s–%s%s' % (js_text(b), js_text(boundaries[i + 1]), ' inclusive' if last else ''))
                entries.append(((b + boundaries[i + 1]) / 2, text))
        else:
            low, high = number(rng.get('min'), minimum), number(rng.get('max'), maximum)
            entries = [(low - 1, 'Below %s' % js_text(low)), ((low + high) / 2, '%s–%s' % (js_text(low), js_text(high))), (high, '%s and above' % js_text(high))]
        tx, ty, row_height = x, y, 22 * s
        for value, text in entries:
            wrapped = scene.lines(text, width - 30 * s, 11)
            item_width = min(width, scene.measure(text, 11) + 30 * s)
            if tx > x and tx + item_width > x + width:
                tx, ty, row_height = x, ty + row_height, 22 * s
            row_height = max(row_height, len(wrapped) * 16 * s + 6 * s)
            height = max(height, ty - y + row_height)
            prims.append(box(_b(tx, ty, 12 * s, 12 * s), _safe(colour, value), 'none'))
            prims.extend(block(wrapped, tx + 18 * s, ty + 11 * s, 11, 16 * s))
            tx += item_width
    scene.add('Heatmap scale', _b(x, y, width, height), prims)
    return height


def _safe(colour: Callable[[Any], str], value: Any) -> str:
    try:
        return colour(value)
    except SurfaceError:
        return '#f1f5f9'


# -- panels and canvases ----------------------------------------------------------------------------------------------------------------------------------------
@dataclass
class Panel:
    id: str
    title: str
    row: int
    column: int
    colspan: int
    rowspan: int
    items: list[parse.Record] = field(default_factory=list)
    source: parse.Record | None = None
    child: parse.Record | None = None


def _whole(value: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and float(value).is_integer()


def draw_panels(scene: SurfaceScene) -> None:
    profile, settings = scene.profile, scene.settings
    template = TEMPLATES.get(profile)
    columns = number(settings.get('columns'), template[0] if template else 1)
    panels: list[Panel] = []
    if not _whole(columns) or columns < 1 or columns > 12:
        scene.issue('Panels require 1..12 grid columns.')
        return
    columns = int(columns)
    for index, raw in enumerate(listify(settings.get('panels'))):
        inclusion = mapping(raw)
        if inclusion.get('condition') is False:
            continue
        if 'condition' in inclusion and inclusion['condition'] is not True:
            scene.issue('Conditional panel inclusion needs supplied evaluation evidence.')
            continue
        source = scene.lookup(inclusion.get('target'))
        if not source:
            scene.issue('Panel target does not resolve.')
            continue
        metadata = mapping(path_value(source.props, 'metadata.x_record'))
        defaults = next((p for p in (template[1] if template else []) if p[0] in (metadata.get('id'), source.id, rid(source))), None)
        panel_id = '%s:panel:%d' % (rid(scene.view), index) if inclusion.get('kind') == 'view' else text_of(metadata.get('id'), source.id)
        item_refs = listify(metadata.get('items'))
        items = [r for r in (scene.lookup(ref) for ref in item_refs) if r]
        if len(items) != len(item_refs):
            scene.issue('Panel content reference does not resolve.')
        placement = {**metadata, **mapping(inclusion.get('layout'))}
        panel = Panel(panel_id, text_of(inclusion.get('title'), title_of(source)), number(placement.get('row'), defaults[2] if defaults else index // columns),
                      number(placement.get('column'), defaults[3] if defaults else index % columns), number(placement.get('colspan'), defaults[4] if defaults else 1),
                      number(placement.get('rowspan'), defaults[5] if defaults else 1), items, source)
        if source.kind == 'view' and inclusion.get('kind') == 'view':
            panel.child = source
        if panel.child and items:
            scene.issue('A composed panel contains item references or a child view, never both.')
        panels.append(panel)
    if not panels and template:
        panels.extend(Panel(i, t, r, c, cs, rs, [], scene.view) for i, t, r, c, cs, rs in template[1])
    if len(panels) > 80 or any(not all(_whole(v) for v in (p.row, p.column, p.colspan, p.rowspan)) or p.row < 0 or p.row > 100 or p.column < 0 or p.colspan < 1 or p.rowspan < 1
                               or p.row + p.rowspan > 101 or p.column + p.colspan > columns for p in panels):
        scene.issue('Panel bounds or spans are outside the declared grid.')
        return
    occupied: set[tuple[int, int]] = set()
    for p in panels:
        for yy in range(int(p.row), int(p.row + p.rowspan)):
            for xx in range(int(p.column), int(p.column + p.colspan)):
                if (xx, yy) in occupied:
                    scene.issue('Panel grid cells overlap.')
                occupied.add((xx, yy))
    if template and any(not any(p.id == t[0] for p in panels) for t in template[1]):
        scene.issue('Required canvas panels are missing.')
    if scene.unavailable:
        return
    if profile == 'panels.venn@1':
        draw_venn(scene, panels)
        return
    if profile == 'panels.pyramid@1':
        panels.sort(key=lambda p: p.row)
        if len(panels) < 3 or len(panels) > 5 or columns != 1 or any(p.row != i or p.column != 0 or p.colspan != 1 or p.rowspan != 1 for i, p in enumerate(panels)):
            scene.issue('Pyramid requires three to five contiguous one-column bands.')
            return
        draw_pyramid(scene, panels)
        return
    s = scene.ratio
    read = grid_module.read_grid(settings.get('grid'), s, grid_module.GridDefaults(padding=18, gap=22, row_min=120 if profile.startswith('canvas.') else 0))
    if isinstance(read, str):
        scene.issue(read)
        return
    grid = read
    pad_l, pad_r, pad_t, pad_b, gap_x, gap_y = grid.pad_l, grid.pad_r, grid.pad_t, grid.pad_b, grid.gap_x, grid.gap_y
    row_count = max(1, *[int(p.row + p.rowspan) for p in panels]) if panels else 1
    if any(index >= columns for index in grid.columns):
        scene.issue('A grid column index is beyond the last column.')
        return
    if any(not any(p.id == key for p in panels) for key in grid.cells):
        scene.issue('A grid cell names a panel that is not in the grid.')
        return
    if grid.fields:
        scene.issue('The columns of a panel grid are named by their index.')
        return
    if grid.positional:
        scene.issue('A grid cell of a panel grid names its panel by its id.')
        return
    if grid_module.gantt_only(grid):
        scene.issue(grid_module.GANTT_ONLY)
        return
    child_sizes: dict[int, Mapping[str, float]] = {}
    for p in [p for p in panels if p.child]:
        if profile != 'panels.composed@1' or (p.child.props.get('profile') or p.child.role) == 'panels.composed@1' or rid(p.child) == rid(scene.view):
            scene.issue('Only one child-view level is permitted in composed panels.')
            continue
        if scene.project_child is None:
            scene.issue('Child-view projection adapter is unavailable.')
            continue
        child = scene.project_child(p.child, _b(scene.bounds['x'], scene.bounds['y'], 1050 * s, 650 * s))
        child_sizes[id(p)] = child['bounds']
    head_font = grid.header.font
    head_size = head_font.size if head_font.size is not None else 14
    head_weight = head_font.weight if head_font.weight is not None else 700
    body_size = grid.font.size if grid.font.size is not None else 12
    title_size = body_size + 2
    body_line, title_line, head_line = body_size * 1.5, title_size + 6, head_size + 6
    measure = lambda value, size=12, weight=400: fonts.text_width(value, 'sans', size * s, weight)
    wrapped = lambda text, space, size, weight=400: grid_module.fit_lines(measure, grid, text, space, size, weight)

    def need_of(p: Panel) -> grid_module.TrackNeed:
        """The one-line and the widest-word widths of a panel's text, for sizing the tracks (section 3 of rendering-grid.md)."""
        pieces = [(p.title, head_size, head_weight)]
        for item in p.items:
            pieces.extend([(title_of(item), title_size, 600), (text_of(path_value(item.props, 'content.text')), body_size, 400)])
        pieces = [piece for piece in pieces if piece[0]]
        child = child_sizes.get(id(p))
        natural_text = max([0.0, *[measure(line, size, weight) for text, size, weight in pieces for line in re.split(r'\r?\n', text)]])
        natural = child['width'] if child is not None else natural_text
        word = child['width'] if child is not None else max([0.0, *[measure(w, size, weight) for text, size, weight in pieces for w in grid_module._words(text)]]) if grid.wrap else natural
        return grid_module.TrackNeed(int(p.column), int(p.colspan), natural + pad_l + pad_r, word + pad_l + pad_r)
    specs = [grid.columns[i].width if i in grid.columns and grid.columns[i].width is not None else grid.column_width for i in range(columns)]
    available = number(settings.get('width'), scene.bounds['width'])
    target = None if grid.width is None else grid.width.value if grid.width.mode == 'fixed' else available
    tracks = grid_module.track_widths(specs, [need_of(p) for p in panels], gap_x, target, grid.max_width)
    width = total(tracks) + gap_x * (columns - 1)
    track_left = lambda column: total(tracks[:column]) + gap_x * column

    def panel_width(p: Panel) -> float:
        return total(tracks[int(p.column):int(p.column + p.colspan)]) + gap_x * (p.colspan - 1)

    def align_of(p: Panel) -> str:
        own, col = grid.cells.get(p.id), grid.columns.get(int(p.column))
        return (own.align if own and own.align else None) or (col.align if col and col.align else None) or grid.align

    def valign_of(p: Panel) -> str:
        own, col = grid.cells.get(p.id), grid.columns.get(int(p.column))
        return (own.valign if own and own.valign else None) or (col.valign if col and col.valign else None) or grid.valign
    headings = {id(p): wrapped(p.title, panel_width(p) - pad_l - pad_r, head_size, head_weight) for p in panels}
    header_spec = grid.header.height

    def header_height(p: Panel) -> float:
        return header_spec.value if header_spec.mode == 'fixed' else max(header_spec.min, len(headings[id(p)]) * head_line + 24 * s)
    content = {id(p): [{'item': i, 'title': wrapped(title_of(i), panel_width(p) - pad_l - pad_r, title_size, 600),
                        'body': wrapped(text_of(path_value(i.props, 'content.text')), panel_width(p) - pad_l - pad_r, body_size)} for i in p.items] for p in panels}
    item_height = lambda c: len(c['title']) * title_line + (len(c['body']) * body_line if any(c['body']) else 0) + 25 * s

    def row_spec(row: int) -> grid_module.Size:
        own = grid.rows.get(row)
        return own.height if own is not None and own.height is not None else grid.row_height
    row_heights = [row_spec(r).value if row_spec(r).mode == 'fixed' else row_spec(r).min for r in range(row_count)]
    for p in sorted(panels, key=lambda p: p.rowspan):
        emotion = profile == 'panels.journey@1' and p.id == 'emotions'
        child_height = child_sizes[id(p)]['height'] if id(p) in child_sizes else None
        r0, r1 = int(p.row), int(p.row + p.rowspan)
        needed = header_height(p) + (220 * s if emotion else child_height + pad_t + pad_b if child_height is not None else 20 * s + total([item_height(c) for c in content[id(p)]]))
        flexible = [r for r in range(r0, r1) if row_spec(r).mode != 'fixed']
        existing = total(row_heights[r0:r1]) + gap_y * (p.rowspan - 1)
        extra = max(0.0, needed - existing)
        for r in flexible:
            row_heights[r] += extra / len(flexible)
    for r, height in enumerate(row_heights):
        spec = row_spec(r)
        if spec.mode == 'auto' and height > spec.max:
            row_heights[r] = spec.max
    minimum = number(settings.get('height'))
    current = total(row_heights) + gap_y * (row_count - 1)
    flexible_rows = [r for r in range(row_count) if row_spec(r).mode != 'fixed']
    if minimum > current and flexible_rows:
        for r in flexible_rows:
            row_heights[r] += (minimum - current) / len(flexible_rows)

    def row_top(row: int) -> float:
        return scene.bounds['y'] + total(row_heights[:row]) + row * gap_y
    scene.surface_bounds(width, total(row_heights) + gap_y * (row_count - 1) + 24 * s)
    frames: dict[int, dict[str, float]] = {}
    make = lambda value, x, y, size, style: label(value, x, y, size, **style)
    stroke, outline = grid_module.outline_colour(grid), grid_module.outline_paint(grid)
    for p in panels:
        r0, r1 = int(p.row), int(p.row + p.rowspan)
        cell, column, row = grid.cells.get(p.id), grid.columns.get(int(p.column)), grid.rows.get(r0)
        parity = grid.stripe_odd if r0 % 2 == 0 else grid.stripe_even
        fill = (cell.background if cell else None) or (row.background if row else None) or (column.background if column else None) or parity or '#ffffff'
        b = _b(scene.bounds['x'] + track_left(int(p.column)), row_top(r0), panel_width(p), total(row_heights[r0:r1]) + gap_y * (p.rowspan - 1))
        header = header_height(p)
        frames[id(p)] = b
        head = headings[id(p)]
        header_fill = [box(_b(b['x'], b['y'], b['width'], header), grid.header.background, 'none')] if grid.header.background else []
        header_style = {'font-weight': head_weight, **({'fill': head_font.color} if head_font.color else {})}
        block_height = len(head) * head_line
        top_offset = (header - block_height) / 2 if grid.header.valign == 'middle' else header - block_height - 10 * s if grid.header.valign == 'bottom' else 14 * s
        header_text = [run for k, line in enumerate(head) for run in grid_module.aligned_line(
            measure, line, b['x'] + pad_l, b['width'] - pad_l - pad_r, grid.header.align, k == len(head) - 1, b['y'] + max(0, top_offset) + head_size + k * head_line,
            head_size, header_style, head_weight, make)]
        rule = [] if grid.header.border_none else [path('M%s,%sh%s' % (_n(b['x']), _n(b['y'] + header), _n(b['width'])), grid.header.border_color, 'none', **grid_module.rule_paint(grid.header))]
        scene.add(p.title, b, [box(b, fill, stroke, **outline), *header_fill, *header_text, *rule], rid(p.source), [rid(p.source)])
        scene.entries[-1]['clip'] = {'x': b['x'] - 1, 'y': b['y'] - 1, 'width': b['width'] + 2, 'height': b['height'] + 2}
        if p.child and id(p) in child_sizes and scene.project_child:
            natural = child_sizes[id(p)]
            child_bounds = _b(b['x'] + pad_l + max(0.0, b['width'] - pad_l - pad_r - natural['width']) / 2, b['y'] + header + pad_t, natural['width'], natural['height'])
            child = scene.project_child(p.child, child_bounds)
            scene.entries.extend(child['entries'])
            scene.diagnostics.extend(child.get('diagnostics', []))
            scene.unavailable.extend(child.get('unavailable', []))
        if profile == 'panels.journey@1' and p.id == 'emotions':
            continue                                                         # emotion records are measurements on the curve, not duplicate note cards
        listing = content[id(p)]
        extent = total([item_height(c) for c in listing]) - 12 * s
        free = max(0.0, b['height'] - header - 20 * s - extent)
        valign = valign_of(p)
        shift = free / 2 if valign == 'middle' else free if valign == 'bottom' else 0.0
        align = align_of(p)
        y = b['y'] + header + 26 * s + shift
        colour = {'fill': cell.color} if cell and cell.color else {'fill': grid.font.color} if grid.font.color else {}
        for c in listing:
            body = c['body'] if any(c['body']) else []
            h = item_height({'title': c['title'], 'body': body})
            cb = _b(b['x'] + pad_l, y - 16 * s, b['width'] - pad_l - pad_r, h - 12 * s)
            name = ': '.join(t for t in (title_of(c['item']), text_of(path_value(c['item'].props, 'content.text'))) if t)
            title_runs = [run for k, line in enumerate(c['title']) for run in grid_module.aligned_line(
                measure, line, cb['x'], cb['width'], align, k == len(c['title']) - 1, y + k * title_line, title_size, {'font-weight': 600, **colour}, 600, make)]
            body_runs = [run for k, line in enumerate(body) for run in grid_module.aligned_line(
                measure, line, cb['x'], cb['width'], align, k == len(body) - 1, y + len(c['title']) * title_line + k * body_line, body_size, colour, 400, make)]
            scene.add(name, cb, [box(cb, 'none', 'none'), *title_runs, *body_runs], rid(c['item']), [rid(c['item'])])
            y += h
    if profile == 'panels.journey@1':
        phases = sorted((p for p in panels if p.id.startswith('phase-')), key=lambda p: p.column)
        emotions = next((p for p in panels if p.id == 'emotions'), None)
        if len(phases) < 2 or len(phases) > 8 or not emotions:
            scene.issue('Journey requires 2..8 phases and an emotions panel.')
            return
        b = frames[id(emotions)]
        top, bottom = b['y'] + header_height(emotions) + 34 * s, b['y'] + b['height'] - 30 * s
        points: list[tuple[float, float]] = []
        contributors: list[str] = []
        prims: list[dict[str, Any]] = []
        for value in range(1, 6):
            yy = bottom - (value - 1) / 4 * (bottom - top)
            prims.append(path('M%s,%sH%s' % (_n(b['x'] + 34 * s), _n(yy), _n(b['x'] + b['width'] - 18 * s)), '#dbe3ed'))
            prims.append(label(str(value), b['x'] + 20 * s, yy + 4 * s, 11, **{'text-anchor': 'middle'}))
        for phase in phases:
            slug = phase.id[6:]
            matches = [i for i in emotions.items if path_value(i.props, 'metadata.x_record.phase') == slug]
            item = matches[0] if matches else None
            value = path_value(item.props, 'metadata.x_record.value') if item else None
            if len(matches) != 1 or not item or not finite(value) or value < 1 or value > 5:
                scene.issue('Journey emotions require one supplied 1..5 value for each phase.')
                continue
            fr = frames[id(phase)]
            point = (fr['x'] + fr['width'] / 2, bottom - (value - 1) / 4 * (bottom - top))
            points.append(point)
            contributors.append(rid(item))
            prims.append(ellipse(point[0], point[1], 5 * s, COLORS[0]))
            prims.append(label(js_text(value), point[0], point[1] - 12 * s, 12, **{'font-weight': 700, 'text-anchor': 'middle'}))
        if len(points) == len(phases):
            prims.insert(0, path(points_path(points), COLORS[0], 'none', **{'stroke-width': 2.5}))
            scene.add('Declared journey emotions', b, prims, rid(emotions.source), contributors, 'Scale 1–5. Straight segments connect supplied phase-ordered values.')


def draw_pyramid(scene: SurfaceScene, panels: list[Panel]) -> None:
    s = scene.ratio
    width = max(number(scene.settings.get('width'), scene.bounds['width']), 560 * s)
    cx = scene.bounds['x'] + width / 2
    note_width, gap = 240 * s, 10 * s

    def note_text(item: parse.Record) -> str:
        body = path_value(item.props, 'content.text')
        return title_of(item) + (': ' + text_of(body) if body else '')
    content = [[l for item in p.items for l in scene.lines(note_text(item), note_width, 11)] for p in panels]
    band_height = max(150 * s, *[(len(t) * 17 + 48) * s for t in content])
    height = len(panels) * (band_height + gap) + 24 * s
    scene.surface_bounds(width + note_width + 36 * s, height)
    for index, p in enumerate(panels):
        top_width = width * (index + 1) / (len(panels) + 1)
        bottom_width = width * (index + 2) / (len(panels) + 1)
        y = scene.bounds['y'] + index * (band_height + gap)
        color = COLORS[index % len(COLORS)]
        b = _b(cx - bottom_width / 2, y, bottom_width, band_height)
        heading = scene.lines(p.title, (top_width + bottom_width) / 2 - 32 * s, 14)
        scene.add(p.title, b, [path(points_path([(cx - top_width / 2, y), (cx + top_width / 2, y), (cx + bottom_width / 2, y + band_height), (cx - bottom_width / 2, y + band_height)], True),
                                    color, color, **{'fill-opacity': .18, 'stroke-width': 1.6}),
                               *block(heading, cx, y + band_height / 2 - (len(heading) - 1) * 20 * s / 2 + 5 * s, 14, 20 * s, **{'text-anchor': 'middle', 'font-weight': 700})], rid(p.source))
        note_y = y + 26 * s
        for item in p.items:
            text = note_text(item)
            wrapped = scene.lines(text, note_width, 11)
            x = cx + bottom_width / 2 + 18 * s
            scene.add(text, _b(x, note_y - 12 * s, note_width, len(wrapped) * 17 * s), block(wrapped, x, note_y, 11, 17 * s), rid(item))
            note_y += len(wrapped) * 17 * s + 8 * s


def draw_venn(scene: SurfaceScene, panels: list[Panel]) -> None:
    if len(panels) < 2 or len(panels) > 3:
        scene.issue('Venn requires two or three set panels.')
        return
    s = scene.ratio
    width = max(640 * s, number(scene.settings.get('width'), scene.bounds['width']))
    height = max(440 * s, number(scene.settings.get('height'), 600 * s))
    scene.surface_bounds(width, height)
    radius = min(width, height) * .3
    cx, cy = scene.bounds['x'] + width / 2, scene.bounds['y'] + height / 2 + 10 * s
    distance = radius * .6
    centers = [(cx - radius * .5, cy), (cx + radius * .5, cy)] if len(panels) == 2 else [(cx - .866 * distance, cy - distance * .5), (cx + .866 * distance, cy - distance * .5), (cx, cy + distance)]
    for i, p in enumerate(panels):
        px, py = centers[i]
        dx, dy = px - cx, py - cy
        d = jsmath.hypot(dx, dy)
        x, y = px + dx / d * (radius + 18 * s), py + dy / d * (radius + 18 * s)
        anchor = 'middle' if abs(dx) < .1 else 'end' if dx < 0 else 'start'
        scene.add(p.title, _b(px - radius, py - radius, radius * 2, radius * 2),
                  [ellipse(px, py, radius, COLORS[i], **{'fill-opacity': .16, 'stroke': COLORS[i], 'stroke-width': 1.8}),
                   label(p.title, x, y + 4 * s, 14, **{'text-anchor': anchor, 'font-weight': 600})], rid(p.source))
    members: dict[str, parse.Record] = {}
    for p in panels:
        for item in p.items:
            members[rid(item)] = item
    groups: dict[int, list[parse.Record]] = {}
    for item in members.values():
        ids = [js_text(v) for v in listify(path_value(item.props, 'metadata.x_sets'))]
        mask = 0
        for i, p in enumerate(panels):
            if p.id in ids:
                mask |= 1 << i
        if not mask or any(not any(p.id == v for p in panels) for v in ids):
            scene.issue('Venn member declares an unknown set.')
            continue
        appearances = [p.id for p in panels if any(rid(i) == rid(item) for i in p.items)]
        if len(ids) != len(appearances) or any(v not in appearances for v in ids):
            scene.issue('Venn membership does not match declared panel appearances.')
        groups.setdefault(mask, []).append(item)
    locations = ({1: (cx - radius * .9, cy), 2: (cx + radius * .9, cy), 3: (cx, cy)} if len(panels) == 2 else
                 {1: (cx - radius * .9, cy - radius * .45), 2: (cx + radius * .9, cy - radius * .45), 3: (cx, cy - radius * .65), 4: (cx, cy + radius * 1.1),
                  5: (cx - radius * .5, cy + radius * .45), 6: (cx + radius * .5, cy + radius * .45), 7: (cx, cy + radius * .05)})
    for mask in range(1, 1 << len(panels)):
        px, py = locations[mask]
        items = groups.get(mask, [])
        scene.add('Declared membership %d: %d' % (mask, len(items)), _b(px - 10, py - 10, 20, 20),
                  [label(str(len(items)), px, py + 4, 14, **{'text-anchor': 'middle', 'font-weight': 700})], rid(items[0]) if items else 'view', [rid(i) for i in items],
                  'Schematic areas do not encode cardinality.')


# -- timeline --------------------------------------------------------------------------------------------------------------------------------------------------
UTC = datetime.timezone.utc


# Names the runtime (ICU) knows as links to another zone; a system whose tz database lacks the ``backward`` file has no such names.
_ZONE_LINKS = {
    'us/pacific': 'America/Los_Angeles', 'us/eastern': 'America/New_York', 'us/central': 'America/Chicago', 'us/mountain': 'America/Denver',
    'us/alaska': 'America/Anchorage', 'us/hawaii': 'Pacific/Honolulu', 'us/arizona': 'America/Phoenix', 'us/michigan': 'America/Detroit',
    'canada/pacific': 'America/Vancouver', 'canada/eastern': 'America/Toronto', 'canada/central': 'America/Winnipeg', 'canada/mountain': 'America/Edmonton',
    'canada/atlantic': 'America/Halifax', 'canada/newfoundland': 'America/St_Johns', 'asia/calcutta': 'Asia/Kolkata', 'asia/katmandu': 'Asia/Kathmandu',
    'asia/saigon': 'Asia/Ho_Chi_Minh', 'asia/rangoon': 'Asia/Yangon', 'asia/dacca': 'Asia/Dhaka', 'asia/thimbu': 'Asia/Thimphu', 'asia/ulan_bator': 'Asia/Ulaanbaatar',
    'asia/macao': 'Asia/Macau', 'asia/chongqing': 'Asia/Shanghai', 'asia/harbin': 'Asia/Shanghai', 'europe/kiev': 'Europe/Kyiv', 'europe/belfast': 'Europe/London',
    'europe/nicosia': 'Asia/Nicosia', 'america/buenos_aires': 'America/Argentina/Buenos_Aires', 'america/indianapolis': 'America/Indiana/Indianapolis',
    'america/louisville': 'America/Kentucky/Louisville', 'america/godthab': 'America/Nuuk', 'pacific/samoa': 'Pacific/Pago_Pago', 'australia/act': 'Australia/Sydney',
    'australia/nsw': 'Australia/Sydney', 'australia/victoria': 'Australia/Melbourne', 'australia/queensland': 'Australia/Brisbane', 'australia/west': 'Australia/Perth',
    'australia/south': 'Australia/Adelaide', 'australia/north': 'Australia/Darwin', 'australia/tasmania': 'Australia/Hobart', 'australia/canberra': 'Australia/Sydney',
    'japan': 'Asia/Tokyo', 'singapore': 'Asia/Singapore', 'hongkong': 'Asia/Hong_Kong', 'israel': 'Asia/Jerusalem', 'turkey': 'Europe/Istanbul', 'egypt': 'Africa/Cairo',
    'iran': 'Asia/Tehran', 'nz': 'Pacific/Auckland', 'prc': 'Asia/Shanghai', 'roc': 'Asia/Taipei', 'rok': 'Asia/Seoul', 'gb': 'Europe/London', 'eire': 'Europe/Dublin',
    'poland': 'Europe/Warsaw', 'portugal': 'Europe/Lisbon', 'cuba': 'America/Havana', 'jamaica': 'America/Jamaica', 'navajo': 'America/Denver', 'iceland': 'Atlantic/Reykjavik',
    'libya': 'Africa/Tripoli', 'greenwich': 'Etc/GMT', 'zulu': 'Etc/UTC', 'universal': 'Etc/UTC', 'uct': 'Etc/UTC', 'gmt0': 'Etc/GMT', 'etc/zulu': 'Etc/UTC',
    'etc/universal': 'Etc/UTC', 'etc/uct': 'Etc/UTC', 'etc/greenwich': 'Etc/GMT', 'gmt+0': 'Etc/GMT', 'gmt-0': 'Etc/GMT'}
_ZONE_NAMES: dict[str, str] = {}


def _zone(name: str) -> datetime.tzinfo:
    """The zone ``Intl.DateTimeFormat`` would accept for ``timeZone: name``: an IANA name in any letter case (or a link of one), UTC or a fixed offset."""
    from zoneinfo import ZoneInfo, available_timezones
    if name.upper() in ('UTC', 'GMT', 'ETC/UTC', 'ETC/GMT'):
        return UTC
    offset = re.fullmatch(r'([+-])(\d{2})(?::?(\d{2}))?', name)
    if offset:
        minutes = int(offset.group(2)) * 60 + int(offset.group(3) or 0)
        if int(offset.group(2)) < 24 and int(offset.group(3) or 0) < 60:
            return datetime.timezone(datetime.timedelta(minutes=-minutes if offset.group(1) == '-' else minutes))
    if not _ZONE_NAMES:
        _ZONE_NAMES.update({n.lower(): n for n in available_timezones()})
    key = name.lower()
    try:
        return ZoneInfo(_ZONE_NAMES.get(key) or _ZONE_NAMES.get(_ZONE_LINKS.get(key, '').lower()) or name)
    except Exception:
        raise SurfaceRangeError('Invalid time zone specified: %s' % name)


def _civil_date(ms: float) -> datetime.datetime:
    return datetime.datetime(1970, 1, 1, tzinfo=UTC) + datetime.timedelta(milliseconds=ms)


def iso_date(civil: float) -> str:
    return iso_day(_civil_date(civil))


def civil_time(instant: float, zone: datetime.tzinfo) -> float:
    """The calendar fields an instant has in a zone, written as milliseconds on a UTC-shaped axis."""
    whole = math.floor(instant / 1000)
    moment = datetime.datetime.fromtimestamp(whole, zone)
    days = (datetime.date(moment.year, moment.month, moment.day) - datetime.date(1970, 1, 1)).days
    return days * DAY + ((moment.hour * 60 + moment.minute) * 60 + moment.second) * 1000 + ((instant % 1000) + 1000) % 1000


@dataclass
class Moment:
    instant: float
    civil: float
    date_only: bool


def timeline_moment(value: Any, zone: datetime.tzinfo) -> Moment:
    parsed = numeric_date(value)
    if parsed is None:
        raise SurfaceError('Timeline dates must be ISO dates or zoned timestamps.')
    date_only = isinstance(value, str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', value))
    if not date_only:
        return Moment(parsed, civil_time(parsed, zone), False)
    instant = parsed
    for _ in range(6):
        delta = parsed - civil_time(instant, zone)
        if delta == 0:
            return Moment(instant, parsed, True)
        instant += delta
    raise SurfaceError('The date has no unambiguous midnight in the selected timezone.')


def _iso_weekday(ms: float) -> int:
    return _civil_date(ms).isoweekday()


def _check_calendar(weekdays: Sequence[Any], holidays: Sequence[str]) -> None:
    if any(not _whole(v) or v < 1 or v > 7 for v in weekdays) or len(set(weekdays)) != len(weekdays):
        raise SurfaceError('Weekdays must be distinct ISO weekday numbers 1..7.')
    if len(set(holidays)) != len(holidays) or any(not re.fullmatch(r'\d{4}-\d{2}-\d{2}', h) or numeric_date(h) is None for h in holidays):
        raise SurfaceError('Holidays must be distinct valid date-only values.')


def business_days(start: float, end: float, weekdays: Sequence[Any], holidays: Sequence[str] = ()) -> float:
    if not finite(start) or not finite(end) or end < start:
        raise SurfaceError('End precedes start or the calendar boundary is not finite.')
    if math.ceil(end / DAY) - math.floor(start / DAY) > 366000:
        raise SurfaceError('Calendar span exceeds 366000 days.')
    _check_calendar(weekdays, holidays)
    excluded = set(holidays)
    result = 0.0
    cursor = start
    while cursor < end:
        following = min(end, (math.floor(cursor / DAY) + 1) * DAY)
        if _iso_weekday(cursor) in weekdays and iso_date(cursor) not in excluded:
            result += (following - cursor) / DAY
        cursor = following
    return result


def business_calendar_position(start: float, end: float, weekdays: Sequence[Any], holidays: Sequence[str] = ()) -> Callable[[float], float]:
    """Working days since ``start``: a day that is not a working day adds nothing."""
    business_days(start, start, weekdays, holidays)
    first, last = math.floor(start / DAY), math.ceil(end / DAY)
    length = last - first
    if length < 0 or length > 366000:
        raise SurfaceError('Calendar span exceeds 366000 days or end precedes start.')
    excluded = set(holidays)
    active = [1 if _iso_weekday((first + i) * DAY) in weekdays and iso_date((first + i) * DAY) not in excluded else 0 for i in range(length)]
    prefix = [0.0]
    for a in active:
        prefix.append(prefix[-1] + a)

    def coordinate(time: float) -> float:
        relative = time - first * DAY
        index = math.floor(relative / DAY)
        if index == length and relative == length * DAY:
            return prefix[length]
        if index < 0 or index >= length:
            raise SurfaceError('Calendar position lies outside its planned interval.')
        return prefix[index] + (relative - index * DAY) / DAY * active[index]
    base = coordinate(start)
    return lambda time: coordinate(time) - base


@dataclass(eq=False)
class _Item:
    """A record of a timeline with its start and end (a gantt group takes those of the records under it)."""
    datum: Datum
    start: Moment
    end: Moment


_UNDATED = Moment(0.0, 0.0, True)     # holds the place of a group's dates until those of its leaves are known


def _record_ids(datum: Datum) -> list[str]:
    """The names a record is found by: its element id and its ``id`` field."""
    return [js_text(v) for v in (datum.source, value_at(datum.values, 'id')) if v is not None and v != '']


@dataclass(eq=False)
class _Node:
    item: _Item
    level: int = 0
    parent: Any = None
    children: list = field(default_factory=list)


_MONTH_NAMES = {
    'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    'cs': ['led', 'úno', 'bře', 'dub', 'kvě', 'čvn', 'čvc', 'srp', 'zář', 'říj', 'lis', 'pro'],
    'de': ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'],
    'es': ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'],
    'fr': ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'],
    'hi': ['जन॰', 'फ़र॰', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुल॰', 'अग॰', 'सित॰', 'अक्टू॰', 'नव॰', 'दिस॰'],
    'id': ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'],
    'it': ['gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic'],
    'pa': ['ਜਨ', 'ਫ਼ਰ', 'ਮਾਰਚ', 'ਅਪ੍ਰੈ', 'ਮਈ', 'ਜੂਨ', 'ਜੁਲਾ', 'ਅਗ', 'ਸਤੰ', 'ਅਕਤੂ', 'ਨਵੰ', 'ਦਸੰ'],
    'pl': ['sty', 'lut', 'mar', 'kwi', 'maj', 'cze', 'lip', 'sie', 'wrz', 'paź', 'lis', 'gru'],
    'pt-BR': ['jan.', 'fev.', 'mar.', 'abr.', 'mai.', 'jun.', 'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.'],
    'ru': ['янв.', 'февр.', 'март', 'апр.', 'май', 'июнь', 'июль', 'авг.', 'сент.', 'окт.', 'нояб.', 'дек.'],
    'sv': ['jan', 'feb', 'mar', 'apr', 'maj', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec']}


def month_label(language: str, month: int, year: int) -> str:
    """The label of a month (0 to 11) on the band of the weekly scale (month-names.ts): a table of the standard, never the system's locale."""
    if language in ('ja', 'zh-Hans', 'zh-Hant'):
        return '%d年%d月' % (year, month + 1)
    if language == 'ko':
        return '%d년 %d월' % (year, month + 1)
    return '%s %d' % (_MONTH_NAMES.get(language, _MONTH_NAMES['en'])[month], year)


def _next_month(civil: float) -> float:
    """The first instant of the month after the one the civil time lies in (``Date.UTC(year, month + 1, 1)``)."""
    date = _civil_date(civil)
    year, month = (date.year + 1, 1) if date.month == 12 else (date.year, date.month + 1)
    return (datetime.date(year, month, 1) - datetime.date(1970, 1, 1)).days * DAY


def draw_timeline(scene: SurfaceScene) -> None:
    settings = scene.settings
    start_key, end_key = text_of(settings.get('start'), 'start'), text_of(settings.get('end'), 'end')
    label_key, zone_name = text_of(settings.get('label'), 'label'), text_of(settings.get('timezone'), 'UTC')
    calendar = text_of(settings.get('calendar'), 'gregorian')
    data = scene.data()
    if calendar not in ('gregorian', 'fiscal', 'business'):
        scene.issue('Timeline calendar must be gregorian, fiscal or business.')
        return
    gantt = scene.props.get('profile') == 'timeline.gantt@1'
    hierarchy_raw = mapping(mapping(settings.get('grid')).get('hierarchy'))
    parent_key = hierarchy_raw['parent'] if gantt and isinstance(hierarchy_raw.get('parent'), str) else ''
    window_key = text_of(settings.get('window')) if gantt else ''

    def is_window(datum: Datum) -> bool:
        raw = value_at(datum.values, window_key) if window_key else None
        return isinstance(raw, list) or (isinstance(raw, Mapping) and 'items' in raw)
    # the ids another record names as its parent: a group may be written without dates, it takes those of its leaves (rendering-grid.md, section 14.14)
    named_parents = {js_text(v) for datum in data if parent_key and hierarchy_raw.get('summary') is not False and not is_window(datum)
                     and (v := value_at(datum.values, parent_key)) is not None and v != ''}
    items: list[_Item] = []
    try:
        zone = _zone(zone_name)
        for datum in data:
            raw_start, raw_end = value_at(datum.values, start_key), value_at(datum.values, end_key)
            if raw_start is None and raw_end is None and not is_window(datum) and named_parents.intersection(_record_ids(datum)):
                items.append(_Item(datum, _UNDATED, _UNDATED))
                continue
            items.append(_Item(datum, timeline_moment(raw_start, zone), timeline_moment(raw_start if raw_end is None else raw_end, zone)))
    except SurfaceError as error:
        scene.issue('Timezone/date %s: %s' % (zone_name, error))
        return
    if any(i.end.instant < i.start.instant for i in items):
        scene.issue('Timeline end cannot precede start.')
        return
    if not items:
        return
    cal = mapping(scene.props.get('calendar'))
    weekdays = [v for v in listify(cal.get('weekdays')) if finite(v)] if isinstance(cal.get('weekdays'), (list, Mapping)) else [1, 2, 3, 4, 5]
    holidays = [js_text(v) for v in listify(cal.get('holidays'))]
    fiscal = number(settings.get('fiscal_year_start'), number(cal.get('fiscal_start_month'), 1))
    if not _whole(fiscal) or fiscal < 1 or fiscal > 12:
        scene.issue('Fiscal year start must be in 1..12.')
        return
    fiscal = int(fiscal)
    business = calendar == 'business'

    def coordinate(m: Moment) -> float:
        return m.civil if business else m.instant
    raw_grid = mapping(settings.get('grid'))
    nodes: dict[int, _Node] = {}
    windows = [i for i in items if is_window(i.datum)]                           # shaded bands behind the rows they name, never rows (rendering-grid.md, section 14.12)
    items = [i for i in items if not is_window(i.datum)] if windows else items
    if not items:
        scene.issue('A timeline has only windows and no row.')
        return

    def ids_of(item: _Item) -> list[str]:
        return _record_ids(item.datum)
    if parent_key:                                  # a gantt chart: records name their parent; the rows are in tree order (rendering-grid.md, section 14)
        by_id: dict[str, _Item] = {}
        roots: list[_Node] = []
        ordered_items: list[_Item] = []
        for item in items:
            nodes[id(item)] = _Node(item)
            for key in ids_of(item):
                by_id[key] = item
        for item in items:
            raw = value_at(item.datum.values, parent_key)
            node = nodes[id(item)]
            if raw is None or raw == '':
                roots.append(node)
                continue
            parent = by_id.get(js_text(raw))
            if parent is None or parent is item:
                scene.issue('A timeline parent is not one of the records.')
                return
            node.parent = nodes[id(parent)]
            node.parent.children.append(node)

        def visit(node: _Node, level: int) -> None:
            node.level = level
            ordered_items.append(node.item)
            for child in node.children:
                visit(child, level + 1)
        for root in roots:
            visit(root, 0)
        if len(ordered_items) != len(items):
            scene.issue('Timeline parents form a cycle.')
            return
        items = ordered_items

        def summarise(node: _Node) -> None:
            if not node.children:
                return
            for child in node.children:
                summarise(child)
            kids = [child.item for child in node.children]
            lo, hi = kids[0], kids[0]
            for k in kids[1:]:
                lo = lo if coordinate(lo.start) <= coordinate(k.start) else k
                hi = hi if coordinate(hi.end) >= coordinate(k.end) else k
            node.item.start, node.item.end = lo.start, hi.end
        for root in roots:
            summarise(root)
    dated = [*items, *windows]                                                   # a window has no row, but its dates widen the axis
    minimum = min(coordinate(i.start) for i in dated)
    maximum = max(coordinate(i.end) for i in dated)
    business_position: Callable[[float], float] = lambda t: t - minimum
    try:
        business_days(minimum, minimum, weekdays, holidays)
        if business:
            business_position = business_calendar_position(minimum, maximum, weekdays, holidays)
        span = (business_position(maximum) if business else maximum - minimum) or 1
    except SurfaceError as error:
        scene.issue(str(error))
        return

    def position(m: Moment) -> float:
        return business_position(m.civil) if business else m.instant - minimum
    s = scene.ratio
    # A group is shown closed when the file declares it so or the session closed it, unless the session opened it (the person's own choice wins).
    session = mapping(settings.get('session'))
    declared_ids = {js_text(v) for v in listify(hierarchy_raw.get('collapsed'))}
    closed_ids = {js_text(v) for v in listify(session.get('closed'))}
    opened_ids = {js_text(v) for v in listify(session.get('open'))}

    def is_closed(item: _Item) -> bool:
        ids = ids_of(item)
        return False if any(i in opened_ids for i in ids) else any(i in closed_ids or i in declared_ids for i in ids)

    def hidden(item: _Item) -> bool:
        node = nodes.get(id(item))
        node = node.parent if node else None
        while node:
            if is_closed(node.item):
                return True
            node = node.parent
        return False
    rows = [i for i in items if not hidden(i)]

    def name_of(item: _Item) -> str:
        value = value_at(item.datum.values, label_key)
        return js_text(value if value is not None else title_of(scene.by_id.get(item.datum.source) or scene.records[item.datum.source]))
    names = [name_of(i) for i in rows]
    bands: dict[int, list[_Item]] = {}                                           # the windows of a row, in the order written
    if windows:
        called: dict[str, list[_Item]] = {}
        for item in items:
            for key in {*ids_of(item), name_of(item)}:
                called.setdefault(key, []).append(item)
        for window in windows:
            for key in dict.fromkeys(js_text(v) for v in listify(value_at(window.datum.values, window_key))):
                if key not in called:
                    scene.issue('A window names a row that does not exist: %s.' % key)
                    return
                for item in called[key]:
                    if window not in bands.setdefault(id(item), []):
                        bands[id(item)].append(window)
    progress_key, bar_settings = text_of(settings.get('progress'), 'progress'), mapping(settings.get('bar'))
    # the label columns are a grid (rendering-grid.md, sections 13 and 14): auto width from the widest text, rows as tall as their lines and the bar, stripes, alignment, overrides
    read = grid_module.read_grid(settings.get('grid'), s, grid_module.GridDefaults(padding={'x': 12, 'y': 6 if gantt else 9}, gap=0, row_min=32 if gantt else 40, align='left', valign='middle',
                                                                                    line_height=1.5, border_color='#e2e8f0', head_font=grid_module.GridFont(size=12, weight=600)))
    if isinstance(read, str):
        scene.issue(read)
        return
    grid = read
    pad_l, pad_r, pad_t, pad_b = grid.pad_l, grid.pad_r, grid.pad_t, grid.pad_b
    text_size = grid.font.size if grid.font.size is not None else 12
    text_weight = grid.font.weight if grid.font.weight is not None else 400
    text_line = text_size * (grid.line_height if grid.line_height is not None else 1.5)
    head_wanted = mapping(raw_grid.get('header')).get('visible')
    show_head = head_wanted is not False if gantt else head_wanted is True
    if not gantt and grid.fields:
        scene.issue('The columns of a timeline are named by their index.')
        return
    if not gantt and grid_module.gantt_only(grid):
        scene.issue(grid_module.GANTT_ONLY)
        return
    if not gantt and any(index > 0 for index in grid.columns):
        scene.issue('A grid column index is beyond the last column.')
        return
    if grid.cells:
        scene.issue('A grid cell of a timeline names its row by its place.')
        return
    col_list = (grid.ordered if grid.ordered else [grid_module.GridColumn(field=label_key)]) if gantt else [grid.columns.get(0) or grid_module.GridColumn()]
    n_cols = len(col_list)
    for place, cell in grid.positional.items():
        r, c = (int(v) for v in place.split(':'))
        if r >= len(rows) or c >= n_cols:
            scene.issue('A grid cell is outside the grid.')
            return
        if (cell.rowspan or 1) > 1 or (cell.colspan or 1) > 1:
            scene.issue('The rows of a timeline cannot be merged.')
            return
    measure = lambda value, size=12, weight=400: fonts.text_width(value, 'sans', size * s, weight)

    def position(m: Moment) -> float:
        return business_position(m.civil) if business else m.instant - minimum

    # the share done of every record: a leaf's own field, a group's mean of the leaves under it weighted by their length (rendering-grid.md, section 14)
    def clamp_share(value: Any) -> float:
        return max(0.0, min(100.0, float(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) and finite(value) else 0.0

    def running(values: Sequence[float]) -> float:
        out = 0.0
        for v in values:
            out += v
        return out
    progress: dict[int, float] = {}

    def share(item: _Item) -> float:
        node = nodes.get(id(item))
        if not node or not node.children:
            own = clamp_share(value_at(item.datum.values, progress_key))
            progress[id(item)] = own
            return own
        leaves: list[_Item] = []

        def collect(n: _Node) -> None:
            if n.children:
                for child in n.children:
                    collect(child)
            else:
                leaves.append(n.item)
        collect(node)
        weights = [max(0.0, position(leaf.end) - position(leaf.start)) for leaf in leaves]
        weight_total = running(weights)
        values = [clamp_share(value_at(leaf.datum.values, progress_key)) for leaf in leaves]
        mean = running([v * weights[k] for k, v in enumerate(values)]) / weight_total if weight_total > 0 else running(values) / len(values)
        progress[id(item)] = mean
        return mean
    if gantt:
        for item in items:
            share(item)

    def kind_of(c: int) -> str:
        return col_list[c].kind or ('hierarchy' if gantt and c == 0 and grid.hierarchy else 'text')
    marker_slot = 14 * s if (grid.hierarchy.marker if grid.hierarchy else 'none') == 'triangle' else 0
    level_of = lambda item: nodes[id(item)].level if id(item) in nodes else 0                     # noqa: E731
    is_group = lambda item: (grid.hierarchy.summary if grid.hierarchy else True) and id(item) in nodes and len(nodes[id(item)].children) > 0   # noqa: E731
    indent_step = (grid.hierarchy.indent if grid.hierarchy else 16)

    def cell_text(item: _Item, row: int, c: int) -> str:
        kind = kind_of(c)
        field = col_list[c].field if col_list[c].field is not None else (label_key if c == 0 else '')
        if kind in ('progress_ring', 'percent'):
            return '%d%%' % _js_round(progress.get(id(item), 0.0) if field == progress_key or not field else clamp_share(value_at(item.datum.values, field)))
        value = names[row] if field == label_key or not field else value_at(item.datum.values, field)
        return '' if value is None else js_text(value)

    def indent_of(item: _Item, c: int) -> float:
        return level_of(item) * indent_step * s + marker_slot if kind_of(c) == 'hierarchy' else 22 * s if kind_of(c) == 'progress_ring' else 0.0
    table_cells = [grid_module.TableCell(row, c, 1, 1, cell_text(item, row, c), text_size, 600 if is_group(item) and kind_of(c) == 'hierarchy' else text_weight, text_line,
                                         column.wrap, indent_of(item, c)) for row, item in enumerate(rows) for c, column in enumerate(col_list)]
    specs = []
    for c, column in enumerate(col_list):
        spec = column.width or (dataclasses.replace(grid.column_width, min=max(grid.column_width.min, 120 * s)) if c == 0 and raw_grid.get('column_width') is None else grid.column_width)
        title = column.title or ''
        if show_head and title and spec.mode == 'auto':
            need = grid_module.text_needs(measure, title, grid.header.font.size if grid.header.font.size is not None else 12,
                                          grid.header.font.weight if grid.header.font.weight is not None else 600)[0] + (pad_l + pad_r)
            spec = dataclasses.replace(spec, min=max(spec.min, min(spec.max, need)))
        specs.append(spec)
    layout = grid_module.layout_table(measure, grid, grid_module.TableSpec(
        columns=n_cols, rows=len(rows), cells=table_cells, specs=specs, row_spec=lambda row: grid.rows[row].height if row in grid.rows and grid.rows[row].height else grid.row_height,
        target=None, pad_l=pad_l, pad_r=pad_r, pad_t=pad_t, pad_b=pad_b, gap_x=0, gap_y=0))
    critical: set[int] = set()                                                   # the critical tasks, and the critical dependencies by their place in the list
    critical_links: set[int] = set()
    if gantt and settings.get('critical_path') is True:
        tasks = [i for i in rows if not is_group(i)]
        task_at: dict[str, list[int]] = {}
        for k, task in enumerate(tasks):
            task_at.setdefault(task.datum.source, []).append(k)
        links: list[tuple[int, int]] = []
        link_place: list[int] = []
        for k, ref in enumerate(listify(settings.get('dependencies'))):
            relation = scene.lookup(ref)
            ends = [scene.lookup({'id': e}) for e in relation.endpoints[:2]] if relation else []
            found = [task_at.get(rid(e), []) if e else [] for e in ends]
            if len(found) == 2 and all(len(f) == 1 for f in found):
                links.append((found[0][0], found[1][0]))
                link_place.append(k)
        path_found = gantt_module.critical_path([(position(t.start), position(t.end)) for t in tasks], links)
        if path_found is None:
            scene.issue('Timeline dependencies form a cycle.')
            return
        critical = {id(tasks[k]) for k in path_found[0]}
        critical_links = {link_place[k] for k in path_found[1]}
    first = dated[0].start
    for i in dated[1:]:
        first = first if coordinate(first) < coordinate(i.start) else i.start            # a tie keeps the later record, as the reference's reduce does
    last = dated[0].end
    for i in dated[1:]:
        last = last if coordinate(last) > coordinate(i.end) else i.end
    # the weekly scale (gantt only): a tick at every first day of a week strictly inside the axis; fewer than two of them, and the chart keeps the automatic scale
    week_names = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    week_start_name = text_of(settings.get('week_start'), 'monday')
    week_start = max(0, week_names.index(week_start_name) if week_start_name in week_names else -1)
    scale_name = text_of(settings.get('scale'), 'week') if gantt else 'auto'
    week_ticks: list[Moment] = []
    if scale_name == 'week':
        day = math.floor(first.civil / DAY)
        while day * DAY <= last.civil:
            if (day + 3) % 7 == week_start:
                tick = timeline_moment(iso_date(day * DAY), zone)
                if minimum < coordinate(tick) < maximum and (not week_ticks or position(tick) > position(week_ticks[-1])):
                    week_ticks.append(tick)
            day += 1
    weekly = len(week_ticks) >= 2
    col_left = lambda c: scene.bounds['x'] + total(layout.widths[:c])                                  # noqa: E731
    label_width = total(layout.widths)
    width = max(360 * s, number(settings.get('width'), scene.bounds['width']) - label_width - 16 * s)
    left = scene.bounds['x'] + label_width
    margin = gantt_module.AXIS_MARGIN * s if gantt else 0.0                       # a gantt axis keeps a margin at each end (rendering-grid.md, section 14.13)
    plot = width - 2 * margin

    def at_x(m: Moment) -> float:
        return left + margin + position(m) / span * plot
    axis = scene.bounds['y'] + (52 if calendar == 'fiscal' or weekly else 36) * s
    name_lines = layout.lines
    row_heights = layout.heights
    body_height = total(row_heights)
    caption = scene.lines('%s calendar · %s · Intervals are end-exclusive; diamonds are milestones.' % (calendar[0].upper() + calendar[1:], zone_name)
                          + (' Non-working weekdays and holidays are excluded.' if business else '')
                          + (' Red outlines mark the critical path.' if gantt and settings.get('critical_path') is True else '')
                          + (' Shaded bands are windows: %s.' % ', '.join(name_of(w) for w in windows) if windows else ''), label_width + width, 11)
    surface_height = axis - scene.bounds['y'] + body_height + (len(caption) * 16 + 30) * s
    scene.surface_bounds(label_width + width + 16 * s, surface_height)

    def fmt(m: Moment) -> str:
        date = _civil_date(m.civil)
        text = iso_day(date) if m.date_only else '%d-%02d-%02d' % (date.year, date.month, date.day)      # Intl writes the year without padding
        fiscal_year = date.year + (1 if fiscal > 1 and date.month >= fiscal else 0)
        quarter = ((date.month - fiscal + 12) % 12) // 3 + 1
        return text + (' · FY%d Q%d' % (fiscal_year, quarter) if calendar == 'fiscal' else '')
    ticks = [first]
    tick_count = max(2, min(7, math.floor(width / ((200 if calendar == 'fiscal' else 110) * s))))
    days = (last.civil - first.civil) / DAY
    if days >= 1:
        step = max(1, math.ceil(days / tick_count))
        civil = (math.floor(first.civil / DAY) + step) * DAY
        while civil < last.civil:
            tick = timeline_moment(iso_date(civil), zone)
            if minimum < coordinate(tick) < maximum:
                ticks.append(tick)
            civil += step * DAY
    elif maximum > minimum:
        for i in range(1, tick_count):
            instant = first.instant + (last.instant - first.instant) * i / tick_count
            ticks.append(Moment(instant, civil_time(instant, zone), False))
    if last.instant != first.instant:
        ticks.append(last)

    def tick_text(m: Moment) -> str:
        if days < 1 and not m.date_only:
            moment = datetime.datetime.fromtimestamp(math.floor(m.instant / 1000), zone)
            return '%02d:%02d' % (moment.hour, moment.minute)
        return fmt(m)
    axis_prims: list[dict[str, Any]] = [path('M%s,%sh%s' % (_n(left), _n(axis), _n(width)))]
    previous = -math.inf
    if weekly:
        # every k-th week start, k the least whole number that leaves 40 units between two of them; the band above names the months
        spacing = (position(week_ticks[1]) - position(week_ticks[0])) / span * plot
        every = max(1, math.ceil(40 * s / max(spacing, 1e-6)))
        for i, tick in enumerate(week_ticks):
            if i % every != 0:
                continue
            x = at_x(tick)
            axis_prims.append(path('M%s,%sv%s' % (_n(x), _n(axis - 26 * s), _n(body_height + 26 * s)), '#dbe3ed'))
            axis_prims.append(label('%02d' % _civil_date(tick.civil).day, x + 3 * s, axis - 10 * s, 10))
        spans = [first]
        cursor = _next_month(first.civil)
        while cursor < last.civil:
            at = timeline_moment(iso_date(cursor), zone)
            if minimum < coordinate(at) < maximum:
                spans.append(at)
            cursor = _next_month(cursor)
        language = text_of(settings.get('language'), 'en')
        for i, m in enumerate(spans):
            x = at_x(m)
            following = at_x(spans[i + 1]) if i + 1 < len(spans) else left + width
            date = _civil_date(m.civil)
            text = month_label(language, date.month - 1, date.year)
            if i > 0:
                axis_prims.append(path('M%s,%sv%s' % (_n(x), _n(axis - 52 * s), _n(26 * s)), '#dbe3ed'))
            if following - x >= scene.measure(text, 10) + 6 * s:
                axis_prims.append(label(text, x + 3 * s, axis - 34 * s, 10, **{'font-weight': 600}))
    else:
        last_width = scene.measure(tick_text(last), 10)
        for i, tick in enumerate(ticks):
            x = at_x(tick)
            text = tick_text(tick)
            anchor = 'start' if i == 0 else 'end' if i == len(ticks) - 1 else 'middle'
            text_width = scene.measure(text, 10)
            text_left = x - (text_width / 2 if anchor == 'middle' else text_width if anchor == 'end' else 0)
            axis_prims.append(path('M%s,%sv%s' % (_n(x), _n(axis), _n(body_height)), '#dbe3ed'))
            if 0 < i < len(ticks) - 1 and (text_left < previous + 10 * s or x + text_width / 2 > left + width - last_width - 12 * s):
                continue
            axis_prims.append(label(text, x, axis - 10 * s, 10, **{'text-anchor': anchor}))
            previous = text_left + text_width
    scene.add('Timeline axis', _b(left, scene.bounds['y'], width, axis - scene.bounds['y'] + body_height), axis_prims)
    placed: dict[str, list[dict[str, float]]] = {}
    row_span: dict[int, tuple[float, float]] = {}
    row_top = axis
    make = lambda value, x, y, size, style: label(value, x, y, size, **style)

    def stripe(index: int) -> str | None:
        return grid.stripe_odd if index % 2 == 0 else grid.stripe_even

    def row_background(index: int, top: float, height: float) -> list[dict[str, Any]]:
        own_row = grid.rows.get(index)
        whole = (own_row.background if own_row else None) or stripe(index)
        out = [box(_b(scene.bounds['x'], top, label_width + width, height), whole, 'none')] if whole else []
        for c, column in enumerate(col_list):
            place = grid.positional.get('%d:%d' % (index, c))
            tint = (place.background if place else None) or column.background
            if tint:
                out.append(box(_b(col_left(c), top, layout.widths[c], height), tint, 'none'))
        return out

    def row_cells(index: int, top: float, height: float) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        item = rows[index]
        for c, column in enumerate(col_list):
            place = grid.positional.get('%d:%d' % (index, c))
            align = (place.align if place and place.align else None) or column.align or ('right' if kind_of(c) == 'percent' else grid.align)
            valign = (place.valign if place and place.valign else None) or column.valign or grid.valign
            line_list = name_lines[index * n_cols + c]
            used = len(line_list) * text_line
            offset = (height - used) / 2 if valign == 'middle' else height - used - pad_b if valign == 'bottom' else pad_t
            colour = (place.color if place and place.color else None) or grid.font.color
            weight = 600 if is_group(item) and kind_of(c) == 'hierarchy' else text_weight
            x0 = col_left(c) + pad_l + indent_of(item, c)
            room = layout.widths[c] - (pad_l + pad_r) - indent_of(item, c)
            first_line = top + max(0, offset) + text_line / 2 + text_size * .35
            style = {**({'fill': colour} if colour else {}), **({} if weight == 400 else {'font-weight': weight})}
            text = [run for k, line in enumerate(line_list) for run in grid_module.aligned_line(
                measure, line, x0, room, align, k == len(line_list) - 1, first_line + k * text_line, text_size, style, weight, make)]
            decoration: list[dict[str, Any]] = []
            if kind_of(c) == 'hierarchy' and marker_slot and is_group(item):
                # a triangle, pointing down when the group is open and right when it is collapsed (drawn, so it does not depend on a font)
                closed = is_closed(item)
                mx, my = col_left(c) + pad_l + level_of(item) * indent_step * s + 1 * s, top + height / 2
                decoration.append(path('M%s,%sL%s,%sL%s,%sZ' % (_n(mx), _n(my - 4 * s), _n(mx + 6 * s), _n(my), _n(mx), _n(my + 4 * s)) if closed
                                       else 'M%s,%sL%s,%sL%s,%sZ' % (_n(mx - 1 * s), _n(my - 3 * s), _n(mx + 7 * s), _n(my - 3 * s), _n(mx + 3 * s), _n(my + 4 * s)), '#64748b', '#64748b'))
            if kind_of(c) == 'progress_ring':
                cx, cy, r = col_left(c) + pad_l + 8 * s, top + height / 2, 8 * s
                done = progress[id(item)] if id(item) in progress else clamp_share(value_at(item.datum.values, column.field if column.field is not None else progress_key))
                circle = 'M%s,%sa%s,%s 0 1,0 %s,0a%s,%s 0 1,0 %s,0' % (_n(cx - r), _n(cy), _n(r), _n(r), _n(2 * r), _n(r), _n(r), _n(-2 * r))
                decoration.append(path(circle, '#e5e7eb', 'none', **{'stroke-width': 2 * s}))
                if done >= 99.5:
                    decoration.append(path(circle, row_color(item), 'none', **{'stroke-width': 2 * s}))
                elif done > 0:
                    angle = done / 100 * 2 * math.pi
                    ex, ey = cx + r * math.sin(angle), cy - r * math.cos(angle)
                    decoration.append(path('M%s,%sA%s,%s 0 %d,1 %s,%s' % (_n(cx), _n(cy - r), _n(r), _n(r), 1 if done > 50 else 0, _n(ex), _n(ey)), row_color(item), 'none', **{'stroke-width': 2 * s}))
            out.extend(decoration + text)
        return out
    # the colour of a row: one for each group (the top record of its branch) or for each value of a field; a plain timeline colours by row
    colour_key = text_of(bar_settings.get('color'))
    group_order: dict[Any, int] = {}
    colour_names: list[str] = []                                                 # the values the bars are coloured by, in the order met (the legend)

    def row_color(item: _Item) -> str:
        if not gantt:
            return COLORS[rows.index(item) % len(COLORS)]
        if colour_key and colour_key != 'parent':
            raw = value_at(item.datum.values, colour_key)
            raw = None if raw == '' else raw
            key: Any = ('value', type(raw).__name__, js_text(raw))
        else:
            node = nodes.get(id(item))
            while node and node.parent:
                node = node.parent
            key = ('item', id(node.item if node else item))
        if key not in group_order:
            group_order[key] = len(group_order)
            if key[0] == 'value':
                colour_names.append('(no value)' if raw is None else key[2])
        return COLORS[group_order[key] % len(COLORS)]

    def mix(hex_colour: str, amount: float) -> str:
        n = int(hex_colour[1:], 16)
        return '#' + ''.join('%02x' % _js_round(v + (255 - v) * amount) for v in (n >> 16 & 255, n >> 8 & 255, n & 255))
    if show_head:
        for c, column in enumerate(col_list):
            title = column.title or ''
            if not title and not grid.header.background:                     # nothing to draw: no title and no band
                continue
            hb = _b(col_left(c), scene.bounds['y'], layout.widths[c], axis - scene.bounds['y'])
            head_size = grid.header.font.size if grid.header.font.size is not None else 12
            head_weight = grid.header.font.weight if grid.header.font.weight is not None else 600
            head_lines = grid_module.fit_lines(measure, grid, title, hb['width'] - (pad_l + pad_r), head_size, head_weight) if title else []
            used = len(head_lines) * (head_size + 6)
            offset = (hb['height'] - used) / 2 if grid.header.valign == 'middle' else hb['height'] - used - pad_b if grid.header.valign == 'bottom' else pad_t
            head_style = {'font-weight': head_weight, **({'fill': grid.header.font.color} if grid.header.font.color else {})}
            scene.add(title or 'Timeline heading', hb,
                      [*([box(hb, grid.header.background, 'none')] if grid.header.background else []),
                       *[run for k, line in enumerate(head_lines) for run in grid_module.aligned_line(
                           measure, line, hb['x'] + pad_l, hb['width'] - (pad_l + pad_r), grid.header.align, k == len(head_lines) - 1,
                           hb['y'] + max(0, offset) + k * (head_size + 6) + (head_size + 6) / 2 + head_size * .35, head_size, head_style, head_weight, make)]])
    border_extra = {**({'stroke-width': grid.border_width} if mapping(raw_grid.get('borders')).get('width') is not None else {}),
                    **({'stroke-dasharray': grid.border_dash} if grid.border_dash is not None else {})}
    bar_height = (number(bar_settings.get('height'), 18) if gantt else 22) * s
    radius = (number(bar_settings.get('radius'), 4) if gantt else 0) * s
    fill_mode = text_of(bar_settings.get('progress'), 'darker')
    for index, item in enumerate(rows):
        x, end = at_x(item.start), at_x(item.end)
        height = row_heights[index]
        group = gantt and bool(is_group(item))
        thick = 10 * s if group else bar_height
        y = row_top + (height - thick) / 2
        b = _b(x, y, max(4 * s, end - x), thick)
        title_text, color = names[index], row_color(item)
        done = progress.get(id(item), 0.0)
        bar: list[dict[str, Any]] = []
        if item.start.instant == item.end.instant:
            bar.append(path(points_path([(x, y), (x + 7 * s, y + thick / 2), (x, y + thick), (x - 7 * s, y + thick / 2)], True), color, color))
        elif not gantt:
            bar.append(box(b, color, 'none'))
        elif group:
            # a summary bar: a flat bar from the first start to the last end, its progress darker, and a diamond at its end
            base = color if fill_mode in ('none', 'lighter') else mix(color, .55)
            over = mix(color, .5) if fill_mode == 'lighter' else color
            bar.append(box(b, base, 'none', rx=2 * s, ry=2 * s))
            if fill_mode != 'none' and done > 0:
                bar.append(box({**b, 'width': b['width'] * done / 100}, over, 'none', rx=2 * s, ry=2 * s))
            bar.append(path(points_path([(b['x'] + b['width'], y - 2 * s), (b['x'] + b['width'] + 5 * s, y + thick / 2), (b['x'] + b['width'], y + thick + 2 * s),
                                         (b['x'] + b['width'] - 5 * s, y + thick / 2)], True), color, color))
        else:
            base = color if fill_mode in ('none', 'lighter') else mix(color, .55)
            over = mix(color, .5) if fill_mode == 'lighter' else color
            bar.append(box(b, base, 'none', rx=radius, ry=radius))
            if fill_mode != 'none' and done > 0:
                bar.append(box({**b, 'width': max(min(b['width'], 2 * radius), b['width'] * done / 100)}, over, 'none', rx=radius, ry=radius))
        if id(item) in critical:
            outline = {'stroke-width': gantt_module.CRITICAL_WIDTH}
            bar.append(path(bar[0]['d'], gantt_module.CRITICAL, 'none', **outline) if bar[0]['kind'] == 'path'
                       else box(b, 'none', gantt_module.CRITICAL, rx=radius, ry=radius, **outline))
        shaded = [box(_b(at_x(w.start), row_top, max(2 * s, at_x(w.end) - at_x(w.start)), height), gantt_module.WINDOW_FILL, 'none') for w in bands.get(id(item), ())]
        rule = [] if grid.border_none else [path('M%s,%sH%s' % (_n(scene.bounds['x']), _n(row_top + height), _n(left + width)), grid.border_color, 'none', **border_extra)]
        scene.add('%s: %s–%s' % (title_text, fmt(item.start), fmt(item.end)), b, [*row_background(index, row_top, height), *shaded, *rule, *row_cells(index, row_top, height), *bar],
                  item.datum.source, item.datum.contributors,
                  '%s elapsed hours; %s wall hours in %s.' % (js_text((item.end.instant - item.start.instant) / 3600000), js_text((item.end.civil - item.start.civil) / 3600000), zone_name)
                  + (' Business days are end-exclusive; local weekdays and holidays are excluded.' if business else '')
                  + (' %s %d%%.' % ('Group; progress' if group else 'Progress', _js_round(done)) if gantt else ''))
        placed.setdefault(item.datum.source, []).append(b)
        row_span[id(b)] = (row_top, height)
        row_top += height
    # a record hidden by a collapsed group is reached through the summary bar of the nearest visible group above it
    for item in items:
        if not hidden(item):
            continue
        node = nodes[id(item)].parent if id(item) in nodes else None
        while node and hidden(node.item):
            node = node.parent
        target = placed.get(node.item.datum.source) if node else None
        if target:
            placed[item.datum.source] = target
    scene.add('Timeline calendar', _b(scene.bounds['x'], row_top + 10 * s, label_width + width, (len(caption) * 16 + 20) * s), block(caption, scene.bounds['x'], row_top + 28 * s, 11, 16 * s))
    if colour_names:                                                             # the legend of a colour field, under the caption (rendering-grid.md, section 14.15)
        places, legend_lines = gantt_module.legend_places([scene.measure(name, 11) for name in colour_names], label_width + width, s)
        legend_top, legend_height = row_top + (len(caption) * 16 + 26) * s, (legend_lines * gantt_module.LEGEND_LINE + gantt_module.LEGEND_FOOT) * s
        legend: list[dict[str, Any]] = []
        side = gantt_module.LEGEND_SQUARE * s
        for k, (name, (offset, line_at)) in enumerate(zip(colour_names, places)):
            x, y = scene.bounds['x'] + offset, legend_top + line_at * gantt_module.LEGEND_LINE * s + 2 * s
            legend += [box(_b(x, y, side, side), COLORS[k % len(COLORS)], 'none', rx=2 * s, ry=2 * s), label(name, x + side + gantt_module.LEGEND_SPACE * s, y + 9 * s, 11)]
        scene.add('Timeline legend', _b(scene.bounds['x'], legend_top, label_width + width, legend_height), legend)
        scene.surface_bounds(label_width + width + 16 * s, surface_height + legend_height)
    if gantt and 'today' in settings:
        # the day to mark is declared, never read from a clock, so the same file always draws the same picture; outside the axis: no line
        today = None
        try:
            today = timeline_moment(settings.get('today'), zone)
        except Exception:
            scene.issue('The today date must be an ISO date or a zoned timestamp.')
        if today is not None and minimum <= coordinate(today) <= maximum:
            x = at_x(today)
            scene.add('Today', _b(x - 1, axis, 2, body_height),
                      [path('M%s,%sv%s' % (_n(x), _n(axis), _n(body_height)), '#2563eb', 'none', **{'stroke-width': 1.5 * s}),
                       path('M%s,%sh%sl%s,%sZ' % (_n(x - 4 * s), _n(axis), _n(8 * s), _n(-4 * s), _n(6 * s)), '#2563eb', '#2563eb')])
    for link_index, ref in enumerate(listify(settings.get('dependencies'))):
        relation = scene.lookup(ref)
        if not relation:
            scene.issue('Timeline dependency does not resolve.')
            continue
        ends = [scene.lookup({'id': e}) for e in relation.endpoints]
        aa = placed.get(rid(ends[0])) if len(ends) > 0 and ends[0] else None
        bb = placed.get(rid(ends[1])) if len(ends) > 1 and ends[1] else None
        a = aa[0] if aa and len(aa) == 1 else None
        b = bb[0] if bb and len(bb) == 1 else None
        if not a or not b:
            scene.issue('Timeline dependency endpoints must identify one unambiguous displayed record each.')
            continue
        x, y, x2, y2 = a['x'] + a['width'], a['y'] + a['height'] / 2, b['x'], b['y'] + b['height'] / 2
        route = 'M%s,%sh8V%sH%s' % (_n(x), _n(y), _n(y2), _n(x2))
        area = _b(min(x, x2), min(y, y2), max(1.0, abs(x - x2)), max(1.0, abs(y - y2)))
        if gantt:
            # an elbow: right 8, down (or up) to the target's row, right into it; when the target starts too close to the source's end, go round by a lane inside the source's row
            gap = 8 * s
            home_top, home_height = row_span[id(a)]
            lane = (a['y'] + a['height'] + home_top + home_height) / 2 if y2 >= y else (home_top + a['y']) / 2
            if x2 >= x + gap + 6 * s:
                route = 'M%s,%sH%sV%sH%s' % (_n(x), _n(y), _n(x + gap), _n(y2), _n(x2))
            else:
                route = 'M%s,%sH%sV%sH%sV%sH%s' % (_n(x), _n(y), _n(x + gap), _n(lane), _n(x2 - gap), _n(y2), _n(x2))
                left0, right0 = min(x2 - gap, x), max(x + gap, x2)
                top0, bottom0 = min(y, y2, lane), max(y, y2, lane)
                area = _b(left0, top0, max(1.0, right0 - left0), max(1.0, bottom0 - top0))
        red = link_index in critical_links
        link_colour = gantt_module.CRITICAL if red else '#64748b'
        scene.add(title_of(relation), area,
                  [path(route, link_colour, 'none', **({'stroke-width': gantt_module.CRITICAL_WIDTH} if red else {})),
                   path('M%s,%sL%s,%sL%s,%sZ' % (_n(x2 - 6 * s), _n(y2 - 4 * s), _n(x2), _n(y2), _n(x2 - 6 * s), _n(y2 + 4 * s)), link_colour, link_colour)], rid(relation))

# -- decision --------------------------------------------------------------------------------------------------------------------------------------------------
_MISSING = object()          # a property the record does not have (JavaScript's undefined), as opposed to one that is null


def scalar_text(value: Any) -> str:
    return 'missing' if value is _MISSING else json_text(value)


def predicate_text(value: Any, present: bool) -> str:
    if not present:
        return 'any'
    if value is None or not isinstance(value, (Mapping, list)):
        return '= ' + scalar_text(value)
    if isinstance(value, list):                                      # an array is an object without an op: it is written as it is
        return scalar_text(value)
    op = text_of(value.get('op'))
    signs = {'eq': '=', 'ne': '≠', 'lt': '<', 'lte': '≤', 'gt': '>', 'gte': '≥'}
    if op in signs:
        return '%s %s' % (signs[op], scalar_text(value.get('value', _MISSING)))
    if op == 'interval':
        return '%s%s, %s%s' % ('(' if value.get('include_min') is False else '[', '−∞' if 'min' not in value else scalar_text(value['min']),
                               '∞' if 'max' not in value else scalar_text(value['max']), ')' if value.get('include_max') is False else ']')
    if op == 'in':
        members = value.get('values')
        return 'in ' + ', '.join(scalar_text(v) for v in listify(value.get('value') if members is None else members))
    if op in ('null', 'missing'):
        return op
    if op == 'exists':
        return 'missing' if value.get('value') is False else 'present'
    return scalar_text(value)


def draw_decision(scene: SurfaceScene) -> None:
    settings = scene.settings
    data = scene.data()

    def key(ref: Any) -> str:
        if isinstance(ref, str):
            return ref
        record = scene.lookup(ref)
        return record.id if record else ''
    input_refs, output_refs = listify(settings.get('inputs')), listify(settings.get('outputs'))
    inputs, outputs = [key(r) for r in input_refs], [key(r) for r in output_refs]
    if not inputs or len(inputs) > 8 or not outputs or len(outputs) > 20 or any(not k for k in inputs) or any(not k for k in outputs):
        scene.issue('Decision table needs 1..8 resolved inputs and 1..20 outputs.')
        return

    def human(ref: Any) -> str:
        record = scene.lookup(ref)
        return title_of(record) if record else key(ref)
    columns = ['Rule', *['If ' + human(r) for r in input_refs], *['Then ' + human(r) for r in output_refs]]
    policy = text_of(settings.get('hit_policy'), 'unique')
    s = scene.ratio
    rules = []
    for index, datum in enumerate(data):
        record = scene.by_id.get(datum.source) or scene.records.get(datum.source)
        declared = mapping(path_value(record.props, 'metadata.x_rule')) if record is not None else {}
        rule = declared or datum.values                                # a rule is the record's x_rule, or the row of a data table
        conditions, conclusions = mapping(rule.get('inputs')), mapping(rule.get('outputs'))
        if any(k not in conclusions for k in outputs):
            scene.issue('Each decision rule must supply every output.', 'SBN-DECISION-OUTPUT', 'error', datum.source)
        title = title_of(record) if declared and record is not None else (text_of(rule.get('title')) or text_of(rule.get('label')) or text_of(rule.get('name'))
                                                                          or 'Rule %d' % (index + 1))
        cells = [title, *[predicate_text(conditions.get(k), k in conditions) for k in inputs], *[scalar_text(conclusions[k]) if k in conclusions else 'missing' for k in outputs]]
        evidence = ['', *[json_text(conditions[k]) if k in conditions else 'any' for k in inputs], *[json_text(conclusions[k]) if k in conclusions else 'missing' for k in outputs]]
        rules.append((datum, cells, evidence))
    widths = [max(130 * s, min(330 * s, max([scene.measure(title, 13), *[scene.measure(r[1][ci], 13) for r in rules]]) + 28 * s)) for ci, title in enumerate(columns)]
    remaining = max(0.0, number(settings.get('width'), scene.bounds['width']) - total(widths))
    widths = [w + remaining / len(widths) for w in widths]
    width = total(widths)
    heads = [scene.lines(t, widths[i] - 24 * s, 13) for i, t in enumerate(columns)]
    head_height = max(44 * s, *[(len(t) * 19 + 24) * s for t in heads])
    rows = [[scene.lines(v, widths[i] - 24 * s, 13) for i, v in enumerate(r[1])] for r in rules]
    row_heights = [max(42 * s, (max(len(c) for c in row) * 19 + 24) * s) for row in rows]
    analysis = analyze_view(scene)
    tested, uncovered, overlaps, errors = analysis['tested'], analysis['uncovered'], analysis['overlaps'], analysis['errors']
    budget_exceeded = analysis['outcome'] == 'budget_exceeded'
    complete = tested > 0 and not uncovered and not errors and not budget_exceeded
    plural = lambda n: '' if n == 1 else 's'                          # noqa: E731
    coverage = ('Coverage complete' if complete else 'Coverage not proven: analysis budget exceeded' if budget_exceeded
                else 'Coverage unavailable: invalid contract' if errors
                else 'Coverage incomplete: %d uncovered partition%s' % (len(uncovered), plural(len(uncovered))) if tested else 'Coverage not checked')
    first_hit = analysis['firstHit']
    shadowed = ('Shadowed first-hit rules: %d.' % len(first_hit['shadowed']) if first_hit['outcome'] == 'complete' and isinstance(first_hit['shadowed'], list)
                else 'Shadowed first-hit rules: unknown (analysis incomplete).') if policy == 'first' else ''
    explanation = ' '.join(p for p in (
        shadowed, 'Partition analysis tested %d boundary/interior combinations.' % tested if tested else '',
        'No uncovered atom in the declared input domains.' if complete else '',
        '%d overlapping rule combination%s.' % (len(overlaps), plural(len(overlaps))) if overlaps
        else ('No overlaps found among tested partitions.' if budget_exceeded else 'No overlapping rules.') if tested else '',
        'First-match precedence follows the displayed rule order.' if policy == 'first' else 'Unique policy permits at most one matching rule.' if policy == 'unique'
        else 'Hit policy: %s; rules retain their declared order.' % policy) if p)
    footer_lines = scene.lines(explanation, width - 24 * s, 11)
    top_lines = scene.lines('Hit policy: %s · %s' % (policy, coverage), width - 80 * s, 13)
    top_height = (len(top_lines) * 20 + 16) * s
    scene.surface_bounds(width, top_height + head_height + total(row_heights) + (len(footer_lines) * 17 + 30) * s)
    bx, by = scene.bounds['x'], scene.bounds['y']
    scene.add('Decision hit policy: %s. %s' % (policy, coverage), _b(bx, by, width, top_height), block(top_lines, bx + 12 * s, by + 22 * s, 13, 20 * s, **{'font-weight': 600}))
    badge = _b(bx + width - 44 * s, by + 5 * s, 36 * s, 26 * s)
    scene.add(coverage, badge, [box(badge, '#e5f2ec' if complete else '#fff4df', 'none'),
                                    label('C+' if complete else 'C\u2212' if tested and not budget_exceeded else '?', badge['x'] + badge['width'] / 2, badge['y'] + 18 * s, 12, **{'text-anchor': 'middle', 'font-weight': 700})],
              'view', ['view'], 'Coverage badge reports the bounded partition analysis, independently of the hit policy.')
    x, y = bx, by + top_height
    for ci, name in enumerate(columns):
        b = _b(x, y, widths[ci], head_height)
        scene.add(name, b, [box(b, '#eef2f6'), *block(heads[ci], x + 12 * s, y + 26 * s, 13, 19 * s, **{'font-weight': 700})])
        x += widths[ci]
    y += head_height
    for ri, (datum, cells, evidence) in enumerate(rules):
        x = bx
        for ci, text in enumerate(cells):
            b = _b(x, y, widths[ci], row_heights[ri])
            scene.add('%s: %s%s' % (columns[ci], text, ' (%s)' % evidence[ci] if evidence[ci] else ''), b,
                      [box(b, '#f5f7fb' if ri % 2 else '#ffffff'), *block(rows[ri][ci], x + 12 * s, y + 26 * s, 13, 19 * s, **({'font-weight': 600} if ci == 0 else {}))],
                      datum.source, datum.contributors)
            x += widths[ci]
        y += row_heights[ri]
    scene.add('Decision coverage evidence', _b(bx, y, width, (len(footer_lines) * 17 + 30) * s), block(footer_lines, bx + 12 * s, y + 24 * s, 11, 17 * s), 'view',
              ['view', *[c for d in data for c in d.contributors]], 'Read-only bounded analysis of the declared input domains and typed predicates.')


# -- entry -----------------------------------------------------------------------------------------------------------------------------------------------------
def is_surface(profile: str) -> bool:
    return profile.startswith(FAMILIES)


def draw(profile: str, props: Mapping[str, Any], elements: Mapping[str, parse.Record], relations: Mapping[str, parse.Record], diagnostics: list[dict[str, Any]],
         views: Mapping[str, parse.Record] | None = None, project_child: Callable[[parse.Record, Mapping[str, float]], Any] | None = None,
         selections: Mapping[str, parse.Record] | None = None) -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The items of a data surface and the size of its frame (the same contract as :func:`chart.build`)."""
    options = mapping(mapping(props.get('projection')).get('options'))
    selection = [str(i.get('id')) for i in listify(mapping(props.get('selection')).get('include')) if isinstance(i, Mapping)]
    ratio = 1.0
    style = props.get('style')
    if isinstance(style, Mapping) and finite(style.get('font_size')):
        ratio = float(style['font_size']) / 16
    bounds = {**ALLOCATED, 'width': number(options.get('width'), ALLOCATED['width']), 'height': number(options.get('height'), ALLOCATED['height'])}
    records: dict[str, parse.Record] = {**elements, **relations, **(views or {})}
    scene = SurfaceScene({**props, 'profile': profile}, records, bounds, ratio, selection, project_child, selections)
    if profile in MATRIX_PROFILES:
        draw_matrix(scene)
    elif profile in PANEL_PROFILES:
        draw_panels(scene)
    elif profile in TIMELINE_PROFILES:
        draw_timeline(scene)
    elif profile in DECISION_PROFILES:
        draw_decision(scene)
    else:
        scene.issue('No installed projection for %s.' % profile, 'profile-unavailable')
    entries = scene.finish()
    diagnostics.extend({'code': d['code'], 'severity': d.get('severity', 'error'), 'message': d['message'], 'target': d['target']} for d in scene.diagnostics)
    width = ALLOCATED['x'] + scene.extent_w + 32
    height = ALLOCATED['y'] + scene.extent_h + 32 + 30
    return [{k: v for k, v in item.items() if k not in ('name', 'contributors', 'description')} for item in entries], (width, height)
