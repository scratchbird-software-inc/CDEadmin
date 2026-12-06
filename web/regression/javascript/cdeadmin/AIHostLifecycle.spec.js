/////////////////////////////////////////////////////////////
// The page asks the host to decide AI plans, approvals and runs; it decides nothing itself.
/////////////////////////////////////////////////////////////

import {
  AIHostClient, AIHostError, AIHostPlanLifecycle,
} from 'sources/cdeadmin_ui/modules/ai_interface';

const plan = (overrides={}) => ({schemaVersion: 1, planId: 'plan-main', revision: 1,
  agentProfileRef: 'agent-main', status: 'draft', steps: [], ...overrides});
const view = (status, extra={}) => ({schema: 'cdeadmin.ai-plan-lifecycle.v1',
  plan: plan({status}), validations: [], budgetAssessment: null, error: null, ...extra});

function fakeHost(overrides={}) {
  const calls = [];
  const record = (name, value) => async (...args) => { calls.push([name, ...args]);
    return typeof value === 'function' ? value(...args) : value; };
  return {calls, planStatus: record('planStatus', view('draft')),
    validatePlan: record('validatePlan', view('approved')),
    approvePlan: record('approvePlan', {evidence: {approvalId: 'a-1'}, lifecycle: view('approved')}),
    rejectPlan: record('rejectPlan', view('cancelled')),
    runPlan: record('runPlan', {runId: 'run-1', steps: {}, finished: null}),
    run: record('run', {runId: 'run-1', steps: {s: 'succeeded'}, finished: {status: 'succeeded'}}),
    cancelRun: record('cancelRun', {cancelled: true}), ...overrides};
}
const assets = () => ({saved: [], save: jest.fn(async function(project, kind, value) {
  return {project, kind, value}; })});

describe('AIHostClient', () => {
  it('unwraps the host answer and reports a refusal with its category', async () => {
    const api = {get: jest.fn(async () => ({data: {success: 1, data: {ok: true}}})),
      post: jest.fn(async () => { throw {response: {status: 409, data: {success: 0,
        errormsg: 'AI plan is not approved and valid.', category: 'APPROVAL_REQUIRED'}}}; })};
    const client = new AIHostClient(api);
    expect(await client.get('runs/run-1')).toEqual({ok: true});
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/runs/run-1');
    await expect(client.runPlan({projectKey: 'p', planId: 'x'})).rejects.toMatchObject({
      name: 'AIHostError', category: 'APPROVAL_REQUIRED', status: 409,
      message: 'AI plan is not approved and valid.'});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/plans/run', {projectKey: 'p', planId: 'x'});
  });

  it('refuses a missing application API and treats success 0 as a refusal', async () => {
    expect(() => new AIHostClient(null)).toThrow(TypeError);
    const client = new AIHostClient({get: async () => ({data: {success: 0, errormsg: 'No.'}}), post: async () => ({})});
    await expect(client.get('plans')).rejects.toBeInstanceOf(AIHostError);
  });

  it('builds the run, result, authorization and connection requests', async () => {
    const api = {get: jest.fn(async () => ({data: {data: 1}})), post: jest.fn(async () => ({data: {data: 2}}))};
    const client = new AIHostClient(api);
    await client.stepResult('run 1', 'step/a'); await client.cancelRun('run-1');
    await client.authorize({projectKey: 'p', agentProfileId: 'a'}, 'c', {commandId: 'x'});
    await client.startConnection('conn-1');
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/ai/runs/run%201/results/step%2Fa');
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/runs/run-1/cancel', {});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/authorize',
      {projectKey: 'p', agentProfileId: 'a', connectorId: 'c', operation: {commandId: 'x'}});
    expect(api.post).toHaveBeenCalledWith('/cdeadmin/ai/connections/start', {connectionId: 'conn-1'});
  });
});

