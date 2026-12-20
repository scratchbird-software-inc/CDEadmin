##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Kano model records, ``kano.model@1`` (``rendering-kano.md``, ``kanoModel`` in ``graph-profiles.ts``, the table, categories, counts and checks in ``profiles/src/kano.ts``,
the rules in ``KANO-RULES.md``).

At the top the author's classification table (``kano_table``) as a 5 x 5 grid, then a key of the six category colours, then one panel for each feature (name, note, a
stacked bar of the six counts on one scale, the counts as text, the number of responses, the most common category and the who/note list). The category of a response is only
looked up in the author's table; nothing infers a preference, recommends what to build or applies a threshold. Every authored text is drawn."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

ANSWERS = ('like', 'expect', 'neutral', 'tolerate', 'dislike')
CATEGORIES = ('attractive', 'one-dimensional', 'must-be', 'indifferent', 'reverse', 'questionable')
LEFT, TOP, PAD, CELL_PAD, TITLE, TITLE_LINE, SMALL, SMALL_LINE = 32.0, 64.0, 8.0, 6.0, 13.0, 17.0, 11.0, 14.0
BLOCK_GAP, COL_GAP, NAME_MIN, BAR_W, BAR_H, MIN_SEG, HEAD_H, ROW_H, MIN_COL, SWATCH, INFO_MIN = 16.0, 16.0, 180.0, 360.0, 24.0, 24.0, 40.0, 28.0, 64.0, 12.0, 96.0
INK, LINE, PALE = '#1e293b', '#94a3b8', '#cbd5e1'
STRONG = ('#15803d', '#1d4ed8', '#b91c1c', '#64748b', '#a16207', '#7e22ce')
TINT = ('#dcfce7', '#eff6ff', '#fef2f2', '#f1f5f9', '#fef3c7', '#f5f3ff')


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def same(text: str) -> str:
    return ' '.join(text.strip().lower().split())


def parse_table(value: Any) -> dict[str, Any]:
    """``kanoParseTable``: the cells written (the first category wins), the parts that do not read and the parts that write a cell again with another category."""
    text = clean(value)
    cells: dict[str, str] = {}
    bad: list[str] = []
    repeated: list[str] = []
    for raw in text.split(','):
        part = raw.strip()
        if not part:
            continue
        eq = part.rfind('=')
        pair = [w.strip() for w in part[:eq].split('/')] if eq >= 0 else []
        category = part[eq + 1:].strip()
        if eq <= 0 or len(pair) != 2 or pair[0] not in ANSWERS or pair[1] not in ANSWERS or category not in CATEGORIES:
            bad.append(part)
            continue
        at = '/'.join(pair)
        had = cells.get(at)
        if had is None:
            cells[at] = category
        elif had != category:
            repeated.append(part)
    return {'cells': cells, 'bad': bad, 'repeated': repeated, 'written': text != ''}


def caption(features: int, responses: int) -> str:
    return '%d %s, %d %s' % (features, 'feature' if features == 1 else 'features', responses, 'response' if responses == 1 else 'responses')


