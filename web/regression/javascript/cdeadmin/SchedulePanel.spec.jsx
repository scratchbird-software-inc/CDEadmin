/*
 * The Project Manager's schedules screen (work_store/scheduler.py decides every rule; mocked here).
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SchedulePanel from 'sources/cdeadmin_ui/modules/project_manager/SchedulePanel';

jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));

const Panel = withTheme(SchedulePanel);
const item = {id: 's1', job: 'asset_reminders', target: '', every_minutes: 60, enabled: true, next_run_at: '2026-12-28T11:00:00Z', last_run_at: '2026-12-28T10:00:00Z', last_ok: true,
  last_result: '2 posted, 0 cleared', late: true};
const client = (over = {}) => ({
  schedules: jest.fn().mockResolvedValue({items: [item, {...item, id: 's2', job: 'asset_checks', last_ok: false, last_result: 'The job failed: RuntimeError', late: false}], jobs: ['asset_reminders', 'asset_checks', 'people_sync']}),
  addSchedule: jest.fn().mockResolvedValue({}), updateSchedule: jest.fn().mockResolvedValue({}), removeSchedule: jest.fn().mockResolvedValue({}), runSchedule: jest.fn().mockResolvedValue({}),
  ...over,
});

describe('SchedulePanel', () => {
  it('lists each chore with when it runs next, how the last run went, a late mark and a failure with its reason', async () => {
    render(<Panel client={client()} />);
    const table = await screen.findByRole('table', {name: 'Schedules'});
    await waitFor(() => expect(table).toHaveTextContent('2 posted, 0 cleared · late'));
    expect(table).toHaveTextContent('failed: The job failed: RuntimeError');
  });

  it('runs now, switches off and removes', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Run now Remind of expiring assets'}));
    await waitFor(() => expect(c.runSchedule).toHaveBeenCalledWith('s1'));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Switch off Remind of expiring assets'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Switch off Remind of expiring assets'}));
    await waitFor(() => expect(c.updateSchedule).toHaveBeenCalledWith('s1', {enabled: false}));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Remove Remind of expiring assets'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Remove Remind of expiring assets'}));
    await waitFor(() => expect(c.removeSchedule).toHaveBeenCalledWith('s1'));
  });

  it('adds a schedule with the minutes typed and shows the host\'s refusal as written', async () => {
    const c = client({addSchedule: jest.fn().mockRejectedValue({response: {data: {errormsg: 'How often is 15 minutes to 44640 minutes (31 days).'}}})});
    render(<Panel client={c} />);
    await screen.findByRole('option', {name: 'Read a people source'});
    fireEvent.change(screen.getByLabelText('Every (minutes)'), {target: {value: '5'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add schedule'}));
    await waitFor(() => expect(c.addSchedule).toHaveBeenCalledWith({job: 'asset_reminders', every_minutes: 5, target: ''}));
    expect(await screen.findByRole('alert')).toHaveTextContent('15 minutes');
  });

  it('asks for the source before a people schedule can be added', async () => {
    render(<Panel client={client()} />);
    await screen.findByRole('option', {name: 'Read a people source'});
    fireEvent.change(screen.getByLabelText('Chore'), {target: {value: 'people_sync'}});
    expect(screen.getByRole('button', {name: 'Add schedule'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Source id'), {target: {value: 'src-1'}});
    expect(screen.getByRole('button', {name: 'Add schedule'})).toBeEnabled();
  });
});
