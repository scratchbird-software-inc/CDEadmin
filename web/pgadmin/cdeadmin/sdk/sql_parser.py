##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""SQL text to a `sqlmodel@2` model (docs/ANALYTICS_MODULE.md SQ-14).

A recursive-descent reader for read-only SELECT statements: single and
compound selects, derived tables, joins, WHERE with OR, GROUP BY (including
ROLLUP, CUBE and GROUPING SETS), HAVING, ORDER BY, LIMIT/OFFSET and FETCH,
CTEs (recursive too), window functions with frames and named windows, CASE,
CAST, EXISTS and IN subqueries. It writes the same shapes ``sql_builder``
reads, so for the supported subset model -> SQL -> model is the identity
(tested over the acceptance corpus).

``parse(sql)`` never guesses: a statement it reads completely is
``fidelity: 'exact'``; one it cannot read is ``'none'`` with the reason, and
the caller keeps the SQL as a raw-SQL query. ``'lossy'`` means the model is
equivalent but something was dropped on purpose (comments, a trailing
semicolon), listed in ``losses``. No third-party parser is used.
"""
from __future__ import annotations

import re
from typing import Any

from .sql_builder import AGGREGATES, CAST_TYPES, FUNCTIONS, WINDOWS

MODEL = 'sqlmodel@2'
MAX_TOKENS = 20000


class Unsupported(ValueError):
    """The SQL uses something the model has no place for."""


_TOKEN = re.compile(r'''
    (?P<ws>\s+)
  | (?P<comment>--[^\n]*|/\*.*?\*/)
  | (?P<string>'(?:[^']|'')*')
  | (?P<qident>"(?:[^"]|"")*"|`(?:[^`]|``)*`)
  | (?P<param>:[A-Za-z_][A-Za-z0-9_]*)
  | (?P<number>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<word>[A-Za-z_\u0080-￿][A-Za-z0-9_$\u0080-￿]*)
  | (?P<op><>|<=|>=|!=|\|\||::|[-+*/%=<>(),.;])
''', re.S | re.X)

JOIN_WORDS = {'JOIN', 'INNER', 'LEFT', 'RIGHT', 'FULL', 'CROSS', 'NATURAL'}
CLAUSE_WORDS = {'WHERE', 'GROUP', 'HAVING', 'ORDER', 'LIMIT', 'OFFSET',
                'FETCH', 'UNION', 'INTERSECT', 'EXCEPT', 'WINDOW', 'QUALIFY',
                'ON', 'USING', 'FROM', 'SELECT'} | JOIN_WORDS
SET_OPERATORS = {('UNION',): 'union', ('UNION', 'ALL'): 'union_all',
                 ('INTERSECT',): 'intersect',
                 ('INTERSECT', 'ALL'): 'intersect_all',
                 ('EXCEPT',): 'except', ('EXCEPT', 'ALL'): 'except_all'}
ARITH = {'+', '-', '*', '/', '%'}
CAST_BY_WRITING = {value.split('(')[0].upper(): key
                   for key, value in CAST_TYPES.items()}
CAST_BY_WRITING.update({'DOUBLE': 'double', 'TEXT': 'text',
                        'VARCHAR': 'text', 'INT': 'integer',
                        'TIMESTAMP': 'timestamp'})


def tokens_of(sql: str):
    out, index, losses = [], 0, set()
    while index < len(sql):
        match = _TOKEN.match(sql, index)
        if match is None:
            raise Unsupported(f'Unreadable character {sql[index]!r}.')
        kind, text = match.lastgroup, match.group()
        index = match.end()
        if kind == 'ws':
            continue
        if kind == 'comment':
            losses.add('comments')
            continue
        out.append((kind, text))
        if len(out) > MAX_TOKENS:
            raise Unsupported('The statement is too long to read.')
    return out, losses


def _unquote(text: str) -> str:
    quote = text[0]
    return text[1:-1].replace(quote * 2, quote)


class _Parser:
    def __init__(self, tokens):
        self.t = tokens
        self.i = 0
        self.ctes: list[str] = []      # CTE names in scope

    # -- token helpers ---------------------------------------------------
    def peek(self, ahead=0):
        j = self.i + ahead
        return self.t[j] if j < len(self.t) else (None, None)

    def word(self, *words, ahead=0):
        kind, text = self.peek(ahead)
        return kind == 'word' and text.upper() in words

    def op(self, symbol, ahead=0):
        kind, text = self.peek(ahead)
        return kind == 'op' and text == symbol

    def take(self):
        token = self.peek()
        if token[0] is None:
            raise Unsupported('The statement ends too early.')
        self.i += 1
        return token

    def accept_word(self, *words):
        if self.word(*words):
            self.i += 1
            return True
        return False

    def need_word(self, *words):
        if not self.accept_word(*words):
            raise Unsupported(f'Expected {" or ".join(words)} near '
                              f'{self.peek()[1]!r}.')

    def accept_op(self, symbol):
        if self.op(symbol):
            self.i += 1
            return True
        return False

    def need_op(self, symbol):
        if not self.accept_op(symbol):
            raise Unsupported(f'Expected {symbol!r} near {self.peek()[1]!r}.')

    # -- names -----------------------------------------------------------
    def name(self):
        kind, text = self.take()
        if kind == 'qident':
            return _unquote(text)
        if kind == 'word':
            return text
        raise Unsupported(f'Expected a name near {text!r}.')

    def alias(self):
        """An optional alias: AS name, or a bare name that is not a clause."""
        if self.accept_word('AS'):
            return self.name()
        kind, text = self.peek()
        if kind == 'qident' or (kind == 'word' and
                                text.upper() not in CLAUSE_WORDS):
            return self.name()
        return None

    # -- statement -------------------------------------------------------
    def statement(self):
        model: dict[str, Any] = {}
        ctes = []
        recursive = False
        outer = list(self.ctes)
        if self.accept_word('WITH'):
            recursive = self.accept_word('RECURSIVE')
            while True:
                ctes.append(self.cte(recursive))
                if not self.accept_op(','):
                    break
        if ctes:
            model['with'] = ctes
            if recursive:
                model['recursive'] = True
        model['query'] = self.compound()
        self.ctes = outer
        return model

    def cte(self, recursive=False):
        item: dict[str, Any] = {'name': self.name()}
        if recursive:
            self.ctes.append(item['name'])      # it may read itself
        if self.accept_op('('):
            names = [self.name()]
            while self.accept_op(','):
                names.append(self.name())
            self.need_op(')')
            item['columns'] = names
        self.need_word('AS')
        if self.accept_word('NOT'):
            self.need_word('MATERIALIZED')
            item['materialized'] = False
        elif self.accept_word('MATERIALIZED'):
            item['materialized'] = True
        self.need_op('(')
        item['query'] = self.compound()
        self.need_op(')')
        if item['name'] not in self.ctes:
            self.ctes.append(item['name'])
        if self.accept_word('SEARCH'):
            order = self.take()[1].lower()
            self.need_word('FIRST')
            self.need_word('BY')
            columns = self.name_list()
            self.need_word('SET')
            item['search'] = {'order': order, 'columns': columns,
                              'set_column': self.name()}
        if self.accept_word('CYCLE'):
            columns = self.name_list()
            self.need_word('SET')
            set_column = self.name()
            self.need_word('USING')
            item['cycle'] = {'columns': columns, 'set_column': set_column,
                             'using_column': self.name()}
        return item

    def name_list(self):
        names = [self.name()]
        while self.accept_op(','):
            names.append(self.name())
        return names

    def compound(self):
        selects = [self.operand()]
        operators = []
        while self.word('UNION', 'INTERSECT', 'EXCEPT'):
            key = [self.take()[1].upper()]
            if self.word('ALL'):
                key.append(self.take()[1].upper())
            elif self.word('DISTINCT'):
                self.take()
            operators.append(SET_OPERATORS[tuple(key)])
            selects.append(self.operand())
        query: dict[str, Any] = {'selects': selects, 'operators': operators}
        if self.accept_word('ORDER'):
            self.need_word('BY')
            query['order_by'] = self.order_list()
        while True:
            if self.accept_word('LIMIT'):
                query['limit'] = self.integer()
                if self.accept_word('OFFSET'):
                    query['offset'] = self.integer()
            elif self.accept_word('OFFSET'):
                query['offset'] = self.integer()
                self.accept_word('ROWS', 'ROW')
            elif self.accept_word('FETCH'):
                self.need_word('FIRST', 'NEXT')
                query['limit'] = self.integer()
                self.need_word('ROWS', 'ROW')
                self.need_word('ONLY')
            else:
                break
        return query

    def integer(self):
        kind, text = self.take()
        if kind != 'number' or not text.isdigit():
            raise Unsupported('Expected a whole number.')
        return int(text)

    def operand(self):
        if self.op('('):
            save = self.i
            self.i += 1
            if self.word('SELECT', 'WITH') or self.op('('):
                inner = self.compound()
                self.need_op(')')
                return {'query': inner}
            self.i = save
        return self.select()

    # -- SELECT ----------------------------------------------------------
    def select(self):
        self.need_word('SELECT')
        item: dict[str, Any] = {}
        if self.accept_word('DISTINCT'):
            if self.accept_word('ON'):
                self.need_op('(')
                item['distinct_on'] = self.expression_list()
                self.need_op(')')
            else:
                item['distinct'] = True
        elif self.accept_word('ALL'):
            pass
        columns = [self.select_item()]
        while self.accept_op(','):
            columns.append(self.select_item())
        if columns != [{'all': None}]:
            item['columns'] = columns
        self.need_word('FROM')
        item['from'] = self.from_source()
        joins = self.joins()
        if joins:
            item['joins'] = joins
        if self.accept_word('WHERE'):
            item['where'] = self.condition()
        if self.accept_word('GROUP'):
            self.need_word('BY')
            item['group_by'] = self.group_by()
        if self.accept_word('HAVING'):
            item['having'] = self.condition()
        if self.accept_word('WINDOW'):
            item['windows'] = self.window_clause()
        if self.accept_word('QUALIFY'):
            item['qualify'] = self.condition()
        return item

    def select_item(self):
        if self.accept_op('*'):
            return {'all': None}
        kind, _text = self.peek()
        if kind in ('word', 'qident') and self.op('.', 1) and \
                self.op('*', 2):
            qualifier = self.name()
            self.i += 2
            return {'all': qualifier}
        entry = {'expr': self.expression(windows=True)}
        alias = self.alias()
        if alias is not None:
            entry['alias'] = alias
        return entry

    def from_source(self):
        item: dict[str, Any] = {}
        lateral = self.accept_word('LATERAL')
        if self.op('('):
            self.i += 1
            if self.word('VALUES'):
                item['source'] = self.values()
                self.need_op(')')
            elif self.word('SELECT', 'WITH') or self.op('('):
                body = self.statement() if self.word('WITH') else \
                    {'query': self.compound()}
                self.need_op(')')
                derived: dict[str, Any] = {'query': body}
                if lateral:
                    derived['lateral'] = True
                item['source'] = {'derived': derived}
            else:
                raise Unsupported('Unreadable source in parentheses.')
            alias = self.alias()
            if alias is None:
                raise Unsupported('A derived table needs an alias.')
            item['alias'] = alias
            if 'values' in item['source'] and self.accept_op('('):
                columns = self.name_list()
                self.need_op(')')
                item['source']['values']['columns'] = columns
            elif 'values' in item['source']:
                raise Unsupported('A VALUES list needs column names.')
            return item
        parts = [self.name()]
        while self.accept_op('.'):
            parts.append(self.name())
        if len(parts) == 1 and not (self.word('AS') or self.peek()[0] in
                                    ('word', 'qident')):
            pass
        item['source'] = ({'cte': parts[0]} if len(parts) == 1 and
                          parts[0] in self.ctes else {'relation': parts})
        alias = self.alias()
        if alias is not None:
            item['alias'] = alias
        return item

    def values(self):
        self.need_word('VALUES')
        rows = []
        while True:
            self.accept_word('ROW')
            self.need_op('(')
            row = [self.literal_value()]
            while self.accept_op(','):
                row.append(self.literal_value())
            self.need_op(')')
            rows.append(row)
            if not self.accept_op(','):
                break
        return {'values': {'rows': rows, 'columns': []}}

    def literal_value(self):
        node = self.primary()
        if not (isinstance(node, dict) and set(node) == {'value'}):
            raise Unsupported('VALUES rows hold plain values.')
        return node['value']

    def joins(self):
        joins = []
        while True:
            if self.accept_op(','):
                source = self.from_source()
                joins.append({'type': 'cross', 'source': source['source'],
                              **({'alias': source['alias']}
                                 if 'alias' in source else {})})
                continue
            if not self.word(*JOIN_WORDS):
                return joins
            kind = 'inner'
            if self.accept_word('NATURAL'):
                kind = 'natural'
            elif self.accept_word('CROSS'):
                kind = 'cross'
            elif self.accept_word('LEFT'):
                kind = 'left'
                self.accept_word('OUTER')
            elif self.accept_word('RIGHT'):
                kind = 'right'
                self.accept_word('OUTER')
            elif self.accept_word('FULL'):
                kind = 'full'
                self.accept_word('OUTER')
            elif self.accept_word('INNER'):
                kind = 'inner'
            self.need_word('JOIN')
            source = self.from_source()
            join: dict[str, Any] = {'type': kind, 'source': source['source']}
            if 'alias' in source:
                join['alias'] = source['alias']
            if self.accept_word('ON'):
                join['on'] = self.condition()
            elif self.accept_word('USING'):
                self.need_op('(')
                join['using'] = self.name_list()
                self.need_op(')')
            joins.append(join)

    def group_by(self):
        if self.accept_word('ALL'):
            return {'kind': 'all'}
        if self.word('ROLLUP', 'CUBE') and self.op('(', 1):
            kind = self.take()[1].lower()
            self.need_op('(')
            items = self.expression_list()
            self.need_op(')')
            return {'kind': kind, 'items': items}
        if self.word('GROUPING') and self.word('SETS', ahead=1):
            self.i += 2
            self.need_op('(')
            sets = []
            while True:
                self.need_op('(')
                sets.append([] if self.op(')') else self.expression_list())
                self.need_op(')')
                if not self.accept_op(','):
                    break
            self.need_op(')')
            return {'kind': 'grouping_sets', 'sets': sets}
        items = self.expression_list()
        if self.word('WITH') and self.word('ROLLUP', ahead=1):
            self.i += 2
            return {'kind': 'rollup', 'items': items}
        return {'kind': 'columns', 'items': items}

    def expression_list(self):
        items = [self.expression()]
        while self.accept_op(','):
            items.append(self.expression())
        return items

    def order_list(self):
        items = []
        while True:
            item: dict[str, Any] = {'expr': self.expression(windows=False)}
            if self.accept_word('DESC'):
                item['direction'] = 'desc'
            elif self.accept_word('ASC'):
                pass
            if self.accept_word('NULLS'):
                item['nulls'] = self.take()[1].lower()
                if item['nulls'] not in ('first', 'last'):
                    raise Unsupported('NULLS is FIRST or LAST.')
            items.append(item)
            if not self.accept_op(','):
                return items

    # -- conditions ------------------------------------------------------
    def condition(self):
        left = self.and_condition()
        if not self.word('OR'):
            return left
        parts = [left]
        while self.accept_word('OR'):
            parts.append(self.and_condition())
        return {'any': parts}

    def and_condition(self):
        left = self.not_condition()
        if not self.word('AND'):
            return left
        parts = [left]
        while self.accept_word('AND'):
            parts.append(self.not_condition())
        return {'all': parts}

    def not_condition(self):
        if self.word('NOT'):
            self.i += 1
            return {'not': self.not_condition()}
        return self.predicate()

    def predicate(self):
        if self.accept_word('EXISTS'):
            self.need_op('(')
            body = self.statement()
            self.need_op(')')
            return {'exists': body}
        if self.op('(') and self.looks_like_condition():
            self.i += 1
            inner = self.condition()
            self.need_op(')')
            return inner
        left = self.expression(windows=True)
        return self.predicate_tail(left)

    def looks_like_condition(self):
        """A parenthesis opens a condition, not an expression, when a
        comparison or logical word follows its first expression."""
        depth, j = 0, self.i
        while j < len(self.t):
            kind, text = self.t[j]
            if kind == 'op' and text == '(':
                depth += 1
            elif kind == 'op' and text == ')':
                depth -= 1
                if depth == 0:
                    break
            elif depth == 1 and (
                    (kind == 'op' and text in ('=', '<>', '<', '<=', '>',
                                               '>=', '!=')) or
                    (kind == 'word' and text.upper() in {
                        'AND', 'OR', 'IS', 'IN', 'LIKE', 'BETWEEN',
                        'ILIKE', 'EXISTS', 'NOT'})):
                return True
            j += 1
        return False

    COMPARE = {'=': '=', '<>': '<>', '!=': '<>', '<': '<', '<=': '<=',
               '>': '>', '>=': '>='}

    def predicate_tail(self, left):
        kind, text = self.peek()
        if kind == 'op' and text in self.COMPARE:
            self.i += 1
            return {'compare': {'left': left, 'op': self.COMPARE[text],
                                'right': self.expression(windows=True)}}
        negate = False
        if self.word('NOT') and self.word('IN', 'LIKE', 'ILIKE', 'BETWEEN',
                                          ahead=1):
            self.i += 1
            negate = True
        if self.accept_word('IS'):
            inverse = self.accept_word('NOT')
            if self.accept_word('NULL'):
                return {'is_not_null' if inverse else 'is_null': left}
            self.need_word('DISTINCT')
            self.need_word('FROM')
            node = {'left': left, 'right': self.expression()}
            if inverse:
                node['negate'] = True
            return {'distinct_from': node}
        if self.accept_word('BETWEEN'):
            low = self.expression()
            self.need_word('AND')
            node = {'expr': left, 'low': low, 'high': self.expression()}
            if negate:
                node['negate'] = True
            return {'between': node}
        if self.word('LIKE', 'ILIKE'):
            word = self.take()[1].upper()
            pattern = self.expression()
            if word == 'ILIKE':
                node = {'expr': left, 'pattern': pattern,
                        'case_insensitive': True}
                if negate:
                    node['negate'] = True
                if self.accept_word('ESCAPE'):
                    node['escape'] = self.literal_value()
                return {'like': node}
            if self.word('ESCAPE'):
                return self.escape(left, pattern, negate)
            return {'compare': {'left': left,
                                'op': 'NOT LIKE' if negate else 'LIKE',
                                'right': pattern}}
        if self.accept_word('IN'):
            self.need_op('(')
            if self.word('SELECT', 'WITH'):
                body = self.statement()
                self.need_op(')')
                node = {'expr': left, 'query': body}
                if negate:
                    node['negate'] = True
                return {'in_subquery': node}
            values = []
            while True:
                node = self.expression()
                values.append(node['value'] if isinstance(node, dict) and
                              set(node) == {'value'} and
                              node['value'] is not None and
                              not isinstance(node['value'], bool) else node)
                if not self.accept_op(','):
                    break
            self.need_op(')')
            result = {'expr': left, 'values': values}
            if negate:
                result['negate'] = True
            return {'in': result}
        raise Unsupported(
            f'Expected a comparison near {self.peek()[1]!r}.')

    def escape(self, left, pattern, negate):
        self.need_word('ESCAPE')
        node = {'expr': left, 'pattern': pattern,
                'escape': self.literal_value()}
        if negate:
            node['negate'] = True
        return {'like': node}

    # -- expressions -----------------------------------------------------
    def expression(self, windows=False):
        return self.concat()

    def concat(self):
        left = self.additive()
        if not self.op('||'):
            return left
        parts = [left]
        while self.accept_op('||'):
            parts.append(self.additive())
        return {'concat': parts}

    def additive(self):
        left = self.multiplicative()
        while self.op('+') or self.op('-'):
            op = self.take()[1]
            left = {'binary': {'op': op, 'left': left,
                               'right': self.multiplicative()}}
        return left

    def multiplicative(self):
        left = self.unary()
        while self.op('*') or self.op('/') or self.op('%'):
            op = self.take()[1]
            left = {'binary': {'op': op, 'left': left,
                               'right': self.unary()}}
        return left

    def unary(self):
        if self.accept_op('-'):
            inner = self.unary()
            if isinstance(inner, dict) and set(inner) == {'value'} and \
                    isinstance(inner['value'], (int, float)) and \
                    not isinstance(inner['value'], bool):
                return {'value': -inner['value']}
            return {'neg': inner}
        if self.accept_op('+'):
            return self.unary()
        return self.primary()

    def primary(self):
        kind, text = self.peek()
        if kind == 'number':
            self.i += 1
            return {'value': int(text) if re.fullmatch(r'\d+', text)
                    else float(text)}
        if kind == 'string':
            self.i += 1
            return {'value': text[1:-1].replace("''", "'")}
        if kind == 'param':
            self.i += 1
            return {'param': {'name': text[1:]}}
        if kind == 'op' and text == '(':
            self.i += 1
            if self.word('SELECT', 'WITH'):
                body = self.statement()
                self.need_op(')')
                return {'subquery': body}
            inner = self.concat()
            self.need_op(')')
            return inner
        if kind == 'qident':
            return self.column_or_call()
        if kind == 'word':
            upper = text.upper()
            if upper in ('TRUE', 'FALSE'):
                self.i += 1
                return {'value': upper == 'TRUE'}
            if upper == 'NULL':
                self.i += 1
                return {'value': None}
            if upper == 'CASE':
                return self.case()
            if upper == 'CAST' and self.op('(', 1):
                return self.cast()
            if upper in ('COALESCE', 'NULLIF') and self.op('(', 1):
                self.i += 2
                items = self.expression_list()
                self.need_op(')')
                return {upper.lower(): items}
            return self.column_or_call()
        raise Unsupported(f'Unreadable expression near {text!r}.')

    def cast(self):
        self.i += 2
        expr = self.expression()
        self.need_word('AS')
        kind, text = self.take()
        writing = (_unquote(text) if kind == 'qident' else text).upper()
        if writing in ('NUMERIC', 'DECIMAL'):
            self.need_op('(')
            precision = self.integer()
            self.need_op(',')
            scale = self.integer()
            self.need_op(')')
            target: Any = {'numeric': [precision, scale]}
        elif writing == 'DOUBLE' and self.accept_word('PRECISION'):
            target = 'double'
        elif writing in CAST_BY_WRITING:
            target = CAST_BY_WRITING[writing]
            if self.accept_op('('):
                self.integer()
                self.need_op(')')
        else:
            raise Unsupported(f'CAST to {writing} is not in the model.')
        self.need_op(')')
        return {'cast': {'expr': expr, 'type': target}}

    def case(self):
        self.need_word('CASE')
        body: dict[str, Any] = {}
        simple = not self.word('WHEN')
        if simple:
            body['operand'] = self.expression()
        whens = []
        while self.accept_word('WHEN'):
            test = self.expression() if simple else self.condition()
            self.need_word('THEN')
            whens.append({'when': test, 'then': self.expression()})
        body['whens'] = whens
        if self.accept_word('ELSE'):
            body['else'] = self.expression()
        self.need_word('END')
        return {'case': body}

    def column_or_call(self):
        first = self.take()
        name = _unquote(first[1]) if first[0] == 'qident' else first[1]
        if first[0] == 'word' and self.op('('):
            return self.call(name)
        parts = [name]
        while self.op('.') and self.peek(1)[0] in ('word', 'qident'):
            self.i += 1
            parts.append(self.name())
        if len(parts) > 2:
            raise Unsupported('A column has at most two name parts.')
        return {'column': parts}

    def call(self, name):
        lower = name.lower()
        self.need_op('(')
        if lower in AGGREGATES and not self.word_over_ahead():
            pass
        distinct = False
        if lower in AGGREGATES and self.accept_word('DISTINCT'):
            distinct = True
        args: list[Any] = []
        star = False
        ignore_nulls = False
        if self.accept_op('*'):
            star = True
        elif not self.op(')'):
            args.append(self.expression(windows=True))
            while self.accept_op(','):
                args.append(self.expression(windows=True))
            if self.word('IGNORE') and self.word('NULLS', ahead=1):
                self.i += 2
                ignore_nulls = True
        self.need_op(')')
        filter_condition = None
        if self.word('FILTER') and self.op('(', 1):
            self.i += 2
            self.need_word('WHERE')
            filter_condition = self.condition()
            self.need_op(')')
        if self.word('IGNORE') and self.word('NULLS', ahead=1):
            self.i += 2
            ignore_nulls = True
        over = self.accept_word('OVER')
        if over:
            return self.window_call(lower, args, star, distinct,
                                    ignore_nulls)
        if lower in AGGREGATES:
            if star and lower != 'count':
                raise Unsupported('Only count takes *.')
            if not star and len(args) != 1:
                raise Unsupported(f'{lower} takes one argument.')
            body: dict[str, Any] = {'function': lower,
                                    'argument': '*' if star else args[0]}
            if distinct:
                body['distinct'] = True
            if filter_condition is not None:
                body['filter'] = filter_condition
            return {'aggregate': body}
        if lower in FUNCTIONS and not FUNCTIONS[lower].get('deny'):
            return {'func': {'name': lower, 'args': args}}
        raise Unsupported(f'Function {name} is not in the model.')

    def word_over_ahead(self):
        return False

    def window_call(self, name, args, star, distinct, ignore_nulls):
        if name not in WINDOWS:
            raise Unsupported(f'{name} is not a window function.')
        body: dict[str, Any] = {'function': name}
        if name == 'ntile':
            if len(args) != 1 or set(args[0]) != {'value'}:
                raise Unsupported('ntile takes a whole number.')
            body['n'] = args[0]['value']
        elif name in ('lag', 'lead'):
            if not 1 <= len(args) <= 3:
                raise Unsupported(f'{name} takes one to three arguments.')
            body['argument'] = args[0]
            if len(args) > 1:
                body['offset'] = args[1]['value']
            if len(args) > 2:
                body['default'] = args[2]
        elif name == 'nth_value':
            body['argument'] = args[0]
            body['n'] = args[1]['value']
        elif name in ('first_value', 'last_value'):
            body['argument'] = args[0]
        elif name in AGGREGATES:
            if star:
                if name != 'count':
                    raise Unsupported('Only count takes *.')
                body['argument'] = '*'
            else:
                body['argument'] = args[0]
            if distinct:
                body['distinct'] = True
        if ignore_nulls:
            body['ignore_nulls'] = True
        body.update(self.over_spec())
        return {'window': body}

    def over_spec(self):
        if not self.op('('):
            return {'window': self.name()}
        self.i += 1
        spec = self.window_spec()
        self.need_op(')')
        return spec

    def window_spec(self):
        spec: dict[str, Any] = {}
        kind, text = self.peek()
        if kind in ('word', 'qident') and not (
                kind == 'word' and text.upper() in ('PARTITION', 'ORDER',
                                                    'ROWS', 'RANGE',
                                                    'GROUPS')) \
                and not self.op(')'):
            spec['window'] = self.name()
        if self.accept_word('PARTITION'):
            self.need_word('BY')
            spec['partition_by'] = self.expression_list()
        if self.accept_word('ORDER'):
            self.need_word('BY')
            spec['order_by'] = self.order_list()
        if self.word('ROWS', 'RANGE', 'GROUPS'):
            spec['frame'] = self.frame()
        return spec

    def frame(self):
        unit = self.take()[1].lower()
        frame: dict[str, Any] = {'unit': unit}
        if self.accept_word('BETWEEN'):
            frame['start'] = self.bound()
            self.need_word('AND')
            frame['end'] = self.bound()
        else:
            frame['start'] = self.bound()
        if self.accept_word('EXCLUDE'):
            words = []
            while self.word('CURRENT', 'ROW', 'GROUP', 'TIES', 'NO',
                            'OTHERS'):
                words.append(self.take()[1].upper())
            frame['exclude'] = {'CURRENT ROW': 'current_row',
                                'GROUP': 'group', 'TIES': 'ties',
                                'NO OTHERS': 'no_others'}[' '.join(words)]
        return frame

    def bound(self):
        if self.accept_word('UNBOUNDED'):
            if self.accept_word('PRECEDING'):
                return {'unbounded_preceding': True}
            self.need_word('FOLLOWING')
            return {'unbounded_following': True}
        if self.accept_word('CURRENT'):
            self.need_word('ROW')
            return {'current_row': True}
        count = self.integer()
        if self.accept_word('PRECEDING'):
            return {'preceding': count}
        self.need_word('FOLLOWING')
        return {'following': count}

    def window_clause(self):
        items = []
        while True:
            name = self.name()
            self.need_word('AS')
            self.need_op('(')
            spec = self.window_spec()
            self.need_op(')')
            items.append({'name': name, **spec})
            if not self.accept_op(','):
                return items


def parse(sql: str) -> dict[str, Any]:
    """``{'fidelity', 'model', 'losses', 'reason'}`` for SQL text."""
    if not isinstance(sql, str) or not sql.strip():
        return {'fidelity': 'none', 'model': None, 'losses': [],
                'reason': 'The SQL is empty.'}
    try:
        tokens, losses = tokens_of(sql)
        while tokens and tokens[-1] == ('op', ';'):
            tokens.pop()
            losses.add('a trailing semicolon')
        parser = _Parser(tokens)
        model = parser.statement()
        if parser.i != len(tokens):
            raise Unsupported(
                f'Unread SQL from {tokens[parser.i][1]!r} on.')
    except Unsupported as exc:
        return {'fidelity': 'none', 'model': None, 'losses': [],
                'reason': str(exc)}
    except (IndexError, KeyError, TypeError) as exc:
        return {'fidelity': 'none', 'model': None, 'losses': [],
                'reason': f'The SQL is not in the readable subset ({exc}).'}
    return {'fidelity': 'lossy' if losses else 'exact',
            'model': {'model': MODEL, **model},
            'losses': sorted(losses), 'reason': ''}
