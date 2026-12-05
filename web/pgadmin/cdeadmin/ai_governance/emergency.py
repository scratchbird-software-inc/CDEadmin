##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The emergency record, the live-run registry and the lock hook
(docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md sections 3.6 and 4a).

A port of the page's ``AIEmergencyControlService``. The state is **derived from events**, never held as flags:
every change is an ``ai.emergency`` event in the append-only log, and the current state is the fold of them, so
a restart forgets nothing and an administrator's action cannot be undone by editing a row.

Runs register here with a cancel callback. An emergency stop cancels them; so does locking the user's store,
**unless the run was started with the "continue while locked" choice** (owner decision, 4 December 2026): a user
may start a process and read its answer on return. The choice is made at the start of a run and recorded with
it, so nothing has to be read from the locked store later.
"""

from __future__ import annotations

import threading
from typing import Any, Callable

from .common import GovernanceError, platform_value
from .approvals import ApprovalFailure, ApprovalService
from .events import EventStore

RISK_IDS = ('R0', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7')
ADMIN_PERMISSION = 'ai.admin'
ACTIONS = ('configure', 'disable_all', 'disable_writes', 'invalidate_approvals', 'models_disabled', 'agents_revoked',
           'credentials_revoked', 'commands_disabled', 'tool_catalogs_cleared', 'force_reauthorization', 'runs_killed')


def _scope(value, label) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded array.' % label)
    result = [platform_value(item, '%s value' % label, 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


class RunRegistry:
    """Runs in progress in this process. Shared state, so every access holds the lock."""

    def __init__(self):
        self._runs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def register(self, run_id: str, cancel: Callable[[str], Any], scope_refs=(), *,
                 continue_while_locked: bool = False) -> Callable[[], None]:
        run_id = platform_value(run_id, 'AI run ID')
        if not callable(cancel):
            raise GovernanceError('AI run cancel callback is required.')
        with self._lock:
            if run_id in self._runs:
                raise GovernanceError('AI run is already registered: %s' % run_id)
            self._runs[run_id] = {'cancel': cancel, 'scope': frozenset(_scope(list(scope_refs), 'AI run scope references')),
                                  'continue': bool(continue_while_locked)}

        def unregister() -> None:
            with self._lock:
                self._runs.pop(run_id, None)
        return unregister

    def ids(self) -> list[str]:
        with self._lock:
            return sorted(self._runs)

    def _take(self, chosen) -> list[tuple[str, Callable]]:
        with self._lock:
            picked = [(run_id, run['cancel']) for run_id, run in self._runs.items() if chosen(run)]
            for run_id, _cancel in picked:
                del self._runs[run_id]
            return picked

    @staticmethod
    def _cancel_all(picked, reason: str) -> list[str]:
        killed = []
        for run_id, cancel in picked:
            try:
                cancel(reason)
            finally:
                killed.append(run_id)
        return sorted(killed)

    def kill(self, scope, reason: str) -> list[str]:
        """Cancel the runs touching any of ``scope`` (all runs when it is empty)."""
        wanted = frozenset(scope)
        return self._cancel_all(self._take(lambda run: not wanted or bool(run['scope'] & wanted)), reason)

    def cancel_run(self, run_id: str, reason: str) -> bool:
        """Cancel one run by id (the person who started it asked)."""
        with self._lock:
            run = self._runs.pop(run_id, None)
        if run is None:
            return False
        self._cancel_all([(run_id, run['cancel'])], reason)
        return True

    def on_lock(self) -> list[str]:
        """The user's store was locked: stop what was not started to continue while locked."""
        return self._cancel_all(self._take(lambda run: not run['continue']), 'The user locked the session.')


