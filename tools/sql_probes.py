##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""One minimal `sqlmodel@2` query per generator option, over the lab's
fixture (``sql_engine_lab``). An engine that runs the written statement has
the option; one that refuses it gives the reason the descriptor records.
docs/ANALYTICS_MODULE.md SQ-11: capabilities are settled by running them.

    python tools/sql_probes.py ENGINE      print every option's result
    python tools/sql_probes.py ENGINE --write
        rewrite the engine's ui_descriptors capabilities.json ``sql_builder``
        options and ``verified`` text from the run (an unreachable engine
        writes nothing)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'web'))

from sql_engine_lab import ENGINES, Lab, NotReachable  # noqa: E402


def col(*parts):
    return {'column': list(parts)}


def val(value):
    return {'value': value}


def agg(function, argument, **rest):
    return {'aggregate': {'function': function, 'argument': argument, **rest}}


def sel(table, alias=None, **rest):
    return {'from': {'source': {'relation': [table]},
                     **({'alias': alias} if alias else {})}, **rest}


def q(*selects, operators=(), **rest):
    return {'selects': list(selects), 'operators': list(operators), **rest}


def stmt(*selects, operators=(), **rest):
    return {'query': q(*selects, operators=operators, **rest)}


def out(expr, alias=None):
    return {'expr': expr, **({'alias': alias} if alias else {})}


def eq(left, right):
    return {'compare': {'left': left, 'op': '=', 'right': right}}


def win(function, **rest):
    return {'window': {'function': function, **rest}}


ONE_ROW = sel('sbc_staff', columns=[out(val(1), 'n')],
              where=eq(col('id'), val(1)))
SALES = 'sbc_sales'

