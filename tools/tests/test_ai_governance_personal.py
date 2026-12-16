##########################################################################
# CDEadmin AI governance: a person's own assistant for the SQL Editor (docs/AI_SQL_EDITOR_HANDOFF_DESIGN.md).
##########################################################################

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_ai_governance_gateway import api, db, providers, vault, world, ASK  # noqa: E402,F401
from pgadmin.cdeadmin.ai_governance import personal  # noqa: E402
from pgadmin.cdeadmin.workspace import assets as workspace_assets  # noqa: E402


class Service:
    """The project asset service's contract, in memory, with the real request validation."""

    def __init__(self):
        self.projects, self.saved = {}, {}

    def project_state(self, user_id, role_ids, project_key):
        if project_key not in self.projects:
            raise workspace_assets.ProjectAssetNotFound('project was not found')
        return {'assets': [{'asset_id': k, 'asset_type': v['asset_type']} for k, v in self.saved[project_key].items()]}

    def create_project(self, user_id, project_key, request, role_ids=()):
        self.projects[project_key] = request
        self.saved[project_key] = {}

    def save_asset(self, user_id, role_ids, project_key, asset_key, request):
        values = workspace_assets.validate_asset_request(request, project_key, asset_key)
        self.saved[project_key][asset_key] = {**values, 'content': json.loads(values['content'])}

    def get_asset(self, user_id, role_ids, project_key, asset_key):
        return self.saved[project_key][asset_key]


ARGS = dict(provider='acme', model='m-1', runtime_class='remote', credential_ref='cde-secret://ai/acme-key')


def test_every_asset_passes_the_hosts_own_validation_and_the_project_is_made_once():
    service = Service()
    first = personal.ensure(service, 7, (1,), **ARGS)
    assert first['projectKey'] == 'ai-personal-7' and first['assistantId'] == 'assistant'
    assert set(first['created']) == set(personal.assets(**{k: v for k, v in ARGS.items() if k != 'credential_ref'},
                                                      credential_ref=None, classification_max='INTERNAL'))
    assert personal.ensure(service, 7, (1,), **ARGS)['created'] == []          # a second call changes nothing
    assert personal.status(service, 7, (1,))['ready'] is True
    assert personal.status(Service(), 7, (1,))['ready'] is False


def test_a_tightened_policy_survives_ensure():
    service = Service()
    personal.ensure(service, 7, (1,), **ARGS)
    service.saved['ai-personal-7']['budget-personal']['content']['maxModelOutputTokens'] = 99
    personal.ensure(service, 7, (1,), **ARGS)
    assert service.saved['ai-personal-7']['budget-personal']['content']['maxModelOutputTokens'] == 99


def test_the_personal_agent_runs_nothing_and_offers_no_tools_or_plans():
    made = personal.assets(**ARGS, classification_max='INTERNAL')
    tools = made['tool-personal']['content']
    assert tools['commandIds'] == [] and tools['maxAutomaticRisk'] == 'R0' and not tools['allowBackgroundTasks']
    session = made['assistant']['content']['sessionPolicy']
    assert session['allowedModes'] == ['ask', 'explain'] and session['allowedProposalCommandIds'] == []
    assert made['agent-personal']['content']['connectorRefs'] == []       # no tool is offered: the policy lists none
    assert made['data-personal']['content']['queryPolicy']['allowRead'] is False


@pytest.mark.parametrize('override', [{'runtime_class': 'cloud'}, {'classification_max': 'SECRET'}, {'model': ''}])
def test_bad_choices_are_refused(override):
    args = {**ARGS, 'classification_max': 'INTERNAL', **override}
    with pytest.raises(Exception):
        personal.assets(**args)


def test_a_key_is_never_stored_only_a_reference():
    with pytest.raises(Exception):
        personal.ensure(Service(), 7, (1,), **{**ARGS, 'credential_ref': 'sk-live-1234'})


def test_the_routes_set_the_assistant_up_and_the_ask_route_then_answers_from_it(api, monkeypatch):
    service = Service()
    monkeypatch.setattr(workspace_assets, 'service_for_app', lambda app: service)
    status = api.client.get('/cdeadmin/ai/personal').get_json()['data']
    assert status['ready'] is False and status['enabled'] is True and status['providers']
    available = [p['id'] for p in status['providers'] if p['available']]
    assert available
    made = api.client.post('/cdeadmin/ai/personal', json={'provider': available[0], 'model': 'm-1', 'runtimeClass': 'self_hosted',
                                                          'credentialRef': 'cde-secret://ai/acme-key'})
    assert made.status_code == 200, made.get_json()
    data = made.get_json()['data']
    assert api.client.get('/cdeadmin/ai/personal').get_json()['data']['ready'] is True
    ask = {'projectKey': data['projectKey'], 'assistantId': data['assistantId'], 'agentProfileId': data['agentProfileId'],
           'prompt': 'Explain this query', 'contextItems': [{'scopeId': data['scopeId'], 'revision': '1',
                                                             'content': {'sql': 'select 1'}}]}
    # sharing editor text is content, which the administrator grants separately (ai.use_sensitive_data)
    denied = api.client.post('/cdeadmin/ai/ask', json=ask)
    assert denied.status_code == 400 and 'ai.use_sensitive_data' in denied.get_json()['errormsg']
    api.state.permissions.append('ai.use_sensitive_data')
    answer = api.client.post('/cdeadmin/ai/ask', json=ask)
    assert answer.status_code == 200, answer.get_json()
    assert answer.get_json()['data']['output']['text']


def test_the_routes_refuse_without_ai_use_an_unavailable_provider_and_a_disabled_host(api, monkeypatch):
    monkeypatch.setattr(workspace_assets, 'service_for_app', lambda app: Service())
    refused = api.client.post('/cdeadmin/ai/personal', json={'provider': 'no-such', 'model': 'm'})
    assert refused.status_code >= 400
    api.state.permissions[:] = []
    assert api.client.get('/cdeadmin/ai/personal').status_code >= 400
