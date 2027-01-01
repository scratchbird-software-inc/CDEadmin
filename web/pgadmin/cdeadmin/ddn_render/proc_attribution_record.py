##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Multi-touch attribution records, ``attribution.record@1`` (``rendering-attribution.md``, the rules in ``ATTRIBUTION-RULES.md``).

One row for each journey (its value and its touches as a chain of chips), then the credit each channel receives under the models the author names, the notes and
what is not drawn. Only the allocation arithmetic is done: no model is recommended and no channel is said to have caused anything."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .proc_support import clean_text, is_finite_number, js_text, num_text, widest_word, wrap_text

MODELS = ('first', 'last', 'linear', 'position', 'decay')
NO_CHANNEL = '(no channel written)'
EXPLAIN = 'A channel is its name exactly as written: capital letters count, so Email and email are two channels.'
PER_LINE, CHIP_GAP, LINE_GAP, ROW_GAP, HEAD_LEN, HEAD_HALF = 10, 28.0, 8.0, 6.0, 10.0, 5.0
SOFT = {'opacity': 0.8}


def number(value: float) -> str:
    """Two decimals, a half rounded up, without trailing zeros."""
    return num_text(math.floor(value * 100 + 0.5 + 1e-9) / 100)


def is_amount(value: Any) -> bool:
    return is_finite_number(value) and value >= 0


def is_weight(value: Any) -> bool:
    return is_amount(value) and value <= 100


def read_models(value: Any) -> tuple[list[str], list[str], list[str]]:
    """The models to work out in the order listed, the words that are no model and the models listed again."""
    models: list[str] = []
    unknown: list[str] = []
    twice: list[str] = []
    for word in (w.strip() for w in s.text_of(value).split(',')):
        if not word:
            continue
        (unknown if word not in MODELS else twice if word in models else models).append(word)
    return models, unknown, twice


def shares(model: str, days: Sequence[float | None], first: float = 0, last: float = 0, half_life: float = 1) -> list[float] | None:
    """The share of each touch of a journey (they add up to 1), or None when a day is needed and not read."""
    n = len(days)
    if model == 'first':
        return [1.0 if k == 0 else 0.0 for k in range(n)]
    if model == 'last':
        return [1.0 if k == n - 1 else 0.0 for k in range(n)]
    if model == 'linear':
        return [1 / n] * n
    if model == 'position':
        if n == 1:
            return [1.0]
        if n == 2:
            both = first + last
            return [first / both, last / both] if both else [0.5, 0.5]
        middle = (100 - first - last) / (n - 2) / 100
        return [first / 100, *[middle] * (n - 2), last / 100]
    if any(d is None for d in days):
        return None
    # counted from the latest touch: the same shares, and a far away journey does not vanish
    latest = min(days)
    weights = [2.0 ** (-(float(d) - latest) / half_life) for d in days]
    total = sum(weights)
    return [w / total for w in weights]


def rule_of(model: str, options: Mapping[str, Any]) -> str:
    if model == 'position':
        return 'position: first %s%%, last %s%%, the rest shared equally' % (js_text(options.get('position_first')), js_text(options.get('position_last')))
    if model == 'decay':
        return 'decay: credit halves for every %s days before the conversion' % js_text(options.get('decay_half_life'))
    return {'first': 'first: all credit to the first touch', 'last': 'last: all credit to the last touch', 'linear': 'linear: equal shares'}[model]


