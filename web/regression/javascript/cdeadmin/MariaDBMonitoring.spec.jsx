import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import MySQLMonitoring from 'sources/Dialogs/MySQLMonitoring';
import getApiInstance from 'sources/api_instance';
import {withTheme} from '../fake_theme';

const mockDashboard = {format: 'ddn-source-workspace@1', entry: 'dashboard.sbnd', view: 'dashboard', pages: ['dashboard'], version: 0,
  files: {'dashboard.sbnd': 'version sbnd_v1.00\n'}};
// The policy is read from the collector's own address; a dashboard comes with its data from the dashboard address.
const answer = (url, observation, dashboard = mockDashboard) => ({data: {data: url.includes('/dashboard') ? {observation, dashboard} : observation}});

jest.mock('sources/api_instance');
jest.mock('sources/cdeadmin_ui/integrations/ddn', () => ({
  HostFigure: props => <div data-testid="host-figure">{props.name}</div>,
  DDNViewerSurface: props => <div data-testid="viewer" data-read-only={props.presentation} />,
}));

const Component = withTheme(MySQLMonitoring);
describe('MariaDB dedicated monitoring controls', () => {
  let api, originalHeight;
  beforeEach(() => {
    originalHeight = window.innerHeight; window.innerHeight = 1200;
    api = {get: jest.fn(async url => answer(url, {state: 'disabled', samples: []})),
      post: jest.fn(async () => ({data: {data: {state: 'collecting'}}})),
      delete: jest.fn(async () => ({data: {data: {state: 'disabled'}}}))};
    getApiInstance.mockReturnValue(api);
  });
  afterEach(() => {window.innerHeight = originalHeight;});
  it('keeps native dashboard views display-only', async () => {
    render(<Component engine="mariadb" serverId={7} targetId="mysql:demo" />);
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/cdeadmin/api/monitoring/mariadb/dashboard?sid=7&target_id=mysql%3Ademo'));
    expect(await screen.findByTestId('viewer')).toHaveAttribute('data-read-only', 'true');
    expect(screen.queryByRole('button', {name: 'Start collection'})).toBeNull();
    expect(api.post).not.toHaveBeenCalled();
  });
  it('engine dashboards stay display-only even if policyMode is supplied', async () => {
    render(<Component engine="mariadb" engineMode policyMode />);
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/cdeadmin/api/monitoring/mariadb/dashboard'));
    expect(screen.queryByRole('button', {name: 'Start collection'})).toBeNull();
    expect(await screen.findByTestId('viewer')).toHaveAttribute('data-read-only', 'true');
    expect(api.post).not.toHaveBeenCalled();
  });
  it('opens retained trend views without changing collector policy', async () => {
    render(<Component engine="mariadb" serverId={7} targetId="mysql:demo" />);
    await waitFor(() => expect(api.get).toHaveBeenCalled());
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Display'}));
    fireEvent.click(await screen.findByRole('option', {name: 'Retained observations'}));
    expect(screen.getByText('SR-F-001406')).toBeVisible();
    expect(screen.getByRole('combobox', {name: 'Retained window'})).toBeVisible();
    expect(api.post).not.toHaveBeenCalled();
    expect(api.delete).not.toHaveBeenCalled();
  });
  it('uses registered credentials by default and validates heartbeat timeout', async () => {
    render(<Component engine="mariadb" serverId={7} targetId="mysql:demo" policyMode />);
    const start = screen.getByRole('button', {name: 'Start collection'});
    await waitFor(() => expect(start).toBeEnabled());
    expect(screen.queryByLabelText('Monitoring password')).toBeNull();
    fireEvent.click(screen.getByRole('checkbox', {name: 'Use completed refreshes as availability heartbeats'}));
    const timeout = screen.getByLabelText('Heartbeat timeout (seconds; blank uses policy default)');
    fireEvent.change(timeout, {target: {value: '9'}});
    expect(start).toBeDisabled();
    fireEvent.change(timeout, {target: {value: '20'}});
    fireEvent.click(start);
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(api.post.mock.calls[0][1]).toEqual({interval_seconds: 5, retain_samples: 120,
      lease_seconds: 3600, metadata_interval_seconds: 60, heartbeat_enabled: true, heartbeat_timeout_seconds: 20, history_enabled: false, alert_rules: []});
    await waitFor(() => expect(screen.getByRole('button', {name: 'Stop collection'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Stop collection'}));
    await waitFor(() => expect(api.delete).toHaveBeenCalled());
  });
  it('clears dedicated credentials on failure and preserves the action error after a poll', async () => {
    let poll;
    const timer = jest.spyOn(global, 'setInterval').mockImplementation(callback => {poll = callback; return 999;});
    api.post.mockRejectedValue({response: {data: {errormsg: 'Credentials unavailable'}}});
    const mounted = render(<Component engine="mariadb" serverId={7} policyMode />);
    try {
      await waitFor(() => expect(screen.getByRole('button', {name: 'Start collection'})).toBeEnabled());
      fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Monitoring credentials'}));
      fireEvent.click(await screen.findByRole('option', {name: 'Dedicated monitoring account'}));
      fireEvent.change(screen.getByLabelText('Monitoring username'), {target: {value: 'collector'}});
      fireEvent.change(screen.getByLabelText('Monitoring password'), {target: {value: 'private-fixture'}});
      fireEvent.click(screen.getByRole('checkbox', {name: 'Show password'}));
      expect(screen.getByLabelText('Monitoring password')).toHaveAttribute('type', 'text');
      fireEvent.click(screen.getByRole('button', {name: 'Start collection'}));
      await screen.findByText('Credentials unavailable');
      expect(screen.getByLabelText('Monitoring password')).toHaveValue('');
      await act(async () => {await poll();});
      expect(screen.getByText('Credentials unavailable')).toBeVisible();
      expect(api.post.mock.calls[0][1].credentials).toEqual({username: 'collector', password: 'private-fixture', role: ''});
    } finally {mounted.unmount(); timer.mockRestore();}
  });
  it('discards late policy responses and credentials when the selected database changes', async () => {
    let finish;
    api.post.mockImplementation(() => new Promise(resolve => {finish = resolve;}));
    const mounted = render(<Component engine="mariadb" serverId={7} targetId="old" policyMode />);
    await waitFor(() => expect(screen.getByRole('button', {name: 'Start collection'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Start collection'}));
    mounted.rerender(<Component engine="mariadb" serverId={7} targetId="new" policyMode />);
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/cdeadmin/api/monitoring/mariadb/7?target_id=new'));
    await act(async () => {finish({data: {data: {state: 'collecting'}}});});
    expect(screen.getByRole('button', {name: 'Start collection'})).toBeEnabled();
    expect(screen.getByRole('button', {name: 'Stop collection'})).toBeDisabled();
  });
});

describe('MariaDB monitoring policy', () => {
  it('reopens the active native policy and dedicated account without exposing a password or MySQL role host', async () => {
    const api = {get: jest.fn()};
    getApiInstance.mockReturnValue(api);
    api.get.mockResolvedValue({data: {data: {state: 'collecting', samples: [],
      policy: {interval_seconds: 20, retain_samples: 42, lease_seconds: 600, metadata_interval_seconds: 120,
        heartbeat_enabled: true, heartbeat_timeout_seconds: 40},
      authentication: {mode: 'dedicated', username: 'native-monitor', role: 'native-role'}}}});
    render(<Component engine="mariadb" serverId={7} targetId="demo" policyMode />);
    await waitFor(() => expect(screen.getByLabelText('Monitoring username')).toHaveValue('native-monitor'));
    expect(screen.getByLabelText('Monitoring role (optional)')).toHaveValue('native-role');
    expect(screen.getByLabelText('Monitoring password')).toHaveValue('');
    expect(screen.getByLabelText('Sample interval (seconds)')).toHaveValue(20);
    expect(screen.getByLabelText('Retained samples')).toHaveValue(42);
    expect(screen.getByLabelText('Collection lease (seconds)')).toHaveValue(600);
    expect(screen.getByLabelText('Use completed refreshes as availability heartbeats')).toBeChecked();
    expect(screen.getByLabelText('Monitoring username')).toBeDisabled();
    expect(screen.queryByLabelText(/default role host/)).toBeNull();
  });
});
