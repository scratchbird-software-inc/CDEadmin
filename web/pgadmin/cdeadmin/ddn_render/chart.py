"""The quantitative marks of the ``chart.*`` profiles (SBN ``rendering-chart-common.md`` and ``rendering-chart-bar.md``, and for the marks
those chapters do not yet cover, the reference tools' own drawing): bar, top-k, point, line, area (with layers, stacks, error intervals and a
linear trend), pie, donut, gauge, funnel, radar, parallel coordinates and candlestick. The sample, distribution, dense and hierarchy marks
are in ``chart_stats`` and ``chart_graph``.

ScratchBird Studio's own implementation: records become points (filter, order, aggregate, transform) and every mark is drawn through
:class:`datascene.DataScene`. Where SBN has not specified a mark, the diagnostic ``chart-mark-inferred`` says that it follows the reference tools.
"""
from __future__ import annotations

import datetime
import math
import re
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from . import jsmath
from . import datascene as ds
from . import statistics as stats
from .datascene import (COLORS, DataScene, js_number, Datum, arc_path, box, bounds_of, ellipse, extent, finite, grouped, interpolate, items_of, label, number_label, path,
                        points_path, scale, total, unique, value_at)

PROFILES = ('chart.basic@1',)
SPECIALISED = ('chart.gauge@1', 'chart.funnel@1', 'chart.heatmap@1', 'chart.boxplot@1', 'chart.treemap@1', 'chart.histogram@1', 'chart.force@1', 'chart.dotplot@1',
               'chart.radar@1', 'chart.pie@1', 'chart.donut@1', 'chart.line@1', 'chart.area@1', 'chart.point@1', 'chart.candlestick@1', 'chart.quality@1')
ALLOCATED = {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 590.0}
SAMPLE_MARKS = ('histogram', 'density', 'qq', 'quantiledot')
HIERARCHY_MARKS = ('treemap', 'tidytree', 'radialtree', 'circlepack', 'sunburst', 'packedbubble')
LINK_MARKS = ('sankey', 'arc', 'force', 'edgebundle')


def number_text(value: float) -> str:          # kept for the tests that name it
    return number_label(value)


@dataclass
class Point:
    datum: Datum
    x: Any
    y: float
    series: str = ''
    mark: str | None = None
    color: str | None = None
    opacity: float | None = None
    gap: bool = False


def _js(value: Any) -> str:
    """JavaScript's ``String(value)``: an integral number has no decimal point."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    return str(value)


def numeric_date(value: Any) -> float | None:
    """An ISO date (or a date with a time and a zone) as milliseconds since 1970."""
    import re
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2}))?', value):
        return None
    try:
        if len(value) == 10:
            moment = datetime.datetime.strptime(value, '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc)
        else:
            moment = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None
    return moment.timestamp() * 1000


def date_label(ms: float) -> str:
    # new Date(ms) truncates the milliseconds toward zero (a domain of -0.5 ms is still 1970-01-01)
    return ds.iso_day(datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(milliseconds=math.trunc(ms)))


def _aggregate(points: list[Point], how: str, scene: DataScene) -> list[Point]:
    if how == 'none':
        return list(points)
    if any(p.gap for p in points):
        scene.issue('Aggregation cannot silently replace missing measurements with zero.')
        return []
    if how not in ('sum', 'count', 'min', 'max', 'average', 'median'):
        scene.issue('Unknown aggregation.')
        return []
    groups: dict[str, list[Point]] = {}
    for p in points:
        groups.setdefault(repr((p.x, p.series)), []).append(p)
    out = []
    for group in groups.values():
        values = [p.y for p in group]
        ordered = sorted(values)
        first = group[0]
        if how == 'sum':
            y = total(values)
        elif how == 'count':
            y = float(len(values))
        elif how == 'min':
            y = min(values)
        elif how == 'max':
            y = max(values)
        elif how == 'average':
            y = total(values) / len(values)
        else:
            mid = len(ordered) // 2
            y = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
        out.append(replace(first, y=y, datum=ds.merged(first.datum.values, [p.datum for p in group])))
    return out


def build(props: Mapping[str, Any], records: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The items of a chart view and the size of its frame."""
    projection = props.get('projection') if isinstance(props.get('projection'), Mapping) else {}
    options = projection.get('options') if isinstance(projection.get('options'), Mapping) else {}
    selection = [str(i.get('id')) for i in items_of((props.get('selection') or {}).get('include')) if isinstance(i, Mapping)]
    ratio = 1.0
    style = props.get('style')
    if isinstance(style, Mapping) and finite(style.get('font_size')):
        ratio = float(style['font_size']) / 16
    wanted_w, wanted_h = options.get('width'), options.get('height')
    area_w = float(wanted_w) if finite(wanted_w) else ALLOCATED['width']
    area_h = float(wanted_h) if finite(wanted_h) else ALLOCATED['height']
    bounds = {**ALLOCATED, 'width': area_w, 'height': area_h}
    profile = str(props.get('profile') or 'chart.basic@1')
    scene = DataScene({**options, 'mark': options.get('mark') or _default_mark(profile)}, records, selection, bounds, ratio)
    scene.authored = dict(options)
    draw_chart(scene, profile)
    extrude(scene)
    items = scene.finish()
    diagnostics.extend({'code': d['code'], 'message': d['message'], 'target': d['target']} for d in scene.diagnostics)
    width = ALLOCATED['x'] + scene.extent_w + 32                    # the view takes the size of its content plus 32; the footer adds 30
    height = ALLOCATED['y'] + scene.extent_h + 32 + 30
    return [{k: v for k, v in item.items() if k not in ('name', 'contributors', 'description')} for item in items], (width, height)


def _shade(colour: Any) -> str:
    """The colour of a wall: each channel of ``#rrggbb`` (or ``rgb(r,g,b)``) times 0.62, halves up; any other notation is one grey (rendering-chart-extruded.md, section 7)."""
    text = colour if isinstance(colour, str) else ''
    if re.fullmatch(r'#[0-9a-fA-F]{6}', text):
        return '#' + ''.join('%02x' % math.floor(int(text[i:i + 2], 16) * .62 + .5) for i in (1, 3, 5))
    match = re.fullmatch(r'rgb\((\d+),\s*(\d+),\s*(\d+)\)', text)
    return 'rgb(%s)' % ','.join(str(math.floor(int(v) * .62 + .5)) for v in match.groups()) if match else '#475569'


