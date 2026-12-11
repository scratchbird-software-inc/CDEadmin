"""A MariaDB session shows what blocks it and what it blocks (DM-ADM-01), read from a live InnoDB lock wait."""
import threading
import uuid
import time

import pytest
from test_mariadb_server_diagnostics import native, SETTINGS  # noqa: F401  (fixture)


def test_a_waiting_session_and_its_blocker_name_each_other(native):
    import mariadb
    n = native
    tag = uuid.uuid4().hex[:8]
    n.cursor.execute(f'CREATE TABLE IF NOT EXISTS probe_{tag}(id INTEGER PRIMARY KEY, v INTEGER) ENGINE=InnoDB')
    n.cursor.execute(f'REPLACE INTO probe_{tag} VALUES (1, 0)')
    holder = mariadb.connect(**SETTINGS); waiter = mariadb.connect(**SETTINGS)
    holder.autocommit = False; waiter.autocommit = True
    done = []
    try:
        hc = holder.cursor(); hc.execute('SELECT CONNECTION_ID()'); holder_id = str(hc.fetchone()[0])
        wc = waiter.cursor(); wc.execute('SELECT CONNECTION_ID()'); waiter_id = str(wc.fetchone()[0])
        hc.execute(f'UPDATE probe_{tag} SET v = 1 WHERE id = 1')

        def wait():
            try:
                wc.execute(f'UPDATE probe_{tag} SET v = 2 WHERE id = 1')
            except mariadb.Error as error:
                done.append(error.errno)
        worker = threading.Thread(target=wait); worker.start()
        time.sleep(0.5)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            n.cursor.execute('SELECT COUNT(*) FROM information_schema.INNODB_LOCK_WAITS')
            if n.cursor.fetchone()[0]: break
            time.sleep(0.5)  # polling this view faster keeps the waiting session from reaching its wait
        else:
            pytest.fail(f'the second session never waited for the lock: {done}')
        found = n.client.list_resources({'route': n.route})
        by_id = {str(r['native']['id']): r for r in found if r['resource_kind'] == 'session'}
        assert by_id[waiter_id]['native']['blocked_by'] == holder_id
        assert by_id[holder_id]['native']['blocking'] == waiter_id
        assert by_id[holder_id]['native']['blocked_by'] == ''
    finally:
        holder.rollback(); worker.join(10); holder.close(); waiter.close()
        n.cursor.execute(f'DROP TABLE IF EXISTS probe_{tag}')
