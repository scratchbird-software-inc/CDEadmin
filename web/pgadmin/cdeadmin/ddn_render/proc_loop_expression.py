##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The small arithmetic language of a rate and a formula (``STOCK-FLOW-RULES.md``): numbers, symbols, ``+ - * / ^``, unary minus, parentheses and ten
functions.

A text is read by the parser below into nested Python closures; nothing of it is ever given to Python to evaluate. ``^`` binds tighter than the unary minus
and groups to the right. There is no assignment, no loop, no string and no access to the host; a text is at most 500 characters long and 64 levels deep. An
operation whose result is not a finite number stops the computation with :class:`ExpressionError`."""

from __future__ import annotations

import math
import re
from typing import Any, Callable, Mapping

from . import jsmath

MAX_LENGTH, MAX_DEPTH = 500, 64
TOKEN = re.compile(r'\s*(?:(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|(?P<name>[A-Za-z_][A-Za-z0-9_]*)|(?P<mark>[-+*/^(),]))', re.ASCII)
NUMBER = re.compile(r'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', re.ASCII)
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*', re.ASCII)
Compiled = Callable[[Mapping[str, float]], float]


class ExpressionError(ValueError):
    """An expression that does not read, with the position of the first fault, or one that cannot be computed."""

    def __init__(self, message: str, position: int | None = None):
        super().__init__(message if position is None else '%s (position %d)' % (message, position))
        self.position = position


def _finite(value: float) -> float:
    if not math.isfinite(value):
        raise ExpressionError('The result is not a finite number.')
    return value


def _ln(x: float) -> float:
    if x <= 0:
        raise ExpressionError('The logarithm of a number that is not positive.')
    return jsmath.log(x)


def _sqrt(x: float) -> float:
    if x < 0:
        raise ExpressionError('The square root of a negative number.')
    return math.sqrt(x)


def _divide(a: float, b: float) -> float:
    if b == 0:
        raise ExpressionError('Division by zero.')
    return a / b


def _round(x: float) -> float:
    """A half away from zero."""
    whole = math.floor(abs(x))
    return math.copysign(float(whole + (1 if abs(x) - whole >= 0.5 else 0)), x)


# the function, the fewest and the most values it takes
FUNCTIONS: dict[str, tuple[Callable[..., float], int, int | None]] = {
    'min': (min, 1, None), 'max': (max, 1, None), 'abs': (abs, 1, 1), 'sqrt': (_sqrt, 1, 1), 'exp': (jsmath.exp, 1, 1), 'ln': (_ln, 1, 1),
    'floor': (lambda x: float(math.floor(x)), 1, 1), 'ceil': (lambda x: float(math.ceil(x)), 1, 1), 'round': (_round, 1, 1), 'pow': (jsmath.pow, 2, 2)}
OPERATIONS: dict[str, Callable[[float, float], float]] = {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': _divide,
                                                          '^': jsmath.pow}


class Expression:
    """A text that reads: the symbols it uses, in the order they are first written, and its value for given symbols."""

    def __init__(self, text: str):
        if len(text) > MAX_LENGTH:
            raise ExpressionError('The expression is longer than %d characters.' % MAX_LENGTH, MAX_LENGTH)
        self.symbols: list[str] = []
        self._tokens = self._split(text)
        self._at = 0
        self._depth = 0
        self._compiled: Compiled = self._sum()
        kind, value, position = self._tokens[self._at]
        if kind != 'end':
            raise ExpressionError('"%s" was not expected here.' % value, position)

    def value(self, symbols: Mapping[str, float]) -> float:
        return self._compiled(symbols)

    @staticmethod
    def _split(text: str) -> list[tuple[str, str, int]]:
        out: list[tuple[str, str, int]] = []
        at, end = 0, len(text.rstrip())
        while at < end:
            found = TOKEN.match(text, at)
            if not found:
                at += len(text[at:]) - len(text[at:].lstrip())
                raise ExpressionError('"%s" is not part of an expression.' % text[at], at)
            kind = str(found.lastgroup)
            out.append((kind, found.group(kind), found.start(kind)))
            at = found.end()
        return out + [('end', '', len(text))]

    def _take(self, *marks: str) -> str | None:
        kind, value, _position = self._tokens[self._at]
        if kind == 'mark' and value in marks:
            self._at += 1
            return value
        return None

    def _need(self, mark: str) -> None:
        if not self._take(mark):
            raise ExpressionError('"%s" was expected.' % mark, self._tokens[self._at][2])

    def _deeper(self) -> None:
        self._depth += 1
        if self._depth > MAX_DEPTH:
            raise ExpressionError('The expression is nested more than %d deep.' % MAX_DEPTH, self._tokens[self._at][2])

    def _chain(self, part: Callable[[], Compiled], *marks: str) -> Compiled:
        """Parts joined by operators of one rank, from the left."""
        left = part()
        rest: list[tuple[Callable[[float, float], float], Compiled]] = []
        while mark := self._take(*marks):
            rest.append((OPERATIONS[mark], part()))
        if not rest:
            return left

        def run(symbols: Mapping[str, float]) -> float:
            value = left(symbols)
            for operation, right in rest:
                value = _finite(operation(value, right(symbols)))
            return value
        return run

    def _sum(self) -> Compiled:
        return self._chain(lambda: self._chain(self._signed, '*', '/'), '+', '-')

    def _signed(self) -> Compiled:
        if not self._take('-'):
            return self._power()
        self._deeper()
        inner = self._signed()
        self._depth -= 1
        return lambda symbols: -inner(symbols)

    def _power(self) -> Compiled:
        base = self._value()
        if not self._take('^'):
            return base
        self._deeper()
        exponent = self._signed()
        self._depth -= 1
        return lambda symbols: _finite(jsmath.pow(base(symbols), exponent(symbols)))

    def _value(self) -> Compiled:
        kind, value, position = self._tokens[self._at]
        if kind == 'end':
            raise ExpressionError('The expression ends where a value was expected.', position)
        if kind == 'mark' and value != '(':
            raise ExpressionError('A value was expected, not "%s".' % value, position)
        self._at += 1
        if kind == 'number':
            number = float(value)
            if not math.isfinite(number):
                raise ExpressionError('The number %s is too large.' % value, position)
            return lambda _symbols: number
        if kind == 'name':
            if self._tokens[self._at][1] == '(':
                return self._call(value, position)
            if value not in self.symbols:
                self.symbols.append(value)
            return lambda symbols: symbols[value]
        self._deeper()
        inner = self._sum()
        self._need(')')
        self._depth -= 1
        return inner

    def _call(self, name: str, position: int) -> Compiled:
        if name not in FUNCTIONS:
            raise ExpressionError('%s is not a function.' % name, position)
        function, fewest, most = FUNCTIONS[name]
        self._need('(')
        self._deeper()
        values: list[Compiled] = []
        if not self._take(')'):
            values.append(self._sum())
            while self._take(','):
                values.append(self._sum())
            self._need(')')
        self._depth -= 1
        if len(values) < fewest or (most is not None and len(values) > most):
            raise ExpressionError('%s takes %s.' % (name, 'at least one value' if most is None else '%d value%s' % (most, '' if most == 1 else 's')), position)
        return lambda symbols: _finite(function(*[v(symbols) for v in values]))


def read_number(value: Any) -> float | None:
    """A written number: a number, or a text that is an optional minus, digits, an optional decimal part and an optional exponent."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str) and NUMBER.fullmatch(value.strip()):
        number = float(value)
        return number if math.isfinite(number) else None
    return None


def number_text(value: float) -> str:
    """A number with 6 significant digits: no trailing zeros, never ``-0``, an exponent only below 1e-6 and from 1e15 (``1e-7``, ``1e+100``)."""
    if value == 0:
        return '0'
    digits, exponent = ('%.5e' % value).split('e')
    power = int(exponent)
    if -6 <= power < 15:
        text = '%.*f' % (max(0, 5 - power), float('%.5e' % value))
        return text.rstrip('0').rstrip('.') if '.' in text else text
    return '%se%s%d' % (digits.rstrip('0').rstrip('.'), '-' if power < 0 else '+', abs(power))