def extrude(scene: DataScene) -> None:
    """``extrudeChart`` (data-isometric.ts): with ``iso: true`` the bar, area, pie, donut and treemap marks get depth faces up and to the right, put before the marks; the top faces
    are the flat chart, unchanged. The sheet grows to the right by the greatest depth times sqrt(3) / 2."""
    settings = scene.settings
    if settings.get('iso') is not True or scene.unavailable:
        return
    mark = str(settings.get('mark') or 'bar')
    if mark not in ('bar', 'area', 'pie', 'donut', 'treemap'):
        return
    sides: list[dict[str, Any]] = []
    deepest = 0.0
    for index, entry in enumerate(scene.entries):
        if entry['target'] == 'view':
            continue
        depth = scene.extrusion_depths.get(index)
        if depth is None:
            depth = 0.0 if isinstance(settings.get('depth'), str) else float(settings['depth']) if finite(settings.get('depth')) else 18.0
        if depth == 0:
            continue
        deepest = max(deepest, depth)
        dx, dy = depth * math.sqrt(3) / 2, -depth / 2
        filled = [p for p in entry['primitives'] if p['kind'] not in ('text', 'image') and p.get('paint', {}).get('fill') not in (None, '', 'none', 'transparent')]
        base = {k: v for k, v in entry.items() if k != 'primitives'}
        moved = {**base['bounds'], 'y': base['bounds']['y'] + dy, 'width': base['bounds']['width'] + dx, 'height': base['bounds']['height'] - dy}
        rectangles = [p for p in filled if p['kind'] == 'rect']
        if rectangles:
            walls = []
            for p in rectangles:
                b = p['bounds']
                x, y, right, bottom = b['x'], b['y'], b['x'] + b['width'], b['y'] + b['height']
                d = 'M%s,%sL%s,%sL%s,%sL%s,%sL%s,%sL%s,%sZ' % tuple(js_number(v) for v in (x, y, x + dx, y + dy, right + dx, y + dy, right + dx, bottom + dy, right, bottom, x, bottom))
                walls.append({'kind': 'path', 'd': d, 'paint': {**p['paint'], 'fill': _shade(p['paint'].get('fill')), 'stroke': 'none'}})
            sides.append({**base, 'bounds': moved, 'primitives': walls})
        curves = [p for p in filled if p['kind'] in ('path', 'ellipse')]
        if mark == 'area':
            for p in curves:
                if p['kind'] != 'path':
                    continue
                numbers = [float(v) for v in re.findall(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?', p['d'], re.I)]
                points = [(numbers[i * 2], numbers[i * 2 + 1]) for i in range(len(numbers) // 4)]
                if not points:
                    continue
                ribbon = [*points, *[(x + dx, y + dy) for x, y in reversed(points)]]
                wall = {'kind': 'path', 'd': 'M' + 'L'.join('%s,%s' % (js_number(x), js_number(y)) for x, y in ribbon) + 'Z',
                        'paint': {'fill': _shade(p['paint'].get('fill')), 'stroke': 'none', 'fill-opacity': .65, 'opacity': p['paint'].get('opacity', 1)}}
                sides.append({**base, 'bounds': moved, 'primitives': [wall]})
            continue
        if curves:
            m = entry['transform']
            for step in range(12, 0, -1):
                amount = step / 12
                sides.append({**base, 'transform': [m[0], m[1], m[2], m[3], m[4] + dx * amount, m[5] + dy * amount],
                              'primitives': [{**p, 'paint': {**p['paint'], 'fill': _shade(p['paint'].get('fill')), 'stroke': 'none'}} for p in curves]})
    first = max(0, next((i for i, e in enumerate(scene.entries) if e['target'] != 'view'), -1))
    scene.entries[first:first] = sides
    scene.extent_w += deepest * math.sqrt(3) / 2


def _default_mark(profile: str) -> str:
    specialised = profile[6:].split('@')[0]
    return 'bar' if specialised in ('basic', 'quality') else specialised


_COMMON = ('width', 'height', 'records', 'mark', 'x', 'y', 'x_type', 'unit', 'aggregate', 'filter', 'order', 'missing')
_SPECIFIC = {
    'bar': ('series', 'series_missing', 'arrangement', 'baseline', 'transform', 'layers', 'error'),
    'line': ('series', 'series_missing', 'arrangement', 'transform', 'layers', 'error', 'trend'),
    'area': ('series', 'series_missing', 'arrangement', 'baseline', 'transform', 'layers', 'error'),
    'point': ('series', 'series_missing', 'transform', 'layers', 'size', 'error', 'trend'),
    'pie': (), 'donut': ('inner_radius',), 'radar': ('series',), 'funnel': (), 'gauge': ('target', 'bands'), 'candlestick': ('open', 'high', 'low', 'close'),
    'histogram': ('bin_count', 'bins', 'normalize', 'outside', 'step'), 'density': (), 'qq': (), 'quantiledot': (), 'dotplot': (), 'beeswarm': (),
    'boxplot': ('quartiles', 'whiskers'), 'violin': (), 'topk': ('k', 'others'), 'treemap': ('depth',), 'tidytree': ('depth',), 'radialtree': ('depth',),
    'circlepack': ('depth',), 'sunburst': ('depth',), 'packedbubble': ('depth',), 'heatmap': ('series',), 'densityheatmap': ('bin_count',),
    'calendar': ('iso',), 'parallelcoords': ('series',), 'wordcloud': (), 'sankey': ('target',), 'arc': ('target',), 'force': ('target',), 'edgebundle': ('target',)}
_OPERATION_FIELDS = {'histogram': ('bins', 'normalize', 'outside'), 'pareto': (), 'waterfall': ('step', 'baseline'), 'boxplot': ('quartiles', 'whiskers')}


def chart_option_errors(profile: str, authored: Mapping[str, Any]) -> list[str]:
    """SBN's ``chartOptionErrors`` (projection-rules.ts): the options a mark admits, checked against what the view authored."""
    specialized = profile[6:].split('@')[0]
    transform = authored.get('transform') if isinstance(authored.get('transform'), str) else ''
    operation = transform in ('histogram', 'pareto', 'waterfall', 'boxplot')
    named = authored.get('mark') if isinstance(authored.get('mark'), str) else ''
    mark = named or (('boxplot' if transform == 'boxplot' else 'bar') if operation else 'bar' if specialized in ('basic', 'quality') else specialized)
    layers = [l if isinstance(l, Mapping) else {} for l in (authored.get('layers') if isinstance(authored.get('layers'), list) else [])]
    errors: list[str] = []
    if mark not in _SPECIFIC:
        errors.append('No chart operation is registered for ' + mark)
    extrudable = mark in ('bar', 'area', 'pie', 'donut', 'treemap')
    if operation:
        allowed = {n for n in _COMMON if n != 'aggregate'} | {'transform'} | set(_OPERATION_FIELDS[transform])
    else:
        allowed = set(_COMMON) | set(_SPECIFIC.get(mark, ()))
        if extrudable:
            allowed |= {'iso', 'depth'}
        if any(l.get('mark') == 'point' for l in layers):
            allowed.add('size')
        if any(l.get('mark') in ('line', 'point') for l in layers):
            allowed.add('trend')
    depth = authored.get('depth')
    if authored.get('iso') is True and extrudable and 'depth' in authored and depth is not None:
        if (not depth.strip()) if isinstance(depth, str) else (not finite(depth) or depth < 0 or depth > 2000):
            errors.append('Chart extrusion depth must be a channel name or a finite number between 0 and 2000')
    for name in authored:
        if name not in allowed:
            errors.append('Option %s does not apply to %s' % (name, mark))
    if not operation and mark == 'boxplot' and ((authored.get('quartiles') is not None and authored.get('quartiles') != 'linear')
                                                or (authored.get('whiskers') is not None and authored.get('whiskers') != 'iqr' and authored.get('whiskers') != 1.5)):
        errors.append('Direct boxplots use linear R7 quartiles and Tukey 1.5-IQR whiskers')
    return errors


def draw_chart(scene: DataScene, profile: str) -> None:
    settings = scene.settings
    mark = str(settings.get('mark'))
    layers = [l for l in items_of(settings.get('layers')) if isinstance(l, Mapping)]
    quality = str(settings.get('transform') or 'identity')
    authored_options = getattr(scene, 'authored', None)
    authored_options = dict(settings) if authored_options is None else dict(authored_options)
    authored = dict(authored_options)
    authored['mark'] = mark
    if settings.get('transform') is not None:
        authored['transform'] = settings['transform']
    for message in chart_option_errors(profile, authored):
        scene.issue(message, 'SBN-CHART-OPTION')
    if settings.get('aggregate') not in (None, 'none') and mark not in ('bar', 'pie', 'donut', 'topk'):
        scene.issue('Aggregation does not apply to %s.' % mark)
    if settings.get('aggregate') == 'count' and settings.get('unit') is not None:
        scene.issue('Count has no physical unit.')
    if quality != 'waterfall' and settings.get('baseline') not in (None, 0):
        scene.issue('Area-encoded marks require a zero baseline.')
    data = scene.data()
    if settings.get('iso') is True and isinstance(settings.get('depth'), str):
        for d in data:
            depth = value_at(d.values, settings['depth'])
            if not finite(depth) or depth < 0 or depth > 2000:
                scene.issue('Every extrusion depth must be finite and between 0 and 2000', 'SBN-CHART-DEPTH')
    x_key = str(settings.get('x') or (layers[0].get('x') if layers else '') or '')
    y_key = str(settings.get('y') or (layers[0].get('y') if layers else '') or '')
    series_key = str(settings.get('series') or '')
    # The sample marks read numbers unless the view itself names a type; a type inherited from elsewhere does not count for them.
    if mark in SAMPLE_MARKS and 'x_type' not in authored_options:
        x_type = 'number'
    else:
        x_type = settings.get('x_type')
        if not isinstance(x_type, str):
            x_type = 'number' if mark == 'densityheatmap' else 'date' if mark == 'calendar' else 'category'
    if quality in ('histogram', 'pareto', 'waterfall'):
        from . import chart_quality
        chart_quality.draw_quality(scene, mark, quality, data)
        return
    if quality == 'boxplot':
        whiskers = settings.get('whiskers')
        if mark != 'boxplot' or (settings.get('quartiles') is not None and settings.get('quartiles') != 'linear') or (
                whiskers is not None and not (whiskers in ('iqr', 'minmax') or (finite(whiskers) and whiskers == 1.5))):
            scene.issue('Boxplot transform requires boxplot mark, linear quartiles and iqr/1.5 or minmax whiskers.')
        for key in ('series', 'layers', 'arrangement', 'aggregate'):
            if key in authored_options:
                scene.issue('Boxplot transform does not admit authored %s.' % key)
    if not x_key or (not y_key and mark not in SAMPLE_MARKS and mark != 'candlestick'):
        scene.issue('Choose the required x and y channel bindings.')
        return
    if mark in SAMPLE_MARKS and (y_key or series_key):
        scene.issue('%s accepts raw x samples without y or series.' % mark)
        return
    points: list[Point] = []
    for d in data:
        raw_x = value_at(d.values, x_key)
        raw_y = 0 if mark in SAMPLE_MARKS or mark == 'candlestick' else value_at(d.values, y_key)
        x = numeric_date(raw_x) if x_type == 'date' else raw_x
        missing = raw_x is None or raw_y is None
        if missing and settings.get('missing') == 'skip':
            continue
        gap = raw_y is None and settings.get('missing') == 'gap' and mark in ('bar', 'line', 'area', 'point') and not layers
        bad_x = (not finite(x)) if x_type in ('number', 'date') else (not isinstance(x, str) and not finite(x))
        if (not finite(raw_y) and not gap) or bad_x:
            if finite(raw_y):
                message = 'Record %s has an invalid x value; numeric strings are not coerced.' % d.source
            elif raw_y is None:
                message = 'Record %s has no value for y (field %s).' % (d.source, y_key)
            else:
                message = 'Record %s has a y value that is not a number (field %s).' % (d.source, y_key)
            scene.issue(message, 'SBN-CHART-DATA', 'error', d.source)
            continue
        series = value_at(d.values, series_key) if series_key else ''
        if series_key and not isinstance(series, str) and not finite(series):
            scene.issue('Series labels must be present scalar values.')
            continue
        if settings.get('unit') and d.values.get('unit') is not None and d.values.get('unit') != settings.get('unit'):
            scene.issue('Record unit differs from the declared chart unit.')
            continue
        points.append(Point(d, x, 0.0 if gap else float(raw_y), _js(series), gap=bool(gap)))
    if layers:
        if str(settings.get('transform') or 'identity') != 'identity' or any(str(l.get('mark') or mark) not in ('bar', 'point', 'line', 'area') for l in layers):
            scene.issue('Layers require the identity transform and bar/point/line/area marks.')
            return
        names = unique([p.series for p in points])
        if series_key and len(layers) != len(names):
            scene.issue('Declare one layer per series in series order.')
            return
        layered: list[Point] = []
        for index, layer in enumerate(layers):
            for original in [p for p in points if not series_key or p.series == names[index]]:
                raw_x = value_at(original.datum.values, str(layer.get('x') or x_key))
                raw_y = value_at(original.datum.values, str(layer.get('y') or y_key))
                x = numeric_date(raw_x) if x_type == 'date' else raw_x
                if not finite(raw_y) or ((not isinstance(x, str) and not finite(x)) if x_type == 'category' else not finite(x)):
                    scene.issue('A layer channel is missing or has the wrong type.')
                    continue
                layered.append(replace(original, x=x, y=float(raw_y), series=original.series if series_key else 'Layer %d' % (index + 1), mark=str(layer.get('mark') or mark),
                                       color=str(layer.get('color') or COLORS[index % 7]), opacity=float(layer['opacity']) if finite(layer.get('opacity')) else 1.0))
        points = layered
    if scene.unavailable:
        return
    if mark not in ('bar', 'line', 'area', 'point', 'pie', 'donut', 'radar', 'heatmap', 'parallelcoords') and series_key:
        scene.issue('%s does not accept a series channel.' % mark)
        return
    categorical = (mark in HIERARCHY_MARKS or mark in LINK_MARKS or mark in ('radar', 'funnel', 'gauge', 'dotplot', 'boxplot', 'violin', 'beeswarm', 'topk', 'heatmap',
                                                                            'parallelcoords', 'wordcloud'))
    if categorical and x_type != 'category':
        scene.issue('%s requires categorical x.' % mark)
        return
    if mark == 'candlestick' and x_type == 'number':
        scene.issue('Candlestick x must be category or UTC date.')
        return
    if (mark == 'calendar' and x_type != 'date') or ((mark in SAMPLE_MARKS or mark == 'densityheatmap') and x_type != 'number'):
        scene.issue('%s has an incompatible x-axis type.' % mark)
        return
    if mark in ('heatmap', 'parallelcoords') and not series_key:
        scene.issue('%s requires a series binding.' % mark)
        return
    if mark == 'funnel' and len(unique([_js(p.x) for p in points])) < 2:
        scene.issue('Funnel requires at least two distinct stages.')
        return
    unique_coordinates = mark in ('bar', 'line', 'area', 'pie', 'donut', 'funnel', 'candlestick', 'topk')
    if unique_coordinates and str(settings.get('aggregate') or 'none') == 'none' and len(unique([repr((p.x, p.series)) for p in points])) != len(points):
        scene.issue('Duplicate coordinates require an applicable explicit aggregation.')
        return
    if not points and mark not in ('bar', 'line', 'area', 'point'):
        scene.issue('%s requires at least one record.' % mark)
        return
    if mark in HIERARCHY_MARKS or mark in LINK_MARKS:
        from . import chart_graph
        rows = []
        for p in points:
            values = {**p.datum.values, 'label': _js(p.x), 'value': p.y}
            if mark in LINK_MARKS:
                values = {**p.datum.values, 'source': _js(p.x), 'value': p.y, 'target': value_at(p.datum.values, str(settings.get('target') or 'target'))}
            rows.append(Datum(values, p.datum.source, p.datum.ordinal, p.datum.contributors))
        (chart_graph.draw_links if mark in LINK_MARKS else chart_graph.draw_hierarchy)(scene, mark, rows)
        return
    b = scene.bounds
    plot = {'x': b['x'] + 64, 'y': b['y'] + 50, 'width': max(80.0, float(settings['width']) - 96 if finite(settings.get('width')) else b['width'] - 96),
            'height': max(80.0, float(settings['height']) - 122 if finite(settings.get('height')) else b['height'] - 122)}

    def x_label(value: Any) -> str:
        return date_label(value) if x_type == 'date' and finite(value) else _js(value)

    def add_point(p: Point, bounds: Mapping[str, float], prims: list[dict[str, Any]], description: str = '', name: str | None = None) -> None:
        if name is None:
            name = '%s: %s%s' % (x_label(p.x), number_label(p.y), ' (%s)' % p.series if p.series else '')
        scene.add(name, bounds, prims, p.datum.source, p.datum.contributors, description)
        depth = value_at(p.datum.values, settings['depth']) if isinstance(settings.get('depth'), str) else None
        if scene.entries and finite(depth):
            scene.extrusion_depths[len(scene.entries) - 1] = depth        # the item the point added, for the extruded presentation

    def axes(x_domain: tuple[float, float], y_domain: tuple[float, float], categories: list[str] | None = None) -> None:
        unit_text, y_text = settings.get('unit'), settings.get('y')
        if mark == 'histogram':
            title = chart_samples.normalization_name(settings.get('normalize'))
        elif mark == 'density':
            title = 'Density'
        elif mark == 'candlestick':
            title = unit_text if isinstance(unit_text, str) else ''
        else:
            title = unit_text if isinstance(unit_text, str) else ds.binding_title(y_text if isinstance(y_text, str) else '')
        prims = [label(title, plot['x'], plot['y'] - 12, 11), path('M%s,%sV%sH%s' % (ds._n(plot['x']), ds._n(plot['y']), ds._n(plot['y'] + plot['height']), ds._n(plot['x'] + plot['width'])))]
        for i in range(6):
            y = plot['y'] + plot['height'] * (1 - i / 5)
            prims.append(path('M%s,%sH%s' % (ds._n(plot['x']), ds._n(y), ds._n(plot['x'] + plot['width'])), '#e2e8f0', **{'stroke-width': 1}))
            prims.append(label(number_label(interpolate(y_domain[0], y_domain[1], i / 5)), plot['x'] - 6, y + 4, 10, **{'text-anchor': 'end'}))
        if y_domain[0] < 0 < y_domain[1]:
            zero = plot['y'] + plot['height'] * (1 - (0 - y_domain[0]) / (y_domain[1] - y_domain[0]))
            prims.append(path('M%s,%sH%s' % (ds._n(plot['x']), ds._n(zero), ds._n(plot['x'] + plot['width']))))
        if categories is not None:
            for i, name in enumerate(categories):
                prims.append(label(name, plot['x'] + (i + 0.5) * plot['width'] / max(1, len(categories)), plot['y'] + plot['height'] + 18, 10, **{'text-anchor': 'middle'}))
        else:
            for i in range(6):
                value = interpolate(x_domain[0], x_domain[1], i / 5)
                prims.append(label(date_label(value) if x_type == 'date' else number_label(value), plot['x'] + plot['width'] * i / 5, plot['y'] + plot['height'] + 18, 10, **{'text-anchor': 'middle'}))
        if mark in ('histogram', 'density'):
            prims.append(label(unit_text if isinstance(unit_text, str) else ds.binding_title(x_key), plot['x'] + plot['width'] / 2, plot['y'] + plot['height'] + 38, 11, **{'text-anchor': 'middle'}))
        scene.add('Chart axes', {**plot, 'x': plot['x'] - 48, 'width': plot['width'] + 48, 'height': plot['height'] + 28}, prims)

    unit = ' ' + str(settings['unit']) if settings.get('unit') else ''
    if mark == 'gauge':
        _gauge(scene, points, plot, settings, add_point)
        return
    if mark == 'funnel':
        _funnel(scene, points, plot, settings, series_key, unit, add_point)
        return
    if mark in ('pie', 'donut'):
        _arcs(scene, points, plot, settings, series_key, unit, mark, add_point)
        return
    if mark in ('radar', 'parallelcoords'):
        _radar(scene, points, plot, settings, mark)
        return
    if mark == 'candlestick':
        _candles(scene, points, plot, settings, axes, x_label, add_point)
        return
    if mark in SAMPLE_MARKS or mark in ('dotplot', 'beeswarm', 'boxplot', 'violin') or mark in ('heatmap', 'densityheatmap', 'calendar', 'wordcloud'):
        from . import chart_dense, chart_distributions, chart_samples
        if mark in SAMPLE_MARKS:
            chart_samples.draw_samples(scene, points, mark, plot, axes, add_point)
        elif mark in ('dotplot', 'beeswarm', 'boxplot', 'violin'):
            chart_distributions.draw_distributions(scene, points, mark, plot, axes, add_point)
        else:
            chart_dense.draw_dense(scene, points, mark, plot, add_point)
        return
    if mark not in ('bar', 'point', 'line', 'area', 'topk'):
        scene.issue('No quantitative algorithm is registered for %s.' % mark)
        return
    _cartesian(scene, points, plot, settings, layers, mark, x_type, series_key, axes, x_label, add_point)


def _cartesian(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], layers: list[Mapping[str, Any]], mark: str, x_type: str,
               series_key: str, axes: Any, x_label: Any, add_point: Any) -> None:
    plotted = _aggregate(points, str(settings.get('aggregate') or 'none'), scene)
    if mark == 'topk':
        k = settings.get('k')
        k = k if finite(k) else 10                          # num(settings.k, 10)
        if not float(k).is_integer() or k < 1 or k > 100:
            scene.issue('Top-k requires k in 1..100.')
            return
        k = int(k)
        plotted = sorted(plotted, key=lambda p: (-p.y, _js(p.x), p.datum.ordinal))
        remainder, plotted = plotted[k:], plotted[:k]
        if remainder and settings.get('others') is not False:
            plotted.append(Point(ds.merged({}, [p.datum for p in remainder]), 'Others', total([p.y for p in remainder]), ''))
    how = str(settings.get('transform') or 'identity')
    if how != 'identity':
        maximum = max([abs(p.y) for p in plotted] + [0.0])
        if any(not p.gap and ((how == 'log' and p.y <= 0) or (how == 'sqrt' and p.y < 0)) for p in plotted) or (how == 'normalize' and maximum == 0):
            scene.issue('The selected transformation is undefined for supplied values.')
            return
        plotted = [replace(p, y=0.0 if p.gap else jsmath.log(p.y) if how == 'log' else math.sqrt(p.y) if how == 'sqrt' else p.y / maximum if how == 'normalize' else p.y) for p in plotted]
    categories = unique([_js(p.x) for p in plotted])
    series = unique([p.series for p in plotted])
    arrangement = str(settings.get('arrangement') or 'group')
    if len(series) > 20 or (series_key and len(categories) > 200):
        scene.issue('Series charts permit at most 20 series and 200 coordinates.')
        return
    if not layers and mark in ('bar', 'topk') and x_type != 'category':
        scene.issue('Bar/top-k require categorical x.')
        return
    if arrangement in ('stack', 'percent'):
        if any(p.gap for p in plotted) and settings.get('series_missing') != 'zero':
            scene.issue('Missing stacked values require explicit zero filling.')
            return
        if any(not any(_js(p.x) == c and p.series == s for p in plotted) for c in categories for s in series) and settings.get('series_missing') != 'zero':
            scene.issue('Stacks require complete data or explicit zero-filled series.')
            return
        if arrangement == 'percent' and (any(p.y < 0 for p in plotted) or any(total([p.y for p in plotted if _js(p.x) == c]) <= 0 for c in categories)):
            scene.issue('Percent stacks require nonnegative values and positive totals.')
            return
    totals_by = {c: total([p.y for p in plotted if _js(p.x) == c]) for c in categories}
    if arrangement == 'percent' and any(not math.isfinite(v) for v in totals_by.values()):
        scene.issue('Category totals exceed the finite numeric range.')
        return
    offsets: dict[int, float] = {}
    running: dict[str, list[float]] = {}
    for p in plotted:
        sums = running.setdefault(_js(p.x), [0.0, 0.0])
        y = p.y / totals_by[_js(p.x)] * 100 if arrangement == 'percent' else p.y
        p.y = y
        offsets[id(p)] = sums[0 if y < 0 else 1] if arrangement in ('stack', 'percent') else 0.0
        sums[0 if y < 0 else 1] += y
    errors = settings.get('error') if isinstance(settings.get('error'), Mapping) else {}

    def error_ends(p: Point) -> tuple[Any, Any]:
        amount = value_at(p.datum.values, str(errors.get('value'))) if errors.get('value') else None
        low = value_at(p.datum.values, str(errors['low'])) if errors.get('low') else (p.y - amount if finite(amount) else None)
        high = value_at(p.datum.values, str(errors['high'])) if errors.get('high') else (p.y + amount if finite(amount) else None)
        return low, high
    error_values = [v for p in plotted if not p.gap for v in error_ends(p) if finite(v)]
    y_domain = extent([offsets[id(p)] + p.y for p in plotted if not p.gap] + error_values, True)
    x_domain = (0.0, float(len(categories))) if x_type == 'category' else extent([float(p.x) for p in plotted])
    ys = scale(y_domain, [plot['y'] + plot['height'], plot['y']])
    sx = scale(x_domain, [plot['x'], plot['x'] + plot['width']])

    def xs(p: Point) -> float:
        return plot['x'] + (categories.index(_js(p.x)) + 0.5) * plot['width'] / max(1, len(categories)) if x_type == 'category' else sx(float(p.x))
    axes(x_domain, y_domain, categories if x_type == 'category' else None)

    def mark_for(p: Point) -> str:
        return p.mark or mark

    def color_for(p: Point) -> str:
        if p.color:
            return p.color
        if mark == 'topk' and p.x == 'Others':
            return '#C6D5E6'
        by_category = len(series) == 1 and mark_for(p) in ('bar', 'topk', 'point')
        return COLORS[(categories.index(_js(p.x)) if by_category else series.index(p.series)) % 7]
    if any(series):
        first = {s: next(p for p in plotted if p.series == s) for s in series}
        scene.legend([(s, color_for(first[s])) for s in series])
    if mark == 'topk':
        scene.caption('Top %s categories by value%s.' % (_js(settings['k'] if finite(settings.get('k')) else 10), '; remaining values grouped as Others' if settings.get('others') is not False else ''))
    if any(mark_for(p) in ('bar', 'topk') and x_type != 'category' for p in plotted):
        scene.issue('Layer marks must match the shared x-axis type.')
        return
    bar_names = [s for s in series if next((mark_for(r) for r in plotted if r.series == s), None) in ('bar', 'topk')]
    bar_centre: dict[int, float] = {}
    for p in plotted:
        if p.gap:
            scene.add('%s: missing' % x_label(p.x), {'x': xs(p) - 24, 'y': plot['y'] + plot['height'] + 22, 'width': 48, 'height': 18},
                      [label('missing', xs(p), plot['y'] + plot['height'] + 34, 10, **{'text-anchor': 'middle'})], p.datum.source, p.datum.contributors)
            continue
        shape = mark_for(p)
        opacity = p.opacity if p.opacity is not None else 1
        if shape in ('bar', 'topk'):
            i = bar_names.index(p.series) if p.series in bar_names else -1
            band = plot['width'] / max(1, len(categories))
            width = band * 0.8 / (max(1, len(bar_names)) if arrangement == 'group' else 1)
            x = xs(p) - band * 0.4 + (i * width if arrangement == 'group' else 0)
            base = offsets[id(p)]
            y = ys(max(base, base + p.y))
            height = max(0.0, ys(min(base, base + p.y)) - y)
            bounds = {'x': x, 'y': y, 'width': max(1.0, width - 1), 'height': height}
            bar_centre[id(p)] = x + width / 2
            add_point(p, bounds, [box(bounds, color_for(p), 'none', opacity=opacity)], 'Contributors: ' + ', '.join(p.datum.contributors))
        elif shape == 'point':
            raw = value_at(p.datum.values, str(settings['size'])) if settings.get('size') else 25
            if not finite(raw) or raw < 0:
                scene.issue('Point size requires a finite nonnegative value.')
                continue
            radius = math.sqrt(raw)
            add_point(p, {'x': xs(p) - radius, 'y': ys(p.y) - radius, 'width': radius * 2, 'height': radius * 2}, [ellipse(xs(p), ys(p.y), radius, color_for(p), opacity=opacity)])
    for name in series:
        rows = [p for p in plotted if p.series == name]
        shape = mark_for(rows[0]) if rows else mark
        if shape not in ('line', 'area'):
            continue
        if len({repr(p.x) for p in rows}) != len(rows):
            scene.issue('Line and area series require unique x coordinates.')
            continue
        segments: list[list[Point]] = [[]]
        for category in categories if x_type == 'category' else [_js(p.x) for p in rows]:
            p = next((r for r in rows if _js(r.x) == category), None)
            if p and not p.gap:
                segments[-1].append(p)
            elif p and p.gap:
                segments.append([])
            elif settings.get('series_missing') == 'zero':
                segments[-1].append(replace(rows[0], x=category, y=0.0))
            elif settings.get('series_missing') == 'error':
                scene.issue('Series %s is missing %s.' % (name, category))
            else:
                segments.append([])
        for segment in [s for s in segments if s]:
            coords = [(xs(p), ys(p.y + offsets.get(id(p), 0.0))) for p in segment]
            bottom = [(xs(p), ys(offsets.get(id(p), 0.0))) for p in reversed(segment)]
            color = color_for(segment[0])
            extra: dict[str, Any] = {'fill-opacity': 0.2, 'opacity': segment[0].opacity if segment[0].opacity is not None else 1, 'stroke-width': 2}
            if series.index(name) % 2:
                extra['stroke-dasharray'] = '6 3'
            prims = [path(points_path([*coords, *bottom] if shape == 'area' else coords, shape == 'area'), color, color if shape == 'area' else 'none', **extra)]
            if shape == 'line' and not any(l.get('mark') == 'point' for l in layers):
                prims += [ellipse(x, y, 3, color) for x, y in coords]
            scene.add(name or shape, plot, prims, segment[0].datum.source, [c for p in segment for c in p.datum.contributors])
    trend = settings.get('trend')
    if trend and (not isinstance(trend, Mapping) or trend.get('show') is not False):
        try:
            method = str((trend.get('method') if isinstance(trend, Mapping) else None) or 'linear')
            if method not in ('linear', 'loess'):
                raise ValueError('Trend method must be linear or loess.')
            if x_type != 'number':
                raise ValueError('Trend requires numeric x.')
            values = [(float(p.x), p.y) for p in plotted if not p.gap]
            if method == 'linear':
                slope, intercept = stats.linear_trend(values)
                fitted = [(x, slope * x + intercept) for x in x_domain]
            else:
                fitted = stats.loess_trend(values)
            ends = [(sx(x), ys(y)) for x, y in fitted]
            scene.add('Linear trend' if method == 'linear' else 'LOESS trend', plot, [path(points_path(ends), '#dc2626', 'none', **{'stroke-dasharray': '6 3'})], 'view',
                      [c for p in plotted for c in p.datum.contributors], 'Least-squares linear fit' if method == 'linear' else 'Local linear fit; tricube weights; 2/3 span; no robust iterations')
        except (ValueError, ArithmeticError) as error:
            scene.issue(str(error), 'SBN-PJW04', 'warning')
    if errors:
        for p in [q for q in plotted if not q.gap]:
            lo, hi = error_ends(p)
            if not finite(lo) or not finite(hi) or lo > hi:
                scene.issue('Error bounds must be finite and increasing.')
                continue
            x = bar_centre.get(id(p), xs(p))
            scene.add('Error interval', bounds_of([(x, ys(lo)), (x, ys(hi))], 4),
                      [path('M%s,%sV%sM%s,%sh8M%s,%sh8' % (ds._n(x), ds._n(ys(lo)), ds._n(ys(hi)), ds._n(x - 4), ds._n(ys(lo)), ds._n(x - 4), ds._n(ys(hi))), '#334155')],
                      p.datum.source, p.datum.contributors)
    if settings.get('iso') is True:
        scene.caption('Top faces preserve the value scale; depth is a presentation setting.')


def _gauge_bands(option: Any) -> list[tuple[float, float, str]] | None:
    """The bands of a gauge as (from, to, colour); None when the option is not one to eight entries whose ``to`` rises strictly to 100."""
    if option is None:
        option = [{'to': 25}, {'to': 50}, {'to': 75}, {'to': 100}]
    if isinstance(option, Mapping) and set(option) == {'items'}:  # an SBN list option arrives as {'items': [...]}
        option = option['items']
    if not isinstance(option, (list, tuple)) or not 1 <= len(option) <= 8:
        return None
    bands, previous = [], 0.0
    for i, entry in enumerate(option):
        end = entry.get('to') if isinstance(entry, Mapping) else None
        if isinstance(end, bool) or not finite(end) or not end > previous:
            return None
        colour = entry.get('color')
        if isinstance(colour, str) and re.fullmatch(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})', colour):
            fill = colour
        elif isinstance(colour, (int, float)) and not isinstance(colour, bool) and float(colour).is_integer():
            fill = COLORS[int(colour) % 7]
        else:
            fill = COLORS[i % 7]
        bands.append((previous, float(end), fill))
        previous = float(end)
    return bands if previous == 100 else None


def _gauge(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], add_point: Any) -> None:
    target = settings.get('target')
    if len(points) != 1 or points[0].y < 0 or points[0].y > 100 or (target is not None and (not finite(target) or target < 0 or target > 100)):
        scene.issue('Gauge requires one value and optional target in 0..100.')
        return
    bands = _gauge_bands(settings.get('bands'))
    if bands is None:
        scene.issue('Gauge bands must be one to eight entries whose to rises to 100.')
        return
    p = points[0]
    radius = min(plot['width'] / 2 - 35, plot['height'] - 50)
    cx, cy = plot['x'] + plot['width'] / 2, plot['y'] + radius + 12
    inner = radius * 0.78
    prims = [path(arc_path(cx, cy, radius, math.pi + math.pi * start / 100, math.pi + math.pi * end / 100, inner), '#fff', colour)
             for start, end, colour in bands]
    for tick in [0] + [end for _start, end, _colour in bands]:
        a = math.pi + math.pi * tick / 100
        prims.append(label(number_label(tick), cx + (radius + 22) * jsmath.cos(a), cy + (radius + 22) * jsmath.sin(a) + 4, 11, **{'text-anchor': 'middle'}))
    a = math.pi + math.pi * p.y / 100
    prims += [path('M%s,%sL%s,%s' % (ds._n(cx), ds._n(cy), ds._n(cx + (inner - 10) * jsmath.cos(a)), ds._n(cy + (inner - 10) * jsmath.sin(a))), '#1E2D43', 'none', **{'stroke-width': 3}),
              ellipse(cx, cy, 5, '#1E2D43'), label('%s%%' % number_label(p.y), cx, cy - radius * 0.28, 26, **{'text-anchor': 'middle'}),
              label(_js(p.x), cx, cy + 34, 14, **{'text-anchor': 'middle'})]
    if finite(target):
        t = math.pi + math.pi * target / 100
        prims.append(path('M%s,%sL%s,%s' % (ds._n(cx + (radius + 2) * jsmath.cos(t)), ds._n(cy + (radius + 2) * jsmath.sin(t)), ds._n(cx + (radius + 16) * jsmath.cos(t)),
                                             ds._n(cy + (radius + 16) * jsmath.sin(t))), '#1E2D43', 'none', **{'stroke-width': 3}))
    add_point(p, plot, prims)
    scene.caption('Gauge: 0–100%%; needle encodes value%s.' % ('; outer tick marks target %s%%' % _js(target) if finite(target) else ''))


def _funnel(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], series_key: str, unit: str, add_point: Any) -> None:
    if series_key or any(p.y < 0 for p in points):
        scene.issue('Funnel requires nonnegative values without series.')
        return
    maximum = max([p.y for p in points] + [1.0])
    height = max(20.0, plot['height'] / len(points))
    center = plot['x'] + plot['width'] / 2
    for i, p in enumerate(points):
        top = plot['width'] * p.y / maximum
        bottom = plot['width'] * (points[i + 1].y if i + 1 < len(points) else p.y) / maximum
        y = plot['y'] + i * height
        text = '%s: %s%s' % (_js(p.x), grouped(p.y), unit)
        inside = scene.measure(text) < min(top, bottom) - 16
        shape = [(center - top / 2, y), (center + top / 2, y), (center + bottom / 2, y + height), (center - bottom / 2, y + height)]
        extra = {'text-anchor': 'middle' if inside else 'start', 'fill': '#ffffff' if inside else ds.DEFAULT_INK}
        add_point(p, bounds_of(shape), [path(points_path(shape, True), '#fff', COLORS[i % 7]),
                                        label(text, center if inside else center + max(top, bottom) / 2 + 12, y + height / 2 + 4, 12, **extra)])
    scene.caption('Stage widths encode values; %d stages; total %s%s.' % (len(points), grouped(total([p.y for p in points])), unit))


