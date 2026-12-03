"""The earlier BI content the conversion is measured on (docs/ANALYTICS_MODULE.md P7), shared by the equivalence tests and the conversion report.

Two bodies of content: the questions and dashboard the demonstration seeds (``tools/development/seed_bi_samples.py``), run on the demonstration SQLite database; and a corpus of the richer forms
(join, filter, window, several measures, two groupings, sorting, distinct, saved SQL with a CTE) that run on a small SQLite database built here.  Each earlier question is run with its own
compiler and, converted, as a job would run it; the rows are compared.  Nothing here reads the real application data (``~/.cdeadmin``).
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / 'web', ROOT / 'tools', ROOT / 'tools/development'):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from pgadmin.cdeadmin.bi_jobs.display import aggregate_rows  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.legacy_convert import plan_conversion  # noqa: E402
from pgadmin.cdeadmin.design_store.bi_ddn import (  # noqa: E402
    compile_bi_question_sql, ddn_to_dashboard, ddn_to_question, dashboard_to_ddn, default_dashboard_model, default_question_model, question_to_ddn)
from pgadmin.cdeadmin.sdk import sql_dialects  # noqa: E402
from pgadmin.cdeadmin.sdk.browse import SqlNames  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import OPTION_IDS, build  # noqa: E402

OPEN = {option: {'label': option, 'available': True, 'reason': ''} for option in OPTION_IDS}
DEMO = ROOT / 'tools/reference_engine_demos/data/cdeadmin_demo.sqlite'
CONNECTION = '1:main'


def as_question(name, sbsql=None, raw_sql=None, chart='table', settings=None):
    """A question as the design store gives it back: built by the earlier module's builder and read back from its DDN."""
    model = default_question_model(name, sbsql=sbsql, raw_sql=raw_sql, visualization={'type': chart, 'settings': settings or {}})
    parsed = ddn_to_question(question_to_ddn(model)[0])
    return parsed.get('question', parsed)


def legacy_rows(connection, question):
    compiled = compile_bi_question_sql(question, dialect='sqlite')
    return [list(r) for r in connection.execute(compiled['sql'], compiled['bound_params']).fetchall()]


def converted_rows(connection, plan, title):
    """The rows the converted display would draw, computed as the job does: a query datasource through the one SQL generator, a table datasource under the display's aggregation."""
    display = next(d for d in plan['displays'] if d['title'] == title)
    source = next(d for d in plan['datasources'] if d['name'] == display['datasources'][0])
    obj = source['object']
    if obj['kind'] == 'query':
        sql = build(obj['model'], SqlNames('"'), OPEN, sql_dialects.SQLITE) if 'model' in obj else obj['sql']
        cur = connection.execute(sql)
        return [d[0] for d in cur.description], [list(r) for r in cur.fetchall()]
    cols = [c['name'] for c in source['columns']]
    table = obj['name'].rpartition('.')[2]
    cur = connection.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{table}"')
    columns, rows = aggregate_rows(display.get('aggregate'), cols, [list(r) for r in cur.fetchall()])
    return columns, (rows[:display['row_limit']] if display.get('row_limit') else rows)


def normal(rows, ordered):
    """Rows comparable across two runs: floats to six places, and in any order unless the question sorts."""
    def cell(v):
        return round(float(v), 6) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    out = [[cell(v) for v in r] for r in rows]
    return out if ordered else sorted(out, key=lambda r: [str(v) for v in r])


def compare(connection, name, question, ordered=False):
    """Convert one question and compare its rows with the earlier ones: ``(plan, expected_rows, converted_columns, converted_rows, equal)``."""
    plan = plan_conversion([{'design_id': name, 'name': name, 'model': question}], [], CONNECTION)
    if not plan['displays']:
        return plan, None, None, None, False
    expected = legacy_rows(connection, question)
    columns, got = converted_rows(connection, plan, name)
    return plan, expected, columns, got, normal(got, ordered) == normal(expected, ordered)


# -- the seeded demonstration content --------------------------------------------------------------------------------------------------------------------------
def seeded_questions() -> list[dict[str, Any]]:
    import seed_bi_samples
    out = []
    for key, title, _description, chart, query in seed_bi_samples.questions(1):
        out.append({'key': key, 'title': title, 'question': as_question(title, sbsql=query.get('sbsql'), raw_sql=query.get('raw_sql'), chart=chart),
                    'ordered': bool(query.get('raw_sql'))})                    # the saved SQL sorts; the structured ones do not
    return out


