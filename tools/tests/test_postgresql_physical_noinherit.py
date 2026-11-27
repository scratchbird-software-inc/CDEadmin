"""PostgreSQL 18 marks primary, unique and foreign-key constraints connoinherit (they are never inherited).

The physical-schema vocabulary has no key for that flag, so extract() once returned a ``no_inherit`` value for them:
the vocabulary refused it ("Unsupported or mistyped physical-schema property") and the constraint was never
replaceable, so a unique/primary/foreign key could not be renamed, changed or dropped on PostgreSQL 18. These need no
database; the live round trip is test_postgresql_physical_roundtrip.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

import pytest  # noqa: E402

from pgadmin.cdeadmin.workspace import physical_schema as vocab  # noqa: E402
from pgadmin.cdeadmin.workspace import postgresql_physical as pg  # noqa: E402


def constraint(contype, **facts):
    row = {'conname': 'c1', 'contype': contype, 'conkey': [1], 'convalidated': True, 'condeferrable': False,
           'contypid': 0, 'conparentid': 0, 'coninhcount': 0, 'connoinherit': True, **facts}
    table = {'native': {'catalog': 'pg_class', 'oid': '10', 'children': {'pg_attribute': [{'attnum': 1, 'attname': 'id'}]}}}
    return ({'kind': 'constraint', 'native': {'catalog': 'pg_constraint', 'oid': '20', 'catalog_row': {**row, 'conrelid': 10},
                                              'definition': 'PRIMARY KEY (id)'}},
            {'postgresql:pg_class:10': table})


@pytest.mark.parametrize('contype', ['p', 'u', 'f'])
def test_a_key_constraint_with_the_noinherit_flag_stays_valid(contype):
    row, rows = constraint(contype, confrelid=10, confkey=[1])
    result = pg.extract(row, rows)
    assert result is not None
    assert 'no_inherit' not in result['values']
    vocab.normalize(result['values'])  # every key the vocabulary is given is one it knows
    if contype != 'f':  # a foreign key also needs its referenced table, which this fixture does not model
        assert result['replaceable'] is True


def test_a_check_constraint_that_is_noinherit_is_not_replaceable_and_still_valid():
    row, rows = constraint('c')
    result = pg.extract(row, rows)
    assert result is not None
    vocab.normalize(result['values'])
    assert result['replaceable'] is False


def test_a_temporal_period_constraint_is_not_replaceable_and_still_valid():
    row, rows = constraint('p', conperiod=True, connoinherit=False)
    result = pg.extract(row, rows)
    vocab.normalize(result['values'])
    assert result['replaceable'] is False
