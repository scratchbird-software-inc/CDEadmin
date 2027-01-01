##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The UML graph types and the two SBN state types: class, package, object, composite structure, deployment, use case, communication, state, activity,
interaction overview and profile diagrams, with the SoaML service architecture, which adds its keywords to the same elements.

Follows the ``scope`` and the rules of each type in the standard's profile contracts and the metadata of its roles. What is shared with the other methods, and
the sizes Studio chose, is in ``graph_parts``. Chosen here too: a choice is 48 square with its name under it, the frame of a fragment on a communication
diagram stands 26 outside the elements its messages join, and an interaction drawn inside its reference is at most 420 by 300."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import fonts, parse
from .graph_parts import (INK, LINE, SMALL, SOFT, Content, Context, Row, get, hooks, items, member_name, member_row, measure, meta, path, rect, ref,
        text, title, words)

KEYWORDS = {'uml.interface': 'interface', 'uml.enumeration': 'enumeration', 'uml.component': 'component', 'uml.metaclass': 'metaclass',
        'uml.stereotype': 'stereotype',
            'uml.device': 'device', 'uml.executionenv': 'executionEnvironment', 'uml.artifact': 'artifact', 'soaml.participant': 'participant',
                    'soaml.agent': 'agent',
            'soaml.serviceinterface': 'serviceInterface', 'soaml.servicecontract': 'serviceContract', 'soaml.capability': 'capability',
                    'soaml.message': 'messageType',
            'soaml.milestone': 'milestone'}
ACTIONS = ('flow.process', 'flow.subprocess', 'flow.objectnode')
PARTS_IN = ('uml.composite@1',)
OVERVIEWS = ('uml.interaction_overview@1', 'uml.interaction_overview@2')
INTERACTIONS = ('uml.sequence@1', 'uml.sequence@2', 'sysml.sequence@1', 'msc.basic@1')
INLINE = (420.0, 300.0)


def keyword(word: str) -> str:
    return '\u00ab%s\u00bb' % word


def stereotypes(record: Any, usual: str | None = None) -> list[str]:
    """The keyword of the role and the author's own stereotype."""
    own = words(meta(record, 'x_diagram', 'stereotype')).strip('\u00ab\u00bb ')
    return [keyword(w) for w in dict.fromkeys(w for w in (usual, own) if w)]


def classifier(record: Any, ctx: Context) -> Content:
    """A classifier: keyword, name, attribute, operation and literal compartments, the interfaces it provides and requires, its parts and template
    parameters."""
    groups: dict[str, list[Row]] = {'attribute': [], 'literal': [], 'operation': []}
    parts: list[str] = []
    for member in ctx.fields(record):
        kind = str(meta(member, 'x_member', 'kind') or ('literal' if record.role == 'uml.enumeration' else 'attribute'))
        if meta(member, 'x_part') is not None and record.role != 'soaml.servicecontract' and ctx.profile in PARTS_IN + ('soaml.services@1',):
            parts.append(member_name(member, ctx))
        else:
            groups.setdefault(kind, []).append(member_row(member, ctx))
    rows = [('', every) for every in groups.values() if every]
    for side, heading in (('provides', 'provided interfaces'), ('requires', 'required interfaces')):
        named = [Row(ctx.name(i)) for i in items(meta(record, 'x_interfaces', side))]
        if named:
            rows.append((heading, named))
    visibility = {'public': '+ ', 'private': '\u2212 '}.get(str(meta(record, 'x_pack', 'visibility')), '')
    below = []
    if meta(record, 'x_contract', 'choreography'):
        below.append('choreography: ' + ctx.name(meta(record, 'x_contract', 'choreography')))
    return Content(visibility + title(record), above=stereotypes(record, KEYWORDS.get(record.role)), rows=rows, parts=parts, below=below,
                   corner=', '.join(words(p) for p in items(meta(record, 'x_template', 'parameters'))), centred_rows=record.role == 'soaml.servicecontract')


def slot(value: Any) -> str:
    """The value of a slot: its data with its unit, or the word for why there is none."""
    if not isinstance(value, Mapping) or 'state' not in value:
        return words(value) or ', '.join(words(v) for v in items(value))
    data = value.get('data')
    unit = value.get('unit')
    said = [words(data) or ', '.join(words(v) for v in items(data)) if value['state'] == 'known' else '(%s)' % words(value['state']),
            words(unit) or words(get(value, 'unit', 'text')) or words(ref(unit))]
    return ' '.join(w for w in said if w)


