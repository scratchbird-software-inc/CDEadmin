##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Visual SQL builder: a neutral query model written in one SQL dialect.

Owner direction 2026-11-06 (option b): a form opened from the SQL tab writes
a query into the active editor; nothing is run. Every builder option is
shown for every engine. An engine declares in its ui_descriptors
capabilities.json (``sql_builder.options``) whether it has each option, from
which version, and why not; unavailable options are greyed out, and the
server refuses them here even if a client sends them. The model carries no
SQL text: names are written by the engine's own quoting and literal values
by this module.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Mapping, Sequence

# Every option, in the order the form shows them.
OPTIONS = (
    ('cte', 'Common table expressions (WITH)'),
    ('cte.recursive', 'Recursive common table expressions'),
    ('cte.materialized', 'MATERIALIZED and NOT MATERIALIZED'),
    ('cte.cycle', 'Recursive CTE cycle detection (CYCLE)'),
    ('distinct', 'SELECT DISTINCT'),
    ('distinct_on', 'DISTINCT ON'),
    ('join.inner', 'Inner join'),
    ('join.left', 'Left outer join'),
    ('join.right', 'Right outer join'),
    ('join.full', 'Full outer join'),
    ('join.cross', 'Cross join'),
    ('join.natural', 'Natural join'),
    ('join.using', 'Join on equal column names (USING)'),
    ('where', 'WHERE'),
    ('where.or', 'OR conditions'),
    ('aggregate', 'Aggregate functions'),
    ('aggregate.distinct', 'Aggregates of distinct values'),
    ('window', 'Window functions (OVER)'),
    ('window.partition_by', 'Window PARTITION BY'),
    ('window.order_by', 'Window ORDER BY'),
    ('group_by', 'GROUP BY'),
    ('group_by.rollup', 'GROUP BY ROLLUP'),
    ('group_by.cube', 'GROUP BY CUBE'),
    ('group_by.grouping_sets', 'GROUP BY GROUPING SETS'),
    ('group_by.all', 'GROUP BY ALL'),
    ('having', 'HAVING'),
    ('order_by', 'ORDER BY'),
    ('order_by.nulls', 'NULLS FIRST and NULLS LAST'),
    ('limit', 'LIMIT'),
    ('offset', 'OFFSET'),
    ('set.union', 'UNION'),
    ('set.union_all', 'UNION ALL'),
    ('set.intersect', 'INTERSECT'),
    ('set.except', 'EXCEPT'),
    ('set.intersect_all', 'INTERSECT ALL'),
    ('set.except_all', 'EXCEPT ALL'),
    ('set.parenthesised', 'Parenthesised set operands'),
    ('cte.search', 'Recursive CTE ordering (SEARCH)'),
    ('cte.derived', 'WITH inside a derived table or subquery'),
    ('source.derived', 'Derived tables (subquery in FROM)'),
    ('source.values', 'VALUES lists'),
    ('source.lateral', 'LATERAL derived tables'),
    ('function', 'Function calls'),
    ('cast', 'CAST'),
    ('subquery', 'Scalar subqueries, EXISTS and IN (subquery)'),
    ('predicate.ilike', 'Case-insensitive LIKE (ILIKE)'),
    ('predicate.distinct_from', 'IS DISTINCT FROM'),
    ('aggregate.filter', 'Aggregate FILTER (WHERE ...)'),
    ('window.value', 'Window lag, lead, first_value, last_value, nth_value'),
    ('window.lag_default', 'Window lag and lead with an offset default'),
    ('window.rank_extra', 'Window percent_rank, cume_dist, ntile'),
    ('window.frame', 'Window frames (ROWS)'),
    ('window.frame.range', 'RANGE frames'),
    ('window.frame.groups', 'GROUPS frames'),
    ('window.frame.exclude', 'Frame EXCLUDE'),
    ('window.ignore_nulls', 'IGNORE NULLS'),
    ('window.named', 'Named windows (WINDOW clause)'),
    ('qualify', 'Filtering on window results (QUALIFY)'),
)
OPTION_IDS = tuple(option for option, _label in OPTIONS)
AGGREGATES = ('count', 'sum', 'avg', 'min', 'max')
RANKING_WINDOWS = ('row_number', 'rank', 'dense_rank')
VALUE_WINDOWS = ('lag', 'lead', 'first_value', 'last_value', 'nth_value')
RANK_EXTRA_WINDOWS = ('percent_rank', 'cume_dist', 'ntile')
WINDOWS = (*RANKING_WINDOWS, *RANK_EXTRA_WINDOWS, *VALUE_WINDOWS, *AGGREGATES)
ARITHMETIC = ('+', '-', '*', '/', '%')
EXCLUDES = {'current_row': 'CURRENT ROW', 'group': 'GROUP', 'ties': 'TIES',
            'no_others': 'NO OTHERS'}
MODEL_VERSIONS = ('sqlmodel@2',)
CAST_TYPES = {'integer': 'INTEGER', 'bigint': 'BIGINT',
              'smallint': 'SMALLINT', 'double': 'DOUBLE PRECISION',
              'text': 'VARCHAR(4000)', 'date': 'DATE',
              'timestamp': 'TIMESTAMP', 'boolean': 'BOOLEAN'}
# The portable function list. A dialect adds, rewrites ({'template': ...},
# arguments are {0}, {1}...) or removes ({'deny': True}) entries.
FUNCTIONS = {
    'abs': {'args': (1, 1)}, 'round': {'args': (1, 2)},
    'upper': {'args': (1, 1)}, 'lower': {'args': (1, 1)},
    'length': {'args': (1, 1)}, 'trim': {'args': (1, 1)},
    'replace': {'args': (3, 3)}, 'substr': {'args': (2, 3)},
    'now': {'args': (0, 0), 'template': 'CURRENT_TIMESTAMP'},
    'year': {'args': (1, 1), 'template': 'EXTRACT(YEAR FROM {0})'},
    'month': {'args': (1, 1), 'template': 'EXTRACT(MONTH FROM {0})'},
    'day': {'args': (1, 1), 'template': 'EXTRACT(DAY FROM {0})'},
    # Written differently by every engine: a dialect must give the form.
    'date_add_days': {'args': (2, 2), 'deny': True},
}
COMPARISONS = ('=', '<>', '<', '<=', '>', '>=', 'LIKE', 'NOT LIKE')
JOINS = {'inner': 'JOIN', 'left': 'LEFT JOIN', 'right': 'RIGHT JOIN',
         'full': 'FULL OUTER JOIN', 'cross': 'CROSS JOIN',
         'natural': 'NATURAL JOIN'}
SET_OPERATORS = {'union': 'UNION', 'union_all': 'UNION ALL',
                 'intersect': 'INTERSECT', 'except': 'EXCEPT',
                 'intersect_all': 'INTERSECT ALL',
                 'except_all': 'EXCEPT ALL'}
GROUPINGS = {'columns': 'group_by', 'rollup': 'group_by.rollup',
             'cube': 'group_by.cube',
             'grouping_sets': 'group_by.grouping_sets',
             'all': 'group_by.all'}
LIMITS = {'ctes': 16, 'selects': 8, 'joins': 16, 'items': 200,
          'depth': 8, 'name': 128, 'text': 4096, 'nodes': 2000}
