"""Environment tags on connections (F6, DM-D17)."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.endpoints import environment_tags as tags  # noqa: E402


def server(profile_data='{}', schema=tags.EXTENSION_SCHEMA):
    extension = SimpleNamespace(schema_reference=schema,
                                profile_data=profile_data)
    return SimpleNamespace(endpoint_profile=SimpleNamespace(
        extension_profile=extension))


def stored(item):
    return json.loads(item.endpoint_profile.extension_profile.profile_data)


class NormaliseTests(unittest.TestCase):
    def test_standard_tags_take_their_standard_spelling(self):
        for text in ('production', 'PRODUCTION', '  Production  '):
            self.assertEqual('Production', tags.normalise_tag(text))
        self.assertEqual('Staging', tags.normalise_tag('sTaGiNg'))

    def test_the_standard_set_is_the_agreed_five(self):
        self.assertEqual(('Production', 'Staging', 'Development', 'Personal',
                          'Analysis'), tags.STANDARD_TAGS)

    def test_a_custom_label_is_kept_with_spaces_collapsed(self):
        self.assertEqual('Customer UAT', tags.normalise_tag(' Customer   UAT '))
        self.assertFalse(tags.is_standard('Customer UAT'))
        self.assertTrue(tags.is_standard('production'))

    def test_empty_means_no_tag(self):
        self.assertIsNone(tags.normalise_tag(None))
        self.assertIsNone(tags.normalise_tag('   '))

    def test_bad_labels_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'at most 32'):
            tags.normalise_tag('x' * 33)
        with self.assertRaisesRegex(ValueError, 'control characters'):
            tags.normalise_tag('bad\x00tag')
        with self.assertRaisesRegex(ValueError, 'is text'):
            tags.normalise_tag(5)
        self.assertEqual('x' * 32, tags.normalise_tag('x' * 32))

    def test_only_production_is_production(self):
        self.assertTrue(tags.is_production('production'))
        self.assertFalse(tags.is_production('Staging'))
        self.assertFalse(tags.is_production(None))


class StoreTests(unittest.TestCase):
    def test_a_connection_starts_with_no_tag(self):
        self.assertIsNone(tags.get_environment_tag(server()))
        self.assertIsNone(tags.get_environment_tag(
            SimpleNamespace(endpoint_profile=None)))

    def test_the_tag_round_trips_beside_other_choices(self):
        item = server('{"postgresql_provider_tree":true}')
        self.assertEqual('Production', tags.set_environment_tag(item, 'production'))
        self.assertEqual({'postgresql_provider_tree': True,
                          'environment_tag': 'Production'}, stored(item))
        self.assertEqual('Production', tags.get_environment_tag(item))

    def test_an_empty_label_clears_only_the_tag(self):
        item = server('{"other":1,"environment_tag":"Staging"}')
        self.assertIsNone(tags.set_environment_tag(item, ''))
        self.assertEqual({'other': 1}, stored(item))
        self.assertIsNone(tags.get_environment_tag(item))

    def test_a_stored_value_that_is_not_text_reads_as_no_tag(self):
        self.assertIsNone(tags.get_environment_tag(
            server('{"environment_tag":5}')))
        self.assertIsNone(tags.get_environment_tag(server('not json')))

    def test_another_schema_in_the_slot_is_left_alone(self):
        item = server('{"binding":{}}',
                      schema='cdeadmin.mysql-recovery-registration.v1')
        self.assertIsNone(tags.get_environment_tag(item))
        with self.assertRaisesRegex(ValueError, 'extension profile'):
            tags.set_environment_tag(item, 'Production')
        self.assertEqual({'binding': {}}, stored(item))

    def test_a_bad_label_changes_nothing(self):
        item = server('{"environment_tag":"Staging"}')
        with self.assertRaises(ValueError):
            tags.set_environment_tag(item, 'x' * 40)
        self.assertEqual('Staging', tags.get_environment_tag(item))


class OfferedTests(unittest.TestCase):
    def test_the_standard_set_comes_first_then_the_users_own(self):
        offered = tags.offered_tags(['Customer UAT', 'production', 'qa lab',
                                     'customer uat', None, 'x' * 40])
        self.assertEqual(['Production', 'Staging', 'Development', 'Personal',
                          'Analysis', 'Customer UAT', 'qa lab'], offered)

    def test_nothing_in_use_offers_only_the_standard_set(self):
        self.assertEqual(list(tags.STANDARD_TAGS), tags.offered_tags())

    def test_tags_in_use_skips_connections_without_one(self):
        servers = [server('{"environment_tag":"Production"}'), server(),
                   server('{"environment_tag":"qa"}')]
        self.assertEqual(['Production', 'qa'], tags.tags_in_use(servers))


if __name__ == '__main__':
    unittest.main()


class RouteWiringTests(unittest.TestCase):
    """The server node carries the tag and a route sets it (source check)."""

    SERVERS_PY = (WEB / 'pgadmin' / 'browser' / 'server_groups' / 'servers' /
                  '__init__.py').read_text()

    def test_the_node_carries_the_tag(self):
        self.assertIn("'cde_environment_tag': get_environment_tag(server)",
                      self.SERVERS_PY)

    def test_a_route_sets_it_for_the_owner_only(self):
        self.assertIn("'environment_tag': [{'put': 'environment_tag'}]",
                      self.SERVERS_PY)
        body = self.SERVERS_PY.split('def environment_tag(self, gid, sid):')[1]
        body = body.split('def provider_tree(')[0]
        self.assertIn('_is_non_owner(server)', body)
        self.assertIn('set_environment_tag(server, data.get(\'tag\'))', body)
        self.assertIn('db.session.rollback()', body)
