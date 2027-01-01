##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Role-based access records, ``rbac.record@1`` (``RBAC-RULES.md`` and ``rendering-role-based-access.md``).

A band (name, scope, note), the list of the roles with their holders, and a matrix of roles and resources whose cells hold a chip for each action of each grant.
It writes down what the author wrote: an inheritance is drawn and never resolved, and nothing is evaluated, granted or judged."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue

KINDS = ('role', 'resource', 'grant')
COLOURS = {'read': '#3b82f6', 'write': '#d97706', 'delete': '#ef4444', 'admin': '#8b5cf6', 'approve': '#16a34a', 'none': '#64748b'}
EFFECTS = ('allow', 'deny')
TEXTS = ('id', 'role', 'resource', 'effect', 'note')
LISTS = ('holders', 'inherits', 'actions')
ROLE_COLUMNS = (('No.', 44), ('Role', 200), ('Holders', 200), ('Inherits', 220))
FAINT = {'opacity': 0.75}


def cycles(edges: Sequence[Sequence[int]]) -> list[int]:
    """The first member of each group of roles that inherit from each other (a role that names itself is no group)."""
    back: list[list[int]] = [[] for _ in edges]
    for a, ends in enumerate(edges):
        for z in ends:
            back[z].append(a)
    done, order = [False] * len(edges), []
    for root in range(len(edges)):                                          # the roles in the order their search ends
        if done[root]:
            continue
        done[root] = True
        path = [(root, iter(edges[root]))]
        while path:
            at, rest = path[-1]
            step = next((z for z in rest if not done[z]), None)
            if step is None:
                order.append(at)
                path.pop()
            else:
                done[step] = True
                path.append((step, iter(edges[step])))
    firsts, seen = [], [False] * len(edges)
    for root in reversed(order):                                            # and against the links: what is reached is one group
        if seen[root]:
            continue
        seen[root] = True
        group, todo = [root], [root]
        while todo:
            for a in back[todo.pop()]:
                if not seen[a]:
                    seen[a] = True
                    group.append(a)
                    todo.append(a)
        if len(group) > 1:
            firsts.append(min(group))
    return sorted(firsts)


