"""G-2: every inherited keyboard shortcut has a recorded decision in the shared key table.

The inherited app registers 57 shortcut preferences (browser, code editor, query tool, debugger). They assumed one engine
and the legacy forms. ``ui_descriptors/keybindings.json`` records, for each one, the command it becomes in the multi-engine
shell, the scope it works in and whether it is active, handled by a surface or still planned (owner direction 2026-12-25).
A new inherited shortcut without a decision fails; so does a decision about a key that no longer exists.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(ROOT / 'tools'))
PGADMIN = WEB / 'pgadmin'
TABLE = PGADMIN / 'cdeadmin' / 'ui_descriptors' / 'keybindings.json'

SOURCES = {
    'browser': PGADMIN / 'browser' / 'register_browser_preferences.py',
    'editor': PGADMIN / 'browser' / 'register_editor_preferences.py',
    'debugger': PGADMIN / 'tools' / 'debugger' / '__init__.py',
    'sqleditor': PGADMIN / 'tools' / 'sqleditor' / 'utils' / 'query_tool_preferences.py',
}
PATTERN = re.compile(
    r"register\(\s*'keyboard_shortcuts',\s*'([a-z_0-9]+)',\s*gettext\(\s*'[^']+'\s*\),\s*'keyboardshortcut',", re.S)


def inherited():
    found = set()
    for module, path in SOURCES.items():
        for name in PATTERN.findall(path.read_text(encoding='utf-8')):
            found.add(f'{module}.{name}')
    return found


class KeyboardShortcutParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = json.loads(TABLE.read_text(encoding='utf-8'))
        cls.inherited = inherited()

    def decided(self):
        ids = {i for b in self.table['bindings'] for i in b['inherited']}
        return ids | {r['inherited'] for r in self.table['retired']}

    def test_the_inventory_is_complete(self):
        self.assertEqual(len(self.inherited), 57, sorted(self.inherited))

    def test_every_inherited_shortcut_has_a_decision(self):
        self.assertEqual(sorted(self.inherited - self.decided()), [])

    def test_no_decision_names_a_shortcut_that_does_not_exist(self):
        self.assertEqual(sorted(self.decided() - self.inherited), [])

    def test_an_inherited_shortcut_is_decided_once(self):
        listed = [i for b in self.table['bindings'] for i in b['inherited']] + [r['inherited'] for r in self.table['retired']]
        self.assertEqual(sorted(i for i in set(listed) if listed.count(i) > 1), [])

    def test_the_table_passes_the_descriptor_validator(self):
        import validate_ui_descriptors as v
        self.assertEqual(v.validate_keybindings(), [])

    def test_a_label_naming_an_engine_is_refused(self):
        import validate_ui_descriptors as v
        doc = json.loads(TABLE.read_text(encoding='utf-8'))
        doc['bindings'][0]['label'] = 'Focus the PostgreSQL tree'
        self.assertTrue(any('names an engine' in e for e in v.validate_keybindings(doc=doc)))

    def test_two_bindings_may_not_share_a_key_in_one_scope(self):
        import validate_ui_descriptors as v
        doc = json.loads(TABLE.read_text(encoding='utf-8'))
        doc['bindings'][1]['key'] = doc['bindings'][0]['key']
        doc['bindings'][1]['scope'] = doc['bindings'][0]['scope']
        self.assertTrue(any('already' in e for e in v.validate_keybindings(doc=doc)))

    def test_a_tree_role_target_needs_suffixes(self):
        import validate_ui_descriptors as v
        doc = json.loads(TABLE.read_text(encoding='utf-8'))
        for b in doc['bindings']:
            if b['target']['kind'] == 'tree_role':
                del b['target']['suffixes']
                break
        self.assertTrue(v.validate_keybindings(doc=doc))

    def test_the_service_serves_the_table(self):
        from pgadmin.cdeadmin.ui_descriptors import UIDescriptorService
        self.assertEqual(UIDescriptorService().keybindings()['schema'], 'cdeadmin.keybindings.v1')


if __name__ == '__main__':
    unittest.main()
