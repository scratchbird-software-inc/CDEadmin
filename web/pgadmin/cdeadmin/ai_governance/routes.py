##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The AI governance routes (docs/AI_HOST_AUTHORITY_DESIGN.md section 3)."""

from __future__ import annotations

from .approvals import ApprovalFailure, ApprovalService
from .authorities import connector_authorities, small_authorities
from .authorization import AIAuthorization, Authorities, DecisionLedger
from .capability import CapabilityAdapter
from .connection_access import ConnectionAccess, ConnectionAccessError
from .database import DatabaseAdapter
from .connectors import AdapterRegistry, ConnectorError, ConnectorService
from .context_revision import ContextRevisions, plan_connection_ids
from .emergency import EmergencyControl, RunRegistry
from .executor import PlanExecutor, RunResults
from .queries import QueryService
from .results import ResultHandles
from .tools import ToolCatalog
from . import tool_loop
from .step_validator import DatabaseStepValidator
from .common import GovernanceError, platform_value
from .conversations import Conversations
from .column_rules import ColumnRules
from . import discovery
from .row_egress import RowEgress
from .background import BackgroundRuns
from .turns import Turns
from .events import EventStore, StoredDecisionLog
from .plan_contract import validate_plan
from .plans import PlanLifecycle
from .gateway import GatewayError, ModelGateway
from .profiles import (
    ProfileNotFound, ProjectProfileSource, load_agent, load_assistant, load_context, load_plan, row_limit,
)
from .providers import AIProviders, ai_policy
from .vault import AIVault, CredentialError

EXTENSION_KEY = 'cdeadmin_ai_authorization'
EVENTS_KEY = 'cdeadmin_ai_events'
APPROVALS_KEY = 'cdeadmin_ai_approvals'
PLANS_KEY = 'cdeadmin_ai_plans'
EMERGENCY_KEY = 'cdeadmin_ai_emergency'
COLUMN_RULES_KEY = 'cdeadmin_ai_column_rules'
DISCOVERY_KEY = 'cdeadmin_ai_discovery'
REGISTRY_KEY = 'cdeadmin_ai_runs'
LEDGER_KEY = 'cdeadmin_ai_ledger'
VAULT_KEY = 'cdeadmin_ai_vault'
PROVIDERS_KEY = 'cdeadmin_ai_providers'
GATEWAY_KEY = 'cdeadmin_ai_gateway'
CONNECTORS_KEY = 'cdeadmin_ai_connectors'
ACCESS_KEY = 'cdeadmin_ai_connection_access'
TOOLS_KEY = 'cdeadmin_ai_tool_connections'
BROKER_KEY = 'cdeadmin_ai_session_broker'
EXECUTOR_KEY = 'cdeadmin_ai_executor'
RESULTS_KEY = 'cdeadmin_ai_run_results'
REVISIONS_KEY = 'cdeadmin_ai_context_revisions'
CONVERSATIONS_KEY = 'cdeadmin_ai_conversations'
TURNS_KEY = 'cdeadmin_ai_turns'
#: The AI Interface's session modes, as the assistant's session policy names them. A mode with no entry is not asked.
INTERFACE_MODES = {'ASK': 'ask', 'ANALYZE': 'explain', 'PLAN': 'plan'}
HANDLES_KEY = 'cdeadmin_ai_result_handles'
QUERIES_KEY = 'cdeadmin_ai_queries'
TOOLCATALOG_KEY = 'cdeadmin_ai_tool_catalog'
ADMIN_PERMISSION = 'ai.admin'


def conversations_for(app) -> Conversations:
    if CONVERSATIONS_KEY not in app.extensions:
        app.extensions[CONVERSATIONS_KEY] = Conversations(events_for(app))
    return app.extensions[CONVERSATIONS_KEY]


BACKGROUND_KEY = 'cdeadmin_ai_background_runs'


def background_for(app) -> BackgroundRuns:
    if BACKGROUND_KEY not in app.extensions:
        app.extensions[BACKGROUND_KEY] = BackgroundRuns(events=events_for(app), registry=registry_for(app))
    return app.extensions[BACKGROUND_KEY]


def load_actor(app, user_id) -> 'Actor':
    """The person a background turn acts for, read fresh each turn: a person who is gone or inactive, or who has lost a
    permission, is refused from the next turn. Runs inside an application context."""
    from pgadmin.model import User
    user = User.query.filter_by(id=user_id, active=True).first()
    if user is None:
        raise GovernanceError('The person who started the run is no longer active.')
    return Actor(user.id, tuple(role.id for role in user.roles), _permissions(app, user))


def turns_for(app) -> Turns:
    if TURNS_KEY not in app.extensions:
        app.extensions[TURNS_KEY] = Turns()
    return app.extensions[TURNS_KEY]


def events_for(app) -> EventStore:
    """The one append-only event log of the process (``ai.fdb``), sealed with the vault's log key."""
    if EVENTS_KEY not in app.extensions:
        app.extensions[EVENTS_KEY] = EventStore(key_provider=lambda: vault_for(app).log_key())
    return app.extensions[EVENTS_KEY]


def vault_for(app) -> AIVault:
    """Credentials and the log key, over the user's encrypted configuration store.

    The revocation check and the audit are looked up when used, not when built, because the emergency record and the
    event log themselves need the vault's key."""
    if VAULT_KEY not in app.extensions:
        from pgadmin.cdeadmin.user_config_db import get_user_config_db

        def audit(user_id, name, purpose, outcome, holder):
            events_for(app).append('credential.resolved', user_id, subject_id=name,
                                   payload={'purpose': purpose, 'outcome': outcome, 'holder': holder})
        app.extensions[VAULT_KEY] = AIVault(
            get_user_config_db(),
            is_revoked=lambda reference: reference in emergency_for(app).snapshot()['revokedCredentialRefs'],
            audit=audit)
    return app.extensions[VAULT_KEY]


def approvals_for(app) -> ApprovalService:
    if APPROVALS_KEY not in app.extensions:
        app.extensions[APPROVALS_KEY] = ApprovalService(events_for(app))
    return app.extensions[APPROVALS_KEY]


def revisions_for(app) -> ContextRevisions:
    if REVISIONS_KEY not in app.extensions:
        app.extensions[REVISIONS_KEY] = ContextRevisions()
    return app.extensions[REVISIONS_KEY]


def _connector_ids_context_revision(app):
    """The lifecycle's context-revision authority: the connections' verification generations, or ``None`` (stale)."""
    def revision(plan, context):
        try:
            source = context['source']
            ids = plan_connection_ids(plan, lambda connector: source.get('cdeadmin.ai_interface.connector_profile.v1', connector))
            return revisions_for(app).revision(context['user_id'], ids)
        except (GovernanceError, KeyError):
            return None
    return revision


