##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The house of quality, ``qfd.house@1`` (``rendering-qfd.md``, ``qfdHouse`` in ``graph-profiles.ts``, the links, the importance and the checks in ``profiles/src/qfd.ts``,
the rules in ``QFD-RULES.md``).

One matrix: the needs are the rows (each with a weight), the characteristics the columns (one common width, so that the roof cells are squares turned on a corner), the cell
where they meet shows the number written on the need, the roof above the columns shows the correlated pairs and the bottom row gives the importance of each
characteristic. It records what was written: nothing is ranked or judged and every text is drawn."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_kit_quality as kit
from . import proc_shared_lii as s

LEFT, TOP, PAD, TITLE, TITLE_LINE, SMALL, SMALL_LINE = 32.0, 64.0, 6.0, 13.0, 17.0, 11.0, 14.0
MIN_ROW, FOOT, GLYPH_BAND, MIN_COL, SYMBOL, SYMBOL_GAP, BLOCK_GAP = 40.0, 36.0, 22.0, 72.0, 18.0, 6.0, 12.0
INK, LINE, PALE = '#1e293b', '#94a3b8', '#cbd5e1'
NUMBER = re.compile(r'^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?$')
DIRECTIONS = ('up', 'down', 'target', '')


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def number(value: float) -> str:
    """A displayed number: at most 4 decimals, trailing zeros removed, never "-0" (``qfdNumber``)."""
    rounded = float('%.4f' % value) or 0.0
    return kit.number_text(rounded) or '0'


def caption(needs: int, chars: int) -> str:
    return '%d need%s, %d characteristic%s' % (needs, '' if needs == 1 else 's', chars, '' if chars == 1 else 's')


def band(value: float) -> int:
    """The ring style of a strength: 1 an open circle, 3 a double ring, 9 a filled circle; any other number has none."""
    return 1 if value == 1 else 3 if value == 3 else 9 if value == 9 else 0


def _issue(code: str, message: str, key: str | None = None, flag: str | None = None) -> dict[str, Any]:
    return {'code': code, 'severity': 'error' if flag == 'error' else 'warning', 'message': message, 'target': key or 'view', **({'incomplete': True} if flag == 'incomplete' else {})}


def _weight(value: Any) -> tuple[float | None, str, str]:
    """(valid weight or None, the text as written when present but not valid, the kind of problem: '', 'missing' or 'wrong')."""
    if value is None:
        return None, '', 'missing'
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0:
        return float(value), '', ''
    return None, value if isinstance(value, str) else ('true' if value is True else 'false' if value is False else (kit.number_text(value) or str(value))), 'wrong'


def _shown(value: Any) -> str:
    return value if isinstance(value, str) else ('true' if value is True else 'false' if value is False else (kit.number_text(value) or str(value)))