def instance(record: Any, ctx: Context) -> Content:
    """An instance: ``name : Classifier`` underlined, and its slots with their values."""
    kind, slots = meta(record, 'x_instance', 'classifier'), meta(record, 'x_instance', 'slots')
    rows = [Row('%s = %s' % (name, slot(value))) for name, value in slots.items()] if isinstance(slots, Mapping) else []
    return Content(title(record) + (' : ' + ctx.name(kind) if kind else ''), above=stereotypes(record), rows=[('', rows)] if rows else [],
                   underline=ctx.profile.startswith('uml.object'))


def state(record: Any, ctx: Context) -> Content:
    """A state: its name (and submachine), then entry, do, exit and the internal transitions."""
    about = meta(record, 'x_state') or {}
    rows = [Row('%s / %s' % (k, words(about[k]))) for k in ('entry', 'do', 'exit') if about.get(k)] + [Row(words(v)) for v in items(about.get('internal'))]
    inner = about.get('submachine')
    return Content(title(record) + (' : ' + ctx.name(inner) if inner else ''), above=stereotypes(record), rows=[('', rows)] if rows else [],
            double=about.get('terminal') is True)


def usecase(record: Any, ctx: Context) -> Content:
    points = [Row(words(p)) for p in items(meta(record, 'x_usecase', 'extension_points'))]
    return Content(title(record), above=stereotypes(record), rows=[('extension points', points)] if points else [])


def action(record: Any, ctx: Context) -> Content:
    """An action or an object node. One that refers to an interaction has the tab ``ref`` with the name, arguments and gates of the interaction."""
    target = meta(record, 'x_subdiagram', 'view')
    use = meta(record, 'x_use') or {}
    given, gates = items(use.get('arguments')), items(use.get('gates'))
    name, below = title(record), []
    if target and ctx.profile in OVERVIEWS:
        name += '(%s)' % ', '.join(words(a) for a in given) if given else ''
    if gates:
        below.append('gates: ' + ', '.join(words(g) for g in gates))
    kind = get(record, 'content', 'schema') or get(record, 'content', 'datatype')
    if kind:
        name += ' : ' + ctx.name(kind)
    return Content(name, above=stereotypes(record), below=below, badge='ref' if target else '', top=_opened(record, ctx) and _interaction(ctx,
            target) is not None)


def describe(record: Any, ctx: Context) -> Content | None:
    role = record.role
    if role == 'state.state':
        return state(record, ctx)
    if role in ('uml.usecase', 'uml.collaboration') and not ctx.fields(record):
        return usecase(record, ctx)
    if role in ACTIONS:
        return action(record, ctx)
    if role == 'object' or meta(record, 'x_instance') or (role == 'record' and ctx.profile.startswith('uml.object@')):
        return instance(record, ctx)
    if role in ('uml.actor', 'soaml.agent'):
        return Content(title(record), above=stereotypes(record, KEYWORDS.get(role)))
    if role.startswith(('uml.', 'soaml.')):
        return classifier(record, ctx)
    return None


def _fragments(ctx: Context) -> list[dict[str, Any]]:
    """The frame of a combined fragment on a communication diagram, around the elements its messages join, with its operator and guards."""
    out = []
    for rel in ctx.relations:
        about = meta(rel, 'x_fragment')
        if not isinstance(about, Mapping) or not about.get('operator'):
            continue
        operands = [o for o in items(about.get('operands')) if isinstance(o, Mapping)]
        named = {ref(m) for o in operands for m in items(o.get('messages'))} or {rel.id}
        boxes = [ctx.boxes[e] for r in ctx.relations if r.id in named for e in r.endpoints[:2] if e in ctx.boxes]
        if not boxes:
            continue
        x, y = min(b[0] for b in boxes) - 26, min(b[1] for b in boxes) - 46
        w, h = max(b[0] + b[2] for b in boxes) + 26 - x, max(b[1] + b[3] for b in boxes) + 26 - y
        prims = [rect(x, y, w, h, 'none', LINE), path([(x, y), (x + 62, y), (x + 62, y + 12), (x + 54, y + 22), (x, y + 22)], LINE, 1.2, '', '#f8fafc', True),
                 text(str(about['operator']), x + 8, y + 15, SMALL)]
        guards = ', '.join('[%s]' % words(o['guard']) for o in operands if o.get('guard'))
        if guards:
            prims.append(text(guards, x + 72, y + 15, SMALL, fill=SOFT, room=w - 80))
        out.append({'target': rel.id, 'layer': 'relations', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0],
                'primitives': prims})
    return out


