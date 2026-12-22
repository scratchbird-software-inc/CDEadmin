##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The dataset lineage diagram (``lineage.dataset@1``), drawn as ``rendering-lineage.md`` and ``lineageDecorate`` in graph-profiles.ts say.

Datasets are the standard cards of the role, placed in ranks left to right by the shared layered layout (``layout.gap`` 200 by default); each ``derives`` connector is an
arrow from the upstream to the derived dataset, its line set by its confidence and its caption by its transform; a source and an output carry a marker, a dataset its
version and owner as small text, and a key under the picture names the line styles.
"""

from __future__ import annotations

from typing import Any, Mapping

from . import card as card_module, parse, vision
from . import proc_shared_lii as s
from .layout import LayoutLink, LayoutNode, Settings, graph_layout
from .proc_lineage_edges import LineageRelation, draw_lineage_relations
from .edges import Node
from .proc_flow import parse_day
from .proc_support import make_issue

DASH = {'observed': None, 'declared': '6 4', 'inferred': '2 3'}
NOT_STATED = '10 4 2 4 2 4'
MARKERS = {'source': ('#dcfce7', '#15803d'), 'output': ('#ede9fe', '#6d28d9')}


def _confidence(meta: Mapping[str, Any]) -> str:
    value = meta.get('confidence')
    return value if value in DASH else ''


def _settings(view: parse.Record) -> Settings:
    block = s.deep(view.props, 'layout')
    block = block if isinstance(block, Mapping) else {}

    def number(key: str, default: float) -> float:
        value = block.get(key)
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default

    algorithm = block.get('algorithm') if isinstance(block.get('algorithm'), str) and block.get('algorithm') != 'auto' else 'layered'
    return Settings(algorithm=algorithm, gap=number('gap', 200.0), row_gap=number('row_gap', 64.0), columns=int(number('columns', 3)),
                    direction=block.get('direction') if isinstance(block.get('direction'), str) else None, compound=bool(block.get('compound')),
                    group_gap=number('group_gap', 100.0))


_ABSENT = object()


def _cycles(keys: list[str], links: list[Mapping[str, Any]]) -> list[list[str]]:
    """``lineageCycles``: the groups of datasets reachable from one another (Tarjan, iterative) and a dataset linked to itself, in declaration order."""
    index = {k: i for i, k in enumerate(keys)}
    out: list[list[int]] = [[] for _ in keys]
    self_linked: set[int] = set()
    for link in links:
        a, b = index.get(link['from']), index.get(link['to'])
        if a is None or b is None:
            continue
        if a == b:
            self_linked.add(a)
        elif b not in out[a]:
            out[a].append(b)
    order, low, on_stack, stack, groups, counter = [-1] * len(keys), [0] * len(keys), [False] * len(keys), [], [], 0
    for root in range(len(keys)):
        if order[root] != -1:
            continue
        work = [[root, 0]]
        order[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack[root] = True
        while work:
            v, at = work[-1]
            if at < len(out[v]):
                work[-1][1] += 1
                w = out[v][at]
                if order[w] == -1:
                    order[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on_stack[w] = True
                    work.append([w, 0])
                elif on_stack[w]:
                    low[v] = min(low[v], order[w])
            else:
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[v])
                if low[v] == order[v]:
                    group = []
                    while True:
                        w = stack.pop()
                        on_stack[w] = False
                        group.append(w)
                        if w == v:
                            break
                    groups.append(sorted(group))
    return [[keys[i] for i in g] for g in sorted((g for g in groups if len(g) > 1 or g[0] in self_linked), key=lambda g: g[0])]


def analyse(datasets: list[Mapping[str, Any]], links: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """``computeLineage`` with its severities as ``completeProfileDiagnostics`` sets them: a cycle, a confidence that is not one of the three and a day that is not real are
    errors; a link with no confidence is incomplete (a warning in a draft, an error in a review); a dataset with no links is a warning."""
    issues: list[dict[str, Any]] = []
    title = {d['key']: d['title'] or d['key'] for d in datasets}
    for group in _cycles([d['key'] for d in datasets], links):
        message = '"%s" is derived from itself' % title[group[0]] if len(group) == 1 else 'These datasets are derived from one another: ' + ', '.join('"%s"' % title[k] for k in group)
        issues.append(make_issue('DDN-LINEAGE-CYCLE', message, group[0], error=True))
    for link in links:
        ends = '"%s" to "%s"' % (title.get(link['from'], link['from']), title.get(link['to'], link['to']))
        confidence = link['confidence']
        if confidence is _ABSENT:
            issues.append(make_issue('DDN-LINEAGE-CONFIDENCE', 'The link from %s does not say how sure it is: set confidence to declared, observed or inferred' % ends, link['key'], incomplete=True))
        elif confidence not in DASH:
            issues.append(make_issue('DDN-LINEAGE-CONFIDENCE', 'The confidence of the link from %s must be declared, observed or inferred' % ends, link['key'], error=True))
        if link['extracted'] is not _ABSENT and parse_day(link['extracted']) is None:
            issues.append(make_issue('DDN-LINEAGE-DATE', 'The extracted day of the link from %s must be a real day written YYYY-MM-DD' % ends, link['key'], error=True))
    linked = {k for link in links for k in (link['from'], link['to'])}
    for d in datasets:
        if d['key'] not in linked:
            issues.append(make_issue('DDN-LINEAGE-ORPHAN', '"%s" has no links: nothing is derived from it and it is derived from nothing' % title[d['key']], d['key']))
    return issues


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]):
    from . import scene
    elements, relations = s.selection(view, document)
    if not elements:
        return None
    appearance = {u['target']: u['props'] for u in view.uses}
    specs = {r.id: scene._card_spec(r, appearance.get(r.id, {}), view.props, None) for r in elements}
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    if theme is not None and theme.strict:                  # a strict theme paints the cards with its surface and its line colour wherever the file chose none (project-core.ts)
        for r in elements:
            for field_name, value, path in (('fill', theme.surface, ('background', 'color')), ('symbol', theme.rule, ('symbol', 'color'))):
                if not any(isinstance(scene._path(source, *path), str) for source in (r.props, appearance.get(r.id, {}))):
                    setattr(specs[r.id], field_name, value)
    sizes = {r.id: {'width': 248.0, 'height': 72.0} for r in elements}            # every role without a dot is the core card, 248 by 72
    placed: dict[str, tuple[float, float]] = {}
    for r in elements:
        position = scene._path(appearance.get(r.id, {}), 'position')
        if isinstance(position, Mapping) and scene._num(position.get('x')) is not None and scene._num(position.get('y')) is not None:
            placed[r.id] = (float(position['x']), float(position['y']))
    settings = _settings(view)
    nodes = [LayoutNode(r.id, (*placed[r.id], sizes[r.id]['width'], sizes[r.id]['height']) if r.id in placed else (0.0, 0.0, sizes[r.id]['width'], sizes[r.id]['height']),
                        pinned=r.id in placed, group=scene._group_of(r, appearance.get(r.id, {}), None)) for r in elements]
    derives = [r for r in relations if r.role == 'derives' and len(r.endpoints) >= 2]
    result = graph_layout(nodes, [LayoutLink(r.endpoints[0], r.endpoints[1], None) for r in relations if len(r.endpoints) >= 2], settings)
    diagnostics.append({'code': 'layout-computed', 'algorithm': settings.algorithm})
    items: list[dict[str, Any]] = []
    boxes: dict[str, tuple[float, float, float, float]] = {}
    datasets = []
    for r in elements:
        x, y = result[r.id][0], result[r.id][1]
        w, h = sizes[r.id]['width'], sizes[r.id]['height']
        item = scene._core_card_item(r.id, r.role, specs[r.id], x, y)
        boxes[r.id] = (x, y, w, h)
        colour = s.ink_of(r, view)
        if r.role == 'dataset':
            datasets.append(r)
            meta = s.metadata(r, 'x_lineage')
            kind = meta.get('kind') if meta.get('kind') in ('source', 'derived', 'output') else 'derived'
            extra: list[dict[str, Any]] = []
            if kind != 'derived':
                pw = s.estimate(kind, 10)
                fill, stroke = MARKERS[kind]
                px, py = w - 20 - pw, -8.0                                           # the item's own coordinates (its transform is the place of the box)
                extra += [s.rounded(px, py, pw, 16, fill, stroke, 8, 1), s.label(kind, px + pw / 2, py + 12, 10, colour, **{'text-anchor': 'middle', 'font-weight': 600})]
            detail = ' · '.join(p for p in ('version ' + s.text_of(meta.get('version')) if s.text_of(meta.get('version')) else '',
                                            'owner ' + s.text_of(meta.get('owner')) if s.text_of(meta.get('owner')) else '') if p)
            if detail:
                extra.append(s.label(detail, 4, h + 13, 10, colour, opacity=0.7))
            item = {**item, 'primitives': [*item['primitives'], *extra]}
        item['target'] = r.id
        items.append(item)
    dataset_ids = {r.id for r in datasets}
    checked = []
    for r in derives:
        if r.endpoints[0] in dataset_ids and r.endpoints[1] in dataset_ids:
            x = s.metadata(r, 'x_lineage')
            checked.append({'key': r.id, 'from': r.endpoints[0], 'to': r.endpoints[1], 'extracted': x.get('extracted', _ABSENT), 'confidence': x.get('confidence', _ABSENT)})
    for issue in analyse([{'key': r.id, 'title': s.title_of(r)} for r in datasets], checked):
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    graph_nodes = [Node(r.id, r.role, boxes[r.id]) for r in elements]
    rels = []
    for r in relations:
        if len(r.endpoints) < 2:
            continue
        props = dict(r.props)
        app = dict(appearance.get(r.id, {}))
        detail = ''
        if r.role == 'derives':
            meta = s.metadata(r, 'x_lineage')
            transform = s.text_of(meta.get('transform'))
            if transform:
                props['title'] = transform
            detail = ' · '.join(p for p in (s.text_of(meta.get('extracted')), s.text_of(meta.get('source'))) if p)
            if theme is not None and theme.strict and not isinstance(scene._path(app, 'stroke', 'color') or scene._path(props, 'stroke', 'color'), str):
                app = {**app, 'stroke': {**(app.get('stroke') if isinstance(app.get('stroke'), Mapping) else {}), 'color': theme.rule}}
            authored = scene._path(app, 'stroke', 'dash') if scene._path(app, 'stroke', 'dash') is not None else scene._path(props, 'stroke', 'dash')
            if authored is None:
                confidence = _confidence(meta)
                dash = DASH[confidence] if confidence else NOT_STATED
                if confidence == 'observed':
                    dash = 'solid'
                if dash is not None:
                    app = {**app, 'stroke': {**(app.get('stroke') if isinstance(app.get('stroke'), Mapping) else {}), 'dash': dash}}
        rels.append(LineageRelation(r.id, r.role, r.endpoints[0], r.endpoints[1], props, app, detail=detail))
    page = scene._path(view.props, 'background', 'color')
    drawn, notes = draw_lineage_relations(graph_nodes, rels, profile='lineage.dataset@1', view=view.props, page=page if isinstance(page, str) else '#ffffff', root=None)
    diagnostics.extend(notes)
    if theme is not None and theme.strict:                  # the head of an arrow is filled with the theme's accent, its line is the theme's line colour
        for item in drawn:
            item['primitives'] = [{**p, 'paint': {**p['paint'], 'fill': theme.accent}} if p['kind'] == 'path' and p['paint'].get('fill') not in (None, 'none') and p['paint'].get('fill') == p['paint'].get('stroke') == theme.rule
                                  else p for p in item['primitives']]
    items = [*drawn, *items]
    # the key
    links = [r for r in relations if r.role == 'derives' and len(r.endpoints) >= 2]
    if datasets and drawn:
        styles = [('observed', None), ('declared', '6 4'), ('inferred', '2 3')]
        if any(not _confidence(s.metadata(r, 'x_lineage')) for r in links):
            styles.append(('not stated', NOT_STATED))
        stroke = '#86415D'
        for item in drawn:
            for prim in item['primitives']:
                if prim['kind'] == 'path' and prim['paint'].get('fill') == 'none' and prim['paint'].get('stroke-width') == 2.5:
                    stroke = prim['paint']['stroke']
                    break
            else:
                continue
            break
        left = min(boxes[d.id][0] for d in datasets)
        bottom = max([boxes[d.id][1] + boxes[d.id][3] for d in datasets] + [i['bounds']['y'] + i['bounds']['height'] for i in drawn])
        top = bottom + 24
        ink = s.ink_of(datasets[0], view)
        prims = [s.label('Confidence:', left, top + 14, 11, ink, **{'font-weight': 600})]
        x = left + s.estimate('Confidence:', 11) + 12
        for name, dash in styles:
            prims.append(s.line((x, top + 10), (x + 36, top + 10), stroke, 2.5, dash))
            prims.append(s.label(name, x + 42, top + 14, 11, ink))
            x += 42 + s.estimate(name, 11) + 14
        items.append(s.item('view', (left, top, x - left, 24), prims))
    return items, None
