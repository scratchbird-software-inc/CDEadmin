"""SQL building, catalog queries and the remote reader (docs/ANALYTICS_JOB_MODEL.md section 5), with sqlite as a real engine."""
import datetime
import sqlite3

import pytest

from pgadmin.cdeadmin.bi_jobs import catalog
from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
from pgadmin.cdeadmin.bi_jobs.datasource import normalize_datasource
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
from pgadmin.cdeadmin.bi_jobs.query import build_select, quote, qualified
from pgadmin.cdeadmin.bi_jobs.remote_reader import QueryReader, describe_object, list_objects, preview, split_name


def ds(**over):
    base = {'name': 'orders', 'mode': 'live', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'public.orders'},
            'columns': [{'name': 'order_id'}, {'name': 'amount'}]}
    base.update(over)
    return normalize_datasource(base)


def test_names_are_quoted_per_engine_and_unsafe_names_refused():
    assert qualified('postgresql', 'public.orders') == '"public"."orders"' and qualified('mysql', 'sales.orders') == '`sales`.`orders`'
    assert quote('firebird', 'ORDERS') == '"ORDERS"'
    for bad in ('a"b', 'a;drop', 'a\nb', ''):
        with pytest.raises(BIJobError):
            quote('postgresql', bad)
    with pytest.raises(BIJobError):
        quote('mysql', 'a`b')


@pytest.mark.parametrize('dialect,marker,first,tail', [
    ('postgresql', '%s', '', ' LIMIT 10'), ('mysql', '%s', '', ' LIMIT 10'), ('mariadb', '%s', '', ' LIMIT 10'),
    ('firebird', '?', 'FIRST 10 ', ''), ('sqlite', '?', '', ' LIMIT 10'), ('duckdb', '?', '', ' LIMIT 10')])
def test_select_uses_each_engines_limit_and_marker(dialect, marker, first, tail):
    d = ds(filter={'all': [{'column': 'amount', 'op': 'gt', 'value': 5}]}, sort=[{'column': 'order_id', 'direction': 'desc'}])
    sql, params = build_select(d, dialect, limit=10)
    q = '`' if dialect in ('mysql', 'mariadb') else '"'
    assert sql.startswith(f'SELECT {first}{q}order_id{q}, {q}amount{q} FROM ')
    assert f'WHERE {q}amount{q} > {marker}' in sql and f'ORDER BY {q}order_id{q} DESC' in sql and sql.endswith(tail)
    assert params == [5] and ';' not in sql


def test_filters_bind_values_and_never_splice_them():
    flt = {'all': [{'column': 'region', 'op': 'in', 'value': ['EMEA', "x'; DROP TABLE t; --"]},
                   {'any': [{'column': 'amount', 'op': 'between', 'value': [1, 9]}, {'column': 'note', 'op': 'is_null'}]},
                   {'column': 'owner', 'op': 'eq', 'param': 'me'}]}
    sql, params = build_select(ds(filter=flt), 'postgresql', values={'me': 'dc'})
    assert 'DROP' not in sql and params == ['EMEA', "x'; DROP TABLE t; --", 1, 9, 'dc']
    assert 'IN (%s, %s)' in sql and 'BETWEEN %s AND %s' in sql and '"note" IS NULL' in sql
    with pytest.raises(BIJobError, match='no value'):
        build_select(ds(filter={'column': 'a', 'op': 'eq', 'param': 'missing'}), 'sqlite')
    with pytest.raises(BIJobError, match='unsupported filter'):
        build_select(ds(filter={'column': 'a', 'op': 'regex', 'value': 'x'}), 'sqlite')
    assert build_select(ds(filter={'column': 'a', 'op': 'in', 'value': []}), 'sqlite')[0].endswith('WHERE 1 = 0')


def test_incremental_since_and_procedures():
    cached = normalize_datasource({'name': 'o', 'mode': 'cached', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'orders'},
                                   'columns': [{'name': 'id'}, {'name': 'updated_at'}],
                                   'cache': {'refresh': {'method': 'keyed', 'key': ['id'], 'incremental_column': 'updated_at'}}})
    sql, params = build_select(cached, 'firebird', since=datetime.datetime(2026, 1, 1))
    assert sql.endswith('WHERE "updated_at" > ?') and params == [datetime.datetime(2026, 1, 1)]
    proc = normalize_datasource({'name': 'p', 'mode': 'live', 'connection_ref': 'c', 'object': {'kind': 'procedure', 'name': 'SALES_BY'},
                                 'columns': [{'name': 'region'}], 'parameters': [{'name': 'year', 'type': 'integer'}]})
    assert build_select(proc, 'firebird', values={'year': 2026}) == ('SELECT "region" FROM "SALES_BY"(?)', [2026])
    with pytest.raises(BIJobError, match='no value'):
        build_select(proc, 'firebird')
    with pytest.raises(BIJobError, match='no selectable procedures'):
        build_select(proc, 'mysql', values={'year': 1})