def plans_for(app) -> PlanLifecycle:
    """The plan lifecycle, with the database step validator and the connection-generation context revision."""
    if PLANS_KEY not in app.extensions:
        app.extensions[PLANS_KEY] = PlanLifecycle(
            events_for(app), approvals_for(app), step_validator=DatabaseStepValidator(connectors_for(app), tools_for(app)),
            context_revision=_connector_ids_context_revision(app))
    return app.extensions[PLANS_KEY]


def results_for(app) -> RunResults:
    if RESULTS_KEY not in app.extensions:
        app.extensions[RESULTS_KEY] = RunResults()
    return app.extensions[RESULTS_KEY]


def column_rules_for(app) -> ColumnRules:
    """The administrator's column sensitivity rules (kept as events in the sealed log)."""
    if COLUMN_RULES_KEY not in app.extensions:
        app.extensions[COLUMN_RULES_KEY] = ColumnRules(events_for(app))
    return app.extensions[COLUMN_RULES_KEY]


def discovery_for(app) -> discovery.DiscoveryIndex:
    """The host's index of table and column names a model may search (kept as events in the sealed log)."""
    if DISCOVERY_KEY not in app.extensions:
        app.extensions[DISCOVERY_KEY] = discovery.DiscoveryIndex(events_for(app))
    return app.extensions[DISCOVERY_KEY]


def connector_visible_to(app, user_id, connector_id) -> bool:
    """Whether the person gave the AI the connection of this connector (an unknown connector is not visible)."""
    try:
        return access_for(app).allowed(user_id, connectors_for(app).get(str(connector_id))['profile'].get('connectionProfileRef'))
    except Exception:  # noqa: BLE001 - not known or not readable is not visible
        return False


def handles_for(app) -> ResultHandles:
    if HANDLES_KEY not in app.extensions:
        app.extensions[HANDLES_KEY] = ResultHandles()
    return app.extensions[HANDLES_KEY]


def queries_for(app) -> QueryService:
    if QUERIES_KEY not in app.extensions:
        app.extensions[QUERIES_KEY] = QueryService(connectors=connectors_for(app), authorization=authorization_for(app),
                                                   handles=handles_for(app))
    return app.extensions[QUERIES_KEY]


def tool_catalog_for(app) -> ToolCatalog:
    if TOOLCATALOG_KEY not in app.extensions:
        app.extensions[TOOLCATALOG_KEY] = ToolCatalog(catalog=authorization_for(app).catalog, queries=queries_for(app),
                                                      emergency=emergency_for(app))
    return app.extensions[TOOLCATALOG_KEY]


def executor_for(app) -> PlanExecutor:
    """The host's plan executor (it runs approved steps itself; the page no longer reports them)."""
    if EXECUTOR_KEY not in app.extensions:
        app.extensions[EXECUTOR_KEY] = PlanExecutor(
            lifecycle=plans_for(app), approvals=approvals_for(app), authorization=authorization_for(app),
            connectors=connectors_for(app), registry=registry_for(app), results=results_for(app),
            app_context=app.app_context)
    return app.extensions[EXECUTOR_KEY]


def providers_for(app) -> AIProviders:
    if PROVIDERS_KEY not in app.extensions:
        from pgadmin.cdeadmin.user_config_db import get_user_config_db
        app.extensions[PROVIDERS_KEY] = AIProviders(get_user_config_db())
    return app.extensions[PROVIDERS_KEY]


def gateway_for(app) -> ModelGateway:
    """The one model gateway. AI is off unless ``CDEADMIN_AI_ENABLED`` is set; only listed hosts are called."""
    if GATEWAY_KEY not in app.extensions:
        def audit(user_id, payload):
            events_for(app).append('model.call', user_id, subject_id=payload['provider'], payload=payload)
        app.extensions[GATEWAY_KEY] = ModelGateway(vault_for(app), providers_for(app), ai_policy(app.config), audit=audit)
    return app.extensions[GATEWAY_KEY]


def access_for(app) -> ConnectionAccess:
    """Which Data Manager connections the user gave the AI (see ``connection_access.py``)."""
    if ACCESS_KEY not in app.extensions:
        from pgadmin.cdeadmin.user_config_db import get_user_config_db
        app.extensions[ACCESS_KEY] = ConnectionAccess(get_user_config_db())
    return app.extensions[ACCESS_KEY]


def tools_for(app):
    """The Data Manager's connection API as the AI uses it; its opener is the broker's trial session (open, then close)."""
    if TOOLS_KEY not in app.extensions:
        from pgadmin.cdeadmin.connection_state.tool_connections import ToolConnections

        def opener(user_id, connection_id):
            broker = app.extensions.get(BROKER_KEY)
            if broker is None:
                raise ConnectionAccessError('No database session broker is installed.')
            broker.open(user_id=user_id, connection_ref=connection_id, language_profile='').close()
        app.extensions[TOOLS_KEY] = ToolConnections(opener=opener)
    return app.extensions[TOOLS_KEY]


def connectors_for(app) -> ConnectorService:
    """The connector service with the host's adapters. Only ``cdeadmin_capability`` exists until a database adapter is built."""
    if CONNECTORS_KEY not in app.extensions:
        from .catalog import default_catalog
        adapters = AdapterRegistry()
        catalog = default_catalog()
        adapters.register('cdeadmin_capability', '1.0.0',
                          lambda profile, connector_owner: CapabilityAdapter(catalog, profile=profile, connector_owner=connector_owner))

        class LazyVault:
            """The vault is looked up when a credential is needed, so building the service opens no store."""
            @staticmethod
            def resolve(*args, **kwargs):
                return vault_for(app).resolve(*args, **kwargs)
        broker = app.extensions.get(BROKER_KEY)
        if broker is not None:                 # the database adapter exists only where the Data Manager's broker is installed
            adapters.register('database_provider', '1.0.0',
                              lambda profile, connector_owner, user_id: DatabaseAdapter(
                                  profile=profile, connector_owner=connector_owner, user_id=user_id, broker=broker,
                                  access=access_for(app),
                                  status=lambda user, ref: tools_for(app).status(user, ref)['state']))
        app.extensions[CONNECTORS_KEY] = ConnectorService(adapters, LazyVault())
    return app.extensions[CONNECTORS_KEY]


def registry_for(app) -> RunRegistry:
    """The runs in progress in this process."""
    if REGISTRY_KEY not in app.extensions:
        app.extensions[REGISTRY_KEY] = RunRegistry()
    return app.extensions[REGISTRY_KEY]


def ledger_for(app) -> DecisionLedger:
    if LEDGER_KEY not in app.extensions:
        app.extensions[LEDGER_KEY] = DecisionLedger()
    return app.extensions[LEDGER_KEY]


