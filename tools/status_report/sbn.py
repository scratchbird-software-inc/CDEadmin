##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The status report's diagrams as ScratchBird Notation text (SBN, still written as ``ddn-next-1`` in ``.ddn`` files until the notation's tools are renamed).

This only writes text, from what ``status_report.assess`` found. Drawing is the reference viewer's work (``capture.mjs``); every text must pass the notation's own verifier first.
Identifiers are made from the record ids, so a diagram keeps its meaning when a title changes."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterable, Sequence

SERIES = (('done', 'Done', '#34976E'), ('todo', 'Still to do', '#C6D5E6'))
CHART_FROM = 5      # a button group with this many controls gets a chart of its own
TOOL_WIDEST = 6      # the parts of a tool have longer names than the buttons of a bar
CHART_WIDEST = 10   # a work area with more line items than this is drawn as several charts


def q(value: Any) -> str:
    text = ' '.join(str(value if value is not None else '').replace('\x00', '').split())
    return '"' + text.replace('"', '""') + '"'


def _element(eid: str, role: str, title: str, record: dict | None = None) -> list[str]:
    lines = ['element %s as "%s"' % (q(eid), role), '    with', '        id %s' % q(eid), '        title %s' % q(title)]
    if record:
        lines += ['        metadata', '            x_record'] + ['                %s %s' % (k, v if isinstance(v, int) else q(v)) for k, v in record.items()]
    return lines + ['']


def _relation(rid: str, role: str, title: str, first: str, second: str) -> list[str]:
    return ['relation %s as "%s"' % (q(rid), role), '    with', '        id %s' % q(rid), '        title %s' % q(title), '        endpoints',
            '            item', '                definition', '                    id %s' % q(first), '            item', '                definition', '                    id %s' % q(second), '']


def _items(ids: Iterable[str], pad: int) -> list[str]:
    return [line for i in ids for line in (' ' * pad + 'item', ' ' * pad + '    id %s' % q(i))]


def _view(vid: str, profile: str, title: str) -> list[str]:
    return ['view %s as "%s"' % (q(vid), profile), '    with', '        id %s' % q(vid), '        title %s' % q(title), '        selection']


