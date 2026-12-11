"""Attachment tasks enter the Firebird dialect contract only with complete live evidence."""

import copy
import json

import pytest

from tools.reference_engine_demos.generate_firebird_dialect_contract import WEB, supplement_attachments

TASKS = ('visual_admin.attachment.cancel_statement', 'visual_admin.attachment.end_attachment')


def inputs():
    document = json.loads((WEB / 'pgadmin/cdeadmin/providers/firebird/firebird_dialect_5_0_4.json').read_text())
    return document, {
        'schema': 'cdeadmin.firebird-attachments.v1', 'engine_version': '5.0.4', 'complete': True, 'failures': [],
        'checks': [{'case': case, 'passed': True} for case in (
            'list-idle-and-running', 'cancel-statement-keeps-attachment', 'end-attachment-closes-it',
            'refuses-own-attachment')],
        'task_evidence': {
            TASKS[0]: {'live_execution': 'passed', 'statements': [
                'DELETE FROM MON$STATEMENTS WHERE MON$STATEMENT_ID = ? AND MON$ATTACHMENT_ID = ?']},
            TASKS[1]: {'live_execution': 'passed', 'statements': [
                'DELETE FROM MON$ATTACHMENTS WHERE MON$ATTACHMENT_ID = ?']}}}


def test_the_supplement_is_idempotent_and_keeps_other_tasks():
    document, evidence = inputs()
    original = copy.deepcopy(document)
    result = supplement_attachments(document, evidence, 'a' * 64, 'attachments.json')
    assert document == original
    assert {item['task_id'] for item in result['task_templates']} >= set(TASKS)
    assert result == supplement_attachments(result, evidence, 'a' * 64, 'attachments.json')


def test_incomplete_evidence_is_refused():
    document, evidence = inputs()
    evidence['checks'][1]['passed'] = False
    with pytest.raises(ValueError, match='incomplete'):
        supplement_attachments(document, evidence, 'a' * 64, 'attachments.json')