def test_only_selects_are_produced():
    for dialect in catalog.OBJECTS_SQL:
        assert catalog.objects_sql(dialect)[0].lstrip().upper().startswith('SELECT')
        assert catalog.columns_sql(dialect, 's', 't')[0].lstrip().upper().startswith('SELECT')
    with pytest.raises(BIJobError):
        catalog.objects_sql('oracle')


def test_firebird_catalog_rows_become_types():
    rows = [('ID', 8, None, 0, 0, 'NO', 1, 0), ('NAME', 37, 40, None, 0, 'YES', 0, 0), ('AMOUNT', 16, None, 12, -2, 'YES', 0, 1),
            ('NOTE', 261, None, None, 0, 'YES', 0, 1), ('WHEN_AT', 35, None, None, 0, 'YES', 0, 0)]
    got = {c['name']: c for c in catalog.normalize_columns('firebird', rows)}
    assert got['ID'] == {'name': 'ID', 'type': 'INTEGER', 'nullable': False, 'primary_key': True}
    assert got['NAME']['type'] == 'VARCHAR(40)' and got['AMOUNT']['type'] == 'NUMERIC(12,2)' and got['NOTE']['type'] == 'BLOB SUB_TYPE TEXT'
    assert got['WHEN_AT']['type'] == 'TIMESTAMP'
    pg = catalog.normalize_columns('postgresql', [('region', 'character varying', 20, None, None, 'YES', False),
                                                  ('amount', 'numeric', None, 12, 2, 'NO', False)])
    assert [c['type'] for c in pg] == ['character varying(20)', 'numeric(12,2)'] and pg[1]['nullable'] is False


# ---- sqlite as a real engine ----------------------------------------------------------------------------------------
@pytest.fixture()
def lite(tmp_path):
    conn = sqlite3.connect(tmp_path / 'demo.sqlite')
    conn.executescript("""
        CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name VARCHAR(40) NOT NULL, region VARCHAR(10));
        CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER, amount NUMERIC(12,2), updated_at TIMESTAMP);
        CREATE VIEW big_orders AS SELECT * FROM orders WHERE amount > 100;
        INSERT INTO customers VALUES (1, 'Acme', 'EMEA'), (2, 'Bolt', 'APAC');
        INSERT INTO orders VALUES (1, 1, 50, '2026-11-01'), (2, 1, 150, '2026-11-02'), (3, 2, 250, '2026-11-03');
    """)

    def run(sql, params):
        assert sql.lstrip().upper().startswith('SELECT')
        cur = conn.execute(sql, params)
        return {'columns': [d[0] for d in cur.description], 'rows': cur.fetchall()}
    yield run
    conn.close()
    import gc
    gc.collect()


def test_the_catalog_lists_objects_and_columns(lite):
    objects = {(o['name'], o['kind']) for o in list_objects(lite, 'sqlite')}
    assert objects == {('customers', 'table'), ('orders', 'table'), ('big_orders', 'view')}
    cols = {c['name']: c for c in describe_object(lite, 'sqlite', 'main', 'customers')}
    assert cols['customer_id']['primary_key'] and cols['name']['nullable'] is False and cols['region']['type'] == 'VARCHAR(10)'
    with pytest.raises(BIJobError, match='does not exist'):
        describe_object(lite, 'sqlite', 'main', 'nope')
    assert split_name('main.orders') == ('main', 'orders') and split_name('orders') == ('', 'orders')


def test_preview_reads_the_first_rows(lite):
    d = ds(object={'kind': 'table', 'name': 'orders'}, columns=[{'name': 'order_id'}, {'name': 'amount'}],
           filter={'column': 'amount', 'op': 'gte', 'value': 100}, sort=[{'column': 'order_id', 'direction': 'asc'}])
    got = preview(lite, d, 'sqlite', limit=1)
    assert got['columns'] == ['order_id', 'amount'] and got['rows'] == [[2, 150]] and got['limit'] == 1


def test_a_cached_datasource_refreshes_from_a_real_engine(lite, tmp_path):
    d = normalize_datasource({'name': 'orders', 'mode': 'cached', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'orders'},
                              'columns': [{'name': 'order_id'}, {'name': 'amount'}, {'name': 'updated_at'}],
                              'cache': {'refresh': {'method': 'keyed', 'key': ['order_id'], 'incremental_column': 'updated_at'}}})
    engine = CacheEngine(LocalBiStore(tmp_path / 'bi_local.fdb'), QueryReader(lite, 'sqlite'))
    out = engine.refresh('job1', d)
    assert out['outcome'] == 'ok' and out['rows_total'] == 3
    assert sorted(r[0] for r in engine.read('job1', d)['rows']) == [1, 2, 3]
    assert [c['type'] for c in engine.status('job1', d)['schema']][:2] == ['INTEGER', 'NUMERIC(12,2)']


