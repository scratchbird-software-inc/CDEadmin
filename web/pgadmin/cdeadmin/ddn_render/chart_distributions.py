"""The distribution marks (dotplot, beeswarm, boxplot, violin) of the chart profiles: ScratchBird Studio's own implementation of the reference
tools' ``drawDistributions`` (DDN has not written a chapter for these marks yet)."""
from __future__ import annotations

import math

from . import datascene as ds
from . import statistics as stats
from .datascene import COLORS, box, ellipse, extent, label, path, points_path, scale, unique


def _js(value):
    """JavaScript's ``String(value)`` for a number or a string."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    return str(value)


def draw_distributions(scene, points, mark, plot, axes, add_point):
    categories = unique([_js(p.x) for p in points])
    if len(categories) > 40:
        scene.issue('Distribution charts are bounded to 40 categories.')
        return
    groups = [[p for p in points if _js(p.x) == name] for name in categories]
    densities = []
    if mark == 'violin':
        for group in groups:
            try:
                densities.append(stats.kernel_density([p.y for p in group], 61)[1])
            except ValueError as error:
                scene.issue('%s The group is drawn as its median only.' % error, 'DDN-PJ132', 'warning')
                densities.append(None)
    if scene.unavailable:
        return
    # A violin group without a density is drawn as its median, so its values count towards the axis too.
    domain = extent([d[0] for density in densities if density for d in density]
                    + [p.y for group, density in zip(groups, densities) if not density for p in group]
                    if mark == 'violin' else [p.y for p in points])
    ys = scale(domain, [plot['y'] + plot['height'], plot['y']])
    band = plot['width'] / max(1, len(categories))
    axes((0.0, float(len(categories))), domain, categories)
    minmax_whiskers = scene.settings.get('transform') == 'boxplot' and scene.settings.get('whiskers') == 'minmax'
    scene.caption(('R-7 quartiles; median; min/max whiskers.' if minmax_whiskers else 'R-7 quartiles; median; Tukey 1.5-IQR whiskers and outliers.') if mark == 'boxplot'
                  else 'Gaussian KDE; common density scale; median and interquartile range.' if mark == 'violin'
                  else 'Each dot is one observation; horizontal displacement has no quantitative meaning.')
    minmax = scene.settings.get('whiskers') == 'minmax'
    for index, group in enumerate(groups):
        x = plot['x'] + (index + 0.5) * band
        color = COLORS[index % len(COLORS)]
        if mark in ('boxplot', 'violin'):
            f = stats.five_number([p.y for p in group])
            prims = []
            if mark == 'boxplot' and scene.settings.get('transform') == 'boxplot' and minmax:
                f.low = min(p.y for p in group)
                f.high = max(p.y for p in group)
                f.outliers = []
            if mark == 'violin' and not densities[index]:
                prims.append(ellipse(x, ys(f.median), 4, '#fff', stroke='#334155'))
            elif mark == 'violin':
                density = densities[index]
                maximum = max(d[1] for each in densities if each for d in each)
                half = band * 0.42
                coordinates = ([[x - d[1] / maximum * half, ys(d[0])] for d in density]
                               + [[x + d[1] / maximum * half, ys(d[0])] for d in reversed(density)])
                prims += [path(points_path(coordinates, True), color, color, **{'fill-opacity': 0.2, 'stroke-width': 2}),
                          path('M%s,%sV%s' % (ds._n(x), ds._n(ys(f.q1)), ds._n(ys(f.q3))), '#334155', 'none', **{'stroke-width': 5}),
                          ellipse(x, ys(f.median), 4, '#fff', stroke='#334155')]
            else:
                w = min(70.0, band * 0.45)
                n = ds._n
                prims += [path('M%s,%sV%sM%s,%sV%sM%s,%sh%sM%s,%sh%s' % (
                    n(x), n(ys(f.low)), n(ys(f.q1)), n(x), n(ys(f.q3)), n(ys(f.high)),
                    n(x - w / 3), n(ys(f.low)), n(w * 2 / 3), n(x - w / 3), n(ys(f.high)), n(w * 2 / 3)), color),
                          box({'x': x - w / 2, 'y': ys(f.q3), 'width': w, 'height': max(1.0, ys(f.q1) - ys(f.q3))}, color, color, **{'fill-opacity': 0.22, 'stroke-width': 2}),
                          path('M%s,%sh%s' % (n(x - w / 2), n(ys(f.median)), n(w)), color, 'none', **{'stroke-width': 3})]
            prims.append(label('n=%d' % len(group), x, plot['y'] + plot['height'] + 34, 10, **{'text-anchor': 'middle'}))
            scene.add('%s: median %s' % (categories[index], _js(f.median)), {'x': x - band * 0.45, 'y': plot['y'], 'width': band * 0.9, 'height': plot['height']}, prims,
                      group[0].datum.source, [c for p in group for c in p.datum.contributors],
                      'R-7 quartiles %s, %s, %s' % (_js(f.q1), _js(f.median), _js(f.q3))
                      + ('' if mark == 'violin' else '; %s whiskers %s, %s' % ('Min/max' if minmax else 'Tukey', _js(f.low), _js(f.high))))
            if mark == 'boxplot':
                for value, position in f.outliers:
                    p = group[position]
                    y = ys(value)
                    scene.add('Outlier %s' % _js(value), {'x': x - 4, 'y': y - 4, 'width': 8, 'height': 8}, [ellipse(x, y, 4, '#fff', stroke=color)], p.datum.source, p.datum.contributors)
        else:
            placed = []
            radius = min(9.0, band / 8)
            separation = 2.3 * radius
            ordered = sorted(group, key=lambda p: (p.y, p.datum.ordinal))
            for p in ordered:
                y = ys(p.y)
                ties = [o for o in ordered if o.y == p.y] if mark == 'dotplot' else []
                offset = (next(i for i, t in enumerate(ties) if t is p) - (len(ties) - 1) / 2) * separation if mark == 'dotplot' else 0.0
                candidate = 0
                while mark == 'beeswarm' and any((pt[0] - (x + offset)) ** 2 + (pt[1] - y) ** 2 < separation ** 2 for pt in placed):
                    candidate += 1
                    offset = math.ceil(candidate / 2) * separation * (1 if candidate % 2 else -1)
                    if abs(offset) > band * 0.45:
                        scene.issue('Swarm extends beyond its category lane; enlarge the view.', 'DDN-PJW04', 'warning')
                        break
                placed.append((x + offset, y))
                scene.add('%s: %s' % (_js(p.x), _js(p.y)), {'x': x + offset - radius, 'y': y - radius, 'width': radius * 2, 'height': radius * 2},
                          [ellipse(x + offset, y, radius, color, **{'fill-opacity': 0.85})], p.datum.source, p.datum.contributors,
                          'Horizontal displacement is collision avoidance only.')