def _index(entries: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """The place of each title; the first of equal titles."""
    places: dict[str, int] = {}
    for i, x in enumerate(entries):
        if x['title']:
            places.setdefault(r.same(x['title']), i)
    return places


def analyse(objects: Sequence[Mapping[str, Any]], record: Any) -> dict[str, Any]:
    """The roles, the resources and the grants (each with the places ``row`` and ``column`` of its cell, or None), the objects of no known kind, the counts and
    the checks. An object has ``key``, ``title`` and its fields as written; ``record`` is the name of the record."""
    issues: list[dict[str, Any]] = []

    def issue(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-RBAC-' + code, message, key, **flags))

    if not clean_text(record):
        issue('RECORD', 'No record name is written (rbac_record)', None, incomplete=True)
    by_kind: dict[str, list[dict[str, Any]]] = {kind: [] for kind in KINDS}
    unread = []
    for o in objects:
        x: dict[str, Any] = {'key': o['key'], 'title': clean_text(o.get('title')), 'kind': clean_text(o.get('kind')),
                             **{n: clean_text(o.get(n)) for n in TEXTS},
                             **{n: r.items_of(o.get(n)) for n in LISTS}}
        if x['kind'] in by_kind:
            by_kind[x['kind']].append(x)
            continue
        unread.append(x)
        if x['kind']:
            issue('KIND', 'The kind "%s" is not one of %s' % (x['kind'], ', '.join(KINDS)), x['key'], error=True)
        else:
            issue('KIND', 'This element has no kind (%s)' % ', '.join(KINDS), x['key'], incomplete=True)
    roles, resources, grants = (by_kind[kind] for kind in KINDS)
    role_at, resource_at = _index(roles), _index(resources)
    for entries, places, word in ((roles, role_at, 'roles'), (resources, resource_at, 'resources')):
        for i, x in enumerate(entries):
            if x['title'] and places[r.same(x['title'])] != i:
                issue('DUPLICATE', 'Two %s have the title "%s"; a text is matched to the first' % (word, x['title']), x['key'])
    edges: list[list[int]] = []
    for i, x in enumerate(roles):
        if not x['holders']:
            issue('HOLDERS', 'This role has no holders', x['key'])
        found = [role_at.get(r.same(t)) for t in x['inherits']]
        for text, place in zip(x['inherits'], found):
            if place is None:
                issue('INHERIT', '"%s" in inherits is not the title of a role' % text, x['key'])
            elif place == i:
                issue('INHERIT', 'This role inherits from itself', x['key'])
        x['held'] = [text if place is None else roles[place]['title'] for text, place in zip(x['inherits'], found)]
        edges.append([place for place in found if place is not None])
    for i in cycles(edges):
        issue('INHERIT', 'These roles inherit from each other in a cycle, starting at "%s"' % roles[i]['title'], roles[i]['key'])
    recorded: dict[tuple[int, int, str], set[str]] = {}
    for x in grants:
        x['effect'] = x['effect'] or 'allow'
        x['row'], x['column'] = role_at.get(r.same(x['role'])), resource_at.get(r.same(x['resource']))
        if x['effect'] not in EFFECTS:
            issue('EFFECT', 'The effect "%s" is not one of %s' % (x['effect'], ', '.join(EFFECTS)), x['key'], error=True)
        for action in x['actions']:
            if action not in COLOURS:
                issue('ACTION', 'The action "%s" is not one of %s' % (action, ', '.join(COLOURS)), x['key'], error=True)
        if not x['actions']:
            issue('ACTION', 'This grant has no action', x['key'])
        elif 'none' in x['actions'] and any(action != 'none' for action in x['actions']):
            issue('ACTION', 'The action none is written with another action', x['key'])
        for name, place in (('role', x['row']), ('resource', x['column'])):
            if place is None:
                issue(name.upper(), '"%s" is not the title of a %s' % (x[name], name) if x[name] else 'This grant names no %s' % name, x['key'])
        if x['row'] is None or x['column'] is None or x['effect'] not in EFFECTS:
            continue
        for action in x['actions']:
            effects = recorded.setdefault((x['row'], x['column'], action), set())
            if effects and x['effect'] not in effects:
                if len(effects) == 1:
                    issue('CONFLICT', '%s on %s for %s: recorded both allow and deny' % (action, resources[x['column']]['title'], roles[x['row']]['title']),
                          x['key'])
            effects.add(x['effect'])
    if not roles:
        issue('EMPTY', 'No role is written', None)
    return {'roles': roles, 'resources': resources, 'grants': grants, 'unread': unread, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    counts = ', '.join(r.plural(len(result[kind + 's']), kind) for kind in KINDS)
    effects = ', '.join('%d %s' % (sum(x['effect'] == word for x in result['grants']), word) for word in EFFECTS)
    return '%s: %s; %s written' % (counts, effects, r.plural(sum(len(x['holders']) for x in result['roles']), 'holder'))


def _not_placed(x: Mapping[str, Any]) -> str:
    parts = ['%s: %s' % (name, x[name]) if x[name] else 'no %s written' % name for name in ('role', 'resource')]
    parts += ['actions: ' + ', '.join(x['actions'])] if x['actions'] else []
    parts += ['effect: ' + x['effect'], *(['note: ' + x['note']] if x['note'] else [])]
    return '%s (%s)' % (x['title'] or 'Grant', '; '.join(parts))


def _grant_parts(x: Mapping[str, Any]) -> list[r.Part]:
    """The chips of a grant, 4 apart, and 2 under them its title and its note."""
    parts: list[r.Part] = []
    for action in x['actions']:
        word = action if x['effect'] == 'allow' else '%s %s' % (x['effect'], action)
        colour = COLOURS.get(action, r.LINE_COLOUR) if x['effect'] in EFFECTS else r.LINE_COLOUR
        parts += [*([r.gap(4.0)] if parts else []), r.chip_part(word, colour, 18.0, square=x['effect'] == 'deny')]
    if parts and (x['title'] or x['note']):
        parts.append(r.gap(2.0))
    return [*parts, r.text_part(x['title'], 11, **FAINT), r.text_part(x['note'], 11, **FAINT)]


def _named(x: Mapping[str, Any]) -> list[r.Part]:
    return [r.text_part(x['title'], 12, **r.SEMI), r.text_part(x['id'], 11, **FAINT), r.text_part(x['note'], 11, **FAINT)]


def _number(letter: str, n: int, size: float) -> r.Part:
    return r.text_part('%s%d' % (letter, n), size, **r.BOLD)


def _role_cells(roles: Sequence[Mapping[str, Any]]) -> list[list[list[r.Part]]]:
    return [[[_number('R', i + 1, 13)], _named(x), [r.text_part(t, 12) for t in x['holders']], [r.text_part('inherits: ' + '; '.join(x['held']), 12)]
             if x['held'] else []]
            for i, x in enumerate(roles)]


def _matrix(result: Mapping[str, Any]) -> tuple[list[list[r.Part]], list[list[list[r.Part]]]]:
    """The cells of the heading row and of a row for each role."""
    roles, resources = result['roles'], result['resources']
    rows: list[list[list[r.Part]]] = [[[_number('R', i + 1, 11), r.text_part(x['title'], 12, **r.SEMI)], *([] for _ in resources)] for i, x in enumerate(roles)]
    for x in result['grants']:
        if x['row'] is not None and x['column'] is not None:
            parts = rows[x['row']][x['column'] + 1]
            parts += [*([r.gap(6.0)] if parts else []), *_grant_parts(x)]
    return [[r.text_part('Role', 11, **r.BOLD)], *([_number('S', i + 1, 11), *_named(x)] for i, x in enumerate(resources))], rows


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    options = s.options(view)
    record, scope, note = (clean_text(options.get(name)) for name in ('rbac_record', 'rbac_scope', 'rbac_note'))
    result = analyse([{**s.metadata(o, 'x_rbac'), 'key': o.id, 'title': r.title_written(o)} for o in elements if o.role == 'object'], record)
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    roles, resources = result['roles'], result['resources']
    list_rows = _role_cells(roles)
    list_widths = [float(max(least, r.widest(head, 11) + 12, *(r.stack_width(row[c]) for row in list_rows))) for c,
                   (head, least) in enumerate(ROLE_COLUMNS)] if roles else []
    head, rows = _matrix(result)
    widths = [float(max(130 if c else 150, r.stack_width(head[c]), *(r.stack_width(row[c]) for row in rows)))
              for c in range(len(head))] if roles or resources else []
    wide = max(sum(list_widths), sum(widths), 360.0, r.widest(record, 16) + 24.0, r.widest(scope, 13) + 24.0, r.widest(note, 11) + 24.0)
    blocks = [[r.text_part(record, 16, **r.BOLD)] if record else [], [r.text_part('Scope', 11, **r.BOLD), r.text_part(scope, 13)] if scope else [],
              [r.text_part(note, 11, **FAINT)] if note else []]
    out = [r.band_item([block for block in blocks if block], wide)] if record or scope or note else []

    def heading(text: str) -> float:
        """Draws a heading under what stands there; where the next thing starts."""
        y = r.bottom(out[-1]) + 16 if out else r.TOP
        out.append(s.item('view', (r.LEFT, y, wide, 14.0), [s.label(text, r.LEFT, y + 11, 11, **r.BOLD)]))
        return y + 18

    if roles:
        out.append(r.head_item(r.LEFT, heading('Roles'), list_widths, [name for name, _ in ROLE_COLUMNS], least=28.0))
        for x, cells in zip(roles, list_rows):
            high = r.stack_row_height(list_widths[1:], cells[1:])                # the number does not count for the height
            out.append(r.stack_row(r.LEFT, r.bottom(out[-1]), list_widths, cells, 2, x['key'], high))
    if widths:
        y, high, at = heading('Recorded grants'), r.stack_row_height(widths, head), r.LEFT
        for cell, width, target in zip(head, widths, ['view', *(x['key'] for x in resources)]):
            out.append(r.stack_row(at, y, [width], [cell], 1, target, high))
            at += width
        for cells in rows:
            out.append(r.stack_row(r.LEFT, r.bottom(out[-1]), widths, cells, 1, 'view', boxes_first=False))
    loose = [(x['key'], _not_placed(x)) for x in result['grants'] if x['row'] is None or x['column'] is None]
    for text, entries in (('Grants not placed', loose), ('Kind missing or unknown', [(x['key'], r.unread(x['title'], x['kind'])) for x in result['unread']])):
        y = heading(text) if entries else 0.0
        for key, entry in entries:
            out.append(r.entry_item(entry, y, wide, key))
            y = r.bottom(out[-1])
    out.append(r.strip(caption(result), (r.bottom(out[-1]) if out else r.TOP) + 24, exact=True))
    return [*out, *r.note_items(view, elements, wide)], None