def reauthorize(app) -> None:
    """A forced reauthorization: held execution decisions are void and no run keeps a grant."""
    ledger_for(app).clear()
    if VAULT_KEY in app.extensions:
        app.extensions[VAULT_KEY].grants.release_all()
    if PROVIDERS_KEY in app.extensions:
        app.extensions[PROVIDERS_KEY].unpin_all()
    if CONNECTORS_KEY in app.extensions:
        app.extensions[CONNECTORS_KEY].require_reauthorization()


def emergency_for(app) -> EmergencyControl:
    """The emergency record. Voiding held decisions on a forced reauthorization is wired here."""
    if EMERGENCY_KEY not in app.extensions:
        app.extensions[EMERGENCY_KEY] = EmergencyControl(
            events_for(app), approvals_for(app), registry_for(app), on_reauthorize=lambda: reauthorize(app))
    return app.extensions[EMERGENCY_KEY]


def authorization_for(app) -> AIAuthorization:
    """The one authorization authority of the process (it holds the single-use decisions).

    Only the authorities that exist on the host are supplied; the rest deny."""
    existing = app.extensions.get(EXTENSION_KEY)
    if existing is None:
        existing = app.extensions[EXTENSION_KEY] = AIAuthorization(
            log=StoredDecisionLog(events_for(app)), ledger=ledger_for(app),
            authorities=Authorities({**small_authorities(), **connector_authorities(connectors_for(app)),
                                     'emergencyState': emergency_for(app).authority,
                                     'approvalValidation': approvals_for(app).authority,
                                     'planValidation': plans_for(app).authority}))
    return existing


def _catalog_permissions() -> tuple[str, ...]:
    """Every AI permission the host knows: the specification's catalog and the two the assistant's engine names."""
    import json
    from pathlib import Path
    spec = (Path(__file__).resolve().parents[2] / 'static' / 'js' / 'cdeadmin_ui' / 'specifications' / 'ai_discovery_zero_grey'
            / 'machine' / 'operations' / 'ai-permissions.json')
    names = [item[0] for item in json.loads(spec.read_text(encoding='utf-8'))['permissions']]
    return tuple(dict.fromkeys(names + ['ai.use_sensitive_metadata', 'ai.use_sensitive_data']))


class Actor:
    """A person as a question needs them: id, role ids, permissions. Taken fresh for each background turn."""

    def __init__(self, user_id, role_ids, permissions):
        self.id, self.role_ids, self.permissions = user_id, tuple(role_ids), list(permissions)


def _permissions(app, user) -> list[str]:
    """The AI permissions the signed-in user holds.

    The product decides permissions by the user's roles (``user.has_permission``; an Administrator holds all), not by a list
    the shell hands out, so each AI permission is asked of the user."""
    check = getattr(user, 'has_permission', None)
    if not callable(check):
        return []
    held = []
    for name in _catalog_permissions():
        try:
            if check(name):
                held.append(name)
        except Exception:  # noqa: BLE001 - a permission that cannot be decided is not held
            continue
    return held


