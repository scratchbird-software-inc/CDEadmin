##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Charts for a report (docs/REPORTING.md RP-TPL-07, RP-D30): a chart block that embeds an Analytics display is drawn as a picture by the server-side SBN renderer.

A report is made on the host and has to carry a picture, so the display is written as an SBN document (``display_ddn.report_ddn``: a ``data`` block of the rows the
display's own result policy lets the person see, ``bi_jobs.runner.display_table``, and a view in the profile of its chart type), the scene engine lays it out
(``ddn_render.scene.build_scene``, the engine that draws Analytics' charts) and ``ddn_render.raster`` paints that scene as a PNG with PIL. The picture is the SBN view
of the display, frame and title included; it is as wide as the block (960 pixels at 100 percent, never under 360) and as tall as the view's own aspect ratio.

Every chart type of ``design_store.bi_ddn.CHART_PROFILE_MAP`` is drawn (bar and row, line and trend, area, pie and donut, scatter and bubble, combo, waterfall, pareto,
funnel, treemap, heatmap, boxplot, histogram, graph, vector-neighbors, timeline, table and pivot; a single number is shown as a one-row table, a gauge as SBN's dial).
A display the renderer cannot draw - it reports an error, or it draws only its own message in place of the chart - is not drawn: ``SourceUnavailable`` carries the
renderer's reason and the report shows the framed "Chart unavailable" note with it and the alternative text. SBN's chart views carry no colour, axis range, value
labels or number format of a display; the picture uses SBN's own palette and axes (see ``display_ddn``).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from ..design_store.bi_ddn import CHART_PROFILE_MAP
from .display_ddn import report_ddn
from .preview import SourceUnavailable

DRAWN = tuple(CHART_PROFILE_MAP)
BASE_WIDTH = 960
MIN_WIDTH = 360


def _unavailable_reasons(scene: Mapping[str, Any]) -> list[str]:
    """What the renderer says it could not draw: its error diagnostics, or its messages when they are all the chart shows (the frame and one note)."""
    problems = [d for d in scene.get('diagnostics') or () if d.get('message')]
    errors = [str(d['message']) for d in problems if d.get('severity') == 'error']
    if errors:
        return errors
    items = scene.get('items') or ()
    if problems and len(items) <= 2:
        return [str(d['message']) for d in problems]
    return []


def draw_chart(chart_type: str, columns: Sequence[str], rows: Sequence[Sequence[Any]], *, mapping: Mapping | None = None, options: Mapping | None = None,
               title: str = '', width_pct: int = 100) -> bytes:
    """The chart as PNG bytes, or ``SourceUnavailable`` saying why it cannot be drawn."""
    from ..ddn_render import raster, scene as scene_module
    if chart_type not in DRAWN:
        raise SourceUnavailable('a %s chart is not drawn in reports' % chart_type)
    if not rows or not columns:
        raise SourceUnavailable('the display has no rows')
    text = report_ddn(chart_type, columns, rows, mapping=mapping, options=options, title=title)
    try:
        scene = scene_module.build_scene(text)
    except Exception as error:  # noqa: BLE001 - the reason is the class and message of the renderer's refusal, never a row value
        raise SourceUnavailable('the SBN renderer could not draw the display (%s)' % type(error).__name__) from None
    reasons = _unavailable_reasons(scene)
    if reasons:
        raise SourceUnavailable('the SBN renderer could not draw the display: %s' % reasons[0])
    width = max(MIN_WIDTH, int(BASE_WIDTH * min(max(width_pct, 20), 100) / 100))
    return raster.render_png(scene, width_px=width, paper=True)


def chart_for_block(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]], block: Mapping) -> bytes:
    """The picture for a chart block: the display's type, mapping and options over the rows the person may see, at the block's width."""
    return draw_chart(display.get('chart_type', 'table'), columns, rows, mapping=display.get('mapping'), options=display.get('options'),
                      title=display.get('title') or display.get('name') or '', width_pct=int(block.get('width', 100)))
