#!/usr/bin/env python3
##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Build the DuckDB activation contract for one reference version from exact evidence.

The live evidence is the unactivated dialect-qualification run of ``cdeadmin_relational_provider_live_verify.py``. The object-comment and
extension-update tasks are qualified by their own gates (``cdeadmin_duckdb_metadata_qualification.py`` and
``cdeadmin_duckdb_extensions_qualification.py``); pass their proofs with ``--comment-evidence`` and ``--extension-evidence`` and they supply
those tasks under their own proof ids. A task no evidence covers fails the build.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.providers.duckdb.provider import (  # noqa: E402
    ADMINISTRATION,
)


REFERENCE_VERSION = '1.5.2'
COMMENT_KINDS = ('table', 'column', 'index', 'view', 'sequence', 'type', 'macro')


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _evidence(
        evidence_id, evidence_kind, authority, artifact, digest,
        format_name, license_id):
    return {
        'evidence_id': evidence_id,
        'evidence_kind': evidence_kind,
        'authority': authority,
        'artifact': artifact,
        'sha256': digest,
        'format': format_name,
        'license_id': license_id,
    }


def _live_templates(live, version, expected):
    evidence = live['object_experience_evidence'][
        'dialect_task_evidence'
    ]
    templates = {}
    for task_id in sorted(evidence):
        if task_id not in expected:
            raise RuntimeError(
                f'DuckDB live evidence has an unknown task: {task_id}')
        preview = evidence[task_id]['command_preview']
        statements = preview['statements']
        if not statements or evidence[task_id]['live_execution'] != 'passed':
            raise RuntimeError(f'DuckDB task evidence is invalid: {task_id}')
        parameter_count = sum(
            item['parameter_count'] for item in statements
        )
        templates[task_id] = {
            'task_id': task_id,
            'source': '\n;\n'.join(item['source'] for item in statements),
            'source_format': 'ordered_native_statements',
            'statements': [item['source'] for item in statements],
            'required_bindings': [
                f'parameter_{position}'
                for position in range(1, parameter_count + 1)
            ],
            'binding_style': 'positional_question_mark',
            'proof_ids': [
                f'duckdb-{version}-task-parser-acceptance',
                f'duckdb-{version}-task-live-execution',
            ],
        }
    return templates


def _comment_templates(proof, version):
    """One template per commented object kind: the clearing (IS NULL) statement the native gate executed for the kind's first case."""
    if proof.get('complete') is not True or (
            proof.get('native_version') != version):
        raise RuntimeError(
            'DuckDB comment evidence is not admissible for this version')
    templates = {}
    for case in proof['cases']:
        kind = case['kind']
        task_id = f'visual_admin.{kind}.comment'
        if task_id in templates or kind not in COMMENT_KINDS:
            continue
        templates[task_id] = {
            'task_id': task_id, 'source': case['source'],
            'source_format': 'ordered_native_statements',
            'statements': [case['source']], 'required_bindings': [],
            'binding_style': 'positional_question_mark',
            'proof_ids': [
                f'duckdb-{version}-native-comment-parser',
                f'duckdb-{version}-native-comment-execution',
            ],
        }
    return templates


def _extension_templates(proof, version):
    if proof.get('complete') is not True or (
            proof.get('native_version') != version):
        raise RuntimeError(
            'DuckDB extension-update evidence is not admissible for this '
            'version')
    return {
        task_id: {
            'task_id': task_id, 'source': source,
            'source_format': 'ordered_native_statements',
            'statements': [source], 'required_bindings': [],
            'binding_style': 'qmark',
            'proof_ids': [
                f'duckdb-{version}-extension-update-parser',
                f'duckdb-{version}-extension-update-execution',
            ],
        }
        for task_id, source in proof['task_sources'].items()
    }


def _task_templates(live, version, comment_proof=None, extension_proof=None):
    expected = set(ADMINISTRATION.dialect_task_ids())
    templates = _live_templates(live, version, expected)
    supplements = (
        _comment_templates(comment_proof, version) if comment_proof else {},
        _extension_templates(extension_proof, version)
        if extension_proof else {},
    )
    for supplement in supplements:
        for task_id, template in supplement.items():
            if task_id not in expected:
                raise RuntimeError(
                    f'DuckDB supplementary evidence has an unknown task: '
                    f'{task_id}')
            if task_id in templates:
                raise RuntimeError(
                    f'DuckDB task has two evidence sources: {task_id}')
            templates[task_id] = template
    if set(templates) != expected:
        raise RuntimeError(
            'DuckDB evidence does not exactly cover dialect tasks; missing: '
            + ', '.join(sorted(expected - set(templates)))
        )
    return [templates[task_id] for task_id in sorted(templates)]