def analyse(elements: Sequence[parse.Record], options: Mapping[str, Any], issues: p.Issues) -> dict[str, Any]:
    """The journeys, the credit of each channel under each model that can be worked out, and the lines of what is not drawn."""
    held = p.Holding(elements)
    meta = {e.id: p.setting(e, 'x_attribution') for e in (*held.containers, *held.objects)}
    models, unknown, twice = read_models(options.get('attribution_models'))
    for word in unknown:
        issues.wrong('MODELS', 'The model word "%s" is not one of %s' % (word, ', '.join(MODELS)))
    for word in twice:
        issues.wrong('MODELS', 'The model "%s" is listed twice' % word)
    if not (models or unknown or twice):
        issues.missing('MODELS', 'No attribution model is written (attribution_models)')
    first, last, half_life = (options.get(k) for k in ('position_first', 'position_last', 'decay_half_life'))
    for name, value in (('position_first', first), ('position_last', last)):
        if value is not None and not is_weight(value):
            issues.wrong('WEIGHTS', '%s must be a number from 0 to 100' % name)
        elif value is None and 'position' in models:
            issues.missing('WEIGHTS', 'The model position needs %s' % name)
    weights_ok = is_weight(first) and is_weight(last)
    if weights_ok and first + last > 100 + 1e-9:
        issues.wrong('WEIGHTS', 'position_first and position_last are more than 100 together')
        weights_ok = False
    half_ok = is_finite_number(half_life) and half_life > 0
    if half_life is not None and not half_ok:
        issues.wrong('HALFLIFE', 'decay_half_life must be a number above 0')
    elif half_life is None and 'decay' in models:
        issues.missing('HALFLIFE', 'The model decay needs decay_half_life')

    not_drawn: list[str] = []
    others: set[str] = set()
    for o in held.objects:
        kind = clean_text(meta[o.id].get('kind'))
        if kind and kind != 'touch':
            issues.wrong('KIND', 'The kind of an object must be touch', o.id)
            others.add(o.id)
            not_drawn.append('%s (kind written: %s)' % (s.title_of(o), kind))
    not_drawn += ['Model not read: ' + w for w in unknown] + ['Model listed twice: ' + w for w in twice]
    for key in held.nested:
        issues.wrong('OUTSIDE', 'A journey cannot be inside a journey', key)
    for key in held.inside_object:
        issues.wrong('OUTSIDE', 'Nothing can be inside a touch', key)
    for o in held.objects:
        if o.id not in held.holder and o.id not in others:
            if o.id not in held.inside_object:
                issues.wrong('OUTSIDE', 'A touch must stand inside a journey', o.id)
            title = s.text_of(o.props.get('title'))
            not_drawn.append('Outside every journey: %schannel %s' % (title + ', ' if title else '', clean_text(meta[o.id].get('channel')) or NO_CHANNEL))

    journeys: list[dict[str, Any]] = []
    unit = s.text_of(options.get('value_unit'))
    spelled: dict[str, str] = {}
    for c in held.containers:
        x = meta[c.id]
        kind = clean_text(x.get('kind'))
        if kind and kind != 'journey':
            issues.wrong('KIND', 'The kind of a container must be journey', c.id)
        raw = x.get('value')
        value = 1 if raw is None else raw if is_amount(raw) else None
        if value is None:
            issues.wrong('VALUE', 'The value of a journey must be a number that is not negative', c.id)
            value_text = 'value not read: ' + js_text(raw)
        else:
            value_text = 'value ' + number(value) + (' ' + unit if unit else '') + (' (default)' if raw is None else '')
        touches = []
        for o in held.held[c.id]:
            if o.id in others:
                continue
            t = meta[o.id]
            channel, day = clean_text(t.get('channel')), t.get('day')
            if not channel:
                issues.missing('CHANNEL', 'This touch has no channel', o.id)
            elif spelled.setdefault(channel.lower(), channel) != channel:
                issues.warn('CHANNEL', 'The channels "%s" and "%s" differ only by capital letters: they are two channels' % (spelled[channel.lower()], channel),
                            o.id)
            read = day if is_amount(day) else None
            if day is not None and read is None:
                issues.wrong('DAY', 'The day of a touch must be a number that is not negative', o.id)
            elif day is None and 'decay' in models:
                issues.missing('DAY', 'The model decay needs the day of every touch', o.id)
            touches.append({'key': o.id, 'channel': channel or NO_CHANNEL, 'day': read, 'note': clean_text(t.get('note')),
                            'day_text': '' if day is None else ('day ' if read is not None else 'day not read: ') + js_text(day)})
        if not touches:
            issues.warn('EMPTY', 'This journey has no touch', c.id)
        journeys.append({'key': c.id, 'title': s.title_of(c), 'bad_kind': 'Kind not read: ' + kind if kind and kind != 'journey' else '', 'value': value,
                         'value_text': value_text,
                         'touches': touches, 'note': clean_text(x.get('note'))})
    if not journeys:
        issues.warn('EMPTY', 'No journey is written')
    for key, title in p.repeated_titles((j['key'], j['title']) for j in journeys):
        issues.warn('DUPLICATE', 'Two journeys have the same title: %s' % title, key)

    channels = list(dict.fromkeys(t['channel'] for j in journeys for t in j['touches']))
    if not models:
        not_drawn.append('No attribution model is written: no credit is drawn')
    columns: list[dict[str, Any]] = []
    for model in models:
        if model == 'position' and not weights_ok:
            not_drawn.append('Model left out: position (its weights are missing or not read)')
            continue
        if model == 'decay' and not half_ok:
            not_drawn.append('Model left out: decay (its half-life is missing or not read)')
            continue
        credit = dict.fromkeys(channels, 0.0)
        total, giving = 0.0, 0
        for j in journeys:
            if not j['touches']:
                continue
            part = shares(model, [t['day'] for t in j['touches']], first, last, half_life)
            if part is None:
                not_drawn.append('Left out of decay: %s (a day is missing or not read)' % j['title'])
                continue
            if j['value'] is None:
                continue
            total += j['value']
            giving += 1
            for t, share in zip(j['touches'], part):
                credit[t['channel']] += share * j['value']
        cells = {c: '%s (%s)' % (number(v), '%d%%' % math.floor(100 * v / total + 0.5 + 1e-9) if total else 'n/a') for c, v in credit.items()}
        columns.append({'model': model, 'rule': rule_of(model, options), 'cells': cells, 'total': '%s (%s)' % (number(total), '100%' if total else 'n/a'),
                        'count': p.count_text(giving, 'journey', 'journeys')})
    touches = sum(len(j['touches']) for j in journeys)
    text = ', '.join((p.count_text(len(journeys), 'journey', 'journeys'), p.count_text(touches, 'touch', 'touches'),
                      p.count_text(len(models), 'model', 'models')))
    notes = []
    for j in journeys:
        notes += ['%s: %s' % (j['title'], j['note'])] if j['note'] else []
        notes += ['%s, touch %d (%s): %s' % (j['title'], k, t['channel'], t['note']) for k, t in enumerate(j['touches'], 1) if t['note']]
    return {'journeys': journeys, 'channels': channels, 'columns': columns, 'caption': text, 'unit': unit, 'notes': notes, 'not_drawn': not_drawn}