# How an engine writes what standard SQL leaves open. ``rollup``: 'function'
# writes GROUP BY ROLLUP (a, b), 'with_rollup' writes GROUP BY a, b WITH
# ROLLUP. ``rollup_order_by``: None, or why ROLLUP and ORDER BY cannot be
# combined. ``text``: 'standard', or 'mysql' for engines whose string
# literals treat a backslash as an escape unless the session's sql_mode
# says otherwise; the text is written before any session exists.
# ``concat``: 'operator' (a || b) or 'function' (CONCAT(a, b), where || is a
# logical OR). ``limit``: 'limit' (LIMIT n OFFSET m) or 'fetch' (OFFSET m ROWS
# FETCH FIRST n ROWS ONLY). ``qualify``: 'native' or 'wrap' (a derived table).
# ``nulls``: 'native' NULLS FIRST/LAST or 'emulate' (IS NULL ordering).
# ``offset_needs_limit``: whether OFFSET without LIMIT is refused.
# ``integer_division``: 'cast' makes ``/`` fractional for engines that divide
# whole numbers as whole numbers. ``cast_types`` and ``functions`` rewrite
# the portable type and function lists. ``case_text``: 'varchar' wraps text
# literals in CASE branches in CAST(... AS VARCHAR(n)) (Firebird pads CHAR). ``values``: 'standard' or 'row' (MySQL:
# VALUES ROW(1, 2), ROW(3, 4)). ``ignore_nulls``: 'after' (LAG(x)
# IGNORE NULLS OVER ...) or 'inside' (first_value(x IGNORE NULLS) OVER ...). ``placeholder``: 'qmark' (?) or
# 'format' (%s) or 'named' (:name, values returned as a mapping) for
# statements written with parameters. ``explain``: the statement prefix that asks
# the engine for a plan (None where the engine has none the builder can run).
STANDARD_DIALECT = {'rollup': 'function', 'rollup_order_by': None,
                    'text': 'standard', 'concat': 'operator',
                    'limit': 'limit', 'qualify': 'wrap', 'nulls': 'native',
                    'offset_needs_limit': True, 'integer_division': 'none', 'values': 'standard',
                    'case_text': 'plain',
                    'ignore_nulls': 'after',
                    'explain': None,
                    'cast_types': {}, 'functions': {},
                    'placeholder': 'qmark'}


class SqlBuilderError(ValueError):
    """The query model is invalid or uses an option the engine lacks."""


def resolve_options(declared: Mapping[str, Any] | None,
                    runtime_version: str | None) -> dict[str, dict]:
    """Every option with ``available`` and ``reason`` for one runtime.

    ``declared`` is the engine's ``sql_builder`` section. An option it does
    not list is unavailable; a version gate is applied to the connected
    runtime's version as the descriptor service applies field gates.
    """
    from pgadmin.cdeadmin.ui_descriptors import version_gate_state
    options = (declared or {}).get('options') or {}
    resolved = {}
    for option, label in OPTIONS:
        entry = options.get(option) or {}
        available = entry.get('available') is True
        reason = entry.get('reason') or ''
        if available and entry.get('version'):
            available, gate_reason = version_gate_state(
                entry['version'], runtime_version)
            reason = '' if available else (gate_reason or reason)
        if not available and not reason:
            reason = 'This connection does not support it.'
        resolved[option] = {'label': label, 'available': available,
                            'reason': '' if available else reason}
    return resolved


def literal(value: Any, text: str = 'standard') -> str:
    """A SQL literal: text, a finite number, TRUE, FALSE or NULL.

    With ``text='mysql'`` a value containing a backslash is written as a
    hexadecimal utf8mb4 literal, which reads back the same in every sql_mode
    (a backslash escapes in quoted text unless NO_BACKSLASH_ESCAPES is set);
    ``text='mysql-hex'`` writes every text value that way.
    """
    if value is None:
        return 'NULL'
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SqlBuilderError('Numbers must be finite.')
        return repr(value)
    if isinstance(value, str):
        if '\0' in value or len(value) > LIMITS['text']:
            raise SqlBuilderError('Text values cannot contain NUL and are '
                                  'limited to 4096 characters.')
        if text == 'mysql-hex' or (text == 'mysql' and '\\' in value):
            return "_utf8mb4 X'" + value.encode('utf-8').hex().upper() + "'"
        return "'" + value.replace("'", "''") + "'"
    raise SqlBuilderError('Values are text, numbers, true, false or null.')


def _object(value, keys, label, required=()):
    if not isinstance(value, Mapping):
        raise SqlBuilderError(f'{label} must be an object.')
    unknown = set(value) - set(keys)
    if unknown:
        raise SqlBuilderError(
            f'{label} has unknown parts: {", ".join(sorted(unknown))}.')
    missing = [key for key in required if key not in value]
    if missing:
        raise SqlBuilderError(f'{label} needs {", ".join(missing)}.')
    return value


def _one_of(value, label):
    if len(value) != 1:
        raise SqlBuilderError(f'{label} has exactly one form.')
    return next(iter(value.items()))


def _list(value, label, *, empty=True, limit=None):
    if not isinstance(value, list) or (not empty and not value):
        raise SqlBuilderError(
            f'{label} must be a {"" if empty else "non-empty "}list.')
    if len(value) > (limit or LIMITS['items']):
        raise SqlBuilderError(f'{label} has too many entries.')
    return value


def _flag(value, label):
    if type(value) is not bool:
        raise SqlBuilderError(f'{label} must be true or false.')
    return value


def _name(value, label):
    if (not isinstance(value, str) or not value.strip() or
            '\0' in value or len(value) > LIMITS['name']):
        raise SqlBuilderError(
            f'{label} must be a name of 1 to 128 characters.')
    return value