def attach_lock_hook(app) -> None:
    """Locking the user's store stops the runs that were not started to continue while locked.

    Called by the application's own start-up, not by ``init_app``: it opens the process-wide store object, which
    a test must not do by accident."""
    try:
        from pgadmin.cdeadmin.user_config_db import get_user_config_db
        database = get_user_config_db()
        database.add_lock_listener(registry_for(app).on_lock)
        database.add_lock_listener(vault_for(app).on_lock)
        import atexit
        atexit.register(vault_for(app).grants.release_all)           # nothing granted outlives the application
    except Exception:  # noqa: BLE001 - without the store there is nothing to lock
        app.logger.exception('The AI lock hook could not be attached')


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_ai_governance' in app.blueprints:
        return
    api = Blueprint('cdeadmin_ai_governance', __name__)

    def source_for(body, actor=None):
        from pgadmin.cdeadmin.workspace.assets import service_for_app
        who = actor or request_actor()
        return ProjectProfileSource(service_for_app(app), who.id, tuple(who.role_ids), str(body.get('projectKey') or ''))

    def request_actor():
        """The signed-in person of this request, as the plain values a question needs (a background turn has no request)."""
        return Actor(current_user.id, tuple(role.id for role in current_user.roles), _permissions(app, current_user))

    def live_profile(profile):
        """The stored connector profile with the state the connector service holds now. The stored state is the author's
        starting value ('unconfigured'); whether the connector is usable is the service's to say."""
        service = connectors_for(app)
        service.ensure(profile)
        return {**profile, 'state': service.get(profile['connectorId'])['state']}

    def human():
        return {'id': current_user.id, 'permissions': _permissions(app, current_user), 'isAIPrincipal': False}

    def body_of():
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else None

    def answer(work):
        """Turn the host's refusals into answers a person can read."""
        try:
            return jsonify(success=1, data=work())
        except ProfileNotFound as error:
            return jsonify(success=0, errormsg=str(error)), 404
        except ApprovalFailure as error:
            status = 403 if error.category in ('AUTHORIZATION_DENIED', 'POLICY_DENIED') else 409
            return jsonify(success=0, errormsg=str(error), category=error.category), status
        except GatewayError as error:
            status = 403 if error.code in ('provider_not_allowed', 'locality_mismatch', 'not_permitted', 'model_disabled') else 502
            return jsonify(success=0, errormsg=str(error), code=error.code), status
        except ConnectionAccessError as error:
            return jsonify(success=0, errormsg=str(error)), 403
        except ConnectorError as error:
            return jsonify(success=0, errormsg=str(error)), 409
        except GovernanceError as error:
            return jsonify(success=0, errormsg=str(error)), 400
        except Exception as error:  # noqa: BLE001
            if type(error).__name__ == 'UserConfigLockedError':
                return jsonify(success=0, errormsg='The session is locked; sign in with your database key.'), 423
            raise

    @api.route('/cdeadmin/ai/authorize', methods=['POST'])
    @pga_login_required
    def authorize():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            source = source_for(body)
            context = load_context(source, str(body.get('agentProfileId') or ''), str(body.get('connectorId') or ''))
            reference = (body.get('operation') or {}).get('plan') if isinstance(body.get('operation'), dict) else None
            if isinstance(reference, dict) and reference.get('planId'):
                context['storedPlan'] = source.get('cdeadmin.ai_interface.plan.v1', str(reference['planId']))
            context['user'] = {'id': current_user.id, 'permissions': _permissions(app, current_user)}
            context['connectorProfile'] = live_profile(context['connectorProfile'])
            return authorization_for(app).evaluate(body.get('operation'), context)
        return answer(work)

    def plan_row_limit(body, loaded):
        """The row limit a plan's steps run under (budget policy and the agent's data policy)."""
        source = source_for(body)
        agent = source.get('cdeadmin.ai_interface.agent_profile.v1', str(body.get('agentProfileId') or ''))
        data_policy = source.get('cdeadmin.ai_interface.data_policy.v1', agent['dataPolicyRef'])
        return row_limit(loaded['budgetPolicy'], data_policy)

    def plan_request(body, work):
        """Load the stored plan and policies the page names, then run ``work(loaded, plans)``."""
        def run():
            loaded = load_plan(source_for(body), str(body.get('agentProfileId') or ''), str(body.get('planId') or ''))
            return work(loaded, plans_for(app))
        return answer(run)

    @api.route('/cdeadmin/ai/plans/validate', methods=['POST'])
    @pga_login_required
    def validate_plan_route():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.validate(
            loaded['plan'], approval_policy=loaded['approvalPolicy'], budget_policy=loaded['budgetPolicy'],
            user=human(), context={'source': source_for(body), 'user_id': current_user.id,
                                   'rowLimit': plan_row_limit(body, loaded)}))

    @api.route('/cdeadmin/ai/plans/status', methods=['POST'])
    @pga_login_required
    def plan_status_route():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.view(loaded['plan']))

    @api.route('/cdeadmin/ai/plans/approve', methods=['POST'])
    @pga_login_required
    def approve_plan_route():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.approve(
            loaded['plan'], requirement_id=str(body.get('requirementId') or ''), approval_policy=loaded['approvalPolicy'],
            method=body.get('method'), confirmation_text=str(body.get('confirmationText') or ''), user=human()))

    @api.route('/cdeadmin/ai/plans/reject', methods=['POST'])
    @pga_login_required
    def reject_plan_route():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.reject(
            loaded['plan'], reason=body.get('reason'), user=human()))

    @api.route('/cdeadmin/ai/context-revision', methods=['POST'])
    @pga_login_required
    def context_revision_route():
        """The revision a plan over these connectors is written against: their verification generations."""
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            source = source_for(body)
            ids = [str(c) for c in (body.get('connectorIds') or [])]
            if not ids or len(ids) > 100:
                raise GovernanceError('Name one to 100 connectors.')
            connections = sorted({source.get('cdeadmin.ai_interface.connector_profile.v1', c)['connectionProfileRef'] for c in ids})
            return {'contextRevision': revisions_for(app).revision(current_user.id, connections)}
        return answer(work)

    @api.route('/cdeadmin/ai/plans/run', methods=['POST'])
    @pga_login_required
    def start_run_route():
        """Start the run (the lifecycle's gate) and hand it to the host executor. The page does not run or report steps."""
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            source = source_for(body)
            loaded = load_plan(source, str(body.get('agentProfileId') or ''), str(body.get('planId') or ''))
            plan = validate_plan(loaded['plan'])
            user = human()
            lifecycle = plans_for(app)
            wait = body.get('waitSeconds', 0)
            if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not 0 <= wait <= 60:
                raise GovernanceError('waitSeconds is 0 to 60.')
            run = lifecycle.start_run(
                loaded['plan'], approval_policy=loaded['approvalPolicy'], user=user,
                context={'source': source, 'user_id': current_user.id},
                continue_while_locked=body.get('continueWhileLocked', False))
            try:
                contexts = {}
                for connector_id in sorted({s['connectorRef'] for s in plan['steps'] if s.get('connectorRef')}):
                    context = load_context(source, str(body.get('agentProfileId') or ''), connector_id)
                    context['user'] = {'id': current_user.id, 'permissions': user['permissions']}
                    context['storedPlan'] = loaded['plan']
                    context['connectorProfile'] = live_profile(context['connectorProfile'])
                    contexts[connector_id] = context
                thread = executor_for(app).start(
                    plan=plan, run_id=run['runId'], user={'id': current_user.id, 'permissions': user['permissions']},
                    contexts=contexts, approval_policy=loaded['approvalPolicy'], budget_policy=loaded['budgetPolicy'],
                    continue_while_locked=bool(run['continueWhileLocked']))
            except Exception as error:  # noqa: BLE001 - a run that could not be handed over must not stay "running"
                lifecycle.finish_run(plan, run['runId'], 'failed', user=user, error='The run could not be started.')
                raise error
            if wait:
                thread.join(wait)
            return {**run, 'steps': lifecycle.step_states(run['runId']), 'finished': lifecycle._run(run['runId'])['finished']}
        return answer(work)

    def owned_run(run_id):
        lifecycle = plans_for(app)
        run = lifecycle._run(run_id)
        if run['started']['owner'] != str(current_user.id):
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'Only the person who started a run can see it.')
        return lifecycle, run

    @api.route('/cdeadmin/ai/runs/<run_id>', methods=['GET'])
    @pga_login_required
    def run_state(run_id):
        def work():
            lifecycle, run = owned_run(run_id)
            return {'runId': run_id, 'planId': run['subject'], 'startedAt': run['started']['startedAt'],
                    'continueWhileLocked': run['started'].get('continueWhileLocked', False),
                    'steps': lifecycle.step_states(run_id), 'finished': run['finished']}
        return answer(work)

    @api.route('/cdeadmin/ai/runs/<run_id>/cancel', methods=['POST'])
    @pga_login_required
    def cancel_run(run_id):
        def work():
            owned_run(run_id)
            cancelled = registry_for(app).cancel_run(run_id, 'The person who started the run cancelled it.')
            return {'cancelled': cancelled}
        return answer(work)

    @api.route('/cdeadmin/ai/runs/<run_id>/results/<step_id>', methods=['GET'])
    @pga_login_required
    def run_result(run_id, step_id):
        def work():
            owned_run(run_id)
            value = results_for(app).get(run_id, step_id, current_user.id)
            if value is None:
                raise GovernanceError('The step has no result held (it expired, or it returned none).')
            return value
        return answer(work)

    @api.route('/cdeadmin/ai/approvals/<approval_id>', methods=['GET'])
    @pga_login_required
    def get_approval(approval_id):
        return answer(lambda: approvals_for(app).get(approval_id))

    @api.route('/cdeadmin/ai/approvals/invalidate', methods=['POST'])
    @pga_login_required
    def invalidate_approvals():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            user = human()
            if ADMIN_PERMISSION not in user['permissions']:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
            if body.get('all') is True:
                state = emergency_for(app).invalidate_approvals(reason=body.get('reason'), user=user)
                return {'epoch': state['approvalRevision']}
            done = approvals_for(app).invalidate(plan_id=body.get('planId'), approval_ids=body.get('approvalIds'),
                                                 reason=body.get('reason'), initiator=str(user['id']))
            return {'invalidated': done}
        return answer(work)

    def manage_credentials():
        permissions = _permissions(app, current_user)
        if not ({'ai.manage_model_profiles', 'ai.manage_connectors'} & set(permissions)):
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user may not manage AI credentials.')

    @api.route('/cdeadmin/ai/secrets', methods=['GET'])
    @pga_login_required
    def list_secrets():
        return answer(lambda: {'names': vault_for(app).secret_names(current_user.id)})

    @api.route('/cdeadmin/ai/secrets/<name>', methods=['PUT'])
    @pga_login_required
    def put_secret(name):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            manage_credentials()
            vault_for(app).put_secret(current_user.id, name, body.get('value'))
            return {'name': name}                                  # the value is never echoed
        return answer(work)

    @api.route('/cdeadmin/ai/secrets/<name>', methods=['DELETE'])
    @pga_login_required
    def delete_secret(name):
        def work():
            manage_credentials()
            return {'removed': vault_for(app).delete_secret(current_user.id, name)}
        return answer(work)

    # -- connectors --------------------------------------------------------------------------------------------------------
    def connector_request(body, work):
        """Load the stored connector profile the page names (never its content), then ``work(profile, service)``."""
        def run():
            if 'ai.manage_connectors' not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.manage_connectors.')
            profile = source_for(body).get('cdeadmin.ai_interface.connector_profile.v1', str(body.get('connectorId') or ''))
            service = connectors_for(app)
            service.ensure(profile)
            return work(profile, service)
        return answer(run)

    @api.route('/cdeadmin/ai/connectors', methods=['GET'])
    @pga_login_required
    def list_connectors():
        return answer(lambda: {'connectors': connectors_for(app).list(), 'classes': connectors_for(app).adapters.classes()})

    def connector_action(name):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        actions = {
            'enable': lambda profile, service: service.enable(profile['connectorId'], user_id=current_user.id,
                                                              holder=body.get('holder')),
            'test': lambda profile, service: service.test(profile['connectorId'], user_id=current_user.id,
                                                          holder=body.get('holder')),
            'update': lambda profile, service: service.update(profile, user_id=current_user.id, holder=body.get('holder')),
            'disable': lambda profile, service: service.disable(profile['connectorId']),
            'revoke': lambda profile, service: service.revoke(profile['connectorId']),
            'refresh': lambda profile, service: service.refresh_capabilities(profile['connectorId']),
            'health': lambda profile, service: service.health(profile['connectorId']),
            'view': lambda profile, service: service.get(profile['connectorId']),
        }
        return connector_request(body, actions[name])

    for _name in ('enable', 'test', 'update', 'disable', 'revoke', 'refresh', 'health', 'view'):
        api.add_url_rule('/cdeadmin/ai/connectors/%s' % _name, endpoint='connector_%s' % _name, methods=['POST'],
                         view_func=pga_login_required(lambda name=_name: connector_action(name)))

    @api.route('/cdeadmin/ai/connectors/sync', methods=['POST'])
    @pga_login_required
    def sync_connectors():
        """Every connector profile stored in the project, made known to the host, with its live state."""
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            service = connectors_for(app)
            for profile in source_for(body).all('cdeadmin.ai_interface.connector_profile.v1'):
                service.ensure(profile)
            return {'connectors': service.list(), 'classes': service.adapters.classes()}
        return answer(work)

    # -- direct queries and their results -------------------------------------------------------------------------------------
    def query_context(body, connector_id, actor=None):
        who = actor or request_actor()
        context = load_context(source_for(body, who), str(body.get('agentProfileId') or ''), connector_id)
        context['user'] = {'id': who.id, 'permissions': who.permissions}
        context['connectorProfile'] = live_profile(context['connectorProfile'])
        return context

    @api.route('/cdeadmin/ai/queries/compile', methods=['POST'])
    @pga_login_required
    def compile_query():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        request_body = body.get('request') if isinstance(body.get('request'), dict) else {}
        return answer(lambda: queries_for(app).compile(request_body, query_context(body, str(request_body.get('connectorId') or ''))))

    @api.route('/cdeadmin/ai/queries/<query_id>', methods=['GET'])
    @pga_login_required
    def query_review(query_id):
        return answer(lambda: queries_for(app).review(current_user.id, query_id))

    @api.route('/cdeadmin/ai/queries/<query_id>/execute', methods=['POST'])
    @pga_login_required
    def execute_query(query_id):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        ids = body.get('approvalIds')
        if ids is not None and (not isinstance(ids, list) or not all(isinstance(item, str) for item in ids)):
            return jsonify(success=0, errormsg='approvalIds is a list of approval ids.'), 400

        def work():
            connector = queries_for(app).review(current_user.id, query_id)['connectorId']
            return queries_for(app).execute(current_user.id, query_id, query_context(body, connector), ids)
        return answer(work)

    @api.route('/cdeadmin/ai/queries/<query_id>/cancel', methods=['POST'])
    @pga_login_required
    def cancel_query(query_id):
        return answer(lambda: queries_for(app).cancel(current_user.id, query_id))

    # -- the tools a model is offered, and carrying out a tool call -----------------------------------------------------------------
    def agent_policies(body):
        source = source_for(body)
        agent = source.get('cdeadmin.ai_interface.agent_profile.v1', str(body.get('agentProfileId') or ''))
        return (source.get('cdeadmin.ai_interface.tool_policy.v1', agent['toolPolicyRef']),
                source.get('cdeadmin.ai_interface.approval_policy.v1', agent['approvalPolicyRef']))

    @api.route('/cdeadmin/ai/tools', methods=['POST'])
    @pga_login_required
    def published_tools():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            tool_policy, approval_policy = agent_policies(body)
            return {'tools': tool_catalog_for(app).publish(user_permissions=_permissions(app, current_user),
                                                           tool_policy=tool_policy, approval_policy=approval_policy)}
        return answer(work)

    @api.route('/cdeadmin/ai/tools/invoke', methods=['POST'])
    @pga_login_required
    def invoke_tool():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            tool_policy, _approval = agent_policies(body)
            return tool_catalog_for(app).invoke(
                str(body.get('commandId') or ''), body.get('arguments'), user_id=current_user.id,
                user_permissions=_permissions(app, current_user), tool_policy=tool_policy,
                context_for=lambda connector_id: query_context(body, connector_id))
        return answer(work)

    def administrator():
        return 'ai.admin' in _permissions(app, current_user)

    @api.route('/cdeadmin/ai/results/<handle_id>', methods=['GET'])
    @pga_login_required
    def result_descriptor(handle_id):
        return answer(lambda: handles_for(app).descriptor(handle_id, current_user.id, administrator()))

    @api.route('/cdeadmin/ai/results/<handle_id>/slice', methods=['POST'])
    @pga_login_required
    def result_slice(handle_id):
        body = body_of() or {}
        return answer(lambda: handles_for(app).slice(handle_id, current_user.id, offset=body.get('offset', 0),
                                                     limit=body.get('limit', 100), administrator=administrator()))

    @api.route('/cdeadmin/ai/results/<handle_id>/statistics', methods=['POST'])
    @pga_login_required
    def result_statistics(handle_id):
        body = body_of() or {}
        return answer(lambda: handles_for(app).statistics(handle_id, current_user.id, body.get('fields'), administrator()))

    @api.route('/cdeadmin/ai/results/<handle_id>', methods=['DELETE'])
    @pga_login_required
    def result_revoke(handle_id):
        return answer(lambda: {'revoked': handles_for(app).revoke(handle_id, current_user.id, administrator())})

    # -- which connections the AI may use -------------------------------------------------------------------------------------
    def own_connections():
        """Only the signed-in person decides this: not the AI principal, and with the right to manage connectors."""
        if 'ai.manage_connectors' not in _permissions(app, current_user):
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.manage_connectors.')

    @api.route('/cdeadmin/ai/connection-access', methods=['GET'])
    @pga_login_required
    def list_connection_access():
        return answer(lambda: {'connections': access_for(app).listing(current_user.id)})

    @api.route('/cdeadmin/ai/connection-access/<path:connection_ref>', methods=['PUT'])
    @pga_login_required
    def give_connection(connection_ref):
        def work():
            own_connections()
            return access_for(app).grant(current_user.id, connection_ref)
        return answer(work)

    @api.route('/cdeadmin/ai/connection-access/<path:connection_ref>', methods=['DELETE'])
    @pga_login_required
    def take_connection_away(connection_ref):
        def work():
            own_connections()
            return {'removed': access_for(app).revoke(current_user.id, connection_ref)}
        return answer(work)

    @api.route('/cdeadmin/ai/permissions', methods=['GET'])
    @pga_login_required
    def my_permissions():
        """The AI permissions the signed-in user holds, so a page can offer only what they may do."""
        return answer(lambda: {'permissions': _permissions(app, current_user)})

    @api.route('/cdeadmin/ai/connections', methods=['GET'])
    @pga_login_required
    def choose_connections():
        """Every connection the user has defined (the Data Manager's list) and whether the AI was given it, to choose from."""
        def work():
            given = {c['connection'] for c in access_for(app).listing(current_user.id)}
            rows = [{**row, 'givenToAI': row['connectionId'] in given} for row in tools_for(app).list(current_user.id)]
            return {'connections': rows, 'connectedNow': [r['connectionId'] for r in rows if r['state'] == 'connected']}
        return answer(work)

    @api.route('/cdeadmin/ai/connections/start', methods=['POST'])
    @pga_login_required
    def start_connection():
        """Ask the Data Manager to bring a connection the AI was given up, and say whether it is up."""
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            if 'ai.use' not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.use.')
            reference = access_for(app).require(current_user.id, body.get('connectionId'))   # only a connection it was given
            return tools_for(app).start(current_user.id, reference)
        return answer(work)

    # -- providers ---------------------------------------------------------------------------------------------------------
    @api.route('/cdeadmin/ai/providers', methods=['GET'])
    @pga_login_required
    def list_providers():
        return answer(lambda: {'enabled': ai_policy(app.config).enabled,
                               'providers': providers_for(app).listing(ai_policy(app.config))})

    # -- a person's own assistant for the SQL Editor (personal.py) ---------------------------------------------------------------
    def personal_service():
        from pgadmin.cdeadmin.workspace.assets import service_for_app
        return service_for_app(app)

    @api.route('/cdeadmin/ai/personal', methods=['GET'])
    @pga_login_required
    def personal_status():
        def work():
            from . import personal
            who = request_actor()
            if 'ai.use' not in who.permissions:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.use.')
            policy = ai_policy(app.config)
            return {**personal.status(personal_service(), who.id, who.role_ids), 'enabled': policy.enabled,
                    'providers': providers_for(app).listing(policy)}
        return answer(work)

    @api.route('/cdeadmin/ai/personal', methods=['POST'])
    @pga_login_required
    def personal_ensure():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            from . import personal
            who = request_actor()
            if 'ai.use' not in who.permissions:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.use.')
            policy = ai_policy(app.config)
            if not policy.enabled:
                raise GovernanceError('AI is not enabled by the administrator.')
            provider = str(body.get('provider') or '')
            if provider not in {p.get('id') for p in providers_for(app).listing(policy) if p.get('available')}:
                raise GovernanceError('The provider %r is not available.' % provider)
            return personal.ensure(personal_service(), who.id, who.role_ids, provider=provider,
                                   model=str(body.get('model') or ''), runtime_class=str(body.get('runtimeClass') or 'remote'),
                                   credential_ref=body.get('credentialRef') or None,
                                   classification_max=str(body.get('classificationMax') or 'INTERNAL'))
        return answer(work)

    @api.route('/cdeadmin/ai/providers/<provider_id>', methods=['PUT'])
    @pga_login_required
    def save_provider(provider_id):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            if ADMIN_PERMISSION not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
            return providers_for(app).save({**body, 'id': provider_id})
        return answer(work)

    @api.route('/cdeadmin/ai/providers/<provider_id>', methods=['DELETE'])
    @pga_login_required
    def remove_provider(provider_id):
        def work():
            if ADMIN_PERMISSION not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
            return {'removed': providers_for(app).remove(provider_id)}
        return answer(work)

    # -- the model --------------------------------------------------------------------------------------------------------------
    @api.route('/cdeadmin/ai/models/test', methods=['POST'])
    @pga_login_required
    def test_model():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            permissions = _permissions(app, current_user)
            if 'ai.manage_model_profiles' not in permissions:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.manage_model_profiles.')
            model = source_for(body).get('cdeadmin.ai_interface.model_profile.v1', str(body.get('modelProfileId') or ''))
            if not model['enabled']:
                raise GatewayError('model_disabled', 'The model profile is disabled.')
            return gateway_for(app).test(model, user_id=current_user.id, holder=body.get('holder'))
        return answer(work)

    def question(actor, body):
        """One governed question, asked for ``actor`` (id, role ids, permissions). A person's ask and each turn of a
        background run are this same function, so a turn has every admission a question has."""
        permissions = actor.permissions
        if 'ai.use' not in permissions:
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.use.')
        source = source_for(body, actor)
        assistant = str(body.get('assistantId') or '')
        if not assistant:                                  # a session names no assistant: the project's only one is used
            keys = source.asset_keys('cdeadmin.ai.v1')
            if len(keys) != 1:
                raise GovernanceError('Name the assistant: this project has %d.' % len(keys))
            assistant = keys[0]
        content = load_assistant(source, assistant)
        loaded = load_agent(source, str(body.get('agentProfileId') or ''))
        model, data_policy = loaded['modelProfile'], loaded['dataPolicy']
        requested = body.get('mode')
        mode = INTERFACE_MODES.get(requested, requested) or content['sessionPolicy']['defaultMode']
        items = body.get('contextItems') or []
        scopes = {item['id']: item for item in content['savedContextRefs']}
        levels = [scopes[i['scopeId']]['sensitivity'] for i in items if isinstance(i, dict) and i.get('scopeId') in scopes]
        judged = {'agentProfile': loaded['agentProfile'], 'modelProfile': model, 'connectorProfile': {}}
        operation = {'riskClass': 'R0', 'commandId': 'ai.session.ask', 'modelVisibleContent': {
            'classification': {'public': 'PUBLIC', 'internal': 'INTERNAL', 'sensitive': 'CONFIDENTIAL',
                               'restricted': 'RESTRICTED'}[max(levels, key=['public', 'internal', 'sensitive',
                                                                            'restricted'].index) if levels else 'public']}}
        for answer_ in (emergency_for(app).authority(operation, judged),
                        small_authorities()['modelHealth'](operation, judged, model=model),
                        small_authorities()['dataEgress'](operation, judged, model=model, dataPolicy=data_policy)):
            if not answer_['allowed']:
                raise GatewayError('provider_not_allowed' if 'locality' in answer_['reason'] else 'not_permitted',
                                   answer_['reason'])
        conversations, conversation = conversations_for(app), body.get('conversationId')
        project, agent = str(body.get('projectKey') or ''), str(body.get('agentProfileId') or '')
        if conversation:                                   # the host's record of the earlier turns, not the page's
            history = conversations.history(conversation, actor.id, project=project, agent=agent)
        else:
            history = []
        user_permissions = permissions
        approval_policy = source.get('cdeadmin.ai_interface.approval_policy.v1', loaded['agentProfile']['approvalPolicyRef'])
        published = tool_catalog_for(app).publish(user_permissions=user_permissions, tool_policy=loaded['toolPolicy'],
                                                  approval_policy=approval_policy)
        tools = tool_loop.offered(published, content['sessionPolicy']) if mode in ('ask', 'explain') else {}
        budget = loaded['budgetPolicy']
        limit = min(tool_loop.MAX_CALLS, budget.get('maxToolCallsPerTurn') or 0)

        def ask_model(**extra):
            return gateway_for(app).ask(content=content, mode=mode, prompt=body.get('prompt'), context_items=items,
                                        permissions=permissions, model_profile=model, user_id=actor.id,
                                        holder=body.get('holder'), history=history, **extra)

        # what this question may read of the rows of its own results (row_egress.py), decided from the data policy
        row_egress = RowEgress(handles=handles_for(app), events=events_for(app), user_id=actor.id, project=project,
                         model=model, data_policy=data_policy, judged=judged,
                         data_egress=small_authorities()['dataEgress'], column_rules=column_rules_for(app))

        def discover(command_id, arguments):
            seen = lambda connector: connector_visible_to(app, actor.id, connector)   # noqa: E731
            if command_id == 'ai.discovery.search':
                return discovery_for(app).search(project, arguments['text'], visible=seen, limit=arguments.get('limit', 20))
            return discovery_for(app).describe(project, arguments['connectorId'], arguments['name'], visible=seen,
                                               schema=arguments.get('schema'))

        def invoke(command_id, arguments):
            value = tool_catalog_for(app).invoke(
                command_id, arguments, user_id=actor.id, user_permissions=user_permissions,
                tool_policy=loaded['toolPolicy'], context_for=lambda connector_id: query_context(body, connector_id, actor),
                read_result=row_egress.read, discover=discover)
            row_egress.note(value)
            handle = value.get('resultHandle')
            if isinstance(handle, dict):                   # a model is shown a result's shape, never its rows
                value = {**{k: v for k, v in value.items() if k != 'resultHandle'}, 'resultHandle': {
                    k: handle[k] for k in ('handleId', 'resultType', 'rowCount', 'byteCount', 'schemaSummary',
                                           'classification') if k in handle}}
            return value

        def admit(command_id, value):
            handle = value.get('resultHandle') if isinstance(value, dict) else None
            level = handle['classification'] if isinstance(handle, dict) and 'classification' in handle else 'INTERNAL'
            seen = small_authorities()['dataEgress']({'riskClass': 'R0', 'commandId': 'ai.session.ask',
                                                      'modelVisibleContent': {'classification': level}}, judged,
                                                     model=model, dataPolicy=data_policy)
            return None if seen['allowed'] else seen['reason']

        turns, turn = turns_for(app), body.get('turnId')
        if turn:
            turns.begin(turn, actor.id)
        try:
            result, made, stopped = tool_loop.run(
                ask=ask_model, tools=tools if limit else {}, invoke=invoke, admit=admit, max_calls=limit,
                cancelled=(lambda: turns.cancelled(turn, actor.id)) if turn else (lambda: False))
            if turn and turns.cancelled(turn, actor.id):
                raise GovernanceError('The AI turn was cancelled.')      # not recorded, not returned
        finally:
            if turn:
                turns.end(turn, actor.id)
        result = {**{k: v for k, v in result.items() if k != 'toolCalls'}, 'toolCallsMade': made,
                  **({'toolLoopStopped': stopped} if stopped else {})}
        if conversation or body.get('conversation'):
            conversation = conversation or conversations.start()
            conversations.record(conversation, actor.id, project=project, agent=agent, assistant=assistant,
                                 mode=mode, prompt=body.get('prompt'), result=result)
            result = {**result, 'conversationId': conversation}
        return result

    @api.route('/cdeadmin/ai/ask', methods=['POST'])
    @pga_login_required
    def ask():
        """A governed question: the admissions of the gateway, then the emergency state, the model's health and the data
        policy's egress rule. The host loads the assistant, the agent and its policies; the page supplies the prompt and
        the context items (data, never scopes or policy)."""
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            return question(request_actor(), body)
        return answer(work)

    # -- bounded background runs (background.py) ------------------------------------------------------------------------------
    def background_prompt(goal, turn, max_turns, prior):
        head = 'Background run, turn %d of %d. Goal: %s' % (turn, max_turns, goal)
        return head + ('' if turn == 1 else '\nContinue toward the goal; your earlier turns are in this conversation. '
                                            'Answer without further tool calls when it is done.')

    @api.route('/cdeadmin/ai/background/start', methods=['POST'])
    @pga_login_required
    def background_start():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            actor = request_actor()
            if 'ai.use' not in actor.permissions:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks ai.use.')
            loaded = load_agent(source_for(body, actor), str(body.get('agentProfileId') or ''))
            project, agent_id = str(body.get('projectKey') or ''), str(body.get('agentProfileId') or '')
            goal = body.get('goal')
            holder = {}

            def take_turn(*, run_id, turn, max_turns, prior):
                with app.app_context():
                    who = load_actor(app, actor.id)
                    ask = {'projectKey': project, 'agentProfileId': agent_id, 'mode': 'ask', 'turnId': 'bg-' + run_id,
                           'assistantId': body.get('assistantId'), 'holder': body.get('holder'),
                           'contextItems': body.get('contextItems') or [], 'prompt': background_prompt(goal, turn, max_turns, prior)}
                    if holder.get('conversationId'):
                        ask['conversationId'] = holder['conversationId']
                    else:
                        ask['conversation'] = True
                    result = question(who, ask)
                holder['conversationId'] = result.get('conversationId') or holder.get('conversationId')
                output = result.get('output') or {}
                proposed = bool(result.get('proposedToolInvocations')) or output.get('type') in (
                    'multi_step_plan', 'proposed_command', 'proposed_task')
                status = ('approval_required' if proposed else
                          'continue' if result.get('toolLoopStopped') == 'limit' else 'completed')
                return {'status': status, 'summary': str(output.get('text') or ''),
                        'toolCallsMade': len(result.get('toolCallsMade') or [])}
            started = background_for(app).start(
                user_id=actor.id, project=project, agent=loaded['agentProfile'], tool_policy=loaded['toolPolicy'],
                budget=loaded['budgetPolicy'], goal=goal, max_minutes=body.get('maxMinutes'),
                stop_on_approval=body.get('stopOnApproval'), take_turn=take_turn,
                stop=lambda: [turns_for(app).cancel('bg-' + run, actor.id) for run in [holder.get('run')] if run])
            holder['run'] = started['runId']
            return started
        return answer(work)

    @api.route('/cdeadmin/ai/background', methods=['GET'])
    @pga_login_required
    def background_list():
        return answer(lambda: {'runs': background_for(app).listing(current_user.id, request.args.get('projectKey') or '')})

    @api.route('/cdeadmin/ai/background/<run_id>', methods=['GET'])
    @pga_login_required
    def background_state(run_id):
        return answer(lambda: background_for(app).state(run_id, current_user.id, administrator=administrator()))

    @api.route('/cdeadmin/ai/background/<run_id>/cancel', methods=['POST'])
    @pga_login_required
    def background_cancel(run_id):
        return answer(lambda: background_for(app).cancel(run_id, current_user.id, administrator=administrator()))

    @api.route('/cdeadmin/ai/ask/cancel', methods=['POST'])
    @pga_login_required
    def ask_cancel():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return answer(lambda: turns_for(app).cancel(body.get('turnId'), current_user.id))

    @api.route('/cdeadmin/ai/conversations', methods=['GET'])
    @pga_login_required
    def conversation_list():
        return answer(lambda: {'conversations': conversations_for(app).listing(
            current_user.id, request.args.get('projectKey') or '')})

    @api.route('/cdeadmin/ai/conversations/<conversation_id>/close', methods=['POST'])
    @pga_login_required
    def conversation_close(conversation_id):
        return answer(lambda: conversations_for(app).close(conversation_id, current_user.id))

    @api.route('/cdeadmin/ai/conversations/<conversation_id>', methods=['GET'])
    @pga_login_required
    def conversation_turns(conversation_id):
        return answer(lambda: {'conversationId': conversation_id,
                               'turns': conversations_for(app).turns(conversation_id, current_user.id)})

    @api.route('/cdeadmin/ai/column-rules', methods=['GET'])
    @pga_login_required
    def column_rule_list():
        project = request.args.get('projectKey') or ''
        return answer(lambda: {'projectKey': project, 'rules': column_rules_for(app).rules(project)})

    @api.route('/cdeadmin/ai/column-rules', methods=['POST'])
    @pga_login_required
    def column_rule_change():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            if ADMIN_PERMISSION not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
            return column_rules_for(app).change(body.get('projectKey'), current_user.id, action=body.get('action'),
                                                connector_id=body.get('connectorId'), column=body.get('column'),
                                                sensitive=body.get('sensitive', True))
        return answer(work)

    @api.route('/cdeadmin/ai/discovery', methods=['GET'])
    @pga_login_required
    def discovery_status():
        project = request.args.get('projectKey') or ''
        return answer(lambda: {'projectKey': project, 'connectors': [
            item for item in discovery_for(app).status(project)
            if connector_visible_to(app, current_user.id, item['connectorId'])]})

    @api.route('/cdeadmin/ai/discovery/refresh', methods=['POST'])
    @pga_login_required
    def discovery_refresh():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            if ADMIN_PERMISSION not in _permissions(app, current_user):
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
            connector = platform_value(body.get('connectorId'), 'AI discovery connector', 256)
            profile = connectors_for(app).get(connector)['profile']
            return discovery.refresh(
                discovery_for(app), queries=queries_for(app), handles=handles_for(app), project=body.get('projectKey'),
                user_id=current_user.id, connector_id=connector, dialect_id=profile.get('dialectId'),
                environment=platform_value(body.get('environment'), 'AI discovery environment', 256),
                context=query_context(body, connector))
        return answer(work)

    @api.route('/cdeadmin/ai/emergency', methods=['GET'])
    @pga_login_required
    def emergency_state():
        return answer(lambda: emergency_for(app).snapshot())

    @api.route('/cdeadmin/ai/emergency', methods=['POST'])
    @pga_login_required
    def emergency_action():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400

        def work():
            control, user, reason = emergency_for(app), human(), body.get('reason')
            action = body.get('action')
            if action == 'configure':
                return control.configure(module_enabled=body.get('moduleEnabled'), writes_enabled=body.get('writesEnabled'),
                                         standing_approvals_enabled=body.get('standingApprovalsEnabled'),
                                         reason=reason, user=user)
            if action == 'disable_all':
                return control.disable_all(reason=reason, user=user, scope=body.get('scope'))
            if action == 'disable_writes':
                return control.disable_writes(reason=reason, user=user)
            if action == 'invalidate_approvals':
                return control.invalidate_approvals(reason=reason, user=user)
            if action == 'force_reauthorization':
                return control.force_reauthorization(reason, user)
            if action == 'kill_runs':
                return {'killed': control.kill_runs(reason=reason, user=user, scope=body.get('scope'))}
            switches = {'models_disabled': control.set_models_disabled, 'agents_revoked': control.set_agents_revoked,
                        'credentials_revoked': control.set_credentials_revoked, 'commands_disabled': control.set_commands_disabled}
            if action in switches:
                return switches[action](body.get('refs'), body.get('on'), reason, user)
            raise GovernanceError('Unknown AI emergency action.')
        return answer(work)

    app.register_blueprint(api)
