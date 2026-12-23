##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provider navigator and object-editor coverage gate tests."""

from __future__ import annotations

import copy
import unittest

from tools.cdeadmin_provider_object_coverage_gate import (
    audit, provider_catalogs,
)


class ProviderObjectCoverageGateTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalogs = provider_catalogs()

    def test_inventory_is_structurally_complete_and_fail_closed(self):
        result = audit(self.catalogs)
        self.assertEqual(27, result['profile_count'])
        self.assertEqual(36, result['family_slice_count'])
        self.assertEqual(515, result['concept_count'])
        self.assertEqual(
            result['concept_count'],
            result['catalogued_count'] +
            result['external_surface_count'] +
            result['not_applicable_count'],
        )
        self.assertEqual(result['concept_count'], result['declared_count'])
        self.assertEqual(0, result['undeclared_count'])
        self.assertEqual(0, result['blocking_missing_count'])
        self.assertEqual(
            result['native_graphical_operation_count'],
            result['graphical_operation_count'],
        )
        # Includes Firebird embedded and eleven native large-object operations.
        # 2026-10-31: 2405 with every shipped dialect contract passing
        # (CockroachDB 116, YugabyteDB 129). While those two contracts were
        # blocked they offered only the operations outside them (26 and 34).
        # 2026-11-01: 2415 with Dolt's table options, analyze, index rename,
        # role membership, session termination and global variables (eight
        # operations plus inspect on the session and system-variable kinds).
        # 2431 with TiDB's fourteen (table options, analyze, caching, stats
        # locks, index rename and visibility, role membership and default
        # role, account rename, sessions, global variables) plus two inspect.
        # 2434 with Vitess's table comment, index rename and visibility,
        # each confirmed on every shard's primary.
        # 2470 with the PG-wire administration shared by CockroachDB and
        # YugabyteDB: seventeen operations each (truncate, analyze, schema and
        # owner moves, constraint validation, role and user default
        # settings, database, schema and type grants, sessions) plus inspect
        # on their sessions.
        # 2474 with partitions after create: YugabyteDB create, attach and
        # detach, CockroachDB repartition.
        # 2484 with CockroachDB's cluster settings (set, reset, inspect),
        # role and user system privileges, range splits and storage
        # parameters.
        # 2500 with YugabyteDB event triggers, rules, collations and
        # publications (inspect, create, alter, drop each; the dialect
        # contract regenerated from live evidence, 67 -> 79 tasks).
        # 2512 with YugabyteDB aggregates, operators and casts (79 -> 88).
        # 2524 with YugabyteDB foreign servers, user mappings and foreign
        # tables (88 -> 97).
        # 2531 with TiDB row expiry (set, remove), SQL plan bindings
        # (create, enable or disable, drop, inspect) and FLASHBACK TABLE.
        # 2534 with TiDB row-region splits and ADMIN CHECK on tables and
        # indexes (the global index is a field of index create).
        # 2535 with the MySQL index alter (visibility then rename, added
        # 2026-11-05) qualified natively and added to the dialect contract
        # on 2026-11-10; the gate had refused MySQL's 154 tasks meanwhile.
        # Current immutable audit baseline already exposes 2581 operations;
        # this backend stream adds three MySQL diagnostics and embedded
        # Firebird database statistics. Retain all structural/fail-closed gates.
        # 2586 adds the PostgreSQL database's reviewed namespace-guard installer.
        # Five-audit batch adds statistics4, parameter ACL3, default ACL3, CHECKPOINT1.
        # Six native MariaDB server operations: diagnostics3, live plans2, shutdown1.
        # Eleven native host utility operations (MySQL 5 + MariaDB 6) plus
        # Batch 2 & 3 MySQL/MariaDB operations (MySQL 25 + MariaDB 2) plus
        # Batch 5 MariaDB catalog/DDL/temporal/object/plugin operations (+20),
        # plus PostgreSQL parity operations (+13 -> postgresql-native 254, total 2712).
        # 2713 adds DuckDB's native ALTER SEQUENCE (visual_admin.sequence.alter).
        # 2712 again: object privileges are read from each object, so the
        # privilege kind admits only GRANT and REVOKE (Decision 21), 253 for PostgreSQL.
        # 2723 = 2722 + 1 PostgreSQL operation added by G-5 (2026-12-22: cast alter, a comment edit). 2722 = 2712 + 3 PostgreSQL operations added by G-2 (256: the foreign-table truncate and trigger toggles, server registration actions) + 7 Firebird. The Firebird catalog now carries the operations its descriptors declare (database test_restore, attachment
        # inspect/cancel_statement/end_attachment, server-status inspect): +5 network (189) and +2 embedded (184; no attachments).
        self.assertEqual(2723, result['graphical_operation_count'])
        self.assertEqual(
            {'apache-ignite-native': 57, 'cassandra-native': 67, 'clickhouse-native': 84, 'cockroachdb-native': 145, 'dolt-native': 98, 'duckdb-native': 61, 'firebird-embedded': 184, 'firebird-native': 189, 'foundationdb-native': 40, 'immudb-native': 57, 'influxdb-native': 30, 'mariadb-native': 174, 'milvus-native': 54, 'mongodb-native': 74, 'mysql-native': 221, 'neo4j-native': 75, 'opensearch-native': 86, 'opensearch-sql-ppl': 50, 'postgresql-native': 257, 'redis-native': 151, 'sqlite-native': 54, 'tidb-native': 108, 'tikv-native': 56, 'vitess-native': 92, 'xtdb-native': 32, 'yugabytedb-native': 190, 'yugabytedb-ycql': 37},
            {key: value['graphical_interface']['graphical_operation_count']
             for key, value in result['profiles'].items()},
        )
        large_object = next(item for item in self.catalogs['postgresql-native']['descriptor']['objects']
            if item['resource_kind'] == 'large-object')
        self.assertEqual({'inspect', 'create', 'read', 'write', 'truncate', 'alter', 'grant', 'revoke', 'drop',
                          'import-server-file', 'export-server-file'},
            {item['operation_id'] for item in large_object['operations']})
        self.assertTrue(all(item['execution_route'] == 'provider-native' for item in large_object['operations']))
        self.assertEqual(0, result['activation_permission_failure_count'])
        self.assertEqual(0, result['provider_identity_failure_count'])
        self.assertEqual(0, result['shared_semantics_failure_count'])
        self.assertEqual(0, result['support_inference_failure_count'])
        self.assertEqual([], result['failures'])
        self.assertTrue(result['complete'])
        self.assertEqual(
            ['scratchbird'], result['scope']['deferred_engine_ids']
        )
        self.assertEqual(
            'delegated-to-strict-provider-engine-gates',
            result['scope']['live_activation'],
        )

        broken = copy.deepcopy(self.catalogs)
        declaration = broken['neo4j-native']['descriptor'][
            'concept_declarations']['graph']['nodes']
        declaration['status'] = 'unfinished'
        from pgadmin.cdeadmin.visual_admin import enrich_engine_experience
        broken['neo4j-native']['descriptor'] = enrich_engine_experience(
            broken['neo4j-native']['descriptor']
        )
        failed = audit(broken)
        self.assertFalse(failed['complete'])
        self.assertTrue(any(
            value.endswith('graph.nodes:undeclared')
            for value in failed['failures']
        ))

        broken = copy.deepcopy(self.catalogs)
        graphical = broken['neo4j-native']['descriptor'][
            'graphical_interface'
        ]
        graphical['activation_state'] = 'blocked'
        graphical['graphical_operation_count'] -= 1
        graphical['missing_operations'] = [{
            'resource_kind': 'node', 'operation_id': 'update',
        }]
        failed = audit(broken)
        self.assertFalse(failed['complete'])
        self.assertIn(
            'neo4j-native:graphical-form-missing:node.update',
            failed['failures'],
        )

        broken = copy.deepcopy(self.catalogs)
        broken['neo4j-native']['descriptor']['graphical_interface'][
            'shared_engine_semantics_allowed'
        ] = True
        failed = audit(broken)
        self.assertFalse(failed['complete'])
        self.assertIn(
            'neo4j-native:shared-engine-semantics-admitted',
            failed['failures'],
        )

        broken = copy.deepcopy(self.catalogs)
        broken['firebird-native']['granted_permissions'].remove(
            'maintenance_admin'
        )
        failed = audit(broken)
        self.assertFalse(failed['complete'])
        self.assertGreater(
            failed['activation_permission_failure_count'], 0
        )
        self.assertTrue(any(
            value.startswith(
                'firebird-native:operation-permission-unadmitted:'
                'database.repair_database:maintenance_admin'
            )
            for value in failed['failures']
        ))

    def test_inventory_preserves_specialized_provider_families(self):
        result = audit(self.catalogs)

        def families(profile_id):
            return {
                item['family_id']
                for item in result['profiles'][profile_id]['concepts']
            }
        self.assertIn('columnar', families('clickhouse-native'))
        self.assertIn('time_series', families('influxdb-native'))
        self.assertIn('vector', families('milvus-native'))
        self.assertIn('wide_column', families('cassandra-native'))
        self.assertIn('graph', families('neo4j-native'))
        self.assertIn('search', families('opensearch-native'))
        self.assertEqual(
            {'wide_column'}, families('yugabytedb-ycql')
        )
        self.assertEqual(
            {'relational'}, families('yugabytedb-native')
        )

    def test_every_shipped_dialect_contract_passes(self):
        """A contract that misses an executable task blocks all its work.

        Live, 2026-10-31: CockroachDB, YugabyteDB, Vitess and Dolt gained
        operations their dialect contracts did not list, so each refused
        every contract-planned operation; only the graphical count showed it.
        """
        import importlib
        import json
        from tools import cdeadmin_provider_object_coverage_gate as gate
        absent = set()
        for relative_path, module_name in gate.BUILTIN_PACKAGES:
            manifest = json.loads(
                (gate.PROVIDER_ROOT / relative_path).read_text())
            identity = manifest['identity']
            if identity['profile_id'] == 'postgresql-native':
                continue  # preserved native surface, no generated contract
            provider = importlib.import_module(module_name).create_provider(
                gate._context(identity, manifest),
                gate._InventoryPermissions())
            dialect = provider.engine_contract_descriptor()['dialect']
            with self.subTest(profile=identity['profile_id']):
                if dialect.get('reason') == (
                        'provider_exact_dialect_contract_absent'):
                    absent.add(identity['profile_id'])
                else:
                    self.assertEqual('passed', dialect['state'],
                                     dialect.get('reason'))
        # Profiles without a generated contract; adding one must pass above.
        self.assertEqual({
            'apache-ignite-native', 'clickhouse-native', 'foundationdb-native',
            'influxdb-native', 'milvus-native', 'mongodb-native',
            'neo4j-native', 'opensearch-native', 'opensearch-sql-ppl',
            'redis-native', 'tikv-native', 'xtdb-native',
        }, absent)

    def test_metric_tables_are_graphically_reachable(self):
        # XTDB lists its xt.metrics_* tables as metric resources; the
        # portfolio catalog had no metric object for it (2026-11-01).
        for profile_id in ('mysql-native', 'mariadb-native', 'xtdb-native'):
            objects = {
                item['resource_kind']: item
                for item in self.catalogs[profile_id]['descriptor']['objects']
            }
            self.assertIn('metric', objects)
            self.assertEqual(
                ['inspect'],
                [
                    operation['operation_id']
                    for operation in objects['metric']['operations']
                ],
            )


if __name__ == '__main__':
    unittest.main()