def seeded_dashboard(questions: list[dict[str, Any]]) -> dict[str, Any]:
    """The seeded dashboard ('Service operations overview'), over the seeded questions, as the design store gives it back."""
    ids = {q['key']: f'design-{q["key"]}' for q in questions}

    def card(card_id, key, title, vis, x, y, w, h):
        return {'id': card_id, 'type': 'question', 'title': title, 'layout': {'x': x, 'y': y, 'w': w, 'h': h},
                'question': {'question_design_id': ids[key], 'follow_latest_accepted': False}, 'visualization': {'type': vis}}
    cards = [card('total', 'total-work-orders', 'Total work orders', 'kpi', 0, 0, 6, 6), card('status', 'work-orders-by-status', 'Work orders by status', 'bar', 6, 0, 9, 8),
             card('priority', 'work-orders-by-priority', 'Priority mix', 'pie', 15, 0, 9, 8), card('assets', 'assets-by-type', 'Assets by type', 'bar', 0, 8, 12, 8),
             card('regions', 'customers-by-region', 'Customers by region', 'table', 12, 8, 12, 8),
             {'id': 'about', 'type': 'text', 'title': 'About this dashboard', 'layout': {'x': 0, 'y': 6, 'w': 6, 'h': 2},
              'text': {'markdown': 'Sample dashboard over the demonstration SQLite database.'}}]
    model = default_dashboard_model(name='Service operations overview', cards=cards, description='Sample dashboard built from the sample questions.')
    parsed = ddn_to_dashboard(dashboard_to_ddn(model)[0])
    return {'design_id': 'design-dashboard', 'name': 'Service operations overview', 'model': parsed.get('dashboard', parsed), 'ids': ids}


def demo_connection():
    if not DEMO.exists():
        return None
    return sqlite3.connect(f'file:{DEMO}?mode=ro', uri=True)


# -- the richer forms ----------------------------------------------------------------------------------------------------------------------------------------------
def shop_database() -> sqlite3.Connection:
    connection = sqlite3.connect(':memory:')
    connection.executescript('''
        CREATE TABLE customers (id INTEGER PRIMARY KEY, region TEXT, tier TEXT);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, amount REAL, status TEXT, placed TEXT);
        INSERT INTO customers VALUES (1,'EMEA','gold'),(2,'EMEA','silver'),(3,'APAC','gold'),(4,'AMER','silver'),(5,'APAC','silver');
        INSERT INTO orders VALUES (1,1,120.5,'paid','2026-01-02'),(2,1,80,'paid','2026-01-09'),(3,2,200,'open','2026-02-01'),(4,3,55.25,'paid','2026-02-11'),
                                  (5,3,300,'paid','2026-03-03'),(6,4,10,'cancelled','2026-03-04'),(7,5,99.99,'paid','2026-03-10'),(8,2,45,'paid','2026-03-15');
    ''')
    return connection


def sbq(relation, alias, columns, measures=(), **extra):
    return {'from': {'relation': [relation], 'alias': alias}, 'columns': [{'column': [alias, c], 'alias': c} for c in columns],
            'measures': [{'function': f, 'column': [alias, c] if c else None, 'alias': a} for f, c, a in measures], **extra}


JOIN = {'type': 'left', 'relation': ['orders'], 'alias': 'o', 'on': [{'left': ['c', 'id'], 'op': '=', 'right': ['o', 'customer_id']}]}


def corpus() -> list[tuple[str, dict, bool]]:
    """``(label, question, ordered)`` for each richer form."""
    return [
        ('join, filter, group, window, order and limit', as_question('join window', {
            'from': {'relation': ['customers'], 'alias': 'c'}, 'columns': [{'column': ['c', 'region'], 'alias': 'region'}],
            'measures': [{'function': 'sum', 'column': ['o', 'amount'], 'alias': 'total'}, {'function': 'count_distinct', 'column': ['o', 'id'], 'alias': 'orders'}],
            'windows': [{'function': 'rank', 'alias': 'place', 'partition_by': [], 'order_by': [{'column': ['o', 'amount'], 'direction': 'desc'}]}],
            'joins': [JOIN], 'filters': [{'column': ['o', 'status'], 'operator': 'eq', 'value': 'paid'}, {'column': ['o', 'amount'], 'operator': 'is_not_null'}],
            'group_by': {'kind': 'columns', 'columns': [['c', 'region']]}, 'order_by': [{'expr': ['c', 'region'], 'direction': 'asc'}], 'limit': 50}), True),
        ('several measures', as_question('measures', sbq('orders', 'o', ['status'], [('count', 'id', 'n'), ('sum', 'amount', 'total'), ('avg', 'amount', 'mean'),
                                                                                     ('min', 'amount', 'low'), ('max', 'amount', 'high')])), False),
        ('two grouping columns', as_question('two groups', sbq('customers', 'c', ['region', 'tier'], [('count', 'id', 'n')])), False),
        ('filter with in and between', as_question('filters', sbq('orders', 'o', ['status'], [('count', 'id', 'n')], filters=[
            {'column': ['o', 'status'], 'operator': 'in', 'value': ['paid', 'open']}, {'column': ['o', 'amount'], 'operator': 'between', 'value': [50, 250]}])), False),
        ('sorted and limited rows', as_question('top orders', sbq('orders', 'o', ['id', 'amount'], order_by=[{'expr': ['o', 'amount'], 'direction': 'desc'}], limit=3)), True),
        ('distinct values', as_question('distinct', sbq('customers', 'c', ['region'], distinct=True)), False),
        ('saved SQL with a CTE', as_question('cte', raw_sql="WITH paid AS (SELECT customer_id, SUM(amount) AS total FROM orders WHERE status = 'paid' GROUP BY customer_id) "
                                                          "SELECT c.region, SUM(p.total) AS total FROM customers c JOIN paid p ON p.customer_id = c.id GROUP BY c.region ORDER BY c.region"), True),
    ]