def test_paging_uses_each_engines_offset_syntax_and_a_stable_order():
    d = ds(columns=[{'name': 'order_id', 'primary_key': True}, {'name': 'amount'}])
    pg, _ = build_select(d, 'postgresql', limit=100, offset=200, order_by=['order_id'])
    assert pg.endswith('ORDER BY "order_id" LIMIT 100 OFFSET 200')
    fb, _ = build_select(d, 'firebird', limit=100, offset=200, order_by=['order_id'])
    assert fb.startswith('SELECT "order_id"') and fb.endswith('ORDER BY "order_id" OFFSET 200 ROWS FETCH NEXT 100 ROWS ONLY')
    assert build_select(d, 'mysql', limit=5, offset=0)[0].endswith('ORDER BY 1 LIMIT 5 OFFSET 0')
    assert build_select(ds(sort=[{'column': 'amount', 'direction': 'desc'}]), 'sqlite', limit=5, offset=5)[0].endswith(
        'ORDER BY "amount" DESC LIMIT 5 OFFSET 5')


def test_a_large_table_is_read_in_windows(lite, tmp_path):
    seen = []

    def run(sql, params):
        seen.append(sql)
        return lite(sql, params)
    conn_rows = 23
    big = normalize_datasource({'name': 'orders', 'mode': 'live', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'orders'},
                                'columns': [{'name': 'order_id', 'primary_key': True}]})
    lite("SELECT 1", [])
    import sqlite3 as _s
    # grow the table behind the fixture connection
    fixture_conn = lite.__closure__[0].cell_contents
    fixture_conn.executemany('INSERT INTO orders (order_id, customer_id, amount) VALUES (?, 1, 1)', [(100 + i,) for i in range(conn_rows)])
    reader = QueryReader(run, 'sqlite', window=10)
    got = [r['order_id'] for r in reader.rows(big, columns=['order_id'])]
    assert got == sorted(got) and len(got) == 3 + conn_rows
    assert len(seen) == 4 and 'LIMIT 10 OFFSET 0' in seen[0] and 'LIMIT 10 OFFSET 20' in seen[2] and 'OFFSET 26' in seen[3]       # an empty window ends it
    assert len([r for r in QueryReader(run, 'sqlite', window=10).rows(big, columns=['order_id'], limit=12)]) == 12


def test_a_result_that_holds_fewer_rows_than_asked_for_does_not_end_the_table(lite):
    """The studio's result boundary may cut a window short (a 5000-row window of a 300-row table came back with 44): read on until a window is empty."""
    fixture_conn = lite.__closure__[0].cell_contents
    fixture_conn.executemany('INSERT INTO orders (order_id, customer_id, amount) VALUES (?, 1, 1)', [(100 + i,) for i in range(40)])
    big = normalize_datasource({'name': 'orders', 'mode': 'live', 'connection_ref': 'c', 'object': {'kind': 'table', 'name': 'orders'},
                                'columns': [{'name': 'order_id', 'primary_key': True}]})
    asked = []

    def capped(sql, params):
        asked.append(sql)
        result = lite(sql, params)
        return {'columns': result['columns'], 'rows': result['rows'][:7]}              # never more than 7 rows, whatever was asked
    got = [r['order_id'] for r in QueryReader(capped, 'sqlite', window=1000).rows(big, columns=['order_id'])]
    assert got == sorted(got) and len(got) == len(set(got)) == 43                        # 3 rows were there already
    assert len(asked) == 8                                                              # 6 windows of 7, one of 1 and one empty
    assert len([r for r in QueryReader(capped, 'sqlite', window=1000).rows(big, columns=['order_id'], limit=10)]) == 10


def test_flags_that_arrive_as_text_are_read_correctly():
    rows = [('a', 'integer', None, None, None, 'NO', 'true'), ('b', 'integer', None, None, None, 'YES', 'false'),
            ('c', 'integer', None, None, None, 'YES', 'f'), ('d', 'integer', None, None, None, 'YES', 1), ('e', 'integer', None, None, None, 'YES', 0)]
    assert [c['primary_key'] for c in catalog.normalize_columns('sqlite', rows)] == [True, False, False, True, False]


def test_every_catalog_column_has_a_stable_name():
    """Result records are keyed by column name; an unnamed expression would collapse into another column."""
    import re
    for dialect in catalog.OBJECTS_SQL:
        first = re.split(r'\bUNION ALL\b', catalog.objects_sql(dialect)[0])[0]
        assert len(re.findall(r'\bAS\b', first.split(' FROM ')[0], flags=re.I)) >= 3, dialect
        cols = catalog.columns_sql(dialect, 's', 't')[0]
        assert len(re.findall(r'\bAS\b', cols.split(' FROM information_schema')[0].split(' FROM RDB$RELATION_FIELDS')[0], flags=re.I)) >= 6, dialect
