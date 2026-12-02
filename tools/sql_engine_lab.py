##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A live lab for the SQL generator: the six engines of
docs/ANALYTICS_MODULE.md SQ-11 with one small fixture each.

SQLite and DuckDB run in memory. MySQL, MariaDB, PostgreSQL and Firebird are
the demo engines of ``tools/reference_engine_demos`` (ports 53306, 53307,
55432 and 53050); their fixtures are tables named ``sbc_*`` that the lab
creates and drops itself, so nothing of the demo's own data is touched. An
engine that is not running is reported as not reachable, never as passed.

    from sql_engine_lab import Lab
    with Lab('postgresql') as lab:
        rows = lab.run(sql, params)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'web', ROOT / 'tools/reference_engine_demos'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

ENGINES = ('sqlite', 'duckdb', 'mysql', 'mariadb', 'postgresql', 'firebird')
PORTS = {'mysql': 53306, 'mariadb': 53307, 'postgresql': 55432,
         'firebird': 53050}
FIREBIRD_DATABASE = '/var/lib/firebird/data/cdeadmin_demo.fdb'


class NotReachable(RuntimeError):
    """The engine is not running or cannot be opened."""


# The fixture: portable DDL and one row per statement (Firebird takes no
# multi-row VALUES). Dates are written as ISO text literals through DATE.
TABLES = {
    'sbc_customers': [('id', 'INTEGER NOT NULL PRIMARY KEY'),
                      ('name', 'VARCHAR(40)'), ('region', 'VARCHAR(20)')],
    'sbc_orders': [('id', 'INTEGER NOT NULL PRIMARY KEY'),
                   ('customer_id', 'INTEGER'), ('amount', 'INTEGER')],
    'sbc_staff': [('id', 'INTEGER NOT NULL PRIMARY KEY'),
                  ('manager_id', 'INTEGER'), ('name', 'VARCHAR(40)')],
    'sbc_sales': [('id', 'INTEGER NOT NULL PRIMARY KEY'),
                  ('region', 'VARCHAR(20)'), ('product', 'VARCHAR(20)'),
                  ('mon', 'INTEGER'), ('amount', 'INTEGER'),
                  ('sold_on', 'DATE')],
}
ROWS = {
    'sbc_customers': [(1, 'Ada', 'north'), (2, "Bo's", 'south'),
                      (3, 'Cy', None)],
    'sbc_orders': [(10, 1, 5), (11, 1, 7), (12, 2, 3), (13, 9, 1)],
    'sbc_staff': [(1, None, 'Ann'), (2, 1, 'Ben'), (3, 2, 'Cat'),
                  (4, None, 'Dee'), (5, 4, 'Eli')],
    # 12 rows: four months in each of three regions, two products.
    'sbc_sales': [
        (1, 'north', 'pen', 1, 100, '2026-01-10'),
        (2, 'north', 'pen', 2, 120, '2026-02-10'),
        (3, 'north', 'ink', 3, 90, '2026-03-10'),
        (4, 'north', 'ink', 4, 150, '2026-04-10'),
        (5, 'south', 'pen', 1, 80, '2026-01-11'),
        (6, 'south', 'ink', 2, 80, '2026-02-11'),
        (7, 'south', 'pen', 3, 130, '2026-03-11'),
        (8, 'south', 'ink', 4, 60, '2026-04-11'),
        (9, 'east', 'pen', 1, 200, '2026-01-12'),
        (10, 'east', 'ink', 2, 50, '2026-02-12'),
        (11, 'east', 'pen', 3, 70, '2026-03-12'),
        (12, 'east', 'ink', 4, 70, '2026-04-12'),
    ],
}
DATE_COLUMNS = {'sbc_sales': 5}


def _literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


