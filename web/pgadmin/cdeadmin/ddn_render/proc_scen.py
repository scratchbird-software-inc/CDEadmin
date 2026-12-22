##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Scenario boards, ``scen.board@1`` (``rendering-scenario.md``, ``scenBoard`` in ``graph-profiles.ts``, the rows, differences and checks in ``profiles/src/scen.ts``, the rules in ``SCEN-RULES.md``).

A baseline and the scenarios stand side by side as columns; the rows are the assumptions, the supplied measures and the narratives. The only values worked out are the plain
difference of each scenario's measure from the baseline's and the caption counts: no probability, ranking or forecast."""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

LEFT, TOP, LABEL_W, COL_W, GAP, PAD, HEAD_MIN = 32.0, 64.0, 156.0, 216.0, 8.0, 8.0, 48.0
NAME, NAME_LINE, MAIN, MAIN_LINE, SMALL, SMALL_LINE = 14.0, 18.0, 12.0, 16.0, 11.0, 14.0
ROW_MIN, GROUP_H, ROW_GAP, GROUP_GAP, BLOCK_GAP = 32.0, 26.0, 4.0, 12.0, 6.0
SLATE, LINE, PALE = '#64748b', '#94a3b8', '#cbd5e1'
COLUMN_KINDS, ENTRY_KINDS = ('baseline', 'scenario'), ('assumption', 'measure', 'narrative')
GROUPS = (('assumption', 'Assumptions'), ('measure', 'Measures'), ('narrative', 'Narratives'), ('other', 'Other entries'))


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _as_written(value: Any) -> str:
    """A number as its shortest form, text as it is trimmed."""
    if isinstance(value, bool):
        return ''
    if isinstance(value, (int, float)):
        return kit.number_text(value) or ''
    return value.strip() if isinstance(value, str) else ''


def _shortest(value: float) -> str:
    return str(int(value)) if value == int(value) and abs(value) < 1e15 else repr(value)


def difference(scenario: float, baseline: float) -> str:
    """Scenario minus baseline, read back from ``toFixed(4)`` (a tie rounds away from zero): an explicit sign, no trailing zeros, ``0`` when zero."""
    raw = scenario - baseline
    if not math.isfinite(raw):
        return '-'
    d = float(Decimal(abs(raw)).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP))
    if d == 0:
        return '0'
    return ('+' if raw > 0 else '-') + _shortest(d)


def caption(scenarios: int, assumptions: int, measures: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s' % (plural(scenarios, 'scenario', 'scenarios'), plural(assumptions, 'assumption', 'assumptions'), plural(measures, 'measure', 'measures'))


def _judge(kind: Any, allowed: tuple[str, ...], what: str, key: str, wrong_place: tuple[str, ...], out: list[dict[str, Any]]) -> None:
    written = kind.strip() if isinstance(kind, str) else kind
    if written is None or written == '':
        out.append({'code': 'DDN-SCEN-KIND', 'severity': 'warning', 'message': 'This %s has no kind: write x_scen.kind %s' % (what, ', '.join(allowed)), 'target': key,
                    'incomplete': True})
    elif isinstance(written, str) and written in allowed:
        return
    elif isinstance(written, str) and written in wrong_place:
        out.append({'code': 'DDN-SCEN-PARENT', 'severity': 'error', 'message': '%s %s cannot be of kind %s' % ('An' if what == 'entry' else 'A', what, written), 'target': key})
    else:
        out.append({'code': 'DDN-SCEN-KIND', 'severity': 'error', 'message': 'The kind of this %s must be %s' % (what, ', '.join(allowed)), 'target': key})


def _entry(raw: dict[str, Any]) -> dict[str, Any]:
    kind = raw['kind'].strip() if isinstance(raw['kind'], str) else raw['kind']
    group = kind if kind in ENTRY_KINDS else 'other'
    title, label, unit = _clean(raw['title']), _clean(raw['label']), _clean(raw['unit'])
    label = label or title
    if group == 'narrative':
        text = _clean(raw['text']) or title
    elif group == 'other':
        text = ' '.join(t for t in (_as_written(raw['value']), _clean(raw['text'])) if t)
    else:
        text = _as_written(raw['value'])
    return {'key': raw['key'], 'group': group, 'label': '' if group == 'narrative' else label, 'text': text, 'unit': unit, 'value': raw['value'],
            'number': raw['value'] if group == 'measure' and _finite(raw['value']) else None, 'owner': _clean(raw['owner']), 'note': _clean(raw['note'])}


def analyse(columns_in: list[dict[str, Any]], entries_in: list[dict[str, Any]]) -> dict[str, Any]:
    """``computeScen``: the columns, the rows of each group with their differences, the counts and the diagnostics."""
    issues: list[dict[str, Any]] = []
    entry_keys, column_keys = {e['key'] for e in entries_in}, {c['key'] for c in columns_in}
    holder: dict[str, str] = {}
    held: dict[str, list[str]] = {}
    for c in columns_in:
        mine = held.setdefault(c['key'], [])
        for m in c['members']:
            if m in column_keys:
                issues.append({'code': 'DDN-SCEN-PARENT', 'severity': 'error', 'message': 'A column cannot be inside another column: write it at the top level', 'target': m})
                continue
            if m in entry_keys and m not in holder:
                holder[m] = c['key']
                mine.append(m)
    by_key = {e['key']: e for e in entries_in}
    for c in columns_in:
        _judge(c['kind'], COLUMN_KINDS, 'column', c['key'], ENTRY_KINDS, issues)
    for e in entries_in:
        _judge(e['kind'], ENTRY_KINDS, 'entry', e['key'], COLUMN_KINDS, issues)
        if e['key'] not in holder:
            issues.append({'code': 'DDN-SCEN-PARENT', 'severity': 'error', 'target': e['key'],
                           'message': 'This entry is in no column: put it inside the baseline or a scenario; it is drawn in a column marked No column'})
    columns: list[dict[str, Any]] = []
    for c in columns_in:
        kind = c['kind'].strip() if isinstance(c['kind'], str) else c['kind']
        kind = kind if kind in COLUMN_KINDS else None
        columns.append({'key': c['key'], 'title': _clean(c['title']), 'kind': kind, 'tag': {'baseline': 'Baseline', 'scenario': 'Scenario'}.get(kind, ''), 'owner': _clean(c['owner']),
                        'note': _clean(c['note']), 'loose': False, 'entries': [_entry(by_key[k]) for k in held.get(c['key'], [])]})
    loose = [_entry(e) for e in entries_in if e['key'] not in holder]
    if loose:
        columns.append({'key': '\0loose', 'title': 'No column', 'kind': None, 'tag': '', 'owner': '', 'note': '', 'loose': True, 'entries': loose})
    baselines = [c for c in columns if c['kind'] == 'baseline']
    if len(baselines) != 1:
        issues.append({'code': 'DDN-SCEN-BASELINE', 'severity': 'warning', 'target': 'view', 'incomplete': True,
                       'message': 'There is more than one baseline: keep one; the differences are taken from the first' if baselines
                       else 'There is no baseline column: add one column of kind baseline; no difference can be worked out without it'})
    base = baselines[0] if baselines else None
    rows_of: dict[str, dict[str, dict[str, Any]]] = {g: {} for g, _h in GROUPS}
    for ci, c in enumerate(columns):
        seen: dict[str, int] = {}
        for e in c['entries']:
            rows = rows_of[e['group']]
            label = 'Narrative' if e['group'] == 'narrative' else e['label']
            n = 0 if e['group'] == 'narrative' else seen.get(e['group'] + '\0' + label, 0)
            seen[e['group'] + '\0' + label] = n + 1
            row = rows.setdefault(label + '\0%d' % n, {'label': label, 'cells': [[] for _ in columns]})
            row['cells'][ci].append(e)
            if n > 0 and e['group'] in ('assumption', 'measure'):
                issues.append({'code': 'DDN-SCEN-DUPLICATE', 'severity': 'warning', 'target': e['key'],
                               'message': 'The label %s is written twice in this column: the second one is drawn on its own row' % label})
    base_index = columns.index(base) if base else -1
    groups: list[dict[str, Any]] = []
    for gid, heading in GROUPS:
        rows = list(rows_of[gid].values())
        if not rows:
            continue
        built = []
        for r in rows:
            cells = []
            for ci, entries in enumerate(r['cells']):
                diff = None
                if gid == 'measure' and columns[ci]['kind'] == 'scenario':
                    mine = entries[0] if entries else None
                    theirs = (r['cells'][base_index][0] if r['cells'][base_index] else None) if base_index >= 0 else None
                    if mine is None or mine['number'] is None or theirs is None or theirs['number'] is None:
                        diff = '-'
                    else:
                        d = difference(mine['number'], theirs['number'])
                        diff = d + (' ?' if d != '-' and mine['unit'] != theirs['unit'] else '')
                cells.append({'entries': entries, 'difference': diff})
            built.append({'label': r['label'], 'cells': cells})
        groups.append({'id': gid, 'heading': heading, 'rows': built})
    for e in (e for c in columns for e in c['entries']):
        if e['group'] != 'measure':
            continue
        value = by_key[e['key']]['value']
        if not _finite(value):
            shown = value is not None and value != ''
            issues.append({'code': 'DDN-SCEN-NUMBER', 'severity': 'error', 'target': e['key'],
                           'message': 'The value of a measure is a finite number, and "%s" is not one' % _as_written(value) if shown else 'A measure has no value: write a number'})
    for row in next((g['rows'] for g in groups if g['id'] == 'measure'), []):
        filled = [c['entries'][0] for c in row['cells'] if c['entries']]
        other = next((e for e in filled if e['unit'] != filled[0]['unit']), None) if filled else None
        if other:
            issues.append({'code': 'DDN-SCEN-UNIT', 'severity': 'warning', 'target': other['key'],
                           'message': 'The measure %s has more than one unit across the columns, so its difference may be meaningless' % row['label']})
    for c in columns:
        if c['kind'] != 'scenario':
            continue
        if not any(e['group'] == 'narrative' and e['text'] for e in c['entries']):
            issues.append({'code': 'DDN-SCEN-NARRATIVE', 'severity': 'warning', 'message': 'This scenario has no narrative: say in words what the story is', 'target': c['key']})
        if base is not None and base is not c:
            def collect(column: dict[str, Any]) -> dict[str, str]:
                seen: dict[str, int] = {}
                out: dict[str, str] = {}
                for e in column['entries']:
                    if e['group'] == 'assumption':
                        n = seen.get(e['label'], 0)
                        seen[e['label']] = n + 1
                        out['%s\0%d' % (e['label'], n)] = e['text']
                return out
            mine_rows, base_rows = collect(c), collect(base)
            if len(mine_rows) == len(base_rows) and all(base_rows.get(k) == v for k, v in mine_rows.items()):
                issues.append({'code': 'DDN-SCEN-CHANGE', 'severity': 'warning', 'target': c['key'],
                               'message': "Every assumption of this scenario is the same as the baseline's, so nothing has changed"})
    count = lambda gid: len(next((g['rows'] for g in groups if g['id'] == gid), []))
    return {'columns': columns, 'groups': groups, 'scenarios': sum(c['kind'] == 'scenario' for c in columns), 'assumptions': count('assumption'), 'measures': count('measure'), 'issues': issues}


def _block(entry: dict[str, Any] | None, diff: str | None, limit: float) -> dict[str, Any]:
    if entry is None:
        return {'entry': None, 'main': ['-'], 'diff': None, 'details': [], 'height': MAIN_LINE}
    text = ' '.join(t for t in (entry['text'], entry['unit'] if entry['group'] == 'measure' else '') if t) or '-'
    main = kit.wrap(text, limit, MAIN)
    details = [ln for d in ('Owner: ' + entry['owner'] if entry['owner'] else '', entry['note']) if d for ln in kit.wrap(d, limit, SMALL)]
    return {'entry': entry, 'main': main, 'diff': diff, 'details': details, 'height': MAIN_LINE * len(main) + (MAIN_LINE if diff else 0) + (4 + SMALL_LINE * len(details) if details else 0)}


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = kit.selected_records(view, document)
    containers = [r for r in elements if r.role == 'container']
    objects = [r for r in elements if r.role == 'object']
    setting = lambda r: kit.section(r.props, 'x_scen')
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': setting(c).get('kind'), 'note': setting(c).get('note'), 'owner': setting(c).get('owner'), 'members': kit.member_ids(c)}
                      for c in containers],
                     [{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'label': setting(o).get('label'), 'value': setting(o).get('value'), 'unit': setting(o).get('unit'),
                       'text': setting(o).get('text'), 'note': setting(o).get('note'), 'owner': setting(o).get('owner')} for o in objects])
    diagnostics.extend(result['issues'])
    columns = result['columns']
    n = len(columns)
    if not n:
        return None
    column_ids = {c.id for c in containers}
    left, top = LEFT, TOP
    col_x = lambda i: left + LABEL_W + GAP + i * (COL_W + GAP)
    table_w = LABEL_W + n * (COL_W + GAP)
    right = left + table_w
    limit = COL_W - 2 * PAD
    heads = []
    for c in columns:
        title_lines = kit.wrap(c['title'], limit, NAME)
        details = [ln for d in (c['tag'], 'Owner: ' + c['owner'] if c['owner'] else '', c['note']) if d for ln in kit.wrap(d, limit, SMALL)]
        heads.append((c, title_lines, details, PAD + NAME_LINE * len(title_lines) + (4 + SMALL_LINE * len(details) if details else 0) + PAD))
    head_h = max([HEAD_MIN] + [h[3] for h in heads])
    head_items: list[dict[str, Any]] = []
    marks: list[dict[str, Any]] = []
    entry_items: list[dict[str, Any]] = []
    for i, (c, title_lines, details, _h) in enumerate(heads):
        x = col_x(i)
        base = c['kind'] == 'baseline'
        prims = [kit.rounded(x, top, COL_W, head_h, '#eff6ff' if base else '#ffffff' if c['loose'] else '#f1f5f9', SLATE if base else LINE, 6, 1.5 if base else 1, '6 4' if c['loose'] else None)]
        for j, text in enumerate(title_lines):
            if text:
                prims.append(kit.label(text, x + PAD, top + PAD + NAME + NAME_LINE * j, NAME, {'font-weight': 600}))
        start = top + PAD + NAME_LINE * len(title_lines)
        prims += [kit.label(text, x + PAD, start + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.7}) for j, text in enumerate(details)]
        head_items.append(kit.item(c['key'] if c['key'] in column_ids else 'view', kit.bounds(x, top, COL_W, head_h), prims))
    y = top + head_h + 8
    bottom = top + head_h
    for g in result['groups']:
        bar = kit.item('view', kit.bounds(left, y, table_w, GROUP_H), [kit.rounded(left, y, table_w, GROUP_H, '#e2e8f0', LINE, 4, 1), kit.label(g['heading'], left + PAD, y + 18, 13, {'font-weight': 600})])
        marks.append(bar)
        y += GROUP_H + ROW_GAP
        for row in g['rows']:
            label_lines = kit.wrap(row['label'], LABEL_W - 2 * PAD, MAIN)
            cells = [[_block(e, c['difference'], limit) for e in c['entries']] if c['entries'] else [_block(None, None, limit)] for c in row['cells']]
            heights = [2 * PAD + sum(b['height'] for b in blocks) + BLOCK_GAP * (len(blocks) - 1) for blocks in cells]
            height = max([ROW_MIN, 2 * PAD + MAIN_LINE * len(label_lines)] + heights)
            marks.append(kit.item('view', kit.bounds(left, y, LABEL_W, height),
                                  [kit.rounded(left, y, LABEL_W, height, '#f8fafc', PALE, 4, 1)] + [kit.label(t, left + PAD, y + PAD + MAIN + MAIN_LINE * j, MAIN, {'font-weight': 600}) for j, t in enumerate(label_lines)]))
            for ci, blocks in enumerate(cells):
                x = col_x(ci)
                prims = [kit.rounded(x, y, COL_W, height, '#ffffff', PALE, 4, 1)]
                if blocks[0]['entry'] is None:
                    prims.append(kit.label('-', x + PAD, y + PAD + MAIN, MAIN, {'opacity': 0.7}))
                marks.append(kit.item('view', kit.bounds(x, y, COL_W, height), prims))
                cy = y + PAD
                for block in blocks:
                    if block['entry'] is not None:
                        bp = [kit.label(t, x + PAD, cy + MAIN + MAIN_LINE * j, MAIN) for j, t in enumerate(block['main']) if t]
                        c = cy + MAIN_LINE * len(block['main'])
                        if block['diff']:
                            bp.append(kit.label(block['diff'], x + PAD, c + MAIN, MAIN, {'font-weight': 600}))
                            c += MAIN_LINE
                        bp += [kit.label(t, x + PAD, c + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.7}) for j, t in enumerate(block['details'])]
                        entry_items.append(kit.item(block['entry']['key'], kit.bounds(x, cy, COL_W, block['height']), bp))
                    cy += block['height'] + BLOCK_GAP
            y += height + ROW_GAP
            bottom = y - ROW_GAP
        y += GROUP_GAP - ROW_GAP
    text = caption(result['scenarios'], result['assumptions'], result['measures'])
    wide = kit.estimate(text, 13) + 16
    end = [kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                    [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})])]
    return head_items + marks + entry_items + end + kit.note_items(view, document, right + 24, top), None