class _Writer:
    """Writes one `sqlmodel@2` statement. A model of the earlier form (no
    expressions beyond columns, values and simple aggregates) writes the same
    text it always did; everything else here is additive."""

    def __init__(self, names: Callable[[str], str],
                 available: Mapping[str, Mapping[str, Any]],
                 dialect: Mapping[str, Any] | None = None,
                 values: Mapping[str, Any] | None = None,
                 parameters: bool = False):
        self.names = names
        self.available = available
        unknown = set(dialect or {}) - set(STANDARD_DIALECT)
        if unknown:
            raise ValueError(f'unknown SQL builder dialect keys: {unknown}')
        self.dialect = {**STANDARD_DIALECT, **(dialect or {})}
        self.backslash = False
        self.values = values or {}
        self.parameters = parameters
        self.params: list[Any] = []
        self.names_of: list[str] = []
        self.nodes = 0
        self.depth = 0
        self.windows: dict[str, Mapping[str, Any]] = {}
        self.hidden: list[tuple[str, str]] | None = None

    # -- bookkeeping -----------------------------------------------------
    def node(self):
        self.nodes += 1
        if self.nodes > LIMITS['nodes']:
            raise SqlBuilderError(
                f'The query has more than {LIMITS["nodes"]} expressions.')

    def literal(self, value):
        if isinstance(value, str) and '\\' in value:
            self.backslash = True
        return literal(value, self.dialect['text'])

    def need(self, option):
        state = self.available.get(option) or {}
        if state.get('available') is not True:
            raise SqlBuilderError(
                f'{state.get("label") or option} is not available here: '
                f'{state.get("reason") or "not supported"}')

    def name(self, value, label):
        return self.names(_name(value, label))

    def name_list(self, values, label):
        return ', '.join(self.name(value, label) for value in
                         _list(values, label, empty=False))

    def count(self, value, label, minimum=0):
        if type(value) is not int or value < minimum or value > 2 ** 31:
            raise SqlBuilderError(
                f'{label} must be a whole number of {minimum} or more.')
        return str(value)

    # -- expressions -----------------------------------------------------
    EXPRESSIONS = ('column', 'value', 'param', 'binary', 'neg', 'concat',
                   'func', 'case', 'coalesce', 'nullif', 'cast', 'subquery',
                   'aggregate', 'window')

    def expression(self, value, label='Expression', aggregates=True,
                   windows=False):
        self.node()
        if isinstance(value, Mapping) and 'window' in value and not windows:
            raise SqlBuilderError(
                'Window functions are only allowed in SELECT columns and in '
                'QUALIFY. To filter on a window result, use QUALIFY.')
        allowed = tuple(kind for kind in self.EXPRESSIONS
                        if (kind != 'aggregate' or aggregates)
                        and (kind != 'window' or windows))
        value = _object(value, allowed, label)
        kind, body = _one_of(value, label)
        method = getattr(self, f'x_{kind}')
        if kind in ('aggregate', 'window'):
            return method(body)
        return method(body, label, aggregates, windows)

    def x_column(self, body, label, aggregates, windows):
        parts = _list(body, f'{label} column', empty=False, limit=2)
        return '.'.join(self.name(part, 'Column name') for part in parts)

    def x_value(self, body, label, aggregates, windows):
        return self.literal(body)

    def x_param(self, body, label, aggregates, windows):
        body = _object(body, ('name', 'type'), 'Parameter', ('name',))
        name = _name(body['name'], 'Parameter name')
        kind = body.get('type', 'text')
        checks = {'text': str, 'integer': int, 'number': (int, float),
                  'boolean': bool, 'date': str, 'timestamp': str}
        if kind not in checks:
            raise SqlBuilderError(
                f'Parameter type must be one of {", ".join(checks)}.')
        if not self.parameters:
            raise SqlBuilderError(
                'This query has parameters; write it with its values.')
        if name not in self.values:
            raise SqlBuilderError(f'Parameter {name} has no value.')
        item = self.values[name]
        if item is not None and (
                not isinstance(item, checks[kind]) or
                (kind != 'boolean' and isinstance(item, bool))):
            raise SqlBuilderError(f'Parameter {name} must be {kind}.')
        if isinstance(item, str) and ('\0' in item or
                                      len(item) > LIMITS['text']):
            raise SqlBuilderError('Text values cannot contain NUL and are '
                                  'limited to 4096 characters.')
        self.params.append(item)
        self.names_of.append(name)
        return f'\x00P{len(self.params) - 1}\x00'

    def x_binary(self, body, label, aggregates, windows):
        body = _object(body, ('op', 'left', 'right'), 'Arithmetic',
                       ('op', 'left', 'right'))
        if body['op'] not in ARITHMETIC:
            raise SqlBuilderError(
                f'Arithmetic must be one of {", ".join(ARITHMETIC)}.')
        left = self.expression(body['left'], label, aggregates, windows)
        right = self.expression(body['right'], label, aggregates, windows)
        if body['op'] == '/' and self.dialect['integer_division'] == 'cast':
            # PostgreSQL, Firebird and SQLite divide whole numbers as whole
            # numbers; the model means ordinary division, so one side is
            # made fractional. The text is explicit and the same everywhere.
            left = f'(1.0e0 * {left})'
        return f'({left} {body["op"]} {right})'

    def x_neg(self, body, label, aggregates, windows):
        return f'(-{self.expression(body, label, aggregates, windows)})'

    def x_concat(self, body, label, aggregates, windows):
        items = [self.expression(item, label, aggregates, windows)
                 for item in _list(body, 'Concatenation', empty=False)]
        if len(items) < 2:
            raise SqlBuilderError('A concatenation needs two or more parts.')
        if self.dialect['concat'] == 'function':
            return 'CONCAT(' + ', '.join(items) + ')'
        return '(' + ' || '.join(items) + ')'

    def x_func(self, body, label, aggregates, windows):
        body = _object(body, ('name', 'args'), 'Function call', ('name',))
        name = body['name']
        spec = {**FUNCTIONS, **self.dialect['functions']}.get(name)
        if not spec or (isinstance(spec, Mapping) and spec.get('deny')):
            raise SqlBuilderError(
                f'Function {name} is not on this engine\'s list.')
        self.need('function')
        minimum, maximum, template = spec['args'][0], spec['args'][1], \
            spec.get('template')
        args = [self.expression(item, label, aggregates, windows)
                for item in _list(body.get('args', []), 'Function arguments')]
        if not (minimum <= len(args) <= maximum):
            raise SqlBuilderError(
                f'{name} takes {minimum} to {maximum} arguments.')
        by_count = spec.get('templates')
        if by_count:
            if len(args) not in by_count:
                raise SqlBuilderError(f'{name} takes {minimum} to {maximum} arguments.')
            return by_count[len(args)].format(*args)
        if template:
            return template.format(*args)
        return f'{spec.get("sql", name.upper())}({", ".join(args)})'

    def x_case(self, body, label, aggregates, windows):
        body = _object(body, ('operand', 'whens', 'else'), 'CASE', ('whens',))
        whens = _list(body['whens'], 'CASE branches', empty=False)
        text = 'CASE'
        simple = body.get('operand') is not None
        if simple:
            text += ' ' + self.expression(body['operand'], label,
                                          aggregates, windows)
        results = [item.get('then') for item in whens
                   if isinstance(item, Mapping)] + [body.get('else')]
        width = max([len(r['value']) for r in results
                     if isinstance(r, Mapping) and
                     isinstance(r.get('value'), str)] or [0])

        def result(item):
            written = self.expression(item, label, aggregates, windows)
            # Firebird types a text literal as CHAR of its own length and
            # pads the shorter branches to the longest; VARCHAR does not.
            if (self.dialect['case_text'] == 'varchar' and
                    isinstance(item, Mapping) and
                    isinstance(item.get('value'), str)):
                return f'CAST({written} AS VARCHAR({max(width, 1)}))'
            return written

        for item in whens:
            item = _object(item, ('when', 'then'), 'CASE branch',
                           ('when', 'then'))
            test = (self.expression(item['when'], label, aggregates, windows)
                    if simple else
                    self.condition(item['when'], windows=windows))
            text += f' WHEN {test} THEN ' + result(item['then'])
        if body.get('else') is not None:
            text += ' ELSE ' + result(body['else'])
        return text + ' END'

    def x_coalesce(self, body, label, aggregates, windows):
        items = [self.expression(item, label, aggregates, windows)
                 for item in _list(body, 'COALESCE', empty=False)]
        if len(items) < 2:
            raise SqlBuilderError('COALESCE needs two or more values.')
        return 'COALESCE(' + ', '.join(items) + ')'

    def x_nullif(self, body, label, aggregates, windows):
        items = _list(body, 'NULLIF', empty=False)
        if len(items) != 2:
            raise SqlBuilderError('NULLIF needs exactly two values.')
        return 'NULLIF(' + ', '.join(
            self.expression(item, label, aggregates, windows)
            for item in items) + ')'

    def x_cast(self, body, label, aggregates, windows):
        body = _object(body, ('expr', 'type'), 'CAST', ('expr', 'type'))
        self.need('cast')
        kind = body['type']
        if isinstance(kind, Mapping):
            kind = _object(kind, ('numeric',), 'CAST type')
            precision = _list(kind.get('numeric'), 'numeric precision',
                              empty=False, limit=2)
            if len(precision) != 2:
                raise SqlBuilderError('numeric takes precision and scale.')
            writing = (self.dialect['cast_types'].get('numeric') or
                       'NUMERIC').upper()
            target = (f'{writing}({self.count(precision[0], "Precision", 1)}'
                      f', {self.count(precision[1], "Scale")})')
        else:
            if kind not in CAST_TYPES:
                raise SqlBuilderError(
                    f'CAST type must be one of {", ".join(CAST_TYPES)}.')
            target = self.dialect['cast_types'].get(kind) or CAST_TYPES[kind]
        return (f'CAST({self.expression(body["expr"], label, aggregates, windows)}'
                f' AS {target})')

    def x_subquery(self, body, label, aggregates, windows):
        self.need('subquery')
        return '(' + self.nested(body, scalar=True) + ')'

    def x_aggregate(self, body):
        aggregate = _object(body, ('function', 'distinct', 'argument',
                                   'filter'), 'Aggregate',
                            ('function', 'argument'))
        self.need('aggregate')
        function = aggregate['function']
        if function not in AGGREGATES:
            raise SqlBuilderError(
                f'Aggregate must be one of {", ".join(AGGREGATES)}.')
        distinct = _flag(aggregate.get('distinct', False),
                         'Aggregate distinct')
        if aggregate['argument'] == '*':
            if function != 'count' or distinct:
                raise SqlBuilderError('Only count takes *.')
            text = 'count(*)'
        else:
            if distinct:
                self.need('aggregate.distinct')
            argument = self.expression(aggregate['argument'],
                                       'Aggregate argument', aggregates=False)
            text = f'{function}({"DISTINCT " if distinct else ""}{argument})'
        if aggregate.get('filter') is not None:
            self.need('aggregate.filter')
            text += f' FILTER (WHERE {self.condition(aggregate["filter"])})'
        return text

    # -- window functions ------------------------------------------------
    def x_window(self, body):
        window = _object(
            body,
            ('function', 'distinct', 'argument', 'offset', 'default', 'n',
             'ignore_nulls', 'partition_by', 'order_by', 'frame', 'window'),
            'Window function', ('function',))
        self.need('window')
        function = window['function']
        if function not in WINDOWS:
            raise SqlBuilderError(
                f'Window function must be one of {", ".join(WINDOWS)}.')
        distinct = _flag(window.get('distinct', False), 'Window distinct')
        extra = [key for key in ('offset', 'default', 'n', 'ignore_nulls')
                 if key in window]
        allowed_extra = {'lag': ('offset', 'default', 'ignore_nulls'),
                         'lead': ('offset', 'default', 'ignore_nulls'),
                         'ntile': ('n',),
                         'nth_value': ('n', 'ignore_nulls'),
                         'first_value': ('ignore_nulls',),
                         'last_value': ('ignore_nulls',)}.get(function, ())
        for key in extra:
            if key not in allowed_extra:
                raise SqlBuilderError(f'{function} has no {key}.')
        if function in RANKING_WINDOWS or function in ('percent_rank',
                                                       'cume_dist'):
            if distinct or window.get('argument') is not None:
                raise SqlBuilderError(f'{function} takes no argument.')
            if function in ('percent_rank', 'cume_dist'):
                self.need('window.rank_extra')
            call = f'{function}()'
        elif function == 'ntile':
            self.need('window.rank_extra')
            call = f'ntile({self.count(window.get("n"), "ntile buckets", 1)})'
        elif function in VALUE_WINDOWS:
            call_tail = ''
            self.need('window.value')
            if window.get('argument') is None:
                raise SqlBuilderError(f'{function} needs an argument.')
            arg = self.expression(window['argument'], 'Window argument',
                                  aggregates=True)
            parts = [arg]
            if function in ('lag', 'lead'):
                if 'offset' in window or 'default' in window:
                    parts.append(self.count(window.get('offset', 1),
                                            'Offset'))
                if 'default' in window:
                    self.need('window.lag_default')
                    parts.append(self.expression(
                        window['default'], 'Default', aggregates=True))
            if function == 'nth_value':
                parts.append(self.count(window.get('n'), 'nth_value n', 1))
            inner = ', '.join(parts)
            if window.get('ignore_nulls') is not None:
                self.need('window.ignore_nulls')
                if _flag(window['ignore_nulls'], 'ignore_nulls'):
                    if self.dialect['ignore_nulls'] == 'inside':
                        inner += ' IGNORE NULLS'
                    else:
                        call_tail = ' IGNORE NULLS'
            call = f'{function}({inner})' + call_tail
        else:
            arg = '*' if (window.get('argument') is None and
                          function == 'count') else window.get('argument')
            if arg is None:
                raise SqlBuilderError(f'Window {function} needs an argument.')
            if arg == '*':
                if function != 'count' or distinct:
                    raise SqlBuilderError('Only count takes *.')
                call = 'count(*)'
            else:
                if distinct:
                    self.need('aggregate.distinct')
                written = self.expression(arg, 'Window argument',
                                          aggregates=True)
                call = (f'{function}({"DISTINCT " if distinct else ""}'
                        f'{written})')
        return f'{call} OVER {self.over(window)}'

    def over(self, spec, named=False):
        """``(…)`` or a bare window name for ``OVER`` and the WINDOW clause."""
        base = spec.get('window')
        partition_by = _list(spec.get('partition_by', []),
                             'Window PARTITION BY')
        order_by = _list(spec.get('order_by', []), 'Window ORDER BY')
        frame = spec.get('frame')
        if base is not None:
            self.need('window.named')
            if base not in self.windows:
                raise SqlBuilderError(f'No window named {base}.')
            if not (partition_by or order_by or frame):
                return self.names(base)
            if partition_by:
                raise SqlBuilderError(
                    'A window that extends another cannot repartition it.')
            if order_by and self.windows[base].get('order_by'):
                raise SqlBuilderError(
                    f'Window {base} already has an ORDER BY.')
            if frame and self.windows[base].get('frame'):
                raise SqlBuilderError(f'Window {base} already has a frame.')
        parts = [self.names(base)] if base is not None else []
        if partition_by:
            self.need('window.partition_by')
            parts.append('PARTITION BY ' + ', '.join(
                self.expression(item, 'Window PARTITION BY item',
                                aggregates=True) for item in partition_by))
        if order_by:
            self.need('window.order_by')
            parts.append('ORDER BY ' + ', '.join(
                self.order(item, aggregates=True) for item in order_by))
        if frame is not None:
            parts.append(self.frame(frame, bool(order_by or (
                base is not None and self.windows[base].get('order_by')))))
        return '(' + ' '.join(parts) + ')'

    BOUNDS = ('unbounded_preceding', 'preceding', 'current_row',
              'following', 'unbounded_following')

    def bound(self, value, label):
        value = _object(value, self.BOUNDS, label)
        kind, body = _one_of(value, label)
        if kind in ('preceding', 'following'):
            return f'{self.count(body, label)} {kind.upper()}'
        if body is not True:
            raise SqlBuilderError(f'{label} {kind} takes true.')
        return kind.upper().replace('_', ' ')

    def frame(self, value, ordered):
        value = _object(value, ('unit', 'start', 'end', 'exclude'),
                        'Window frame', ('unit', 'start'))
        unit = value['unit']
        if unit not in ('rows', 'range', 'groups'):
            raise SqlBuilderError('Frame unit must be rows, range or groups.')
        self.need('window.frame')
        if unit != 'rows':
            self.need(f'window.frame.{unit}')
        if unit in ('range', 'groups') and not ordered:
            raise SqlBuilderError(f'A {unit} frame needs an ORDER BY.')
        start = self.bound(value['start'], 'Frame start')
        text = unit.upper() + ' '
        if value.get('end') is not None:
            text += f'BETWEEN {start} AND ' + self.bound(
                value['end'], 'Frame end')
        else:
            if start.endswith(' FOLLOWING'):
                raise SqlBuilderError(
                    'A frame with one bound starts at PRECEDING or '
                    'CURRENT ROW; give an end bound.')
            text += start
        if value.get('exclude') is not None:
            self.need('window.frame.exclude')
            if value['exclude'] not in EXCLUDES:
                raise SqlBuilderError(
                    f'EXCLUDE must be one of {", ".join(EXCLUDES)}.')
            text += ' EXCLUDE ' + EXCLUDES[value['exclude']]
        return text

    def window_clause(self, value):
        items = _list(value, 'WINDOW', empty=False)
        self.windows = {}
        written = []
        for item in items:
            item = _object(item, ('name', 'window', 'partition_by',
                                  'order_by', 'frame'), 'Named window',
                           ('name',))
            name = _name(item['name'], 'Window name')
            if name in self.windows:
                raise SqlBuilderError(f'Two windows are named {name}.')
            body = {k: v for k, v in item.items() if k != 'name'}
            text = self.over(body, named=True)
            written.append(f'{self.names(name)} AS {text}'
                           if text.startswith('(') else
                           f'{self.names(name)} AS ({text})')
            self.windows[name] = body
        return 'WINDOW ' + ', '.join(written)

    def expressions(self, values, label):
        return ', '.join(self.expression(item, label) for item in
                         _list(values, label, empty=False))

    # -- conditions ------------------------------------------------------
    CONDITIONS = ('all', 'any', 'not', 'compare', 'is_null', 'is_not_null',
                  'in', 'between', 'like', 'exists', 'in_subquery',
                  'distinct_from')

    def condition(self, value, depth=0, windows=False):
        self.node()
        if depth > LIMITS['depth']:
            raise SqlBuilderError('Conditions are nested too deeply.')
        value = _object(value, self.CONDITIONS, 'Condition')
        kind, body = _one_of(value, 'A condition')
        expr = lambda item, label='Expression': self.expression(  # noqa: E731
            item, label, windows=windows)
        if kind in ('all', 'any'):
            if kind == 'any':
                self.need('where.or')
            items = _list(body, 'Condition group', empty=False)
            joined = (' AND ' if kind == 'all' else ' OR ').join(
                self.condition(item, depth + 1, windows) for item in items)
            return joined if len(items) == 1 else f'({joined})'
        if kind == 'not':
            return f'NOT ({self.condition(body, depth + 1, windows)})'
        if kind == 'compare':
            body = _object(body, ('left', 'op', 'right'), 'Comparison',
                           ('left', 'op', 'right'))
            if body['op'] not in COMPARISONS:
                raise SqlBuilderError(
                    f'Comparison must be one of {", ".join(COMPARISONS)}.')
            return f'{expr(body["left"])} {body["op"]} {expr(body["right"])}'
        if kind in ('is_null', 'is_not_null'):
            return (f'{expr(body)} IS '
                    f'{"NULL" if kind == "is_null" else "NOT NULL"}')
        if kind == 'between':
            body = _object(body, ('expr', 'low', 'high', 'negate'),
                           'BETWEEN', ('expr', 'low', 'high'))
            return (f'{expr(body["expr"])} '
                    f'{"NOT " if _flag(body.get("negate", False), "negate") else ""}'
                    f'BETWEEN {expr(body["low"])} AND {expr(body["high"])}')
        if kind == 'like':
            body = _object(body, ('expr', 'pattern', 'negate',
                                  'case_insensitive', 'escape'), 'LIKE',
                           ('expr', 'pattern'))
            word = 'LIKE'
            if _flag(body.get('case_insensitive', False), 'case_insensitive'):
                self.need('predicate.ilike')
                word = 'ILIKE'
            text = (f'{expr(body["expr"])} '
                    f'{"NOT " if _flag(body.get("negate", False), "negate") else ""}'
                    f'{word} {expr(body["pattern"])}')
            if body.get('escape') is not None:
                text += ' ESCAPE ' + self.literal(body['escape'])
            return text
        if kind == 'distinct_from':
            body = _object(body, ('left', 'right', 'negate'),
                           'IS DISTINCT FROM', ('left', 'right'))
            self.need('predicate.distinct_from')
            return (f'{expr(body["left"])} IS '
                    f'{"NOT " if _flag(body.get("negate", False), "negate") else ""}'
                    f'DISTINCT FROM {expr(body["right"])}')
        if kind == 'exists':
            self.need('subquery')
            return 'EXISTS (' + self.nested(body) + ')'
        if kind == 'in_subquery':
            body = _object(body, ('expr', 'query', 'negate'),
                           'IN subquery', ('expr', 'query'))
            self.need('subquery')
            return (f'{expr(body["expr"])} '
                    f'{"NOT " if _flag(body.get("negate", False), "negate") else ""}'
                    f'IN (' + self.nested(body['query']) + ')')
        body = _object(body, ('expr', 'values', 'negate'), 'IN condition',
                       ('expr', 'values'))
        values = _list(body['values'], 'IN values', empty=False)
        written = ', '.join(
            expr(item) if isinstance(item, Mapping) else self.literal(item)
            for item in values)
        return (f'{expr(body["expr"])} '
                f'{"NOT " if _flag(body.get("negate", False), "negate") else ""}'
                f'IN ({written})')

    # -- sources ---------------------------------------------------------
    def source(self, value, alias, visible_ctes, indent=0):
        value = _object(value, ('relation', 'cte', 'derived', 'values'),
                        'Source')
        kind, body = _one_of(value, 'A source')
        if kind == 'relation':
            parts = _list(body, 'Relation', empty=False, limit=4)
            text = '.'.join(self.name(part, 'Relation name')
                            for part in parts)
        elif kind == 'cte':
            name = _name(body, 'CTE name')
            if name not in visible_ctes:
                raise SqlBuilderError(
                    f'No CTE named {name} is defined before it is used.')
            text = self.names(name)
        elif kind == 'derived':
            body = _object(body, ('query', 'lateral'), 'Derived table',
                           ('query',))
            self.need('source.derived')
            if alias is None:
                raise SqlBuilderError('A derived table needs an alias.')
            lateral = _flag(body.get('lateral', False), 'lateral')
            if lateral:
                self.need('source.lateral')
            text = ('LATERAL ' if lateral else '') + '(\n' + self.nested(
                body['query'], indent=indent + 4, visible=visible_ctes,
                parent=indent) + '\n' + ' ' * indent + ')'
        else:
            body = _object(body, ('rows', 'columns'), 'VALUES',
                           ('rows', 'columns'))
            self.need('source.values')
            if alias is None:
                raise SqlBuilderError('A VALUES list needs an alias.')
            columns = _list(body['columns'], 'VALUES columns', empty=False)
            rows = _list(body['rows'], 'VALUES rows', empty=False)
            for row in rows:
                if len(_list(row, 'VALUES row', empty=False)) != len(columns):
                    raise SqlBuilderError(
                        'Every VALUES row has one value per column.')
            written = ', '.join('(' + ', '.join(
                self.literal(item) for item in row) + ')' for row in rows)
            if self.dialect['values'] == 'row':
                written = ', '.join('ROW(' + ', '.join(
                    self.literal(item) for item in row) + ')' for row in rows)
            text = f'(VALUES {written})'
            alias_columns = ' (' + self.name_list(columns, 'VALUES column') + ')'
            return text + ' AS ' + self.name(alias, 'Alias') + alias_columns
        if alias is not None:
            text += ' AS ' + self.name(alias, 'Alias')
        return text

    def join(self, value, visible_ctes, pad):
        value = _object(value, ('type', 'source', 'alias', 'on', 'using'),
                        'Join', ('type', 'source'))
        kind = value['type']
        if kind not in JOINS:
            raise SqlBuilderError(
                f'Join type must be one of {", ".join(JOINS)}.')
        self.need(f'join.{kind}')
        source = self.source(value['source'], value.get('alias'),
                             visible_ctes, len(pad) + 2)
        text = f'{pad}  {JOINS[kind]} {source}'
        if kind in ('cross', 'natural'):
            if 'on' in value or 'using' in value:
                raise SqlBuilderError(f'A {kind} join has no ON or USING.')
            return text
        lateral = ('derived' in value['source'] and
                   value['source']['derived'].get('lateral'))
        if lateral and 'on' not in value and 'using' not in value:
            return text + ' ON TRUE'
        if ('on' in value) == ('using' in value):
            raise SqlBuilderError('A join needs either ON or USING.')
        if 'on' in value:
            return text + ' ON ' + self.condition(value['on'])
        self.need('join.using')
        return (text + ' USING (' +
                self.name_list(value['using'], 'USING column') + ')')

    # -- one SELECT ------------------------------------------------------
    def column(self, value):
        value = _object(value, ('expr', 'alias', 'all'), 'Column')
        if 'all' in value:
            if len(value) != 1:
                raise SqlBuilderError('An all-columns entry has no alias.')
            qualifier = value['all']
            return ('*' if qualifier is None else
                    self.name(qualifier, 'Qualifier') + '.*')
        text = self.expression(value.get('expr'), 'Column', windows=True)
        if value.get('alias') is not None:
            text += ' AS ' + self.name(value['alias'], 'Alias')
        return text

    def grouping(self, value, pad):
        value = _object(value, ('kind', 'items', 'sets'), 'GROUP BY',
                        ('kind',))
        kind = value['kind']
        if kind not in GROUPINGS:
            raise SqlBuilderError(
                f'Grouping must be one of {", ".join(GROUPINGS)}.')
        self.need('group_by')
        if kind != 'columns':
            self.need(GROUPINGS[kind])
        if kind == 'all':
            return f'{pad}GROUP BY ALL'
        if kind == 'grouping_sets':
            sets = _list(value.get('sets'), 'Grouping sets', empty=False)
            written = ', '.join(
                '(' + ', '.join(self.expression(item) for item in
                                _list(entry, 'Grouping set')) + ')'
                for entry in sets)
            return f'{pad}GROUP BY GROUPING SETS ({written})'
        items = self.expressions(value.get('items'), 'Grouping column')
        if kind == 'rollup' and self.dialect['rollup'] == 'with_rollup':
            return f'{pad}GROUP BY {items} WITH ROLLUP'
        return f'{pad}GROUP BY ' + (
            items if kind == 'columns' else f'{kind.upper()} ({items})')

    SELECT_KEYS = ('distinct', 'distinct_on', 'columns', 'from', 'joins',
                   'where', 'group_by', 'having', 'windows', 'qualify')

    def select(self, value, visible_ctes, indent):
        value = _object(value, self.SELECT_KEYS, 'SELECT', ('from',))
        if value.get('qualify') is not None:
            return self.qualified(value, visible_ctes, indent)
        return self.plain_select(value, visible_ctes, indent)

    def plain_select(self, value, visible_ctes, indent, extra=()):
        pad = ' ' * indent
        head = 'SELECT'
        if _flag(value.get('distinct', False), 'distinct'):
            self.need('distinct')
            head += ' DISTINCT'
        if value.get('distinct_on'):
            self.need('distinct_on')
            head += (' DISTINCT ON (' +
                     self.expressions(value['distinct_on'], 'DISTINCT ON') +
                     ')')
        saved = self.windows
        self.windows = {}
        window_text = None
        if value.get('windows') is not None:
            self.need('window.named')
            window_text = self.window_clause(value['windows'])
        columns = [self.column(item) for item in
                   _list(value.get('columns', []), 'Columns')] or ['*']
        columns.extend(extra)
        last = len(columns) - 1
        lines = [pad + head]
        lines.extend(f'{pad}  {text}{"," if index < last else ""}'
                     for index, text in enumerate(columns))
        source = _object(value['from'], ('source', 'alias'), 'FROM',
                         ('source',))
        lines.append(f'{pad}FROM ' + self.source(
            source['source'], source.get('alias'), visible_ctes, indent))
        lines.extend(self.join(item, visible_ctes, pad) for item in
                     _list(value.get('joins', []), 'Joins',
                           limit=LIMITS['joins']))
        if value.get('where') is not None:
            self.need('where')
            lines.append(f'{pad}WHERE {self.condition(value["where"])}')
        if value.get('group_by') is not None:
            lines.append(self.grouping(value['group_by'], pad))
        if value.get('having') is not None:
            self.need('having')
            lines.append(f'{pad}HAVING {self.condition(value["having"])}')
        if window_text:
            lines.append(pad + window_text)
        self.windows = saved
        return lines

    # -- QUALIFY: filter on window results -------------------------------
    def qualified(self, value, visible_ctes, indent):
        """Native QUALIFY where the engine has it, else the same select
        wrapped in a derived table that computes the window results."""
        self.need('qualify')
        pad = ' ' * indent
        if self.dialect['qualify'] == 'native':
            lines = self.plain_select({k: v for k, v in value.items()
                                       if k != 'qualify'}, visible_ctes,
                                      indent)
            saved = self.windows
            self.windows = {}
            if value.get('windows') is not None:
                self.window_clause(value['windows'])
            lines.append(f'{pad}QUALIFY ' + self.condition(
                value['qualify'], windows=True))
            self.windows = saved
            return lines
        outputs = []
        for item in _list(value.get('columns', []), 'Columns'):
            item = _object(item, ('expr', 'alias', 'all'), 'Column')
            if 'all' in item:
                raise SqlBuilderError(
                    'QUALIFY needs named columns, not *: list the columns '
                    'to keep.')
            if item.get('alias') is not None:
                outputs.append(_name(item['alias'], 'Alias'))
            elif isinstance(item.get('expr'), Mapping) and \
                    'column' in item['expr']:
                outputs.append(_name(item['expr']['column'][-1],
                                     'Column name'))
            else:
                raise SqlBuilderError(
                    'With QUALIFY every computed column needs an alias.')
        if not outputs:
            raise SqlBuilderError('QUALIFY needs the columns to keep.')
        if len(set(outputs)) != len(outputs):
            raise SqlBuilderError('QUALIFY output names must differ.')
        # Window functions in the condition become hidden columns.
        hidden: list[tuple[str, str]] = []
        saved_windows = self.windows
        self.windows = {}
        if value.get('windows') is not None:
            self.window_clause(value['windows'])
        condition = self.condition(value['qualify'], windows=True)
        self.windows = saved_windows
        # The condition text holds the windows inline; carry each as a
        # column of the inner select and test the outer one instead.
        for index, text in enumerate(self.window_texts(value['qualify'])):
            hidden.append((f'__q{index + 1}', text))
        outer = condition
        for name, text in hidden:
            outer = outer.replace(text, self.names(name))
        if ' OVER ' in outer:
            raise SqlBuilderError(
                'A window function in QUALIFY cannot be moved into a derived '
                'table here (a parameter inside it?); compute it in a column.')
        inner = self.plain_select(
            {k: v for k, v in value.items() if k != 'qualify'},
            visible_ctes, indent + 4,
            extra=[f'{text} AS {self.names(name)}' for name, text in hidden])
        lines = [f'{pad}SELECT ' + ', '.join(
            self.names(name) for name in outputs), f'{pad}FROM (',
            *inner, f'{pad}) AS {self.names("q")}',
            f'{pad}WHERE {outer}']
        return lines

    def window_texts(self, condition):
        """The written text of each distinct window function in a condition."""
        found: list[str] = []

        def walk(node):
            if isinstance(node, Mapping):
                if 'window' in node and isinstance(node['window'], Mapping) \
                        and 'function' in node['window']:
                    saved, saved_names = list(self.params), list(
                        self.names_of)
                    text = self.x_window(node['window'])
                    self.params, self.names_of = saved, saved_names
                    if text not in found:
                        found.append(text)
                    return
                for item in node.values():
                    walk(item)
            elif isinstance(node, list):
                for item in node:
                    walk(item)
        walk(condition)
        return found

    # -- a compound query ------------------------------------------------
    def order(self, value, aggregates=True):
        value = _object(value, ('expr', 'direction', 'nulls'), 'Order',
                        ('expr',))
        direction = value.get('direction', 'asc')
        if direction not in ('asc', 'desc'):
            raise SqlBuilderError('Direction must be asc or desc.')
        expr_sql = self.expression(value['expr'], 'Order expression',
                                   aggregates=aggregates)
        text = f'{expr_sql} {direction.upper()}'
        if value.get('nulls') is not None:
            if value['nulls'] not in ('first', 'last'):
                raise SqlBuilderError('NULLS must be first or last.')
            if self.dialect['nulls'] == 'emulate':
                # No NULLS FIRST/LAST: sort on "is null" first. ``IS NULL`` is
                # true for a null, and true sorts after false.
                direction_of_nulls = 'DESC' if value['nulls'] == 'first' \
                    else 'ASC'
                return (f'{expr_sql} IS NULL {direction_of_nulls}, '
                        f'{text}')
            self.need('order_by.nulls')
            text += f' NULLS {value["nulls"].upper()}'
        return text

    def operand(self, item, visible_ctes, indent):
        if isinstance(item, Mapping) and set(item) == {'query'}:
            self.need('set.parenthesised')
            return [' ' * indent + '(', *self.compound(
                item['query'], visible_ctes, indent + 2), ' ' * indent + ')']
        return self.select(item, visible_ctes, indent)

    def compound(self, value, visible_ctes, indent=0):
        value = _object(value, ('selects', 'operators', 'order_by', 'limit',
                                'offset'), 'Query', ('selects',))
        selects = _list(value['selects'], 'Query', empty=False,
                        limit=LIMITS['selects'])
        operators = _list(value.get('operators', []), 'Set operators')
        if len(operators) != len(selects) - 1:
            raise SqlBuilderError(
                'Each SELECT after the first needs a set operator.')
        if len(set(operators)) > 1 and any(
                op in ('intersect', 'intersect_all') for op in operators):
            raise SqlBuilderError(
                'INTERSECT binds tighter than UNION and EXCEPT in most '
                'engines and not in others; put the INTERSECT in a CTE or a '
                'derived table.')
        pad = ' ' * indent
        lines = self.operand(selects[0], visible_ctes, indent)
        for operator, select in zip(operators, selects[1:]):
            if operator not in SET_OPERATORS:
                raise SqlBuilderError('Set operator must be one of '
                                      f'{", ".join(SET_OPERATORS)}.')
            self.need(f'set.{operator}')
            lines.append(pad + SET_OPERATORS[operator])
            lines.extend(self.operand(select, visible_ctes, indent))
        order = _list(value.get('order_by', []), 'ORDER BY')
        if order:
            self.need('order_by')
            refusal = self.dialect['rollup_order_by']
            if refusal and any(
                    isinstance(select.get('group_by'), Mapping) and
                    select['group_by'].get('kind') == 'rollup'
                    for select in selects if 'selects' not in select):
                raise SqlBuilderError(refusal)
            lines.append(f'{pad}ORDER BY ' + ', '.join(
                self.order(item) for item in order))
        for key in ('limit', 'offset'):
            number = value.get(key)
            if number is None:
                continue
            if type(number) is not int or number < 0:
                raise SqlBuilderError(
                    f'{key.upper()} must be a whole number of 0 or more.')
            self.need(key)
        limit, offset = value.get('limit'), value.get('offset')
        if offset is not None and limit is None and \
                self.dialect['offset_needs_limit']:
            raise SqlBuilderError('OFFSET needs LIMIT.')
        if self.dialect['limit'] == 'fetch':
            if offset is not None:
                lines.append(f'{pad}OFFSET {offset} ROWS')
            if limit is not None:
                lines.append(f'{pad}FETCH FIRST {limit} ROWS ONLY')
        elif limit is not None:
            lines.append(f'{pad}LIMIT {limit}' + (
                f' OFFSET {offset}' if offset is not None else ''))
        elif offset is not None:
            lines.append(f'{pad}OFFSET {offset}')
        return lines

    # -- the whole statement ---------------------------------------------
    def cte(self, value, visible, recursive):
        value = _object(
            value,
            ('name', 'columns', 'materialized', 'cycle', 'search', 'query'),
            'CTE', ('name', 'query'))
        name = _name(value['name'], 'CTE name')
        if name in visible:
            raise SqlBuilderError(f'Two CTEs are named {name}.')
        head = '  ' + self.names(name)
        if value.get('columns'):
            head += f' ({self.name_list(value["columns"], "CTE column")})'
        head += ' AS'
        materialized = value.get('materialized')
        if materialized is not None:
            self.need('cte.materialized')
            head += (' MATERIALIZED' if _flag(materialized, 'materialized')
                     else ' NOT MATERIALIZED')
        suffix = ''
        if value.get('search') is not None:
            self.need('cte.search')
            if not recursive:
                raise SqlBuilderError('SEARCH requires WITH RECURSIVE.')
            search = _object(value['search'],
                             ('order', 'columns', 'set_column'),
                             'CTE SEARCH', ('order', 'columns', 'set_column'))
            if search['order'] not in ('breadth', 'depth'):
                raise SqlBuilderError('SEARCH is breadth or depth.')
            suffix += (f' SEARCH {search["order"].upper()} FIRST BY '
                       f'{self.name_list(search["columns"], "SEARCH column")}'
                       f' SET {self.name(search["set_column"], "SEARCH SET column")}')
        if value.get('cycle') is not None:
            self.need('cte.cycle')
            if not recursive:
                raise SqlBuilderError('CYCLE requires WITH RECURSIVE.')
            cycle = _object(
                value['cycle'],
                ('columns', 'set_column', 'using_column'),
                'CTE CYCLE',
                ('columns', 'set_column', 'using_column'))
            cycle_cols = self.name_list(cycle['columns'], 'CYCLE column')
            set_raw = _name(cycle['set_column'], 'CYCLE SET column')
            using_raw = _name(cycle['using_column'], 'CYCLE USING column')
            if set_raw == using_raw:
                raise SqlBuilderError(
                    'CYCLE SET column and USING column must differ.')
            suffix += (f' CYCLE {cycle_cols} SET {self.names(set_raw)} '
                       f'USING {self.names(using_raw)}')
        if recursive:
            self.check_recursion(value['query'], name)
        # A recursive CTE may read itself; any CTE reads earlier ones.
        scope = visible + [name] if recursive else list(visible)
        body = self.compound(value['query'], scope, indent=4)
        return name, [head + ' (', *body], suffix

    def check_recursion(self, query, name):
        """A recursive member needs a non-recursive anchor before it, joined
        by UNION or UNION ALL (the engines refuse anything else)."""
        selects = query.get('selects') if isinstance(query, Mapping) else None
        if not isinstance(selects, list) or not selects:
            return

        def reads(select):
            text = repr(select)
            return f"'cte': '{name}'" in text

        if reads(selects[0]) and len(selects) > 1:
            raise SqlBuilderError(
                f'The first SELECT of recursive CTE {name} must not read '
                f'{name}: it is the anchor.')
        if len(selects) > 1 and any(
                op not in ('union', 'union_all')
                for op in query.get('operators', [])):
            raise SqlBuilderError(
                f'Recursive CTE {name} joins its anchor and recursive '
                'member with UNION or UNION ALL.')

    def nested(self, model, indent=0, visible=(), parent=0, scalar=False):
        """A subquery or derived table: a statement of its own, bounded."""
        self.depth += 1
        if self.depth > LIMITS['depth']:
            raise SqlBuilderError('Subqueries are nested too deeply.')
        try:
            lines = self.statement_lines(model, list(visible),
                                         indent or 0, nested=True)
        finally:
            self.depth -= 1
        return '\n'.join(lines).strip() if indent == 0 else '\n'.join(lines)

    def statement_lines(self, model, outer=(), indent=0, nested=False):
        model = _object(model, ('model', 'with', 'recursive', 'query'),
                        'Query model', ('query',))
        marker = model.get('model')
        if marker is not None and marker not in MODEL_VERSIONS:
            raise SqlBuilderError(
                f'Query model {marker} is not supported (use '
                f'{", ".join(MODEL_VERSIONS)}).')
        ctes = _list(model.get('with', []), 'WITH', limit=LIMITS['ctes'])
        recursive = _flag(model.get('recursive', False), 'recursive')
        if recursive and not ctes:
            raise SqlBuilderError('RECURSIVE needs a CTE.')
        lines, visible = [], list(outer)
        if ctes:
            self.need('cte')
            if nested:
                self.need('cte.derived')
            if recursive:
                self.need('cte.recursive')
            lines.append('WITH RECURSIVE' if recursive else 'WITH')
            for index, item in enumerate(ctes):
                name, written, suffix = self.cte(item, visible, recursive)
                lines.extend(written)
                lines.append('  )' + suffix + (
                    ',' if index < len(ctes) - 1 else ''))
                visible.append(name)
        if indent:
            lines = [' ' * indent + line for line in lines]
        lines.extend(self.compound(model['query'], visible, indent))
        return lines

    def statement(self, model):
        return '\n'.join(self.statement_lines(model))