def analyse(features_in: Sequence[Mapping[str, Any]], objects_in: Sequence[Mapping[str, Any]], table_in: Any = None) -> dict[str, Any]:
    """``computeKano``. Features carry ``key``, ``title``, ``kind``, ``note``, ``members``; objects ``key``, ``title``, ``kind``, ``functional``, ``dysfunctional``, ``who``, ``note``, ``members``."""
    issues: list[dict[str, Any]] = []
    table = parse_table(table_in)

    def add(code: str, message: str, key: str | None = None, error: bool = False, incomplete: bool = False) -> None:
        issues.append({'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key if key is not None else 'view',
                       **({'incomplete': True} if incomplete else {})})
    if not table['written']:
        add('DDN-KANO-TABLE', 'No kano_table is written', None, False, True)
    if table['bad']:
        add('DDN-KANO-TABLE', 'A kano_table part must read functional/dysfunctional=category with the fixed answer and category words', None, True)
    if table['repeated']:
        add('DDN-KANO-TABLE', 'A kano_table cell is written twice with different categories', None, True)
    feature_keys = {f['key'] for f in features_in}
    object_keys = {o['key'] for o in objects_in}
    by_key = {o['key']: o for o in objects_in}
    for f in features_in:
        kind = clean(f.get('kind'))
        if kind and kind != 'feature':
            add('DDN-KANO-KIND', 'The kind of a feature must be feature', f['key'], True)
    other: list[dict[str, str]] = []
    not_response: set[str] = set()
    for o in objects_in:
        kind = clean(o.get('kind'))
        if kind and kind != 'response':
            add('DDN-KANO-KIND', 'The kind of an object must be response', o['key'], True)
            other.append({'title': clean(o.get('title')), 'kind': kind})
            not_response.add(o['key'])
    flagged: set[str] = set()

    def flag(key: str, message: str) -> None:
        if key not in flagged:
            flagged.add(key)
            add('DDN-KANO-OUTSIDE', message, key, True)
    for f in features_in:
        for m in f['members']:
            if m in feature_keys:
                flag(m, 'A feature cannot be inside a feature')
    for o in objects_in:
        for m in o.get('members') or []:
            if m in feature_keys or m in object_keys:
                flag(m, 'Nothing can be inside a response')
    holder: dict[str, str] = {}
    for f in features_in:
        for m in f['members']:
            if m in object_keys and m not in holder:
                holder[m] = f['key']

    def response(o: Mapping[str, Any]) -> dict[str, Any]:
        fn, dn = clean(o.get('functional')), clean(o.get('dysfunctional'))
        ok_f, ok_d = fn in ANSWERS, dn in ANSWERS
        if not ok_f or not ok_d:
            add('DDN-KANO-ANSWER', 'A response needs a functional and a dysfunctional answer, each one of %s' % ', '.join(ANSWERS), o['key'], True)
        category = table['cells'].get(fn + '/' + dn) if ok_f and ok_d else None
        if ok_f and ok_d and table['written'] and category is None:
            add('DDN-KANO-CELL', 'The pair %s/%s is not in the kano_table' % (fn, dn), o['key'], True)
        return {'key': o['key'], 'title': clean(o.get('title')), 'who': clean(o.get('who')), 'note': clean(o.get('note')), 'functional': fn, 'dysfunctional': dn, 'category': category}
    titles: set[str] = set()
    features: list[dict[str, Any]] = []
    for f in features_in:
        title = clean(f.get('title'))
        ident = same(title)
        if ident:
            if ident in titles:
                add('DDN-KANO-DUPLICATE', 'Two features have the same title: %s' % title, f['key'])
            else:
                titles.add(ident)
        responses = [response(by_key[m]) for m in f['members'] if m in object_keys and m not in not_response and holder.get(m) == f['key']]
        counts = [sum(1 for r in responses if r['category'] == c) for c in CATEGORIES]
        top = max(counts)
        winners = sum(1 for c in counts if c == top)
        if not responses:
            add('DDN-KANO-EMPTY', 'This feature has no response', f['key'])
        most = 'no responses' if not responses else 'most common: none' if top == 0 else 'most common: ' + CATEGORIES[counts.index(top)] if winners == 1 else 'most common: tie'
        kind = clean(f.get('kind'))
        features.append({'key': f['key'], 'title': title, 'note': clean(f.get('note')), 'bad_kind': kind if kind and kind != 'feature' else '', 'responses': responses, 'counts': counts, 'most': most})
    outside = []
    for o in objects_in:
        if o['key'] not in holder and o['key'] not in not_response:
            flag(o['key'], 'A response must stand inside a feature')
            outside.append(response(o))
    if not features:
        add('DDN-KANO-EMPTY', 'No feature is written')
    return {'table': table, 'features': features, 'outside': outside, 'other': other, 'issues': issues}


def _wrap(text: str, limit: float, size: float) -> list[str]:
    return kit.wrap(text, limit, size)


def _widest(text: str, size: float) -> float:
    return max([0.0] + [kit.estimate(w, size) for w in text.split()])


