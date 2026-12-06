##########################################################################
# CDEadmin AI governance, step 5: what of a result's rows a model may read.
##########################################################################

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for path in (str(WEB), str(ROOT / 'tools' / 'tests')):
    if path not in sys.path:
        sys.path.insert(0, path)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance.authorities import data_egress  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.results import ResultHandles  # noqa: E402
from pgadmin.cdeadmin.ai_governance.row_egress import RowEgress  # noqa: E402
from pgadmin.cdeadmin.ai_governance.tools import TOOL_SPECS, validate_arguments  # noqa: E402
from test_ai_governance_queries import make_handle  # noqa: E402


class Events:
    def __init__(self):
        self.rows = []

    def append(self, kind, user_id, **detail):
        self.rows.append((kind, str(user_id), detail))


MODEL = {'profileId': 'm', 'approvedClassificationMax': 'CONFIDENTIAL', 'runtimeClass': 'local'}
POLICY = {'policyId': 'p', 'maxClassification': 'CONFIDENTIAL', 'allowRemoteSamples': False,
          'sensitiveColumnHandling': 'allowed', 'maxSampleRows': 5, 'maxTextCharacters': 4000,
          'allowedModelProfileRefs': [], 'requireLocalForRestricted': True}


def world(policy=None, model=None, rows=3, classification='CONFIDENTIAL'):
    handles, events = ResultHandles(), Events()
    egress = RowEgress(handles=handles, events=events, user_id=7, project='proj', model={**MODEL, **(model or {})},
                       data_policy={**POLICY, **(policy or {})}, judged={}, data_egress=data_egress)
    handle = make_handle(handles, rows=rows, classification=classification)
    egress.note({'resultHandle': handle})
    return egress, handles, events, handle['handleId']


def refused(egress, command, arguments, text):
    with pytest.raises(GovernanceError, match=text):
        egress.read(command, arguments)


def test_a_result_this_question_made_is_read_when_the_policy_allows_rows_and_every_read_is_recorded():
    egress, _handles, events, handle = world()
    cut = egress.read('ai.result.slice', {'handleId': handle, 'offset': 1, 'limit': 2})
    assert [row['a'] for row in cut['values']] == [1, 2] and egress.rows == 2
    stats = egress.read('ai.result.statistics', {'handleId': handle, 'fields': ['a']})
    assert stats['statistics']['a']['maximum'] == 2
    assert [(kind, detail['payload']['operation'], detail['payload']['decision']) for kind, _u, detail in events.rows] == [
        ('ai.result.read', 'ai.result.slice', 'allowed'), ('ai.result.read', 'ai.result.statistics', 'allowed')]
    assert events.rows[0][2]['payload']['rows'] == 2


def test_a_result_the_question_did_not_make_or_another_person_made_is_refused():
    egress, handles, events, _handle = world()
    mine_elsewhere = make_handle(handles)['handleId']              # same owner, not made by this question
    refused(egress, 'ai.result.slice', {'handleId': mine_elsewhere}, 'not made by this question')
    refused(egress, 'ai.result.slice', {'handleId': 'unknown'}, 'not made by this question')
    other = make_handle(handles, owner=8)['handleId']
    egress.note({'resultHandle': {'handleId': other}})             # even if named, the handle's owner check still applies
    refused(egress, 'ai.result.slice', {'handleId': other}, 'access denied')
    assert [detail['payload']['decision'] for _k, _u, detail in events.rows[:2]] == ['refused', 'refused']


@pytest.mark.parametrize('handling, slice_ok, statistics_ok', [
    ('allowed', True, True), ('aggregated_only', False, True), ('excluded', False, False), ('masked', False, False),
    ('tokenized', False, False)])
def test_the_sensitive_column_handling_sets_how_much_a_model_may_read(handling, slice_ok, statistics_ok):
    egress, _handles, _events, handle = world(policy={'sensitiveColumnHandling': handling})
    if slice_ok:
        egress.read('ai.result.slice', {'handleId': handle})
    else:
        refused(egress, 'ai.result.slice', {'handleId': handle}, 'sensitive-column handling')
    if statistics_ok:
        egress.read('ai.result.statistics', {'handleId': handle, 'fields': ['a']})
    else:
        refused(egress, 'ai.result.statistics', {'handleId': handle, 'fields': ['a']}, 'sensitive-column handling')


def test_the_classification_ceiling_the_model_approval_and_remote_samples_are_enforced():
    egress, _h, _e, handle = world(policy={'maxClassification': 'INTERNAL'})
    refused(egress, 'ai.result.slice', {'handleId': handle}, 'does not allow rows of this classification')
    egress, _h, _e, handle = world(model={'approvedClassificationMax': 'INTERNAL'})
    refused(egress, 'ai.result.slice', {'handleId': handle}, 'not approved')
    egress, _h, _e, handle = world(model={'runtimeClass': 'remote'})
    refused(egress, 'ai.result.slice', {'handleId': handle}, 'remote model')
    egress, _h, _e, handle = world(model={'runtimeClass': 'remote'}, policy={'allowRemoteSamples': True})
    assert egress.read('ai.result.slice', {'handleId': handle})['total'] == 3
    egress, _h, _e, handle = world(policy={'allowedModelProfileRefs': ['other']})
    refused(egress, 'ai.result.slice', {'handleId': handle}, 'not admitted')


def test_rows_and_characters_over_the_whole_question_are_capped():
    egress, _h, events, handle = world(policy={'maxSampleRows': 4}, rows=10)
    assert len(egress.read('ai.result.slice', {'handleId': handle, 'limit': 3})['values']) == 3
    assert len(egress.read('ai.result.slice', {'handleId': handle, 'offset': 3, 'limit': 3})['values']) == 1   # one row left
    refused(egress, 'ai.result.slice', {'handleId': handle, 'offset': 4}, 'sample row limit')
    assert egress.rows == 4 and events.rows[-1][2]['payload']['decision'] == 'refused'
    egress, _h, _e, handle = world(policy={'maxTextCharacters': 60}, rows=10)       # fewer rows until the text fits
    shown = egress.read('ai.result.slice', {'handleId': handle, 'limit': 5})
    assert 0 < len(shown['values']) < 5 and egress.characters <= 200
    egress, _h, _e, handle = world(policy={'maxTextCharacters': 5}, rows=10)
    refused(egress, 'ai.result.slice', {'handleId': handle}, 'text limit')


def test_the_tool_specifications_take_integer_bounds_and_named_fields():
    validate_arguments(TOOL_SPECS['ai.result.slice']['inputSchema'], {'handleId': 'h', 'offset': 0, 'limit': 5})
    validate_arguments(TOOL_SPECS['ai.result.statistics']['inputSchema'], {'handleId': 'h', 'fields': ['a']})
    for schema, bad in (('ai.result.slice', {'handleId': 'h', 'limit': '5'}), ('ai.result.slice', {'handleId': 'h', 'limit': True}),
                        ('ai.result.slice', {'limit': 5}), ('ai.result.statistics', {'handleId': 'h'}),
                        ('ai.result.slice', {'handleId': 'h', 'extra': 1})):
        with pytest.raises(GovernanceError):
            validate_arguments(TOOL_SPECS[schema]['inputSchema'], bad)
