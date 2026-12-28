/*
 * Scheduling a saved pipeline to run unattended (docs/DATA_DEVELOPER.md DD-ETL): authorise with the name typed and the effect acknowledged, and see how it is going.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import UnattendedSchedule from 'sources/cdeadmin_ui/modules/data_developer/UnattendedSchedule';

const Block = withTheme(UnattendedSchedule);
const active = {id: 's1', status: 'active', pause_reason: null, schedule: {expression: '0 3 * * *', timezone: 'UTC'}, next: ['2026-12-28T03:00:00Z'], last_state: 'done', last_run_at: '2026-12-27T03:00:00Z',
  consecutive_failures: 0, servers: [{endpoint_id: 'e1', primary: true, writes: true, unattended: true, expires_at: '2027-01-26T00:00:00Z'}, {endpoint_id: 'e2', primary: false, writes: false, unattended: true, expires_at: '2027-01-26T00:00:00Z'}],
  occurrences: [{scheduled_for: '2026-12-27T03:00:00Z', state: 'delivered', error: null}]};
const info = (over = {}) => ({available: true, schedule: null, can_schedule: true, can_run: true, ...over});
const client = (first, over = {}) => ({scheduleGet: jest.fn().mockResolvedValue(first), scheduleAuthorize: jest.fn().mockResolvedValue({}), scheduleAct: jest.fn().mockResolvedValue({}), ...over});

describe('UnattendedSchedule', () => {
  it('authorises only with the target name typed and the effect acknowledged', async () => {
    const c = client(info());
    render(<Block client={c} id="p1" noun="pipeline" typedLabel="Type the name of the target database to confirm" ack={{key: 'replace', label: 'I know every run replaces every row of the target table'}} />);
    const go = await screen.findByRole('button', {name: 'Authorise and schedule'});
    expect(go).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the target database to confirm'), {target: {value: 'reportdb'}});
    expect(go).toBeDisabled();
    fireEvent.click(screen.getByLabelText('I know every run replaces every row of the target table'));
    expect(go).not.toBeDisabled();
    fireEvent.click(go);
    await waitFor(() => expect(c.scheduleAuthorize).toHaveBeenCalledWith('p1', {schedule: {expression: '0 3 * * *', timezone: 'UTC'}, days: 30, acknowledged: {replace: true}, typed: 'reportdb', name: undefined}));
  });
  it('shows the schedule, when it runs next, the authority of each server and how the last run ended', async () => {
    const c = client(info({schedule: active}));
    render(<Block client={c} id="p1" noun="pipeline" typedLabel="Type the name of the target database to confirm" ack={{key: 'replace', label: 'I know every run replaces every row of the target table'}} />);
    expect(await screen.findByText('Active: 0 3 * * * (UTC)')).toBeInTheDocument();
    expect(screen.getByText(/Next runs: 2026-12-28T03:00:00Z/)).toBeInTheDocument();
    expect(screen.getByText(/Target \(may write\): authorised until 2027-01-26/)).toBeInTheDocument();
    expect(screen.getByText(/Source: authorised until/)).toBeInTheDocument();
    expect(screen.getByText(/Last run: done 2026-12-27T03:00:00Z, 0 failure\(s\) in a row/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Run once now'}));
    await waitFor(() => expect(c.scheduleAct).toHaveBeenCalledWith('run_now', 'p1'));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Pause'})).not.toBeDisabled());
    fireEvent.click(screen.getByRole('button', {name: 'Pause'}));
    await waitFor(() => expect(c.scheduleAct).toHaveBeenCalledWith('pause', 'p1'));
  });
  it('says why a schedule is paused and offers to resume it', async () => {
    const c = client(info({schedule: {...active, status: 'paused', pause_reason: 'outcome_unknown', next: []}}));
    render(<Block client={c} id="p1" noun="pipeline" typedLabel="Type the name of the target database to confirm" ack={{key: 'append', label: 'I know every run adds its rows again'}} />);
    expect(await screen.findByText(/a run has an unknown outcome/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Run once now'})).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Resume'}));
    await waitFor(() => expect(c.scheduleAct).toHaveBeenCalledWith('resume', 'p1'));
    expect(screen.getByLabelText('I know every run adds its rows again')).toBeInTheDocument();
  });
  it('asks for nothing to be typed or acknowledged for a read-only server observation, and names it', async () => {
    const c = client(info());
    render(<Block client={c} id="3" name="Production" noun="server observation" />);
    const go = await screen.findByRole('button', {name: 'Authorise and schedule'});
    expect(go).not.toBeDisabled();
    expect(screen.queryByLabelText(/Type the name/)).toBeNull();
    fireEvent.click(go);
    await waitFor(() => expect(c.scheduleAuthorize).toHaveBeenCalledWith('3', {schedule: {expression: '0 3 * * *', timezone: 'UTC'}, days: 30, acknowledged: {}, typed: undefined, name: 'Production'}));
  });
  it('says why a flow that stopped on a change of columns is paused', async () => {
    const c = client(info({schedule: {...active, status: 'paused', pause_reason: 'flow_stopped', next: []}}));
    render(<Block client={c} id="f1" noun="capture flow" />);
    expect(await screen.findByText(/Choose Add or Ignore, then resume/)).toBeInTheDocument();
  });
  it('says so where unattended runs are not configured, and offers nothing without the permission', async () => {
    const off = client({available: false, schedule: null, can_schedule: false, can_run: false});
    const {unmount} = render(<Block client={off} id="p1" />);
    expect(await screen.findByText(/Unattended runs are not available/)).toBeInTheDocument();
    unmount();
    render(<Block client={client(info({can_schedule: false, can_run: false}))} id="p1" />);
    expect(await screen.findByText('Scheduling this needs a permission you do not hold.')).toBeInTheDocument();
  });
  it('sets the lag limit of a replication schedule, or clears it to use the server\'s', async () => {
    const c = client(info({schedule: active, lag: {schedule: 30, server: 60}}), {scheduleLimit: jest.fn().mockResolvedValue({})});
    render(<Block client={c} id="1" noun="server observation" />);
    const field = await screen.findByLabelText(/Lag limit for this schedule/);
    expect(field).toHaveValue('30');
    fireEvent.change(field, {target: {value: '90'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save the lag limit'}));
    await waitFor(() => expect(c.scheduleLimit).toHaveBeenCalledWith('1', 90));
    fireEvent.change(await screen.findByLabelText(/Lag limit for this schedule/), {target: {value: ''}});
    fireEvent.click(screen.getByRole('button', {name: 'Save the lag limit'}));
    await waitFor(() => expect(c.scheduleLimit).toHaveBeenLastCalledWith('1', null));
  });
});
