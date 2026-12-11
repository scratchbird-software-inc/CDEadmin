#!/usr/bin/env python3
"""Qualify attachment listing, cancel-statement and end-attachment on a live Firebird server.

Needs CDEADMIN_ROUNDTRIP_FIREBIRD (host, port, user, password, database_root) and the Firebird client library
variable that tools/development/firebird_runtime.py prints. Writes the evidence JSON the dialect contract
supplement 'attachments' reads; it never writes credentials.
"""
import argparse
import json
import os
import sys
import threading
import time
import uuid
from pathlib import Path
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'web'), str(ROOT / 'tools')]
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(ROOT / 'web/pgadmin')]
    sys.modules['pgadmin'] = package

LOOP = 'EXECUTE BLOCK AS DECLARE I BIGINT = 0; BEGIN WHILE (I < 4000000000) DO I = I + 1; END'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args(argv)
    import firebird.driver as driver
    from pgadmin.cdeadmin.providers.firebird import attachments
    from pgadmin.cdeadmin.providers.firebird.provider import ADMINISTRATION, _create_client, _resources
    from pgadmin.cdeadmin.sdk import RelationalClientError
    from pgadmin.cdeadmin.security.secrets import SecretLease
    settings = json.loads(os.environ['CDEADMIN_ROUNDTRIP_FIREBIRD'])
    client = _create_client(SimpleNamespace(acquire_secret=lambda *_args: SecretLease(settings['password'])))
    path = str(Path(settings['database_root']) / f'attachments_gate_{uuid.uuid4().hex[:8]}.fdb')
    dsn = f"{settings['host']}/{settings['port']}:{path}"
    route = {'database': path, 'user': settings['user'], 'credential_reference_id': 'gate',
             'principal_reference': 'gate', 'host': settings['host'], 'port': int(settings['port'])}
    evidence = {'schema': 'cdeadmin.firebird-attachments.v1', 'engine_version': '5.0.4', 'complete': False,
                'checks': [], 'failures': [], 'task_evidence': {}, 'credential_values_exported': False}

    def listing():
        connection = client._connect({'route': dict(route)})
        try:
            return [row for row in _resources(connection, {}) if row['resource_kind'] == 'attachment']
        finally:
            client._forget_and_close(connection)

    def find(identifier):
        return next((row for row in listing() if row['native']['attachment_id'] == identifier), None)

    def run(operation, target, identifier):
        draft = {'confirmation': identifier}
        request = {'resource_kind': 'attachment', 'operation_id': operation, 'target_resource': target,
                   '_provider_route': route, 'draft': draft}
        assert ADMINISTRATION.validate(request)['errors'] == []
        planned = ADMINISTRATION.plan(request)
        assert ADMINISTRATION.apply(client, planned)['accepted']
        return [item['source'] for item in planned['provider_payload']['compiled']['statements']]

    def check(case, passed):
        evidence['checks'].append({'case': case, 'passed': bool(passed)})

    seed = driver.create_database(dsn, user=settings['user'], password=settings['password'])
    seed.close()
    other = driver.connect(dsn, user=settings['user'], password=settings['password'])
    try:
        with other.cursor() as cursor:
            cursor.execute('SELECT CURRENT_CONNECTION FROM RDB$DATABASE')
            identifier = str(cursor.fetchone()[0])
        other.commit()
        idle = find(identifier)
        outcome = []

        def work():
            try:
                with other.cursor() as cursor:
                    cursor.execute(LOOP)
                outcome.append('completed')
            except Exception as error:  # noqa: BLE001
                outcome.append(type(error).__name__)
        worker = threading.Thread(target=work); worker.start()
        busy = None
        for _ in range(40):
            time.sleep(0.3)
            row = find(identifier)
            if row and row['native']['statement_id']:
                busy = row; break
        check('list-idle-and-running', idle and idle['native']['state'] == 'idle' and busy
              and busy['native']['sql_text'].startswith('EXECUTE BLOCK'))
        statements = run('cancel_statement', busy, identifier)
        evidence['task_evidence']['visual_admin.attachment.cancel_statement'] = {
            'live_execution': 'passed', 'statements': statements}
        worker.join(15)
        with other.cursor() as cursor:
            cursor.execute('SELECT 1 FROM RDB$DATABASE'); still = cursor.fetchone()[0] == 1
        other.commit()
        check('cancel-statement-keeps-attachment', not worker.is_alive() and outcome and outcome[0] != 'completed'
              and still and find(identifier) is not None)
        statements = run('end_attachment', find(identifier), identifier)
        evidence['task_evidence']['visual_admin.attachment.end_attachment'] = {
            'live_execution': 'passed', 'statements': statements}
        closed = False
        try:
            with other.cursor() as cursor:
                cursor.execute('SELECT 1 FROM RDB$DATABASE')
        except Exception:  # noqa: BLE001
            closed = True
        check('end-attachment-closes-it', closed and find(identifier) is None)
        own = next(row for row in listing() if row['native']['current_attachment'])
        try:
            attachments.compile_operation('end_attachment', {'confirmation': own['native']['attachment_id']}, own)
            refused = False
        except RelationalClientError:
            refused = True
        check('refuses-own-attachment', refused)
    except Exception as error:  # noqa: BLE001
        evidence['failures'].append(type(error).__name__)
    finally:
        try: other.close()
        except Exception: pass  # noqa: BLE001
        try:
            cleanup = driver.connect(dsn, user=settings['user'], password=settings['password'])
            cleanup.drop_database()
        except Exception: pass  # noqa: BLE001
    evidence['complete'] = not evidence['failures'] and len(evidence['checks']) == 4 and all(
        item['passed'] for item in evidence['checks'])
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'complete': evidence['complete'], 'checks': evidence['checks'], 'failures': evidence['failures']}))
    return 0 if evidence['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
