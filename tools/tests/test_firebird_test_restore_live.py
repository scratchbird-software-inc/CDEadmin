"""Firebird Test restore (DM-OPS-06): restore into a scratch database, compare, drop it; run on a live server."""
import pytest

from test_ui_descriptor_operations_firebird import env, driver  # noqa: F401  (fixture; skips without a live server)
from pgadmin.cdeadmin.estate.records import outcome_of


def backed_up(env, suffix):
    path = env.database(suffix)
    backup = env.path(suffix + '.fbk')
    env.run('backup_logical', path, {'backup_file': backup})
    return path, backup


def test_a_matching_backup_passes_and_the_scratch_database_is_gone(env):
    path, backup = backed_up(env, 'tr_ok')
    scratch = env.path('tr_ok_scratch.fdb')
    _plan, result = env.run('test_restore', path, {'backup_file': backup, 'scratch_database': scratch})
    seen = env.observation(result)
    assert seen['matched'] is True and seen['scratch_dropped'] is True
    assert seen['tables_compared'] >= 1 and seen['objects_compared'] >= 3  # OWNER, SEQ_OPS, PKG_OPS
    with pytest.raises(Exception):
        env.connect(scratch)  # nothing is left on the server
    assert outcome_of({'provider_result': result}) == ('passed', '')


def test_a_database_changed_since_the_backup_fails_and_is_recorded_as_failed(env):
    path, backup = backed_up(env, 'tr_changed')
    connection = env.connect(path)
    connection.execute_immediate("INSERT INTO OWNER VALUES (2, 'two', 'n2')")
    connection.commit()
    connection.close()
    _plan, result = env.run('test_restore', path, {'backup_file': backup, 'scratch_database': env.path('tr_changed_scratch.fdb')})
    seen = env.observation(result)
    assert seen['matched'] is False and seen['scratch_dropped'] is True
    assert any('OWNER' in line and '2 rows now, 1 restored' in line for line in seen['differences'])
    status, detail = outcome_of({'provider_result': result})  # the shape service.py records from
    assert status == 'failed' and 'OWNER' in detail
    assert env.query(path, 'SELECT COUNT(*) FROM OWNER')[0][0] == 2  # the tested database was only read


def test_an_existing_scratch_file_is_refused_and_left_alone(env):
    path, backup = backed_up(env, 'tr_exists')
    other = env.database('tr_exists_other')
    with pytest.raises(AssertionError, match='already exists'):
        env.run('test_restore', path, {'backup_file': backup, 'scratch_database': other})
    assert env.query(other, 'SELECT COUNT(*) FROM OWNER')[0][0] == 1  # not dropped, not replaced


def test_the_source_and_the_backup_cannot_be_the_scratch_database(env):
    from pgadmin.cdeadmin.providers.firebird.restore_test import check_options
    from pgadmin.cdeadmin.sdk import RelationalClientError
    for options in ({'backup_file': '/a.fbk', 'scratch_database': '/a.fbk'}, {'backup_file': '/a.fbk', 'scratch_database': '/db.fdb'},
                    {'backup_file': 'a.fbk', 'scratch_database': '/s.fdb'}, {'backup_file': '/a.fbk', 'scratch_database': '/s.fdb', 'x': 1}):
        with pytest.raises(RelationalClientError):
            check_options(options, '/db.fdb')
