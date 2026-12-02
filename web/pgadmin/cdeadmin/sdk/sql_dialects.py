##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""How each engine writes what standard SQL leaves open, for the one SQL
generator (``sdk/sql_builder.py``, docs/ANALYTICS_MODULE.md SQ-11).

The generator knows the model; these tables know the engines. Each is
checked against the live engine by ``tools/tests/test_sql_corpus.py``: a
form listed here is a form that engine ran.
"""

# MySQL and MariaDB text rules and ROLLUP forms stay with their providers
# (mysql_family/provider.py); these add the SQL Analytics forms they share.
_MYSQL_FORMS = {
    'explain': 'EXPLAIN',
    'concat': 'function', 'nulls': 'emulate', 'placeholder': 'format',
    'cast_types': {
        'integer': 'SIGNED', 'bigint': 'SIGNED', 'smallint': 'SIGNED',
        'double': 'DOUBLE', 'text': 'CHAR', 'date': 'DATE',
        'timestamp': 'DATETIME', 'boolean': 'SIGNED', 'numeric': 'DECIMAL'},
    'functions': {
        'date_add_days': {'args': (2, 2),
                          'template': 'DATE_ADD({0}, INTERVAL {1} DAY)'}},
}

MYSQL = {**_MYSQL_FORMS, 'values': 'row'}
MARIADB = dict(_MYSQL_FORMS)

POSTGRESQL = {
    'explain': 'EXPLAIN',
    'integer_division': 'cast', 'placeholder': 'format',
    'offset_needs_limit': False,
    'cast_types': {'text': 'TEXT'},
    'functions': {
        # round(double precision, integer) does not exist in PostgreSQL.
        'round': {'args': (1, 2), 'templates': {
            1: 'ROUND({0})', 2: 'ROUND(CAST({0} AS NUMERIC), {1})'}},
        'date_add_days': {'args': (2, 2), 'template':
                          '(CAST({0} AS DATE) + CAST({1} AS INTEGER))'}},
}

SQLITE = {
    'explain': 'EXPLAIN QUERY PLAN',
    'integer_division': 'cast', 'placeholder': 'qmark',
    'cast_types': {'double': 'REAL', 'text': 'TEXT', 'timestamp': 'TEXT',
                   'date': 'TEXT',
                   'boolean': 'INTEGER', 'numeric': 'NUMERIC'},
    'functions': {
        'year': {'args': (1, 1), 'template':
                 "CAST(strftime('%Y', {0}) AS INTEGER)"},
        'month': {'args': (1, 1), 'template':
                  "CAST(strftime('%m', {0}) AS INTEGER)"},
        'day': {'args': (1, 1), 'template':
                "CAST(strftime('%d', {0}) AS INTEGER)"},
        'date_add_days': {'args': (2, 2), 'template':
                          "date({0}, '+' || {1} || ' days')"}},
}

DUCKDB = {
    'explain': 'EXPLAIN',
    'qualify': 'native', 'placeholder': 'qmark', 'ignore_nulls': 'inside',
    'cast_types': {'text': 'VARCHAR'},
    'functions': {
        'date_add_days': {'args': (2, 2), 'template':
                          '(CAST({0} AS DATE) + CAST({1} AS INTEGER))'}},
}

FIREBIRD = {
    'case_text': 'varchar', 'limit': 'fetch', 'integer_division': 'cast', 'placeholder': 'qmark',
    'offset_needs_limit': False,
    'cast_types': {'text': 'VARCHAR(4000)', 'double': 'DOUBLE PRECISION'},
    'functions': {
        'length': {'args': (1, 1), 'template': 'CHAR_LENGTH({0})'},
        'substr': {'args': (2, 3), 'templates': {
            2: 'SUBSTRING({0} FROM {1})',
            3: 'SUBSTRING({0} FROM {1} FOR {2})'}},
        'date_add_days': {'args': (2, 2), 'template':
                          'DATEADD({1} DAY TO {0})'}},
}
