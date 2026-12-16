"""G-2: the foreign-table operations the inherited node offered (TRUNCATE and
the trigger toggles) compile to the exact statements, with the same gates as
the table kind. Structural only: the live effect needs a server with a
foreign data wrapper that implements TRUNCATE (not run here)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql import maintenance  # noqa: E402

NATIVE = {'schema': 'public', 'name': 'remote_orders'}


class ForeignTableOperationTests(unittest.TestCase):
    def test_truncate_needs_the_typed_name_and_compiles(self):
        with self.assertRaises(Exception):
            maintenance.compile_operation('foreign-table', 'truncate', NATIVE, {})
        plan = maintenance.compile_operation(
            'foreign-table', 'truncate', NATIVE,
            {'confirmation': 'remote_orders', 'restart_identity': True})
        self.assertEqual(
            'TRUNCATE TABLE "public"."remote_orders" RESTART IDENTITY RESTRICT',
            plan['statement'])
        self.assertIn(('foreign-table', 'truncate'), maintenance.CONFIRMED)

    def test_trigger_toggles(self):
        enable = maintenance.compile_operation(
            'foreign-table', 'enable-triggers', NATIVE, {})
        disable = maintenance.compile_operation(
            'foreign-table', 'disable-triggers', NATIVE, {})
        self.assertEqual('ALTER TABLE "public"."remote_orders" ENABLE TRIGGER ALL',
                         enable['statement'])
        self.assertEqual('ALTER TABLE "public"."remote_orders" DISABLE TRIGGER ALL',
                         disable['statement'])
        self.assertIn(('foreign-table', 'disable-triggers'), maintenance.CONFIRMED)

    def test_other_maintenance_stays_refused_for_the_kind(self):
        for operation in ('vacuum', 'reindex', 'cluster', 'count-rows'):
            with self.assertRaises(Exception, msg=operation):
                maintenance.compile_operation(
                    'foreign-table', operation, NATIVE, {})

    def test_descriptors_declare_exactly_the_compiled_operations(self):
        ops = json.loads((ROOT / 'web/pgadmin/cdeadmin/ui_descriptors/'
                          'postgresql/operations.json').read_text())['operations']
        declared = {o['operation_id'] for o in ops
                    if o['resource_kind'] == 'foreign-table'}
        self.assertEqual(
            set(maintenance.MAINTENANCE_OPERATIONS['foreign-table']), declared)


if __name__ == '__main__':
    unittest.main()
