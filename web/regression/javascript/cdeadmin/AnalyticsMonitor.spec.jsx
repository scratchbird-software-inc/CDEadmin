/*
 * The Analytics Monitor and Settings dialogs (docs/ANALYTICS_MODULE.md AN-MON-01, AN-ADM-01, AN-LIB-20). The host reads and decides
 * (tools/tests/test_bi_job_monitor.py); these tests check what the person sees and which calls the dialogs make.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {MonitorDialog, megabytes} from 'sources/cdeadmin_ui/modules/bi_jobs/MonitorDialog';
import {SettingsDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/SettingsDialog';
import {buildJobsTiB, TIB_HANDLERS} from 'sources/cdeadmin_ui/modules/bi_jobs/jobsTib';

const MB = 1024 * 1024;
const DATA = () => ({
  window: '24h', as_of: '2026-12-06T10:00:00+00:00',
  counts: {refreshes: 412, failed: 2, deliveries: 36, devices_online: 3, devices_total: 4, stale: 1},
  refresh: [
    {job_id: 'j2', job: 'Field service overview', datasource: 'work_orders', trigger: 'daily', last_refresh_at: '2026-12-06T06:00:00+00:00', state: 'stale',
      rows: 5, failure_count: 2, error: 'connection closed', next_due_at: null},
    {job_id: 'j1', job: 'Sales analysis', datasource: 'sales', trigger: 'every 15 min', last_refresh_at: '2026-12-06T09:45:00+00:00', state: 'current',
      rows: 300, failure_count: 0, error: null, next_due_at: '2026-12-06T10:00:00+00:00'}],
  queue: [{kind: 'refresh', job: 'Sales analysis', item: 'sales', job_id: 'j1', next_at: '2026-12-06T10:00:00+00:00', state: 'current'},
    {kind: 'delivery', job: 'Sales analysis', item: 'Weekly pack', job_id: 'j1', delivery_id: 'd1', next_at: '2026-12-07T08:00:00+00:00', state: 'active'},
    {kind: 'delivery', job: 'Sales analysis', item: 'Alert', job_id: 'j1', delivery_id: 'd2', next_at: null, state: 'paused: repeated_failures'}],
  failures: [{at: '2026-12-06T08:00:00+00:00', job: 'Sales analysis', item: 'Weekly pack', delivery_id: 'd1', channel: 'email', reason: 'delegation expired: paused'}],
  allowance: {trash: {used: 43 * MB, limit: 100 * MB}, results: {used: 12 * MB, limit: 100 * MB, enforced: false}},
});

function makeClient(over = {}) {
  return {monitor: jest.fn().mockResolvedValue(DATA()), refresh: jest.fn().mockResolvedValue({}), deliveryAction: jest.fn().mockResolvedValue({}),
    analyticsSettings: jest.fn().mockResolvedValue({
      keys: [{group: 'Embeds', key: 'CDEADMIN_BI_EMBED_ENABLED', meaning: 'Whether signed embeds can be switched on at all.', value: 'off', source: 'default'},
        {group: 'Dashboard server', key: 'CDEADMIN_BI_DEVICE_SECRET', meaning: 'The key that signs device tokens.', value: 'set', source: 'configured'}],
      allowance: {trash: {used: 43 * MB, limit: 100 * MB}, results: {limit: 256 * MB, enforced: false}}}), ...over};
}

const Monitor = withTheme(MonitorDialog);
const Settings = withTheme(SettingsDialog);

describe('MonitorDialog', () => {
  it('shows the summary and the refresh state with the worst first and a Retry only where it helps', async () => {
    const client = makeClient();
    render(<Monitor open client={client} onClose={jest.fn()} />);
    expect(await screen.findByLabelText('Summary')).toHaveTextContent('Refreshes 412');
    expect(screen.getByLabelText('Summary')).toHaveTextContent('Devices online 3 / 4');
    const table = await screen.findByRole('table', {name: 'Refresh state'});
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows[0]).toHaveTextContent('Field service overview');
    expect(rows[0]).toHaveTextContent('stale: connection closed');
    expect(within(rows[0]).getByRole('button', {name: 'Retry Field service overview work_orders'})).toBeInTheDocument();
    expect(rows[1]).toHaveTextContent('300 rows');
    expect(within(rows[1]).queryByRole('button')).toBeNull();
    expect(client.monitor).toHaveBeenCalledWith('24h');
  });

  it('retries a refresh through the existing route and reloads, and shows the host\'s refusal', async () => {
    const client = makeClient();
    client.refresh.mockRejectedValueOnce(new Error('The connection is not open. Open it in the Data Navigator, then try again.'));
    render(<Monitor open client={client} onClose={jest.fn()} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Retry Field service overview work_orders'}));
    expect(await screen.findByText(/connection is not open/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Retry Field service overview work_orders'}));
    await waitFor(() => expect(client.refresh).toHaveBeenCalledWith('j2', 'work_orders'));
    expect(await screen.findByText('The refresh was started.')).toBeInTheDocument();
    expect(client.monitor.mock.calls.length).toBeGreaterThanOrEqual(3);
  });

  it('lists the queue and pauses or resumes a delivery, never a refresh', async () => {
    const client = makeClient();
    render(<Monitor open client={client} onClose={jest.fn()} />);
    fireEvent.click(await screen.findByRole('tab', {name: 'Schedules'}));
    const table = await screen.findByRole('table', {name: 'Queue'});
    expect(within(table).queryByRole('button', {name: /sales/})).toBeNull();
    fireEvent.click(within(table).getByRole('button', {name: 'Pause Weekly pack'}));
    await waitFor(() => expect(client.deliveryAction).toHaveBeenCalledWith('d1', 'pause'));
    fireEvent.click(within(table).getByRole('button', {name: 'Resume Alert'}));
    await waitFor(() => expect(client.deliveryAction).toHaveBeenCalledWith('d2', 'resume'));
  });

  it('lists delivery failures with the channel and the reason, and the allowances with a percentage and an honest note', async () => {
    render(<Monitor open client={makeClient()} onClose={jest.fn()} />);
    fireEvent.click(await screen.findByRole('tab', {name: 'Delivery'}));
    expect(await screen.findByRole('table', {name: 'Delivery failures'})).toHaveTextContent('delegation expired: paused');
    fireEvent.click(screen.getByRole('tab', {name: 'Allowance'}));
    expect(screen.getByRole('progressbar', {name: 'Trash'})).toHaveAttribute('aria-valuenow', '43');
    expect(screen.getByRole('progressbar', {name: 'Result sets'})).toHaveAttribute('aria-valuenow', '12');
    expect(screen.getByText(/shown, not enforced/)).toBeInTheDocument();
  });

  it('changes the period, says when there is nothing, and says when the host cannot be read', async () => {
    const client = makeClient();
    render(<Monitor open client={client} onClose={jest.fn()} />);
    await screen.findByRole('table', {name: 'Refresh state'});
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Period'}));
    fireEvent.click(within(screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'))).getByRole('option', {name: 'Last 7 days'}));
    await waitFor(() => expect(client.monitor).toHaveBeenLastCalledWith('7d'));
    const empty = makeClient({monitor: jest.fn().mockResolvedValue({...DATA(), refresh: [], queue: [], failures: []})});
    const {unmount} = render(<Monitor open client={empty} onClose={jest.fn()} />);
    expect(await screen.findByText('No job of yours has a cached datasource yet.')).toBeInTheDocument();
    unmount();
    render(<Monitor open client={makeClient({monitor: jest.fn().mockRejectedValue(new Error('BI job request failed.'))})} onClose={jest.fn()} />);
    expect(await screen.findByText('BI job request failed.')).toBeInTheDocument();
  });

  it('opens on the allowance when asked to', async () => {
    render(<Monitor open start="allowance" client={makeClient()} onClose={jest.fn()} />);
    expect(await screen.findByRole('progressbar', {name: 'Trash'})).toBeInTheDocument();
  });

  it('writes megabytes plainly', () => {
    expect(megabytes(0)).toBe('0.0 MB');
    expect(megabytes(12 * MB)).toBe('12 MB');
    expect(megabytes(1.5 * MB)).toBe('1.5 MB');
  });
});

describe('SettingsDialog', () => {
  it('lists the keys by group with what each is now, marks defaults, and says it cannot change them', async () => {
    const client = makeClient();
    render(<Settings open client={client} onClose={jest.fn()} />);
    expect(await screen.findByText(/set by the administrator/)).toBeInTheDocument();
    const embeds = await screen.findByRole('region', {name: 'Embeds'});
    expect(within(embeds).getByText('CDEADMIN_BI_EMBED_ENABLED')).toBeInTheDocument();
    expect(embeds).toHaveTextContent('off (default)');
    expect(screen.getByRole('region', {name: 'Dashboard server'})).toHaveTextContent('set');
    expect(screen.getByRole('region', {name: 'Allowances'})).toHaveTextContent('256 MB');
    expect(screen.getByRole('region', {name: 'Allowances'})).toHaveTextContent('shown, not enforced');
    expect(screen.queryByRole('textbox')).toBeNull();                                                     // nothing here is editable
  });

  it('shows the host\'s refusal when it cannot be read', async () => {
    render(<Settings open client={makeClient({analyticsSettings: jest.fn().mockRejectedValue(new Error('BI job request failed.'))})} onClose={jest.fn()} />);
    expect(await screen.findByText('BI job request failed.')).toBeInTheDocument();
  });
});

describe('the Monitor in the Analytics bar', () => {
  it('registers Monitor and Settings in a Monitor tab and the View menu, each with a handler', () => {
    expect(TIB_HANDLERS).toEqual(expect.arrayContaining(['showMonitor', 'showAllowance', 'showSettings']));
    const calls = [];
    const handlers = Object.fromEntries(TIB_HANDLERS.map((n) => [n, () => calls.push(n)]));
    const {actions, ribbonTabs} = buildJobsTiB({pfx: 'a', state: {}, handlers});
    const tab = ribbonTabs.find((t) => t.label === 'Monitor');
    expect(tab.groups.map((g) => g.label)).toEqual(['Monitor', 'Allowance', 'Settings']);
    actions.find((a) => a.id === 'a.monitor.open').target.invoke();
    actions.find((a) => a.id === 'a.monitor.allowance').target.invoke();
    actions.find((a) => a.id === 'a.admin.settings').target.invoke();
    expect(calls).toEqual(['showMonitor', 'showAllowance', 'showSettings']);
  });
});
