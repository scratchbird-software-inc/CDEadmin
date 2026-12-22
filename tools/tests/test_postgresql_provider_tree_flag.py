"""A PostgreSQL registration can choose the provider tree per server."""
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.endpoints import postgresql_tree as tree  # noqa: E402

SERVERS_JS = (WEB / 'pgadmin' / 'browser' / 'server_groups' / 'servers' /
              'static' / 'js' / 'server.js')
SERVERS_PY = (WEB / 'pgadmin' / 'browser' / 'server_groups' / 'servers' /
              '__init__.py')


def server(profile_data='{}', schema=tree.EXTENSION_SCHEMA, preserved=True):
    extension = SimpleNamespace(schema_reference=schema,
                                profile_data=profile_data)
    return SimpleNamespace(endpoint_profile=SimpleNamespace(
        extension_profile=extension), _preserved=preserved)


class FlagTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(tree, 'is_preserved_postgresql',
                               lambda s: s._preserved)
        patcher.start()
        self.addCleanup(patcher.stop)
        # These tests cover the per-server choice; the tree-only setting (G-7)
        # has its own test and must not leak in from the environment.
        env = patch.dict('os.environ')
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(tree.PROVIDER_TREE_ONLY_ENV, None)

    def test_default_is_the_inherited_tree(self):
        self.assertFalse(tree.provider_tree_enabled(server()))
        self.assertFalse(tree.provider_tree_enabled(
            SimpleNamespace(endpoint_profile=None)))

    def test_choice_round_trips_in_the_extension_profile(self):
        item = server('{"other":1}')
        self.assertTrue(tree.set_provider_tree(item, True))
        stored = json.loads(item.endpoint_profile.extension_profile
                            .profile_data)
        self.assertEqual({'other': 1, tree.PROVIDER_TREE_KEY: True}, stored)
        self.assertTrue(tree.provider_tree_enabled(item))
        self.assertFalse(tree.set_provider_tree(item, False))
        self.assertEqual({'other': 1}, json.loads(
            item.endpoint_profile.extension_profile.profile_data))
        self.assertFalse(tree.provider_tree_enabled(item))

    def test_provider_tree_only_setting_overrides_the_per_server_choice(self):
        with patch.dict('os.environ', {tree.PROVIDER_TREE_ONLY_ENV: '1'}):
            self.assertTrue(tree.provider_tree_enabled(server()))
            self.assertTrue(tree.provider_tree_enabled(
                SimpleNamespace(endpoint_profile=None, _preserved=True)))
            # Only preserved PostgreSQL registrations are affected.
            self.assertFalse(tree.provider_tree_enabled(
                server(preserved=False)))
        with patch.dict('os.environ', {tree.PROVIDER_TREE_ONLY_ENV: '0'}):
            self.assertFalse(tree.provider_tree_enabled(server()))

    def test_only_a_true_value_enables(self):
        self.assertFalse(tree.provider_tree_enabled(
            server('{"postgresql_provider_tree":"yes"}')))
        self.assertFalse(tree.provider_tree_enabled(server('not json')))

    def test_another_schema_in_the_slot_is_left_alone(self):
        item = server('{"binding":{}}',
                      schema='cdeadmin.mysql-recovery-registration.v1')
        self.assertFalse(tree.provider_tree_enabled(item))
        with self.assertRaisesRegex(ValueError, 'extension profile'):
            tree.set_provider_tree(item, True)

    def test_other_engines_cannot_choose(self):
        with self.assertRaisesRegex(ValueError, 'PostgreSQL registration'):
            tree.set_provider_tree(server(preserved=False), True)


class InheritedConnectRecordTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(tree, 'is_preserved_postgresql',
                               lambda s: s._preserved)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.session = SimpleNamespace(commits=0)
        self.session.commit = lambda: setattr(
            self.session, 'commits', self.session.commits + 1)

    def runtime_server(self, preserved=True):
        runtime = SimpleNamespace(
            verified_runtime_family=None, verified_runtime_version=None,
            verification_state='unverified', verified_at=None,
            verification_evidence_reference=None)
        return SimpleNamespace(endpoint_profile=SimpleNamespace(
            runtime_identity=runtime), _preserved=preserved)

    def test_connect_records_public_version_and_verified_state(self):
        item = self.runtime_server()
        self.assertEqual('16.15', tree.record_inherited_connect(
            item, 160015, self.session))
        runtime = item.endpoint_profile.runtime_identity
        self.assertEqual('postgresql', runtime.verified_runtime_family)
        self.assertEqual('16.15', runtime.verified_runtime_version)
        self.assertEqual('verified', runtime.verification_state)
        self.assertEqual(tree.INHERITED_CONNECT_EVIDENCE,
                         runtime.verification_evidence_reference)
        self.assertIsNotNone(runtime.verified_at)
        self.assertEqual(1, self.session.commits)

    def test_other_engines_and_missing_identity_are_left_alone(self):
        self.assertIsNone(tree.record_inherited_connect(
            self.runtime_server(preserved=False), 160015, self.session))
        self.assertIsNone(tree.record_inherited_connect(
            SimpleNamespace(endpoint_profile=SimpleNamespace(
                runtime_identity=None), _preserved=True),
            160015, self.session))
        self.assertEqual(0, self.session.commits)