PROBES = {
    'cte': {'with': [{'name': 'c', 'query': q(sel('sbc_orders'))}],
            'query': q({'from': {'source': {'cte': 'c'}}})},
    'cte.recursive': {'recursive': True, 'with': [{'name': 'r', 'columns': [
        'n'], 'query': q(ONE_ROW, {'from': {'source': {'cte': 'r'}},
                                   'columns': [out({'binary': {
                                       'op': '+', 'left': col('n'),
                                       'right': val(1)}})],
                                   'where': {'compare': {
                                       'left': col('n'), 'op': '<',
                                       'right': val(5)}}},
                           operators=['union_all'])}],
        'query': q({'from': {'source': {'cte': 'r'}}})},
    'cte.materialized': {'with': [{'name': 'c', 'materialized': True,
                                   'query': q(sel('sbc_orders'))}],
                         'query': q({'from': {'source': {'cte': 'c'}}})},
    'cte.cycle': {'recursive': True, 'with': [{
        'name': 'r', 'columns': ['n'],
        'cycle': {'columns': ['n'], 'set_column': 'is_cycle',
                  'using_column': 'path'},
        'query': q(ONE_ROW, {'from': {'source': {'cte': 'r'}},
                             'columns': [out(col('n'))],
                             'where': {'compare': {
                                 'left': col('n'), 'op': '<',
                                 'right': val(1)}}}, operators=['union_all'])}],
        'query': q({'from': {'source': {'cte': 'r'}}})},
    'cte.search': {'recursive': True, 'with': [{
        'name': 'r', 'columns': ['n'],
        'search': {'order': 'breadth', 'columns': ['n'],
                   'set_column': 'ord'},
        'query': q(ONE_ROW, {'from': {'source': {'cte': 'r'}},
                             'columns': [out(col('n'))],
                             'where': {'compare': {
                                 'left': col('n'), 'op': '<',
                                 'right': val(1)}}}, operators=['union_all'])}],
        'query': q({'from': {'source': {'cte': 'r'}}})},
    'cte.derived': {'query': q({'from': {'source': {'derived': {
        'query': {'with': [{'name': 'c', 'query': q(sel('sbc_orders'))}],
                  'query': q({'from': {'source': {'cte': 'c'}}})}}},
        'alias': 'd'}})},
    'distinct': stmt(sel('sbc_orders', distinct=True,
                         columns=[out(col('customer_id'))])),
    'distinct_on': stmt(sel('sbc_orders', distinct_on=[col('customer_id')],
                            columns=[out(col('customer_id')),
                                     out(col('amount'))]),
                        order_by=[{'expr': col('customer_id')},
                                  {'expr': col('amount')}]),
    'where': stmt(sel('sbc_orders', where=eq(col('id'), val(10)))),
    'where.or': stmt(sel('sbc_orders', where={'any': [
        eq(col('id'), val(10)), eq(col('id'), val(11))]})),
    'aggregate': stmt(sel('sbc_orders',
                          columns=[out(agg('sum', col('amount')))])),
    'aggregate.distinct': stmt(sel('sbc_orders', columns=[
        out(agg('count', col('customer_id'), distinct=True))])),
    'aggregate.filter': stmt(sel('sbc_orders', columns=[out(agg(
        'sum', col('amount'), filter={'compare': {
            'left': col('amount'), 'op': '>', 'right': val(3)}}))])),
    'window': stmt(sel('sbc_orders', columns=[out(win('row_number', order_by=[
        {'expr': col('id')}]))])),
    'window.partition_by': stmt(sel('sbc_orders', columns=[out(win(
        'sum', argument=col('amount'), partition_by=[col('customer_id')]))])),
    'window.order_by': stmt(sel('sbc_orders', columns=[out(win(
        'rank', order_by=[{'expr': col('amount')}]))])),
    'window.value': stmt(sel('sbc_orders', columns=[
        out(win('lag', argument=col('amount'), order_by=[{'expr': col('id')}])),
        out(win('lead', argument=col('amount'), offset=1,
                order_by=[{'expr': col('id')}])),
        out(win('first_value', argument=col('amount'),
                order_by=[{'expr': col('id')}])),
        out(win('last_value', argument=col('amount'),
                order_by=[{'expr': col('id')}])),
        out(win('nth_value', argument=col('amount'), n=2,
                order_by=[{'expr': col('id')}]))])),
    'window.lag_default': stmt(sel('sbc_orders', columns=[out(win(
        'lag', argument=col('amount'), offset=1, default=val(0),
        order_by=[{'expr': col('id')}]))])),
    'window.rank_extra': stmt(sel('sbc_orders', columns=[
        out(win('percent_rank', order_by=[{'expr': col('id')}])),
        out(win('cume_dist', order_by=[{'expr': col('id')}])),
        out(win('ntile', n=2, order_by=[{'expr': col('id')}]))])),
    'window.frame': stmt(sel('sbc_orders', columns=[out(win(
        'sum', argument=col('amount'), order_by=[{'expr': col('id')}],
        frame={'unit': 'rows', 'start': {'preceding': 1},
               'end': {'current_row': True}}))])),
    'window.frame.range': stmt(sel('sbc_orders', columns=[out(win(
        'sum', argument=col('amount'), order_by=[{'expr': col('id')}],
        frame={'unit': 'range', 'start': {'unbounded_preceding': True},
               'end': {'current_row': True}}))])),
    'window.frame.groups': stmt(sel('sbc_orders', columns=[out(win(
        'sum', argument=col('amount'), order_by=[{'expr': col('id')}],
        frame={'unit': 'groups', 'start': {'preceding': 1},
               'end': {'current_row': True}}))])),
    'window.frame.exclude': stmt(sel('sbc_orders', columns=[out(win(
        'sum', argument=col('amount'), order_by=[{'expr': col('id')}],
        frame={'unit': 'rows', 'start': {'unbounded_preceding': True},
               'end': {'unbounded_following': True},
               'exclude': 'current_row'}))])),
    'window.ignore_nulls': stmt(sel('sbc_customers', columns=[out(win(
        'first_value', argument=col('region'), ignore_nulls=True,
        order_by=[{'expr': col('id')}]))])),
    'window.named': stmt(sel(
        'sbc_orders', windows=[{'name': 'w', 'order_by': [
            {'expr': col('id')}]}],
        columns=[out(win('row_number', window='w'))])),
    'qualify': stmt(sel('sbc_orders', columns=[
        out(col('id'), 'id'),
        out(win('row_number', order_by=[{'expr': col('id')}]), 'rn')],
        qualify={'compare': {'left': win('row_number', order_by=[
            {'expr': col('id')}]), 'op': '<=', 'right': val(2)}})),
    'group_by': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('count', '*'))],
        group_by={'kind': 'columns', 'items': [col('customer_id')]})),
    'group_by.rollup': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('sum', col('amount')))],
        group_by={'kind': 'rollup', 'items': [col('customer_id')]})),
    'group_by.cube': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('sum', col('amount')))],
        group_by={'kind': 'cube', 'items': [col('customer_id')]})),
    'group_by.grouping_sets': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('sum', col('amount')))],
        group_by={'kind': 'grouping_sets', 'sets': [
            [col('customer_id')], []]})),
    'group_by.all': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('sum', col('amount')))],
        group_by={'kind': 'all'})),
    'having': stmt(sel('sbc_orders', columns=[
        out(col('customer_id')), out(agg('sum', col('amount')))],
        group_by={'kind': 'columns', 'items': [col('customer_id')]},
        having={'compare': {'left': agg('sum', col('amount')), 'op': '>',
                            'right': val(3)}})),
    'order_by': stmt(sel('sbc_orders'), order_by=[{'expr': col('id')}]),
    'order_by.nulls': stmt(sel('sbc_customers'), order_by=[
        {'expr': col('region'), 'nulls': 'last'}, {'expr': col('id')}]),
    'limit': stmt(sel('sbc_orders'), order_by=[{'expr': col('id')}],
                  limit=2),
    'offset': stmt(sel('sbc_orders'), order_by=[{'expr': col('id')}],
                   limit=2, offset=1),
    'function': stmt(sel('sbc_customers', columns=[out({'func': {
        'name': 'upper', 'args': [col('name')]}})])),
    'cast': stmt(sel('sbc_orders', columns=[out({'cast': {
        'expr': col('amount'), 'type': 'text'}})])),
    'subquery': stmt(sel('sbc_orders', columns=[out({'subquery': stmt(
        sel('sbc_customers', columns=[out(agg('count', '*'))]))})])),
    'predicate.ilike': stmt(sel('sbc_customers', where={'like': {
        'expr': col('name'), 'pattern': val('a%'),
        'case_insensitive': True}})),
    'predicate.distinct_from': stmt(sel('sbc_customers', where={
        'distinct_from': {'left': col('region'), 'right': val('north')}})),
    'source.derived': stmt({'from': {'source': {'derived': {
        'query': stmt(sel('sbc_orders'))}}, 'alias': 'd'}}),
    'source.values': stmt({'from': {'source': {'values': {
        'columns': ['a', 'b'], 'rows': [[1, 2], [3, 4]]}}, 'alias': 'v'}}),
    'source.lateral': stmt(sel('sbc_customers', 'c', columns=[
        out(col('c', 'id')), out(col('l', 'n'))], joins=[{
            'type': 'left', 'alias': 'l', 'source': {'derived': {
                'lateral': True, 'query': stmt(sel(
                    'sbc_orders', 'o', columns=[out(agg(
                        'count', '*'), 'n')], where=eq(
                            col('o', 'customer_id'), col('c', 'id'))))}}}])),
    'set.union': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                      sel('sbc_orders', columns=[out(col('id'))]),
                      operators=['union']),
    'set.union_all': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                          sel('sbc_orders', columns=[out(col('id'))]),
                          operators=['union_all']),
    'set.intersect': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                          sel('sbc_orders', columns=[out(col('id'))]),
                          operators=['intersect']),
    'set.except': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                       sel('sbc_orders', columns=[out(col('id'))]),
                       operators=['except']),
    'set.intersect_all': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                              sel('sbc_orders', columns=[out(col('id'))]),
                              operators=['intersect_all']),
    'set.except_all': stmt(sel('sbc_orders', columns=[out(col('id'))]),
                           sel('sbc_orders', columns=[out(col('id'))]),
                           operators=['except_all']),
    'set.parenthesised': stmt({'query': q(sel('sbc_orders', columns=[
        out(col('id'))]))}, sel('sbc_orders', columns=[out(col('id'))]),
        operators=['union_all']),
}
for _kind, _label in (('inner', 'inner'), ('left', 'left'), ('right', 'right'),
                      ('full', 'full'), ('cross', 'cross'),
                      ('natural', 'natural')):
    _join = {'type': _kind, 'alias': 'o', 'source': {'relation': [
        'sbc_orders']}}
    if _kind in ('inner', 'left', 'right', 'full'):
        _join['on'] = eq(col('o', 'customer_id'), col('c', 'id'))
    PROBES[f'join.{_kind}'] = stmt(sel('sbc_customers', 'c', joins=[_join],
                                       columns=[out(col('c', 'id'))]))
