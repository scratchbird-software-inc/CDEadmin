"""Which server versions are admitted: what each engine's project still supports (owner direction, 11 December 2026)."""
import re
import sys
from datetime import date
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT), str(ROOT / 'web'), str(ROOT / 'tools')):
    if entry not in sys.path:
        sys.path.insert(0, entry)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.providers import version_policy as policy  # noqa: E402
from pgadmin.cdeadmin.providers.firebird import catalog_reader  # noqa: E402

TODAY = date(2026, 12, 11)


def test_a_supported_series_is_admitted_and_an_ended_or_unlisted_one_is_not():
    assert policy.state('firebird', '3.0.14', TODAY) == 'supported'  # on the roadmap, no end date stated
    assert policy.state('firebird', '2.5.9', TODAY) == 'ended'
    assert policy.state('firebird', '6.0.0', TODAY) == 'unlisted'  # in development, not a stable series
    assert policy.state('mysql', '8.0.46', TODAY) == 'ended'
    assert policy.state('mysql', '9.2.0', TODAY) == 'unlisted'
    assert policy.state('mariadb', '10.6.28', TODAY) == 'ended'
    assert policy.state('mariadb', '12.3.4', TODAY) == 'supported'
    assert policy.state('duckdb', '1.4.5', TODAY) == 'ended'
    assert policy.state('duckdb', '2.0.1', TODAY) == 'supported'
    assert policy.state('duckdb', 'garbage', TODAY) == 'unreadable'
    assert [policy.admitted('mysql', v, TODAY) for v in ('8.4.13', '9.7.0', '8.0.46')] == [True, True, False]


def test_a_series_leaves_admission_the_day_after_its_end_date():
    assert policy.admitted('duckdb', '1.5.2', date(2027, 3, 1)) and not policy.admitted('duckdb', '1.5.2', date(2027, 3, 2))
    assert policy.state('duckdb', '1.5.2', date(2026, 12, 11)) == 'ending'  # inside 180 days: still admitted, shown as ending


def test_mariadb_12_rolling_is_admitted_only_by_the_recorded_owner_exception():
    assert {('mariadb', '12.0'), ('mariadb', '12.1'), ('mariadb', '12.2')} == policy.EXCEPTION_SERIES
    assert policy.admitted('mariadb', '12.2.2', TODAY) and not policy.admitted('mariadb', '12.2.2', date(2027, 5, 29))


def test_the_refusal_names_the_project_and_the_reason():
    assert 'support ended 2026-07-06' in policy.admission_error('mariadb', 'MariaDB', '10.6.28', TODAY)
    assert 'outside the support table' in policy.admission_error('mysql', 'MySQL', '9.2.0', TODAY)
    assert policy.admission_error('mysql', 'MySQL', '8.4.13', TODAY) is None


def test_a_policy_profile_is_never_also_a_range():
    import pytest
    from pgadmin.cdeadmin.sdk.actual_engine import PilotProfile, PilotProviderError
    from pgadmin.cdeadmin.providers.duckdb.provider import PROFILE
    import dataclasses
    with pytest.raises(PilotProviderError):
        dataclasses.replace(PROFILE, minimum_version='1.0.0')


def test_the_tables_are_read_not_fetched():
    code = '\n'.join(line for line in Path(policy.__file__).read_text(encoding='utf-8').splitlines()
                     if not line.lstrip().startswith('#'))
    code = re.sub(r'""".*?"""', '', code, flags=re.S)
    assert not re.search(r'\b(urllib|requests|httpx|socket|http\.client)\b', code)


# --- the Firebird catalog reader on an older server -----------------------------------------------------------------------------------

def test_a_column_the_server_version_lacks_is_read_as_a_typed_null():
    sql = 'SELECT RDB$SQL_SECURITY, D.RDB$SQL_SECURITY, RDB$CONDITION_SOURCE, MON$GUID FROM RDB$DATABASE D'
    three = catalog_reader.adapt(sql, 3)
    assert 'RDB$SQL_SECURITY' not in three and 'RDB$CONDITION_SOURCE' not in three and 'MON$GUID' not in three
    assert three.count('CAST(NULL AS SMALLINT)') == 2 and 'CAST(NULL AS CHAR(38))' in three
    four = catalog_reader.adapt(sql, 4)
    assert 'RDB$SQL_SECURITY' in four and 'MON$GUID' in four and 'RDB$CONDITION_SOURCE' not in four  # that column is Firebird 5
    assert catalog_reader.adapt(sql, 5) == sql and catalog_reader.adapt(sql, None) == sql


def test_the_default_publication_lookup_is_dropped_before_publications_exist():
    sql = ("SELECT CASE WHEN EXISTS(SELECT 1 FROM RDB$PUBLICATION_TABLES P WHERE P.RDB$PUBLICATION_NAME = 'RDB$DEFAULT' AND "
           "P.RDB$TABLE_NAME = R.RDB$RELATION_NAME) THEN 1 ELSE 0 END FROM RDB$RELATIONS R")
    assert 'PUBLICATION' not in catalog_reader.adapt(sql, 3)
    assert catalog_reader.adapt(sql, 4) == sql


def test_a_section_that_does_not_exist_in_this_version_is_not_a_failed_read():
    class Cursor:
        def execute(self, _sql):
            raise AssertionError('the statement must not be run')
    reader = catalog_reader.CatalogReader(Cursor(), lambda value: value, 3)
    assert reader.rows('SELECT 1 FROM RDB$PUBLICATIONS', 'publication objects') == []
    seen = reader.observations[0]
    assert seen['available'] is True and seen['applicable'] is False and 'Firebird 4' in seen['reason']
    assert reader.warnings == []  # nothing is "unknown": this server has no such thing