class WiringTests(unittest.TestCase):
    """The choice is exposed on the node, settable by a route and offered
    on the server menu; these pin the wiring the Flask-bound module
    cannot be imported to test directly."""

    def test_node_fields_route_and_children_carry_the_choice(self):
        text = SERVERS_PY.read_text(encoding='utf-8')
        self.assertIn("'cde_provider_tree': provider_tree_enabled(server)",
                      text)
        self.assertIn("'provider_tree': [{'put': 'provider_tree'}]", text)
        self.assertIn('def provider_tree(self, gid, sid)', text)
        self.assertIn('provider_tree_enabled(server)', text.split(
            'def children(self, gid, sid)')[1].split('def ')[0])
        # M3: the server-level collections ride the provider branch.
        self.assertIn("('role', 'Login/Group Roles')", text)
        self.assertIn("('tablespace', 'Tablespaces')", text)
        # Replica Nodes follows the inherited module's rule: slots exist.
        self.assertIn("('replica-node', 'Replica Nodes')", text)
        groups = text.split('def _provider_tree_server_groups(')[1].split(
            '\ndef ')[0]
        self.assertIn("replication != 'log'", groups)
        self.assertIn('get_replication_type(', groups)
        # pgAgent Jobs follows the inherited module's backend_supported.
        self.assertIn("('pgagent-job', 'pgAgent Jobs')", text)
        self.assertIn('pgagent_module.backend_supported(manager, sid=sid)',
                      groups)
        self.assertIn('_provider_tree_server_groups(', text.split(
            'def _provider_tree_children(')[1].split('    def ')[0])
        # M6: on the provider tree the server node is a provider context node
        # (an action list of its own) so the client menu offers the engine's
        # server-scope operations.
        self.assertIn("else ([] if provider_tree_enabled(server) else None)",
                      text)
        # Owner decision 2026-11-11 (option 1): nodes flag the lifecycle
        # operations their provider edits with a form of its own.
        # The fourth is the server-scope resource-group node, which flags
        # its own natively edited lifecycle operations like the others.
        self.assertEqual(4, text.count("'cde_native_editor': _native_editor_operations("))
        # The database node lists the database-scoped kinds created natively.
        self.assertIn("'cde_native_editor_kinds': list(native_create_kinds)", text)
        self.assertIn("native_create_kinds=_native_create_kinds(visual_admin)", text)
        # The inherited Connect records the runtime (owner decision
        # 2026-11-10) and never fails the connection over it.
        connect = text.split('    def connect(self, gid, sid')[1]
        self.assertIn('record_inherited_connect(server, manager.version',
                      connect)

    def test_a_database_is_connected_through_the_inherited_connect(self):
        """Connect database... on a provider-tree database node.

        The verification route refuses a preserved registration, so the menu
        posts to a route of its own that connects the one database through
        the inherited connection manager.
        """
        text = SERVERS_PY.read_text(encoding='utf-8')
        self.assertIn("'cde_database_connect': [{'post': 'cde_database_connect'}]", text)
        route = text.split('    def cde_database_connect(self, gid, sid)')[1].split('\n    def ')[0]
        for needle in ('_is_non_owner(server)', '_is_preserved_postgresql(server)',
                       'database_oid(data.get(', 'connect_postgresql_database(', 'status=409'):
            self.assertIn(needle, route)
        # the driver is reached through the endpoint service, not the global driver of this module
        self.assertNotIn('get_driver(', route)
        service = (WEB / 'pgadmin' / 'cdeadmin' / 'endpoints' / 'service.py').read_text(encoding='utf-8')
        connect = service.split('def connect_postgresql_database(')[1].split('    def _postgresql_workspace(')[0]
        for needle in ('manager.connection(did=database_oid', 'connection.connect()',
                       'Connect the server before connecting a database.'):
            self.assertIn(needle, connect)
        menu = (WEB / 'pgadmin' / 'browser' / 'static' / 'js' / 'ProviderContextMenu.js'
                ).read_text(encoding='utf-8')
        branch = menu.split("case 'verify_endpoint':")[1].split("case 'disconnect_endpoint'")[0]
        self.assertIn('args.database_target_id && endpoint.data?.cde_provider_tree', branch)
        self.assertIn('connectProviderTreeDatabase(', branch)
        self.assertIn("'cde_database_connect'", menu)

    def test_server_menu_offers_both_trees(self):
        text = SERVERS_JS.read_text(encoding='utf-8')
        for name in ('use_provider_tree', 'use_inherited_tree'):
            self.assertIn(f"name: '{name}'", text)
        self.assertIn("'provider_tree'", text)


if __name__ == '__main__':
    unittest.main()