def build(model: Mapping[str, Any], names: Callable[[str], str],
          available: Mapping[str, Mapping[str, Any]],
          dialect: Mapping[str, Any] | None = None) -> str:
    """The statement for ``model``, or SqlBuilderError."""
    return _written(model, names, available, dialect, None, False)[0]


def build_with_params(model: Mapping[str, Any], names: Callable[[str], str],
                      available: Mapping[str, Mapping[str, Any]],
                      dialect: Mapping[str, Any] | None = None,
                      values: Mapping[str, Any] | None = None
                      ) -> tuple[str, list]:
    """The statement and its bound values, in order of appearance.

    A parameter is written with the dialect's placeholder and its value is
    returned beside the statement, never written into it. With the ``format``
    placeholder every other percent sign is doubled, so the driver reads the
    statement back as written.
    """
    return _written(model, names, available, dialect, values or {}, True)


def _written(model, names, available, dialect, values, parameters):
    writer = _Writer(names, available, dialect, values, parameters)
    statement = writer.statement(model)
    if writer.backslash and writer.dialect['text'] == 'mysql':
        # A hexadecimal literal takes the charset's default collation and a
        # quoted one the connection's; MariaDB refuses to compare the two
        # (illegal mix of collations), so one hex value makes them all hex.
        writer = _Writer(names, available,
                         {**writer.dialect, 'text': 'mysql-hex'},
                         values, parameters)
        statement = writer.statement(model)
    if not parameters:
        return statement, []
    style = writer.dialect['placeholder']
    if style == 'format':
        statement = statement.replace('%', '%%')
    import re
    if style == 'named':
        named: dict = {}

        def place_named(match):
            index = int(match.group(1))
            name = writer.names_of[index]
            if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
                raise SqlBuilderError(
                    f'Parameter {name} cannot be written as :name.')
            named[name] = writer.params[index]
            return ':' + name
        return re.sub('\x00P(\\d+)\x00', place_named, statement), named
    marker = '%s' if style == 'format' else '?'
    found: list = []

    def place(match):
        found.append(writer.params[int(match.group(1))])
        return marker
    return re.sub('\x00P(\\d+)\x00', place, statement), found


