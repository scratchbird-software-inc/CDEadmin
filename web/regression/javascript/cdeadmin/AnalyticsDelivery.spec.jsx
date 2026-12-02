/*
 * Alerts and subscriptions of a job (docs/ANALYTICS_MODULE.md AN-DLV-01 to AN-DLV-07, AN-DLV-13; mockup 28): the form model, and the dialog's rule that nothing
 * is switched on without a person seeing where it sends.
 */
import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {
  channelSummary, deliveryFromState, emptyDelivery, parseFilters, parseRecipients, problems, stateFromDelivery, stateText,
} from 'sources/cdeadmin_ui/modules/bi_jobs/deliveryModel';
import {DeliveryDialog, NotificationsDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/DeliveryDialog';
import {buildJobsTiB, buildAnalyticsMenus, TIB_HANDLERS} from 'sources/cdeadmin_ui/modules/bi_jobs/jobsTib';

const JOB = {job_id: 'j1', name: 'Sales', level: 'manage', displays: [{name: 'Orders', datasources: ['orders']}], dashboards: [{name: 'Board'}],
  datasources: [{name: 'orders', columns: [{name: 'amount'}, {name: 'region'}]}]};

describe('delivery form model', () => {
  it('builds an alert definition with only what differs from nothing, and reads it back', () => {
    const s = emptyDelivery('alert', JOB);
    Object.assign(s, {name: ' Big ', column: 'amount', value: '100', filters: 'region = EMEA\nyear = 2026'});
    const def = deliveryFromState(s);
    expect(def).toEqual({
      kind: 'alert', name: 'Big', target: {kind: 'display', name: 'Orders'}, schedule: {expression: '0 8 * * 1-5', timezone: 'UTC'},
      channels: [{type: 'in_app', recipients: [{type: 'self'}]}], filters: {region: 'EMEA', year: 2026}, fire_on: 'transition',
      condition: {type: 'metric', metric: {kind: 'column', aggregate: 'sum', column: 'amount'}, against: 'constant', operator: '>', value: 100},
    });
    const back = stateFromDelivery({id: 'd', revision: 3, definition: def});
    expect(back).toMatchObject({id: 'd', revision: 3, name: 'Big', column: 'amount', value: '100', operator: '>', filters: 'region = EMEA\nyear = 2026'});
    expect(deliveryFromState(back)).toEqual(def);
  });

  it('handles between, a row count, a results condition, and every channel with its recipients', () => {
    const s = emptyDelivery('alert', JOB);
    Object.assign(s, {name: 'N', metric: 'row_count', operator: 'between', value: '1', value2: '9', endpointId: 'e1'});
    s.channels.email = {on: true, profileId: 'smtp-main', recipients: 'me, x@partner.example'};
    s.channels.s3 = {on: true, profileId: 's3-main', objectName: 'daily'};
    s.channels.webhook = {on: true, url: 'https://hooks.example/in'};
    const def = deliveryFromState(s);
    expect(def.condition).toEqual({type: 'metric', metric: {kind: 'row_count'}, against: 'constant', operator: 'between', value: [1, 9]});
    expect(def.channels.map((c) => c.type)).toEqual(['in_app', 'email', 's3', 'webhook']);
    expect(def.channels[1].recipients).toEqual([{type: 'self'}, {type: 'email', address: 'x@partner.example'}]);
    expect(def.endpoint_id).toBe('e1');
    s.metric = 'results';
    s.resultsState = 'empty';
    expect(deliveryFromState(s).condition).toEqual({type: 'results', state: 'empty'});
    expect(parseRecipients('ME;a@b.co')).toEqual([{type: 'self'}, {type: 'email', address: 'a@b.co'}]);
    expect(parseFilters('a = 1\nbad line\nb = x y\n = z')).toEqual({a: 1, b: 'x y'});
  });

  it('says what is wrong, in words, and is quiet when the form can be sent', () => {
    const s = emptyDelivery('subscription', JOB);
    expect(problems(s)).toEqual(['Give it a name.']);
    s.name = 'Weekly';
    expect(problems(s)).toEqual([]);
    s.channels.email.on = true;
    expect(problems(s)).toEqual(expect.arrayContaining([expect.stringMatching(/choose one/), expect.stringMatching(/profile and at least one recipient/)]));
    s.endpointId = 'e1';
    Object.assign(s.channels.email, {profileId: 'p', recipients: 'me'});
    expect(problems(s)).toEqual([]);
    s.format = '';
    expect(problems(s)).toEqual([expect.stringMatching(/needs a format/)]);
    s.channels.inApp.on = false; s.channels.email.on = false;
    expect(problems(s)).toEqual([expect.stringMatching(/at least one channel/)]);
    const a = emptyDelivery('alert', JOB);
    Object.assign(a, {name: 'A', cron: '* *'});
    expect(problems(a)).toEqual(expect.arrayContaining([expect.stringMatching(/five-field/), expect.stringMatching(/column/), expect.stringMatching(/needs a number/)]));
    s.channels.webhook = {on: true, url: 'http://x'};
    expect(problems(s)).toEqual(expect.arrayContaining([expect.stringMatching(/https/)]));
  });

  it('words the state of a delivery and its channels for the list', () => {
    const on = {status: 'active', switch: {state: 'on'}, kind: 'alert', breach_state: 'breach'};
    expect(stateText(on)).toBe('breach');
    expect(stateText({...on, muted_until: 'x'})).toBe('muted');
    expect(stateText({...on, switch: {state: 'off'}})).toBe('off');
    expect(stateText({status: 'paused', pause_reason: 'repeated_failures', switch: {state: 'on'}})).toBe('paused: repeated failures');
    expect(stateText({...on, kind: 'subscription'})).toBe('scheduled');
    expect(channelSummary({format: 'csv', channels: [{type: 'in_app'}, {type: 'email'}]})).toBe('in-app, email (CSV)');
  });
});

function fakeClient(overrides = {}) {
  const item = {id: 'd1', kind: 'alert', name: 'Big', mine: true, status: 'active', switch: {state: 'off'}, schedule: {expression: '0 8 * * *', timezone: 'UTC'}, breach_state: 'unknown',
    revision: 1, next_run_at: null, condition_text: 'sum of amount > 100'};
  const detail = {...item, definition: {kind: 'alert', name: 'Big', target: {kind: 'display', name: 'Orders'}, schedule: item.schedule, channels: [{type: 'in_app', recipients: [{type: 'self'}]},
    {type: 'webhook', url: 'https://hooks.example/in'}], condition: {type: 'results', state: 'exist'}, fire_on: 'transition', filters: {}}};
  const calls = [];
  const client = {
    calls,
    deliveries: jest.fn(async () => ({items: [item]})), deliveryCatalog: jest.fn(async () => ({profiles: [], endpoints: [], webhook_hosts: []})),
    delivery: jest.fn(async () => detail), switchDelivery: jest.fn(async (id, on) => { calls.push(['switch', id, on]); item.switch = {state: on ? 'on' : 'off'}; return item; }),
    createDelivery: jest.fn(async (jobId, def) => { calls.push(['create', jobId, def]); return item; }), updateDelivery: jest.fn(), removeDelivery: jest.fn(),
    testDelivery: jest.fn(async () => ({outcome: {value: 170}, would_fire: true, message: {text: 'Alert fired'}, deliveries: [{channel: 'in_app', target: 'user:1', state: 'would_send'}]})),
    runDelivery: jest.fn(), deliveryAction: jest.fn(async () => item), deliveryHistory: jest.fn(async () => ({items: [{id: 'e1', at: '2026-12-02T08:00:00Z', trigger: 'schedule', outcome: 'breach', fired: true,
      deliveries: [{channel: 'webhook', state: 'outcome_unknown', code: 'http_error'}]}]})),
    ...overrides,
  };
  return client;
}

async function open(client, props = {}) {
  render(<DeliveryDialog open job={JOB} client={client} onClose={() => {}} {...props} />);
  await act(async () => {});
}

describe('DeliveryDialog', () => {
  it('lists the deliveries with the outward switch off, and says approving switches nothing on', async () => {
    await open(fakeClient());
    expect(screen.getByText(/Outward effects are off until switched on/)).toBeTruthy();
    expect(screen.getByRole('table', {name: 'Deliveries'}).textContent).toMatch(/Big/);
    expect(screen.getByText(/off$/, {selector: 'td'})).toBeTruthy();
  });

  it('switches a delivery on only after showing where it sends, and not when the person cancels', async () => {
    const client = fakeClient();
    await open(client);
    fireEvent.click(screen.getByLabelText('Select Big'));
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Switch on'})); });
    expect(screen.getByText(/It will send to: in-app, webhook/)).toBeTruthy();
    expect(client.switchDelivery).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', {name: 'Cancel'}));
    expect(screen.queryByText(/It will send to/)).toBeNull();
    expect(client.switchDelivery).not.toHaveBeenCalled();
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Switch on'})); });
    const confirming = screen.getAllByRole('button', {name: 'Switch on'});
    await act(async () => { fireEvent.click(confirming[confirming.length - 1]); });          // the last one is the confirmation's, after the table
    expect(client.calls).toContainEqual(['switch', 'd1', true]);
  });

  it('a viewer cannot create or switch', async () => {
    await open(fakeClient(), {job: {...JOB, level: 'view'}});
    expect(screen.getByRole('button', {name: 'New alert'}).disabled).toBe(true);
    expect(screen.getByRole('button', {name: 'New subscription'}).disabled).toBe(true);
    fireEvent.click(screen.getByLabelText('Select Big'));
    expect(screen.getByRole('button', {name: 'Switch on'}).disabled).toBe(true);
  });

  it('an editor can test but not switch on; a test shows what would be sent and says nothing was sent', async () => {
    const client = fakeClient();
    await open(client, {job: {...JOB, level: 'edit'}});
    fireEvent.click(screen.getByLabelText('Select Big'));
    expect(screen.getByRole('button', {name: 'Switch on'}).disabled).toBe(true);
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Test'})); });
    expect(screen.getByText('Nothing was sent.')).toBeTruthy();
    expect(screen.getByText(/in_app → user:1: would_send/)).toBeTruthy();
  });

  it('keeps Save disabled until the form is valid, then sends the API definition', async () => {
    const client = fakeClient();
    await open(client, {start: 'new_subscription'});
    const save = screen.getByRole('button', {name: 'Save subscription'});
    expect(save.disabled).toBe(true);
    expect(screen.getByText('Give it a name.')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Weekly pack'}});
    expect(screen.getByRole('button', {name: 'Save subscription'}).disabled).toBe(false);
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Save subscription'})); });
    expect(client.calls).toContainEqual(['create', 'j1', {
      kind: 'subscription', name: 'Weekly pack', target: {kind: 'display', name: 'Orders'}, schedule: {expression: '0 8 * * 1-5', timezone: 'UTC'},
      channels: [{type: 'in_app', recipients: [{type: 'self'}]}], format: 'csv'}]);
  });

  it('asks for the column and a number before an alert can be saved', async () => {
    await open(fakeClient(), {start: 'new_alert'});
    fireEvent.change(screen.getByLabelText('Name'), {target: {value: 'Low revenue'}});
    expect(screen.getByRole('button', {name: 'Save alert'}).disabled).toBe(true);
    expect(screen.getByText(/Choose the column the condition looks at\./)).toBeTruthy();
    expect(screen.getByText(/needs a number/)).toBeTruthy();
  });

  it('shows the history with the unknown outcome of a failed webhook', async () => {
    await open(fakeClient());
    fireEvent.click(screen.getByLabelText('Select Big'));
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'History'})); });
    expect(screen.getByRole('table', {name: 'History'}).textContent).toMatch(/webhook: outcome_unknown \(http_error\)/);
  });
});

