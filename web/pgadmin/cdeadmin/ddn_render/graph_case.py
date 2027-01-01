##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Case and decision models: ``cmmn.basic@1``, ``cmmn.complete@1`` and ``dmn.drd@1``.

CMMN: tasks with the mark of their kind, a broken border for a discretionary item, the marks of required, repeated, manually started, automatically completed
and collapsed items at the foot, the planning table, listeners as circles with their name under them, and sentries as small diamonds (open for an entry,
filled for an exit) on the edge of the item named by ``x_sentry.attach``. A stage or case plan that holds items (a region with the stage as its ``scope``, or
the stage's own ``members``) is the name tab of its frame; without items it is a box. DMN: the shapes of the roles, the decision table mark of a decision that
opens a decision view (``x_subdiagram``) and the boxed expression of ``x_boxed``, which is shown and never evaluated.

Studio's own sizes, as the standard states none: task 184 by 80, milestone 160 by 44, sentry 22 by 30, listener 48, case file 48 by 60, name tab 30 high, the
frame of a stage without a region 24 around its items; decision 180 by 70, knowledge model and source 180 by 74, input data 170 by 52, service 220 by 96."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import fonts, parse
from . import graph_support as s
from . import graph_view

TASKS = ('cmmn.task', 'cmmn.humantask', 'cmmn.processtask', 'cmmn.decisiontask', 'analysis.task')
HOLDERS = ('cmmn.stage', 'cmmn.caseplan')
LISTENERS = ('cmmn.timerevent', 'cmmn.userevent')
ROW = 20.0


def holds(record: parse.Record, view: parse.Record) -> bool:
    """Whether a stage or a case plan has items in this view's regions or in its own list."""
    return bool(s.references(record.props.get('members'))) or any(
        isinstance(g, Mapping) and s.reference(g.get('scope')) == record.id for g in s.listed(view.props.get('regions')))


def _boxed(record: parse.Record) -> list[tuple[str, str]]:
    """The rows of a boxed expression: a name (or nothing) and its text."""
    boxed = s.meta(record, 'x_boxed')
    rows = [(str(e.get('name') or ''), str(e.get('text') or '')) for e in s.listed(boxed.get('entries')) if isinstance(e, Mapping)]
    return [*([('', str(boxed['text']))] if boxed.get('text') else []), *rows]


def size(record: parse.Record, spec: Any, view: parse.Record) -> tuple[float, float] | None:
    role = record.role
    if role in TASKS:
        return 184.0, 80.0
    if role == 'cmmn.milestone':
        return 160.0, 44.0
    if role == 'cmmn.sentry':
        return 22.0, 30.0
    if role in LISTENERS:
        return 48.0, 48.0
    if role == 'cmmn.casefile':
        return 48.0, 60.0
    if role in HOLDERS:
        return (max(90.0, min(260.0, fonts.text_width(spec.title, 'sans', 14, 600) + 30 + 18 * len(_decorators(record)))), 30.0) if holds(record,
                view) else (180.0, 84.0)
    if role.startswith('dmn.'):
        rows = len(_boxed(record))
        extra = 8 + ROW * rows if rows else 0
        if role == 'dmn.inputdata':
            return 170.0, 52.0
        if role == 'dmn.decisionservice':
            return 220.0, 96.0 + extra
        return 200.0 if rows else 180.0, (70.0 if role == 'dmn.decision' else 74.0) + extra
    return s.card_size(record, spec)


# ---- CMMN marks
# -----------------------------------------------------------------------------------------------------------------------------------------------

def _kind(role: str, blocking: bool, ink: str) -> list[dict[str, Any]]:
    """The mark of a task's kind in its top left corner, 18 wide and clear of a sentry on the edge."""
    if role == 'cmmn.humantask':
        if not blocking:                                                         # a raised hand: nobody waits for the work
            return [s.rounded(16, 13, 12, 12, 3, None, ink, 1.3),
                    *[s.line([(17.5 + 3 * k, 13), (17.5 + 3 * k, 7 + (k in (0, 3)))], ink, 1.3) for k in range(4)]]
        return [s.disc(22, 11, 4, None, ink, 1.3), {'kind': 'path', 'd': 'M14,25C14,13 30,13 30,25Z', 'paint': s.paint(None, ink, 1.3)}]
    if role == 'cmmn.processtask':
        return [s.line([(14, 8), (25, 8), (31, 16), (25, 24), (14, 24), (19, 16)], ink, 1.3, closed=True)]
    if role == 'cmmn.decisiontask':
        return [s.rect(14, 8, 17, 15, None, ink, 1.3), s.line([(14, 13), (31, 13)], ink, 1.3), s.line([(14, 18), (31, 18)], ink, 1),
                s.line([(20, 8), (20, 23)], ink, 1)]
    return []


def _decorators(record: parse.Record) -> list[str]:
    declared = s.meta(record, 'x_cmmn')
    return [k for k in ('required', 'repetition', 'manual_activation', 'completion', 'collapsed') if declared.get(k) is True]


def _decorator(kind: str, cx: float, cy: float, ink: str) -> list[dict[str, Any]]:
    if kind == 'required':
        return [s.line([(cx, cy - 6), (cx, cy + 2)], ink, 2.6), s.disc(cx, cy + 5.5, 1.4, ink, ink, .5)]
    if kind == 'repetition':
        return [*[s.line([(cx + d, cy - 6), (cx + d, cy + 6)], ink, 1.4) for d in (-2.5, 2.5)],
                *[s.line([(cx - 6, cy + d), (cx + 6, cy + d)], ink, 1.4) for d in (-2.5, 2.5)]]
    if kind == 'manual_activation':
        return [s.line([(cx - 5, cy - 6), (cx + 6, cy), (cx - 5, cy + 6)], ink, 1.4, closed=True)]
    if kind == 'completion':
        return [s.rect(cx - 5, cy - 5, 10, 10, ink, ink, 1)]
    return [s.rect(cx - 6, cy - 6, 12, 12, None, ink, 1.2), s.line([(cx - 3.5, cy), (cx + 3.5, cy)], ink, 1.2),
            s.line([(cx, cy - 3.5), (cx, cy + 3.5)], ink, 1.2)]


def _row(kinds: Sequence[str], cx: float, cy: float, ink: str) -> list[dict[str, Any]]:
    return [p for i, kind in enumerate(kinds) for p in _decorator(kind, cx + (i - (len(kinds) - 1) / 2) * 18, cy, ink)]


def _cut_corners(x: float, y: float, w: float, h: float, c: float) -> list[tuple[float, float]]:
    return [(x + c, y), (x + w - c, y), (x + w, y + c), (x + w, y + h - c), (x + w - c, y + h), (x + c, y + h), (x, y + h - c), (x, y + c)]


def _case(record: parse.Record, spec: Any, w: float, h: float, view: parse.Record) -> list[dict[str, Any]] | None:
    role, ink = record.role, s.ink_of(spec)
    declared = s.meta(record, 'x_cmmn')
    dash = '6 4' if declared.get('discretionary') is True else ''
    kinds = _decorators(record)
    if role == 'cmmn.sentry':
        leaves = s.meta(record, 'x_sentry').get('on') == 'exit'
        words = spec.title if s.meta(record, 'x_sentry').get('attach') is None else ''
        under = [s.label(words, w / 2, h + 15, 12, anchor='middle')] if words else []
        return [s.line([(w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)], ink, 1.6, fill_colour=ink if leaves else '#ffffff', closed=True), *under]
    if role == 'cmmn.milestone':
        foot = 16.0 if kinds else 0.0
        return [s.rounded(0.0, 0.0, w, h, h / 2, spec.fill, ink, 1.6, dash), *s.name(spec, w / 2, (h - foot) / 2, w - 30, h - foot - 6),
                *_row(kinds, w / 2, h - 10, ink)]
    if role in LISTENERS:
        prims = [s.oval(0.0, 0.0, w, h, spec.fill, ink, 1.6), s.oval(4.0, 4.0, w - 8, h - 8, None, ink, 1.1)]
        if role == 'cmmn.timerevent':
            prims += [s.disc(w / 2, h / 2, 12, None, ink, 1.3), s.line([(w / 2, h / 2 - 8), (w / 2, h / 2), (w / 2 + 6, h / 2)], ink, 1.3)]
        else:
            prims += [s.disc(w / 2, h / 2 - 5, 5, None, ink, 1.3), {'kind': 'path', 'd': 'M%s,%sQ%s,%s %s,%s' % tuple(
                s.n(v) for v in (w / 2 - 9, h / 2 + 10, w / 2, h / 2 - 4, w / 2 + 9, h / 2 + 10)), 'paint': s.paint(None, ink, 1.3)}]
        return [*prims, *s.name_under(spec, w, h)]
    if role == 'cmmn.casefile':
        return [s.line([(0, 0), (w - 13, 0), (w, 13), (w, h), (0, h)], ink, 1.5, fill_colour=spec.fill, closed=True),
                s.line([(w - 13, 0), (w - 13, 13), (w, 13)], ink, 1.2), *s.name_under(spec, w, h)]
    if role in HOLDERS and holds(record, view):
        room = w - 20 - 18 * len(kinds)
        return [s.rounded(0.0, 0.0, w, h, 4, spec.fill, ink, 1.6, dash), *s.name(spec, 10 + room / 2, h / 2, room, h - 8),
                *_row(kinds, w - 10 - 9 * len(kinds), h / 2, ink)]
    if role in HOLDERS:
        outline = s.line(_cut_corners(0, 0, w, h, 12), ink, 1.6, dash, spec.fill, True) if role == 'cmmn.stage' else s.rect(0.0, 0.0, w, h, spec.fill, ink,
                1.6, dash)
        return [outline, *s.name(spec, w / 2, h / 2 - (8 if kinds else 0), w - 30, h - 30), *_row(kinds, w / 2, h - 12, ink)]
    if role in TASKS:
        table = s.listed(s.meta(record, 'x_planning').get('items'))
        planning = [s.rect(w / 2 - 14, -9, 28, 18, '#ffffff', ink, 1.3), s.line([(w / 2 - 14, 0), (w / 2 + 14, 0)], ink, 1.1),
                    *[s.line([(w / 2 + d, -9), (w / 2 + d, 9)], ink, 1.1) for d in (-5, 5)]] if table else []
        mark = _kind(role, declared.get('nonblocking') is not True, ink)
        foot = 18.0 if kinds else 0.0
        return [s.rounded(0.0, 0.0, w, h, 4, spec.fill, ink, 1.6, dash), *mark, *planning,
                *s.name(spec, w / 2, (h - foot) / 2 + (4 if mark and not foot else 0), w - (68 if mark else 20), h - foot - 8),
                *_row(kinds, w / 2, h - 11, ink)]
    return None


# ---- DMN
# ----------------------------------------------------------------------------------------------------------------------------------------------------------

def _decision(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]] | None:
    role, ink, rows = record.role, s.ink_of(spec), _boxed(record)
    found = graph_view.element(record.id, role, spec, 0.0, 0.0, w, h)
    if found is None:
        return None
    outline = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]        # without the name and the status dot, which are added again
    table = s.reference(s.meta(record, 'x_subdiagram').get('view'))
    icon = [s.rect(w - 26, 7, 18, 14, '#ffffff', ink, 1.2), s.line([(w - 26, 12), (w - 8, 12)], ink, 1.2),
            s.line([(w - 19, 7), (w - 19, 21)], ink, 1)] if table else []
    band = 8 + ROW * len(rows) if rows else 0.0
    top = 25.0 if role == 'dmn.decisionservice' else 0.0
    foot = h - band - (14 if role == 'dmn.knowledgesource' else 0)
    prims = [*outline, *icon, *s.name(spec, w / 2, top + (foot - top) / 2, w - (56 if icon else 24), foot - top - 8)]
    first = s.cut
    named = any(name for name, _text in rows)
    for i, (name, text) in enumerate(rows):
        y = h - band + ROW * i
        prims.append(s.line([(0, y), (w, y)], ink, 0.9))
        if named:
            prims.append(s.label(first(name, w * .4 - 12, 11, 600), 8, y + 14, 11, weight=600))
        prims.append(s.label(first(text, w * .6 - 12 if named else w - 16, 11), w * .4 + 4 if named else 8, y + 14, 11))
    return prims


