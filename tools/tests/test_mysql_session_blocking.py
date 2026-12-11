"""A MySQL session shows what blocks it and what it blocks (DM-ADM-01), read from a live InnoDB lock wait."""
import json
import os
import threading
import time
import uuid
from types import SimpleNamespace

import pytest
import test_cdeadmin_relational_providers  # noqa: F401

SETTINGS = json.loads(os.environ.get('CDEADMIN_ROUNDTRIP_MYSQL') or 'null')


@pytest.fixture
def native():
    if SETTINGS is None:
        pytest.skip('Owned MySQL fixture required')
    import mysql.connector as driver
    from pgadmin.cdeadmin.providers.mysql_family.provider import MYSQL_PROFILE, _create_client
    from pgadmin.cdeadmin.security.secrets import SecretLease
    s = SETTINGS
    connect = lambda: driver.connect(host=s['host'], port=int(s['port']), user=s['user'],  # noqa: E731
                                     password=s['password'], autocommit=True)
    admin = connect()
    database = 'sess_' + uuid.uuid4().hex[:8]
    admin.cursor().execute('CREATE DATABASE `%s`' % database)
    client = _create_client(MYSQL_PROFILE, SimpleNamespace(acquire_secret=lambda *a: SecretLease(s['password'])),
                            SimpleNamespace(pool_namespace='sess-' + uuid.uuid4().hex))
    route = {'host': s['host'], 'port': int(s['port']), 'database': database, 'user': s['user'],
             'credential_reference_id': 'r', 'principal_reference': 'r'}
    try:
        yield SimpleNamespace(connect=connect, admin=admin, client=client, route=route, database=database)
    finally:
        client.close()
        admin.cursor().execute('DROP DATABASE IF EXISTS `%s`' % database)
        admin.close()


def _sessions(n):
    found = n.client.list_resources({'route': n.route})
    return {str(r['native']['processlist_id']): r for r in found if r['resource_kind'] == 'session'}


def test_a_waiting_session_and_its_blocker_name_each_other(native):
    n = native
    cur = n.admin.cursor()
    cur.execute('CREATE TABLE `%s`.probe(id INTEGER PRIMARY KEY, v INTEGER) ENGINE=InnoDB' % n.database)
    cur.execute('INSERT INTO `%s`.probe VALUES (1, 0)' % n.database)
    holder, waiter = n.connect(), n.connect()
    holder.autocommit = False
    done = []
    try:
        hc, wc = holder.cursor(), waiter.cursor()
        hc.execute('SELECT CONNECTION_ID()'); holder_id = str(hc.fetchone()[0])
        wc.execute('SELECT CONNECTION_ID()'); waiter_id = str(wc.fetchone()[0])
        hc.execute('UPDATE `%s`.probe SET v = 1 WHERE id = 1' % n.database)

        def wait():
            try:
                wc.execute('UPDATE `%s`.probe SET v = 2 WHERE id = 1' % n.database)
            except Exception as error:  # the holder rolls back first, so this only records a timeout
                done.append(str(error))
        worker = threading.Thread(target=wait)
        worker.start()
        time.sleep(0.5)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            cur.execute('SELECT COUNT(*) FROM performance_schema.data_lock_waits')
            if cur.fetchone()[0]:
                break
            time.sleep(0.5)
        else:
            pytest.fail(f'the second session never waited for the lock: {done}')
        by_id = _sessions(n)
        assert by_id[waiter_id]['native']['blocked_by'] == holder_id
        assert by_id[holder_id]['native']['blocking'] == waiter_id
        assert by_id[holder_id]['native']['blocked_by'] == ''
    finally:
        holder.rollback()
        worker.join(10)
        holder.close()
        waiter.close()


def test_an_idle_session_is_listed_without_a_blocking_chain(native):
    idle = native.connect()
    try:
        c = idle.cursor(); c.execute('SELECT CONNECTION_ID()'); idle_id = str(c.fetchone()[0])
        row = _sessions(native)[idle_id]['native']
        assert row['blocked_by'] == '' and row['blocking'] == ''
    finally:
        idle.close()