def _contract_inventories(inventory, version):
    result = {}
    runtime_categories = {
        'lexical_rules', 'data_types', 'functions', 'operators',
        'session_settings',
    }
    for name, records in inventory['inventories'].items():
        proof_ids = (
            [f'duckdb-{version}-runtime-catalog']
            if name in runtime_categories else
            [f'duckdb-{version}-source-grammar']
        )
        result[name] = [
            {**copy.deepcopy(record), 'proof_ids': proof_ids}
            for record in records
        ]
    return result


def generate(inventory_path, live_path, driver_path, version=REFERENCE_VERSION,
             comment_path=None, extension_path=None):
    inventory = json.loads(inventory_path.read_text(encoding='utf-8'))
    live = json.loads(live_path.read_text(encoding='utf-8'))
    if inventory.get('inventory_id') != (
            f'duckdb.dialect-inventory.{version}.v1'):
        raise RuntimeError('DuckDB dialect inventory identity is invalid')
    completeness = inventory.get('completeness', {})
    inventories = _contract_inventories(inventory, version)
    if (
            completeness.get('runtime_version') != version or
            completeness.get('runtime_catalogs_exhausted') is not True or
            completeness.get('grammar_files_exhausted') is not True or
            completeness.get('inventory_counts') != {
                name: len(records) for name, records in inventories.items()
            }):
        raise RuntimeError('DuckDB dialect inventory is incomplete')
    comment_proof = json.loads(
        comment_path.read_text(encoding='utf-8')) if comment_path else None
    extension_proof = json.loads(
        extension_path.read_text(encoding='utf-8')) if extension_path else None
    templates = _task_templates(live, version, comment_proof, extension_proof)
    # The runtime that ran the evidence must be the reference version; the
    # provider profile's own exact_version may name another version until
    # the reference is flipped, so it is recorded, not required.  The live
    # run reports itself not ready exactly when tasks qualified by their own
    # gates are missing from it; _task_templates has just proved those are
    # covered, so nothing else may be wrong with the run.
    supplied = {
        item['task_id'] for item in templates
        if not item['proof_ids'][0].endswith('task-parser-acceptance')
    }
    if (
            live.get('observed_runtime_version') != version or
            live.get('error_type') is not None or
            live.get('object_experience_evidence', {}).get(
                'operation_failures') or
            not set(live.get('missing_dialect_task_ids')) <= supplied or
            (live.get('dialect_qualification_ready') is not True and
             not live.get('missing_dialect_task_ids')) or
            live.get('credential_values_exported') is not False):
        raise RuntimeError('DuckDB dialect live evidence is not admissible')
    inventory_digest = _sha256(inventory_path)
    live_digest = _sha256(live_path)
    source_digest = inventory['source_evidence']['archive_sha256']
    proof_records = [
        _evidence(
            f'duckdb-{version}-source-grammar', 'grammar',
            'DuckDB Foundation',
            inventory['source_evidence']['archive'], source_digest,
            f'DuckDB {version} source archive', 'MIT',
        ),
        _evidence(
            f'duckdb-{version}-runtime-catalog', 'catalog',
            f'DuckDB {version} runtime', inventory_path.name,
            inventory_digest, 'cdeadmin.engine-dialect-inventory.v1',
            'PostgreSQL',
        ),
        _evidence(
            f'duckdb-{version}-task-parser-acceptance', 'parser_acceptance',
            f'DuckDB {version} runtime', live_path.name, live_digest,
            'cdeadmin.relational-provider-live-verification.v1',
            'PostgreSQL',
        ),
        _evidence(
            f'duckdb-{version}-task-live-execution', 'live_execution',
            f'DuckDB {version} runtime', live_path.name, live_digest,
            'cdeadmin.relational-provider-live-verification.v1',
            'PostgreSQL',
        ),
        _evidence(
            f'duckdb-python-{version}', 'driver', 'DuckDB Foundation',
            driver_path.name, _sha256(driver_path),
            'CPython extension module', 'MIT',
        ),
    ]
    live_evidence_ids = [f'duckdb-{version}-task-live-execution']
    if comment_path:
        digest = _sha256(comment_path)
        for evidence_id, kind in (
                (f'duckdb-{version}-native-comment-parser',
                 'parser_acceptance'),
                (f'duckdb-{version}-native-comment-execution',
                 'live_execution')):
            proof_records.append(_evidence(
                evidence_id, kind, f'DuckDB {version} runtime',
                comment_path.name, digest,
                'native DuckDB object-comment qualification JSON',
                'PostgreSQL',
            ))
        live_evidence_ids.append(f'duckdb-{version}-native-comment-execution')
    if extension_path:
        digest = _sha256(extension_path)
        for evidence_id, kind in (
                (f'duckdb-{version}-extension-update-parser',
                 'parser_acceptance'),
                (f'duckdb-{version}-extension-update-execution',
                 'live_execution')):
            proof_records.append(_evidence(
                evidence_id, kind,
                f'Native DuckDB {version} and signed httpfs repository '
                f'extension', extension_path.name, digest,
                'native DuckDB extension-update qualification JSON',
                'PostgreSQL',
            ))
    task_ids = [item['task_id'] for item in templates]
    return {
        'schema': 'cdeadmin.engine-dialect.v2',
        'contract_id': f'duckdb.dialect.{version}.v1',
        'provider_id': 'org.cdeadmin.duckdb',
        'profile_id': 'duckdb-native',
        'engine_id': 'duckdb',
        'interface_id': 'duckdb-native',
        'reference_version': version,
        'language_profiles': ['duckdb-sql'],
        'grammar_evidence': {
            key: value for key, value in proof_records[0].items()
            if key not in {'evidence_id', 'evidence_kind'}
        },
        'proof_records': proof_records,
        'inventories': inventories,
        'complete_grammar_inventory': {
            'artifact': inventory_path.name,
            'sha256': inventory_digest,
            **completeness,
        },
        'syntax_decisions': {
            'identifier_quoting': {
                'syntax': 'double_quote_with_doubled_quote_escape',
                'proof_ids': [f'duckdb-{version}-source-grammar'],
            },
            'string_literals': {
                'syntax': 'single_quote_with_doubled_quote_escape',
                'proof_ids': [f'duckdb-{version}-source-grammar'],
            },
            'parameter_binding': {
                'syntax': 'positional_question_mark',
                'proof_ids': [f'duckdb-python-{version}'],
            },
            'transaction_control': {
                'syntax': 'BEGIN TRANSACTION; COMMIT; ROLLBACK',
                'proof_ids': [f'duckdb-{version}-source-grammar'],
            },
            'pagination': {
                'syntax': 'LIMIT and OFFSET clauses',
                'proof_ids': [f'duckdb-{version}-source-grammar'],
            },
            'explain': {
                'syntax': 'EXPLAIN and EXPLAIN ANALYZE statements',
                'proof_ids': [f'duckdb-{version}-source-grammar'],
            },
            'cancellation': {
                'syntax': 'DuckDBPyConnection interrupt API',
                'proof_ids': [f'duckdb-python-{version}'],
            },
        },
        'task_templates': templates,
        'coverage': {
            'scope': 'cdeadmin_generated_tasks',
            'language_acceptance_authority': 'engine_parser',
            'authoritative_inventory_counts': {
                name: len(records) for name, records in inventories.items()
            },
            'authoritative_task_ids': task_ids,
            'authoritative_task_count': len(task_ids),
            'implemented_task_count': len(task_ids),
        },
        'live_evidence_ids': live_evidence_ids,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--live-evidence', type=Path, required=True)
    parser.add_argument('--comment-evidence', type=Path)
    parser.add_argument('--extension-evidence', type=Path)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference-version', default=REFERENCE_VERSION)
    options = parser.parse_args()
    document = generate(
        options.inventory.resolve(), options.live_evidence.resolve(),
        options.driver.resolve(), options.reference_version,
        options.comment_evidence.resolve()
        if options.comment_evidence else None,
        options.extension_evidence.resolve()
        if options.extension_evidence else None,
    )
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(
        json.dumps(document, indent=2, sort_keys=True) + '\n',
        encoding='utf-8',
    )
    print(json.dumps({
        'task_count': len(document['task_templates']),
        'inventory_counts': document['coverage'][
            'authoritative_inventory_counts'
        ],
    }, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
