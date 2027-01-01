##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Scenario calculations, ``scenario.calc@1`` (``rendering-scenario-calc.md``, the rules in ``SCENARIO-CALC-RULES.md``).

Inputs and formulas written by the author, computed once as written (the base) and once for each scenario that sets some inputs to other numbers; sweeps of one
input with a small plot; and values another tool gave, drawn beside the computed ones and never used. What cannot be computed reads ``n/a`` with the reason
under the picture. The formulas are read and computed by :class:`Formula`, a small language of numbers, names, ``+ - * / ^``, parentheses and ten functions;
nothing of the host can be reached from it."""

from __future__ import annotations

import math
import re
from collections import deque
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any, Callable, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .proc_support import clean_text, widest_word, wrap_text

LEGEND = 'A value in bold and shaded is set by the scenario; the others are the base values.'
KINDS = ('input', 'calc', 'sweep', 'override', 'observed')
MAX_LENGTH, MAX_DEPTH, MAX_POINTS, DOTS = 500, 64, 200, 40
AXIS, CURVE, FAINT = '#1e293b', '#2563eb', {'opacity': 0.8}
AREA_W, AREA_H = 248.0, 156.0
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
NUMBER = re.compile(r'-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')
TOKEN = re.compile(r'\s*(?:([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)|([A-Za-z_][A-Za-z0-9_]*)|([-+*/^(),]))')


# Numbers ------------------------------------------------------------------------------------------------------------------------------------------------------

def _spelled(d: Decimal, top: int) -> str:
    """Plain from 0.000001 up to (not including) ten to the power ``top``, else with an exponent; never ``-0``."""
    if not d:
        return '0'
    d = d.normalize()
    power = d.adjusted()
    return format(d, 'f') if -7 < power < top else '%se%+d' % (format(d.scaleb(-power), 'f'), power)


def six_digits(value: float) -> Decimal:
    return Context(prec=6, rounding=ROUND_HALF_UP).create_decimal(Decimal(value))


def format_number(value: float) -> str:
    """A computed number as it is drawn: six significant digits."""
    return _spelled(six_digits(value), 15)


def read_number(value: Any) -> tuple[float, str] | None:
    """A number written in the document and how it is drawn (as written), or None."""
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, (int, float)):
            number, text = float(value), _spelled(Decimal(repr(value)), 21) if math.isfinite(value) else ''
        elif isinstance(value, str) and NUMBER.fullmatch(value.strip()):
            number, text = float(value), value.strip()
        else:
            return None
    except OverflowError:
        return None
    return (number, text) if math.isfinite(number) else None


# Formulas -----------------------------------------------------------------------------------------------------------------------------------------------------

class FormulaError(ValueError):
    """The text is not a formula; ``at`` is the character, counted from 1."""

    def __init__(self, message: str, at: int):
        super().__init__(message)
        self.at = at


class NotComputed(ArithmeticError):
    """The formula has no value for these numbers; the message is the reason."""


def _divide(a: float, b: float) -> float:
    if b == 0:
        raise NotComputed('division by zero')
    return a / b


def _ln(a: float) -> float:
    if a <= 0:
        raise NotComputed('the logarithm of a number that is not positive')
    return math.log(a)


def _sqrt(a: float) -> float:
    if a < 0:
        raise NotComputed('the square root of a negative number')
    return math.sqrt(a)


def _round(a: float) -> float:
    """To the nearest whole number, a half away from zero."""
    low = math.floor(abs(a))
    return math.copysign(low + (abs(a) - low >= 0.5), a)


FUNCTIONS: Mapping[str, tuple[Callable[..., float], int | None]] = {                  # the number of arguments, None for one or more
    'min': (lambda *a: min(a), None), 'max': (lambda *a: max(a), None), 'abs': (abs, 1), 'sqrt': (_sqrt, 1), 'exp': (math.exp, 1), 'ln': (_ln, 1),
    'floor': (math.floor, 1), 'ceil': (math.ceil, 1), 'round': (_round, 1), 'pow': (math.pow, 2)}
OPERATORS: Mapping[str, Callable[..., float]] = {
    '+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': _divide, '^': math.pow}


class Formula:
    """A formula read once into steps for a stack: ``reads`` are the names it uses in the order of their first use."""

    def __init__(self, text: str):
        if len(text) > MAX_LENGTH:
            raise FormulaError('The expression is longer than %d characters.' % MAX_LENGTH, MAX_LENGTH + 1)
        self.steps: list[tuple[Any, ...]] = []                       # ('number', v), ('name', n) or ('apply', function, number of arguments)
        self._tokens: list[tuple[str, str, int]] = []
        self._next = self._depth = 0
        at, end = 0, len(text.rstrip())
        while at < end:
            found = TOKEN.match(text, at)
            if not found:
                at += len(text[at:]) - len(text[at:].lstrip())
                raise FormulaError('The character %s is not allowed.' % text[at], at + 1)
            kind = ('number', 'name', 'sign')[found.lastindex - 1]
            self._tokens.append((kind, found.group(found.lastindex), found.start(found.lastindex) + 1))
            at = found.end()
        self._tokens.append(('end', '', end + 1))
        self._sum()
        if self._tokens[self._next][0] != 'end':
            self._unexpected()
        self.reads = list(dict.fromkeys(step[1] for step in self.steps if step[0] == 'name'))

    def _unexpected(self) -> None:
        kind, text, at = self._tokens[self._next]
        raise FormulaError('The expression ends where a value was expected.' if kind == 'end' else '%s is not expected here.' % text, at)

    def _take(self, signs: str) -> str:
        kind, text, _at = self._tokens[self._next]
        if kind != 'sign' or text not in signs:
            return ''
        self._next += 1
        return text

    def _close(self) -> None:
        if not self._take(')'):
            kind, _text, at = self._tokens[self._next]
            if kind == 'end':
                raise FormulaError('A closing parenthesis is missing.', at)
            self._unexpected()

    def _apply(self, function: Callable[..., float], arguments: int) -> None:
        self.steps.append(('apply', function, arguments))

    def _sum(self) -> None:
        self._product()
        while sign := self._take('+-'):
            self._product()
            self._apply(OPERATORS[sign], 2)

    def _product(self) -> None:
        self._signed()
        while sign := self._take('*/'):
            self._signed()
            self._apply(OPERATORS[sign], 2)

    def _signed(self) -> None:
        """A minus is applied after the power: ``-2^2`` is -4. Everything that nests passes here."""
        self._depth += 1
        if self._depth > MAX_DEPTH:
            raise FormulaError('The expression is nested too deeply.', self._tokens[self._next][2])
        if self._take('-'):
            self._signed()
            self._apply(lambda a: -a, 1)
        else:
            self._value()
            if self._take('^'):                                          # read from the right: 2^3^2 is 2^(3^2)
                self._signed()
                self._apply(OPERATORS['^'], 2)
        self._depth -= 1

    def _value(self) -> None:
        kind, text, at = self._tokens[self._next]
        if kind == 'number':
            self._next += 1
            number = float(text)
            if not math.isfinite(number):
                raise FormulaError('The number %s is too large.' % text, at)
            self.steps.append(('number', number))
        elif kind == 'name':
            self._next += 1
            if self._take('('):
                self._call(text, at)
            else:
                self.steps.append(('name', text))
        elif self._take('('):
            self._sum()
            self._close()
        else:
            self._unexpected()

    def _call(self, name: str, at: int) -> None:
        if name not in FUNCTIONS:
            raise FormulaError('%s is not a function.' % name, at)
        function, wanted = FUNCTIONS[name]
        self._sum()
        count = 1
        while self._take(','):
            self._sum()
            count += 1
        self._close()
        if wanted is not None and count != wanted:
            raise FormulaError('%s takes %s.' % (name, p.count_text(wanted, 'value', 'values')), at)
        self._apply(function, count)

    def compute(self, values: Mapping[str, float | None]) -> float:
        for name in self.reads:
            if values.get(name) is None:
                raise NotComputed('it reads %s, which has no value here' % name)
        stack: list[float] = []
        for step in self.steps:
            if step[0] == 'apply':
                arguments = stack[-step[2]:]
                del stack[-step[2]:]
                try:
                    result = float(step[1](*arguments))
                except NotComputed:
                    raise
                except (ArithmeticError, ValueError):
                    result = math.nan
                if not math.isfinite(result):
                    raise NotComputed('the result is not a finite number')
                stack.append(result)
            else:
                stack.append(step[1] if step[0] == 'number' else values[step[1]])
        return stack[0]


# What is written ----------------------------------------------------------------------------------------------------------------------------------------------

def _title(o: parse.Record) -> str:
    return s.text_of(o.props.get('title')) or 'Untitled'


def _with_unit(record: Mapping[str, Any]) -> str:
    return '%s (%s)' % (record['name'], record['unit']) if record['unit'] else record['name']


def _groups(reads: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """The names in groups that read each other (Tarjan, without recursion); a group stands after the groups it reads."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    waiting: set[str] = set()
    out: list[list[str]] = []
    for root in reads:
        if root in index:
            continue
        work = [(root, iter(reads[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        waiting.add(root)
        while work:
            name, following = work[-1]
            step = next(following, None)
            if step is None:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[name])
                if low[name] == index[name]:
                    cut = stack.index(name)
                    out.append(stack[cut:])
                    waiting.difference_update(stack[cut:])
                    del stack[cut:]
            elif step not in index:
                index[step] = low[step] = len(index)
                stack.append(step)
                waiting.add(step)
                work.append((step, iter(reads[step])))
            elif step in waiting:
                low[name] = min(low[name], index[step])
    return out


def _cycle(start: str, reads: Mapping[str, Sequence[str]], group: set[str]) -> list[str]:
    """The shortest way from a name back to itself, or nothing."""
    before: dict[str, str] = {}
    todo = deque([start])
    while todo:
        name = todo.popleft()
        for step in reads[name]:
            if step == start:
                way = [name]
                while way[-1] != start:
                    way.append(before[way[-1]])
                return [*reversed(way), start]
            if step in group and step not in before:
                before[step] = name
                todo.append(step)
    return []


class Model:
    """Everything read from the drawing, the computed columns and the lines of what is not drawn."""

    def __init__(self, elements: Sequence[parse.Record], issues: p.Issues):
        self.issues, self.not_drawn = issues, []
        held = p.Holding(elements)
        self.meta = {e.id: p.setting(e, 'x_scenario') for e in (*held.containers, *held.objects)}
        for key in held.nested:
            issues.wrong('OUTSIDE', 'A scenario cannot be inside a scenario', key)
        for key in held.inside_object:
            issues.wrong('OUTSIDE', 'Nothing can be inside an object', key)
        outside = self._kinds(held)
        self.inputs: dict[str, dict[str, Any]] = {}
        self.claimed: set[str] = set()                                   # the names of inputs, with or without a value
        for o in outside['input']:
            self._input(o)
        self.calcs: dict[str, dict[str, Any]] = {}
        for o in outside['calc']:
            self._calc(o)
        self.order = self._order()
        self.scenarios: list[dict[str, Any]] = []
        for c in held.containers:
            self._scenario(c, held.held[c.id])
        for key, title in p.repeated_titles((c['key'], c['title']) for c in self.scenarios):
            issues.warn('SCENARIO', 'Two scenarios have the same title: %s' % title, key)
        self.observed: dict[tuple[int, str], dict[str, Any]] = {}            # by column (0 is the base) and calculation
        place = {c['key']: k for k, c in enumerate(self.scenarios, 1)}
        for o in held.objects:
            column = place.get(held.holder[o.id]) if o.id in held.holder else 0
            if column is not None and self._kind(o) == 'observed':
                self._observed(o, column)
        self.sweeps: list[dict[str, Any]] = []
        for o in outside['sweep']:
            self._sweep(o)
        self.titles = ['Base', *(c['title'] for c in self.scenarios)]
        base: dict[str, float | None] = {name: i['value'][0] for name, i in self.inputs.items()}
        self.columns = [self._column(title, {**base, **sets}) for title, sets in
                        zip(self.titles, ({}, *({n: v[0] for n, v in c['sets'].items()} for c in self.scenarios)))]
        for k, sweep in enumerate(self.sweeps, 1):
            sweep['label'] = sweep['title'] or 'Sweep %d' % k
            self._points(sweep, base)
        if not self.inputs and not outside['input']:
            issues.warn('EMPTY', 'No input is written')
        if not self.calcs and not outside['calc']:
            issues.warn('EMPTY', 'No calculation is written')

    def _kind(self, o: parse.Record) -> str:
        return clean_text(self.meta[o.id].get('kind'))

    def _kinds(self, held: p.Holding) -> dict[str, list[parse.Record]]:
        """The objects that no scenario holds, by kind; what stands in the wrong place is listed."""
        out: dict[str, list[parse.Record]] = {kind: [] for kind in KINDS}
        for o in held.objects:
            kind = self._kind(o)
            if not kind:
                self.issues.missing('KIND', 'This element has no kind: it is not read', o.id)
                self.not_drawn.append('No kind written: ' + _title(o))
            elif kind not in KINDS:
                self.issues.wrong('KIND', 'The kind of an object must be one of %s' % ', '.join(KINDS), o.id)
                self.not_drawn.append('%s (kind written: %s)' % (_title(o), kind))
            elif o.id in held.holder and kind in ('input', 'calc', 'sweep'):
                self.issues.wrong('OUTSIDE', 'An input, a calculation and a sweep must stand outside every scenario', o.id)
                self.not_drawn.append('Inside a scenario, not read as %s: %s' % (kind, clean_text(self.meta[o.id].get('name')) or _title(o)))
            elif o.id not in held.holder:
                if kind == 'override':
                    self.issues.wrong('OUTSIDE', 'An override must stand inside a scenario', o.id)
                    self.not_drawn.append('Outside every scenario, not read as an override: ' + _title(o))
                out[kind].append(o)
        return out

    def _named(self, o: parse.Record, kind: str) -> str:
        """The name of an input or a calculation when it can be used."""
        name, code = clean_text(self.meta[o.id].get('name')), kind.upper()
        if not name:
            self.issues.missing(code, 'This %s has no name' % ('input' if kind == 'input' else 'calculation'), o.id)
            self.not_drawn.append('An %s with no name: %s' % (kind, _title(o)))
        elif not NAME.fullmatch(name):
            self.issues.wrong(code, '"%s" is not a valid name: a letter or _, then letters, digits or _' % name, o.id)
            self.not_drawn.append('%s not read: %s is not a valid name' % (kind.capitalize(), name))
        elif name in self.claimed or kind == 'calc' and name in self.calcs:
            self.issues.wrong(code, 'The name %s is already used' % name, o.id)
            self.not_drawn.append('%s left out (the name %s is already used): %s' % (kind.capitalize(), name, name))
        else:
            return name
        return ''

    def _common(self, o: parse.Record, name: str) -> dict[str, Any]:
        x = self.meta[o.id]
        return {'key': o.id, 'name': name, 'unit': clean_text(x.get('unit')), 'note': clean_text(x.get('note')), 'label': s.text_of(o.props.get('title'))}

    def _input(self, o: parse.Record) -> None:
        name = self._named(o, 'input')
        if not name:
            return
        self.claimed.add(name)
        raw = p.given(self.meta[o.id], 'value')
        value = read_number(raw)
        if value:
            self.inputs[name] = {**self._common(o, name), 'value': value}
        elif raw is None:
            self.issues.missing('INPUT', 'The input %s has no value' % name, o.id)
            self.not_drawn.append('Input left out (no value): ' + name)
        else:
            self.issues.wrong('INPUT', 'The value of %s is not a number' % name, o.id)
            self.not_drawn.append('Input left out (not a number: %s): %s' % (s.text_of(raw) or raw, name))

    def _calc(self, o: parse.Record) -> None:
        name = self._named(o, 'calc')
        if name:
            self.calcs[name] = {**self._common(o, name), 'formula': clean_text(self.meta[o.id].get('formula')), 'program': None, 'fault': ''}

    def _order(self) -> list[dict[str, Any]]:
        """The formulas are read; the calculations in an order in which each comes after what it reads. One with a fault has no value anywhere."""
        for c in self.calcs.values():
            if not c['formula']:
                c['fault'] = 'it has no formula'
                self.issues.missing('CALC', 'The calculation %s has no formula' % c['name'], c['key'])
                continue
            try:
                c['program'] = Formula(c['formula'])
            except FormulaError as fault:
                c['fault'] = 'its formula does not read: %s' % fault
                self.issues.wrong('CALC', 'The formula of %s does not read at character %d: %s' % (c['name'], fault.at, fault), c['key'])
                continue
            unknown = next((n for n in c['program'].reads if n not in self.claimed and n not in self.calcs), None)
            if unknown:
                c['fault'] = 'it reads %s, which is not defined' % unknown
                self.issues.wrong('CALC', '%s reads %s, which is neither an input nor a calculation' % (c['name'], unknown), c['key'])
        reads = {name: [n for n in c['program'].reads if n in self.calcs] if c['program'] else [] for name, c in self.calcs.items()}
        groups = _groups(reads)
        group_of = {name: set(group) for group in groups for name in group if len(group) > 1 or name in reads[name]}
        ways: dict[str, str] = {}
        for name, c in self.calcs.items():
            if name not in group_of:
                continue
            if name not in ways:
                way = _cycle(name, reads, group_of[name])
                for n in way:
                    ways.setdefault(n, ' reads '.join(way))
            if not c['fault']:
                c['fault'] = 'it is part of a cycle: ' + ways[name]
                self.issues.wrong('CALC', '%s is part of a cycle: %s' % (name, ways[name]), c['key'])
        self.not_drawn += ['Calculation not computed: %s (%s)' % (c['name'], c['fault']) for c in self.calcs.values() if c['fault']]
        return [self.calcs[name] for group in groups for name in group]

    def _scenario(self, c: parse.Record, members: Sequence[parse.Record]) -> None:
        x, title = self.meta[c.id], s.text_of(c.props.get('title'))
        kind = clean_text(x.get('kind'))
        if kind and kind != 'scenario':
            self.issues.wrong('KIND', 'The kind of a container must be scenario', c.id)
        if not title:
            self.issues.missing('SCENARIO', 'This scenario has no title: it is left out with what it holds', c.id)
            self.not_drawn.append('A scenario with no title')
            return
        sets: dict[str, tuple[float, str]] = {}
        notes = []
        for o in members:
            if self._kind(o) != 'override':
                continue
            y = self.meta[o.id]
            name, raw = clean_text(y.get('input')), p.given(y, 'value')
            value, of = read_number(raw), ''
            if not name:
                why = 'no input'
                self.issues.missing('OVERRIDE', 'This override has no input', o.id)
            elif name not in self.claimed:
                why = '%s is a calculation' % name if name in self.calcs else 'unknown input %s' % name
                self.issues.wrong('OVERRIDE', '%s is not an input' % name, o.id)
            elif name not in self.inputs:                                # the input was reported already
                why = '%s was left out' % name
            elif raw is None:
                why, of = 'no value', ' of ' + name
                self.issues.missing('OVERRIDE', 'The override of %s has no value' % name, o.id)
            elif not value:
                why, of = 'not a number: %s' % (s.text_of(raw) or raw), ' of ' + name
                self.issues.wrong('OVERRIDE', 'The value for %s is not a number' % name, o.id)
            elif name in sets:
                why = '%s is set twice' % name
                self.issues.wrong('OVERRIDE', '%s is set twice in this scenario' % name, o.id)
            else:
                sets[name] = value
                if note := clean_text(y.get('note')):
                    notes.append('%s, %s: %s' % (title, name, note))
                continue
            self.not_drawn.append('Override left out (%s)%s in %s' % (why, of, title))
        if not sets:
            self.issues.warn('SCENARIO', 'The scenario %s sets no input: it repeats the base' % title, c.id)
        own = clean_text(x.get('note'))
        self.scenarios.append({'key': c.id, 'title': title, 'sets': sets, 'notes': ['%s: %s' % (title, own)] * bool(own) + notes})

    def _observed(self, o: parse.Record, column: int) -> None:
        x = self.meta[o.id]
        calc, raw, tool = clean_text(x.get('calc')), p.given(x, 'value'), clean_text(x.get('tool'))
        value, of = read_number(raw), ' of ' + calc
        if not calc:
            why, of = 'no calculation', ''
            self.issues.missing('OBSERVED', 'This observed value has no calculation', o.id)
        elif calc not in self.calcs:
            why, of = '%s is not a calculation' % calc, ''
            self.issues.wrong('OBSERVED', '%s is not a calculation' % calc, o.id)
        elif raw is None:
            why = 'no value'
            self.issues.missing('OBSERVED', 'This observed value has no value', o.id)
        elif not value:
            why = 'not a number: %s' % (s.text_of(raw) or raw)
            self.issues.wrong('OBSERVED', 'The observed value of %s is not a number' % calc, o.id)
        elif not tool:
            why = 'no tool'
            self.issues.missing('OBSERVED', 'This observed value does not name the tool that gave it', o.id)
        elif (column, calc) in self.observed:
            why, of = 'a second one for %s' % calc, ''
            self.issues.wrong('OBSERVED', '%s already has an observed value in this column' % calc, o.id)
        else:
            self.observed[column, calc] = {'value': value, 'tool': tool, 'note': clean_text(x.get('note'))}
            return
        self.not_drawn.append('Observed value left out (%s)%s in %s' % (why, of, self.scenarios[column - 1]['title'] if column else 'the base'))

    def _sweep(self, o: parse.Record) -> None:
        x = self.meta[o.id]
        raw = {n: p.given(x, n) for n in ('from', 'to', 'step', 'points')}
        number = {n: read_number(v) for n, v in raw.items()}
        name, plot = clean_text(x.get('input')), clean_text(x.get('plot'))
        missing = 'an input is not written' if not name else next(('%s is not written' % n for n in ('from', 'to') if raw[n] is None), '')
        if not missing and raw['step'] is None and raw['points'] is None:
            missing = 'neither step nor points is written'
        why, points = '', []
        if not missing:
            if name not in self.claimed:
                why = '%s is not an input' % name
            elif raw['step'] is not None and raw['points'] is not None:
                why = 'both step and points are written'
            else:
                why = next(('%s is not a number' % n for n in ('from', 'to', 'step') if raw[n] is not None and not number[n]), '')
            if not why:
                why, points = self._range(number, raw['points'] is not None)
            if not why and plot and plot not in self.calcs:
                why = '%s is not a calculation' % plot
        if missing:
            self.issues.missing('SWEEP', 'This sweep is left out: %s' % missing, o.id)
        elif why:
            self.issues.wrong('SWEEP', 'This sweep is left out: %s' % why, o.id)
        elif name not in self.inputs:                                     # the input was reported already
            why = '%s was left out' % name
        if missing or why:
            self.not_drawn.append('Sweep left out: %s (%s)' % (_title(o), missing or why))
            return
        how = 'step %s (%s)' % (number['step'][1], p.count_text(len(points), 'point', 'points')) if number['step'] else '%d points' % len(points)
        self.sweeps.append({'key': o.id, 'title': s.text_of(o.props.get('title')), 'input': self.inputs[name], 'points': points,
                            'note': clean_text(x.get('note')),
                            'plot': self.calcs[plot] if plot else next((c for c in self.calcs.values() if not c['fault']), None),
                            'range': '%s from %s to %s, %s' % (name, number['from'][1], number['to'][1], how)})

    @staticmethod
    def _range(number: Mapping[str, tuple[float, str] | None], by_points: bool) -> tuple[str, list[float]]:
        """What is wrong with the range, or the points of it."""
        first, last = number['from'][0], number['to'][0]
        span = last - first
        if by_points:
            wanted = number['points'][0] if number['points'] else 0
            if wanted < 2 or wanted != math.floor(wanted):
                return 'points is not a whole number of at least 2', []
        if not span:
            return 'from and to are the same', []
        if not math.isfinite(span):
            return 'from and to are too far apart', []
        if by_points:
            count = wanted
        else:
            step = number['step'][0]
            if not step or (step > 0) != (span > 0):
                return 'step does not move from toward to', []
            steps = span / step + 1e-9
            count = math.floor(steps) + 1 if math.isfinite(steps) else math.inf
        if count > MAX_POINTS:
            return '%s are more than %d' % (_spelled(Decimal(count), 21) + ' points' if math.isfinite(count) else 'The points', MAX_POINTS), []
        count = int(count)
        if by_points:
            return '', [*(first + k * span / (count - 1) for k in range(count - 1)), last]
        return '', [first + k * step for k in range(count)]

    def _values(self, values: dict[str, float | None]) -> dict[str, tuple[str, bool]]:
        """Every calculation is computed into ``values``; the reasons of those with no value, and whether the reason is their own."""
        reasons: dict[str, tuple[str, bool]] = {}
        for c in self.order:
            values[c['name']] = None
            if c['fault']:
                continue
            try:
                values[c['name']] = c['program'].compute(values)
            except NotComputed as why:
                reasons[c['name']] = str(why), all(values.get(n) is not None for n in c['program'].reads)
        return reasons

    def _column(self, title: str, values: dict[str, float | None]) -> dict[str, float | None]:
        reasons = self._values(values)
        for name, c in self.calcs.items():
            if name in reasons:
                why, own = reasons[name]
                self.not_drawn.append('%s: %s not computed (%s)' % (title, name, why))
                if own:
                    self.issues.wrong('EVAL', '%s cannot be computed in %s: %s' % (name, title, why), c['key'])
        return values

    def _points(self, sweep: dict[str, Any], base: Mapping[str, float | None]) -> None:
        sweep['rows'] = []
        failed: dict[str, list[Any]] = {}                                # the number of points, the first one, its reason and whether any reason is its own
        for x in sweep['points']:
            values = {**base, sweep['input']['name']: x}
            for name, (why, own) in self._values(values).items():
                entry = failed.setdefault(name, [0, x, why, False])
                entry[0] += 1
                entry[3] = entry[3] or own
            sweep['rows'].append(values)
        for name in self.calcs:
            if name in failed:
                count, x, why, own = failed[name]
                line = '%s not computed at %d of %s (first at %s = %s: %s)' % (
                    name, count, p.count_text(len(sweep['points']), 'point', 'points'), sweep['input']['name'], format_number(x), why)
                self.not_drawn.append('%s: %s; the cell reads n/a' % (sweep['label'], line))
                if own:
                    self.issues.warn('EVAL', line, sweep['key'])

    def notes(self) -> list[str]:
        out = ['%s: %s' % (i['name'], i['note']) for i in (*self.inputs.values(), *self.calcs.values()) if i['note']]
        out += [line for c in self.scenarios for line in c['notes']]
        out += ['%s, observed %s: %s' % (self.titles[column], calc, v['note']) for (column, calc), v in self.observed.items() if v['note']]
        return out + ['%s: %s' % (w['label'], w['note']) for w in self.sweeps if w['note']]

    def caption(self) -> str:
        return ', '.join((p.count_text(len(self.inputs), 'input', 'inputs'), p.count_text(len(self.calcs), 'calculation', 'calculations'),
                          p.count_text(len(self.scenarios), 'scenario', 'scenarios')))


# The picture --------------------------------------------------------------------------------------------------------------------------------------------------

Cell = tuple[list[tuple[str, int, bool]], str]                          # the lines (text, size, bold) and the fill


def _shown(value: float | None) -> str:
    return 'n/a' if value is None else format_number(value)


def _table(rows: Sequence[Sequence[Cell]], y: float, centred: bool) -> tuple[list[dict[str, Any]], float, float]:
    """One item for each row; the width of the table and its bottom."""
    widths = []
    for k in range(len(rows[0])):
        lines = [ln for row in rows for ln in row[k][0]]
        widths.append(max(64.0, 12.0 + max(max(widest_word(t, size), min(p.whole(t, size), AREA_W)) for t, size, _bold in lines)))
    wide = sum(widths)
    out = []
    for row in rows:
        cells = [[(t, size, bold) for text, size, bold in lines for t in wrap_text(text, w - 12, size)] for (lines, _fill), w in zip(row, widths)]
        h = max(28.0, *(12.0 + sum(size + 3 for _t, size, _b in lines) for lines in cells))
        x, prims = p.LEFT, []
        for k, (lines, w) in enumerate(zip(cells, widths)):
            prims.append(p.cell(x, y, w, h, row[k][1]))
            at, middle = y + 6, centred or k > 0
            for text, size, bold in lines:
                style = {'font-weight': 700 if bold else 400, **(p.MIDDLE if middle else {})}
                prims.append(s.label(text, x + w / 2 if middle else x + 6, at + size, size, **style))
                at += size + 3
            x += w
        out.append(s.item('view', (p.LEFT, y, wide, h), prims))
        y += h
    return out, wide, y


def _heads(texts: Sequence[str]) -> list[Cell]:
    return [([(text, 12, True)], p.HEAD_FILL) for text in texts]


def _first_cell(record: Mapping[str, Any], *more: str) -> Cell:
    return [(_with_unit(record), 12, True), *((t, 11, False) for t in (record['label'], *more) if t)], p.CAPTION_FILL


def _input_rows(model: Model, shade: str) -> list[list[Cell]]:
    rows = [_heads(['Input', *model.titles])]
    for name, i in model.inputs.items():
        cells: list[Cell] = [_first_cell(i), ([(i['value'][1], 12, False)], p.PLAIN)]
        for c in model.scenarios:
            own = c['sets'].get(name)
            cells.append(([((own or i['value'])[1], 12, bool(own))], shade if own else p.PLAIN))
        rows.append(cells)
    return rows


def _result_rows(model: Model) -> list[list[Cell]]:
    rows = [_heads(['Calculation', *model.titles])]
    for name, c in model.calcs.items():
        cells = [_first_cell(c, '= ' + c['formula'] if c['formula'] else '')]
        for k, values in enumerate(model.columns):
            value, seen = values[name], model.observed.get((k, name))
            lines = [(_shown(value), 12, True)]
            if seen:
                gap = None if value is None else seen['value'][0] - float(six_digits(value))
                gap = gap if gap is None or math.isfinite(gap) else None
                lines += [('observed %s (%s)' % (seen['value'][1], seen['tool']), 11, False),
                          ('difference %s%s' % ('+' if gap and gap > 0 else '', _shown(gap)), 11, False)]
            cells.append((lines, p.PLAIN))
        rows.append(cells)
    return rows


def _plot(sweep: Mapping[str, Any], x: float, y: float) -> tuple[dict[str, Any], float, float]:
    """The small plot of one calculation: the item, its width and its height."""
    calc, xs = sweep['plot'], sweep['points']
    vs = [values[calc['name']] if calc else None for values in sweep['rows']]
    known = [v for v in vs if v is not None]
    low, high = (min(known), max(known)) if known else (0.0, 0.0)
    texts = list(dict.fromkeys((format_number(high), format_number(low)))) if known and low != high else [format_number(low)] if known else []
    ml = max(48.0, 12.0 + max([0, *(p.whole(t, 11) for t in texts)]))
    pw = ml + AREA_W + 16
    title = wrap_text(_with_unit(calc) if calc else 'Nothing to plot', pw - 16, 12)
    ht = 12.0 + 15 * len(title)
    ax, ay, end = x + ml, y + ht, y + ht + AREA_H
    prims = [*p.rows(title, x + 8, y + 6, 12, 15, **p.BOLD),
             s.path('M%s,%sV%sH%s' % tuple(format(v, '.10g') for v in (ax, ay, end, ax + AREA_W)), 'none', AXIS, 1)]
    at = (ay + AREA_H / 2,) if len(texts) == 1 else (ay, end)
    prims += [s.label(t, ax - 6, v + 4, 11, **{'text-anchor': 'end'}) for t, v in zip(texts, at)]
    prims.append(s.label(format_number(xs[0]), ax, end + 14, 11))
    if len(xs) > 1:
        prims.append(s.label(format_number(xs[-1]), ax + AREA_W, end + 14, 11, **{'text-anchor': 'end'}))
    name = wrap_text(_with_unit(sweep['input']), pw - 12, 11)
    prims += p.rows(name, x + pw / 2, end + 19, 11, 14, **p.MIDDLE)

    def share(v: float, a: float, b: float) -> float:
        return (v / 2 - a / 2) / (b / 2 - a / 2)                         # halves: the difference of two large numbers stays finite

    places = [None if v is None else (ax + (share(k, xs[0], xs[-1]) * AREA_W if len(xs) > 1 else 0),
                                      end - (share(v, low, high) if low != high else 0.5) * AREA_H)
              for k, v in zip(xs, vs)]
    run: list[tuple[float, float]] = []
    for place in (*places, None):
        if place:
            run.append(place)
            continue
        if len(run) > 1:
            prims.append(s.path('M' + 'L'.join('%s,%s' % tuple(format(round(v, 2), '.10g') for v in spot) for spot in run), 'none', CURVE, 1.5))
        if len(run) == 1 or len(xs) <= DOTS:
            prims += [s.oval(cx - 2.5, cy - 2.5, 5, 5, CURVE, CURVE, 1) for cx, cy in run]
        run = []
    if not known:
        prims.append(s.label('no value to plot', ax + AREA_W / 2, ay + AREA_H / 2 + 4, 11, **p.MIDDLE, **FAINT))
    ph = ht + AREA_H + 22 + 14 * len(name)
    return s.item('view', (x, y, pw, ph), [p.cell(x, y, pw, ph), *prims]), pw, ph


def _heading(text: str, y: float) -> dict[str, Any]:
    return s.item('view', (p.LEFT, y, p.whole(text, 15), 21.0), [s.label(text, p.LEFT, y + 15, 15, **p.BOLD)])


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    if not elements:
        return None
    model = Model(elements, p.Issues('SBN-SCENARIO-', view.id, diagnostics))
    caption, caption_w = p.caption(model.caption())
    out, bottom, wide = [caption], p.TOP + p.CAPTION_H, max(caption_w, 360.0)
    if model.inputs:
        out.append(_heading('Inputs', bottom + p.GAP))
        items, table_w, bottom = _table(_input_rows(model, '#16233a' if p.is_dark(view) else '#e2e8f0'), bottom + p.GAP + 21, False)
        out += items
        wide = max(wide, table_w)
        if any(c['sets'] for c in model.scenarios):
            out.append(s.item('view', (p.LEFT, bottom + 4, p.whole(LEGEND, 11), 14.0), [s.label(LEGEND, p.LEFT, bottom + 15, 11, **FAINT)]))
            bottom += 18
    if model.calcs:
        out.append(_heading('Results', bottom + p.GAP))
        items, table_w, bottom = _table(_result_rows(model), bottom + p.GAP + 21, False)
        out += items
        wide = max(wide, table_w)
    for sweep in model.sweeps:
        y = bottom + p.GAP
        lines = wrap_text('%s: %s' % (sweep['label'], sweep['range']), 640, 12)
        line_w = max(p.whole(t, 12) for t in lines)
        out.append(s.item('view', (p.LEFT, y, line_w, 15.0 * len(lines) + 6), p.rows(lines, p.LEFT, y, 12, 15, **p.BOLD)))
        y += 15 * len(lines) + 6
        rows = [_heads([_with_unit(r) for r in (sweep['input'], *model.calcs.values())])]
        rows += [[([(t, 12, False)], p.PLAIN) for t in (format_number(x), *(_shown(values[name]) for name in model.calcs))]
                 for x, values in zip(sweep['points'], sweep['rows'])]
        items, table_w, bottom = _table(rows, y, True)
        plot, plot_w, plot_h = _plot(sweep, p.LEFT + table_w + 24, y)
        out += [*items, plot]
        bottom = max(bottom, y + plot_h)
        wide = max(wide, line_w, table_w + 24 + plot_w)
    items, _bottom = p.listings((('Notes', model.notes()), ('Not drawn', model.not_drawn)), bottom, wide)
    return [*out, *items, *p.notes(view, elements, wide)], None