PROBES['join.using'] = stmt(sel(
    'sbc_customers', 'c', columns=[out(col('c', 'id'))], joins=[{
        'type': 'inner', 'alias': 'o', 'source': {'relation': ['sbc_staff']},
        'using': ['id']}]))
# NATURAL JOIN of customers and orders shares only "id": fine on any engine.


def everything(option_ids):
    return {option: {'label': option, 'available': True, 'reason': ''}
            for option in option_ids}


def run_probes(lab: Lab, only=None):
    """{option: (True, '') or (False, reason)} for one connected lab."""
    from pgadmin.cdeadmin.sdk.sql_builder import (
        OPTION_IDS, SqlBuilderError, build)
    open_all = everything(OPTION_IDS)
    results = {}
    for option in OPTION_IDS:
        if only and option not in only:
            continue
        model = PROBES.get(option)
        if model is None:
            results[option] = (False, 'no probe written')
            continue
        try:
            sql = build(model, lab.names, open_all, lab.dialect)
        except SqlBuilderError as exc:
            results[option] = (False, f'The builder cannot write it: {exc}')
            continue
        try:
            lab.run(sql)
            results[option] = (True, '')
        except Exception as exc:
            text = re.sub(r'\s+', ' ', str(exc)).strip()
            results[option] = (False, f'{type(exc).__name__}: {text[:160]}')
    return results


