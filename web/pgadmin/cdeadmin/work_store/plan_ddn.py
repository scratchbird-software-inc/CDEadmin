##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The plan as SBN text, for the shared viewer (owner direction 2026-12-28; docs/PROJECT_MANAGER.md, Planning).

Four views, each a profile the vendored SBN already has (checked with its verifier by ``tools/tests/test_work_planning.py``):

``gantt``       ``timeline.gantt@1``: tasks with parents (groups), progress and dependencies; releases, windows and milestones as rows with their days
``roadmap``     ``timeline.basic@1``: milestones, releases and windows only, one row each; a milestone or release (a single day) is a diamond
``calendar``    ``chart.basic@1`` with the ``calendar`` mark: the number of dated things on each day
``resources``   ``resource.load@1``: the people with an assignee and hours a week, against their capacity in the directory

This only writes text. It does no layout, drawing or tiling: the viewer draws what it is given (and when the viewer shows something different for the same text, the fault is
this module's or Studio's, never SBN's). Element identifiers are stable (``pm::<id>``) so a saved view keeps its meaning when an item moves. Text is quoted by doubling the
quote mark, as SBN does, and a line break becomes a space.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable, Mapping

VIEWS = ('gantt', 'roadmap', 'calendar', 'resources')
MAX_ELEMENTS = 2000


def _q(value: Any) -> str:
    text = str(value if value is not None else '').replace('\r\n', ' ').replace('\n', ' ').replace('\x00', '')
    return '"' + text.replace('"', '""') + '"'


def _eid(item_id) -> str:
    return 'pm::%s' % item_id


def _items(lines: list[str], items: Iterable[Mapping], *, with_parent: bool, milestone_as_open: bool = False) -> list[str]:
    ids = []
    for item in items:
        eid = _eid(item['id'])
        ids.append(eid)
        lines += ['element %s as "record"' % _q(eid), '    with', '        id %s' % _q(eid), '        title %s' % _q(item['title']), '        metadata', '            x_record',
                  '                id %s' % _q(item['id']), '                label %s' % _q(item['title']), '                start %s' % _q(item['starts_on'])]
        if not (milestone_as_open and item['starts_on'] == item['ends_on'] and item['kind'] in ('milestone', 'release')):
            lines.append('                end %s' % _q(item['ends_on']))
        if with_parent and item.get('parent_id'):
            lines.append('                parent %s' % _q(item['parent_id']))
        if item['kind'] == 'task':
            lines.append('                progress %d' % int(item.get('progress') or 0))
        lines.append('')
    return ids


def _item_list(ids: list[str], pad: str) -> list[str]:
    out = []
    for eid in ids:
        out += [pad + 'item', pad + '    id %s' % _q(eid)]
    return out


def _check(items: list) -> None:
    if len(items) > MAX_ELEMENTS:
        raise ValueError('A view shows at most %d items; narrow the dates or the project.' % MAX_ELEMENTS)


def gantt(items: list[Mapping], dependencies: list[Mapping], *, title='Plan') -> str:
    """Tasks (with groups and progress), releases, windows and milestones; dependencies between items that are both shown."""
    _check(items)
    lines = ['version ddn-next-1', '']
    ids = _items(lines, items, with_parent=True)
    shown = {i['id'] for i in items}
    deps = [d for d in dependencies if d['before_id'] in shown and d['after_id'] in shown]
    for d in deps:
        lines += ['relation %s as "depends"' % _q('pm::dep::%s' % d['id']), '    with', '        id %s' % _q('pm::dep::%s' % d['id']), '        title %s' % _q('Depends'), '        endpoints',
                  '            item', '                definition', '                    id %s' % _q(_eid(d['before_id'])),
                  '            item', '                definition', '                    id %s' % _q(_eid(d['after_id'])), '']
    lines += ['view "plan" as "timeline.gantt@1"', '    with', '        id "plan"', '        title %s' % _q(title), '        selection', '            include']
    lines += _item_list(ids, '                ')
    lines += ['        projection', '            options', '                records'] + _item_list(ids, '                    ')
    # SBN's critical_path option (2026-12-28, pull request 244): outlines the chain of tasks that decides the end date, from the dependencies in the file. It only shows.
    lines += ['                progress "progress"'] + (['                critical_path true'] if deps else []) + ['                grid', '                    columns', '                        item', '                            field "label"',
              '                            title "Plan"', '                            kind "hierarchy"', '                            max_width 260',
              '                        item', '                            field "progress"', '                            title "Progress"', '                            kind "progress_ring"',
              '                    hierarchy', '                        parent "parent"']
    if deps:
        lines += ['                dependencies']
        for d in deps:
            lines += ['                    item', '                        id %s' % _q('pm::dep::%s' % d['id'])]
    lines += ['        background', '            color "#ffffff"', '']
    return '\n'.join(lines)


def roadmap(items: list[Mapping], *, title='Roadmap') -> str:
    """Milestones, releases and windows only (a single-day milestone or release has no end, which SBN draws as a diamond)."""
    chosen = [i for i in items if i['kind'] in ('milestone', 'release', 'window')]
    _check(chosen)
    lines = ['version ddn-next-1', '']
    ids = _items(lines, chosen, with_parent=False, milestone_as_open=True)
    lines += ['view "roadmap" as "timeline.basic@1"', '    with', '        id "roadmap"', '        title %s' % _q(title), '        selection', '            include']
    lines += _item_list(ids, '                ')
    lines += ['        projection', '            options', '                records'] + _item_list(ids, '                    ')
    lines += ['        background', '            color "#ffffff"', '']
    return '\n'.join(lines)


LANES = (('release', 'Releases'), ('milestone', 'Milestones'), ('window', 'Windows'))


def roadmap_lanes(items: list[Mapping], *, title='Roadmap') -> str:
    """The roadmap written as ``timeline.gantt@1`` with one parent record per lane (SBN's reply of 2026-12-28, item 2.2): a lane is a group, its releases,
    milestones and windows are its children, and a group draws as a summary bar over the dates of its children. A single-day milestone or release has no end,
    which SBN draws as a diamond. This is a test of whether the Gantt serves as a laned roadmap; the shipped roadmap is still ``roadmap``."""
    chosen = [i for i in items if i['kind'] in ('milestone', 'release', 'window')]
    _check(chosen)
    lines = ['version ddn-next-1', '']
    ids = []
    for kind, label in LANES:
        rows = [i for i in chosen if i['kind'] == kind]
        if not rows:
            continue
        lane_id = 'pm::lane::%s' % kind
        ids.append(lane_id)
        # SBN (2026-12-29) says a group takes its children's earliest start and latest end and that dates written on it are not read, but the verifier at 2f86a8739
        # still reports DDN-TIMELINE-DATE for a record with no dates, so they are written (and ignored) until that is settled.
        lines += ['element %s as "record"' % _q(lane_id), '    with', '        id %s' % _q(lane_id), '        title %s' % _q(label), '        metadata', '            x_record',
                  '                id %s' % _q(lane_id), '                label %s' % _q(label), '                start %s' % _q(min(r['starts_on'] for r in rows)),
                  '                end %s' % _q(max(r['ends_on'] for r in rows)), '']
        for row in rows:
            child = dict(row, parent_id=lane_id)
            ids += _items(lines, [child], with_parent=True, milestone_as_open=True)
    lines += ['view "roadmap_lanes" as "timeline.gantt@1"', '    with', '        id "roadmap_lanes"', '        title %s' % _q(title), '        selection', '            include']
    lines += _item_list(ids, '                ')
    lines += ['        projection', '            options', '                records'] + _item_list(ids, '                    ')
    lines += ['                grid', '                    columns', '                        item', '                            field "label"', '                            title "Roadmap"',
              '                            kind "hierarchy"', '                            max_width 260', '                    hierarchy', '                        parent "parent"',
              '        background', '            color "#ffffff"', '']
    return '\n'.join(lines)


def calendar(entries: list[Mapping], *, title='Calendar') -> str:
    """How many dated things fall on each day (the entries of ``Planning.calendar``)."""
    per_day = Counter(e['day'] for e in entries)
    if len(per_day) > MAX_ELEMENTS:
        raise ValueError('A calendar shows at most %d days.' % MAX_ELEMENTS)
    lines = ['version ddn-next-1', '']
    ids = []
    for n, (day, count) in enumerate(sorted(per_day.items()), 1):
        eid = 'pm::day::%d' % n
        ids.append(eid)
        lines += ['element %s as "record"' % _q(eid), '    with', '        id %s' % _q(eid), '        title %s' % _q(day), '        metadata', '            x_record',
                  '                label %s' % _q(day), '                value %d' % count, '']
    lines += ['view "calendar" as "chart.basic@1"', '    with', '        id "calendar"', '        title %s' % _q(title), '        selection', '            include']
    lines += _item_list(ids, '                ')
    lines += ['        projection', '            options', '                records'] + _item_list(ids, '                    ')
    lines += ['                mark "calendar"', '                x "metadata.x_record.label"', '                y "metadata.x_record.value"', '                x_type "date"',
              '        background', '            color "#ffffff"', '']
    return '\n'.join(lines)


def resources(items: list[Mapping], capacities: Mapping[str, float], *, bucket='week', title='Workload') -> str:
    """Each person with an assignee on a task and hours a week, against the hours a week the directory gives them. A name with no capacity is drawn ``capacity missing``."""
    if bucket not in ('day', 'week', 'month'):
        raise ValueError('A bucket is day, week or month.')
    by_person: dict[str, list[Mapping]] = {}
    for i in items:
        if i['kind'] == 'task' and i.get('assignee') and float(i.get('hours') or 0) > 0 and i['status'] not in ('done', 'cancelled'):
            by_person.setdefault(i['assignee'], []).append(i)
    _check([i for v in by_person.values() for i in v])
    lines = ['version ddn-next-1', '', 'view "load" as "resource.load@1"', '    with', '        id "load"', '        title %s' % _q(title), '        projection', '            options',
             '                bucket %s' % _q(bucket)]
    for person in sorted(by_person, key=str.casefold):
        lines += ['    element %s as container' % _q(person), '        with', '            metadata', '                x_load']
        if person in capacities:
            lines.append('                    capacity %s' % ('%g' % float(capacities[person])))
            lines.append('                    unit "hours"')
        for i in by_person[person]:
            lines += ['        element %s' % _q(i['title']), '            with', '                metadata', '                    x_load', '                        from %s' % _q(i['starts_on']),
                      '                        to %s' % _q(i['ends_on']), '                        amount %s' % ('%g' % float(i['hours']))]
    lines.append('')
    return '\n'.join(lines)
