/*
 * ETL and CDC runs end in the page; the reporter tells the host's activity journal how (docs/PROJECT_MANAGER.md PM-D12).
 */
import {PlatformEventService} from 'sources/cdeadmin_ui/platform/PlatformRegistry';
import {attachActivityReporter, ACTIVITY_RUNS_URL} from 'sources/cdeadmin_ui/platform/activityReporter';

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

describe('attachActivityReporter', () => {
  it('reports the end of an ETL run and of a CDC failure or stop, once each, with no data from the run', async () => {
    const events = new PlatformEventService(); const api = {post: jest.fn(async () => ({data: {}}))};
    attachActivityReporter({events, api});
    await events.publish('etl.run.completed', {sessionId: 's', runId: 'r1', state: 'succeeded', deliveryGuarantee: 'exactly-once'});
    await events.publish('etl.run.completed', {sessionId: 's', runId: 'r1', state: 'succeeded'});            // a repeat is not a second report
    await events.publish('etl.run.completed', {sessionId: 's', runId: 'r2', state: 'failed'});
    await events.publish('etl.run.completed', {sessionId: 's', runId: 'r3', state: 'cancelled'});
    await events.publish('cdc.run.state_changed', {sessionId: 's', runId: 'c1', state: 'streaming'});        // not an end
    await events.publish('cdc.run.state_changed', {sessionId: 's', runId: 'c1', state: 'failed'});
    await events.publish('cdc.run.state_changed', {sessionId: 's', runId: 'c2', state: 'stopped'});
    await flush();
    expect(api.post.mock.calls).toEqual([
      [ACTIVITY_RUNS_URL, {kind: 'etl', run_id: 'r1', outcome: 'ok'}],
      [ACTIVITY_RUNS_URL, {kind: 'etl', run_id: 'r2', outcome: 'failed'}],
      [ACTIVITY_RUNS_URL, {kind: 'etl', run_id: 'r3', outcome: 'cancelled'}],
      [ACTIVITY_RUNS_URL, {kind: 'cdc', run_id: 'c1', outcome: 'failed'}],
      [ACTIVITY_RUNS_URL, {kind: 'cdc', run_id: 'c2', outcome: 'info'}],
    ]);
  });

  it('never disturbs a run when the host refuses, attaches once per bus, and detaches', async () => {
    const events = new PlatformEventService(); const api = {post: jest.fn(async () => { throw new Error('offline'); })};
    const detach = attachActivityReporter({events, api});
    expect(attachActivityReporter({events, api})()).toBeUndefined();                                          // second attach is a no-op
    await expect(events.publish('etl.run.completed', {runId: 'r1', state: 'failed'})).resolves.toBeDefined();
    await flush();
    expect(api.post).toHaveBeenCalledTimes(1);
    detach();
    await events.publish('etl.run.completed', {runId: 'r9', state: 'failed'});
    await flush();
    expect(api.post).toHaveBeenCalledTimes(1);
  });
});