def _arcs(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], series_key: str, unit: str, mark: str, add_point: Any) -> None:
    rows = _aggregate(points, str(settings.get('aggregate') or 'none'), scene)
    if any(p.y < 0 for p in rows) or not total([p.y for p in rows]) > 0 or series_key:
        scene.issue('Arc shares require nonnegative values and a positive total without series.')
        return
    whole = total([p.y for p in rows])
    legend_w = min(240.0, plot['width'] * 0.35)
    cx, cy = plot['x'] + (plot['width'] - legend_w) / 2, plot['y'] + plot['height'] / 2
    radius = min(plot['width'] - legend_w - 24, plot['height']) / 2
    hole = min(radius * 0.9, float(settings['inner_radius']) if finite(settings.get('inner_radius')) else radius * 0.55) if mark == 'donut' else 0.0
    label_radius = (hole + radius) / 2 if hole > 0 else radius * 0.72
    angle = -math.pi / 2
    for i, p in enumerate(rows):
        end = angle + p.y / whole * math.pi * 2
        if end > angle:
            prims = [path(arc_path(cx, cy, radius, angle, end, hole), '#fff', COLORS[i % 7])]
            if p.y / whole > 0.05:
                mid = (angle + end) / 2
                prims.append(label('%s%%' % number_label(p.y / whole * 100), cx + jsmath.cos(mid) * label_radius, cy + jsmath.sin(mid) * label_radius, 11, **{'text-anchor': 'middle', 'fill': '#ffffff'}))
            add_point(p, {'x': cx - radius, 'y': cy - radius, 'width': radius * 2, 'height': radius * 2}, prims)
        angle = end
    scene.legend([('%s: %s%s' % (_js(p.x), number_label(p.y), unit), COLORS[i % 7]) for i, p in enumerate(rows)], plot['x'] + plot['width'] - legend_w, plot['y'] + 20, True)
    scene.caption('Shares of total %s%s; angles encode values.' % (number_label(whole), unit))


