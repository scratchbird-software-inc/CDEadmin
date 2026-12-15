"""G15: Browse data on a provider-tree table crashed with ``KeyError: 0``.

The inherited driver hands the provider a connection whose cursors return dict
rows; RowPage indexes rows by position. Run against a connection set up that
way (the demo PostgreSQL, skipped when it is not running)."""
import socket
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from pgadmin.cdeadmin.providers.postgresql.row_page import RowPage  # noqa: E402


def demo_up():
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(('127.0.0.1', 55432)) == 0


@unittest.skipUnless(demo_up(), 'demo PostgreSQL is not running')
class RowPageDictRowTests(unittest.TestCase):
    def test_a_dict_row_connection_still_pages_a_table(self):
        connection = psycopg.connect(
            host='127.0.0.1', port=55432, user='cdeadmin_demo',
            password='CDEadminDemo-2026!', dbname='cdeadmin_demo',
            row_factory=dict_row)
        try:
            with connection.cursor() as probe:
                probe.execute("SELECT 'service.customers'::regclass::oid AS o")
                oid = probe.fetchone()['o']
            # The inherited driver's cursor class, as the provider receives it.
            from pgadmin.utils.driver.psycopg3.cursor import DictCursor
            connection.cursor_factory = DictCursor
            page = RowPage(connection, oid, 'g15token', 50)
            self.assertEqual(
                ['customer_id'], [c['name'] for c in page.columns][:1])
            self.assertGreaterEqual(len(page.columns), 2)
            page.cursor.close()
        finally:
            connection.close()


if __name__ == '__main__':
    unittest.main()
