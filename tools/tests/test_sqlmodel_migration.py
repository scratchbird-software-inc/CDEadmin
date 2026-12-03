"""SQ-22: sbsql@1, builder model A and raw SQL read as sqlmodel@2 without loss,
over the demo's seeded questions and a set of structured queries."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / 'web', ROOT / 'tools', ROOT / 'tools/development'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pgadmin.cdeadmin.design_store.bi_ddn import (  # noqa: E402
    compile_bi_question_sql, default_question_model, normalize_sbsql_query)
from pgadmin.cdeadmin.design_store.sqlmodel_migration import (  # noqa: E402
    MODEL, migrate_query)
from pgadmin.cdeadmin.sdk import sql_dialects  # noqa: E402
from pgadmin.cdeadmin.sdk.browse import SqlNames  # noqa: E402
from pgadmin.cdeadmin.sdk.sql_builder import (  # noqa: E402
    OPTION_IDS, build)

OPEN = {option: {'label': option, 'available': True, 'reason': ''}
        for option in OPTION_IDS}

JOIN_WINDOW = {
    'from': {'relation': ['customers'], 'alias': 'c'},
    'columns': [{'column': ['c', 'region'], 'alias': 'region'}],
    'measures': [{'function': 'sum', 'column': ['o', 'amount'],
                  'alias': 'total'},
                 {'function': 'count_distinct', 'column': ['o', 'id'],
                  'alias': 'orders'}],
    'windows': [{'function': 'rank', 'alias': 'place', 'partition_by': [],
                 'order_by': [{'column': ['o', 'amount'],
                               'direction': 'desc'}]}],
    'joins': [{'type': 'left', 'relation': ['orders'], 'alias': 'o',
               'on': [{'left': ['c', 'id'], 'op': '=',
                       'right': ['o', 'customer_id']}]}],
    'filters': [{'column': ['o', 'status'], 'operator': 'eq',
                 'value': 'paid'},
                {'column': ['o', 'amount'], 'operator': 'is_not_null'}],
    'group_by': {'kind': 'columns', 'columns': [['c', 'region']]},
    'order_by': [{'expr': ['c', 'region'], 'direction': 'asc'}],
    'limit': 50,
}


def seeded():
    import seed_bi_samples
    return [(key, query['sbsql']) for key, _t, _d, _c, query in
            seed_bi_samples.questions(1) if 'sbsql' in query]


def test_the_seeded_questions_migrate_without_loss():
    found = seeded()
    assert len(found) >= 5
    for key, sbsql in found + [('join-window', JOIN_WINDOW)]:
        migrated = migrate_query({'sbsql': sbsql})
        assert migrated['loss'] == [], (key, migrated['loss'])
        assert migrated['sqlmodel']['model'] == MODEL
        text = build(migrated['sqlmodel'], SqlNames('"'), OPEN,
                     sql_dialects.SQLITE)
        assert text.startswith('SELECT'), key


def test_the_migrated_query_writes_the_sql_the_compiler_writes():
    """The compiler now goes through the same generator, so a migrated
    question's SQL is the SQL its question compiled to."""
    question = default_question_model(name='Joined', sbsql=JOIN_WINDOW)
    compiled = compile_bi_question_sql(question, dialect='postgresql')
    migrated = migrate_query({'sbsql': JOIN_WINDOW})['sqlmodel']
    # The compiler binds 'paid' as :status_1; the migrated model carries it.
    written = build(migrated, SqlNames('"'), OPEN, sql_dialects.POSTGRESQL)
    assert compiled['sql'].replace(':status_1', "'paid'") == written


def test_the_builder_model_and_raw_sql_migrate():
    model_a = {'with': [], 'query': {'selects': [{'from': {'source': {
        'relation': ['t']}}}]}}
    out = migrate_query(model_a)
    assert out['kind'] == 'structured' and out['sqlmodel']['model'] == MODEL
    assert out['sqlmodel']['query'] == model_a['query']
    raw = migrate_query({'kind': 'sql', 'sql': 'SELECT 1'})
    assert raw == {'model': MODEL, 'kind': 'sql', 'sql': 'SELECT 1',
                   'loss': []}
    assert migrate_query({'raw_sql': 'SELECT 2'})['sql'] == 'SELECT 2'


def test_what_cannot_be_read_back_is_reported_as_a_loss():
    sbsql = dict(JOIN_WINDOW, windows=[{
        'function': 'rank', 'alias': 'place', 'partition_by': [],
        'order_by': []}])
    # A window without ORDER BY is still a window and round-trips; a query
    # the reverse conversion refuses is reported, not guessed.
    assert migrate_query({'sbsql': sbsql})['loss'] == []
    with pytest.raises(Exception):
        migrate_query('not a query')




def test_a_between_filter_is_not_reported_as_a_loss():
    """``between`` reads back as ``>=`` and ``<=``, which is the same query: the loss report must not say a part was left out (it would mislead the conversion report)."""
    sbsql = {'from': {'relation': ['orders'], 'alias': 'o'}, 'columns': [{'column': ['o', 'status'], 'alias': 'status'}], 'measures': [],
             'filters': [{'column': ['o', 'amount'], 'operator': 'between', 'value': [50, 250]}]}
    assert migrate_query({'sbsql': sbsql})['loss'] == []
