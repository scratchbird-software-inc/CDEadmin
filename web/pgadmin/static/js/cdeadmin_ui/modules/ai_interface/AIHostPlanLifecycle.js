/////////////////////////////////////////////////////////////
// CDEadmin AI plan lifecycle, host-backed.
//
// Same public surface the runtime used with AIPlanService, AIApprovalService and
// AIPlanExecutionService, but every decision (validation, approval, run gate, step execution, risk,
// budget, context revision) is the host's. This service saves the plan as a project asset so the host
// can load it, forwards the request, and shows what the host answered. Differences from the
// browser authorities it replaces are listed in docs/AI_HOST_AUTHORITY_DESIGN.md (step 4e).
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

const POLL_MILLISECONDS = 1000;

function scopeFor(record) {
  return {projectKey: record.projectId, agentProfileId: record.plan.agentProfileRef, planId: record.plan.planId};
}

export class AIHostPlanLifecycle {
  constructor({host, assets, now=() => new Date().toISOString(),
    poll=POLL_MILLISECONDS, setTimer=setTimeout, clearTimer=clearTimeout}={}) {
    if(!host || typeof host.validatePlan !== 'function') throw new TypeError(
      'The host plan lifecycle requires the AI host client.');
    if(!assets || typeof assets.save !== 'function') throw new TypeError(
      'The host plan lifecycle requires the AI asset authority.');
    this.host = host; this.assets = assets; this.now = now; this.poll = poll;
    this.setTimer = setTimer; this.clearTimer = clearTimer;
    this.plans = new Map(); this.listeners = new Set(); this.runs = new Map(); this.timers = new Set();
  }

  subscribe(listener) { this.listeners.add(listener); return () => this.listeners.delete(listener); }
  _publish(record) { const view = this._view(record); this.listeners.forEach((listener) => listener(view)); return view; }
  _record(planId) {
    const record = this.plans.get(String(planId));
    if(!record) throw new Error(`Unknown AI plan: ${planId}`);
    return record;
  }
  _view(record) {
    return immutable({...record.view, taskRef: record.runId, createdAt: record.createdAt, updatedAt: record.updatedAt});
  }
  _show(record, view) { record.view = view; record.updatedAt = this.now(); return this._publish(record); }

  /** Save the plan as a project asset (the host reads it from there) and show it as the host sees it. */
  async create(plan, context={}) {
    const projectId = platformValue(context.projectId ?? this.defaultProjectId?.(), 'AI plan project', 256);
    await this.assets.save(projectId, 'AIPlan', plan);
    const record = {projectId, plan, view: null, runId: null, createdAt: this.now(), updatedAt: this.now()};
    this.plans.set(plan.planId, record);
    return this._show(record, await this.host.planStatus(scopeFor(record)));
  }

  get(planId) { return this._view(this._record(planId)); }
  list() { return immutable([...this.plans.values()].map((record) => this._view(record))); }

  async refresh(planId) {
    const record = this._record(planId);
    return this._show(record, await this.host.planStatus(scopeFor(record)));
  }

  async validate(planId) {
    const record = this._record(planId);
    return this._show(record, await this.host.validatePlan(scopeFor(record)));
  }

  async approve(planId, input) {
    const record = this._record(planId);
    const answer = await this.host.approvePlan(scopeFor(record), input);
    this._show(record, answer.lifecycle);
    return immutable({evidence: answer.evidence, lifecycle: this._view(record)});
  }

  async reject(planId, reason) {
    const record = this._record(planId);
    return this._show(record, await this.host.rejectPlan(scopeFor(record), reason));
  }

  /** Hand the run to the host and follow it. The run goes on in the host whether or not this page stays open. */
  async execute(planId, input={}) {
    const record = this._record(planId);
    const options = input.continueWhileLocked === undefined ? {} : {continueWhileLocked: input.continueWhileLocked};
    const run = await this.host.runPlan(scopeFor(record), options);
    record.runId = run.runId;
    this.runs.set(run.runId, {runId: run.runId, taskId: run.runId, planId, state: 'running', steps: run.steps ?? {}});
    this._follow(record, run.runId);
    return immutable({schema: 'cdeadmin.ai-run-ref.v1', runId: run.runId, planId,
      planRevision: record.plan.revision, taskRef: run.runId, state: 'running'});
  }

  _follow(record, runId) {
    const step = async () => {
      let state;
      try { state = await this.host.run(runId); } catch(error) { this.runs.delete(runId); return; }
      this.runs.set(runId, {runId, taskId: runId, planId: record.plan.planId,
        state: state.finished ? 'finished' : 'running', steps: state.steps, finished: state.finished});
      if(state.finished) {
        await this.refresh(record.plan.planId).catch(() => null);
        this.runs.delete(runId); return;
      }
      const timer = this.setTimer(() => { this.timers.delete(timer); step(); }, this.poll);
      this.timers.add(timer);
    };
    step();
  }

  async cancel(runId) {
    const answer = await this.host.cancelRun(runId);
    return Boolean(answer?.cancelled);
  }

  dispose() { this.timers.forEach((timer) => this.clearTimer(timer)); this.timers.clear(); }
}