def _interaction(ctx: Context, name: Any) -> tuple[list[dict[str, Any]], tuple[float, float, float, float]] | None:
    """The drawing of the interaction a reference names, and its extent. One level: what that interaction refers to is not opened."""
    from . import sequence
    view = ctx.records.get(ref(name) or '')
    if view is None or view.kind != 'view' or str(view.props.get('profile') or view.role) not in INTERACTIONS:
        return None
    listed = [ref(i) for i in items(get(view, 'selection', 'include'))]
    shown = [ctx.records[i] for i in listed if i in ctx.records]
    people, messages = [r for r in shown if r.kind == 'element'], [r for r in shown if r.kind == 'relation']
    if not people:
        return None

    def card(record: parse.Record, x: float, y: float) -> dict[str, Any]:
        label = title(record)
        while len(label) > 2 and fonts.text_width(label, 'sans', 15, 600) > 164:
            label = label[:-2].rstrip() + '\u2026'
        return {'primitives': [rect(x, y, 180.0, 60.0, '#ffffff', LINE), text(label, x + 90, y + 35, 15, anchor='middle', weight=600, fill=INK)]}
    drawn = [i for i in sequence.build(people, messages, card, []) if i.get('target') != 'view']
    left, top = min(i['bounds']['x'] for i in drawn), min(i['bounds']['y'] for i in drawn)
    return drawn, (left, top, max(i['bounds']['x'] + i['bounds']['width'] for i in drawn) - left, max(i['bounds']['y'] + i['bounds']['height']
            for i in drawn) - top)


def _opened(record: Any, ctx: Context) -> bool:
    return (ctx.profile == 'uml.interaction_overview@2' and record.role in ACTIONS and meta(record, 'x_subdiagram', 'view') is not None
            and meta(record, 'x_subdiagram', 'display') != 'badge')


def _head(record: Any, ctx: Context) -> float:
    """The height of the heading over an interaction drawn inside its reference."""
    return measure(record, ctx.content(record), ctx).head + 4


def _inline(ctx: Context) -> list[dict[str, Any]]:
    out = []
    for record in ctx.chosen.values():
        found = _interaction(ctx, meta(record, 'x_subdiagram', 'view')) if _opened(record, ctx) and record.id in ctx.boxes else None
        if found is None:
            continue
        drawn, (left, top, wide, tall) = found
        x, y, w, h = ctx.boxes[record.id]
        head = _head(record, ctx)
        scale = min((w - 48) / wide, (h - head - 12) / tall, 1.0)
        dx, dy = x + (w - wide * scale) / 2 - left * scale, y + head - top * scale
        for item in drawn:
            b = item['bounds']
            out.append({**item, 'target': record.id, 'layer': 'content', 'transform': [scale, 0, 0, scale, dx, dy],
                        'bounds': {'x': dx + b['x'] * scale, 'y': dy + b['y'] * scale, 'width': b['width'] * scale, 'height': b['height'] * scale}})
    return out


def _extra(ctx: Context, _nodes: Sequence[Any], _document: Mapping[str, Any]) -> list[dict[str, Any]]:
    if ctx.profile in ('uml.communication@2', 'c4.dynamic@1'):
        return _fragments(ctx)
    return _inline(ctx) if ctx.profile == 'uml.interaction_overview@2' else []


def _room(record: Any, ctx: Context) -> tuple[float, float] | None:
    """The size of a reference whose interaction is drawn inside it."""
    found = _interaction(ctx, meta(record, 'x_subdiagram', 'view')) if _opened(record, ctx) else None
    if found is None:
        return None
    scale = min(INLINE[0] / found[1][2], INLINE[1] / found[1][3], 1.0)
    return max(260.0, found[1][2] * scale + 48), found[1][3] * scale + _head(record, ctx) + 12


plan, size, element, finish = hooks(describe, _extra, lanes=True, room=_room)
