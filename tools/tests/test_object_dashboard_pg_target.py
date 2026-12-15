"""G4: a table of the inherited PostgreSQL tree names its database by OID; the
provider addresses it as ``postgresql-database:<oid>`` and rejected the bare
number, so the object dashboard said the endpoint was not connected."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql.connection_target import (  # noqa: E402
    database_oid, database_target,
)
from pgadmin.cdeadmin.workspace import object_dashboard_host as host  # noqa: E402


class DatabaseTargetTests(unittest.TestCase):
    def test_a_bare_oid_becomes_the_provider_target(self):
        self.assertEqual('postgresql-database:16384', database_target('16384'))
        self.assertEqual(16384, database_oid(database_target('16384')))

    def test_an_existing_target_is_unchanged(self):
        self.assertEqual('postgresql-database:5',
                         database_target('postgresql-database:5'))

    def test_nothing_is_guessed_from_a_bad_value(self):
        for value in ('', None, '0', '012', 'abc', '16384x', '1' * 11,
                      '١٢٣'):
            self.assertEqual('', database_target(value), repr(value))

    def test_the_provider_still_rejects_a_bare_number(self):
        with self.assertRaises(ValueError):
            database_oid('16384')


class HostUsesTheTargetTests(unittest.TestCase):
    """collect_snapshot hands the provider a name it accepts."""

    def snapshot_target(self, profile_engine, did):
        seen = {}

        def fake_scope(_params):
            return {
                'server_id': 18, 'database_target_id': did,
                'database_name': 'd', 'object_kind': 'table',
                'object_key': 'k', 'raw_kind': 'table', 'engine_id': '',
                'object_name': 'c', 'schema': 's', 'node_type': 'table',
                'resource_id': '',
            }

        class Stop(Exception):
            pass

        def fake_load(_self, _server, database_target_id):
            seen['target'] = database_target_id
            raise Stop

        info = {'engine_id': profile_engine, 'engine_label': 'x',
                'workflow': 'provider_endpoint', 'route_cfg': {},
                'verified': True, 'verified_version': '',
                'profile_id': 'p'}
        from unittest.mock import patch
        with patch.object(host, '_normalize_scope', fake_scope), \
                patch.object(host, '_resolve_owned_server',
                             lambda _sid: object()), \
                patch.object(host, '_resolve_engine_info',
                             lambda *_a, **_k: info), \
                patch.object(host, '_actor_user_id', lambda: 1), \
                patch.object(host.ObjectDashboardHost,
                             '_load_provider_snapshot_safe', fake_load):
            instance = host.ObjectDashboardHost(app=None,
                                                workspace_service=None)
            with self.assertRaises(Stop):
                instance.collect_snapshot({}, record_sample=False)
        return seen['target']

    def test_a_postgresql_oid_reaches_the_provider_as_a_target(self):
        self.assertEqual('postgresql-database:16384',
                         self.snapshot_target('postgresql', '16384'))

    def test_another_engines_target_is_left_alone(self):
        self.assertEqual('42', self.snapshot_target('firebird', '42'))


if __name__ == '__main__':
    unittest.main()
