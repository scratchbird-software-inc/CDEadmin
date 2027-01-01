##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the gantt chart (``timeline.gantt@1``) works out besides its bars: the critical path and the places of the colour legend (``rendering-grid.md``, sections 14.11
and 14.15). The chart itself is drawn by ``data_surfaces.draw_timeline``.
"""

from __future__ import annotations

from typing import Sequence

TOLERANCE = 1e-9                     # a task is critical when it cannot move later by more than this (section 14.11)
CRITICAL = '#dc2626'
CRITICAL_WIDTH = 2
WINDOW_FILL = '#fef3c7'
AXIS_MARGIN = 8                      # kept clear at each end of the axis, more than the half-width of a milestone (section 14.13)
LEGEND_SQUARE, LEGEND_SPACE, LEGEND_GAP, LEGEND_LINE, LEGEND_FOOT = 10, 6, 16, 18, 8


def critical_path(spans: Sequence[tuple[float, float]], links: Sequence[tuple[int, int]]) -> tuple[set[int], set[int]] | None:
    """The critical tasks and the critical links, as their indexes. ``spans`` holds the start and the end position of every task, ``links`` the finish-to-start
    dependencies as pairs of task indexes. None when the dependencies form a cycle."""
    following: list[list[int]] = [[] for _ in spans]
    waiting = [0] * len(spans)                                                 # the successors of a task that have no latest finish yet
    before: list[list[int]] = [[] for _ in spans]
    for first, second in links:
        following[first].append(second)
        before[second].append(first)
        waiting[first] += 1
    plan_end = max((end for _, end in spans), default=0.0)
    latest = [plan_end] * len(spans)
    ready = [i for i, count in enumerate(waiting) if not count]
    done = 0
    while ready:
        task = ready.pop()
        done += 1
        if following[task]:
            latest[task] = min(latest[n] - (spans[n][1] - spans[n][0]) for n in following[task])
        for previous in before[task]:
            waiting[previous] -= 1
            if not waiting[previous]:
                ready.append(previous)
    if done < len(spans):
        return None
    tasks = {i for i, (_, end) in enumerate(spans) if (following[i] or before[i]) and latest[i] - end <= TOLERANCE}
    return tasks, {k for k, (a, b) in enumerate(links) if a in tasks and b in tasks and abs(spans[b][0] - spans[a][1]) <= TOLERANCE}


def legend_places(widths: Sequence[float], room: float, scale: float) -> tuple[list[tuple[float, int]], int]:
    """The offset and the line of every legend entry, from the widths of their texts, and the number of lines."""
    places: list[tuple[float, int]] = []
    x, line = 0.0, 0
    for width in widths:
        entry = (LEGEND_SQUARE + LEGEND_SPACE + LEGEND_GAP) * scale + width
        if x > 0 and x + entry > room:
            x, line = 0.0, line + 1
        places.append((x, line))
        x += entry
    return places, line + 1 if places else 0
