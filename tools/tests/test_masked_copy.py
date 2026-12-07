"""The copy executor of a masked copy (DD-TD-03 to DD-TD-05), run against real engines: SQLite and DuckDB always, PostgreSQL and
MariaDB when ``CDEADMIN_ROUNDTRIP_POSTGRESQL`` / ``CDEADMIN_ROUNDTRIP_MARIADB`` name a server (``source .devstate/live/env.sh``).
Every table it makes is dropped afterwards."""
import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint, CopyError, copy_tables  # noqa: E402
from pgadmin.cdeadmin.data_developer.masking import MaskingPlan  # noqa: E402

KEY = b'k' * 32
SUFFIX = uuid.uuid4().hex[:6]
CUSTOMERS, ORDERS = 'cust_' + SUFFIX, 'ord_' + SUFFIX
RULES = {
    CUSTOMERS: {'id': {'rule': 'hash', 'domain': 'cust', 'as': 'integer', 'digits': 9}, 'email': {'rule': 'hash', 'domain': 'mail'},
                'name': {'rule': 'fixed', 'value': 'Customer'}, 'note': 'null', 'city': 'keep'},
    ORDERS: {'customer_id': {'rule': 'hash', 'domain': 'cust', 'as': 'integer', 'digits': 9}, 'total': 'keep'},
}


def engines():
    found = ['sqlite', 'duckdb']
    if os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL'):
        found.append('postgresql')
    if os.environ.get('CDEADMIN_ROUNDTRIP_MARIADB'):
        found.append('mariadb')
    return found


class World:
    """Two connections of one engine (a source and a target) and the SQL it needs. SQLite and DuckDB use two files; PostgreSQL uses
    two schemas and MariaDB two databases of the live server, so the same table names exist on both sides."""

    def __init__(self, engine, tmp_path):
        self.engine = engine
        self.begin = None
        if engine == 'sqlite':
            self.a, self.b = sqlite3.connect(str(tmp_path / 'a.db')), sqlite3.connect(str(tmp_path / 'b.db'))
            self.style, self.quote, self.types = 'qmark', '"', ('INTEGER', 'TEXT', 'REAL')
        elif engine == 'duckdb':
            import duckdb
            self.a, self.b = duckdb.connect(str(tmp_path / 'a.duck')), duckdb.connect(str(tmp_path / 'b.duck'))
            self.style, self.quote, self.types = 'qmark', '"', ('INTEGER', 'VARCHAR', 'DOUBLE')
            self.begin = 'BEGIN'                                 # DuckDB's Python connection commits each statement unless told to begin
        elif engine == 'postgresql':
            import psycopg
            self.s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_POSTGRESQL'])
            self.names = ('s_' + SUFFIX, 't_' + SUFFIX)
            admin = psycopg.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'], password=self.s['password'],
                                    dbname=self.s['database'], autocommit=True)
            for name in self.names:
                admin.execute('CREATE SCHEMA "%s"' % name)
            admin.close()
            make = lambda schema: psycopg.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'],  # noqa: E731
                                                  password=self.s['password'], dbname=self.s['database'], options='-csearch_path=' + schema)
            self.a, self.b = make(self.names[0]), make(self.names[1])
            self.style, self.quote, self.types = 'format', '"', ('BIGINT', 'TEXT', 'DOUBLE PRECISION')
        else:
            import mariadb
            self.s = json.loads(os.environ['CDEADMIN_ROUNDTRIP_MARIADB'])
            self.names = ('mca_' + SUFFIX, 'mcb_' + SUFFIX)
            admin = mariadb.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'], password=self.s['password'],
                                    autocommit=True)
            for name in self.names:
                admin.cursor().execute('CREATE DATABASE `%s`' % name)
            admin.close()
            make = lambda database: mariadb.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'],  # noqa: E731
                                                    password=self.s['password'], database=database, autocommit=False)
            self.a, self.b = make(self.names[0]), make(self.names[1])
            self.style, self.quote, self.types = 'qmark', '`', ('BIGINT', 'VARCHAR(80)', 'DOUBLE')

    def endpoint(self, side):
        return CopyEndpoint(side, paramstyle=self.style, quote=self.quote, begin=self.begin if side is self.b else None, direct=self.engine == 'duckdb')

    def run(self, side, sql, params=()):
        cursor = side.cursor()
        cursor.execute(sql, params) if params else cursor.execute(sql)
        out = cursor.fetchall() if cursor.description else []
        cursor.close()
        return out

    def create(self, side, name, columns):
        self.run(side, 'CREATE TABLE %s (%s)' % (name, ', '.join('%s %s' % c for c in columns)))
        side.commit()

    def close(self):
        for side in (self.a, self.b):
            try:
                side.rollback()
            except Exception:  # noqa: BLE001
                pass
            side.close()
        if self.engine == 'postgresql':
            import psycopg
            admin = psycopg.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'], password=self.s['password'],
                                    dbname=self.s['database'], autocommit=True)
            for name in self.names:
                admin.execute('DROP SCHEMA IF EXISTS "%s" CASCADE' % name)
            admin.close()
        elif self.engine == 'mariadb':
            import mariadb
            admin = mariadb.connect(host=self.s['host'], port=int(self.s['port']), user=self.s['user'], password=self.s['password'],
                                    autocommit=True)
            for name in self.names:
                admin.cursor().execute('DROP DATABASE IF EXISTS `%s`' % name)
            admin.close()