def analyse(items: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]], strengths: Any = None) -> dict[str, Any]:
    """``computeQfd``: the needs, characteristics, roof, skipped correlations, objects out of the house and the diagnostics."""
    issues: list[dict[str, Any]] = []
    add = lambda code, message, key=None, flag=None: issues.append(_issue(code, message, key, flag))
    kinds = [clean(n.get('kind')) for n in items]
    titles = {n['key']: clean(n['title']) for n in items}
    unplaced: list[dict[str, str]] = []
    for n, kind in zip(items, kinds):
        if kind not in ('need', 'characteristic'):
            unplaced.append({'key': n['key'], 'title': clean(n['title']), 'kind': kind})
            if kind:
                add('DDN-QFD-KIND', 'The kind "%s" is not need or characteristic: this object is not part of the house' % kind, n['key'], 'error')
            else:
                add('DDN-QFD-KIND', 'This object has no kind: set x_qfd.kind to need or characteristic', n['key'], 'incomplete')
    seen: set[str] = set()

    def dup(n: Mapping[str, Any], what: str) -> None:
        t = clean(n['title']).lower()
        if t:
            ident = what + '\0' + t
            if ident in seen:
                add('DDN-QFD-DUPLICATE', 'Two %ss have the title "%s"' % (what, clean(n['title'])), n['key'])
            else:
                seen.add(ident)
    cols = [n for n, k in zip(items, kinds) if k == 'characteristic']
    index: dict[str, int] = {}
    for c, n in enumerate(cols):
        dup(n, 'characteristic')
        index.setdefault(clean(n['title']).lower(), c)
    needs: list[dict[str, Any]] = []
    for n in (n for n, k in zip(items, kinds) if k == 'need'):
        dup(n, 'need')
        weight, written, problem = _weight(n.get('weight'))
        if problem == 'missing':
            add('DDN-QFD-WEIGHT', 'This need has no weight: set x_qfd.weight (it adds nothing to the importance)', n['key'], 'incomplete')
        elif problem:
            v = n.get('weight')
            add('DDN-QFD-WEIGHT', 'The weight must be a finite number that is not negative, and %s is not one (it adds nothing to the importance)'
                % (_shown(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else '"%s"' % _shown(v)), n['key'], 'error')
        cells: list[float | None] = [None] * len(cols)
        not_read: list[str] = []
        off_house: list[str] = []
        repeated: list[str] = []
        text = clean(n.get('links'))
        for raw in (text.split(',') if text else []):
            part = raw.strip()
            colon = part.rfind(':')
            title, num = part[:colon].strip(), part[colon + 1:].strip()
            if not part:
                continue
            value = None
            if colon >= 1 and title and NUMBER.match(num):
                try:
                    value = float(num)
                except ValueError:
                    value = None
            if value is None or not math.isfinite(value) or not value >= 0:
                not_read.append(part)
                continue
            at = index.get(title.lower())
            if at is None:
                off_house.append(part)
            elif cells[at] is not None:
                repeated.append(part)
            else:
                cells[at] = value
        if not_read:
            add('DDN-QFD-LINKS', 'Links must read Title:number with a finite number that is not negative; not read: %s' % '; '.join(not_read), n['key'], 'error')
        if off_house:
            add('DDN-QFD-LINKS', 'These links name no characteristic of the house: %s' % '; '.join(off_house), n['key'], 'error')
        if repeated:
            add('DDN-QFD-DUPLICATE', 'A characteristic is named twice; the first number is used: %s' % '; '.join(repeated), n['key'])
        needs.append({'key': n['key'], 'title': clean(n['title']), 'note': clean(n.get('note')), 'weight': weight, 'written': written, 'cells': cells,
                      'not_read': not_read, 'off_house': off_house, 'repeated': repeated})
    chars: list[dict[str, Any]] = []
    for c, n in enumerate(cols):
        d = clean(n.get('direction'))
        ok = d in DIRECTIONS
        if not ok:
            add('DDN-QFD-DIRECTION', 'The direction "%s" is not up, down or target' % d, n['key'], 'error')
        total = 0.0
        for need in needs:
            if need['weight'] is not None and need['cells'][c] is not None:
                total += need['weight'] * need['cells'][c]
        chars.append({'key': n['key'], 'title': clean(n['title']), 'unit': clean(n.get('unit')), 'note': clean(n.get('note')), 'direction': d if ok else '',
                      'bad_direction': '' if ok else d, 'importance': float('%.12g' % total)})
    roof: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    pairs: set[str] = set()
    at = {n['key']: c for c, n in enumerate(cols)}
    for link in links:
        word = clean(link.get('correlation'))
        a, b = at.get(link['from']), at.get(link['to'])

        def skip(why: str, flag: str) -> None:
            add('DDN-QFD-CORRELATION', why, link['key'], flag)
            skipped.append({'key': link['key'], 'a': titles.get(link['from'], ''), 'b': titles.get(link['to'], ''), 'word': word, 'why': why})
        if link['from'] == link['to']:
            skip('A characteristic cannot be correlated with itself', 'error')
        elif a is None or b is None:
            skip('A correlation must join two characteristics', 'error')
        elif not word:
            skip('This correlation has no word: set x_qfd.correlation to positive or negative (it is not drawn)', 'incomplete')
        elif word not in ('positive', 'negative'):
            skip('The correlation "%s" is not positive or negative' % word, 'error')
        else:
            ident = '%d:%d' % (min(a, b), max(a, b))
            if ident in pairs:
                add('DDN-QFD-DUPLICATE', 'The same two characteristics are correlated twice; the first is kept', link['key'])
            else:
                pairs.add(ident)
                roof.append({'key': link['key'], 'i': min(a, b), 'j': max(a, b), 'sign': '+' if word == 'positive' else '-'})
    if not needs:
        add('DDN-QFD-EMPTY', 'This house has no need: add an object with x_qfd.kind need')
    if not cols:
        add('DDN-QFD-EMPTY', 'This house has no characteristic: add an object with x_qfd.kind characteristic')
    if not clean(strengths):
        add('DDN-QFD-STRENGTHS', 'No qfd_strengths text: write the strength symbols and their numbers, for example "blank 0, weak 1, medium 3, strong 9"', None, 'incomplete')
    return {'needs': needs, 'chars': chars, 'roof': roof, 'skipped': skipped, 'unplaced': unplaced, 'issues': issues}


def _note_card(record: parse.Record, appearance: Mapping[str, Any], view: parse.Record, x: float, y: float) -> dict[str, Any]:
    """The plain card the reference's generic layout gives a note (a rectangle with the type column reserved, 38 wide with its gap), cut like a card: lines wrapped to the
    width less 82, a declared size cuts a line to an ellipsis and marks the overflow with a 24 by 18 patch and an ellipsis at the bottom right corner."""
    from . import scene as host
    from .card import ELLIPSIS, STATUS_FILL, STATUS_OTHER, cut_lines, _measure, _words
    spec = host._card_spec(record, appearance, view.props, None)
    title = record.props.get('title')
    text = str(title) if isinstance(title, str) else record.id
    size = float(spec.size)
    measure = _measure(spec.font, size, 600)
    role = 38.0
    declared_w = spec.width is not None
    if declared_w:
        width = float(spec.width)
    else:
        width = max(248.0, min(360.0, max((measure(r) for r in text.split('\n')), default=0.0) + role + 48))
        width = max(width, max((measure(w) for w in _words(text)), default=0.0) + role + 48)
        width = min(spec.widest, max(width, spec.min_width))
    fixed = declared_w or width >= spec.widest
    declared_h = spec.height
    room = min(spec.tallest, declared_h or spec.tallest) - (38 if spec.show_type else 22)
    lines, dropped, _cut = cut_lines(text, max(20.0, width - role - 44), measure, max(1, min(64, math.floor(room / (size * 1.25)))), fixed)
    header = max(48.0, 18 + len(lines) * size * 1.25)
    height = min(spec.tallest, float(declared_h) if declared_h is not None else max(max(60.0, header + 8), spec.min_height))
    stroke = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [kit.box(x, y, width, height, spec.fill, stroke, spec.outline_width)]
    for i, line in enumerate(lines):
        prims.append(kit.label(line, x + 14 + role, y + 18 + 0.8 * size + 1.25 * size * i, size, {'font-weight': 600}))
        prims[-1]['runs'][0]['style']['fill'] = spec.text_colour
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if dropped or header > height:
        prims.append(kit.box(x + width - 26, y + height - 20, 24, 18, spec.fill, 'none', 0))
        prims.append(kit.label(ELLIPSIS, x + width - 23, y + height - 7, 14))
        prims[-1]['runs'][0]['style']['fill'] = spec.text_colour
    return {'height': height, 'primitives': prims, 'x': x, 'y': y}


def _moved(prim: dict[str, Any], dx: float, dy: float) -> dict[str, Any]:
    if prim['kind'] == 'text':
        return {**prim, 'runs': [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in prim['runs']]}
    if prim['kind'] in ('rect', 'ellipse'):
        return {**prim, 'bounds': {**prim['bounds'], 'x': prim['bounds']['x'] + dx, 'y': prim['bounds']['y'] + dy}}
    return prim


def _notes(view: parse.Record, elements: Sequence[parse.Record], x: float, top: float) -> list[dict[str, Any]]:
    """The notes stand at ``x`` from ``top`` down, 220 wide and 20 apart; each keeps its card (drawn at its place in the generic grid of the view) moved to that place."""
    from . import scene as host
    if not any(r.role == 'note' for r in elements):
        return []
    selection = view.props.get('selection')
    include = selection.get('include') if isinstance(selection, Mapping) else None
    order = [i.get('id') for i in (include.get('items') if isinstance(include, Mapping) else None) or [] if isinstance(i, Mapping)]
    by_id = {r.id: r for r in elements}
    chosen = [by_id[i] for i in order if i in by_id] if order else elements
    appearance = {u['target']: u['props'] for u in view.uses}
    settings = host._layout_settings(view.props, str(view.props.get('profile') or view.role))
    columns = max(1, settings.columns)
    out: list[dict[str, Any]] = []
    y = top
    for index, record in enumerate(chosen):
        if record.role != 'note':
            continue
        card = _note_card(record, appearance.get(record.id, {}), view, 32.0 + (index % columns) * (kit.CELL_W + settings.gap), 64.0 + (index // columns) * (kit.CELL_H + settings.row_gap))
        height = card['height'] or 80
        dx, dy = x - card['x'], y - card['y']
        out.append(kit.item(record.id, kit.bounds(x, y, 220.0, height), [_moved(q, dx, dy) for q in card['primitives']]))
        y += height + 20
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    if not elements:
        return None
    objects = [r for r in elements if r.role == 'object']
    by_id = {o.id: o for o in objects}
    ends = [(r, by_id[r.endpoints[0]], by_id[r.endpoints[1]]) for r in relation_records
            if len(r.endpoints) >= 2 and r.endpoints[0] in by_id and r.endpoints[1] in by_id]
    setting = lambda r: kit.section(r.props, 'x_qfd')
    strengths_option = kit.option(view, 'qfd_strengths')
    result = analyse([{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'weight': setting(o).get('weight'), 'unit': setting(o).get('unit'),
                       'direction': setting(o).get('direction'), 'note': setting(o).get('note'), 'links': setting(o).get('links')} for o in objects],
                     [{'key': r.id, 'from': a.id, 'to': z.id, 'correlation': setting(r).get('correlation')} for r, a, z in ends], strengths_option)
    diagnostics.extend(result['issues'])
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    sym = theme.ink if theme is not None and theme.dark else INK
    est = kit.estimate
    wrap = kit.wrap
    words = lambda t: t.split()
    widest = lambda t, size: max([0.0] + [est(w, size) for w in words(t)])
    needs, chars = result['needs'], result['chars']
    c = len(chars)
    weight_text = lambda n: number(n['weight']) if n['weight'] is not None else n['written']

    def cell_width(v: float | None) -> float:
        if v is None:
            return 0.0
        return SYMBOL + SYMBOL_GAP + math.ceil(est(number(v), SMALL)) if band(v) else float(math.ceil(est(number(v), TITLE)))
    need_w = 180.0
    for n in needs:
        need_w = max(need_w, math.ceil(widest(n['title'], TITLE)) + 2 * PAD, math.ceil(widest(n['note'], SMALL)) + 2 * PAD)
    weight_w = max([64.0, math.ceil(est('Weight', SMALL)) + 2 * PAD] + [math.ceil(est(weight_text(n), TITLE)) + 2 * PAD for n in needs])
    col_w = MIN_COL
    for ch in chars:
        col_w = max(col_w, math.ceil(max(widest(ch['title'], SMALL), widest(ch['unit'], SMALL), widest(ch['note'], SMALL), est(number(ch['importance']), TITLE))) + 2 * PAD)
    for n in needs:
        for v in n['cells']:
            col_w = max(col_w, cell_width(v) + 2 * PAD)
    table_w = need_w + weight_w + c * col_w
    left, top = LEFT, TOP
    x0 = left + need_w + weight_w
    head_lines = [{'title': wrap(ch['title'], col_w - 2 * PAD, SMALL), 'unit': wrap(ch['unit'], col_w - 2 * PAD, SMALL) if ch['unit'] else [],
                   'note': wrap(ch['note'], col_w - 2 * PAD, SMALL) if ch['note'] else []} for ch in chars]
    head_h = PAD + GLYPH_BAND + SMALL_LINE * max([1] + [len(h['title']) + len(h['unit']) + len(h['note']) for h in head_lines]) + PAD
    need_lines = [{'title': wrap(n['title'], need_w - 2 * PAD, TITLE), 'note': wrap(n['note'], need_w - 2 * PAD, SMALL) if n['note'] else []} for n in needs]
    heights = [max(MIN_ROW, 2 * PAD + TITLE_LINE * len(nl['title']) + SMALL_LINE * len(nl['note'])) for nl in need_lines]
    roof_h = c * col_w / 2 if result['roof'] else 0.0
    base = top + roof_h
    head_top = base
    centre = lambda i: x0 + (i + .5) * col_w
    fmt = kit.fmt
    out: list[dict[str, Any]] = []
    if roof_h:
        prims = [kit.polygon([(x0 + c * col_w / 2, top), (x0, base), (x0 + c * col_w, base)], '#f8fafc', PALE, 1)]
        d = ''
        for k in range(1, c):
            t, u = (c - k) * col_w / 2, k * col_w / 2
            d += 'M%s,%sL%s,%sM%s,%sL%s,%s' % (fmt(x0 + k * col_w), fmt(base), fmt(x0 + k * col_w + t), fmt(base - t), fmt(x0 + k * col_w), fmt(base), fmt(x0 + k * col_w - u), fmt(base - u))
        if d:
            prims.append(kit.path(d, 'none', PALE, 1))
        out.append(kit.item('view', kit.bounds(x0, top, c * col_w, roof_h), prims))
        for r in result['roof']:
            cx, cy = (centre(r['i']) + centre(r['j'])) / 2, base - (r['j'] - r['i']) * col_w / 2
            sign = ('M%s,%sL%s,%sM%s,%sL%s,%s' % (fmt(cx - 6), fmt(cy), fmt(cx + 6), fmt(cy), fmt(cx), fmt(cy - 6), fmt(cx), fmt(cy + 6)) if r['sign'] == '+'
                    else 'M%s,%sL%s,%s' % (fmt(cx - 6), fmt(cy), fmt(cx + 6), fmt(cy)))
            out.append(kit.item(r['key'], kit.bounds(cx - col_w / 2, cy - col_w / 2, col_w, col_w), [kit.path(sign, 'none', sym, 2.5)], 'relations'))
    plain = lambda x, y, w, h, fill='#ffffff': kit.rounded(x, y, w, h, fill, PALE, 4, 1)
    bold = {'font-weight': 700}
    head = [plain(left, head_top, need_w, head_h, '#f1f5f9'), kit.label('Need', left + PAD, head_top + PAD + GLYPH_BAND + SMALL, SMALL, bold),
            plain(left + need_w, head_top, weight_w, head_h, '#f1f5f9'),
            kit.label('Weight', left + need_w + weight_w / 2, head_top + PAD + GLYPH_BAND + SMALL, SMALL, {'font-weight': 700, 'text-anchor': 'middle'})]
    out.append(kit.item('view', kit.bounds(left, head_top, need_w + weight_w, head_h), head))
    for k, ch in enumerate(chars):
        x = x0 + k * col_w
        cx = x + col_w / 2
        gy = head_top + PAD + GLYPH_BAND / 2
        p = [plain(x, head_top, col_w, head_h, '#f1f5f9')]
        if ch['direction'] == 'up':
            p.append(kit.path('M%s,%sL%s,%sM%s,%sL%s,%sL%s,%s' % (fmt(cx), fmt(gy + 7), fmt(cx), fmt(gy - 7), fmt(cx - 4), fmt(gy - 3), fmt(cx), fmt(gy - 7), fmt(cx + 4), fmt(gy - 3)), 'none', sym, 2))
        elif ch['direction'] == 'down':
            p.append(kit.path('M%s,%sL%s,%sM%s,%sL%s,%sL%s,%s' % (fmt(cx), fmt(gy - 7), fmt(cx), fmt(gy + 7), fmt(cx - 4), fmt(gy + 3), fmt(cx), fmt(gy + 7), fmt(cx + 4), fmt(gy + 3)), 'none', sym, 2))
        elif ch['direction'] == 'target':
            p.append(kit.oval(cx - 6, gy - 6, 12, 12, 'none', sym, 2))
        n = 0
        for lines, extra in ((head_lines[k]['title'], bold), (head_lines[k]['unit'], {'opacity': 0.75}), (head_lines[k]['note'], {'opacity': 0.75})):
            for line in lines:
                if line:
                    p.append(kit.label(line, cx, head_top + PAD + GLYPH_BAND + SMALL + SMALL_LINE * n, SMALL, {'text-anchor': 'middle', **extra}))
                n += 1
        out.append(kit.item(ch['key'], kit.bounds(x, head_top, col_w, head_h), p))
    ry = head_top + head_h
    for i, nd in enumerate(needs):
        height = heights[i]
        p = [plain(left, ry, need_w, height)]
        nl = need_lines[i]
        for j, line in enumerate(nl['title']):
            if line:
                p.append(kit.label(line, left + PAD, ry + PAD + TITLE + TITLE_LINE * j, TITLE))
        for j, line in enumerate(nl['note']):
            p.append(kit.label(line, left + PAD, ry + PAD + TITLE_LINE * len(nl['title']) + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.75}))
        p.append(plain(left + need_w, ry, weight_w, height, '#f1f5f9'))
        if weight_text(nd):
            p.append(kit.label(weight_text(nd), left + need_w + weight_w / 2, ry + height / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700}))
        for k in range(c):
            v = nd['cells'][k]
            x = x0 + k * col_w
            cy = ry + height / 2
            p.append(plain(x, ry, col_w, height))
            if v is None:
                continue
            b, num = band(v), number(v)
            if not b:
                p.append(kit.label(num, x + col_w / 2, cy + TITLE / 3, TITLE, {'text-anchor': 'middle'}))
                continue
            sx = x + (col_w - cell_width(v)) / 2
            scx = sx + SYMBOL / 2
            r = SYMBOL / 2 - 1
            if b == 9:
                p.append(kit.oval(scx - r / 2, cy - r / 2, r, r, 'none', sym, r))
            else:
                p.append(kit.oval(scx - r, cy - r, 2 * r, 2 * r, 'none', sym, 1.5))
                if b == 3:
                    p.append(kit.oval(scx - r / 2, cy - r / 2, r, r, 'none', sym, 1.5))
            p.append(kit.label(num, sx + SYMBOL + SYMBOL_GAP, cy + SMALL / 3, SMALL))
        out.append(kit.item(nd['key'], kit.bounds(left, ry, table_w, height), p))
        ry += height
    foot = [plain(left, ry, need_w + weight_w, FOOT, '#f1f5f9'), kit.label('Importance', left + PAD, ry + FOOT / 2 + TITLE / 3, TITLE, {'font-weight': 600})]
    for k, ch in enumerate(chars):
        foot.append(plain(x0 + k * col_w, ry, col_w, FOOT, '#f1f5f9'))
        foot.append(kit.label(number(ch['importance']), x0 + k * col_w + col_w / 2, ry + FOOT / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700}))
    out.append(kit.item('view', kit.bounds(left, ry, table_w, FOOT), foot))
    table_bottom = ry + FOOT
    limit = max(table_w, 360.0)
    strengths = clean(strengths_option)
    key_lines = ((wrap('Strengths: ' + strengths, limit, SMALL) if strengths else [])
                 + wrap('Rings: 1 open circle, 3 double ring, 9 filled circle; any other number is shown as the number alone.', limit, SMALL)
                 + wrap('Importance = the sum over the needs of (weight x the number in the cell).', limit, SMALL))
    name = lambda t: t or '-'
    extra: list[str] = []
    for u in result['unplaced']:
        extra += wrap('Not in the house, %s: kind %s' % (name(u['title']), u['kind'] or 'missing'), limit, SMALL)
    for nd in needs:
        if nd['not_read']:
            extra += wrap('Not read, %s: %s' % (name(nd['title']), '; '.join(nd['not_read'])), limit, SMALL)
        if nd['off_house']:
            extra += wrap('No such characteristic, %s: %s' % (name(nd['title']), '; '.join(nd['off_house'])), limit, SMALL)
        if nd['repeated']:
            extra += wrap('Named twice, %s: %s' % (name(nd['title']), '; '.join(nd['repeated'])), limit, SMALL)
    for ch in chars:
        if ch['bad_direction']:
            extra += wrap('Direction not read, %s: %s' % (name(ch['title']), ch['bad_direction']), limit, SMALL)
    for sk in result['skipped']:
        extra += wrap('Correlation not drawn, %s and %s: %s' % (name(sk['a']), name(sk['b']), sk['word'] or 'no word'), limit, SMALL)

    def block(lines: Sequence[str], y: float) -> float:
        out.append(kit.item('view', kit.bounds(left, y, limit, SMALL_LINE * len(lines)),
                            [kit.label(t, left, y + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}) for j, t in enumerate(lines)]))
        return y + SMALL_LINE * len(lines)
    bottom = block(key_lines, table_bottom + BLOCK_GAP)
    if extra:
        bottom = block(extra, bottom + BLOCK_GAP)
    right = left + max(table_w, limit)
    text = caption(len(needs), c)
    wide = est(text, 13) + 16
    out.append(kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                        [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})]))
    return out + _notes(view, elements, right + 24, top), None
