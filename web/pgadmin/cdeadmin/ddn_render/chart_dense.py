"""The dense marks (heatmap, densityheatmap, calendar, wordcloud) of the chart profiles: ScratchBird Studio's own implementation of the reference
tools' ``drawDense`` (SBN has not written a chapter for these marks yet)."""
from __future__ import annotations

import datetime
import json
import math

from . import jsmath
from . import datascene as ds
from .datascene import COLORS, box, color_scale, extent, finite, interpolate, label, number_label, ramp_position, unique

DAY = 86400000
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def _js(value):
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    return str(value)


def _utc(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)


def _weekday(ms):
    """Days since Monday (JavaScript's (getUTCDay() + 6) % 7)."""
    return _utc(ms).weekday()


def draw_dense(scene, points, mark, plot, add_point):
    settings = scene.settings
    if mark == 'wordcloud':
        _wordcloud(scene, points, plot)
        return
    if mark == 'densityheatmap' and (all(p.x == points[0].x for p in points) or all(p.y == points[0].y for p in points)):
        scene.issue('Density heatmap is UNKNOWN when either coordinate has zero range.', 'SBN-PJ132')
        return
    if mark == 'densityheatmap':
        _density(scene, points, plot)
        return
    domain = extent([p.y for p in points])
    if mark == 'calendar':
        _calendar(scene, points, plot, domain)
        return
    columns = unique([_js(p.x) for p in points])
    rows = unique([p.series for p in points])
    if len(columns) > 60 or len(rows) > 60:
        scene.issue('Heatmap is bounded to 60 by 60 cells.')
        return
    if len({json.dumps([_js(p.x), p.series]) for p in points}) != len(points):
        scene.issue('Heatmap has duplicate category/series cells.')
        return
    scene.intensity(domain, str(settings.get('unit') or ''))      # the checks come before the legend, so every refusal shows its message
    scene.caption('Color encodes cell value; missing category/series pairs are blank.')
    width = plot['width'] / max(1, len(columns))
    height = plot['height'] / max(1, len(rows))
    for i, c in enumerate(columns):
        scene.add(c, plot, [label(c, plot['x'] + (i + 0.5) * width, plot['y'] + plot['height'] + 16, 11, **{'text-anchor': 'middle'})])
    for i, r in enumerate(rows):
        scene.add(r, plot, [label(r, plot['x'] - 6, plot['y'] + (i + 0.5) * height, 11, **{'text-anchor': 'end'})])
    for p in points:
        b = {'x': plot['x'] + columns.index(_js(p.x)) * width, 'y': plot['y'] + rows.index(p.series) * height, 'width': width, 'height': height}
        scene.add('%s, %s: %s' % (_js(p.x), p.series, _js(p.y)), b,
                  [box(b, color_scale(p.y, domain), '#fff'), label(number_label(p.y), b['x'] + width / 2, b['y'] + height / 2 + 4, 11, **{'text-anchor': 'middle'},
                       **({'fill': '#ffffff'} if ramp_position(p.y, domain) > .5 + 1e-9 else {}))],
                  p.datum.source, p.datum.contributors)


def _wordcloud(scene, points, plot):
    if len(points) > 120 or any(p.y <= 0 for p in points) or len({p.x for p in points}) != len(points):
        scene.issue('Word clouds require at most 120 unique labels with positive weights.')
        return
    maximum = max(p.y for p in points)
    occupied = []
    omitted = []
    ordered = sorted(points, key=lambda p: (-p.y, _js(p.x), p.datum.ordinal))
    for index, p in enumerate(ordered):
        size = 15 + (max(30.0, min(58.0, plot['width'] / 9)) - 15) * math.sqrt(p.y / maximum)
        width = scene.measure(_js(p.x), size) * 1.08 + 10
        height = size * 1.3 * scene.ratio
        found = None
        for step in range(410):
            angle = step * 0.22
            radius = angle * 5
            b = {'x': plot['x'] + plot['width'] / 2 + radius * jsmath.cos(angle) - width / 2, 'y': plot['y'] + plot['height'] / 2 + radius * jsmath.sin(angle) * 0.72 - height / 2,
                 'width': width, 'height': height}
            if b['x'] < plot['x'] or b['y'] < plot['y'] or b['x'] + width > plot['x'] + plot['width'] or b['y'] + height > plot['y'] + plot['height']:
                continue
            if not any(a['x'] < b['x'] + b['width'] + 3 and a['x'] + a['width'] + 3 > b['x'] and a['y'] < b['y'] + b['height'] + 3 and a['y'] + a['height'] + 3 > b['y'] for a in occupied):
                found = b
                break
        if found is None:
            scene.issue('Word %s does not fit and is omitted.' % _js(p.x), 'SBN-PJW04', 'warning', p.datum.source)
            omitted.append(_js(p.x))
            continue
        occupied.append(found)
        scene.add('%s: %s' % (_js(p.x), _js(p.y)), found,
                  [label(_js(p.x), found['x'] + width / 2, found['y'] + height / 2 + size * 0.35, size, **{'text-anchor': 'middle', 'fill': COLORS[index % len(COLORS)], 'font-weight': 700})],
                  p.datum.source, p.datum.contributors)
    scene.caption('Word size encodes weight; placement is deterministic and has no quantitative meaning.'
                  + (' Omitted (no room): %s.' % ', '.join(omitted) if omitted else ''))


