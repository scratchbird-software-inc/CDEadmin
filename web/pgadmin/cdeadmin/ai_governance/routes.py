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
from .authorization import AIAuthorization, Authorities
from .common import GovernanceError
from .events import EventStore, StoredDecisionLog
from .plans import PlanLifecycle
from .profiles import ProfileNotFound, ProjectProfileSource, load_context, load_plan

EXTENSION_KEY = 'cdeadmin_ai_authorization'
EVENTS_KEY = 'cdeadmin_ai_events'
APPROVALS_KEY = 'cdeadmin_ai_approvals'
PLANS_KEY = 'cdeadmin_ai_plans'
ADMIN_PERMISSION = 'ai.admin'


def events_for(app) -> EventStore:
    """The one append-only event log of the process (``ai.fdb``)."""
    if EVENTS_KEY not in app.extensions:
        app.extensions[EVENTS_KEY] = EventStore()
    return app.extensions[EVENTS_KEY]


def approvals_for(app) -> ApprovalService:
    if APPROVALS_KEY not in app.extensions:
        app.extensions[APPROVALS_KEY] = ApprovalService(events_for(app))
    return app.extensions[APPROVALS_KEY]


def plans_for(app) -> PlanLifecycle:
    """The plan lifecycle. Its step validator and context-revision authority fail closed until connectors exist."""
    if PLANS_KEY not in app.extensions:
        app.extensions[PLANS_KEY] = PlanLifecycle(events_for(app), approvals_for(app))
    return app.extensions[PLANS_KEY]


def authorization_for(app) -> AIAuthorization:
    """The one authorization authority of the process (it holds the single-use decisions).

    Only the authorities that exist on the host are supplied; the rest deny."""
    existing = app.extensions.get(EXTENSION_KEY)
    if existing is None:
        existing = app.extensions[EXTENSION_KEY] = AIAuthorization(
            log=StoredDecisionLog(events_for(app)),
            authorities=Authorities({'approvalValidation': approvals_for(app).authority,
                                     'planValidation': plans_for(app).authority}))
    return existing


def _permissions(app, user) -> list[str]:
    from pgadmin.cdeadmin.workspace.shell_authority import SHELL_AUTHORITY_EXTENSION_KEY
    store = app.extensions[SHELL_AUTHORITY_EXTENSION_KEY]
    username = getattr(user, 'username', None) or getattr(user, 'email', None) or ''
    return [str(item) for item in (store.resolve_user_authorization(username, user).get('permissions') or [])]


def init_app(app) -> None:
    from flask import Blueprint, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    if 'cdeadmin_ai_governance' in app.blueprints:
        return
    api = Blueprint('cdeadmin_ai_governance', __name__)

    def source_for(body):
        from pgadmin.cdeadmin.workspace.assets import service_for_app
        return ProjectProfileSource(service_for_app(app), current_user.id, tuple(role.id for role in current_user.roles),
                                    str(body.get('projectKey') or ''))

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
        except GovernanceError as error:
            return jsonify(success=0, errormsg=str(error)), 400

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
            return authorization_for(app).evaluate(body.get('operation'), context)
        return answer(work)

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
            user=human(), context=body.get('context') if isinstance(body.get('context'), dict) else None))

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

    @api.route('/cdeadmin/ai/plans/run', methods=['POST'])
    @pga_login_required
    def start_run_route():
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.start_run(
            loaded['plan'], approval_policy=loaded['approvalPolicy'], user=human(),
            context=body.get('context') if isinstance(body.get('context'), dict) else None))

    @api.route('/cdeadmin/ai/runs/<run_id>/step', methods=['POST'])
    @pga_login_required
    def mark_step_route(run_id):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.mark_step(
            loaded['plan'], run_id, str(body.get('stepId') or ''), str(body.get('status') or ''), user=human()))

    @api.route('/cdeadmin/ai/runs/<run_id>/finish', methods=['POST'])
    @pga_login_required
    def finish_run_route(run_id):
        body = body_of()
        if body is None:
            return jsonify(success=0, errormsg='A JSON object is required.'), 400
        return plan_request(body, lambda loaded, plans: plans.finish_run(
            loaded['plan'], run_id, str(body.get('status') or ''), user=human(), error=body.get('error')))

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
                epoch = approvals_for(app).advance_epoch(reason=body.get('reason'), initiator=str(user['id']))
                return {'epoch': epoch}
            done = approvals_for(app).invalidate(plan_id=body.get('planId'), approval_ids=body.get('approvalIds'),
                                                 reason=body.get('reason'), initiator=str(user['id']))
            return {'invalidated': done}
        return answer(work)

    app.register_blueprint(api)
