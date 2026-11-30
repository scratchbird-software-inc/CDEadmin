"""Fixture isolation for the offline Firebird browser qualification gate."""

import json
from pathlib import Path
import tempfile
import unittest

from fb_config_fixture import build_config
from tools.cdeadmin_gate_config import config_transaction
from tools.cdeadmin_firebird_offline_profile_ui_gate import prepare_copy


class OfflineProfileFixtureTests(unittest.TestCase):
    def test_only_selected_profile_is_retargeted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fixture.fdb'
            build_config(path, '''
                    CREATE TABLE "user" (id INTEGER, email VARCHAR(200));
                    CREATE TABLE server (id INTEGER, user_id INTEGER,
                        name VARCHAR(200), host VARCHAR(200), port INTEGER,
                        password VARCHAR(200), save_password BOOLEAN);
                    CREATE TABLE cde_endpoint (id INTEGER,
                        legacy_server_id INTEGER, profile_id VARCHAR(100));
                    CREATE TABLE cde_endpoint_route (id INTEGER,
                        endpoint_id INTEGER, priority INTEGER,
                        configuration VARCHAR(2000));
                    CREATE TABLE cde_endpoint_database_target
                        (endpoint_id INTEGER);
                    CREATE TABLE cde_endpoint_runtime_identity
                        (endpoint_id INTEGER, verification_state VARCHAR(50),
                        verified_runtime_family VARCHAR(50),
                        verified_runtime_version VARCHAR(50))
                ''')
            with config_transaction(path) as db:
                db.execute("INSERT INTO \"user\" VALUES (1, 'qa@example.test')")
                db.execute("INSERT INTO \"user\" VALUES (2, 'other@example.test')")
                for number in (1, 2):
                    db.execute('INSERT INTO server VALUES '
                               '(?, ?, ?, ?, ?, ?, ?)',
                               (number, number, 'original', 'remote', 3050,
                                'fixture-secret', True))
                    db.execute('INSERT INTO cde_endpoint VALUES (?, ?, ?)',
                               (number, number, 'firebird-native'))
                    db.execute('INSERT INTO cde_endpoint_route VALUES '
                               '(?, ?, 0, ?)', (number, number, json.dumps({
                                   'host': 'remote',
                                   'database': 'example.fdb'})))
                    db.execute('INSERT INTO cde_endpoint_database_target '
                               'VALUES (?)', (number,))
                    db.execute('INSERT INTO cde_endpoint_runtime_identity '
                               'VALUES (?, ?, ?, ?)',
                               (number, 'verified', 'firebird', '5.0.4'))
            self.assertEqual(prepare_copy(path, 'qa@example.test', 39999),
                             (1, 1))
            with config_transaction(path) as db:
                self.assertEqual(db.execute('SELECT host, password, '
                                            'save_password FROM server '
                                            'WHERE id = 1').fetchone(),
                                 ('127.0.0.1', None, False))
                self.assertEqual(db.execute('SELECT name, host FROM server '
                                            'WHERE id = 2').fetchone(),
                                 ('original', 'remote'))
                self.assertEqual(db.execute('SELECT * FROM '
                                            'cde_endpoint_database_target'
                                            ).fetchall(), [(2,)])
                route = json.loads(db.execute('SELECT configuration FROM '
                                              'cde_endpoint_route WHERE id = 1'
                                              ).fetchone()[0])
                self.assertNotIn('database', route)
                self.assertEqual(route['port'], 39999)