def main(argv):
    if not argv or argv[0] not in ENGINES:
        print(__doc__)
        return 2
    engine = argv[0]
    try:
        with Lab(engine) as lab:
            results = run_probes(lab)
            version = lab.version
    except NotReachable as exc:
        print(exc)
        return 3
    for option, (ok, reason) in results.items():
        print(f'{"yes" if ok else "NO ":3} {option:28} {reason}')
    print(f'{engine} {version}: {sum(ok for ok, _ in results.values())} of '
          f'{len(results)} options run')
    if '--write' in argv:
        write_descriptor(engine, version, results)
    return 0


def write_descriptor(engine, version, results):
    path = (ROOT / 'web/pgadmin/cdeadmin/ui_descriptors' / engine /
            'capabilities.json')
    document = json.loads(path.read_text())
    builder = document.setdefault('sql_builder', {})
    old = builder.get('options', {})
    options = {}
    for option, (ok, reason) in results.items():
        previous = old.get(option) or {}
        entry = {'available': ok}
        if ok and previous.get('version'):
            entry['version'] = previous['version']
        if not ok:
            entry['reason'] = previous.get('reason') or reason
        options[option] = entry
    builder['options'] = options
    earlier = builder.get('verified', '')
    if 'tools/sql_probes.py' in earlier:
        earlier = earlier.partition(' Earlier runs: ')[2]
    builder['verified'] = (
        f'{date.today().isoformat()}: each option run on {engine} {version} '
        'by tools/sql_probes.py; other versions were not run.' +
        (f' Earlier runs: {earlier}' if earlier else ''))
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + '\n')
    print(f'wrote {path.relative_to(ROOT)}')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
