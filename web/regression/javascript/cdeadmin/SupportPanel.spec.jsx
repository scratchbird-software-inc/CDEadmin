/*
 * The Project Manager's Support screen (docs/PROJECT_MANAGER.md section 8.4): who is on call, the handover log, runbook links and work items. The host answers
 * (tools/tests/test_incident_support.py); mocked here.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SupportPanel from 'sources/cdeadmin_ui/modules/project_manager/SupportPanel';

const Panel = withTheme(SupportPanel);
const client = (over = {}) => ({
  onCall: jest.fn().mockResolvedValue({person: 'Ann', until: '2026-12-28T16:00:00Z', next: {person: 'Bob', starts_at: '2026-12-28T16:00:00Z'}, shifts: [{id: 's1', person: 'Ann', starts_at: '2026-12-28T08:00:00Z', ends_at: '2026-12-28T16:00:00Z', note: ''}]}),
  handover: jest.fn().mockResolvedValue({entries: [{id: 'h1', author: 'Ann', written_at: '2026-12-28T07:00:00Z', happened: 'Quiet night', still_open: 'Orders incident', next_person: 'Do not restart the replica'}],
    open_incidents: [{id: 'i1', title: 'Orders down', severity: 'high', state: 'investigating'}]}),
  runbooks: jest.fn().mockResolvedValue([{id: 'b1', title: 'Disk full', target_kind: 'alert_type', target: 'health:service', is_default: true}]),
  workItems: jest.fn().mockResolvedValue({items: [{id: 'w1', title: 'Add disk alerts', status: 'open', version: 1, kind: 'follow_up', assignee: 'Ann', due_on: '2026-12-01', overdue: true}], attention: {overdue: 1, due_soon: 0}}),
  addShift: jest.fn().mockResolvedValue({}), removeShift: jest.fn().mockResolvedValue({}), writeHandover: jest.fn().mockResolvedValue({}),
  linkRunbook: jest.fn().mockResolvedValue({}), unlinkRunbook: jest.fn().mockResolvedValue({}), createWorkItem: jest.fn().mockResolvedValue({}), updateWorkItem: jest.fn().mockResolvedValue({}),
  ...over,
});

describe('SupportPanel', () => {
  it('says who is on call and who is next, and shows the handover for the incoming person with the open incidents', async () => {
    render(<Panel client={client()} />);
    await screen.findByText(/Ann until/);
    expect(screen.getByRole('status')).toHaveTextContent('Ann until 2026-12-28T16:00:00Z · next: Bob from 2026-12-28T16:00:00Z');
    expect(await screen.findByText(/Orders down \(high, investigating\)/)).toBeInTheDocument();
    expect(screen.getByLabelText('Handover')).toHaveTextContent('Orders down (high, investigating)');
    expect(screen.getByRole('list', {name: 'Handover log'})).toHaveTextContent('The next person must know: Do not restart the replica');
    expect(screen.getByLabelText('Work items')).toHaveTextContent('1 overdue');
  });

  it('says plainly when nobody is on call', async () => {
    render(<Panel client={client({onCall: jest.fn().mockResolvedValue({person: null, shifts: []})})} />);
    expect(await screen.findByText('Nobody is on call now.')).toBeInTheDocument();
  });

  it('adds a shift, writes a handover and links a runbook with what was typed; a refusal is shown', async () => {
    const c = client({addShift: jest.fn().mockRejectedValueOnce({response: {data: {errormsg: 'That shift overlaps the shift of Bob.'}}}).mockResolvedValue({})});
    render(<Panel client={c} />);
    await screen.findByText(/Ann until/);
    fireEvent.change(screen.getByLabelText('Person'), {target: {value: 'Cy'}});
    fireEvent.change(screen.getByLabelText('From (UTC)'), {target: {value: '2026-12-28T10:00:00Z'}});
    fireEvent.change(screen.getByLabelText('To (UTC)'), {target: {value: '2026-12-28T12:00:00Z'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add shift'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('overlaps the shift of Bob');
    fireEvent.change(screen.getByLabelText('Your name'), {target: {value: 'Ann'}});
    fireEvent.change(within(screen.getByLabelText('Handover')).getAllByLabelText('What happened')[0], {target: {value: 'Replaced a disk'}});
    fireEvent.click(screen.getByRole('button', {name: 'Write handover'}));
    await waitFor(() => expect(c.writeHandover).toHaveBeenCalledWith({author: 'Ann', happened: 'Replaced a disk', still_open: '', next_person: ''}));
    fireEvent.change(screen.getByLabelText('Alert type, connection or asset'), {target: {value: 'health:host'}});
    fireEvent.change(screen.getByLabelText('Project'), {target: {value: 'p1'}});
    fireEvent.change(screen.getByLabelText('Document or notebook'), {target: {value: 'rb'}});
    fireEvent.change(screen.getByLabelText('Title'), {target: {value: 'Host down'}});
    fireEvent.click(screen.getByRole('button', {name: 'Link runbook'}));
    await waitFor(() => expect(c.linkRunbook).toHaveBeenCalledWith({target_kind: 'alert_type', target: 'health:host', project_id: 'p1', asset_id: 'rb', title: 'Host down', default: false}));
  });

  it('opens and unlinks a runbook, removes a shift and marks a work item done with the version it read', async () => {
    const c = client();
    const open = jest.fn();
    render(<Panel client={c} onOpenRunbook={open} />);
    await screen.findByText(/Ann until/);
    fireEvent.click(within(screen.getByRole('list', {name: 'Linked runbooks'})).getByRole('button', {name: 'Open'}));
    expect(open).toHaveBeenCalledWith(expect.objectContaining({id: 'b1'}));
    fireEvent.click(screen.getByRole('button', {name: 'Unlink Disk full'}));
    await waitFor(() => expect(c.unlinkRunbook).toHaveBeenCalledWith('b1'));
    await waitFor(() => expect(screen.getByRole('button', {name: 'Remove the shift of Ann'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Remove the shift of Ann'}));
    await waitFor(() => expect(c.removeShift).toHaveBeenCalledWith('s1'));
    await waitFor(() => expect(screen.getByLabelText('Done: Add disk alerts')).toBeEnabled());
    fireEvent.click(screen.getByLabelText('Done: Add disk alerts'));
    await waitFor(() => expect(c.updateWorkItem).toHaveBeenCalledWith('w1', {version: 1, status: 'done'}));
  });
});
