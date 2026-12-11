"""A PostgreSQL session shows what blocks it and what it blocks (DM-ADM-01), read from a live lock wait."""
import json
import threading
import time
import uuid

import pytest
from test_postgresql_drop_identity import native, SETTINGS  # noqa: F401

from pgadmin.cdeadmin.providers.postgresql.server_catalog import SECTIONS

live = pytest.mark.skipif(SETTINGS is None, reason='Owned PostgreSQL qualification fixture not selected')


def _sessions(admin):
    query = next(row[3] for row in SECTIONS if row[0] == 'sessions')
    return {str(identity): json.loads(encoded) for _key, identity, encoded in admin.execute(query)}


def _connect():
    import psycopg
    from psycopg.conninfo import make_conninfo
    return psycopg.connect(make_conninfo(**SETTINGS), autocommit=True)


@live
def test_a_waiting_session_and_its_blocker_name_each_other(native):
    table = 'probe_' + uuid.uuid4().hex[:8]
    holder, waiter = _connect(), _connect()
    errors = []
    try:
        holder.execute(f'CREATE TABLE public.{table}(id integer PRIMARY KEY, v integer)')
        holder.execute(f'INSERT INTO public.{table} VALUES (1, 0)')
        holder_id = str(holder.execute('SELECT pg_backend_pid()').fetchone()[0])
        waiter_id = str(waiter.execute('SELECT pg_backend_pid()').fetchone()[0])
        holder.execute('BEGIN')
        holder.execute(f'UPDATE public.{table} SET v = 1 WHERE id = 1')

        def wait():
            try:
                waiter.execute(f'UPDATE public.{table} SET v = 2 WHERE id = 1')
            except Exception as error:  # cancelled when the holder ends
                errors.append(str(error))
        worker = threading.Thread(target=wait)
        worker.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if native.admin.execute("SELECT 1 FROM pg_stat_activity WHERE pid = %s AND wait_event_type = 'Lock'",
                                    (int(waiter_id),)).fetchone():
                break
            time.sleep(0.2)
        else:
            pytest.fail(f'the second session never waited for the lock: {errors}')
        found = _sessions(native.admin)
        assert found[waiter_id]['blocked_by'] == holder_id
        assert found[holder_id]['blocking'] == waiter_id
        assert found[holder_id]['blocked_by'] == ''
        holder.execute('ROLLBACK')
        worker.join(10)
    finally:
        holder.execute('ROLLBACK') if holder.info.transaction_status else None
        holder.execute(f'DROP TABLE IF EXISTS public.{table}')
        holder.close()
        waiter.close()


@live
def test_an_idle_session_has_no_blocking_chain(native):
    idle = _connect()
    try:
        idle_id = str(idle.execute('SELECT pg_backend_pid()').fetchone()[0])
        row = _sessions(native.admin)[idle_id]
        assert row['blocked_by'] == '' and row['blocking'] == ''
    finally:
        idle.close()