def _journeys(result: Mapping[str, Any], dark: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]], float, float]:
    """The rows, the chips, the width of a row and the bottom of the last one."""
    journeys = result['journeys']
    touches = [t for j in journeys for t in j['touches']]
    label_w = max(120.0, 12.0 + max((w for j in journeys for w in (widest_word(j['title'], 13), widest_word(j['value_text'], 11),
                                                                   widest_word(j['bad_kind'], 11))), default=0))
    chip_w = max(84.0, 12.0 + max((w for t in touches for w in (widest_word(t['channel'], 12), widest_word(t['day_text'], 11))), default=0))
    longest = max(1, min(PER_LINE, max((len(j['touches']) for j in journeys), default=1)))
    chain_w = 12 + longest * chip_w + (longest - 1) * CHIP_GAP
    fill, arrow = ('#0a243c', '#cbd5e1') if dark else ('#c8e0f2', '#475569')
    out: list[dict[str, Any]] = []
    chips: list[dict[str, Any]] = []
    y = p.TOP + p.CAPTION_H + p.GAP
    bottom = y                                                               # with no journey the blocks still keep their gap from here
    for j in journeys:
        title = wrap_text(j['title'], label_w - 12, 13)
        small = wrap_text(j['value_text'], label_w - 12, 11) + wrap_text(j['bad_kind'], label_w - 12, 11)
        sized = []
        for t in j['touches']:
            channel, day = wrap_text(t['channel'], chip_w - 12, 12), wrap_text(t['day_text'], chip_w - 12, 11)
            sized.append((channel, day, max(32.0, 12.0 + 15 * len(channel) + 14 * len(day))))
        chain = [sized[k:k + PER_LINE] for k in range(0, len(sized), PER_LINE)]
        heights = [max(c[2] for c in line) for line in chain]
        area_h = 12 + sum(heights) + LINE_GAP * (len(heights) - 1) if heights else 26.0
        h = max(32.0, 12.0 + 17 * len(title) + 14 * len(small), area_h)
        area_x = p.LEFT + label_w
        prims = [p.cell(p.LEFT, y, label_w, h, p.HEAD_FILL), p.cell(area_x, y, chain_w, h), *p.rows(title, p.LEFT + 6, y + 6, 13, 17, **p.BOLD),
                 *p.rows(small, p.LEFT + 6, y + 6 + 17 * len(title), 11, 14, **SOFT)]
        if not chain:
            prims += p.rows(['no touches'], area_x + 6, y + 6, 11, 14, **SOFT)
        top = y + 6
        for line, line_h in zip(chain, heights):
            mid = top + line_h / 2
            for k, (channel, day, chip_h) in enumerate(line):
                x, cy = area_x + 6 + k * (chip_w + CHIP_GAP), mid - chip_h / 2
                if k + 1 < len(line):
                    tip = x + chip_w + CHIP_GAP
                    prims += [s.line((x + chip_w, mid), (tip - HEAD_LEN, mid), arrow, 1.5),
                              s.polygon([(tip, mid), (tip - HEAD_LEN, mid - HEAD_HALF), (tip - HEAD_LEN, mid + HEAD_HALF)], arrow, arrow, 1)]
                centre = x + chip_w / 2
                chips.append(s.item('view', (x, cy, chip_w, chip_h),
                                    [p.cell(x, cy, chip_w, chip_h, fill, radius=6), *p.rows(channel, centre, cy + 6, 12, 15, **p.MIDDLE,
                                                                                            **{'font-weight': 600}),
                                     *p.rows(day, centre, cy + 6 + 15 * len(channel), 11, 14, **p.MIDDLE)]))
            top += line_h + LINE_GAP
        out.append(s.item(j['key'], (p.LEFT, y, label_w + chain_w, h), prims))
        bottom = y + h
        y = bottom + ROW_GAP
    return out, chips, label_w + chain_w if journeys else 0.0, bottom


