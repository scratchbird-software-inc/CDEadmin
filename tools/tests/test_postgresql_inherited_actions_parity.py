"""G-2: every inherited menu action has a recorded provider equivalent.

The inherited tree registers its menu items with ``name`` + ``node`` +
``label`` blocks. Each one is classified here: matched by label to a provider
operation or tool, mapped explicitly to a provider operation, form field or
shell action, owned by another engine's tree, post beta (EDB), or an open gap.
A new inherited action without a classification fails; an open gap must be
fixed, or owner-accepted, before the inherited tree is removed (G-2).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
sys.path.insert(0, str(WEB))
BROWSER = WEB / 'pgadmin' / 'browser'
DESC = WEB / 'pgadmin' / 'cdeadmin' / 'ui_descriptors' / 'postgresql'

PATTERN = re.compile(
    r"name:\s*'([a-z_0-9]+)',\s*node:\s*'([a-z_]+)'[^{}]*?"
    r"(?:label:\s*gettext\('([^']+)'\))", re.S)

# (node, action) -> ('op', kind, operation title) | ('field', kind, field id)
# | ('shell', where) | ('other_engine', reason) | ('post_beta', reason)
# | ('gap', what is missing)
EXPLICIT = {
    ('check_constraint', 'validate_check_constraint'): ('field', 'constraint', 'validate'),
    ('foreign_key', 'validate_foreign_key'): ('field', 'constraint', 'validate'),
    ('database', 'connect_database'): ('shell', 'provider tree connects on open'),
    ('database', 'disconnect_database'): ('shell', 'provider tree disconnect'),
    ('database', 'delete_database_force'): ('code', 'providers/postgresql/databases.py', "field('force'"),
    ('foreign_table', 'disable_all_triggers'): ('gap', 'foreign-table has no trigger toggle operation'),
    ('foreign_table', 'enable_all_triggers'): ('gap', 'foreign-table has no trigger toggle operation'),
    ('foreign_table', 'truncate_foreign_table_cascade'): ('gap', 'PostgreSQL has no TRUNCATE for foreign tables here; confirm inherited behaviour'),
    ('foreign_table', 'truncate_foreign_table_identity'): ('gap', 'same as truncate cascade'),
    ('mview', 'refresh_mview_data'): ('op', 'materialized-view', 'Refresh data'),
    ('mview', 'refresh_mview_nodata'): ('op', 'materialized-view', 'Refresh data'),
    ('partition', 'detach_partition'): ('op', 'table', 'Detach partition'),
    ('partition', 'detach_partition_concurrently'): ('op', 'table', 'Detach partition'),
    ('partition', 'detach_partition_finalize'): ('op', 'table', 'Detach partition'),
    ('partition', 'disable_all_triggers'): ('op', 'table', 'Disable all triggers'),
    ('partition', 'enable_all_triggers'): ('op', 'table', 'Enable all triggers'),
    ('partition', 'truncate_table_cascade'): ('op', 'table', 'Truncate'),
    ('table', 'disable_all_triggers'): ('op', 'table', 'Disable all triggers'),
    ('table', 'enable_all_triggers'): ('op', 'table', 'Enable all triggers'),
    ('table', 'truncate_table_cascade'): ('op', 'table', 'Truncate'),
    ('table', 'truncate_table_identity'): ('op', 'table', 'Truncate'),
    ('role', 'reassign_role'): ('op', 'role', 'Reassign owned objects'),
    ('rule', 'disable_rule'): ('field', 'rule', 'is_enable_rule'),
    ('rule', 'enable_rule'): ('field', 'rule', 'is_enable_rule'),
    ('trigger', 'disable_trigger'): ('field', 'trigger', 'enabled'),
    ('trigger', 'enable_trigger'): ('field', 'trigger', 'enabled'),
    ('server', 'connect_server'): ('shell', 'registration connect'),
    ('server', 'disconnect_server'): ('shell', 'ProviderContextMenu disconnect_server'),
    ('server', 'clear_saved_password'): ('shell', 'ProviderContextMenu clear_saved_password'),
    ('server', 'clear_sshtunnel_password'): ('gap', 'no provider-tree menu entry'),
    ('server', 'change_password'): ('gap', 'no provider-tree menu entry'),
    ('server', 'copy_server'): ('gap', 'no provider-tree menu entry'),
    ('server', 'restore_point'): ('op', 'server', 'Create restore point'),
    ('server', 'wal_replay_pause'): ('op', 'server', 'Pause WAL replay'),
    ('server', 'wal_replay_resume'): ('op', 'server', 'Resume WAL replay'),
    ('server', 'use_inherited_tree'): ('shell', 'per-server opt-in; removed with the inherited tree'),
    ('server', 'use_provider_tree'): ('shell', 'per-server opt-in; removed with the inherited tree'),
    ('server', 'browse_cde_endpoint'): ('shell', 'provider tree is the browse path'),
    ('server', 'verify_cde_endpoint'): ('shell', 'ProviderContextMenu verify_cde_endpoint'),
    ('server', 'manage_cde_databases'): ('shell', 'register_engine_server / create database'),
    ('server', 'open_cde_data_studio'): ('shell', 'application launcher'),
    ('server', 'open_cde_semantic_studio'): ('shell', 'application launcher'),
    ('server_group', 'disconnect_all_servers'): ('shell', 'shell session menu'),
    ('server_group', 'manage_database_engines_on_server_group'): ('shell', 'Database Engines (On / Off) application menu'),
}
# the inherited tree also carries other engines' items on its server and
# database nodes; they belong to those engines' trees
OTHER_ENGINE = re.compile(r'^(mysql|mariadb)_')
POST_BETA_NODES = {
    'compound_trigger', 'dbms_job', 'dbms_program', 'dbms_schedule',
    'dbms_job_scheduler', 'directory', 'edbfunc', 'edbproc', 'edbvar',
    'package', 'resource_group', 'synonym', 'pgd_replication_groups',
    'pgd_replication_servers'}


def inherited_actions():
    found = set()
    for path in BROWSER.rglob('*.js'):
        for m in PATTERN.finditer(path.read_text(errors='ignore')):
            found.add((m.group(2), m.group(1), m.group(3)))
    return found


def provider_titles():
    ops = json.loads((DESC / 'operations.json').read_text())
    ops = ops.get('operations', ops)
    tools = json.loads((DESC / 'tools.json').read_text())['tools']
    return ({o['title'].lower() for o in ops} |
            {(t.get('label') or '').lower() for t in tools})


def form_fields(kind):
    ids = set()

    def walk(o):
        if isinstance(o, dict):
            for key in ('field_id', 'id'):
                if isinstance(o.get(key), str):
                    ids.add(o[key])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads((DESC / 'forms' / f'{kind}.form.json').read_text()))
    return ids


def classify(node, name, label, titles):
    if node in POST_BETA_NODES:
        return 'post_beta'
    if (node, name) in EXPLICIT:
        return EXPLICIT[(node, name)][0]
    if OTHER_ENGINE.match(name):
        return 'other_engine'
    if name.startswith(('create_', 'new_')) and label.endswith('...'):
        return 'create'
    if name.startswith('postgresql_'):
        return 'tool'
    if label.lower() in titles:
        return 'label'
    return None


class InheritedActionParityTests(unittest.TestCase):
    def test_every_inherited_action_is_classified(self):
        titles = provider_titles()
        unclassified = sorted(
            (n, a, l) for n, a, l in inherited_actions()
            if classify(n, a, l, titles) is None)
        self.assertEqual([], unclassified,
                         'classify new inherited actions in EXPLICIT')

    def test_explicit_rows_name_something_that_exists(self):
        ops = json.loads((DESC / 'operations.json').read_text())
        ops = ops.get('operations', ops)
        have = {(o['resource_kind'], o['title']) for o in ops}
        inherited = {(n, a) for n, a, _ in inherited_actions()}
        for key, row in EXPLICIT.items():
            self.assertIn(key, inherited, f'stale row {key}')
            if row[0] == 'op':
                self.assertIn((row[1], row[2]), have, key)
            elif row[0] == 'code':
                source = (WEB / 'pgadmin' / 'cdeadmin' / row[1]).read_text()
                self.assertIn(row[2], source, key)
            elif row[0] == 'field':
                self.assertIn(row[2], form_fields(row[1]), key)

    def test_open_gaps_are_the_recorded_ones(self):
        gaps = sorted(k for k, v in EXPLICIT.items() if v[0] == 'gap')
        self.assertEqual([
            ('foreign_table', 'disable_all_triggers'),
            ('foreign_table', 'enable_all_triggers'),
            ('foreign_table', 'truncate_foreign_table_cascade'),
            ('foreign_table', 'truncate_foreign_table_identity'),
            ('server', 'change_password'),
            ('server', 'clear_sshtunnel_password'),
            ('server', 'copy_server')], gaps,
            'fix a gap or have the owner accept it, then update this list')


if __name__ == '__main__':
    unittest.main()