def _label(value: str, x: float, y: float, size: float, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    out = kit.label(value, x, y, size, extra)
    return out


def _note_card(record: parse.Record, appearance: Mapping[str, Any], view: parse.Record, x: float, y: float) -> dict[str, Any]:
    """The plain card of a note at the cell it takes in the generic grid (a copy of ``kit._note_card`` that also keeps the card chapter's overflow rule: a fixed height keeps
    the lines that fit, the last one ends in an ellipsis, and a mask with an ellipsis stands in the corner)."""
    from . import fonts, scene as host
    from .card import ELLIPSIS, STATUS_FILL, STATUS_OTHER, cut_lines, _words
    title = record.props.get('title')
    spec = host._card_spec(record, appearance, view.props, None)
    text = str(title) if isinstance(title, str) else record.id
    size = float(spec.size)
    measure = lambda t: fonts.text_width(t, spec.font, size, 600)
    role_width = kit.NOTE_TYPE_COLUMN + 12
    width = max(248.0, min(360.0, measure(text) + role_width + 48))
    width = max(width, max((measure(w) for w in _words(text)), default=0.0) + role_width + 48)
    if spec.width is not None:
        width = float(spec.width)
    offset = 14 + kit.NOTE_TYPE_COLUMN + 12
    title_width = max(20.0, width - role_width - 44)             # the card chapter's width of a title without a typed column (not ``width - 14 - offset``)
    room = min(spec.tallest, spec.height if spec.height is not None else spec.tallest) - 38
    max_lines = max(1, min(64, math.floor(room / (size * 1.25))))
    lines, dropped, _cut = cut_lines(text, title_width, measure, max_lines, width >= spec.widest or spec.width is not None)
    if dropped and lines and lines[-1].endswith(ELLIPSIS):        # the reference keeps the space before the closing ellipsis of a line that was cut for the height
        cut = cut_lines(text, title_width, measure, 64, False)[0][len(lines) - 1]
        while len(cut) > 1 and measure(cut + ELLIPSIS) > title_width:
            cut = cut[:-1]
        lines[-1] = cut + ELLIPSIS
    header = 18 + len(lines) * size * 1.25
    height = float(spec.height) if spec.height is not None else max(60.0, header + 8)
    stroke = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [kit.box(x, y, width, height, spec.fill, stroke, spec.outline_width)]
    for i, line in enumerate(lines):
        prims.append(kit.label(line, x + offset, y + 18 + 0.8 * size + 1.25 * size * i, size, {'font-weight': 600}))
        prims[-1]['runs'][0]['style']['fill'] = spec.text_colour
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if dropped or header > height:
        prims.append({'kind': 'rect', 'bounds': {'x': x + width - 26, 'y': y + height - 20, 'width': 24, 'height': 18}, 'paint': {'fill': spec.fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': ELLIPSIS, 'x': x + width - 23, 'y': y + height - 7, 'fontKey': spec.font,
                                                'style': {'font-size': 14, 'fill': spec.text_colour}}]})
    return kit.item(record.id, kit.bounds(x, y, width, height), prims)