def build_stage_preview(model: Mapping[str, Any], stage: str | None,
                        names: Callable[[str], str],
                        available: Mapping[str, Mapping[str, Any]],
                        dialect: Mapping[str, Any] | None = None,
                        limit: int = 50) -> str:
    """Compile a bounded read-only preview for a CTE stage or final query."""
    if type(limit) is not int or not (1 <= limit <= 500):
        raise SqlBuilderError(
            'Preview limit must be an integer from 1 to 500.'
        )
    if not isinstance(model, Mapping):
        raise SqlBuilderError('Query model must be an object.')
    has_limit = (available.get('limit') or {}).get('available') is True
    if stage is None:
        query_raw = _object(
            model.get('query'),
            ('selects', 'operators', 'order_by', 'limit', 'offset'),
            'Query', ('selects',))
        preview_query = dict(query_raw)
        if has_limit:
            existing = preview_query.get('limit')
            if type(existing) is int and existing >= 0:
                preview_query['limit'] = min(existing, limit)
            else:
                preview_query['limit'] = limit
        preview_model: dict[str, Any] = {**dict(model), 'query': preview_query}
        return build(preview_model, names, available, dialect)

    stage_name = _name(stage, 'Preview CTE stage')
    ctes = _list(model.get('with', []), 'WITH', empty=False,
                 limit=LIMITS['ctes'])
    cutoff = None
    for idx, item in enumerate(ctes):
        if isinstance(item, Mapping) and item.get('name') == stage_name:
            cutoff = idx
            break
    if cutoff is None:
        raise SqlBuilderError(f'No CTE named {stage_name} is in WITH.')
    stage_query: dict[str, Any] = {
        'selects': [{
            'from': {'source': {'cte': stage_name}},
            'columns': [],
        }],
    }
    if has_limit:
        stage_query['limit'] = limit
    preview_model = {
        'recursive': model.get('recursive', False),
        'with': list(ctes[:cutoff + 1]),
        'query': stage_query,
    }
    return build(preview_model, names, available, dialect)