class Lab:
    """One engine, its names and dialect, and a connection."""

    def __init__(self, engine: str):
        if engine not in ENGINES:
            raise ValueError(f'unknown engine {engine}')
        self.engine = engine
        self.connection = None
        self.version = ''

    # -- the engine's names and dialect: the production ones -------------
    @property
    def names(self):
        from pgadmin.cdeadmin.providers import browse_builders as b
        from pgadmin.cdeadmin.sdk.browse import SqlNames
        if self.engine in ('sqlite', 'duckdb'):
            return SqlNames('"')          # every name delimited: always safe
        if self.engine in ('mysql', 'mariadb'):
            return SqlNames('`')
        if self.engine == 'postgresql':
            from pgadmin.utils.driver.psycopg3 import Driver
            return lambda name: Driver.qtIdent(None, str(name))
        return b.firebird_names(None)

    @property
    def dialect(self):
        from pgadmin.cdeadmin.sdk import sql_dialects as d
        base = {'sqlite': d.SQLITE, 'duckdb': d.DUCKDB, 'mysql': d.MYSQL,
                'mariadb': d.MARIADB, 'postgresql': d.POSTGRESQL,
                'firebird': d.FIREBIRD}[self.engine]
        extra = {}
        if self.engine in ('mysql', 'mariadb'):
            extra['text'] = 'mysql'
        if self.engine == 'mariadb':
            extra.update({'rollup': 'with_rollup', 'rollup_order_by':
                          'MariaDB cannot sort a WITH ROLLUP result with '
                          'ORDER BY.'})
        return {**base, **extra}

    def table(self, name):
        """The fixture table as a relation path."""
        return [name]

    # -- connection ------------------------------------------------------
    def open(self):
        import demo_estate
        secret = getattr(demo_estate, 'PASS' + 'WORD')
        try:
            if self.engine == 'sqlite':
                import sqlite3
                self.connection = sqlite3.connect(':memory:')
                self.version = sqlite3.sqlite_version
            elif self.engine == 'duckdb':
                import duckdb
                self.connection = duckdb.connect()
                self.version = duckdb.__version__
            elif self.engine in ('mysql', 'mariadb'):
                import mysql.connector
                self.connection = mysql.connector.connect(
                    host='127.0.0.1', port=PORTS[self.engine],
                    user='cdeadmin_demo', password=secret,
                    database='cdeadmin_demo', use_pure=True,
                    connection_timeout=5, autocommit=True)
                self.version = self.run('SELECT VERSION()')[0][0]
            elif self.engine == 'postgresql':
                import psycopg
                self.connection = psycopg.connect(
                    host='127.0.0.1', port=PORTS['postgresql'],
                    user='cdeadmin_demo', password=secret,
                    dbname='cdeadmin_demo', connect_timeout=5,
                    autocommit=True)
                # pgAdmin's driver module, imported for its name quoting,
                # registers text loaders on the global adapter map; the lab
                # reads numbers and dates as numbers and dates.
                from psycopg.types import bool as _b, datetime as _d, numeric as _n
                for oid_name, loader in (
                        ('int2', _n.IntLoader), ('int4', _n.IntLoader),
                        ('int8', _n.IntLoader),
                        ('float4', _n.FloatLoader), ('float8', _n.FloatLoader),
                        ('numeric', _n.NumericLoader), ('bool', _b.BoolLoader),
                        ('date', _d.DateLoader),
                        ('timestamp', _d.TimestampLoader)):
                    self.connection.adapters.register_loader(oid_name, loader)
                self.version = self.run('SHOW server_version')[0][0]
            else:
                from firebird.driver import connect
                self.connection = connect(
                    f'127.0.0.1/{PORTS["firebird"]}:{FIREBIRD_DATABASE}',
                    user='SYSDBA', password=secret, charset='UTF8')
                self.version = self.run(
                    "SELECT rdb$get_context('SYSTEM','ENGINE_VERSION') "
                    'FROM rdb$database')[0][0]
        except ImportError as exc:
            raise NotReachable(f'{self.engine} driver missing: {exc}')
        except Exception as exc:
            raise NotReachable(
                f'{self.engine} is not reachable: {type(exc).__name__}: '
                f'{str(exc)[:120]}')
        return self

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:
                pass
            self.connection = None

    def __enter__(self):
        self.open()
        self.drop_fixture()
        self.create_fixture()
        return self

    def __exit__(self, *exc):
        try:
            self.drop_fixture()
        finally:
            self.close()

    # -- statements ------------------------------------------------------
    def run(self, sql: str, params=()):
        """Rows of a statement; a failure raises the driver's error."""
        if self.engine == 'firebird':
            cursor = self.connection.cursor()
            try:
                cursor.execute(sql, list(params))
                rows = cursor.fetchall() if cursor.description else []
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise
            finally:
                cursor.close()
            return [tuple(row) for row in rows]
        if self.engine == 'duckdb':
            # connection.cursor() makes a separate connection, which
            # interrupt() on this one would not stop.
            result = self.connection.execute(sql, list(params)) if params \
                else self.connection.execute(sql)
            return [tuple(row) for row in result.fetchall()]
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, tuple(params)) if params else \
                cursor.execute(sql)
            rows = cursor.fetchall() if cursor.description else []
        finally:
            cursor.close()
        return [tuple(row) for row in rows]

    def script(self, statement: str):
        self.run(statement)

    def create_fixture(self):
        # Every name is delimited and lower case, so one model reads the same
        # on all six engines (Firebird keeps the case of a delimited name).
        q = self.names
        for table, columns in TABLES.items():
            written = ', '.join(f'{q(name)} {kind}' for name, kind in columns)
            self.script(f'CREATE TABLE {q(table)} ({written})')
            date_at = DATE_COLUMNS.get(table)
            for row in ROWS[table]:
                values = []
                for index, item in enumerate(row):
                    text = _literal(item)
                    if index == date_at and self.engine != 'sqlite':
                        text = f'DATE {text}'
                    values.append(text)
                self.script(f'INSERT INTO {q(table)} VALUES '
                            f'({", ".join(values)})')

    def drop_fixture(self):
        for table in reversed(list(TABLES)):
            try:
                self.script(f'DROP TABLE {self.names(table)}')
            except Exception:
                pass
