"""Private, consistent configuration snapshots for the live UI gates (Firebird store)."""

import os
import stat

import pytest

import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('firebird.driver', reason='needs the Firebird driver')
from pgadmin.cdeadmin.config_store.local_access import (  # noqa: E402
    config_path, config_transaction, open_existing, snapshot)
from pgadmin.cdeadmin.design_store.firebird_connection import open_database  # noqa: E402


def _store(path):
    connection, _ = open_database(path)
    connection.execute('CREATE TABLE example (note VARCHAR(20))')
    connection.commit()
    connection.execute("INSERT INTO example VALUES ('committed')")
    connection.commit()
    return connection


def test_snapshot_includes_commits_but_not_pending_writes(tmp_path):
    source, target = tmp_path / 'source.fdb', tmp_path / 'snapshot.fdb'
    writer = _store(source)
    try:
        writer.execute("INSERT INTO example VALUES ('pending')")   # not committed
        snapshot(source, target)
        assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
        with config_transaction(target) as copy:
            assert [tuple(r) for r in copy.execute('SELECT note FROM example')] == [('committed',)]
            copy.execute("UPDATE example SET note = 'isolated'")   # commits on exit
        writer.rollback()
        assert [tuple(r) for r in writer.execute('SELECT note FROM example')] == [('committed',)]
        with config_transaction(target) as copy:
            assert [tuple(r) for r in copy.execute('SELECT note FROM example')] == [('isolated',)]
    finally:
        writer.close()


def test_snapshot_does_not_create_missing_source(tmp_path):
    source, target = tmp_path / 'missing.fdb', tmp_path / 'snapshot.fdb'
    with pytest.raises(FileNotFoundError):
        snapshot(source, target)
    assert not source.exists() and not target.exists()


def test_snapshot_does_not_overwrite_existing_destination(tmp_path):
    source, target = tmp_path / 'source.fdb', tmp_path / 'existing.fdb'
    _store(source).close()
    target.write_bytes(b'preserve existing file')
    with pytest.raises(FileExistsError):
        snapshot(source, target)
    assert target.read_bytes() == b'preserve existing file'


def test_snapshot_removes_invalid_partial_copy(tmp_path):
    source, target = tmp_path / 'source.fdb', tmp_path / 'snapshot.fdb'
    source.write_bytes(b'not a Firebird database')
    with pytest.raises(Exception):
        snapshot(source, target)
    assert not target.exists()
    assert source.read_bytes() == b'not a Firebird database'


def test_open_existing_never_creates_and_maps_the_old_name(tmp_path):
    with pytest.raises(FileNotFoundError):
        open_existing(tmp_path / 'cdeadmin.db')
    assert not (tmp_path / 'cdeadmin.fdb').exists()
    assert config_path(tmp_path / 'cdeadmin.db') == tmp_path / 'cdeadmin.fdb'


def test_config_transaction_rolls_back_on_error(tmp_path):
    source = tmp_path / 'source.fdb'
    _store(source).close()
    with pytest.raises(RuntimeError):
        with config_transaction(source) as connection:
            connection.execute("INSERT INTO example VALUES ('lost')")
            raise RuntimeError('stop')
    with config_transaction(source) as connection:
        assert [tuple(r) for r in connection.execute('SELECT note FROM example')] == [('committed',)]