def _radar(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], mark: str) -> None:
    categories = unique([_js(p.x) for p in points])
    series = unique([p.series for p in points])
    limit = 40 if mark == 'radar' else 24
    if len(categories) < (3 if mark == 'radar' else 2) or len(categories) > limit or len(points) != len({repr((p.x, p.series)) for p in points}):
        scene.issue('Axes and series must have unique samples and stay within the axis bound.')
        return
    by_category = [[p for p in points if _js(p.x) == c] for c in categories]
    domains = [extent([p.y for p in values]) for values in by_category]
    maximum = max([p.y for p in points] + [1.0])
    center = (plot['x'] + plot['width'] / 2, plot['y'] + plot['height'] / 2)
    radius = min(plot['width'], plot['height']) * 0.42

    def point(index: int, value: float | None) -> tuple[float, float]:
        if mark == 'radar':
            a = index * 2 * math.pi / len(categories) - math.pi / 2
            v = value or 0.0
            return center[0] + jsmath.cos(a) * radius * v / maximum, center[1] + jsmath.sin(a) * radius * v / maximum
        constant = all(q.y == by_category[index][0].y for q in by_category[index])
        x = plot['x'] + index * plot['width'] / (len(categories) - 1)
        return x, (plot['y'] + plot['height'] / 2) if value is None or constant else scale(domains[index], [plot['y'] + plot['height'], plot['y']])(value)
    if mark == 'radar' and any(p.y < 0 for p in points):
        scene.issue('Radar values must be nonnegative.')
        return
    y_name = scene.settings.get('y')
    scene.legend([(name or ds.binding_title(y_name if isinstance(y_name, str) else ''), COLORS[i % 7]) for i, name in enumerate(series)])
    if mark == 'radar':
        for ring in range(1, 5):
            scene.add('Radar scale', plot, [path(points_path([point(i, maximum * ring / 4) for i in range(len(categories))], True), '#D9E3EF'),
                                            label(number_label(maximum * ring / 4), center[0] + 6, center[1] - radius * ring / 4, 10)])
    for i, category in enumerate(categories):
        end = point(i, maximum) if mark == 'radar' else (plot['x'] + i * plot['width'] / (len(categories) - 1), plot['y'])
        start = center if mark == 'radar' else (end[0], plot['y'] + plot['height'])
        prims = [path(points_path([start, end]), '#cbd5e1'), label(category, end[0], end[1] - 6, 11, **{'text-anchor': 'middle'})]
        if mark == 'parallelcoords':
            prims += [label(number_label(domains[i][1]), end[0] + 6, end[1] + 14, 10), label(number_label(domains[i][0]), end[0] + 6, plot['y'] + plot['height'] - 4, 10)]
        scene.add(category, plot, prims)
    omitted: list[str] = []
    for si, name in enumerate(series):
        members = [p for p in points if p.series == name]
        coords: list[tuple[float, float]] = []
        unknown_at: list[bool] = []
        absent: list[str] = []
        for i, category in enumerate(categories):
            p = next((v for v in members if _js(v.x) == category), None)
            is_unknown = False
            if p is None:
                if mark == 'radar':
                    scene.issue('Radar requires a declared value at every series/axis intersection.')
                    absent.append(category)
                    continue
                is_unknown = True
            if mark == 'parallelcoords' and all(v.y == by_category[i][0].y for v in by_category[i]):
                is_unknown = True
            unknown_at.append(is_unknown)
            coords.append(point(i, p.y if p else None))
        if len(coords) != len(categories):
            omitted.append('%s (no value for %s)' % (name or mark, ', '.join(absent)))
            continue
        unknown = any(unknown_at)
        if unknown:
            scene.issue('Constant or missing axes are UNKNOWN at mid-height.', 'SBN-PJW04', 'warning')
        color = COLORS[si % 7]
        scene.add(name or mark, plot, [path(points_path(coords, mark == 'radar'), color, color if mark == 'radar' else 'none', **{'fill-opacity': 0.12}), *[ellipse(x, y, 3, '#fff', stroke=color, **{'stroke-width': 1.5}) if unknown_at[k] else ellipse(x, y, 3, color) for k, (x, y) in enumerate(coords)]],
                  members[0].datum.source, [c for p in members for c in p.datum.contributors])
    unit = ' ' + str(settings['unit']) if settings.get('unit') else ''
    scene.caption('Shared radial scale: 0–%s%s.%s' % (number_label(maximum), unit, ' Omitted: %s.' % '; '.join(omitted) if omitted else '') if mark == 'radar' else
                  'Each axis is normalized independently; constant or missing values are UNKNOWN at mid-height.')


