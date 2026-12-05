/////////////////////////////////////////////////////////////
// CDEadmin AI emergency control, host-backed.
//
// The host holds the emergency state and carries out the administrator's actions (it checks ai.admin and refuses an AI
// principal). This control sends each action and then shows the host's state. The page's own emergency service is kept as a
// read-only mirror of the host's state for the paths that still decide in the page (it is never changed except from the
// host's answer), and for the registry of runs those paths start.
/////////////////////////////////////////////////////////////

import {immutable} from '../../platform/serviceUtils';
import {AIEmergencyControlService} from './AIEmergencyControlService';

export class AIHostEmergencyControl {
  constructor({host, local=new AIEmergencyControlService()}={}) {
    if(!host || typeof host.emergencyAction !== 'function') throw new TypeError(
      'The host emergency control requires the AI host client.');
    this.host = host; this.local = local;
    this.known = false;
  }

  _apply(state) {
    const mirror = this.local.state;
    Object.assign(mirror, {moduleEnabled: state.moduleEnabled, writesEnabled: state.writesEnabled,
      standingApprovalsEnabled: state.standingApprovalsEnabled,
      disabledModelRefs: new Set(state.disabledModelRefs), revokedAgentRefs: new Set(state.revokedAgentRefs),
      revokedCredentialRefs: new Set(state.revokedCredentialRefs), disabledCommandIds: new Set(state.disabledCommandIds)});
    this.local.approvalRevision = state.approvalRevision;
    this.local.toolCatalogRevision = state.toolCatalogRevision;
    this.local.reauthorizationRevision = state.reauthorizationRevision;
    this.known = true;
  }

  async refresh() { this._apply(await this.host.emergency()); return this.snapshot(); }
  snapshot() { return this.local.snapshot(); }
  approvalEpoch() { return this.local.approvalEpoch(); }

  async _act(action, body) {
    const answer = await this.host.emergencyAction(action, body);
    await this.refresh();
    return answer;
  }

  async configure(input) {
    await this._act('configure', {moduleEnabled: input.moduleEnabled, writesEnabled: input.writesEnabled,
      standingApprovalsEnabled: input.standingApprovalsEnabled, reason: input.reason});
    return this.snapshot();
  }
  async disableAll(input) { await this._act('disable_all', {reason: input?.reason, scope: input?.scope}); return this.snapshot(); }
  async disableWrites(input) { await this._act('disable_writes', {reason: input?.reason}); return this.snapshot(); }
  async invalidateApprovals(input) { await this._act('invalidate_approvals', {reason: input?.reason}); return this.snapshot(); }
  async forceReauthorization(reason) { await this._act('force_reauthorization', {reason}); return this.snapshot(); }
  async killRuns(input) { const answer = await this._act('kill_runs', {reason: input?.reason, scope: input?.scope}); return immutable(answer.killed); }
  async setModelsDisabled(refs, on, reason) { await this._act('models_disabled', {refs, on, reason}); return this.snapshot(); }
  async setAgentsRevoked(refs, on, reason) { await this._act('agents_revoked', {refs, on, reason}); return this.snapshot(); }
  async setCredentialsRevoked(refs, on, reason) { await this._act('credentials_revoked', {refs, on, reason}); return this.snapshot(); }
  async setCommandsDisabled(refs, on, reason) { await this._act('commands_disabled', {refs, on, reason}); return this.snapshot(); }

  // Held by the page for the paths that still run there; fail closed until the host's state has been read once.
  registerRun(runId, cancel, scope) { return this.local.registerRun(runId, cancel, scope); }
  clearToolCatalogs(clear, reason, context) { return this.local.clearToolCatalogs(clear, reason, context); }
  authorizationCheck(request) {
    if(!this.known) return immutable({allowed: false, reason: 'The AI emergency state has not been read from the host.',
      evidenceRef: null});
    return this.local.authorizationCheck(request);
  }
}
