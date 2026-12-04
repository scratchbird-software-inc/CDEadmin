"""Blocked operations are tracked so the missing test environments can be built."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import test_environment_needs as needs  # noqa: E402


def test_every_blocked_operation_names_a_known_environment_and_a_reason():
    assert needs.problems() == []
    assert needs.blocked_operations(), 'the debug pragmas are blocked'


def test_the_generated_document_is_current():
    assert needs.DOCUMENT.exists()
    assert needs.DOCUMENT.read_text() == needs.render(), 'run python3 tools/test_environment_needs.py'


def test_a_blocked_status_without_a_record_is_a_validation_error(monkeypatch):
    import validate_ui_descriptors as validator
    real = validator.load

    def broken(path):
        document = real(path)
        if path.name == 'operations.json' and path.parent.name == 'sqlite':
            document = copy.deepcopy(document)
            for operation in document['operations']:
                if operation['operation_id'] == 'set_connection_pragma_sql_trace':
                    del operation['blocked']
        return document
    monkeypatch.setattr(validator, 'load', broken)
    errors, _ = validator.validate_descriptors(False)
    assert any('set_connection_pragma_sql_trace' in e and 'blocked record' in e for e in errors), errors


def test_a_record_without_the_status_is_a_validation_error(monkeypatch):
    import validate_ui_descriptors as validator
    real = validator.load

    def broken(path):
        document = real(path)
        if path.name == 'operations.json' and path.parent.name == 'sqlite':
            document = copy.deepcopy(document)
            for operation in document['operations']:
                if operation['operation_id'] == 'set_connection_pragma_vdbe_eqp':
                    operation['status'] = 'draft'
        return document
    monkeypatch.setattr(validator, 'load', broken)
    errors, _ = validator.validate_descriptors(False)
    assert any('set_connection_pragma_vdbe_eqp' in e for e in errors), errors


def test_the_debug_pragmas_still_have_a_refusal_proof_on_a_release_build():
    # Blocked is not untested: the release-build refusal is what we can prove today.
    source = (ROOT / 'tools/tests/test_ui_descriptor_operations_sqlite.py').read_text()
    assert 'DEBUG_FLAGS' in source
    debug = {f'set_connection_pragma_{n}' for n in (
        'sql_trace', 'vdbe_listing', 'vdbe_trace', 'vdbe_addoptrace', 'vdbe_debug', 'vdbe_eqp', 'parser_trace')}
    needing = {o['operation_id'] for _, o in needs.blocked_operations()
               if 'sqlite-debug-build' in o['blocked']['requires']}
    assert needing == debug


def test_every_registered_environment_is_used_by_a_blocked_operation():
    used = {env for _, o in needs.blocked_operations() for env in o['blocked']['requires']}
    assert used == set(needs.ENVIRONMENTS), sorted(set(needs.ENVIRONMENTS) ^ used)
