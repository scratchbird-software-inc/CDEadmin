"""Each tracked DuckDB version has its own dialect and metrics contract, internally consistent with its own inventories and evidence.

DuckDB 2.0.1 is qualified against ``versions.TRACKED`` (owner direction, 11 December 2026): the 1.5.2 contracts are kept unchanged, and a
2.0.1 set is built beside them. These tests are structural: they prove a contract names its own version, agrees with its inventory by
identity, hash and count, and (when the evidence directory exists on this machine) that every artifact hash it records still matches. They do
not re-run the live qualification.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import duckdb
import pytest

from pgadmin.cdeadmin.providers.duckdb import versions
from pgadmin.cdeadmin.providers.duckdb.provider import ADMINISTRATION

ROOT = Path(__file__).resolve().parents[2]
PROVIDER = ROOT / 'web/pgadmin/cdeadmin/providers/duckdb'
WORK = Path('/home/dcalford/SandBox/temp-workarea')
#: Per version: the directory holding summary.json (``duckdb-qualification/<file>`` artifacts resolve against its parent) and the source archive.
EVIDENCE = {
    '1.5.2': {
        'qualification': Path('/home/dcalford/Sandbox/codex-work-area/cdeadmin-six-engine-implementation/duckdb-qualification'),
        'archive': Path('/home/dcalford/Sandbox/donor_release_acquisition/duckdb/1.5.2/source-archive/duckdb-1.5.2.tar.gz'),
    },
    '2.0.1': {
        'qualification': WORK / 'duckdb-qualification-2.0.1/duckdb-qualification',
        'archive': WORK / 'duckdb-2.0.1-source/duckdb-2.0.1.tar.gz',
    },
}
VERSIONS = ('1.5.2', '2.0.1')
EXPECTED_PROOFS = {
    'source-grammar', 'runtime-catalog', 'task-parser-acceptance', 'task-live-execution',
    'native-comment-parser', 'native-comment-execution', 'extension-update-parser', 'extension-update-execution',
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(name: str):
    return json.loads((PROVIDER / name).read_text(encoding='utf-8'))


def _slug(version: str) -> str:
    return version.replace('.', '_')


def test_every_tracked_version_has_a_contract_set():
    # versions.TRACKED may only name versions whose contracts exist beside the code.
    assert set(versions.TRACKED) <= set(VERSIONS), versions.TRACKED
    for version in versions.TRACKED:
        for pattern in ('duckdb_dialect_{}.json', 'duckdb_dialect_inventory_{}.json', 'duckdb_metrics_{}.json',
                        'duckdb_metrics_inventory_{}.json'):
            assert (PROVIDER / pattern.format(_slug(version))).is_file(), (version, pattern)


@pytest.mark.parametrize('version', VERSIONS)
def test_dialect_contract_agrees_with_its_inventory(version):
    contract = _load(f'duckdb_dialect_{_slug(version)}.json')
    inventory_name = f'duckdb_dialect_inventory_{_slug(version)}.json'
    inventory = _load(inventory_name)
    assert contract['contract_id'] == f'duckdb.dialect.{version}.v1'
    assert contract['reference_version'] == version
    assert inventory['inventory_id'] == f'duckdb.dialect-inventory.{version}.v1'
    assert inventory['reference_version'] == version
    assert inventory['completeness']['runtime_version'] == version
    complete = contract['complete_grammar_inventory']
    assert complete['artifact'] == inventory_name
    assert complete['sha256'] == _sha256(PROVIDER / inventory_name)
    counts = {name: len(records) for name, records in inventory['inventories'].items()}
    assert complete['inventory_counts'] == counts
    assert contract['coverage']['authoritative_inventory_counts'] == counts
    assert {name: len(records) for name, records in contract['inventories'].items()} == counts
    # The grammar evidence is the source archive the inventory records.
    assert contract['grammar_evidence']['artifact'] == inventory['source_evidence']['archive']
    assert contract['grammar_evidence']['sha256'] == inventory['source_evidence']['archive_sha256']
    assert complete['runtime_catalogs_exhausted'] is True and complete['grammar_files_exhausted'] is True


@pytest.mark.parametrize('version', VERSIONS)
def test_dialect_contract_proof_records_and_tasks_are_closed(version):
    contract = _load(f'duckdb_dialect_{_slug(version)}.json')
    records = {item['evidence_id']: item for item in contract['proof_records'] if 'evidence_id' in item}
    assert {key.replace(f'duckdb-{version}-', '') for key in records if key.startswith(f'duckdb-{version}-')} >= EXPECTED_PROOFS
    assert f'duckdb-python-{version}' in records
    assert all(key.endswith(f'-{version}') or f'-{version}-' in key for key in records), sorted(records)
    for item in contract['task_templates']:
        assert set(item['proof_ids']) <= set(records), item['task_id']
    for evidence_id in contract['live_evidence_ids']:
        assert evidence_id in records
    for items in contract['inventories'].values():
        for record in items:
            assert set(record['proof_ids']) <= set(records)
    task_ids = [item['task_id'] for item in contract['task_templates']]
    assert task_ids == sorted(task_ids)
    assert set(task_ids) == set(ADMINISTRATION.dialect_task_ids())
    assert contract['coverage']['authoritative_task_ids'] == task_ids
    assert contract['coverage']['authoritative_task_count'] == len(task_ids)


@pytest.mark.parametrize('version', VERSIONS)
def test_metrics_contract_agrees_with_its_inventory(version):
    contract = _load(f'duckdb_metrics_{_slug(version)}.json')
    inventory_name = f'duckdb_metrics_inventory_{_slug(version)}.json'
    inventory = _load(inventory_name)
    assert contract['contract_id'] == f'duckdb.metrics.{version}.v1'
    assert contract['reference_version'] == version
    assert inventory['inventory_id'] == f'duckdb.metrics-inventory.{version}.v1'
    assert inventory['reference_version'] == version
    assert inventory['completeness']['runtime_version'] == version
    assert contract['catalog_evidence']['artifact'] == inventory_name
    assert contract['catalog_evidence']['sha256'] == _sha256(PROVIDER / inventory_name)
    columns = sum(len(endpoint['columns']) for endpoint in inventory['endpoints'])
    assert columns == inventory['completeness']['column_count'] == contract['authoritative_observation_count']
    assert len(contract['native_observations']) == columns
    assert contract['authoritative_metric_count'] == len(contract['metrics'])
    ids = {item['evidence_id'] for item in contract['classification_evidence']}
    assert ids == {f'duckdb-{version}-{suffix}' for suffix in (
        'source-observation-catalog', 'runtime-observation-inventory', 'live-observation-gate')}
    assert set(contract['live_evidence_ids']) <= ids
    assert {item['version_condition'] for item in contract['native_observations']} == {version}


@pytest.mark.parametrize('version', VERSIONS)
def test_recorded_artifact_hashes_match_the_evidence_on_disk(version):
    qualification = EVIDENCE[version]['qualification']
    if not (qualification / 'summary.json').is_file():
        pytest.skip(f'DuckDB {version} qualification receipts are not present on this machine')
    summary = json.loads((qualification / 'summary.json').read_text())
    assert summary['runtime_version'] == version
    assert summary['all_passed'] is True

    def resolve(artifact):
        if artifact.startswith('duckdb-qualification/'):
            return qualification.parent / artifact
        if artifact == f'duckdb-{version}.tar.gz':
            return EVIDENCE[version]['archive']
        if artifact.startswith('duckdb_') and artifact.endswith('.json'):
            return PROVIDER / artifact
        if artifact.startswith('_duckdb.'):
            if duckdb.__version__ != version:
                return None  # that library is only on disk in the matching environment
            import _duckdb
            return Path(_duckdb.__file__).resolve()
        raise AssertionError(f'unresolvable proof artifact {artifact}')

    contract = _load(f'duckdb_dialect_{_slug(version)}.json')
    metrics = _load(f'duckdb_metrics_{_slug(version)}.json')
    records = contract['proof_records'] + metrics['classification_evidence']
    for record in records:
        target = resolve(record['artifact'])
        if target is None:
            continue
        if record['artifact'] == f'duckdb-{version}.tar.gz' and not target.is_file():
            continue  # a source archive can be absent where its receipts are present
        assert target.is_file(), f'missing proof artifact {target}'
        assert _sha256(target) == record['sha256'], f"SHA-256 mismatch for {record['artifact']}"