describe('notifications and the menus', () => {
  it('lists unread notifications and marks them read', async () => {
    const client = {notifications: jest.fn(async () => ({unread: 1, items: [{id: 'n1', title: 'Alert "Big" fired', body: 'Value: 170', at: '2026-12-02T08:00:00Z', read: false}]})),
      markNotificationsRead: jest.fn(async () => ({marked: 1}))};
    render(<NotificationsDialog open client={client} onClose={() => {}} />);
    await act(async () => {});
    expect(screen.getByText('Alert "Big" fired')).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Mark all as read'})); });
    expect(client.markNotificationsRead).toHaveBeenCalledWith(null);
  });

  it('puts the delivery actions in the Job tab and the Share & Deliver menu, and shows the unread count in the label', () => {
    const handlers = Object.fromEntries(TIB_HANDLERS.map((n) => [n, jest.fn()]));
    const state = {hasJob: true, hasDisplayAny: true, level: 'manage', unread: 3};
    const {actions, ribbonTabs} = buildJobsTiB({pfx: 'analytics.i1', state, handlers});
    const job = ribbonTabs.find((t) => t.id === 'analytics.i1.tab.job');
    expect(job.groups.find((g) => g.id === 'deliver').controls.map((c) => c.id || c)).toEqual(
      expect.arrayContaining(['analytics.i1.job.new_alert', 'analytics.i1.job.new_subscription', 'analytics.i1.job.deliveries', 'analytics.i1.job.notifications']));
    expect(actions.find((a) => a.id === 'analytics.i1.job.notifications').defaultText).toBe('Notifications (3)');
    expect(buildJobsTiB({pfx: 'analytics.i1', state: {...state, unread: 0}, handlers}).actions.find((a) => a.id === 'analytics.i1.job.notifications').defaultText).toBe('Notifications');
    const menu = buildAnalyticsMenus('analytics.i1').find((m) => m.name === 'analytics-share');
    expect(menu.items.map((i) => i.id)).toEqual(expect.arrayContaining(['analytics.i1.job.deliveries', 'analytics.i1.job.notifications']));
    actions.find((a) => a.id === 'analytics.i1.job.new_alert').target.invoke();
    expect(handlers.newAlert).toHaveBeenCalled();
    expect(actions.find((a) => a.id === 'analytics.i1.job.new_alert').status).not.toBe(actions.find((a) => a.id === 'analytics.i1.job.status') && 'x');
    const viewer = buildJobsTiB({pfx: 'analytics.i1', state: {...state, level: 'view'}, handlers}).actions;
    expect(viewer.find((a) => a.id === 'analytics.i1.job.new_alert').status).not.toBe(actions.find((a) => a.id === 'analytics.i1.job.new_alert').status);
  });
});