def _notes(view: parse.Record, document: Mapping[str, Any], x: float, top: float) -> list[dict[str, Any]]:
    """The notes stand 24 right of the picture, 220 wide and 20 apart. The reference moves the note's own text, rectangles and ellipses by the difference between the place of
    its card in the generic grid and the place it takes here, so the primitives are moved too (other shapes are not)."""
    from . import scene as host
    elements, _links = kit.selected_records(view, document)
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
        cx = 32.0 + (index % columns) * (kit.CELL_W + settings.gap)
        cy = 64.0 + (index // columns) * (kit.CELL_H + settings.row_gap)
        card = _note_card(record, appearance.get(record.id, {}), view, cx, cy)
        height = card['bounds']['height'] or 80
        dx, dy = x - cx, y - cy

        def moved(q: dict[str, Any]) -> dict[str, Any]:
            if q['kind'] == 'text':
                return {**q, 'runs': [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in q['runs']]}
            if q['kind'] in ('rect', 'ellipse'):
                b = q['bounds']
                return {**q, 'bounds': {**b, 'x': b['x'] + dx, 'y': b['y'] + dy}}
            return q
        out.append({**card, 'bounds': kit.bounds(x, y, 220.0, height), 'primitives': [moved(q) for q in card['primitives']]})
        y += height + 20
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _links = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    features_in = [r for r in elements if r.role == 'container']
    setting = lambda r: kit.section(r.props, 'x_kano')
    title_str = lambda r: r.props.get('title') if isinstance(r.props.get('title'), str) else ''
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': setting(c).get('kind'), 'note': setting(c).get('note'), 'members': kit.member_ids(c)} for c in features_in],
                     [{'key': n.id, 'title': title_str(n), 'kind': setting(n).get('kind'), 'functional': setting(n).get('functional'), 'dysfunctional': setting(n).get('dysfunctional'),
                       'who': setting(n).get('who'), 'note': setting(n).get('note'), 'members': kit.member_ids(n)} for n in objects], kit.option(view, 'kano_table'))
    diagnostics.extend(result['issues'])
    if not elements:
        return None
    features, table = result['features'], result['table']
    left, top = LEFT, TOP
    est = kit.estimate
    row_head_w = math.ceil(max([est('Dysfunctional', SMALL)] + [est(a, SMALL) for a in ANSWERS])) + 2 * CELL_PAD
    col_w = max(MIN_COL, math.ceil(max([est(c, SMALL) for c in CATEGORIES] + [est(a, SMALL) for a in ANSWERS])) + 2 * CELL_PAD)
    table_w, grid_h = row_head_w + 5 * col_w, HEAD_H + 5 * ROW_H
    counts_of = lambda f: ', '.join('%s %d' % (CATEGORIES[i], c) for i, c in enumerate(f['counts']))
    classified = lambda f: sum(f['counts'])
    max_n = max([0] + [len(f['responses']) for f in features])
    unit = BAR_W / max_n if max_n else 0.0

    def segments(f: Mapping[str, Any]) -> list[tuple[int, int, float, float]]:
        x, out = 0.0, []
        for i, c in enumerate(f['counts']):
            if not c:
                continue
            w = max(MIN_SEG, math.ceil(est(str(c), SMALL)) + 8, c * unit)
            out.append((i, c, x, w))
            x += w
        return out
    segs = [segments(f) for f in features]
    bar_len = [sum(s[3] for s in ss) for ss in segs]
    bar_area = max([BAR_W] + bar_len)
    name_w = max(NAME_MIN, math.ceil(max([0.0] + [max(_widest(f['title'], TITLE), _widest(f['note'], SMALL), _widest('Kind not read: ' + f['bad_kind'] if f['bad_kind'] else '', SMALL)) for f in features])))
    count_text = lambda n: '%d %s' % (n, 'response' if n == 1 else 'responses')
    unclassified = lambda f: len(f['responses']) - classified(f)
    info_lines = lambda f: [count_text(len(f['responses'])), f['most']] + (['not classified: %d' % unclassified(f)] if unclassified(f) else [])
    info_w = max(INFO_MIN, math.ceil(max([0.0] + [est(ln, SMALL if j == 2 else TITLE) for f in features for j, ln in enumerate(info_lines(f))])))
    panel_w = PAD + name_w + COL_GAP + bar_area + COL_GAP + info_w + PAD
    content_w = max(table_w, panel_w)
    text_limit = max(content_w, 360.0)
    cell_out: list[dict[str, Any]] = []
    panel_out: list[dict[str, Any]] = []
    # the heading
    title_lines = _wrap('Classification table', text_limit, TITLE)
    explain = ('Rows: the functional answer (how it feels if the feature is present). Columns: the dysfunctional answer (how it feels if the feature is absent).' if table['written']
               else 'No kano_table is written, so no cell is filled. Rows: the functional answer. Columns: the dysfunctional answer.')
    explain_lines = _wrap(explain, text_limit, SMALL)
    head_lines = title_lines + explain_lines
    nt = len(title_lines)
    head_h = TITLE_LINE * nt + SMALL_LINE * (len(head_lines) - nt)
    hp = [(_label(ln, left, top + TITLE + TITLE_LINE * j, TITLE, {'font-weight': 700}) if j < nt
           else _label(ln, left, top + TITLE_LINE * nt + SMALL + SMALL_LINE * (j - nt), SMALL, {'opacity': 0.8})) for j, ln in enumerate(head_lines)]
    cell_out.append(kit.item('view', kit.bounds(left, top, text_limit, head_h), hp))
    # the grid
    grid_top = top + head_h + 8
    gp: list[dict[str, Any]] = []
    cell = lambda x, y, w, h, fill: kit.rounded(x, y, w, h, fill, PALE, 4, 1)
    gp.append(cell(left, grid_top, row_head_w, HEAD_H, '#f1f5f9'))
    gp.append(_label('Dysfunctional', left + row_head_w - CELL_PAD, grid_top + CELL_PAD + SMALL, SMALL, {'font-weight': 700, 'text-anchor': 'end'}))
    gp.append(_label('Functional', left + CELL_PAD, grid_top + HEAD_H - CELL_PAD - 2, SMALL, {'font-weight': 700}))
    for c, a in enumerate(ANSWERS):
        gp.append(cell(left + row_head_w + c * col_w, grid_top, col_w, HEAD_H, '#f1f5f9'))
        gp.append(_label(a, left + row_head_w + c * col_w + col_w / 2, grid_top + HEAD_H / 2 + SMALL / 3, SMALL, {'font-weight': 700, 'text-anchor': 'middle'}))
    for r, fa in enumerate(ANSWERS):
        y = grid_top + HEAD_H + r * ROW_H
        gp.append(cell(left, y, row_head_w, ROW_H, '#f1f5f9'))
        gp.append(_label(fa, left + CELL_PAD, y + ROW_H / 2 + SMALL / 3, SMALL, {'font-weight': 700}))
        for c, da in enumerate(ANSWERS):
            category = table['cells'].get(fa + '/' + da)
            at = CATEGORIES.index(category) if category else -1
            x = left + row_head_w + c * col_w
            gp.append(cell(x, y, col_w, ROW_H, TINT[at] if at >= 0 else '#ffffff'))
            if at >= 0:
                gp.append(_label(category, x + col_w / 2, y + ROW_H / 2 + SMALL / 3, SMALL, {'text-anchor': 'middle'}))
    cell_out.append(kit.item('view', kit.bounds(left, grid_top, table_w, grid_h), gp))
    # the key
    key_top = grid_top + grid_h + BLOCK_GAP
    kp: list[dict[str, Any]] = []
    kx, ky = left + est('Bar colours, in this order:', SMALL) + 8, key_top
    kp.append(_label('Bar colours, in this order:', left, ky + SMALL, SMALL, {'opacity': 0.8}))
    for i, c in enumerate(CATEGORIES):
        w = SWATCH + 4 + est(c, SMALL)
        if kx + w > left + text_limit and kx > left:
            kx, ky = left, ky + SMALL_LINE + 4
        kp.append(kit.box(kx, ky + SMALL - SWATCH + 2, SWATCH, SWATCH, TINT[i], STRONG[i], 2))
        kp.append(_label(c, kx + SWATCH + 4, ky + SMALL, SMALL))
        kx += w + 14
    key_lines = _wrap('Each bar counts the responses of a feature in these categories, left to right; a category with no response is left out of the bar. '
                      'A segment is at least %d wide. All bars use one scale: the feature with the most responses is %d wide.' % (MIN_SEG, BAR_W), text_limit, SMALL)
    key_note_top = ky + SMALL_LINE + 6
    for j, ln in enumerate(key_lines):
        kp.append(_label(ln, left, key_note_top + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}))
    key_h = key_note_top + SMALL_LINE * len(key_lines) - key_top
    cell_out.append(kit.item('view', kit.bounds(left, key_top, text_limit, key_h), kp))
    # the panels
    y = key_top + key_h + BLOCK_GAP
    bottom = y - BLOCK_GAP
    for k, f in enumerate(features):
        name_lines = _wrap(f['title'], name_w, TITLE) if f['title'] else []
        note_lines = _wrap(f['note'], name_w, SMALL) if f['note'] else []
        kind_lines = _wrap('Kind not read: ' + f['bad_kind'], name_w, SMALL) if f['bad_kind'] else []
        left_h = TITLE_LINE * len(name_lines) + (4 if note_lines or kind_lines else 0) + SMALL_LINE * (len(note_lines) + len(kind_lines))
        count_lines = _wrap(counts_of(f), bar_area, SMALL)
        mid_h = BAR_H + 6 + SMALL_LINE * len(count_lines)
        info = info_lines(f)
        right_h = TITLE_LINE * min(2, len(info)) + (SMALL_LINE if len(info) > 2 else 0)
        top_h = max(left_h, mid_h, right_h, BAR_H)
        list_lines: list[str] = []
        for r in f['responses']:
            if r['category'] is None:
                list_lines += _wrap('Not classified, %s: %s/%s' % (r['who'] or r['title'] or 'a response', r['functional'] or '-', r['dysfunctional'] or '-'), panel_w - 2 * PAD, SMALL)
            text = ' - '.join(t for t in (r['title'], ': '.join(p for p in (r['who'], r['note']) if p)) if t)
            if text:
                list_lines += _wrap(text, panel_w - 2 * PAD, SMALL)
        panel_h = PAD + top_h + (8 + SMALL_LINE * len(list_lines) if list_lines else 0) + PAD
        bar_x = left + PAD + name_w + COL_GAP
        info_x = bar_x + bar_area + COL_GAP
        ty = y + PAD
        prims = [kit.rounded(left, y, panel_w, panel_h, '#f8fafc', PALE, 8, 1)]
        for j, ln in enumerate(name_lines):
            if ln:
                prims.append(_label(ln, left + PAD, ty + TITLE + TITLE_LINE * j, TITLE, {'font-weight': 700}))
        for j, ln in enumerate(note_lines + kind_lines):
            if ln:
                prims.append(_label(ln, left + PAD, ty + TITLE_LINE * len(name_lines) + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}))
        for j, ln in enumerate(count_lines):
            prims.append(_label(ln, bar_x, ty + BAR_H + 6 + SMALL + SMALL_LINE * j, SMALL))
        for j, ln in enumerate(info):
            if j < 2:
                prims.append(_label(ln, info_x, ty + TITLE + TITLE_LINE * j, TITLE, {'font-weight': 700} if j == 0 else None))
            else:
                prims.append(_label(ln, info_x, ty + TITLE_LINE * 2 + SMALL, SMALL, {'opacity': 0.8}))
        for j, ln in enumerate(list_lines):
            prims.append(_label(ln, left + PAD, ty + top_h + 8 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}))
        panel_out.append(kit.item(f['key'], kit.bounds(left, y, panel_w, panel_h), prims))
        bp = [kit.line((bar_x, ty), (bar_x, ty + BAR_H), LINE, 1)]
        for i, c, sx, sw in segs[k]:
            bp.append(kit.box(bar_x + sx, ty, sw, BAR_H, TINT[i], STRONG[i], 2))
            bp.append(_label(str(c), bar_x + sx + sw / 2, ty + BAR_H / 2 + SMALL / 3, SMALL, {'font-weight': 700, 'text-anchor': 'middle'}))
        cell_out.append(kit.item('view', kit.bounds(bar_x, ty, max(1.0, bar_len[k]), BAR_H), bp))
        y += panel_h + BLOCK_GAP
        bottom = y - BLOCK_GAP
    # what has no place in the picture, as written
    extra: list[str] = []
    for part in table['bad']:
        extra += _wrap('Table part not read: ' + part, text_limit, SMALL)
    for part in table['repeated']:
        extra += _wrap('Table cell written twice, not used: ' + part, text_limit, SMALL)
    for r in result['outside']:
        who = ' - '.join(t for t in (r['title'], ': '.join(p for p in (r['who'], r['note']) if p)) if t) or '-'
        extra += _wrap('Outside every feature, %s: %s/%s' % (who, r['functional'] or '-', r['dysfunctional'] or '-'), text_limit, SMALL)
    for o in result['other']:
        extra += _wrap('Not a response, %s: kind %s' % (o['title'] or '-', o['kind']), text_limit, SMALL)
    if extra:
        ey = bottom + BLOCK_GAP
        cell_out.append(kit.item('view', kit.bounds(left, ey, text_limit, SMALL_LINE * len(extra)), [_label(ln, left, ey + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}) for j, ln in enumerate(extra)]))
        bottom = ey + SMALL_LINE * len(extra)
    right = left + max(content_w, text_limit)
    text = caption(len(features), sum(len(f['responses']) for f in features))
    sy, sw = bottom + 24, est(text, TITLE) + 16
    cap = kit.item('view', kit.bounds(left, sy, sw, 28), [kit.rounded(left, sy, sw, 28, '#f8fafc', LINE, 6, 1), _label(text, left + 8, sy + 19, TITLE, {'font-weight': 600})])
    return cell_out[:3] + panel_out + cell_out[3:] + [cap] + _notes(view, document, right + 24, top), None
