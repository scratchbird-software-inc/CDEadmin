##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Multivoting records, ``mvote.record@1`` (``rendering-multivote.md``; ``mvoteRecord`` in ``graph-profiles.ts``, ``computeMvote`` in ``profiles/src/mvote.ts``).

A header band holds the question and the allowance as written; under it each round is a block with its own table: the items (and the extra rows for titles no item has) as rows, the
ballots as columns, a Total column and a footer row ``Votes used``. The sums are plain sums of what was written; nothing is ordered, ranked or named a winner."""

from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

LEFT, TOP, PAD, COL_PAD, CARD_PAD = 32.0, 64.0, 12.0, 8.0, 8.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, HEAD_LINE, PROMPT, PROMPT_LINE = 13.0, 17.0, 11.0, 14.0, 17.0, 16.0, 20.0
MIN_ROW, BLOCK_GAP, CELL_PAD, FOOT = 32.0, 16.0, 6.0, 32.0
PALE, LINE, BLUE = '#cbd5e1', '#94a3b8', '#1d4ed8'
NUMBER = re.compile(r'^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?$')
KINDS = ('item', 'ballot')


def same(text: str) -> str:
    return ' '.join(text.strip().lower().split())


def parse_votes(value: Any) -> tuple[list[tuple[str, float]], list[str]]:
    """Split at the commas; each part is ``title:number`` at its last colon, the number finite and not negative. Returns (votes, parts not read)."""
    text = kit.text_of(value)
    votes: list[tuple[str, float]] = []
    bad: list[str] = []
    if text:
        for raw in text.split(','):
            part = raw.strip()
            colon = part.rfind(':')
            title = part[:colon].strip() if colon >= 0 else ''
            number = part[colon + 1:].strip() if colon >= 0 else ''
            if colon > 0 and title and NUMBER.match(number) and math.isfinite(float(number)) and float(number) >= 0:
                votes.append((title, float(number)))
            else:
                bad.append(part)
    return votes, bad


def allowance_number(value: Any) -> float | None:
    found = re.search(r'[0-9]+', kit.text_of(value))
    if not found:
        return None
    try:
        n = float(found.group(0))
    except OverflowError:
        return None
    return n if math.isfinite(n) else None


def number_text(value: float) -> str:
    """Rounded to four decimals, trailing zeros and a bare point removed, never ``-0``."""
    text = str(Decimal(value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)) if value >= 0 else '-' + str(Decimal(-value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP))
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return '0' if text == '-0' else text


def caption(rounds: int, items: int, voters: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s' % (plural(rounds, 'round', 'rounds'), plural(items, 'item', 'items'), plural(voters, 'voter', 'voters'))


def _is_ballot(o: Mapping[str, Any]) -> bool:
    kind = kit.text_of(o.get('kind'))
    return kind == 'ballot' or (kind != 'item' and bool(kit.text_of(o.get('voter')) or kit.text_of(o.get('votes'))))


def analyse(rounds_in: Sequence[Mapping[str, Any]], objects_in: Sequence[Mapping[str, Any]], question: Any = None, allowance_in: Any = None) -> dict[str, Any]:
    """``computeMvote``. Rounds: key, title, kind, members. Objects: key, title, kind, voter, votes, members. Returns the rounds, the issues and the numeric allowance."""
    issues: list[dict[str, Any]] = []
    question_text, allowance_text, allowance = kit.text_of(question), kit.text_of(allowance_in), allowance_number(allowance_in)
    round_keys = {r['key'] for r in rounds_in}
    object_keys = {o['key'] for o in objects_in}
    by_key = {o['key']: o for o in objects_in}

    def add(code: str, severity: str, message: str, key: str | None, incomplete: bool = False) -> None:
        issues.append({'code': code, 'severity': severity, 'message': message, 'target': key or 'view', **({'incomplete': True} if incomplete else {})})
    for r in rounds_in:
        kind = kit.text_of(r.get('kind'))
        if kind and kind != 'round':
            add('DDN-MVOTE-KIND', 'error', 'The kind of a round must be round', r['key'])
    for o in objects_in:
        kind = kit.text_of(o.get('kind'))
        if kind and kind not in KINDS:
            add('DDN-MVOTE-KIND', 'error', 'The kind of an object must be item or ballot', o['key'])
    nested: set[str] = set()

    def flag(m: str, message: str) -> None:
        if m not in nested:
            nested.add(m)
            add('DDN-MVOTE-NEST', 'error', message, m)
    for r in rounds_in:
        for m in r['members']:
            if m in round_keys:
                flag(m, 'A round cannot be inside a round')
    for o in objects_in:
        for m in o.get('members') or []:
            if m in round_keys or m in object_keys:
                flag(m, 'Nothing can be inside an object')
    holder: dict[str, str] = {}
    for r in rounds_in:
        for m in r['members']:
            if m in object_keys and m not in holder:
                holder[m] = r['key']
    inner: dict[str, list[str]] = {}
    inner_held: set[str] = set()
    for o in objects_in:
        for m in o.get('members') or []:
            if m in object_keys and m != o['key'] and m not in holder and m not in inner_held:
                inner_held.add(m)
                inner.setdefault(o['key'], []).append(m)

    def expand(keys: Sequence[str], seen: set[str] | None = None) -> list[str]:
        seen = set() if seen is None else seen
        out: list[str] = []
        for k in keys:
            if k in seen:
                continue
            seen.add(k)
            out.append(k)
            out.extend(expand(inner.get(k, []), seen))
        return out
    groups: list[dict[str, Any]] = [{'key': r['key'], 'heading': kit.text_of(r.get('title')), 'members': expand([m for m in r['members'] if m in object_keys and holder.get(m) == r['key']])} for r in rounds_in]
    loose = expand([o['key'] for o in objects_in if o['key'] not in holder and o['key'] not in inner_held])
    if loose:
        groups.insert(0, {'key': None, 'heading': '', 'members': loose})
    used = {m for g in groups for m in g['members']}
    lost = [o['key'] for o in objects_in if o['key'] not in used]
    if lost:
        unnamed = next((g for g in groups if g['key'] is None), None)
        if unnamed:
            unnamed['members'].extend(lost)
        else:
            groups.insert(0, {'key': None, 'heading': '', 'members': list(lost)})
    any_ballot = False
    rounds: list[dict[str, Any]] = []
    for g in groups:
        objs = [by_key[m] for m in g['members']]
        item_objs = [o for o in objs if not _is_ballot(o)]
        ballot_objs = [o for o in objs if _is_ballot(o)]
        if ballot_objs:
            any_ballot = True
        by_title: dict[str, str] = {}
        index: dict[str, int] = {}
        seen_items: set[str] = set()
        for i, o in enumerate(item_objs):
            t = same(o['title'])
            if t in seen_items:
                add('DDN-MVOTE-DUPLICATE', 'warning', 'Two items in this round have the same title: %s' % kit.text_of(o['title']), o['key'])
            else:
                seen_items.add(t)
                by_title[t] = o['key']
            index[o['key']] = i
        item_cells: list[list[list[float]]] = [[[] for _ in ballot_objs] for _ in item_objs]
        extras: list[dict[str, Any]] = []
        voters: set[str] = set()
        ballots: list[dict[str, Any]] = []
        for b, o in enumerate(ballot_objs):
            voter = kit.text_of(o.get('voter'))
            v = same(voter)
            if v:
                if v in voters:
                    add('DDN-MVOTE-DUPLICATE', 'warning', 'The voter %s has two ballots in this round' % voter, o['key'])
                voters.add(v)
            votes, bad = parse_votes(o.get('votes'))
            if bad:
                add('DDN-MVOTE-VOTES', 'error', 'Votes must read Title:number with a finite number that is not negative', o['key'])
            unmatched: set[str] = set()
            total, anything = 0.0, False
            for title, value in votes:
                anything = True
                total += value
                key = by_title.get(same(title))
                if key is not None:
                    item_cells[index[key]][b].append(value)
                else:
                    norm = same(title)
                    extra = next((x for x in extras if x['norm'] == norm), None)
                    if extra is None:
                        extra = {'text': title, 'norm': norm, 'cells': [[] for _ in ballot_objs]}
                        extras.append(extra)
                    extra['cells'][b].append(value)
                    if norm not in unmatched:
                        unmatched.add(norm)
                        add('DDN-MVOTE-VOTES', 'error', 'Vote for an item that is not in this round: %s' % title, o['key'])
            if allowance is not None and anything and total > allowance:
                add('DDN-MVOTE-OVER', 'warning', 'Votes used exceeds the allowance written', o['key'])
            ballots.append({'key': o['key'], 'voter': voter, 'title': kit.text_of(o['title']), 'used': total if anything else None, 'notRead': bad})

        def total_of(cells: Sequence[Sequence[float]]) -> float | None:
            flat = [x for c in cells for x in c]
            if not flat:
                return None
            s = 0.0
            for x in flat:
                s += x
            return s
        items = [{'key': o['key'], 'text': kit.text_of(o['title']), 'cells': item_cells[i], 'total': total_of(item_cells[i])} for i, o in enumerate(item_objs)]
        extra_rows = [{'text': x['text'], 'cells': x['cells'], 'total': total_of(x['cells'])} for x in extras]
        if not item_objs:
            add('DDN-MVOTE-EMPTY', 'warning', 'This round has no item', g['key'])
        if not ballot_objs:
            add('DDN-MVOTE-EMPTY', 'warning', 'This round has no ballot', g['key'])
        rounds.append({'key': g['key'], 'heading': g['heading'], 'items': items, 'extras': extra_rows, 'ballots': ballots})
    if not rounds:
        add('DDN-MVOTE-EMPTY', 'warning', 'No round, item or ballot is written', None)
    if not question_text:
        add('DDN-MVOTE-QUESTION', 'warning', 'No question is written', None, True)
    if any_ballot and not allowance_text:
        add('DDN-MVOTE-ALLOWANCE', 'warning', 'Ballots are written but no allowance', None, True)
    return {'rounds': rounds, 'issues': issues, 'allowance': allowance}


def _item_count(result: Mapping[str, Any]) -> int:
    return len({same(i['text']) for r in result['rounds'] for i in r['items'] if same(i['text'])})


def _voter_count(result: Mapping[str, Any]) -> int:
    return len({same(b['voter']) for r in result['rounds'] for b in r['ballots'] if same(b['voter'])})


def _wrap(text: str, limit: float, size: float) -> list[str]:
    return kit.wrap(text, limit, size)


def _widest(text: str, size: float) -> float:
    return max([0.0] + [kit.estimate(w, size) for w in text.split()])


def _header_of(b: Mapping[str, Any]) -> tuple[str, str]:
    voter = b['voter']
    title = b['title'] if b['title'] and same(b['title']) != same(voter) else ''
    return (voter, title) if voter else (b['title'] or '-', '')


def _cell_text(numbers: Sequence[float]) -> str:
    return ' + '.join(number_text(n) for n in numbers) if numbers else '-'


def _total_text(total: float | None) -> str:
    return '-' if total is None else number_text(total)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _links = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    rounds_in = [r for r in elements if r.role == 'container']
    notes = [r for r in elements if r.role == 'note']
    question, allowance = kit.text_of(kit.option(view, 'question')), kit.text_of(kit.option(view, 'allowance'))
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': kit.section(c.props, 'x_mvote').get('kind'), 'members': kit.member_ids(c)} for c in rounds_in],
                     [{'key': o.id, 'title': kit.title_of(o), 'kind': kit.section(o.props, 'x_mvote').get('kind'), 'voter': kit.section(o.props, 'x_mvote').get('voter'),
                       'votes': kit.section(o.props, 'x_mvote').get('votes'), 'members': kit.member_ids(o)} for o in objects],
                     kit.option(view, 'question'), kit.option(view, 'allowance'))
    diagnostics.extend(result['issues'])
    if not (objects or rounds_in or notes):
        return [], None
    ink_item = kit.item
    layouts = []
    for rnd in result['rounds']:
        rows = [{'text': i['text'], 'extra': False, 'cells': i['cells'], 'total': i['total'], 'key': i['key']} for i in rnd['items']] + \
               [{'text': x['text'], 'extra': True, 'cells': x['cells'], 'total': x['total'], 'key': None} for x in rnd['extras']]
        item_w = max(200.0, math.ceil(kit.estimate('Votes used', TITLE)) + 2 * CELL_PAD, math.ceil(kit.estimate('Item', SMALL)) + 2 * CELL_PAD)
        for r in rows:
            item_w = max(item_w, math.ceil(_widest(r['text'], TITLE)) + 2 * CELL_PAD, math.ceil(_widest('not in this round', SMALL)) + 2 * CELL_PAD if r['extra'] else 0)
        used_texts = [_total_text(b['used']) for b in rnd['ballots']]
        col_w = []
        for c, b in enumerate(rnd['ballots']):
            strong, weak = _header_of(b)
            widest = max([_widest(strong, SMALL), _widest(weak, SMALL), kit.estimate(used_texts[c], TITLE)] + [kit.estimate(_cell_text(r['cells'][c]), TITLE) for r in rows])
            col_w.append(max(56.0, math.ceil(widest) + 2 * CELL_PAD))
        total_w = max(56.0, math.ceil(max([kit.estimate('Total', SMALL)] + [kit.estimate(_total_text(r['total']), TITLE) for r in rows])) + 2 * CELL_PAD)
        table_w = item_w + sum(col_w) + total_w
        layouts.append({'round': rnd, 'rows': rows, 'item_w': item_w, 'col_w': col_w, 'total_w': total_w, 'table_w': table_w, 'panel_w': table_w + 2 * COL_PAD, 'used': used_texts})
    left, top = LEFT, TOP
    content_w = max([0.0] + [lay['panel_w'] for lay in layouts])
    band_w = max(content_w, 360.0)
    limit = band_w - 2 * PAD
    q_lines = _wrap(question, limit, PROMPT) if question else []
    a_lines = _wrap('Allowance: ' + allowance, limit, TITLE) if allowance else []
    items: list[dict[str, Any]] = []
    y = top
    if q_lines or a_lines:
        prims: list[dict[str, Any]] = []
        cy = top + CARD_PAD
        height = CARD_PAD + (16 + PROMPT_LINE * len(q_lines) if q_lines else 0) + (4 + TITLE_LINE * len(a_lines) if a_lines else 0) + CARD_PAD
        prims.append(kit.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5))
        if q_lines:
            prims.append(kit.label('Question', left + PAD, cy + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75}))
            cy += 16
            prims += [kit.label(t, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, {'font-weight': 700}) for j, t in enumerate(q_lines) if t]
            cy += PROMPT_LINE * len(q_lines)
        prims += [kit.label(t, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE) for j, t in enumerate(a_lines)]
        items.append(ink_item('view', kit.bounds(left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    panels: list[dict[str, Any]] = []
    cells: list[dict[str, Any]] = []
    bottom = y
    for r, lay in enumerate(layouts):
        rnd, rows, item_w, col_w, total_w, table_w, panel_w, used_texts = (lay[k] for k in ('round', 'rows', 'item_w', 'col_w', 'total_w', 'table_w', 'panel_w', 'used'))
        heading = _wrap(rnd['heading'], table_w, TITLE) if rnd['heading'] else []
        table_x = left + COL_PAD
        table_top = y + COL_PAD + (HEAD_LINE * len(heading) + 8 if heading else 0)
        headers = []
        for c, b in enumerate(rnd['ballots']):
            strong, weak = _header_of(b)
            headers.append((_wrap(strong, col_w[c] - 2 * CELL_PAD, SMALL), _wrap(weak, col_w[c] - 2 * CELL_PAD, SMALL) if weak else []))
        head_h = max(30.0, 2 * CELL_PAD + SMALL_LINE * max([1] + [len(s) + len(w) for s, w in headers]))
        row_layout = []
        for row in rows:
            lines = _wrap(row['text'], item_w - 2 * CELL_PAD, TITLE)
            row_layout.append((row, lines, max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(lines) + (SMALL_LINE if row['extra'] else 0))))
        rows_bottom = table_top + head_h + sum(h for _r, _l, h in row_layout)
        table_bottom = rows_bottom + FOOT
        not_read: list[str] = []
        for b in rnd['ballots']:
            if b['notRead']:
                not_read += _wrap('Not read, %s: %s' % (b['voter'] or b['title'] or '-', '; '.join(b['notRead'])), table_w, SMALL)
        panel_h = table_bottom - y + (8 + SMALL_LINE * len(not_read) if not_read else 0) + COL_PAD
        prims = [kit.rounded(left, y, panel_w, panel_h, '#f8fafc', PALE, 8, 1)]
        prims += [kit.label(t, table_x, y + COL_PAD + TITLE + HEAD_LINE * j, TITLE, {'font-weight': 700}) for j, t in enumerate(heading) if t]
        prims += [kit.label(t, table_x, table_bottom + 8 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}) for j, t in enumerate(not_read)]
        panels.append(ink_item(rnd['key'] or 'view', kit.bounds(left, y, panel_w, panel_h), prims))
        # the header row
        hp = [kit.rounded(table_x, table_top, item_w, head_h, '#f1f5f9', PALE, 4, 1), kit.label('Item', table_x + CELL_PAD, table_top + CELL_PAD + SMALL, SMALL, {'font-weight': 700})]
        tx = table_x + item_w + sum(col_w)
        hp += [kit.rounded(tx, table_top, total_w, head_h, '#f1f5f9', PALE, 4, 1),
               kit.label('Total', tx + total_w / 2, table_top + CELL_PAD + SMALL, SMALL, {'font-weight': 700, 'text-anchor': 'middle'})]
        cells.append(ink_item('view', kit.bounds(table_x, table_top, table_w, head_h), hp))
        cx = table_x + item_w
        for c, b in enumerate(rnd['ballots']):
            p = [kit.rounded(cx, table_top, col_w[c], head_h, '#f1f5f9', PALE, 4, 1)]
            strong, weak = headers[c]
            p += [kit.label(t, cx + col_w[c] / 2, table_top + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, {'font-weight': 700, 'text-anchor': 'middle'}) for j, t in enumerate(strong) if t]
            p += [kit.label(t, cx + col_w[c] / 2, table_top + CELL_PAD + SMALL + SMALL_LINE * (len(strong) + j), SMALL, {'text-anchor': 'middle', 'opacity': 0.7}) for j, t in enumerate(weak) if t]
            cells.append(ink_item(b['key'], kit.bounds(cx, table_top, col_w[c], head_h), p))
            cx += col_w[c]
        # the rows
        ry = table_top + head_h
        for row, lines, height in row_layout:
            p = [kit.rounded(table_x, ry, item_w, height, '#ffffff', PALE, 4, 1)]
            p += [kit.label(t, table_x + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * k, TITLE) for k, t in enumerate(lines) if t]
            if row['extra']:
                p.append(kit.label('not in this round', table_x + CELL_PAD, ry + CELL_PAD + TITLE_LINE * len(lines) + SMALL, SMALL, {'opacity': 0.7}))
            x2 = table_x + item_w
            for c, _b in enumerate(rnd['ballots']):
                text = _cell_text(row['cells'][c])
                extra: dict[str, Any] = {'text-anchor': 'middle'}
                if text == '-':
                    extra['opacity'] = 0.7
                p += [kit.rounded(x2, ry, col_w[c], height, '#ffffff', PALE, 4, 1), kit.label(text, x2 + col_w[c] / 2, ry + height / 2 + TITLE / 3, TITLE, extra)]
                x2 += col_w[c]
            total = _total_text(row['total'])
            extra = {'text-anchor': 'middle', 'font-weight': 700}
            if total == '-':
                extra['opacity'] = 0.7
            p += [kit.rounded(x2, ry, total_w, height, '#f1f5f9', PALE, 4, 1), kit.label(total, x2 + total_w / 2, ry + height / 2 + TITLE / 3, TITLE, extra)]
            cells.append(ink_item(row['key'] or 'view', kit.bounds(table_x, ry, table_w, height), p))
            ry += height
        # the footer
        fp = [kit.rounded(table_x, ry, item_w, FOOT, '#f1f5f9', PALE, 4, 1), kit.label('Votes used', table_x + CELL_PAD, ry + FOOT / 2 + TITLE / 3, TITLE, {'font-weight': 600})]
        fx = table_x + item_w
        for c, _b in enumerate(rnd['ballots']):
            text = used_texts[c]
            extra = {'text-anchor': 'middle', 'font-weight': 700}
            if text == '-':
                extra['opacity'] = 0.7
            fp += [kit.rounded(fx, ry, col_w[c], FOOT, '#f1f5f9', PALE, 4, 1), kit.label(text, fx + col_w[c] / 2, ry + FOOT / 2 + TITLE / 3, TITLE, extra)]
            fx += col_w[c]
        fp.append(kit.rounded(fx, ry, total_w, FOOT, '#f1f5f9', PALE, 4, 1))
        cells.append(ink_item('view', kit.bounds(table_x, ry, table_w, FOOT), fp))
        y += panel_h + BLOCK_GAP
        bottom = y - BLOCK_GAP
    right = left + band_w
    text = caption(len(result['rounds']), _item_count(result), _voter_count(result))
    wide = kit.estimate(text, TITLE) + 16
    cap = ink_item('view', kit.bounds(left, bottom + 24, wide, 28),
                   [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, TITLE, {'font-weight': 600})])
    return items + panels + cells + [cap] + kit.note_items(view, document, right + 24, top), None