class EmergencyControl:
    """The state, the actions of an administrator, and the ``emergencyState`` authority."""

    def __init__(self, store: EventStore, approvals: ApprovalService, registry: RunRegistry | None = None, *,
                 on_reauthorize: Callable[[], Any] | None = None):
        self._store, self._approvals = store, approvals
        self.registry = registry or RunRegistry()
        self._on_reauthorize = on_reauthorize
        self._lock = threading.RLock()

    # -- state, folded from the log -------------------------------------------------------------------------------------
    def _events(self) -> list[dict[str, Any]]:
        return self._store._read('SELECT id, seq, kind, user_id, subject_id, ref_id, created_at, payload, prev_hash, '
                                 'entry_hash FROM ai_event WHERE kind = ? ORDER BY seq', ('ai.emergency',))

    def snapshot(self) -> dict[str, Any]:
        state = {'moduleEnabled': True, 'writesEnabled': True, 'standingApprovalsEnabled': True,
                 'disabledModelRefs': set(), 'revokedAgentRefs': set(), 'revokedCredentialRefs': set(),
                 'disabledCommandIds': set(), 'toolCatalogRevision': 0, 'reauthorizationRevision': 0}
        for event in self._events():
            payload = event['payload']
            action = payload['action']
            if action == 'configure':
                for field in ('moduleEnabled', 'writesEnabled', 'standingApprovalsEnabled'):
                    state[field] = payload[field]
            elif action == 'disable_all':
                state['moduleEnabled'] = False
            elif action == 'disable_writes':
                state['writesEnabled'] = False
            elif action in ('models_disabled', 'agents_revoked', 'credentials_revoked', 'commands_disabled'):
                key = {'models_disabled': 'disabledModelRefs', 'agents_revoked': 'revokedAgentRefs',
                       'credentials_revoked': 'revokedCredentialRefs', 'commands_disabled': 'disabledCommandIds'}[action]
                (state[key].update if payload['on'] else state[key].difference_update)(payload['refs'])
            elif action == 'tool_catalogs_cleared':
                state['toolCatalogRevision'] += 1
            if payload.get('reauthorize'):
                state['reauthorizationRevision'] += 1
        return {'schema': 'cdeadmin.ai-emergency-state.v1', 'moduleEnabled': state['moduleEnabled'],
                'writesEnabled': state['writesEnabled'], 'standingApprovalsEnabled': state['standingApprovalsEnabled'],
                'disabledModelRefs': sorted(state['disabledModelRefs']),
                'revokedAgentRefs': sorted(state['revokedAgentRefs']),
                'revokedCredentialRefs': sorted(state['revokedCredentialRefs']),
                'disabledCommandIds': sorted(state['disabledCommandIds']),
                'approvalRevision': self._approvals.epoch(), 'toolCatalogRevision': state['toolCatalogRevision'],
                'reauthorizationRevision': state['reauthorizationRevision']}

    # -- the administrator's actions ---------------------------------------------------------------------------------------
    @staticmethod
    def _admin(user) -> str:
        if not isinstance(user, dict):
            raise GovernanceError('AI emergency actor must be an object.')
        identity = platform_value(user.get('id'), 'AI emergency actor identity')
        if ADMIN_PERMISSION not in (user.get('permissions') or []):
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % ADMIN_PERMISSION)
        if user.get('isAIPrincipal') is True:
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'An AI/model principal cannot perform this human authority action.')
        return identity

    def _record(self, action: str, actor: str, reason: str, *, bump_approvals=False, reauthorize=False, **details):
        """Append the event, then apply what an action implies: a new approval epoch, and voiding held decisions."""
        if action not in ACTIONS:
            raise GovernanceError('Unknown AI emergency action.')
        with self._lock:
            self._store.append('ai.emergency', actor, payload={'action': action, 'reason': reason,
                                                               'reauthorize': reauthorize, **details})
            if bump_approvals:
                self._approvals.advance_epoch(reason=reason, initiator=actor)
        if reauthorize and self._on_reauthorize is not None:
            self._on_reauthorize()

    def configure(self, *, module_enabled, writes_enabled, standing_approvals_enabled, reason, user) -> dict[str, Any]:
        actor = self._admin(user)
        message = platform_value(reason, 'AI emergency-control reason', 2000)
        for name, value in (('moduleEnabled', module_enabled), ('writesEnabled', writes_enabled),
                            ('standingApprovalsEnabled', standing_approvals_enabled)):
            if not isinstance(value, bool):
                raise GovernanceError('%s must be boolean.' % name)
        before = self.snapshot()
        restricted = ((before['standingApprovalsEnabled'] and not standing_approvals_enabled)
                      or (before['writesEnabled'] and not writes_enabled)
                      or (before['moduleEnabled'] and not module_enabled))
        self._record('configure', actor, message, bump_approvals=restricted, moduleEnabled=module_enabled,
                     writesEnabled=writes_enabled, standingApprovalsEnabled=standing_approvals_enabled)
        return self.snapshot()

    def disable_all(self, *, reason, user, scope=None) -> dict[str, Any]:
        actor = self._admin(user)
        message = platform_value(reason, 'AI emergency-control reason', 2000)
        killed = self.registry.kill(_scope(scope, 'AI emergency run scope'), message)
        self._record('disable_all', actor, message, bump_approvals=True, reauthorize=True, killed=killed)
        return self.snapshot()

    def disable_writes(self, *, reason, user) -> dict[str, Any]:
        actor = self._admin(user)
        self._record('disable_writes', actor, platform_value(reason, 'AI emergency-control reason', 2000),
                     bump_approvals=True)
        return self.snapshot()

    def invalidate_approvals(self, *, reason, user) -> dict[str, Any]:
        actor = self._admin(user)
        self._record('invalidate_approvals', actor, platform_value(reason, 'AI emergency-control reason', 2000),
                     bump_approvals=True)
        return self.snapshot()

    def _set(self, action, refs, on, reason, user, *, reauthorize=False):
        actor = self._admin(user)
        message = platform_value(reason, 'AI emergency-control reason', 2000)
        values = _scope(refs, 'AI emergency %s references' % action)
        if not isinstance(on, bool):
            raise GovernanceError('The emergency switch must be boolean.')
        self._record(action, actor, message, bump_approvals=on, reauthorize=on and reauthorize, refs=values, on=on)
        return self.snapshot()

    def set_models_disabled(self, refs, disabled, reason, user):
        return self._set('models_disabled', refs, disabled, reason, user)

    def set_agents_revoked(self, refs, revoked, reason, user):
        return self._set('agents_revoked', refs, revoked, reason, user)

    def set_credentials_revoked(self, refs, revoked, reason, user):
        return self._set('credentials_revoked', refs, revoked, reason, user, reauthorize=True)

    def set_commands_disabled(self, ids, disabled, reason, user):
        return self._set('commands_disabled', ids, disabled, reason, user)

    def clear_tool_catalogs(self, reason, user, clear: Callable[[], Any] | None = None) -> dict[str, Any]:
        actor = self._admin(user)
        message = platform_value(reason, 'AI emergency-control reason', 2000)
        if clear is not None:
            clear()
        self._record('tool_catalogs_cleared', actor, message)
        return self.snapshot()

    def force_reauthorization(self, reason, user) -> dict[str, Any]:
        actor = self._admin(user)
        self._record('force_reauthorization', actor, platform_value(reason, 'AI emergency-control reason', 2000),
                     bump_approvals=True, reauthorize=True)
        return self.snapshot()

    def kill_runs(self, *, reason, user, scope=None) -> list[str]:
        actor = self._admin(user)
        message = platform_value(reason, 'AI emergency-control reason', 2000)
        killed = self.registry.kill(_scope(scope, 'AI emergency run scope'), message)
        self._record('runs_killed', actor, message, killed=killed)
        return killed

    # -- the emergencyState authority ---------------------------------------------------------------------------------------
    def authority(self, operation, context, **detail) -> dict[str, Any]:
        state = self.snapshot()
        agent, model = context.get('agentProfile') or {}, context.get('modelProfile') or {}
        connector = context.get('connectorProfile') or {}
        risk = operation.get('riskClass')
        if not state['moduleEnabled']:
            denied = 'The AI module is disabled.'
        elif model.get('profileId') in state['disabledModelRefs']:
            denied = 'The model profile is disabled.'
        elif agent.get('profileId') in state['revokedAgentRefs']:
            denied = 'The agent profile is revoked.'
        elif connector.get('credentialRef') in state['revokedCredentialRefs']:
            denied = 'The connector credential is revoked.'
        elif operation.get('commandId') in state['disabledCommandIds']:
            denied = 'The command is disabled for AI.'
        elif not state['writesEnabled'] and risk in RISK_IDS and RISK_IDS.index(risk) >= RISK_IDS.index('R4'):
            denied = 'AI live writes are disabled.'
        else:
            denied = None
        return {'allowed': denied is None, 'reason': denied or '',
                'evidenceRef': 'ai-emergency-state:%d:%d' % (state['reauthorizationRevision'], state['approvalRevision'])}