_SYSTEM_SCHEMA_NAMES = frozenset({
    'pg_catalog',
    'information_schema',
    'pg_toast',
    'mysql',
    'performance_schema',
    'sys',
    'crdb_internal',
})
_SYSTEM_OBJECT_PREFIXES = (
    'RDB$',
    'MON$',
    'SEC$',
    'PLG$',
    'PROFILER$',
    'SQLITE_',
    'PG_TOAST_',
)


def _is_system_resource(
    resource: Mapping[str, Any],
    system_paths: set[tuple[str, ...]],
) -> bool:
    native = resource.get('native')
    if resource.get('system_object') is True or (
        isinstance(native, Mapping) and native.get('system_object') is True
    ):
        return True
    path = tuple(str(p) for p in (resource.get('display_path') or ()))
    if any(path[:size] in system_paths for size in range(1, len(path) + 1)):
        return True
    if any(seg.lower() in _SYSTEM_SCHEMA_NAMES for seg in path[:-1]):
        return True
    name = str(resource.get('display_name') or (path[-1] if path else '')).upper()
    if name.startswith(_SYSTEM_OBJECT_PREFIXES):
        return True
    return False


def relations(catalog: Sequence[Mapping[str, Any]], kinds: Sequence[str],
              columns: Callable[[Mapping[str, Any]], list[str]]
              ) -> list[dict]:
    """The catalog's relations with their columns, for the form's pickers."""
    system_paths: set[tuple[str, ...]] = set()
    for resource in catalog:
        native = resource.get('native')
        if resource.get('system_object') is True or (
            isinstance(native, Mapping) and native.get('system_object') is True
        ):
            path = tuple(str(p) for p in (resource.get('display_path') or ()))
            if path:
                system_paths.add(path)
    found = []
    for resource in catalog:
        if resource.get('resource_kind') not in kinds:
            continue
        entry: dict[str, Any] = {
            'path': list(resource.get('display_path') or ()),
            'kind': resource['resource_kind'],
            'name': resource.get('display_name'),
            'columns': columns(resource),
        }
        if _is_system_resource(resource, system_paths):
            entry['system_object'] = True
        found.append(entry)
    return sorted(found, key=lambda item: item['path'])
