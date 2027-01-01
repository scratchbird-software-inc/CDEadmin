##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Stock-and-flow diagrams, ``stock.flow@1`` (``STOCK-FLOW-RULES.md``, ``rendering-stock-flow.md``).

Stocks are boxes, flows are pipes with a valve, clouds are the outside, auxiliaries and constants are circles. The rates the author wrote are run through a
bounded simulation (fixed step, Runge-Kutta of the fourth order); its numbers stand in a table and in one small plot for each stock. Nothing is simulated
when anything is missing or wrong: the reasons are written under the picture instead. The picture is no forecast, and its caption names the method."""

from __future__ import annotations

import heapq
import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_loop_expression import FUNCTIONS, NAME, Expression, ExpressionError, number_text, read_number
from .proc_support import make_issue

KINDS = ('stock', 'cloud', 'auxiliary', 'constant')
USED = {'stock': ('symbol', 'initial', 'unit', 'note'), 'cloud': ('note',), 'auxiliary': ('symbol', 'formula', 'unit', 'note'), 'constant': ('symbol', 'value',
        'unit', 'note'),
        'flow': ('rate', 'name', 'unit', 'note')}
FIELDS = ('symbol', 'initial', 'value', 'formula', 'rate', 'name', 'unit', 'note')
MAX_STEPS, MAX_ROWS, MAX_POINTS, WHOLE = 10000, 200, 200, 1e-9
NO_NAME = '(no name)'
LEFT, TOP, DIAGRAM, LEAST = 32.0, 32.0, 84.0, 520.0
TITLE, TITLE_LINE, TEXT, TEXT_LINE, SMALL, SMALL_LINE, HEADING = 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 14.0
STOCK_W, STOCK_H, PAD, CLOUD_W, CLOUD_H = 140.0, 56.0, 8.0, 56.0, 45.0
NODE_GAP, GAP_END, GAP_MID, CHANNEL, LANE, LANE_FIRST = 28.0, 24.0, 64.0, 18.0, 28.0, 24.0
CIRCLE, CIRCLE_WRAP, CIRCLE_PAD, UNDER_WRAP = 72.0, 120.0, 28.0, 140.0
PLOT_W, PLOT_H, PANEL_W, PLOT_GAP, IN_ROW = 248.0, 100.0, 280.0, 16.0, 3
PIPE, WATER, VALVE, CURVE = '#94a3b8', '#e0f2fe', '#1e293b', '#337DB7'


# ---- the model ---------------------------------------------------------------------------------------------------------------------------------------------

def reading_order(formulas: Sequence[tuple[str, Sequence[str]]]) -> tuple[list[int], list[str]]:
    """The auxiliaries in the order of what they read (the one written first when several may come next), and a loop of their names when they read each
    other in one."""
    at = {name: i for i, (name, _reads) in enumerate(formulas) if name}
    waits = [{at[r] for r in reads if r in at} for _name, reads in formulas]
    readers: list[list[int]] = [[] for _ in formulas]
    for i, needed in enumerate(waits):
        for j in needed:
            readers[j].append(i)
    left = [len(w) for w in waits]
    ready = [i for i, n in enumerate(left) if n == 0]
    order: list[int] = []
    while ready:
        i = heapq.heappop(ready)
        order.append(i)
        for r in readers[i]:
            left[r] -= 1
            if left[r] == 0:
                heapq.heappush(ready, r)
    if len(order) == len(formulas):
        return order, []
    walk, seen = [min(i for i, n in enumerate(left) if n)], set()           # every auxiliary that is left reads one that is left: following them comes round
    while walk[-1] not in seen:
        seen.add(walk[-1])
        walk.append(next(at[r] for r in formulas[walk[-1]][1] if r in at and left[at[r]]))
    return order, [formulas[i][0] for i in walk[walk.index(walk[-1]):]]


def simulate(model: Mapping[str, Any], step: float, steps: int) -> list[list[float]]:
    """The values of the stocks at every step from 0 to ``steps``: fixed-step RK4 in the order of operations the rules write. Raises
    :class:`ExpressionError` with the step, the time and the expression when something cannot be computed."""
    stocks, formulas, flows = model['stocks'], model['formulas'], model['flows']
    known = dict(model['constants'])
    names = [stock['symbol'] for stock in stocks]
    now = {'step': 0}

    def rates(t: float, y: Sequence[float]) -> list[float]:
        env = {**known, 'time': t}
        env.update((name, v) for name, v in zip(names, y) if name)
        where = ''
        try:
            for name, label, formula in formulas:
                where = label
                result = formula.value(env)
                if name:
                    env[name] = result
            into, out = [0.0] * len(y), [0.0] * len(y)
            for a, z, label, rate in flows:
                where = label
                result = rate.value(env)
                if z is not None:
                    into[z] += result
                if a is not None:
                    out[a] += result
        except ExpressionError as error:
            raise ExpressionError('The simulation stopped in step %d of %d at time %s: %s: %s' % (now['step'], steps, number_text(t), where, error)) from None
        return [i - o for i, o in zip(into, out)]
    y = [stock['initial'] for stock in stocks]
    rows = [y]
    half, sixth = step / 2, step / 6
    for k in range(steps):
        now['step'] = k + 1
        t = k * step
        k1 = rates(t, y)
        k2 = rates(t + half, [v + half * d for v, d in zip(y, k1)])
        k3 = rates(t + half, [v + half * d for v, d in zip(y, k2)])
        k4 = rates(t + step, [v + step * d for v, d in zip(y, k3)])
        y = [v + sixth * (a + 2 * b + 2 * d + e) for v, a, b, d, e in zip(y, k1, k2, k3, k4)]
        for stock, v in zip(stocks, y):
            if not math.isfinite(v):
                raise ExpressionError('The simulation stopped in step %d of %d at time %s: the value of %s is not a finite number.'
                                      % (k + 1, steps, number_text((k + 1) * step), stock['title']))
        rows.append(y)
    return rows


def sampled(last: int, every: int) -> list[int]:
    """The steps 0, every, 2 x every ... and the last one, which is written once."""
    return [*range(0, last, every), last]


def analyse(elements_in: Sequence[Mapping[str, Any]], flows_in: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> dict[str, Any]:
    """The model, the simulation and the checks. An element has ``key``, ``title``, ``kind``, ``members`` and the fields; a flow ``key``, ``from``, ``to``,
    ``kind`` and the fields; the options are ``step``, ``horizon`` and ``report_every``."""
    issues: list[dict[str, Any]] = []
    drawn: list[dict[str, Any]] = []
    left_out: list[str] = []

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-STOCKFLOW-' + code, message, key, **flags))

    def fields(entry: Mapping[str, Any], first: Sequence[str] = ()) -> str:
        parts = [*first, *['%s %s' % (f, c.clean_text(entry.get(f))) for f in FIELDS if f != 'name' and c.clean_text(entry.get(f))]]
        return ' (%s)' % ', '.join(parts) if parts else ''

    def unused(entry: Mapping[str, Any], name: str, kind: str) -> None:
        for f in FIELDS:
            if f not in USED[kind] and c.clean_text(entry.get(f)):
                add('KIND', 'The field %s is not used by %s %s' % (f, 'an' if kind == 'auxiliary' else 'a', kind), entry['key'])
                left_out.append('%s: %s %s (not used by %s %s)' % (name, f, c.clean_text(entry.get(f)), 'an' if kind == 'auxiliary' else 'a', kind))

    keys = {e['key'] for e in elements_in}
    for member in dict.fromkeys(m for e in elements_in for m in e.get('members') or () if m in keys):
        add('OUTSIDE', 'No element inside an element', member, error=True)
    symbols: dict[str, dict[str, Any]] = {}
    for e in elements_in:
        kind, title = c.clean_text(e.get('kind')).lower(), c.clean_text(e.get('title'))
        if kind not in KINDS:
            name = title or 'Untitled'
            if not kind:
                add('KIND', 'This element needs a kind (stock, cloud, auxiliary or constant)', e['key'], incomplete=True)
                left_out.append('No kind written: ' + name + fields(e))
            elif kind == 'flow':
                add('OUTSIDE', 'A flow is a connector, not an element', e['key'], error=True)
                left_out.append('Written as an element, not read as a flow: ' + name + fields(e))
            else:
                add('KIND', 'Unknown kind: ' + c.clean_text(e.get('kind')), e['key'], error=True)
                left_out.append(name + fields(e, ['kind written: ' + c.clean_text(e.get('kind'))]))
            continue
        entry = {'key': e['key'], 'kind': kind, 'title': title or (NO_NAME if kind != 'cloud' else ''), 'unit': c.clean_text(e.get('unit')) if kind != 'cloud'
                 else '',
                 'note': c.clean_text(e.get('note')), 'symbol': '', 'number': None, 'formula': c.clean_text(e.get('formula')) if kind == 'auxiliary' else ''}
        unused(e, title or 'Untitled', kind)
        drawn.append(entry)
        if kind == 'cloud':
            continue
        if not title:
            add('SYMBOL', 'This %s needs a title' % kind, e['key'], incomplete=True)
        symbol = c.clean_text(e.get('symbol')) or (title if NAME.fullmatch(title) else '')
        if symbol:
            if not NAME.fullmatch(symbol):
                add('SYMBOL', 'The symbol %s must be letters, digits and _, not starting with a digit' % symbol, e['key'], error=True)
            elif symbol == 'time' or symbol in FUNCTIONS:
                add('SYMBOL', '%s is reserved (time and the function names cannot be symbols)' % symbol, e['key'], error=True)
            elif symbol in symbols:
                add('SYMBOL', 'Two elements have the symbol %s' % symbol, e['key'], error=True)
            else:
                symbols[symbol] = entry
                entry['symbol'] = symbol
        if kind in ('stock', 'constant'):
            field, words = ('initial', 'initial value') if kind == 'stock' else ('value', 'value')
            written = e.get(field)
            entry['number'] = read_number(written)
            if not c.clean_text(written):
                add('VALUE', '%s needs %s %s' % (entry['title'], 'an' if kind == 'stock' else 'a', words), e['key'], incomplete=True)
            elif entry['number'] is None:
                add('VALUE', 'The %s of %s is not a number: %s' % (words, entry['title'], c.clean_text(written)), e['key'], error=True)
    by_key = {e['key']: e for e in drawn}

    def expression(text: str, label: str, key: str, missing: str) -> Expression | None:
        if not text:
            add('EXPRESSION', missing, key, incomplete=True)
            return None
        try:
            read = Expression(text)
        except ExpressionError as error:
            add('EXPRESSION', '%s%s does not read: %s' % (label[0].upper(), label[1:], error), key, error=True)
            return None
        for symbol in read.symbols:
            if symbol != 'time' and symbol not in symbols:
                add('EXPRESSION', '%s reads %s, which is not a stock, an auxiliary or a constant' % (label, symbol), key, error=True)
        return read
    auxiliaries = [e for e in drawn if e['kind'] == 'auxiliary']
    formulas = [expression(e['formula'], 'the formula of ' + e['title'], e['key'], e['title'] + ' needs a formula') for e in auxiliaries]
    order, loop = reading_order([(e['symbol'] if symbols.get(e['symbol']) is e else '', f.symbols if f else ()) for e, f in zip(auxiliaries, formulas)])
    if loop:
        add('CYCLE', 'The auxiliaries read each other in a loop: ' + ' to '.join(loop), symbols[loop[0]]['key'], error=True)
    flows: list[dict[str, Any]] = []
    for k, f in enumerate(flows_in):
        name, kind = c.clean_text(f.get('name')) or 'Flow %d' % (k + 1), c.clean_text(f.get('kind')).lower()
        if kind in KINDS:
            add('OUTSIDE', 'A connector must not have the kind ' + kind, f['key'], error=True)
        elif kind and kind != 'flow':
            add('KIND', 'Unknown kind: ' + c.clean_text(f.get('kind')), f['key'], error=True)
        a, z = by_key.get(f.get('from')), by_key.get(f.get('to'))
        ends = [e is not None and e['kind'] in ('stock', 'cloud') for e in (a, z)]
        fault = (('both ends of a flow must be a stock or a cloud', 'an end is not a stock or a cloud') if not all(ends)
                 else ('a flow must join two different elements', 'it starts and ends at the same element') if a is z
                 else ('a flow between two clouds changes nothing', 'cloud to cloud') if a['kind'] == z['kind'] == 'cloud' else None)
        if fault:
            add('FLOW', '%s: %s' % (name, fault[0]), f['key'], error=True)
            left_out.append('Flow not drawn (%s): %s%s' % (fault[1], name, fields(f)))
            continue
        unused(f, name, 'flow')
        rate = c.clean_text(f.get('rate'))
        flows.append({'key': f['key'], 'number': k + 1, 'name': c.clean_text(f.get('name')), 'label': name, 'from': a, 'to': z, 'rate': rate,
                      'unit': c.clean_text(f.get('unit')),
                      'note': c.clean_text(f.get('note')), 'expression': expression(rate, 'the rate of ' + name, f['key'], name + ' needs a rate')})
        if a['kind'] == z['kind'] and a['unit'] and z['unit'] and c.squash_text(a['unit']) != c.squash_text(z['unit']):
            add('UNIT', '%s joins stocks in different units: %s and %s' % (name, a['unit'], z['unit']), f['key'])
    stocks = [e for e in drawn if e['kind'] == 'stock']
    if not stocks:
        add('EMPTY', 'No stock is written', None)
    step, horizon, every, steps = _options(options, add)
    result = {'elements': drawn, 'flows': flows, 'left_out': left_out, 'issues': issues, 'step': step, 'horizon': horizon, 'steps': steps, 'every': every,
              'values': None}
    if stocks and not any(i['severity'] == 'error' or i.get('incomplete') for i in issues):
        at = {stock['key']: i for i, stock in enumerate(stocks)}
        model = {'stocks': [{**stock, 'initial': stock['number']} for stock in stocks], 'constants': {e['symbol']: e['number'] for e in drawn
                if e['kind'] == 'constant' and e['symbol']},
                 'formulas': [(auxiliaries[i]['symbol'], 'the formula of ' + auxiliaries[i]['title'], formulas[i]) for i in order],
                 'flows': [(at.get(f['from']['key']), at.get(f['to']['key']), 'the rate of ' + f['label'], f['expression']) for f in flows]}
        try:
            result['values'] = simulate(model, step, steps)
        except ExpressionError as error:
            add('SIMULATION', str(error), None, error=True)
    return result


def _options(options: Mapping[str, Any], add: Any) -> tuple[float | None, float | None, int, int]:
    """The step, the horizon, the steps between two rows and the number of steps."""
    numbers: list[float | None] = []
    for name in ('step', 'horizon'):
        written = c.clean_text(options.get(name))
        number = read_number(options.get(name))
        if not written:
            add('OPTION', name + ' needs a number', None, incomplete=True)
        elif number is None or number <= 0:
            add('OPTION', '%s must be a number above zero, not %s' % (name, written), None, error=True)
            number = None
        numbers.append(number)
    step, horizon = numbers
    steps = 0
    if step is not None and horizon is not None:
        many = horizon / step
        steps = math.floor(many + 0.5) if math.isfinite(many) else 0
        if steps < 1 or abs(many - steps) > WHOLE * steps:
            add('OPTION', 'horizon must be a whole number of steps: %s divided by %s is %s' % (number_text(horizon), number_text(step), number_text(many)
                                                                                               if math.isfinite(many) else 'too large'),
                None, error=True)
            steps = 0
        elif steps > MAX_STEPS:
            add('OPTION', '%d steps are more than the limit of %d; nothing is cut short' % (steps, MAX_STEPS), None, error=True)
            steps = 0
    written, every = c.clean_text(options.get('report_every')), max(1, math.ceil(steps / 10))
    if written:
        number = read_number(options.get('report_every'))
        if number is None or number < 1 or number != math.floor(number):
            add('OPTION', 'report_every must be a whole number of steps of at least 1, not ' + written, None, error=True)
        else:
            every = int(number)
            rows = len(sampled(steps, every)) if steps else 0
            if rows > MAX_ROWS:
                add('OPTION', 'report_every %d gives %d rows, more than the limit of %d' % (every, rows, MAX_ROWS), None, error=True)
    return step, horizon, every, steps


def caption(result: Mapping[str, Any]) -> str:
    if result['values'] is None:
        return 'not simulated'
    return 'simulated, RK4, step %s, horizon %s, %s' % (number_text(result['step']), number_text(result['horizon']), c.plural(result['steps'], 'step'))


# ---- the diagram -------------------------------------------------------------------------------------------------------------------------------------------

def _whole(text: str, size: float) -> int:
    return math.ceil(s.estimate(text, size))


def _word(text: str, size: float) -> int:
    return math.ceil(c.widest_word(text, size))


def _sized(node: dict[str, Any]) -> None:
    """Section 4: the lines and the size of a stock or a cloud."""
    if node['kind'] == 'cloud':
        node['width'] = max(CLOUD_W, _word(node['title'], SMALL) + 8)
        rows = s.wrap(node['title'], node['width'] - 8, SMALL) if node['title'] else []
        node.update(rows=rows, height=CLOUD_H + (4 + SMALL_LINE * len(rows) if rows else 0), shape=(CLOUD_W, CLOUD_H))
        return
    value = ('initial %s %s' % (number_text(node['number']), node['unit'])).strip() if node['number'] is not None else ''
    symbol = 'symbol ' + node['symbol'] if node['symbol'] and node['symbol'] != node['title'] else ''
    lines = [(t, size, step, extra) for t, size, step, extra in ((node['title'], TITLE, TITLE_LINE, {'font-weight': 700}), (value, TEXT, TEXT_LINE, {}),
                                                                 (symbol, SMALL, SMALL_LINE, {'opacity': 0.75})) if t]
    node['width'] = max(STOCK_W, max(_word(t, size) for t, size, _step, _extra in lines) + 2 * PAD)
    node['lines'] = [(row, size, step, extra) for t, size, step, extra in lines for row in s.wrap(t, node['width'] - 2 * PAD, size)]
    node['height'] = max(STOCK_H, 2 * PAD + sum(step for _row, _size, step, _extra in node['lines']))
    node['shape'] = (node['width'], node['height'])


def layers(keys: Sequence[str], flows: Sequence[tuple[str, str]]) -> dict[str, int]:
    """Section 5: each node in the layer after the latest of those its flows come from; a flow that closes a cycle on a depth-first walk in the order
    written does not count."""
    out: dict[str, list[int]] = {k: [] for k in keys}
    for i, (a, _z) in enumerate(flows):
        out[a].append(i)
    aside: set[int] = set()
    state: dict[str, int] = {}                                              # 1 while a node is on the path, 2 when its walk has finished
    finished: list[str] = []
    for root in keys:
        if root in state:
            continue
        state[root] = 1
        walk = [(root, iter(out[root]))]
        while walk:
            node, rest = walk[-1]
            i = next(rest, None)
            if i is None:
                walk.pop()
                state[node] = 2
                finished.append(node)
                continue
            to = flows[i][1]
            if state.get(to) == 1:
                aside.add(i)
            elif to not in state:
                state[to] = 1
                walk.append((to, iter(out[to])))
    layer = {k: 0 for k in keys}
    for node in reversed(finished):
        for i in out[node]:
            if i not in aside:
                layer[flows[i][1]] = max(layer[flows[i][1]], layer[node] + 1)
    return layer


def _place(nodes: Sequence[dict[str, Any]], flows: Sequence[dict[str, Any]]) -> tuple[float, float]:
    """Sections 5 to 7: gives every node its place and every flow its route; returns the right edge and the bottom of the diagram."""
    if not nodes:
        return LEFT, DIAGRAM
    layer = layers([n['key'] for n in nodes], [(f['from']['key'], f['to']['key']) for f in flows])
    columns: list[list[dict[str, Any]]] = [[] for _ in range(max(layer.values()) + 1)]
    for n in nodes:
        columns[layer[n['key']]].append(n)
    last = len(columns)
    uses = [0] * (last + 1)
    for f in flows:
        a, z = layer[f['from']['key']], layer[f['to']['key']]
        f['round'] = z != a + 1
        if f['round']:
            f['gaps'] = (a + 1, z)
            f['channels'] = []
            for g in f['gaps']:
                uses[g] += 1
                f['channels'].append(uses[g])
    starts: list[float] = []
    x, low = LEFT, DIAGRAM
    for k in range(last + 1):
        starts.append(x)
        x += (GAP_END if k in (0, last) else GAP_MID) + CHANNEL * uses[k]
        if k < last:
            width, y = max(n['width'] for n in columns[k]), DIAGRAM
            for n in columns[k]:
                n['x'], n['y'] = x + (width - n['width']) / 2, y
                n['shape_x'] = n['x'] + (n['width'] - n['shape'][0]) / 2
                low = max(low, y + n['height'])
                y += n['height'] + NODE_GAP
            x += width
    leaving: dict[str, list[dict[str, Any]]] = {}
    entering: dict[str, list[dict[str, Any]]] = {}
    for f in flows:
        leaving.setdefault(f['from']['key'], []).append(f)
        entering.setdefault(f['to']['key'], []).append(f)
    for n in nodes:
        for side, ports, edge in (('start', leaving, n['shape'][0]), ('end', entering, 0.0)):
            own = ports.get(n['key'], [])
            for j, f in enumerate(own):
                f[side] = (n['shape_x'] + edge, n['y'] + n['shape'][1] * (j + 1) / (len(own) + 1))
    bottom, lanes = low, 0
    for f in flows:
        a, z = f['start'], f['end']
        if not f['round']:
            f['route'] = [a, z]
            f['middle'], f['along'] = ((a[0] + z[0]) / 2, (a[1] + z[1]) / 2), c.unit(a, z)
            continue
        bottom = low + LANE_FIRST + LANE * lanes
        lanes += 1
        x0, x1 = (starts[g] + CHANNEL * k for g, k in zip(f['gaps'], f['channels']))
        f['route'] = [a, (x0, a[1]), (x0, bottom), (x1, bottom), (x1, z[1]), z]
        f['middle'], f['along'] = ((x0 + x1) / 2, bottom), (1.0 if x1 >= x0 else -1.0, 0.0)
    return x, bottom


def _pipe(f: Mapping[str, Any]) -> dict[str, Any]:
    route, (mx, my), (ex, ey) = f['route'], f['middle'], f['along']
    into = c.unit(route[-2], route[-1])
    tip = route[-1]
    points = [*route[:-1], (tip[0] - 9 * into[0], tip[1] - 9 * into[1])]
    d = 'M' + 'L'.join('%s,%s' % (s._n(c.half_up(x)), s._n(c.half_up(y))) for x, y in points)
    near = lambda along, across: (c.half_up(mx + along * ex + across * ey), c.half_up(my + along * ey - across * ex))
    centre = near(0, 0)
    up = 20.0 if ex >= 0 else -20.0                                          # the side of the pipe that points up
    tx, ty = near(0, up)
    prims = [s.path(d, 'none', PIPE, 10), s.path(d, 'none', WATER, 6), c.arrow_head((c.half_up(tip[0]), c.half_up(tip[1])), into, 10.0, 5.0, c.SLATE),
             s.polygon([centre, near(8, 6), near(8, -6)], VALVE, VALVE, 1), s.polygon([centre, near(-8, 6), near(-8, -6)], VALVE, VALVE, 1),
             s.oval(tx - 11, ty - 11, 22.0, 22.0, '#ffffff', c.SLATE, 1.2), s.label('F%d' % f['number'], tx, ty + 4, SMALL, **{'text-anchor': 'middle',
                     'font-weight': 700})]
    around = [(x + k, y + k) for x, y in route for k in (-5, 5)] + [(mx + k, my + k) for k in (-11, 11)] + [(tx + k, ty + k) for k in (-16, 16)]
    return s.item(f['key'], c.extent(around), prims, 'relations')


def _node(n: Mapping[str, Any]) -> dict[str, Any]:
    x, y, middle = n['x'], n['y'], n['x'] + n['width'] / 2
    if n['kind'] == 'cloud':
        left = n['shape_x']
        f = lambda *values: tuple(s._n(v) for v in values)
        d = 'M%s,%sH%sA20,20 0 1 0 %s,%sH%sA12.5,12.5 0 0 0 %s,%sZ' % f(left + 42.5, y + 20, left + 39.35, left + 20, y + CLOUD_H, left + 42.5, left + 42.5,
                                                                        y + 20)
        prims = [s.path(d, c.PALE, c.SLATE, 1.5, '5 3')]
        prims += [s.label(row, middle, y + CLOUD_H + 4 + SMALL - 1 + SMALL_LINE * j, SMALL, **{'text-anchor': 'middle'}) for j, row in enumerate(n['rows'])]
    else:
        prims = [s.rounded(x, y, n['width'], n['height'], '#ffffff', c.SLATE, 4, 1.5)]
        at = y + PAD
        for row, size, step, extra in n['lines']:
            prims.append(s.label(row, middle, at + size - 1, size, **{'text-anchor': 'middle', **extra}))
            at += step
    return s.item(n['key'], (x, y, n['width'], n['height']), prims)


def _circle(e: Mapping[str, Any], x: float, y: float) -> tuple[dict[str, Any], float, float]:
    """Section 8: an auxiliary or a constant at ``x``, ``y``; returns the item, its width and its height."""
    rows = s.wrap(e['title'], CIRCLE_WRAP, TITLE)
    size = max(CIRCLE, max(_whole(row, TITLE) for row in rows) + CIRCLE_PAD, TITLE_LINE * len(rows) + CIRCLE_PAD)
    if e['kind'] == 'auxiliary':
        under = [('= ' + e['formula']).strip(), e['unit']]
    else:
        under = [('= %s %s' % (number_text(e['number']), e['unit'])).strip() if e['number'] is not None else e['unit']]
    under = [row for t in [*under, 'symbol ' + e['symbol'] if e['symbol'] and e['symbol'] != e['title'] else ''] if t
             for row in s.wrap(t, max(size, UNDER_WRAP), SMALL)]
    width, height = max([size, *(_whole(t, SMALL) for t in under)]), size + (4 + SMALL_LINE * len(under) if under else 0)
    middle, top = x + width / 2, y + size / 2 - TITLE_LINE * len(rows) / 2
    constant = e['kind'] == 'constant'
    prims = [s.oval(middle - size / 2, y, size, size, '#ffffff' if constant else c.PALE, c.SLATE, 1.5, '4 3' if constant else None)]
    prims += [s.label(row, middle, top + TITLE - 1 + TITLE_LINE * j, TITLE, **{'text-anchor': 'middle', 'font-weight': 600}) for j, row in enumerate(rows)]
    prims += [s.label(t, middle, y + size + 4 + SMALL - 1 + SMALL_LINE * j, SMALL, **{'text-anchor': 'middle', 'opacity': 0.85}) for j, t in enumerate(under)]
    return s.item(e['key'], (x, y, width, height), prims), width, height


# ---- the tables, the plots and the lists -------------------------------------------------------------------------------------------------------------------

def _row(x: float, y: float, widths: Sequence[float], height: float, cells: Sequence[Sequence[str]], head: bool, right_from: int = 99, bold_first: bool = False,
         inside: float = 6) -> list[dict[str, Any]]:
    """One row of a table: the text 6 from the sides and ``inside`` from the top, the columns from ``right_from`` on are right aligned."""
    size, step = (SMALL, SMALL_LINE) if head else (TEXT, TEXT_LINE)
    prims: list[dict[str, Any]] = []
    for i, (rows, width) in enumerate(zip(cells, widths)):
        prims.append(s.rounded(x, y, width, height, c.PALE if head else '#ffffff', c.RULE, 4, 1))
        extra: dict[str, Any] = {'font-weight': 700} if head else {'font-weight': 600} if bold_first and i == 0 else {}
        if i >= right_from:
            extra['text-anchor'] = 'end'
        prims += [s.label(row, x + width - 6 if i >= right_from else x + 6, y + inside + size - 1 + step * j, size, **extra) for j, row in enumerate(rows)]
        x += width
    return prims


def _flow_table(flows: Sequence[Mapping[str, Any]], y: float) -> dict[str, Any]:
    heads = ('Flow', 'From', 'To', 'Rate', 'Unit')
    rows = [[('F%d %s' % (f['number'], f['name'])).strip(), f['from']['title'] or 'cloud', f['to']['title'] or 'cloud', f['rate'], f['unit']] for f in flows]
    widths = [max(least, *(_word(row[i], TEXT) + 12 for row in rows)) for i, least in enumerate((140.0, 130.0, 130.0, 220.0, 100.0))]
    prims, at = _row(LEFT, y, widths, 24.0, [[h] for h in heads], True), y + 24
    for row in rows:
        cells = [s.wrap(t, w - 12, TEXT) for t, w in zip(row, widths)]
        height = max(24.0, 12 + TEXT_LINE * max(len(rows_) for rows_ in cells))
        prims += _row(LEFT, at, widths, height, cells, False, bold_first=True)
        at += height
    return s.item('view', (LEFT, y, sum(widths), at - y), prims)


def _named(stock: Mapping[str, Any]) -> str:
    return stock['title'] + (' (%s)' % stock['unit'] if stock['unit'] else '')


def _result_table(result: Mapping[str, Any], stocks: Sequence[Mapping[str, Any]], y: float) -> dict[str, Any]:
    shown = sampled(result['steps'], result['every'])
    rows = [[str(k), number_text(k * result['step']), *(number_text(v) for v in result['values'][k])] for k in shown]
    heads = ['step', 'time', *(_named(stock) for stock in stocks)]
    widths = [max(48.0 if i == 0 else 64.0 if i == 1 else 88.0, _word(head, SMALL) + 12, max(_whole(row[i], TEXT) for row in rows) + 12)
              for i, head in enumerate(heads)]
    cells = [[head] if i < 2 else s.wrap(head, widths[i] - 12, SMALL) for i, head in enumerate(heads)]
    height = max(24.0, 12 + SMALL_LINE * max(len(rows_) for rows_ in cells))
    prims, at = _row(LEFT, y, widths, height, cells, True, 2), y + height
    for row in rows:
        prims += _row(LEFT, at, widths, 24.0, [[t] for t in row], False, 2, inside=5)
        at += 24
    return s.item('view', (LEFT, y, sum(widths), at - y), prims)


def _plots(result: Mapping[str, Any], stocks: Sequence[Mapping[str, Any]], y: float) -> list[dict[str, Any]]:
    steps = result['steps']
    every = max(1, steps // MAX_POINTS)
    while len(range(0, steps, every)) + 1 > MAX_POINTS:
        every += 1
    points = sampled(steps, every)
    out: list[dict[str, Any]] = []
    x, tall = LEFT, 0.0
    for i, stock in enumerate(stocks):
        values = [result['values'][k][i] for k in points]
        low, high = min(values), max(values)
        span, time = 'value %s to %s' % (number_text(low), number_text(high)), 'time 0 to ' + number_text(result['horizon'])
        width = max(PANEL_W, _word(_named(stock), TEXT) + 2 * PAD, _whole(span, SMALL) + 2 * PAD, _whole(time, SMALL) + 2 * PAD)
        rows = s.wrap(_named(stock), width - 2 * PAD, TEXT)
        under = y + PAD + TEXT_LINE * len(rows) + 4
        ax, ay = x + (width - PLOT_W) / 2, under + SMALL_LINE + 6
        at = lambda k, v: (c.half_up(ax + k / steps * PLOT_W), c.half_up(ay + PLOT_H - ((v - low) / (high - low) if high > low else 0.5) * PLOT_H))
        d = 'M' + 'L'.join('%s,%s' % (s._n(px), s._n(py)) for px, py in (at(k, v) for k, v in zip(points, values)))
        height = ay + PLOT_H + 6 + SMALL_LINE + PAD - y
        prims = [s.rounded(x, y, width, height, '#ffffff', c.RULE, 4, 1)]
        prims += [s.label(row, x + PAD, y + PAD + TEXT - 1 + TEXT_LINE * j, TEXT, **{'font-weight': 700}) for j, row in enumerate(rows)]
        prims += [s.label(span, x + PAD, under + SMALL - 1, SMALL), s.box(ax, ay, PLOT_W, PLOT_H, c.STRIP, c.RULE, 1), s.path(d, 'none', CURVE, 1.5),
                  s.label(time, x + PAD, ay + PLOT_H + 6 + SMALL - 1, SMALL)]
        out.append(s.item('view', (x, y, width, height), prims))
        x, tall = x + width + PLOT_GAP, max(tall, height)
        if i % IN_ROW == IN_ROW - 1:
            x, y, tall = LEFT, y + tall + PLOT_GAP, 0.0
    return out


def _lists(result: Mapping[str, Any]) -> list[tuple[str, list[str]]]:
    reasons = [i['message'] for i in result['issues'] if i['severity'] == 'error' or i.get('incomplete') or i['code'] == 'SBN-STOCKFLOW-EMPTY']
    notes = ['%s: %s' % (e['title'] or 'cloud', e['note']) for e in result['elements'] if e['note']] + ['%s: %s' % (f['label'], f['note'])
            for f in result['flows'] if f['note']]
    return [(title, rows) for title, rows in (('Not simulated', reasons), ('Notes', notes), ('Not drawn', result['left_out'])) if rows]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    setting = lambda record: {n: s.metadata(record, 'x_stock').get(n) for n in ('kind', *FIELDS)}
    flows_in = []
    for r in relations:
        if r.role == 'assoc':
            a, z = c.ends_of(r)
            flows_in.append({'key': r.id, 'from': a, 'to': z, **setting(r)})
    result = analyse([{'key': e.id, 'title': c.written_title(e), 'members': member_ids(e), **setting(e)} for e in elements if e.role == 'object'], flows_in,
                     s.options(view))
    c.report(result['issues'], view, diagnostics)
    if not elements:
        return None
    nodes = [e for e in result['elements'] if e['kind'] in ('stock', 'cloud')]
    stocks = [e for e in nodes if e['kind'] == 'stock']
    for n in nodes:
        _sized(n)
    right, y = _place(nodes, result['flows'])
    text = caption(result)
    strip = _whole(text, TITLE) + 16
    content = [_pipe(f) for f in result['flows']] + [_node(n) for n in nodes]
    content.append(c.caption_strip(text, LEFT, TOP))

    def heading(words: str, at: float) -> float:
        content.append(s.item('view', (LEFT, at, _whole(words, HEADING) + 4, 18.0), [s.label(words, LEFT, at + 14, HEADING, **{'font-weight': 700})]))
        return at + 26
    wide = max(LEAST, right - LEFT, strip)
    circles = [e for e in result['elements'] if e['kind'] in ('auxiliary', 'constant')]
    if circles:
        limit, x, tall = LEFT + max(LEAST, right - LEFT), LEFT, 0.0
        y = heading('Auxiliaries and constants', y + 24)
        for e in circles:
            item, width, height = _circle(e, x, y)
            if x > LEFT and x + width > limit:
                x, y, tall = LEFT, y + tall + 16, 0.0
                item, width, height = _circle(e, x, y)
            content.append(item)
            wide = max(wide, x + width - LEFT)
            x, tall = x + width + 24, max(tall, height)
        y += tall

    def put(item: dict[str, Any]) -> float:
        nonlocal wide
        content.append(item)
        b = item['bounds']
        wide = max(wide, b['x'] + b['width'] - LEFT)
        return b['y'] + b['height']
    if result['flows']:
        y = put(_flow_table(result['flows'], heading('Flows', y + 24)))
    if result['values'] is not None:
        y = put(_result_table(result, stocks, heading('Results', y + 24)))
        y = max(put(plot) for plot in _plots(result, stocks, y + 16))
    for title, entries in _lists(result):
        y += 16
        prims, at = [s.label(title, LEFT, y + 14, HEADING, **{'font-weight': 700})], y + 24
        for entry in entries:
            rows = s.wrap(entry, wide - 16, SMALL)
            prims += [s.label(row, LEFT + 8, at + SMALL - 1 + SMALL_LINE * j, SMALL) for j, row in enumerate(rows)]
            at += SMALL_LINE * len(rows) + 2
        content.append(s.item('view', (LEFT, y, wide, at - y), prims))
        y = at
    # the box of a note stands at the right; its drawing stays at its written position, or where the view's grid puts it, as the reference drawings of
    # this type have it
    notes = zip(c.moved_notes(view, elements, LEFT + wide + 24, TOP), c.grid_notes(view, elements))
    return content + [{**note, 'primitives': card['primitives']} for note, card in notes], None
