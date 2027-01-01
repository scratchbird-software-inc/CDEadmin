##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The geographic profiles ``geo.outline@1``, ``geo.symbols@1`` and ``geo.choropleth@1`` (analytics module section 14.1, tier 2 "map").

ScratchBird Studio's own implementation of what the DDN reference tools draw for them (``data-geo.ts``): the six projections, the antimeridian and
hemisphere clipping, the GeoJSON reader and the outline, symbol and choropleth marks. Like every data view it draws through
:class:`datascene.DataScene`; :func:`build` returns the items and the size of the frame (the same contract as :func:`chart.build`).

The view declares its boundaries with the ``geography`` option; the shapes are never fetched. They are found in this order: a value the caller
supplies for the declaring record (``supplied``, keyed by ``json.dumps([file, id], separators=(',', ':'))``, the reference's ``refKey``), the ``bytes`` of an asset record, the
record's ``metadata.x_record.geography``, a value the caller supplies for the option text itself, and the option text when it is a JSON object.
With no geography the view reports ``Declared geography is unavailable; supply local GeoJSON.`` and draws the "Projection needs valid data" item.

Differences from the reference: a document is one file, so ``geography`` references of the form ``[file, name]`` or ``file::name`` resolve only when
the file is the view's own (``file`` argument of :func:`build`); the DDN parser here has no ``asset`` record, so an asset is any record whose
``path`` is the declared name.
"""
from __future__ import annotations

import json
import math
from typing import Any, Mapping, Sequence

from . import jsmath
from . import data_surfaces
from .datascene import (COLORS, DataScene, Datum, ellipse, extent, finite, items_of, js_number, js_string, label, number_label, path, points_path)

Coordinate = tuple
PROJECTIONS = ('mercator', 'equirectangular', 'albers', 'orthographic', 'equalEarth', 'cartesian')
PROFILES = ('geo.choropleth@1', 'geo.symbols@1', 'geo.outline@1')
ALLOCATED = {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 590.0}
MAX_COLLECTION_DEPTH = 32
MAX_COORDINATES = 100000
_UNDEFINED = object()


def is_geo(profile: str) -> bool:
    return profile.startswith('geo.')


def _str(value: Any, fallback: str = '') -> str:
    return value if isinstance(value, str) else fallback


def _object(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _array(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _truthy(value: Any) -> bool:
    """JavaScript truthiness of a JSON value."""
    if value is None or value is _UNDEFINED or value is False:
        return False
    if isinstance(value, str):
        return value != ''
    if isinstance(value, (int, float)):
        return value != 0 and value == value
    return True


def _js_to_string(value: Any) -> str:
    """JavaScript's ``String(value)`` for the JSON values a feature id may hold."""
    if value is _UNDEFINED:
        return 'undefined'
    if isinstance(value, list):
        return ','.join('' if v is None else _js_to_string(v) for v in value)
    if isinstance(value, Mapping):
        return '[object Object]'
    return js_string(value)


def _nullish_to(value: Any, fallback: Any) -> Any:
    return fallback if value is None or value is _UNDEFINED else value


def project_coordinate(longitude: float, latitude: float, method: str) -> Coordinate | None:
    """A longitude and latitude in degrees on the plane of the projection (y grows downward); ``None`` where it is not drawn."""
    if method == 'cartesian':
        return (longitude, -latitude)
    radians = math.pi / 180
    lam, phi = longitude * radians, latitude * radians
    if method == 'equirectangular':
        return (lam, -phi)
    if method == 'mercator':
        return (lam, -jsmath.log(jsmath.tan(math.pi / 4 + max(-85.05112878, min(85.05112878, latitude)) * radians / 2)))
    if method == 'equalEarth':
        theta = jsmath.asin(math.sqrt(3) / 2 * jsmath.sin(phi))
        t2 = theta * theta
        t6 = t2 * t2 * t2
        t8 = t6 * t2
        return (2 * math.sqrt(3) * lam * jsmath.cos(theta) / (3 * (1.340264 - .243318 * t2 + .006251 * t6 + .034164 * t8)),
                -theta * (1.340264 - .081106 * t2 + .000893 * t6 + .003796 * t8))
    if method == 'orthographic':
        if jsmath.cos(phi) * jsmath.cos(lam) < -1e-10:
            return None
        return (jsmath.cos(phi) * jsmath.sin(lam), -jsmath.sin(phi))
    if method == 'albers':
        p1, p2 = 29.5 * radians, 45.5 * radians
        n = (jsmath.sin(p1) + jsmath.sin(p2)) / 2
        c = jsmath.cos(p1) ** 2 + 2 * n * jsmath.sin(p1)
        rho = math.sqrt(max(0.0, c - 2 * n * jsmath.sin(phi))) / n
        rho0 = math.sqrt(c) / n
        return (rho * jsmath.sin(n * lam), rho * jsmath.cos(n * lam) - rho0)
    return None


def split_antimeridian(ring: Sequence[Coordinate]) -> list[list[Coordinate]]:
    """Split a geographic ring at the antimeridian before screen projection."""
    if len(ring) < 3:
        return []
    unwrapped: list[Coordinate] = [ring[0]]
    for p in ring[1:]:
        lon, previous = p[0], unwrapped[-1][0]
        while lon - previous > 180:
            lon -= 360
        while lon - previous < -180:
            lon += 360
        unwrapped.append((lon, p[1]))

    def clip(points: list[Coordinate], boundary: float, lower: bool) -> list[Coordinate]:
        result: list[Coordinate] = []
        for i in range(len(points)):
            a, b = points[i], points[(i + 1) % len(points)]
            ain = a[0] >= boundary if lower else a[0] <= boundary
            bin_ = b[0] >= boundary if lower else b[0] <= boundary
            if ain:
                result.append(a)
            if ain != bin_:
                t = (boundary - a[0]) / (b[0] - a[0])
                result.append((boundary, a[1] + (b[1] - a[1]) * t))
        return result
    result: list[list[Coordinate]] = []
    for offset in (-720, -360, 0, 360, 720):
        moved = [(p[0] + offset, p[1]) for p in unwrapped]
        clipped = clip(clip(moved, -180, True), 180, False)
        if len(clipped) >= 3:
            result.append(clipped)
    return result


def split_line_antimeridian(line: Sequence[Coordinate]) -> list[list[Coordinate]]:
    """Split a geographic line where it crosses the antimeridian (a longitude jump above 180 degrees)."""
    result: list[list[Coordinate]] = []
    segment: list[Coordinate] = []
    for point in line:
        previous = segment[-1] if segment else None
        if previous and abs(point[0] - previous[0]) > 180:
            edge = 180 if previous[0] > 0 else -180
            nxt = point[0] + (360 if edge > 0 else -360)
            t = (edge - previous[0]) / (nxt - previous[0])
            latitude = previous[1] + (point[1] - previous[1]) * t
            segment.append((edge, latitude))
            result.append(segment)
            segment = [(-edge, latitude)]
        segment.append(point)
    if segment:
        result.append(segment)
    return [part for part in result if len(part) >= 2]


class _Feature:
    __slots__ = ('id', 'polygons', 'lines', 'points')

    def __init__(self, polygons: list, lines: list, points: list, ident: str = '') -> None:
        self.id, self.polygons, self.lines, self.points = ident, polygons, lines, points


class GeoError(Exception):
    """A GeoJSON problem; the diagnostic is its message."""


def _features(value: Any, cartesian: bool, depth: int = 0) -> list[_Feature]:
    if depth > MAX_COLLECTION_DEPTH:
        raise GeoError('GeoJSON nesting exceeds %d levels.' % MAX_COLLECTION_DEPTH)
    node = _object(value)
    kind = _str(node.get('type'))
    if kind == 'FeatureCollection':
        return [f for child in _array(node.get('features')) for f in _features(child, cartesian, depth + 1)]
    if kind == 'Feature':
        ident = _js_to_string(_nullish_to(node.get('id'), _nullish_to(_object(node.get('properties')).get('name'), '')))
        out = _features(node.get('geometry'), cartesian, depth + 1)
        for item in out:
            item.id = ident
        return out
    if kind == 'GeometryCollection':
        return [f for child in _array(node.get('geometries')) for f in _features(child, cartesian, depth + 1)]
    return [_geometry(node, cartesian)]


def _geometry(value: Mapping[str, Any], cartesian: bool) -> _Feature:
    def coordinate(raw: Any) -> Coordinate:
        xy = _array(raw)
        x = xy[0] if len(xy) > 0 else None
        y = xy[1] if len(xy) > 1 else None
        if not finite(x) or not finite(y):
            raise GeoError('GeoJSON coordinates must be finite numbers.')
        if not cartesian and (x < -180 or x > 180 or y < -90 or y > 90):
            raise GeoError('GeoJSON longitude/latitude must be finite and within range.')
        return (x, y)
    kind = _str(value.get('type'))
    values = _array(value.get('coordinates'))
    if kind == 'Point':
        return _Feature([], [], [coordinate(values)])
    if kind == 'MultiPoint':
        return _Feature([], [], [coordinate(v) for v in values])

    def line(raw: Any) -> list[Coordinate]:
        points = [coordinate(v) for v in _array(raw)]
        if len(points) < 2:
            raise GeoError('A GeoJSON line requires at least two coordinates.')
        return points
    if kind == 'LineString':
        return _Feature([], [line(values)], [])
    if kind == 'MultiLineString':
        return _Feature([], [line(v) for v in values], [])

    def ring(raw: Any) -> list[Coordinate]:
        points = [coordinate(v) for v in _array(raw)]
        if len(points) < 4 or points[0][0] != points[-1][0] or points[0][1] != points[-1][1]:
            raise GeoError('GeoJSON polygon rings must be closed with at least four coordinates.')
        return points
    if kind == 'Polygon':
        return _Feature([[ring(v) for v in values]], [], [])
    if kind == 'MultiPolygon':
        return _Feature([[ring(r) for r in _array(p)] for p in values], [], [])
    raise GeoError('Unsupported GeoJSON geometry %s.' % kind)


def _clip_hemisphere(ring: Sequence[Coordinate]) -> list[Coordinate]:
    def visible(p: Coordinate) -> bool:
        return jsmath.cos(p[1] * math.pi / 180) * jsmath.cos(p[0] * math.pi / 180) >= 0
    result: list[Coordinate] = []
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        ain, bin_ = visible(a), visible(b)
        if ain:
            result.append(a)
        if ain != bin_:
            low, high = 0.0, 1.0
            for _ in range(40):
                t = (low + high) / 2
                p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                if visible(p) == ain:
                    low = t
                else:
                    high = t
            t = (low + high) / 2
            result.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return result


def _value_at(values: Mapping[str, Any], key: str) -> Any:
    """``valueAtGeo``: a direct field first, then a dotted path (a missing value is undefined, not null)."""
    if key in values:
        return values[key]
    node: Any = values
    for part in str(key).split('.'):
        node = _object(node).get(part, _UNDEFINED)
        if node is _UNDEFINED:
            return _UNDEFINED
    return node


def _ref_key(file: str, ident: str) -> str:
    return json.dumps([file, ident], separators=(',', ':'))


def _plain(value: Any, key: str = '') -> Any:
    """GeoJSON written as DDN properties: an ``item`` list is an array, and a ``properties`` written without a value is an empty object."""
    if isinstance(value, Mapping):
        if list(value) == ['items'] and isinstance(value['items'], list):
            return [_plain(v) for v in value['items']]
        return {k: _plain(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if value is True and key == 'properties':
        return {}
    return value


def _resolve_geography(scene: DataScene, geography: str, file: str, supplied: Mapping[str, Any]) -> Any:
    """The declared geography as supplied data (not yet parsed), or ``None`` when it is unavailable. ``(value, asset_id)``."""
    geography_file, name = file, geography
    if geography.startswith('['):
        try:
            reference = json.loads(geography)
            if isinstance(reference, list) and len(reference) == 2 and all(isinstance(p, str) for p in reference):
                geography_file, name = reference
        except ValueError:
            pass
    elif '::' in geography:
        cut = geography.rindex('::')
        geography_file, name = geography[:cut], geography[cut + 2:]
    source = None
    if geography_file == file:
        for record in scene.records.values():
            props = record.props
            if record.id == name or props.get('name') == name or (record.kind == 'asset' and props.get('path') == name) or props.get('path') == name and 'bytes' in props:
                source = record
                break
    asset = source if source is not None and (source.kind == 'asset' or ('bytes' in source.props and source.props.get('path') == name)) else None
    raw: Any = _UNDEFINED
    if source is not None:
        key = _ref_key(file, source.id)
        if key in supplied:
            raw = supplied[key]
    if raw is _UNDEFINED and asset is not None and 'bytes' in asset.props:
        raw = asset.props['bytes']
    if raw is _UNDEFINED and source is not None:
        node: Any = source.props
        for part in ('metadata', 'x_record', 'geography'):
            node = _object(node).get(part, _UNDEFINED)
            if node is _UNDEFINED:
                break
        raw = _plain(node) if node is not _UNDEFINED else node
    if raw is _UNDEFINED and geography in supplied:
        raw = supplied[geography]
    if raw is _UNDEFINED and geography.strip().startswith('{'):
        raw = geography
    return raw, asset


def draw_geo(scene: DataScene, profile: str, supplied: Mapping[str, Any] | None = None, file: str = '') -> None:
    supplied = supplied or {}
    settings = scene.settings
    method = _str(settings.get('method'), 'mercator')
    mark = _str(settings.get('mark'), 'symbol' if profile == 'geo.symbols@1' else 'choropleth' if profile == 'geo.choropleth@1' else 'outline')
    geography = _str(settings.get('geography'))
    if method not in PROJECTIONS:
        scene.issue('Unsupported geographic projection %s.' % method)
        return
    if mark not in ('outline', 'symbol', 'choropleth'):
        scene.issue('Geographic marks are outline, symbol or choropleth.')
        return
    raw, asset = _resolve_geography(scene, geography, file, supplied)
    asset_id = asset.id if asset is not None else None
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw)
        except ValueError:
            scene.issue('Geography must be valid supplied GeoJSON.')
            return
    if raw is _UNDEFINED or not _truthy(raw):
        scene.issue('Declared geography is unavailable; supply local GeoJSON.')
        return
    cartesian = method == 'cartesian'
    try:
        geo = _features(raw, cartesian)
    except GeoError as error:
        scene.issue(str(error))
        return
    count = 0
    for feature in geo:
        count += len(feature.points) + sum(len(line) for line in feature.lines) + sum(len(r) for polygon in feature.polygons for r in polygon)
    if count > MAX_COORDINATES:
        scene.issue('Geography exceeds 100,000 coordinates.')
        return
    largest = 1.0
    if cartesian:
        # display coordinates are scaled (not the source) so extents stay finite for values near the largest double
        for feature in geo:
            for point in [*[p for polygon in feature.polygons for r in polygon for p in r], *[p for line in feature.lines for p in line], *feature.points]:
                largest = max(largest, abs(point[0]), abs(point[1]))

        def scaled(point: Coordinate) -> Coordinate:
            return (point[0] / largest, point[1] / largest)
        geo = [_Feature([[[scaled(p) for p in r] for r in polygon] for polygon in f.polygons], [[scaled(p) for p in line] for line in f.lines],
                        [scaled(p) for p in f.points], f.id) for f in geo]

    def visible_runs(line: Sequence[Coordinate]) -> list[list[Coordinate]]:
        runs: list[list[Coordinate]] = []
        run: list[Coordinate] = []
        for point in line:
            p = project_coordinate(point[0], point[1], method)
            if p:
                run.append(p)
            else:
                if len(run) >= 2:
                    runs.append(run)
                run = []
        if len(run) >= 2:
            runs.append(run)
        return runs

    def project_ring(r: Sequence[Coordinate]) -> list[Coordinate]:
        return [q for q in (project_coordinate(p[0], p[1], method) for p in r) if q]
    projected = []
    for feature in geo:
        polygons = []
        for polygon in feature.polygons:
            rings = [part for r in polygon for part in ([r] if cartesian else split_antimeridian(r))]
            polygons.append([project_ring(_clip_hemisphere(r) if method == 'orthographic' else r) for r in rings])
        lines = [run for line in feature.lines for part in ([line] if cartesian else split_line_antimeridian(line)) for run in visible_runs(part)]
        points = [q for q in (project_coordinate(p[0], p[1], method) for p in feature.points) if q]
        projected.append((feature, polygons, lines, points))
    all_points = [p for _, polygons, lines, points in projected for p in [*[q for polygon in polygons for r in polygon for q in r], *[q for line in lines for q in line], *points]]
    if not all_points:
        scene.issue('No supplied geometry is visible in this projection.')
        return
    low_lat, high_lat = (-85.05112878, 85.05112878) if method == 'mercator' else (-60, 85) if method == 'albers' else (-90, 90)
    fit_points = []
    for feature in geo:
        for point in [*[p for polygon in feature.polygons for r in polygon for p in r], *[p for line in feature.lines for p in line], *feature.points]:
            if cartesian or low_lat <= point[1] <= high_lat:
                q = project_coordinate(point[0], point[1], method)
                if q:
                    fit_points.append(q)
    fitted = fit_points or all_points
    xd = extent([p[0] for p in fitted])
    yd = extent([p[1] for p in fitted])
    b = scene.bounds
    fit = min((b['width'] - 80) / (xd[1] - xd[0]), (b['height'] - 110) / (yd[1] - yd[0]))
    dx = b['x'] + (b['width'] - (xd[1] - xd[0]) * fit) / 2
    dy = b['y'] + 30 + (b['height'] - 100 - (yd[1] - yd[0]) * fit) / 2

    def screen(point: Coordinate) -> Coordinate:
        return (dx + (point[0] - xd[0]) * fit, dy + (point[1] - yd[0]) * fit)
    data: list[Datum] = [] if mark == 'outline' else scene.data()
    if mark == 'symbol':
        default_x, default_y = ('x', 'y') if cartesian else ('longitude', 'latitude')
    else:
        default_x, default_y = 'region', _str(settings.get('value'), 'value')
    x_key = _str(settings.get('x'), default_x)
    y_key = _str(settings.get('y'), default_y)
    matches: dict[str, Datum] = {}
    if mark == 'choropleth':
        for datum in data:
            key = _js_to_string(_value_at(datum.values, x_key))
            value = _value_at(datum.values, y_key)
            if key in matches or not finite(value):
                scene.issue('Choropleth keys must be unique with finite values.')
                return
            matches[key] = datum
    domain = extent([v for v in (_value_at(d.values, y_key) for d in data) if finite(v)])
    try:
        colour = data_surfaces.matrix_encoding({'domain': {'min': domain[0], 'max': domain[1]}}, list(domain))
    except data_surfaces.SurfaceError as error:
        raise GeoError(str(error)) from error
    start = len(scene.entries)
    asset_source = asset_id or 'view'
    for feature, polygons, lines, points in projected:
        datum = matches.get(feature.id)
        value = _value_at(datum.values, y_key) if datum else _UNDEFINED
        prims = []
        if mark == 'choropleth' and not datum:
            scene.issue('No record matches feature %s.' % (feature.id or '(unnamed)'), 'DDN-GEO-UNMATCHED', 'warning')
        for polygon in polygons:
            prims.append(path(''.join(points_path([screen(p) for p in r], True) for r in polygon), '#D5DFEB' if mark == 'choropleth' else '#8DA0B8',
                              colour(value) if finite(value) else '#FFFFFF', **{'fill-rule': 'evenodd', 'stroke-width': .8 if mark == 'choropleth' else 1}))
        for line in lines:
            prims.append(path(points_path([screen(p) for p in line]), '#8DA0B8', 'none', **{'stroke-width': 1.5}))
        for point in points:
            p = screen(point)
            prims.append(ellipse(p[0], p[1], 3, '#94a3b8'))
        scene.add('%s%s' % (feature.id or 'Geographic feature', ': %s' % js_string(value) if finite(value) else ''), scene.bounds, prims,
                  datum.source if datum else asset_source, datum.contributors if datum else [asset_source])
    if mark == 'choropleth':
        for key, datum in matches.items():
            if not any(feature.id == key for feature in geo):
                scene.issue('Record %s has no geographic feature.' % key, 'DDN-GEO-UNMATCHED', 'warning', datum.source)
    if _truthy(settings.get('graticule')) and not cartesian:
        prims = []
        grey = {'stroke-opacity': .4, 'stroke-width': .5}
        for longitude in range(-180, 181, 10):
            pts = [screen(p) for p in (project_coordinate(longitude, latitude, method) for latitude in range(-80, 81, 2)) if p]
            if pts:
                prims.append(path(points_path(pts), '#94a3b8', 'none', **grey))
        for latitude in range(-80, 81, 10):
            segment: list[Coordinate] = []
            for longitude in range(-180, 181, 2):
                p = project_coordinate(longitude, latitude, method)
                if p:
                    segment.append(screen(p))
                elif segment:
                    prims.append(path(points_path(segment), '#94a3b8', 'none', **grey))
                    segment = []
            if segment:
                prims.append(path(points_path(segment), '#94a3b8', 'none', **grey))
        scene.add('Graticule', scene.bounds, prims)
        if scene.entries:
            scene.entries.insert(start, scene.entries.pop())
    if mark == 'choropleth':
        scene.intensity(domain, _str(settings.get('unit')), b['x'] + 64, b['y'] + 18, colour)
    size_key = _str(settings.get('size'))
    sized = _truthy(settings.get('size'))
    sizes = [v for v in ((_value_at(d.values, size_key) if sized else 16) for d in data) if finite(v)]
    maximum = max([*sizes, 0]) or 1
    if mark == 'symbol':
        for datum in data:
            lon, lat = _value_at(datum.values, x_key), _value_at(datum.values, y_key)
            size = _value_at(datum.values, size_key) if sized else 16
            if (not finite(lon) or not finite(lat) or (not cartesian and (abs(lon) > 180 or abs(lat) > 90)) or not finite(size) or size < 0):
                scene.issue('Cartesian symbols require finite x/y and nonnegative finite size.' if cartesian
                            else 'Geographic symbols require valid lon/lat and nonnegative finite size.')
                continue
            coordinate = project_coordinate(lon / largest, lat / largest, method) if cartesian else project_coordinate(lon, lat, method)
            if not coordinate:
                continue
            p = screen(coordinate)
            radius = 16 * math.sqrt(size / maximum) if sized else 4
            scene.add('%s, %s' % (js_string(lon), js_string(lat)), {'x': p[0] - radius, 'y': p[1] - radius, 'width': radius * 2, 'height': radius * 2},
                      [ellipse(p[0], p[1], radius, COLORS[0], **{'fill-opacity': .65})], datum.source, datum.contributors)
    if mark == 'symbol' and sized:
        prims = []
        for i, value in enumerate((maximum / 4, maximum / 2, maximum)):
            x, y = b['x'] + 50 + i * 100, b['y'] + 20
            prims.append(ellipse(x, y, 16 * math.sqrt(value / maximum), COLORS[0], **{'fill-opacity': .65}))
            prims.append(label(number_label(value), x + 22, y + 4, 11))
        scene.add('Symbol area scale', {'x': b['x'] + 30, 'y': b['y'] + 2, 'width': 320, 'height': 36}, prims)
    if mark == 'symbol':
        tail = '; symbol area encodes ' + (size_key.split('.')[-1] if size_key else 'size') if sized else '; symbols mark supplied coordinates'
    elif mark == 'choropleth':
        tail = '; color encodes value; unmatched features are neutral'
    else:
        tail = '; outlines are drawn shapes' if cartesian else '; outlines are geographic boundaries'
    scene.caption('%s; %d %s%s.' % (method, len(geo), 'x/y features (y up)' if cartesian else 'geographic features', tail))


def build(props: Mapping[str, Any], records: Mapping[str, Any], diagnostics: list[dict[str, Any]], supplied: Mapping[str, Any] | None = None,
          file: str = '') -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The items of a geographic view and the size of its frame (the same contract as :func:`chart.build`)."""
    projection = props.get('projection') if isinstance(props.get('projection'), Mapping) else {}
    options = projection.get('options') if isinstance(projection.get('options'), Mapping) else {}
    selection = [str(i.get('id')) for i in items_of((props.get('selection') or {}).get('include')) if isinstance(i, Mapping)]
    ratio = 1.0
    style = props.get('style')
    if isinstance(style, Mapping) and finite(style.get('font_size')):
        ratio = float(style['font_size']) / 16
    bounds = {**ALLOCATED, 'width': float(options['width']) if finite(options.get('width')) else ALLOCATED['width'],
              'height': float(options['height']) if finite(options.get('height')) else ALLOCATED['height']}
    scene = DataScene(options, records, selection, bounds, ratio)
    try:
        draw_geo(scene, str(props.get('profile') or ''), supplied, file)
    except (GeoError, data_surfaces.SurfaceError) as error:
        scene.issue(str(error))
    items = scene.finish()
    diagnostics.extend({'code': d['code'], 'severity': d.get('severity', 'error'), 'message': d['message'], 'target': d['target']} for d in scene.diagnostics)
    width = ALLOCATED['x'] + scene.extent_w + 32
    height = ALLOCATED['y'] + scene.extent_h + 32 + 30
    return [{k: v for k, v in item.items() if k not in ('name', 'contributors', 'description')} for item in items], (width, height)