def _table(result: Mapping[str, Any], name_w: float, col_w: float, wide: float, y: float) -> tuple[list[dict[str, Any]], float]:
    columns = result['columns']
    table_w = name_w + col_w * len(columns)
    x0 = p.LEFT
    at = [x0 + name_w + col_w * k for k in range(len(columns))]
    explain = wrap_text(EXPLAIN, wide - 24, 11)
    head_h = 21.0 + 14 * len(explain)
    heading = 'Credit by channel' + (' (%s)' % result['unit'] if result['unit'] else '')
    out = [s.item('view', (x0, y, wide, head_h), [s.label(heading, x0, y + 15, 15, **p.BOLD), *p.rows(explain, x0, y + 21, 11, 14, **SOFT)])]
    y += head_h + 6
    rules = [wrap_text(c['rule'], col_w - 12, 11) for c in columns]
    h = max(32.0, 27.0 + 14 * max(len(r) for r in rules))
    prims = [p.cell(x0, y, name_w, h, p.HEAD_FILL), s.label('Channel', x0 + 6, y + 17, 11, **p.BOLD)]
    for x, c, rule in zip(at, columns, rules):
        prims += [p.cell(x, y, col_w, h, p.HEAD_FILL), s.label(c['model'], x + col_w / 2, y + 18, 12, **p.MIDDLE, **p.BOLD),
                  *p.rows(rule, x + col_w / 2, y + 21, 11, 14, **p.MIDDLE, **SOFT)]
    out.append(s.item('view', (x0, y, table_w, h), prims))
    y += h
    for channel in result['channels']:
        name = wrap_text(channel, name_w - 12, 13)
        h = max(32.0, 12.0 + 17 * len(name))
        prims = [p.cell(x0, y, name_w, h, p.HEAD_FILL), *p.rows(name, x0 + 6, y + 6, 13, 17, **{'font-weight': 600})]
        for x, c in zip(at, columns):
            prims += [p.cell(x, y, col_w, h), s.label(c['cells'][channel], x + col_w / 2, y + h / 2 + 4, 12, **p.MIDDLE)]
        out.append(s.item('view', (x0, y, table_w, h), prims))
        y += h
    name = wrap_text('Total', name_w - 12, 13)
    h = max(46.0, 12.0 + 17 * len(name))
    prims = [p.cell(x0, y, name_w, h, p.HEAD_FILL), *p.rows(name, x0 + 6, y + 6, 13, 17, **p.BOLD)]
    for x, c in zip(at, columns):
        prims += [p.cell(x, y, col_w, h, p.HEAD_FILL), s.label(c['total'], x + col_w / 2, y + h / 2 - 2, 12, **p.MIDDLE),
                  s.label(c['count'], x + col_w / 2, y + h / 2 + 13, 11, **p.MIDDLE)]
    out.append(s.item('view', (x0, y, table_w, h), prims))
    return out, y + h


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    result = analyse(elements, s.options(view), p.Issues('SBN-ATTRIBUTION-', view.id, diagnostics))
    if not elements:
        return None
    caption, caption_w = p.caption(result['caption'])
    rows, chips, row_w, bottom = _journeys(result, p.is_dark(view))
    columns, channels = result['columns'], result['channels']
    out = [caption, *rows]
    table = bool(columns and channels)
    name_w = col_w = table_w = 0.0
    if table:
        name_w = max(120.0, 12.0 + max(widest_word('Channel', 11), widest_word('Total', 13), *(widest_word(c, 13) for c in channels)))
        col_w = max(96.0, 12.0 + max(w for c in columns for w in (*(p.whole(t, 12) for t in c['cells'].values()), p.whole(c['total'], 12),
                                                                  p.whole(c['count'], 12),
                                                                 widest_word(c['model'], 12), widest_word(c['rule'], 11))))
        table_w = name_w + col_w * len(columns)
    wide = max(row_w, table_w, caption_w, 360.0)
    if table:
        items, bottom = _table(result, name_w, col_w, wide, bottom + p.GAP)
        out += items
    items, bottom = p.listings((('Notes', result['notes']), ('Not drawn', result['not_drawn'])), bottom, wide)
    return [*out, *items, *p.notes(view, elements, wide), *chips], None