describe('AIHostPlanLifecycle', () => {
  const make = (overrides, store=assets()) => {
    const host = fakeHost(overrides);
    const timers = []; const lifecycle = new AIHostPlanLifecycle({host, assets: store, poll: 5,
      setTimer: (fn) => { timers.push(fn); return timers.length; }, clearTimer: jest.fn()});
    return {host, lifecycle, store, timers};
  };

  it('saves the plan as a project asset and shows the status the host reports', async () => {
    const {lifecycle, store, host} = make();
    const shown = await lifecycle.create(plan(), {projectId: 'analytics'});
    expect(store.save).toHaveBeenCalledWith('analytics', 'AIPlan', plan());
    expect(host.calls[0]).toEqual(['planStatus', {projectKey: 'analytics', agentProfileId: 'agent-main', planId: 'plan-main'}]);
    expect(shown.plan.status).toBe('draft'); expect(lifecycle.list()).toHaveLength(1);
    await expect(lifecycle.create(plan({planId: 'other'}), {})).rejects.toThrow();   // a plan needs a project
  });

  it('forwards validate, approve and reject and takes the host status, never its own', async () => {
    const {lifecycle, host} = make();
    await lifecycle.create(plan(), {projectId: 'p'});
    const seen = []; lifecycle.subscribe((value) => seen.push(value.plan.status));
    expect((await lifecycle.validate('plan-main', {approvalPolicy: {ignored: true}})).plan.status).toBe('approved');
    const approved = await lifecycle.approve('plan-main', {requirementId: 'r', method: 'confirm_each', confirmationText: ''});
    expect(approved.evidence.approvalId).toBe('a-1');
    expect((await lifecycle.reject('plan-main', 'No')).plan.status).toBe('cancelled');
    expect(seen).toEqual(['approved', 'approved', 'cancelled']);
    const names = host.calls.map((call) => call[0]);
    expect(names).toEqual(['planStatus', 'validatePlan', 'approvePlan', 'rejectPlan']);
    expect(host.calls[1][1]).toEqual({projectKey: 'p', agentProfileId: 'agent-main', planId: 'plan-main'});   // policies are never sent
    expect(host.calls[2][2]).toEqual({requirementId: 'r', method: 'confirm_each', confirmationText: ''});
  });

  it('hands the run to the host, follows it until it finishes, and refreshes the plan', async () => {
    let polls = 0;
    const {lifecycle, host, timers} = make({
      run: async () => (++polls < 2 ? {runId: 'run-1', steps: {s: 'running'}, finished: null}
        : {runId: 'run-1', steps: {s: 'succeeded'}, finished: {status: 'succeeded'}})});
    await lifecycle.create(plan(), {projectId: 'p'});
    const started = await lifecycle.execute('plan-main', {continueWhileLocked: true});
    expect(started).toMatchObject({runId: 'run-1', state: 'running', planId: 'plan-main'});
    expect(host.calls.find((call) => call[0] === 'runPlan')[2]).toEqual({continueWhileLocked: true});
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(lifecycle.runs.get('run-1').state).toBe('running');
    expect(lifecycle.get('plan-main').taskRef).toBe('run-1');
    timers.shift()(); await new Promise((resolve) => setTimeout(resolve, 0));
    expect(lifecycle.runs.has('run-1')).toBe(false);                                  // finished runs leave the monitor
    expect(host.calls.filter((call) => call[0] === 'planStatus').length).toBe(2);       // refreshed from the host
  });

  it('stops following a run it cannot read and returns the host cancel answer', async () => {
    const {lifecycle} = make({run: async () => { throw new Error('gone'); },
      cancelRun: async () => ({cancelled: false})});
    await lifecycle.create(plan(), {projectId: 'p'});
    await lifecycle.execute('plan-main');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(lifecycle.runs.has('run-1')).toBe(false);
    expect(await lifecycle.cancel('run-1')).toBe(false);
    lifecycle.dispose();
  });

  it('refuses an unknown plan and a missing host or asset authority', async () => {
    const {lifecycle} = make();
    await expect(lifecycle.validate('nope')).rejects.toThrow('Unknown AI plan');
    expect(() => new AIHostPlanLifecycle({})).toThrow(TypeError);
    expect(() => new AIHostPlanLifecycle({host: fakeHost()})).toThrow(TypeError);
  });
});