def _density(scene, points, plot):
    raw = scene.settings.get('bin_count')
    count = float(raw) if finite(raw) else 20.0
    if not count.is_integer() or count < 2 or count > 60:
        scene.issue('Density heatmap requires 2..60 bins per axis.')
        return
    count = int(count)
    xd = extent([float(p.x) for p in points])
    yd = extent([p.y for p in points])
    groups = {}
    for p in points:
        ix = min(count - 1, math.floor((float(p.x) - xd[0]) / (xd[1] - xd[0]) * count))
        iy = min(count - 1, math.floor((p.y - yd[0]) / (yd[1] - yd[0]) * count))
        groups.setdefault((ix, iy), []).append(p)
    maximum = max(len(v) for v in groups.values())
    scene.intensity([0, maximum], 'observations / bin')
    prims = []
    for i in range(6):
        prims.append(label(number_label(interpolate(xd[0], xd[1], i / 5)), plot['x'] + plot['width'] * i / 5, plot['y'] + plot['height'] + 18, 10, **{'text-anchor': 'middle'}))
        prims.append(label(number_label(interpolate(yd[0], yd[1], i / 5)), plot['x'] - 7, plot['y'] + plot['height'] * (1 - i / 5) + 4, 10, **{'text-anchor': 'end'}))
    scene.add('Density heatmap axes', plot, prims)
    scene.caption('%d × %d bins; color encodes observation count; empty bins are blank.' % (count, count))
    for (ix, iy), values in groups.items():
        b = {'x': plot['x'] + ix * plot['width'] / count, 'y': plot['y'] + (count - 1 - iy) * plot['height'] / count, 'width': plot['width'] / count, 'height': plot['height'] / count}
        scene.add('Bin %d:%d: %d' % (ix, iy, len(values)), b, [box(b, color_scale(len(values), [0, maximum]), '#fff')], values[0].datum.source, [c for p in values for c in p.datum.contributors])


def _calendar(scene, points, plot, domain):
    if len({ds.iso_day(_utc(float(p.x))) for p in points}) != len(points):
        scene.issue('Calendar has more than one value for a UTC day.')
        return
    minimum = min(float(p.x) for p in points)
    maximum = max(float(p.x) for p in points)
    midnight = math.floor(minimum / DAY) * DAY
    start = midnight - _weekday(midnight) * DAY
    weeks = math.floor((maximum - start) / (7 * DAY)) + 1
    cell = min(28.0, plot['width'] / weeks, plot['height'] / 7)
    if weeks > 5220:
        scene.issue('Calendar span exceeds 100 years.')
        return
    scene.intensity(domain, str(scene.settings.get('unit') or ''))
    lift = 16 if scene.settings.get('iso') else 0                # month names clear of the ISO week numbers
    for i, name in enumerate(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')):
        scene.add(name, {'x': plot['x'] - 32, 'y': plot['y'] + i * cell, 'width': 30, 'height': cell}, [label(name, plot['x'] - 6, plot['y'] + (i + 0.65) * cell, 10, **{'text-anchor': 'end'})])
    month = ''
    for week in range(weeks):
        date = _utc(start + week * 7 * DAY)
        name = '%s %d' % (MONTHS[date.month - 1], date.year)
        if name != month:
            scene.add(name, {'x': plot['x'] + week * cell, 'y': plot['y'] - 24 - lift, 'width': cell, 'height': 20}, [label(name, plot['x'] + week * cell, plot['y'] - 10 - lift, 10)])
            month = name
    scene.caption('Monday-first calendar; UTC days; color encodes value; missing days are blank.')
    if scene.settings.get('iso'):
        for week in range(weeks):
            monday = start + week * 7 * DAY
            year = _utc(monday + 3 * DAY).year
            january4 = datetime.datetime(year, 1, 4, tzinfo=datetime.timezone.utc).timestamp() * 1000
            week_one = january4 - _weekday(january4) * DAY
            number = 1 + int(math.floor((monday - week_one) / (7 * DAY) + 0.5))
            scene.add('ISO week %d-W%02d' % (year, number), {'x': plot['x'] + week * cell, 'y': plot['y'] - 18, 'width': cell, 'height': 18},
                      [label('W%d' % number, plot['x'] + (week + 0.5) * cell, plot['y'] - 5, 9, **{'text-anchor': 'middle'})])
    for p in points:
        index = math.floor((float(p.x) - start) / DAY)
        b = {'x': plot['x'] + (index // 7) * cell, 'y': plot['y'] + (index % 7) * cell, 'width': cell - 1, 'height': cell - 1}
        scene.add('%s: %s' % (ds.iso_day(_utc(float(p.x))), _js(p.y)), b, [box(b, color_scale(p.y, domain), '#fff')], p.datum.source, p.datum.contributors)