@pytest.fixture(params=engines())
def world(request, tmp_path):
    w = World(request.param, tmp_path)
    integer, text, real = w.types
    for side in (w.a, w.b):
        w.create(side, CUSTOMERS, [('id', integer), ('email', text), ('name', text), ('note', text), ('city', text)])
        w.create(side, ORDERS, [('customer_id', integer), ('total', real)])
    ph = '?' if w.style == 'qmark' else '%s'
    for i in range(1, 8):
        w.run(w.a, 'INSERT INTO %s VALUES (%s)' % (CUSTOMERS, ', '.join([ph] * 5)), (i, 'user%d@example.test' % i, 'Name %d' % i, 'private %d' % i, 'Oslo'))
        for j in range(2):
            w.run(w.a, 'INSERT INTO %s VALUES (%s, %s)' % (ORDERS, ph, ph), (i, 10.5 * (i + j)))
    w.a.commit()
    yield w
    w.close()


def plan():
    return MaskingPlan(RULES, key=KEY)


# The second table cannot be written: its target column refuses NULL and the plan nulls it. Every engine enforces that.
BAD = MaskingPlan({CUSTOMERS: RULES[CUSTOMERS], ORDERS: {'total': 'null'}}, key=KEY)


def break_orders(world):
    world.run(world.b, 'DROP TABLE %s' % ORDERS)
    world.create(world.b, ORDERS, [('customer_id', world.types[0]), ('total', world.types[2] + ' NOT NULL')])


TABLES = [{'source': CUSTOMERS}, {'source': ORDERS}]


def test_a_masked_copy_masks_what_the_rules_say_keeps_joins_and_reports_matching_counts(world):
    result = copy_tables(world.endpoint(world.a), world.endpoint(world.b), TABLES, plan(), batch_size=3)
    assert result['outcome'] == 'ok' and result['committed'] is True and result['committed_tables'] == [CUSTOMERS, ORDERS]
    customers = world.run(world.b, 'SELECT id, email, name, note, city FROM %s ORDER BY id' % CUSTOMERS)
    assert len(customers) == 7
    assert all(row[2] == 'Customer' and row[3] is None and row[4] == 'Oslo' for row in customers)
    assert all('@example.test' not in str(row[1]) and 'user' not in str(row[1]) for row in customers)
    assert len({row[1] for row in customers}) == 7                                    # distinct inputs stay distinct here
    # a key and its foreign key were masked in the same domain, so the join still works
    joined = world.run(world.b, 'SELECT COUNT(*) FROM %s o JOIN %s c ON c.id = o.customer_id' % (ORDERS, CUSTOMERS))
    assert int(joined[0][0]) == 14
    report = result['report']['tables']
    assert report[CUSTOMERS]['source_rows'] == report[CUSTOMERS]['target_rows'] == 7 and report[CUSTOMERS]['row_counts_match'] is True
    assert report[CUSTOMERS]['batches'] == 3                                            # 7 rows in batches of 3
    assert report[CUSTOMERS]['columns']['name']['fixed'] == 7 and result['report']['unmasked_columns'] >= 0
    assert 'user1@example.test' not in json.dumps(result)                                  # the report never carries a value
    assert world.run(world.a, 'SELECT COUNT(*) FROM %s' % CUSTOMERS)[0][0] == 7           # the source is untouched


def test_the_same_key_gives_the_same_copy_and_another_key_does_not(world):
    copy_tables(world.endpoint(world.a), world.endpoint(world.b), [{'source': CUSTOMERS}], MaskingPlan({CUSTOMERS: RULES[CUSTOMERS]}, key=KEY))
    first = world.run(world.b, 'SELECT email FROM %s ORDER BY id' % CUSTOMERS)
    world.run(world.b, 'DELETE FROM %s' % CUSTOMERS)
    world.b.commit()
    copy_tables(world.endpoint(world.a), world.endpoint(world.b), [{'source': CUSTOMERS}], MaskingPlan({CUSTOMERS: RULES[CUSTOMERS]}, key=KEY))
    assert world.run(world.b, 'SELECT email FROM %s ORDER BY id' % CUSTOMERS) == first
    world.run(world.b, 'DELETE FROM %s' % CUSTOMERS)
    world.b.commit()
    copy_tables(world.endpoint(world.a), world.endpoint(world.b), [{'source': CUSTOMERS}], MaskingPlan({CUSTOMERS: RULES[CUSTOMERS]}, key=b'z' * 32))
    assert world.run(world.b, 'SELECT email FROM %s ORDER BY id' % CUSTOMERS) != first