def _candles(scene: DataScene, points: list[Point], plot: dict[str, float], settings: Mapping[str, Any], axes: Any, x_label: Any, add_point: Any) -> None:
    rows = [(p, *(value_at(p.datum.values, str(settings.get(k) or k)) for k in ('open', 'high', 'low', 'close'))) for p in points]
    if any(not all(finite(v) for v in r[1:]) or r[3] > min(r[1], r[4]) or r[2] < max(r[1], r[4]) for r in rows):
        scene.issue('OHLC values must be finite and enclosed by low/high.')
        return
    domain = extent([v for r in rows for v in (r[3], r[2])])
    ys = scale(domain, [plot['y'] + plot['height'], plot['y']])
    step = plot['width'] / max(1, len(rows))
    axes((0.0, float(len(rows))), domain, [x_label(r[0].x) for r in rows])
    for i, (p, o, h, l, c) in enumerate(rows):
        x = plot['x'] + (i + 0.5) * step
        top, bottom = ys(max(o, c)), ys(min(o, c))
        fill = COLORS[1] if c >= o else COLORS[2]
        add_point(p, {'x': x - step * 0.22, 'y': ys(h), 'width': step * 0.44, 'height': ys(l) - ys(h)},
                  [path('M%s,%sV%s' % (ds._n(x), ds._n(ys(h)), ds._n(ys(l))), fill), box({'x': x - step * 0.22, 'y': top, 'width': step * 0.44, 'height': max(1.0, bottom - top)}, fill)],
                  'Open %s; high %s; low %s; close %s' % (_js(o), _js(h), _js(l), _js(c)), '%s: close %s' % (x_label(p.x), number_label(c)))
    scene.caption('OHLC: bodies span open to close; wicks span low to high; green indicates close at or above open, brown indicates a fall.')