def element(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, view: parse.Record) -> dict[str, Any] | None:
    if spec.table is not None:
        return None
    prims = _decision(record, spec, w, h) if record.role.startswith('dmn.') else _case(record, spec, w, h, view)
    return None if prims is None else s.item(record, spec, x, y, w, h, prims)


def plan(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
         document: Mapping[str, Any] | None = None, diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = s.start(elements, relations, appearance)
    s.captions(relations, out)
    known = {r.id: r for r in elements}
    sizes = s.measure(elements, out, view, document, size)
    hosts = {r.id: host for r in elements if r.role == 'cmmn.sentry' and (host := s.reference(s.meta(r, 'x_sentry').get('attach'))) in known and host != r.id}
    tabs = [r for r in elements if r.role in HOLDERS and holds(r, view)]
    tab_ids = {r.id for r in tabs}
    free = [r for r in elements if r.id not in hosts and r.id not in tab_ids]
    lifted = [parse.Record('relation', r.id, r.role, {}, [hosts.get(e, e) for e in r.endpoints[:2]]) for r in relations if len(r.endpoints) >= 2]
    # the items of a stage are a band of the layout; the stage's own list counts as its region does
    bands = {m: 'stage:' + r.id for r in tabs for m in s.references(r.props.get('members')) if m in known}
    boxes = s.place(free, lifted, out, view, sizes, bands)
    on: dict[tuple[str, bool], list[str]] = {}
    for sentry, host in hosts.items():
        if host in boxes:
            on.setdefault((host, s.meta(known[sentry], 'x_sentry').get('on') == 'exit'), []).append(sentry)
    for (host, leaves), sentries in on.items():                                  # entries on the left edge, exits on the right one
        x, y, w, h = boxes[host]
        for k, sentry in enumerate(sentries):
            sw, sh = sizes[sentry]
            at = 4 + (sh + 4) * k if 4 + (sh + 4) * len(sentries) <= h else h * (k + 1) / (len(sentries) + 1) - sh / 2
            boxes[sentry] = ((x + w if leaves else x) - sw / 2, y + at, sw, sh)   # from the top down, so that the middle stays free for connectors
    regions = {s.reference(g.get('scope')): s.references(g.get('members')) for g in s.listed(view.props.get('regions')) if isinstance(g, Mapping)}
    inside = {r.id: [m for m in [*regions.get(r.id, ()), *s.references(r.props.get('members'))] if m in known and m != r.id] for r in tabs}
    done: set[str] = set()

    def tab(key: str, above: frozenset[str]) -> None:
        """The tab of a stage stands at the top left of its items, after the tabs of the stages inside it."""
        if key in done:
            return
        for m in inside[key]:
            if m in inside and m not in above:
                tab(m, above | {m})
        found = [boxes[m] for m in inside[key] if m in boxes]
        boxes[key] = (min((b[0] for b in found), default=32.0), min((b[1] for b in found), default=94.0) - sizes[key][1] - 22, *sizes[key])
        done.add(key)

    for r in tabs:
        tab(r.id, frozenset((r.id,)))
    s.settle(out, boxes)
    for r in s.linked(relations, known):                                         # an on-part meets the sentry from outside its item
        if r.endpoints[1] in hosts:
            leaves = s.meta(known[r.endpoints[1]], 'x_sentry').get('on') == 'exit'
            s.join(out, r.id, None, ('east' if leaves else 'west', 0.5))
    return out


def _room(node: Any, record: parse.Record) -> s.Box:
    """The box of an item with the name under it."""
    x, y, w, h = node.box
    if node.role not in (*LISTENERS, 'cmmn.casefile'):
        return x, y, w, h
    lines = s.few(s.title(record), 130, 13)
    wide = max([w, *(fonts.text_width(t, 'sans', 13, 600) for t in lines)])
    return x + w / 2 - wide / 2, y, wide, h + 4 + 16.25 * len(lines)


def finish(nodes: Sequence[Any], relations: Sequence[parse.Record], document: Mapping[str, Any], view: parse.Record) -> list[dict[str, Any]]:
    """The frame of a stage or case plan that lists its items itself (a region draws its own frame)."""
    records, at = s.by_id(document), {n.id: n for n in nodes}
    scoped = {s.reference(g.get('scope')) for g in s.listed(view.props.get('regions')) if isinstance(g, Mapping)}
    holders = {n.id: [m for m in s.references(records[n.id].props.get('members')) if m in at and m != n.id]
               for n in nodes if n.role in HOLDERS and n.id not in scoped and n.id in records}
    frames: dict[str, s.Box] = {}

    def measure(key: str, above: frozenset[str]) -> s.Box:
        if key not in frames:
            boxes = [at[key].box,
                     *[measure(m, above | {m}) if m in holders and m not in above and holders[m] else _room(at[m], records[m]) for m in holders[key]]]
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            frames[key] = (x0 - 24, y0 - (0 if y0 == at[key].box[1] else 24), max(b[0] + b[2] for b in boxes) - x0 + 48,
                           max(b[1] + b[3] for b in boxes) - y0 + 24)
        return frames[key]

    out = []
    for key, inside in holders.items():
        if not inside:
            continue
        x, y, w, h = measure(key, frozenset((key,)))
        ink = '#8A5200'
        dash = '6 4' if s.meta(records[key], 'x_cmmn').get('discretionary') is True else ''
        shape = s.line(_cut_corners(x, y, w, h, 12), ink, 1.6, dash, closed=True) if at[key].role == 'cmmn.stage' else s.rect(x, y, w, h, None, ink, 1.8, dash)
        out.append(s.overlay(key, (x, y, w, h), [shape], 'frames'))
    return out