def test_a_failure_in_a_later_table_rolls_back_every_table_of_an_atomic_copy(world):
    break_orders(world)
    result = copy_tables(world.endpoint(world.a), world.endpoint(world.b), TABLES, BAD, batch_size=3)
    assert result['outcome'] == 'failed' and result['committed'] is False and result['rolled_back'] == 'everything'
    assert 'error_type' in result['error'] and 'user1@example.test' not in json.dumps(result)
    assert world.run(world.b, 'SELECT COUNT(*) FROM %s' % CUSTOMERS)[0][0] == 0                 # the first table did not stay


def test_per_table_commits_say_exactly_what_was_kept_when_a_later_table_fails(world):
    break_orders(world)
    result = copy_tables(world.endpoint(world.a), world.endpoint(world.b), TABLES, BAD, atomic=False)
    assert result['outcome'] == 'failed' and result['committed_tables'] == [CUSTOMERS] and result['committed'] is True
    assert world.run(world.b, 'SELECT COUNT(*) FROM %s' % CUSTOMERS)[0][0] == 7
    assert world.run(world.b, 'SELECT COUNT(*) FROM %s' % ORDERS)[0][0] == 0


def test_a_cancellation_between_batches_rolls_back(world):
    calls = {'n': 0}

    def stop():
        calls['n'] += 1
        return calls['n'] > 2
    result = copy_tables(world.endpoint(world.a), world.endpoint(world.b), [{'source': CUSTOMERS}], plan(), batch_size=2, should_stop=stop)
    assert result['outcome'] == 'cancelled' and result['committed'] is False
    assert world.run(world.b, 'SELECT COUNT(*) FROM %s' % CUSTOMERS)[0][0] == 0


def test_refusals_happen_before_any_row_is_read(world):
    src, dst = world.endpoint(world.a), world.endpoint(world.b)
    with pytest.raises(CopyError, match='onto itself'):
        copy_tables(src, src, [{'source': CUSTOMERS}], plan())
    copy_tables(src, dst, [{'source': CUSTOMERS}], plan())
    with pytest.raises(CopyError, match='already has rows'):
        copy_tables(src, dst, [{'source': CUSTOMERS}], plan())
    again = copy_tables(src, dst, [{'source': CUSTOMERS}], plan(), allow_nonempty=True)
    assert again['outcome'] == 'ok' and world.run(world.b, 'SELECT COUNT(*) FROM %s' % CUSTOMERS)[0][0] == 14
    with pytest.raises(CopyError, match='cannot be read'):
        copy_tables(src, dst, [{'source': 'no_such_table_' + SUFFIX}], plan())
    with pytest.raises(CopyError, match='which the table does not have'):
        copy_tables(src, dst, [{'source': ORDERS}], MaskingPlan({ORDERS: {'no_such_col': 'null'}}, key=KEY))
    with pytest.raises(CopyError, match='two sources'):
        copy_tables(src, dst, [{'source': ORDERS, 'target': ORDERS}, {'source': CUSTOMERS, 'target': ORDERS}], plan())
    for bad in (0, -1, 10**6, True, 'x'):
        with pytest.raises(CopyError, match='batch'):
            copy_tables(src, dst, [{'source': ORDERS}], plan(), batch_size=bad)
    with pytest.raises(CopyError, match='at least one'):
        copy_tables(src, dst, [], plan())


def test_columns_that_differ_are_refused_naming_them_but_not_their_values(world):
    world.run(world.b, 'DROP TABLE %s' % ORDERS)
    world.create(world.b, ORDERS, [('customer_id', world.types[0]), ('extra_col', world.types[2])])
    with pytest.raises(CopyError) as caught:
        copy_tables(world.endpoint(world.a), world.endpoint(world.b), [{'source': ORDERS}], plan())
    assert 'total' in str(caught.value) and 'extra_col' in str(caught.value)


def test_identifiers_are_quoted_and_a_hostile_name_is_one_name(world):
    from pgadmin.cdeadmin.data_developer.copier import CopyEndpoint as E
    q = world.quote
    endpoint = E(world.a, paramstyle=world.style, quote=q)
    assert endpoint.name('a' + q + 'b') == q + 'a' + q + q + 'b' + q
    for bad in ('', 'a\nb', 'x' * 256, None, 5):
        with pytest.raises(CopyError):
            endpoint.name(bad)
    with pytest.raises(CopyError):
        E(world.a, paramstyle='named')
