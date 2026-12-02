"""The acceptance corpus of docs/ANALYTICS_MODULE.md SQ-23: 36 queries over the
lab fixture (``tools/sql_engine_lab.py``), each a `sqlmodel@2` model with

* ``reference``: hand-written SQL run on DuckDB, independent of the generator,
  whose rows every engine must return;
* ``needs``: the generator options it uses; an engine that lacks one must
  refuse the model (it is not skipped);
* ``params`` (optional): bound values.

Rows are compared after ``normal``: numbers to four decimals, dates as ISO
text. Every query orders totally, so the order is part of the answer, except
set operations (``unordered``).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from sql_probes import agg, col, eq, out, q, sel, stmt, val, win  # noqa: E402

S = 'sbc_sales'
ID = {'expr': col('id')}


def order(*items):
    return [{'expr': i[0] if isinstance(i, tuple) else i,
             **({'direction': i[1]} if isinstance(i, tuple) else {})}
            for i in items]


def cmp(left, op, right):
    return {'compare': {'left': left, 'op': op, 'right': right}}


def binary(op, left, right):
    return {'binary': {'op': op, 'left': left, 'right': right}}


def func(name, *args):
    return {'func': {'name': name, 'args': list(args)}}


def cast(expr, kind):
    return {'cast': {'expr': expr, 'type': kind}}


def frame(unit, start, end=None):
    return {'unit': unit, 'start': start, **({'end': end} if end else {})}


UNB_PRE = {'unbounded_preceding': True}
UNB_FOL = {'unbounded_following': True}
CUR = {'current_row': True}


def one_row(*columns):
    return sel('sbc_staff', columns=list(columns), where=eq(col('id'),
                                                           val(1)))


def cte_ref(name, **rest):
    return {'from': {'source': {'cte': name}}, **rest}


CORPUS = [
    {'name': 'running_total',
     'needs': ['window', 'window.partition_by', 'window.order_by',
               'window.frame'],
     'model': stmt(sel(S, columns=[
         out(col('region')), out(col('mon')), out(col('amount')),
         out(win('sum', argument=col('amount'),
                 partition_by=[col('region')],
                 order_by=order(col('mon'), col('id')),
                 frame=frame('rows', UNB_PRE, CUR)), 'running')],
         ), order_by=order(col('region'), col('mon'), col('id'))),
     'reference': '''SELECT region, mon, amount, SUM(amount) OVER (PARTITION BY
         region ORDER BY mon, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT
         ROW) AS running FROM sbc_sales ORDER BY region, mon, id'''},
    {'name': 'moving_average_rows_frame',
     'needs': ['window', 'window.order_by', 'window.frame', 'cast'],
     'model': stmt(sel(S, where=eq(col('region'), val('north')), columns=[
         out(col('mon')),
         out(win('avg', argument=cast(col('amount'), 'double'),
                 order_by=order(col('mon')),
                 frame=frame('rows', {'preceding': 1}, CUR)), 'ma')]),
         order_by=order(col('mon'))),
     'reference': '''SELECT mon, AVG(CAST(amount AS DOUBLE)) OVER (ORDER BY mon
         ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS ma FROM sbc_sales WHERE
         region = 'north' ORDER BY mon'''},
    {'name': 'top_n_per_group_qualify',
     'needs': ['window', 'window.partition_by', 'window.order_by', 'qualify'],
     'model': stmt(sel(S, columns=[
         out(col('region'), 'region'), out(col('id'), 'id'),
         out(col('amount'), 'amount')],
         qualify=cmp(win('row_number', partition_by=[col('region')],
                         order_by=order((col('amount'), 'desc'), col('id'))),
                     '<=', val(2))),
         order_by=order(col('region'), (col('amount'), 'desc'), col('id'))),
     'reference': '''SELECT region, id, amount FROM sbc_sales QUALIFY
         ROW_NUMBER() OVER (PARTITION BY region ORDER BY amount DESC, id) <= 2
         ORDER BY region, amount DESC, id'''},
    {'name': 'period_over_period_lag',
     'needs': ['window', 'window.partition_by', 'window.order_by',
               'window.value'],
     'model': stmt(sel(S, columns=[
         out(col('region')), out(col('mon')), out(col('amount')),
         out(win('lag', argument=col('amount'), partition_by=[col('region')],
                 order_by=order(col('mon'))), 'previous')]),
         order_by=order(col('region'), col('mon'))),
     'reference': '''SELECT region, mon, amount, LAG(amount) OVER (PARTITION BY
         region ORDER BY mon) AS previous FROM sbc_sales ORDER BY region, mon'''},
    {'name': 'ntile_buckets',
     'needs': ['window', 'window.order_by', 'window.rank_extra'],
     'model': stmt(sel(S, columns=[
         out(col('id')), out(col('amount')),
         out(win('ntile', n=3, order_by=order((col('amount'), 'desc'),
                                              col('id'))), 'bucket')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, amount, NTILE(3) OVER (ORDER BY amount DESC, id)
         AS bucket FROM sbc_sales ORDER BY id'''},
    {'name': 'percent_of_total',
     'needs': ['window', 'aggregate', 'function', 'cast'],
     'model': stmt(sel(S, columns=[
         out(col('id')),
         out(func('round', binary('*', binary('/', cast(col('amount'),
                                                        'double'),
                                              win('sum', argument=col(
                                                  'amount'))), val(100)),
                  val(2)), 'pct')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, ROUND(CAST(amount AS DOUBLE) / SUM(amount)
         OVER () * 100, 2) AS pct FROM sbc_sales ORDER BY id'''},
    {'name': 'recursive_org_tree',
     'needs': ['cte', 'cte.recursive'],
     'model': {'recursive': True, 'with': [{
         'name': 'tree', 'columns': ['id', 'depth'],
         'query': q(
             sel('sbc_staff', columns=[out(col('id')), out(val(0))],
                 where={'is_null': col('manager_id')}),
             sel('sbc_staff', 's', columns=[
                 out(col('s', 'id')),
                 out(binary('+', col('tree', 'depth'), val(1)))],
                 joins=[{'type': 'inner', 'source': {'cte': 'tree'},
                         'on': eq(col('s', 'manager_id'), col('tree', 'id'))}]),
             operators=['union_all'])}],
         'query': q(cte_ref('tree', columns=[out(col('id')), out(col('depth'))]),
                    order_by=order(col('id')))},
     'reference': '''WITH RECURSIVE tree(id, depth) AS (SELECT id, 0 FROM
         sbc_staff WHERE manager_id IS NULL UNION ALL SELECT s.id, tree.depth + 1
         FROM sbc_staff s JOIN tree ON s.manager_id = tree.id) SELECT id, depth
         FROM tree ORDER BY id'''},
    {'name': 'recursive_date_series',
     'needs': ['cte', 'cte.recursive', 'function', 'cast'],
     'model': {'recursive': True, 'with': [{
         'name': 'days', 'columns': ['d'],
         'query': q(
             one_row(out(cast(val('2026-01-01'), 'date'))),
             {'from': {'source': {'cte': 'days'}}, 'columns': [
                 out(func('date_add_days', col('d'), val(1)))],
              'where': cmp(col('d'), '<', cast(val('2026-01-05'), 'date'))},
             operators=['union_all'])}],
         'query': q(cte_ref('days', columns=[out(col('d'))]),
                    order_by=order(col('d')))},
     'reference': '''WITH RECURSIVE days(d) AS (SELECT DATE '2026-01-01' UNION
         ALL SELECT CAST(d + INTERVAL 1 DAY AS DATE) FROM days WHERE d <
         DATE '2026-01-05') SELECT d FROM days ORDER BY d'''},
    {'name': 'rank_and_dense_rank_ties',
     'needs': ['window', 'window.order_by'],
     'model': stmt(sel(S, columns=[
         out(col('id')), out(col('amount')),
         out(win('rank', order_by=order((col('amount'), 'desc'))), 'r'),
         out(win('dense_rank', order_by=order((col('amount'), 'desc'))),
             'dr')]), order_by=order(col('id'))),
     'reference': '''SELECT id, amount, RANK() OVER (ORDER BY amount DESC) AS r,
         DENSE_RANK() OVER (ORDER BY amount DESC) AS dr FROM sbc_sales
         ORDER BY id'''},
    {'name': 'cumulative_distribution',
     'needs': ['window', 'window.order_by', 'window.rank_extra', 'function'],
     'model': stmt(sel(S, columns=[
         out(col('id')),
         out(func('round', win('percent_rank', order_by=order(
             col('amount'))), val(4)), 'pr'),
         out(func('round', win('cume_dist', order_by=order(
             col('amount'))), val(4)), 'cd')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, ROUND(PERCENT_RANK() OVER (ORDER BY amount), 4)
         AS pr, ROUND(CUME_DIST() OVER (ORDER BY amount), 4) AS cd FROM
         sbc_sales ORDER BY id'''},
    {'name': 'first_and_last_value_whole_partition',
     'needs': ['window', 'window.partition_by', 'window.order_by',
               'window.value', 'window.frame'],
     'model': stmt(sel(S, columns=[
         out(col('id')), out(col('region')),
         out(win('first_value', argument=col('amount'),
                 partition_by=[col('region')], order_by=order(col('mon'))),
             'first'),
         out(win('last_value', argument=col('amount'),
                 partition_by=[col('region')], order_by=order(col('mon')),
                 frame=frame('rows', UNB_PRE, UNB_FOL)), 'last')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, region, FIRST_VALUE(amount) OVER (PARTITION BY
         region ORDER BY mon) AS first, LAST_VALUE(amount) OVER (PARTITION BY
         region ORDER BY mon ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED
         FOLLOWING) AS last FROM sbc_sales ORDER BY id'''},
    {'name': 'lead_next_period',
     'needs': ['window', 'window.partition_by', 'window.order_by',
               'window.value'],
     'model': stmt(sel(S, columns=[
         out(col('id')),
         out(win('lead', argument=col('amount'), offset=1,
                 partition_by=[col('region')], order_by=order(col('mon'))),
             'next')]), order_by=order(col('id'))),
     'reference': '''SELECT id, LEAD(amount, 1) OVER (PARTITION BY region ORDER
         BY mon) AS next FROM sbc_sales ORDER BY id'''},
    {'name': 'named_window_shared',
     'needs': ['window', 'window.named', 'window.partition_by',
               'window.order_by'],
     'model': stmt(sel(S, windows=[{
         'name': 'w', 'partition_by': [col('region')],
         'order_by': order(col('mon'))}], columns=[
         out(col('id')),
         out(win('row_number', window='w'), 'n'),
         out(win('sum', argument=col('amount'), window='w'), 'running')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, ROW_NUMBER() OVER w AS n, SUM(amount) OVER w AS
         running FROM sbc_sales WINDOW w AS (PARTITION BY region ORDER BY mon)
         ORDER BY id'''},
    {'name': 'window_over_aggregate',
     'needs': ['window', 'window.order_by', 'aggregate', 'group_by'],
     'model': stmt(sel(S, columns=[
         out(col('region')),
         out(agg('sum', col('amount')), 'total'),
         out(win('rank', order_by=order((agg('sum', col('amount')), 'desc'))),
             'place')],
         group_by={'kind': 'columns', 'items': [col('region')]}),
         order_by=order(col('region'))),
     'reference': '''SELECT region, SUM(amount) AS total, RANK() OVER (ORDER BY
         SUM(amount) DESC) AS place FROM sbc_sales GROUP BY region ORDER BY
         region'''},
    {'name': 'cte_chain',
     'needs': ['cte', 'aggregate', 'group_by', 'where'],
     'model': {'with': [
         {'name': 'per_region', 'query': q(sel(S, columns=[
             out(col('region')), out(agg('sum', col('amount')), 'total')],
             group_by={'kind': 'columns', 'items': [col('region')]}))},
         {'name': 'big', 'query': q(cte_ref('per_region', columns=[
             out(col('region')), out(col('total'))],
             where=cmp(col('total'), '>', val(300))))}],
         'query': q(cte_ref('big', columns=[out(col('region')),
                                             out(col('total'))]),
                    order_by=order(col('region')))},
     'reference': '''WITH per_region AS (SELECT region, SUM(amount) AS total FROM
         sbc_sales GROUP BY region), big AS (SELECT region, total FROM
         per_region WHERE total > 300) SELECT region, total FROM big ORDER BY
         region'''},
    {'name': 'cte_joined_to_table',
     'needs': ['cte', 'join.left', 'aggregate', 'group_by'],
     'model': {'with': [{'name': 'totals', 'query': q(sel(
         'sbc_orders', columns=[out(col('customer_id')),
                                out(agg('sum', col('amount')), 'total')],
         group_by={'kind': 'columns', 'items': [col('customer_id')]}))}],
         'query': q(sel('sbc_customers', 'c', columns=[
             out(col('c', 'name')), out(col('t', 'total'))],
             joins=[{'type': 'left', 'source': {'cte': 'totals'},
                     'alias': 't', 'on': eq(col('t', 'customer_id'),
                                            col('c', 'id'))}]),
                    order_by=order(col('c', 'id')))},
     'reference': '''WITH totals AS (SELECT customer_id, SUM(amount) AS total FROM
         sbc_orders GROUP BY customer_id) SELECT c.name, t.total FROM
         sbc_customers c LEFT JOIN totals t ON t.customer_id = c.id ORDER BY
         c.id'''},
    {'name': 'derived_table',
     'needs': ['source.derived', 'aggregate', 'group_by'],
     'model': stmt({'from': {'source': {'derived': {'query': stmt(sel(
         S, columns=[out(col('region'), 'region'),
                     out(agg('sum', col('amount')), 'total')],
         group_by={'kind': 'columns', 'items': [col('region')]}))}},
         'alias': 'd'},
         'columns': [out(col('d', 'region')), out(col('d', 'total'))],
         'where': cmp(col('d', 'total'), '>=', val(300))},
         order_by=order(col('d', 'region'))),
     'reference': '''SELECT d.region, d.total FROM (SELECT region, SUM(amount) AS
         total FROM sbc_sales GROUP BY region) d WHERE d.total >= 300 ORDER BY
         d.region'''},
    {'name': 'scalar_subquery',
     'needs': ['subquery', 'aggregate'],
     'model': stmt(one_row(out(col('id')),
                           out({'subquery': stmt(sel(S, columns=[out(agg(
                               'max', col('amount')))]))}, 'top'))),
     'reference': '''SELECT id, (SELECT MAX(amount) FROM sbc_sales) AS top FROM
         sbc_staff WHERE id = 1'''},
    {'name': 'exists_filter',
     'needs': ['subquery', 'where'],
     'model': stmt(sel('sbc_customers', 'c', columns=[out(col('c', 'id'))],
                       where={'exists': stmt(sel(
                           'sbc_orders', 'o', columns=[out(val(1))],
                           where=eq(col('o', 'customer_id'),
                                    col('c', 'id'))))}),
                   order_by=order(col('id'))),
     'reference': '''SELECT c.id FROM sbc_customers c WHERE EXISTS (SELECT 1 FROM
         sbc_orders o WHERE o.customer_id = c.id) ORDER BY id'''},
    {'name': 'in_subquery',
     'needs': ['subquery', 'where'],
     'model': stmt(sel('sbc_customers', columns=[out(col('id'))],
                       where={'in_subquery': {
                           'expr': col('id'), 'query': stmt(sel(
                               'sbc_orders',
                               columns=[out(col('customer_id'))]))}}),
                   order_by=order(col('id'))),
     'reference': '''SELECT id FROM sbc_customers WHERE id IN (SELECT customer_id
         FROM sbc_orders) ORDER BY id'''},
    {'name': 'case_when_buckets',
     'needs': ['where'],
     'model': stmt(sel(S, columns=[
         out(col('id')),
         out({'case': {'whens': [
             {'when': cmp(col('amount'), '>=', val(150)),
              'then': val('high')},
             {'when': cmp(col('amount'), '>=', val(80)),
              'then': val('mid')}], 'else': val('low')}}, 'band')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, CASE WHEN amount >= 150 THEN 'high' WHEN amount
         >= 80 THEN 'mid' ELSE 'low' END AS band FROM sbc_sales ORDER BY id'''},
    {'name': 'coalesce_and_nullif',
     'needs': ['function'],
     'model': stmt(sel('sbc_customers', columns=[
         out(col('id')),
         out({'coalesce': [col('region'), val('none')]}, 'region'),
         out({'nullif': [col('region'), val('north')]}, 'not_north')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, COALESCE(region, 'none') AS region,
         NULLIF(region, 'north') AS not_north FROM sbc_customers ORDER BY id'''},
    {'name': 'concatenation',
     'needs': [],
     'model': stmt(sel(S, where=cmp(col('id'), '<=', val(3)), columns=[
         out(col('id')),
         out({'concat': [col('product'), val('-'), col('region')]}, 'tag')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, product || '-' || region AS tag FROM sbc_sales
         WHERE id <= 3 ORDER BY id'''},
    {'name': 'cast_and_arithmetic_division',
     'needs': ['cast', 'function'],
     'model': stmt(sel(S, where=cmp(col('id'), '<=', val(3)), columns=[
         out(col('id')),
         out(func('round', binary('/', col('amount'), val(7)), val(3)), 'q'),
         out(cast(col('amount'), 'text'), 'as_text')]),
         order_by=order(col('id'))),
     'reference': '''SELECT id, ROUND(CAST(amount AS DOUBLE) / 7, 3) AS q,
         CAST(amount AS VARCHAR) AS as_text FROM sbc_sales WHERE id <= 3
         ORDER BY id'''},
    {'name': 'union_and_except_sets', 'unordered': True,
     'needs': ['set.union', 'set.except'],
     'model': stmt(sel('sbc_customers', columns=[out(col('id'), 'x')]),
                   sel('sbc_orders', columns=[out(col('customer_id'), 'x')]),
                   sel('sbc_orders', columns=[out(col('customer_id'), 'x')],
                       where=cmp(col('amount'), '>', val(4))),
                   operators=['union', 'except']),
     'reference': '''SELECT id AS x FROM sbc_customers UNION SELECT customer_id
         FROM sbc_orders EXCEPT SELECT customer_id FROM sbc_orders WHERE amount
         > 4'''},
    {'name': 'intersect_sets', 'unordered': True,
     'needs': ['set.intersect'],
     'model': stmt(sel('sbc_customers', columns=[out(col('id'), 'x')]),
                   sel('sbc_orders', columns=[out(col('customer_id'), 'x')]),
                   operators=['intersect']),
     'reference': '''SELECT id AS x FROM sbc_customers INTERSECT SELECT
         customer_id FROM sbc_orders'''},
    {'name': 'having_filter',
     'needs': ['aggregate', 'group_by', 'having'],
     'model': stmt(sel(S, columns=[out(col('region')),
                                   out(agg('sum', col('amount')), 'total')],
                       group_by={'kind': 'columns', 'items': [col('region')]},
                       having=cmp(agg('sum', col('amount')), '>', val(350))),
                   order_by=order(col('region'))),
     'reference': '''SELECT region, SUM(amount) AS total FROM sbc_sales GROUP BY
         region HAVING SUM(amount) > 350 ORDER BY region'''},
    {'name': 'rollup_subtotals', 'unordered': True,
     'needs': ['aggregate', 'group_by', 'group_by.rollup'],
     'model': stmt(sel(S, columns=[out(col('region')),
                                   out(agg('sum', col('amount')), 'total')],
                       group_by={'kind': 'rollup',
                                 'items': [col('region')]})),
     'reference': '''SELECT region, SUM(amount) AS total FROM sbc_sales GROUP BY
         ROLLUP (region)'''},
    {'name': 'count_distinct',
     'needs': ['aggregate', 'aggregate.distinct', 'group_by'],
     'model': stmt(sel(S, columns=[
         out(col('region')),
         out(agg('count', col('product'), distinct=True), 'products')],
         group_by={'kind': 'columns', 'items': [col('region')]}),
         order_by=order(col('region'))),
     'reference': '''SELECT region, COUNT(DISTINCT product) AS products FROM
         sbc_sales GROUP BY region ORDER BY region'''},
    {'name': 'filtered_aggregate',
     'needs': ['aggregate', 'aggregate.filter', 'group_by'],
     'model': stmt(sel(S, columns=[
         out(col('region')),
         out(agg('sum', col('amount'), filter=cmp(col('mon'), '>', val(2))),
             'late')],
         group_by={'kind': 'columns', 'items': [col('region')]}),
         order_by=order(col('region'))),
     'reference': '''SELECT region, SUM(amount) FILTER (WHERE mon > 2) AS late
         FROM sbc_sales GROUP BY region ORDER BY region'''},
    {'name': 'between_and_like',
     'needs': ['where'],
     'model': stmt(sel(S, columns=[out(col('id'))], where={'all': [
         {'between': {'expr': col('mon'), 'low': val(2), 'high': val(3)}},
         {'like': {'expr': col('product'), 'pattern': val('p%')}}]}),
         order_by=order(col('id'))),
     'reference': '''SELECT id FROM sbc_sales WHERE mon BETWEEN 2 AND 3 AND
         product LIKE 'p%' ORDER BY id'''},
    {'name': 'bound_parameters',
     'needs': ['where'],
     'params': {'region': 'south', 'floor': 70},
     'model': stmt(sel(S, columns=[out(col('id'))], where={'all': [
         eq(col('region'), {'param': {'name': 'region'}}),
         cmp(col('amount'), '>', {'param': {'name': 'floor',
                                           'type': 'integer'}})]}),
         order_by=order(col('id'))),
     'reference': '''SELECT id FROM sbc_sales WHERE region = 'south' AND amount
         > 70 ORDER BY id'''},
    {'name': 'percent_in_text_with_parameter',
     'needs': ['where'],
     'params': {'pattern': 'p%'},
     'model': stmt(sel(S, columns=[out(col('id'))], where={'like': {
         'expr': col('product'), 'pattern': {'param': {'name': 'pattern'}}}}),
         order_by=order(col('id'))),
     'reference': '''SELECT id FROM sbc_sales WHERE product LIKE 'p%' ORDER BY
         id'''},
    {'name': 'nulls_last_ordering',
     'needs': ['order_by', 'order_by.nulls'],
     'model': stmt(sel('sbc_customers', columns=[out(col('id')),
                                                 out(col('region'))]),
                   order_by=[{'expr': col('region'), 'nulls': 'last'},
                             {'expr': col('id')}]),
     'reference': '''SELECT id, region FROM sbc_customers ORDER BY region ASC
         NULLS LAST, id'''},
    {'name': 'limit_offset_paging',
     'needs': ['order_by', 'limit', 'offset'],
     'model': stmt(sel(S, columns=[out(col('id'))]),
                   order_by=order(col('id')), limit=3, offset=4),
     'reference': 'SELECT id FROM sbc_sales ORDER BY id LIMIT 3 OFFSET 4'},
    {'name': 'group_by_expression',
     'needs': ['aggregate', 'group_by'],
     'model': stmt(sel(S, columns=[
         out({'case': {'whens': [{'when': cmp(col('mon'), '<=', val(2)),
                                  'then': val('H1')}],
                       'else': val('H2')}}, 'half'),
         out(agg('sum', col('amount')), 'total')],
         group_by={'kind': 'columns', 'items': [{'case': {'whens': [{
             'when': cmp(col('mon'), '<=', val(2)), 'then': val('H1')}],
             'else': val('H2')}}]}), order_by=order(col('half'))),
     'reference': '''SELECT CASE WHEN mon <= 2 THEN 'H1' ELSE 'H2' END AS half,
         SUM(amount) AS total FROM sbc_sales GROUP BY CASE WHEN mon <= 2 THEN
         'H1' ELSE 'H2' END ORDER BY half'''},
    {'name': 'cte_inside_derived_table',
     'needs': ['source.derived', 'cte.derived', 'cte'],
     'model': stmt({'from': {'source': {'derived': {'query': {
         'with': [{'name': 'c', 'query': q(sel(S, columns=[
             out(col('region'), 'region'), out(col('amount'), 'amount')]))}],
         'query': q(cte_ref('c', columns=[out(col('region')),
                                          out(col('amount'))],
                            where=cmp(col('amount'), '>', val(150))))}}},
         'alias': 'd'}, 'columns': [out(col('d', 'region')),
                                    out(col('d', 'amount'))]},
         order_by=order(col('d', 'region'))),
     'reference': '''SELECT d.region, d.amount FROM (WITH c AS (SELECT region,
         amount FROM sbc_sales) SELECT region, amount FROM c WHERE amount >
         150) d ORDER BY d.region'''},
]
assert len(CORPUS) >= 30 and len({c['name'] for c in CORPUS}) == len(CORPUS)
