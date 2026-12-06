/////////////////////////////////////////////////////////////
// CDEadmin bounded background AI runs, host-backed.
//
// The host runs the turns, keeps the clock and the limits (from the agent's stored tool and budget policies, capped by
// the site), and goes on whether or not this page stays open. A turn is one governed question, so a run can read and
// prepare but never change anything; a run offered a change stops for approval. This service sends the goal, the agent's
// id and a duration, follows the run by polling, and shows what the host reports. A host restart ends a run (it is
// reported as failed, interrupted).
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

export class AIHostBackgroundRuns {
  constructor({host, poll=2000, setTimer=setTimeout, clearTimer=clearTimeout}={}) {
    if(!host || typeof host.startBackground !== 'function') throw new TypeError(
      'The host background runs require the AI host client.');
    this.host = host; this.poll = poll; this.setTimer = setTimer; this.clearTimer = clearTimer;
    this.runs = new Map(); this.timers = new Set();
  }

  async start(input, context={}) {
    const projectKey = platformValue(input.projectId ?? context.projectId, 'AI project', 256);
    const agentProfileId = platformValue(input.agentProfile?.profileId ?? input.agentProfileRef, 'AI agent profile', 256);
    const started = await this.host.startBackground({projectKey, agentProfileId}, {
      goal: platformValue(input.goal, 'AI background goal', 8000), maxMinutes: input.maxMinutes,
      stopOnApproval: input.stopOnApproval,
      contextItems: (input.contextRefs ?? []).map((scopeId) => ({scopeId}))});
    this.runs.set(started.runId, immutable({...started, projectKey, agentProfileId, goal: input.goal}));
    this._follow(started.runId);
    return immutable({schema: 'cdeadmin.ai-run-ref.v1', runId: started.runId, taskRef: started.runId,
      agentProfileRef: agentProfileId, state: 'running'});
  }

  // read the host's list of this person's runs in a project (what survives a page reload)
  async refresh(projectId) {
    const answer = await this.host.backgroundRuns(platformValue(projectId, 'AI project', 256));
    for(const run of answer.runs ?? []) this.runs.set(run.runId, immutable({...this.runs.get(run.runId), ...run}));
    return [...this.runs.values()];
  }

  _follow(runId) {
    const step = async () => {
      let shown;
      try { shown = await this.host.backgroundRun(runId); } catch(error) { return; }
      this.runs.set(runId, immutable({...this.runs.get(runId), ...shown}));
      if(shown.state !== 'running') return;
      const timer = this.setTimer(() => { this.timers.delete(timer); step(); }, this.poll);
      this.timers.add(timer);
    };
    step();
  }

  async cancel(runId) {
    const answer = await this.host.cancelBackground(runId);
    this._follow(runId);
    return Boolean(answer?.cancelled);
  }

  dispose() { this.timers.forEach((timer) => this.clearTimer(timer)); this.timers.clear(); }
}
