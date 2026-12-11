"""Firebird attachments (DM-ADM-01/02): listed from MON$ with what they run, and ended or cancelled through the reviewed plan."""
import threading
import time

import pytest

from test_ui_descriptor_operations_firebird import env, driver  # noqa: F401  (fixture; skips without a live server)

LOOP = 'EXECUTE BLOCK AS DECLARE I BIGINT = 0; BEGIN WHILE (I < 4000000000) DO I = I + 1; END'


def attachment(env, route, identifier):
    return next((row for row in env.resources(route)
                 if row['resource_kind'] == 'attachment' and row['native']['attachment_id'] == identifier), None)


def test_a_session_is_listed_with_its_statement_and_can_be_cancelled_then_ended(env):
    path = env.database('attachments')
    route = env.route(path)
    other = env.connect(path)
    outcome = []
    try:
        with other.cursor() as cursor:
            cursor.execute('SELECT CURRENT_CONNECTION FROM RDB$DATABASE')
            identifier = str(cursor.fetchone()[0])
        other.commit()
        idle = attachment(env, route, identifier)
        assert idle['native']['state'] == 'idle' and idle['native']['statement_id'] is None
        assert idle['native']['current_attachment'] is False
        assert idle['native']['blocked_by'] == 'not reported by Firebird'
        assert any(row['native']['current_attachment'] for row in env.resources(route) if row['resource_kind'] == 'attachment')

        def run():
            try:
                with other.cursor() as cursor:
                    cursor.execute(LOOP)
                outcome.append('completed')
            except Exception as error:  # noqa: BLE001
                outcome.append(type(error).__name__)
        worker = threading.Thread(target=run); worker.start()
        deadline = time.monotonic() + 10
        busy = None
        while time.monotonic() < deadline and not busy:
            time.sleep(0.3)
            row = attachment(env, route, identifier)
            busy = row if row and row['native']['statement_id'] else None
        assert busy, 'the attachment never showed a running statement'
        assert busy['native']['sql_text'].startswith('EXECUTE BLOCK')
        env.run('cancel_statement', path, kind='attachment', target=busy, confirmation=identifier)
        worker.join(15)
        assert not worker.is_alive() and outcome and outcome[0] != 'completed'
        assert attachment(env, route, identifier) is not None  # still attached
        with other.cursor() as cursor:  # and still usable
            cursor.execute('SELECT 1 FROM RDB$DATABASE'); assert cursor.fetchone()[0] == 1
        other.commit()

        env.run('end_attachment', path, kind='attachment', target=attachment(env, route, identifier), confirmation=identifier)
        assert attachment(env, route, identifier) is None
        with pytest.raises(Exception):
            with other.cursor() as cursor:
                cursor.execute('SELECT 1 FROM RDB$DATABASE')
    finally:
        try: other.close()
        except Exception: pass  # noqa: BLE001


def test_the_attachment_in_use_cannot_end_itself(env):
    from pgadmin.cdeadmin.providers.firebird import attachments  # noqa: E402
    from pgadmin.cdeadmin.sdk import RelationalClientError
    target = {'resource_kind': 'attachment', 'native': {'attachment_id': '7', 'current_attachment': True, 'system_object': False}}
    with pytest.raises(RelationalClientError, match='cannot end or cancel itself'):
        attachments.compile_operation('end_attachment', {'confirmation': '7'}, target)
    target['native']['current_attachment'] = False
    with pytest.raises(RelationalClientError, match='Confirm the exact attachment'):
        attachments.compile_operation('end_attachment', {'confirmation': '8'}, target)
