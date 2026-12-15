"""G3: the PostgreSQL provider-tree parity matrix, as a checked table.

Every node type the inherited tree defines is classified here. A node type
that is added to the inherited tree without a row fails the test, a row that
names a provider kind the descriptors do not have fails it, and the test
pins that the provider tree stays opt-in while any condition for making it the
default (owner plan, 2026-11-08, step 5) is open. Changing the default means
closing every entry in ``DEFAULT_BLOCKERS`` first, in the same commit.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.endpoints import postgresql_tree as tree  # noqa: E402

DESCRIPTORS = WEB / 'pgadmin' / 'cdeadmin' / 'ui_descriptors' / 'postgresql'
BROWSER = WEB / 'pgadmin' / 'browser'

# inherited node type -> ('kind', provider resource kind) | ('container',) |
# ('post_beta', reason)
MATRIX = {
    'aggregate': ('kind', 'aggregate'),
    'cast': ('kind', 'cast'),
    'catalog': ('kind', 'schema'),
    'catalog_object': ('kind', 'table'),
    'catalog_object_column': ('kind', 'column'),
    'check_constraint': ('kind', 'constraint'),
    'collation': ('kind', 'collation'),
    'column': ('kind', 'column'),
    'constraints': ('container',),
    'database': ('kind', 'database'),
    'domain': ('kind', 'domain'),
    'domain_constraints': ('kind', 'constraint'),
    'engine_type': ('container',),
    'event_trigger': ('kind', 'event-trigger'),
    'exclusion_constraint': ('kind', 'constraint'),
    'foreign_data_wrapper': ('kind', 'foreign-data-wrapper'),
    'foreign_key': ('kind', 'constraint'),
    'foreign_server': ('kind', 'foreign-server'),
    'foreign_table': ('kind', 'foreign-table'),
    'foreign_table_column': ('kind', 'column'),
    'fts_configuration': ('kind', 'text-search-configuration'),
    'fts_dictionary': ('kind', 'text-search-dictionary'),
    'fts_parser': ('kind', 'text-search-parser'),
    'fts_template': ('kind', 'text-search-template'),
    'function': ('kind', 'function'),
    'index': ('kind', 'index'),
    'index_constraint': ('kind', 'constraint'),
    'language': ('kind', 'language'),
    'mview': ('kind', 'materialized-view'),
    'operator': ('kind', 'operator'),
    'partition': ('kind', 'partition'),
    'pga_job': ('kind', 'pgagent-job'),
    'pga_jobstep': ('kind', 'pgagent-job'),
    'pga_schedule': ('kind', 'pgagent-job'),
    'primary_key': ('kind', 'constraint'),
    'procedure': ('kind', 'procedure'),
    'publication': ('kind', 'publication'),
    'role': ('kind', 'role'),
    'row_security_policy': ('kind', 'row-policy'),
    'rule': ('kind', 'rule'),
    'schema': ('kind', 'schema'),
    'sequence': ('kind', 'sequence'),
    'subscription': ('kind', 'subscription'),
    'table': ('kind', 'table'),
    'tablespace': ('kind', 'tablespace'),
    'trigger': ('kind', 'trigger'),
    'trigger_function': ('kind', 'function'),
    'type': ('kind', 'type'),
    'unique_constraint': ('kind', 'constraint'),
    'user_mapping': ('kind', 'user-mapping'),
    'view': ('kind', 'view'),
    # replica nodes (pg_stat_replication peers) are read through the
    # server-status kind, not a tree kind of their own
    'replica_nodes': ('kind', 'server-status'),
    # EnterpriseDB Advanced Server and EDB Distributed: post beta (owner,
    # 2026-11-08)
    'compound_trigger': ('post_beta', 'EDB Advanced Server'),
    'dbms_job': ('post_beta', 'EDB Advanced Server'),
    'dbms_job_scheduler': ('post_beta', 'EDB Advanced Server'),
    'dbms_program': ('post_beta', 'EDB Advanced Server'),
    'dbms_schedule': ('post_beta', 'EDB Advanced Server'),
    'directory': ('post_beta', 'EDB Advanced Server'),
    'edbfunc': ('post_beta', 'EDB Advanced Server'),
    'edbproc': ('post_beta', 'EDB Advanced Server'),
    'edbvar': ('post_beta', 'EDB Advanced Server'),
    'package': ('post_beta', 'EDB Advanced Server'),
    'pgd_replication_groups': ('post_beta', 'EDB Distributed'),
    'pgd_replication_servers': ('post_beta', 'EDB Distributed'),
    'resource_group': ('post_beta', 'EDB Advanced Server'),
    'synonym': ('post_beta', 'EDB Advanced Server'),
}

# Conditions still open before the provider tree may become the default.
# Each names the evidence that closes it.
DEFAULT_BLOCKERS = {
    'G4': 'the object dashboard says the endpoint is not connected for a '
          'table in a connected server',
    'G10': 'the debugger was never exercised (no pldbgapi in the demo image)',
    'G14': 'Search Objects found nothing for an existing table; not '
           're-checked',
    'click-through': 'no browser click-through of the provider tree has been '
                     'recorded since the inherited-tree listeners were '
                     'restored (G1)',
    'draft': 'the PostgreSQL security descriptor is still draft; marking it '
             'complete makes the legacy host refuse PostgreSQL '
             'registrations (ui_unification_status.rst)',
}


def inherited_node_types():
    found = set()
    pattern = re.compile(r"node_type\s*=\s*'([a-z_]+)'|"
                         r"NODE_TYPE\s*=\s*'([a-z_]+)'")
    for path in BROWSER.rglob('__init__.py'):
        for match in pattern.finditer(path.read_text(errors='ignore')):
            found.add(match.group(1) or match.group(2))
    return found


def provider_kinds():
    capabilities = json.loads((DESCRIPTORS / 'capabilities.json').read_text())
    return {item['resource_kind'] for item in capabilities['kinds']}


class ParityMatrixTests(unittest.TestCase):
    def test_every_inherited_node_type_is_classified(self):
        unclassified = inherited_node_types() - set(MATRIX)
        self.assertEqual(set(), unclassified,
                         'classify new inherited node types in MATRIX')

    def test_no_row_for_a_node_type_the_inherited_tree_lacks(self):
        self.assertEqual(set(), set(MATRIX) - inherited_node_types())

    def test_every_mapped_kind_exists_in_the_descriptors(self):
        kinds = provider_kinds()
        missing = {node: row[1] for node, row in MATRIX.items()
                   if row[0] == 'kind' and row[1] not in kinds}
        self.assertEqual({}, missing)

    def test_post_beta_rows_name_a_reason(self):
        for node, row in MATRIX.items():
            if row[0] == 'post_beta':
                self.assertTrue(row[1], node)

    def test_the_provider_tree_stays_opt_in_while_blockers_are_open(self):
        self.assertTrue(DEFAULT_BLOCKERS)
        self.assertFalse(tree.provider_tree_enabled(None))

    def test_draft_blocker_matches_the_security_descriptor(self):
        security = json.loads((DESCRIPTORS / 'security.json').read_text())
        self.assertEqual(security.get('status') == 'draft',
                         'draft' in DEFAULT_BLOCKERS)


if __name__ == '__main__':
    unittest.main()