class Book:
    """One notation file. Every work area, group, dialog and control is written once; the views (one for each level) only choose from them."""

    def __init__(self) -> None:
        self.lines, self.views, self.names = ['version ddn-next-1', ''], [], []
        self.known: set[str] = set()
        self.relations = 0

    def item(self, eid: str, title: str) -> str:
        if eid not in self.known:
            self.known.add(eid)
            self.lines += _element(eid, 'analysis.task', title)
        return eid

    def values(self, key: str, label: str, percent: int) -> list[str]:
        """What is done and still to do of one line item, in percent."""
        ids = ['st::%s::%s' % (key, series) for series, _name, _colour in SERIES]
        if ids[0] not in self.known:
            self.known.update(ids)
            for eid, (_key, name, _colour), value in zip(ids, SERIES, (percent, 100 - percent)):
                self.lines += _element(eid, 'record', '%s: %s' % (label, name), {'label': label, 'value': value, 'series': name})
        return ids

    def relate(self, role: str, title: str, first: str, second: str) -> str:
        self.relations += 1
        rid = 'st::link::%d' % self.relations
        self.lines += _relation(rid, role, title, first, second)
        return rid

    def view(self, vid: str, profile: str, title: str, include: list[str], options: list[str]) -> None:
        self.names.append(vid)
        self.views += _view(vid, profile, title) + ['            include'] + _items(include, 16) + options + ['        background', '            color "#ffffff"', '']

    def chart(self, vid: str, title: str, rows: Sequence[tuple[str, str, int]]) -> None:
        """One bar for each line item ``(key, label, percent)`` of a level."""
        ids = [i for row in rows for i in self.values(*row)]
        self.view(vid, 'chart.basic@1', title, ids, ['        projection', '            options', '                records'] + _items(ids, 20) + [
            '                mark "bar"', '                x "metadata.x_record.label"', '                y "metadata.x_record.value"', '                series "metadata.x_record.series"',
            '                layers'] + [line for _key, _name, colour in SERIES for line in ('                    item', '                        mark "bar"', '                        color "%s"' % colour)] + [
            '                arrangement "percent"', '                unit "%"', '                width %d' % max(620, max([118] + [16 + 11 * len(label) // 2 for _key, label, _percent in rows]) * len(rows)), '                height 400'])

    def counts(self, vid: str, title: str, rows: Sequence[tuple[str, str, int]], colours: Sequence[tuple[str, str]], unit: str = 'controls') -> None:
        """Stacked bars: each row is ``(label on the axis, series, number)``."""
        ids = []
        for label, series, value in rows:
            eid = 'st::%s::%s::%s' % (vid, label, series)
            self.known.add(eid)
            self.lines += _element(eid, 'record', '%s: %s' % (label, series), {'label': label, 'value': value, 'series': series})
            ids.append(eid)
        labels = list(dict.fromkeys(label for label, _s, _v in rows))
        self.view(vid, 'chart.basic@1', title, ids, ['        projection', '            options', '                records'] + _items(ids, 20) + [
            '                mark "bar"', '                x "metadata.x_record.label"', '                y "metadata.x_record.value"', '                series "metadata.x_record.series"', '                layers']
            + [line for _name, colour in colours for line in ('                    item', '                        mark "bar"', '                        color "%s"' % colour)] + [
            '                arrangement "stack"', '                unit %s' % q(unit), '                width %d' % max(620, 110 * len(labels)), '                height 400'])

    def pie(self, vid: str, title: str, rows: Sequence[tuple[str, int]], unit: str = 'controls') -> None:
        """The notation gives a pie no way to choose its colours, so the names beside it carry the meaning."""
        ids = []
        for label, value in rows:
            eid = 'st::%s::%s' % (vid, label)
            self.known.add(eid)
            self.lines += _element(eid, 'record', label, {'label': label, 'value': value})
            ids.append(eid)
        self.view(vid, 'chart.basic@1', title, ids, ['        projection', '            options', '                records'] + _items(ids, 20) + [
            '                mark "pie"', '                x "metadata.x_record.label"', '                y "metadata.x_record.value"', '                unit %s' % q(unit), '                width 620', '                height 400'])

    def gantt(self, vid: str, title: str, rows: Sequence[dict]) -> None:
        """Each row: ``id``, ``label``, ``start``, ``end`` and, for a part of another row, ``parent``."""
        ids = []
        for row in rows:
            eid = 'st::%s::%s' % (vid, row['id'])
            self.known.add(eid)
            self.lines += _element(eid, 'record', row['label'], row)
            ids.append(eid)
        self.view(vid, 'timeline.gantt@1', title, ids, ['        projection', '            options', '                records'] + _items(ids, 20) + [
            '                grid', '                    columns', '                        item', '                            field "label"', '                            title "Work"',
            '                            kind "hierarchy"', '                            max_width 260', '                    hierarchy', '                        parent "parent"'])

    def text(self) -> str:
        return '\n'.join(self.lines + self.views)


def book(judged: dict, stage_words: dict[str, str]) -> Book:
    """The whole module: a chart for each level, the tree of work areas and dialogs, and what waits on what."""
    from status_report import weight_of
    made, areas, title = Book(), judged['areas'], judged['meta']['title']
    tools = judged['meta'].get('kind') == 'tools'

    def staged(item: dict) -> str:
        if item['stage'] == 'partial' and item['percent'] == 100:
            return '%s: all there, not all proven' % item['title']
        if item['stage'] == 'partial':
            return '%s %d%%' % (item['title'], item['percent'])
        return '%s: %s%s' % (item['title'], stage_words[item['stage']], ' %d%%' % item['percent'] if item['stage'] == 'blocked' else '')

    made.chart('overview', '%s: how much of each %s is done' % (title, 'tool' if tools else 'work area'), [('area::%s' % a['id'], '%s (%d)' % (a['title'], a['weight']), a['percent']) for a in areas])
    if tools:
        for tool in areas:
            if judged['meta'].get('engines'):      # each job is there or not, so its groups say more than twenty full or empty bars
                from status_report import average, percent
                groups = dict.fromkeys(p['group'] for p in tool['parts'])
                held = {g: [p for p in tool['parts'] if p['group'] == g] for g in groups}
                made.chart('tool-%s-1' % tool['id'], '%s: how much of each kind of work is done' % tool['title'], [
                    ('jobs::%s::%s' % (tool['id'], g), '%s (%d)' % (g, sum(weight_of(p) for p in parts)), percent(average((p['score'], weight_of(p)) for p in parts))) for g, parts in held.items()])
                continue
            rows = [('part::%s::%s' % (tool['id'], p['id']), '%s (%d)' % (p['label'], weight_of(p)), int(100 * p['score'])) for p in tool['parts'] if p['state'] != 'proposed']
            pieces = -(-len(rows) // TOOL_WIDEST)
            size = -(-len(rows) // pieces)
            for n in range(pieces):
                made.chart('tool-%s-%d' % (tool['id'], n + 1), '%s: which parts are done%s' % (tool['title'], ', chart %d of %d' % (n + 1, pieces) if pieces > 1 else ''), rows[n * size:(n + 1) * size])
        return made
    for area in areas:
        rows = []
        for line in area['lines']:
            # A shared dialog has the same values everywhere it can be reached, so its line is the same record in every chart.
            same = line['kind'] == 'shared' and line['percent'] == next(d['percent'] for d in judged['shared'] if d['id'] == line['id'])
            key = 'shared::%s' % line['id'] if same else '%s::%s::%s' % (line['kind'], area['id'], line['id'])
            rows.append((line['kind'] == 'group', (key, '%s%s (%d)' % (line['title'], '' if line['kind'] == 'group' else ' dialog', line['weight']), line['percent'])))
        if len(rows) <= CHART_WIDEST:
            made.chart('area-%s' % area['id'], '%s: how much of each group and dialog is done' % area['title'], [row for _group, row in rows])
        else:
            groups = [row for group, row in rows if group]
            pieces = -(-len(groups) // CHART_WIDEST)
            size = -(-len(groups) // max(pieces, 1))
            for n in range(pieces):
                part = ', part %d of %d' % (n + 1, pieces) if pieces > 1 else ''
                made.chart('area-%s-groups-%d' % (area['id'], n + 1), '%s: how much of each button group is done%s' % (area['title'], part), groups[n * size:(n + 1) * size])
            if len(groups) < len(rows):
                made.chart('area-%s-dialogs' % area['id'], '%s: how much of each dialog is done' % area['title'], [row for group, row in rows if not group])
        for line in area['lines']:
            if line['kind'] == 'group' and line['size'] >= CHART_FROM:
                made.chart('group-%s-%s' % (area['id'], line['id']), '%s, %s: how much of each control is done' % (area['title'], line['title']),
                           [('control::%s' % c['id'], '%s (%d)' % (c['label'], weight_of(c)), int(100 * c['score'])) for c in line['items']])
    for dialog in judged['shared']:
        made.chart('dialog-%s' % dialog['id'], '%s: which parts are done' % dialog['title'],
                   [('part::%s::%s' % (dialog['id'], p['id']), '%s (%d)' % (p['label'], weight_of(p)), int(100 * p['score'])) for p in dialog['parts'] if p['state'] != 'proposed'])

    root = made.item('st::root', title)
    ids, links = [root], []

    def under(parent: str, eid: str, text: str) -> str:
        ids.append(made.item(eid, text))
        links.append(made.relate('analysis.decomposes', 'has', parent, eid))
        return eid
    for area in areas:
        branch = under(root, 'st::area::%s' % area['id'], staged(area))
        for dialog in area['dialogs']:
            under(branch, 'st::dialog::%s::%s' % (area['id'], dialog['id']), staged(dialog))
    if judged['shared']:
        branch = under(root, 'st::shared', 'Shared dialogs')
        for dialog in judged['shared']:
            under(branch, 'st::shared::%s' % dialog['id'], staged(dialog))
    made.view('tree', 'wbs.tree@1', title, ids + links, ['        layout', '            algorithm "tree"', '            direction "right"', '            gap 150', '            row_gap 64', '            root',
                                                         '                id "st::root"', '            hierarchy "analysis.decomposes"'])

    here = {a['title']: 'st::area::%s' % a['id'] for a in areas}
    rows, columns, needs = [], [], []
    for area in areas:
        for need in area.get('depends_on', []):
            target = here.get(need['on']) or made.item('st::module::%s' % need['on'].lower().replace(' ', '-').replace('&', 'and'), need['on'])
            row = here[area['title']]
            rows += [row] if row not in rows else []
            columns += [target] if target not in columns else []
            needs.append(made.relate('depends', 'Needs', row, target))
    made.view('dependencies', 'matrix.relations@1', '%s: what waits on what' % title, list(dict.fromkeys(rows + columns)) + needs,
              ['        projection', '            options', '                rows'] + _items(rows, 20) + ['                columns'] + _items(columns, 20) + ['                relation "depends"'])
    return made


STATES = (('Seen working', '#23785A'), ('Works by its code and tests', '#7CC3A6'), ('Partly done', '#E0A63A'), ('Not there', '#C6D5E6'))


def state_word(item: dict) -> str:
    if item['state'] == 'working':
        return STATES[0][0] if item.get('seen', {}).get('result') == 'worked' else STATES[1][0]
    return STATES[2][0] if item['state'] == 'partly' else STATES[3][0]


def summary(modules: list[dict], past: dict) -> Book:
    """The charts for websites, over every audited module: what is done (pie and stacked bars), and when it was done (stacked bars and a Gantt chart), as Git shows it."""
    made = Book()
    for module in modules:
        mid, title = module['meta']['id'].replace('_', '-'), module['meta']['title']
        accepted = {a['title']: [c for c in a['controls'] if c['state'] != 'proposed'] for a in module['areas']}
        every, word = [c for items in accepted.values() for c in items], 'parts' if module['meta'].get('kind') == 'tools' else 'controls'
        tally = lambda items: [(name, sum(state_word(c) == name for c in items)) for name, _colour in STATES]  # noqa: E731
        made.pie('%s-pie' % mid, '%s: the state of its %d %s' % (title, len(every), word), [r for r in tally(every) if r[1]], word)
        made.counts('%s-states' % mid, '%s: the state of its %s' % (title, word), [(area, name, n) for area, items in accepted.items() for name, n in tally(items)], STATES, word)
    def monday(day: str) -> date:
        found = date.fromisoformat(day)
        return found - timedelta(days=found.weekday())
    weeks: dict[tuple[date, str], int] = {}
    for module in modules:
        for day, cell in past[module['meta']['id']]['days'].items():
            key = (monday(day), module['meta']['title'])
            weeks[key] = weeks.get(key, 0) + cell['controls']
    if weeks:
        first, last = min(w for w, _m in weeks), max(w for w, _m in weeks)
        every_week = [first + timedelta(days=7 * n) for n in range((last - first).days // 7 + 1)]      # an empty week is shown empty
        colours = ('#34976E', '#4C7FB8', '#E0A63A', '#8F6BB3', '#C8553D', '#5BA8A0', '#7A8794', '#B58B4C', '#2F3E4E', '#D98CB3')
        made.counts('history-weeks', 'Controls and parts whose code was complete, by week (each week by its Monday)',
                    [(w.isoformat(), m['meta']['title'], weeks.get((w, m['meta']['title']), 0)) for w in every_week for m in modules], [(m['meta']['title'], c) for m, c in zip(modules, colours)], 'items')
    after = lambda day: (date.fromisoformat(day) + timedelta(days=1)).isoformat()  # noqa: E731 - the notation's intervals end before their end date
    whole = []
    for module in modules:
        spans, mid, title = past[module['meta']['id']]['spans'], module['meta']['id'], module['meta']['title']
        if spans:
            whole.append({'id': mid, 'label': title, 'start': min(s for s, _e in spans.values()), 'end': after(max(e for _s, e in spans.values()))})
            made.gantt('%s-gantt' % mid.replace('_', '-'), '%s: when the code of each work area was written' % title,
                       [{'id': '%s::%s' % (mid, a['id']), 'label': a['title'], 'start': spans[a['id']][0], 'end': after(spans[a['id']][1])} for a in module['areas'] if a['id'] in spans])
    made.gantt('history-gantt', 'When the code of each module was written', whole)
    return made
