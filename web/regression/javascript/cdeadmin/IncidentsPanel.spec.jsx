/*
 * The Project Manager's incidents screen (docs/PROJECT_MANAGER.md section 8.1, PM-INC): start, open, move through the states with the version read, record a cause and a
 * note, and read the timeline and the response times. Every answer is the host's (tools/tests/test_report_pm_sources.py), mocked here.
 */
jest.mock('sources/cdeadmin_ui/modules/project_manager/EscalationPanel', () => ({__esModule: true, default: () => <div data-testid="escalation" />}));
jest.mock('sources/cdeadmin_ui/modules/project_manager/SharePanel', () => ({__esModule: true, default: () => <div data-testid="share" />}));
jest.mock('sources/cdeadmin_ui/attachments/AttachmentsPanel', () => ({__esModule: true, default: ({ownerKind, ownerId}) => <div data-testid="attachments">{ownerKind}:{ownerId}</div>}));
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import IncidentsPanel from 'sources/cdeadmin_ui/modules/project_manager/IncidentsPanel';

const Panel = withTheme(IncidentsPanel);
const incident = (over = {}) => ({id: 'i1', title: 'Orders down', severity: 'high', state: 'investigating', origin: 'manual', cause: '', version: 2, started_at: '2026-12-20T10:00:00Z',
  durations: {to_acknowledge: null, to_mitigate: null, to_resolve: null}, timeline: [{at: '2026-12-20T10:00:00Z', kind: 'state', state: 'investigating', text: 'Started by hand'}], ...over});
const client = (over = {}) => ({
  incidents: jest.fn().mockResolvedValue({items: [incident()], states: []}),
  incident: jest.fn().mockResolvedValue(incident()),
  startIncident: jest.fn().mockResolvedValue(incident({id: 'i2'})),
  setIncidentState: jest.fn().mockResolvedValue(incident({state: 'resolved', triggers: [{outcome: 'ok'}]})),
  addIncidentNote: jest.fn().mockResolvedValue(incident()),
  setIncidentCause: jest.fn().mockResolvedValue(incident()),
  moveIncidentStart: jest.fn().mockResolvedValue(incident()),
  draftIncidentReport: jest.fn().mockResolvedValue({report_id: 'r1', name: 'Incident report: Orders down', status: 'draft'}),
  addFollowUp: jest.fn().mockResolvedValue({id: 'w1'}),
  updateWorkItem: jest.fn().mockResolvedValue({id: 'w1', status: 'done'}),
  ...over,
});

describe('IncidentsPanel', () => {
  it('lists the open incidents and shows one with its timeline and figures', async () => {
    render(<Panel client={client()} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Orders down'}));
    const detail = await screen.findByTestId('incident-detail');
    expect(detail).toHaveTextContent('high · investigating · started by hand');
    expect(detail).toHaveTextContent('To acknowledge: not yet');
    expect(screen.getByTestId('attachments')).toHaveTextContent('pm.incident:i1');
    expect(within(screen.getByRole('list', {name: 'Timeline'})).getByText(/State: investigating · Started by hand/)).toBeInTheDocument();
  });

  it('starts an incident with only what was typed', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.change(await screen.findByLabelText('What happened'), {target: {value: 'Slow queries'}});
    fireEvent.click(screen.getByRole('button', {name: 'Start incident'}));
    await waitFor(() => expect(c.startIncident).toHaveBeenCalledWith({title: 'Slow queries', severity: 'medium', started_at: undefined, alert: undefined, asset: ''}));
    expect(await screen.findByText('Incident started.')).toBeInTheDocument();
  });

  it('resolves with the version it read and says how many report drafts were started; a refused note is shown', async () => {
    const c = client({addIncidentNote: jest.fn().mockRejectedValue({response: {data: {errormsg: 'A note cannot hold SQL text or a credential.'}}})});
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Orders down'}));
    await screen.findByTestId('incident-detail');
    fireEvent.click(screen.getByRole('button', {name: 'Mark resolved'}));
    await waitFor(() => expect(c.setIncidentState).toHaveBeenCalledWith('i1', 'resolved', {version: 2, note: undefined}));
    expect(await screen.findByText(/Resolved\. 1 report draft\(s\) were started for review\./)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Add a note'), {target: {value: 'DELETE FROM orders'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add note'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('cannot hold SQL text or a credential');
  });

  it('shows the linked runbooks, your activity and the follow-ups, and opens a runbook where it is kept', async () => {
    const full = incident({runbooks: [{id: 'b1', title: 'Disk full', is_default: true}], activity: [{at: '2026-12-20T10:05:00Z', kind: 'operation.applied', summary: 'Added an index', outcome: 'ok'}],
      follow_ups: [{id: 'w1', title: 'Add disk alerts', status: 'open', version: 1, assignee: 'Ann', due_on: '2026-12-01', overdue: true}]});
    const c = client({incident: jest.fn().mockResolvedValue(full)});
    const open = jest.fn();
    render(<Panel client={c} onOpenRunbook={open} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Orders down'}));
    await screen.findByTestId('incident-detail');
    fireEvent.click(within(screen.getByRole('list', {name: 'Runbooks'})).getByRole('button', {name: 'Disk full'}));
    expect(open).toHaveBeenCalledWith(expect.objectContaining({id: 'b1'}));
    expect(screen.getByRole('list', {name: 'Your activity'})).toHaveTextContent('Added an index');
    expect(screen.getByRole('list', {name: 'Follow-up actions'})).toHaveTextContent('Add disk alerts · Ann · 2026-12-01 · overdue');
    fireEvent.click(screen.getByLabelText('Done: Add disk alerts'));
    await waitFor(() => expect(c.updateWorkItem).toHaveBeenCalledWith('w1', {version: 1, status: 'done'}));
  });

  it('adds a follow-up, moves the start earlier and makes the draft report without sending anything', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Orders down'}));
    await screen.findByTestId('incident-detail');
    fireEvent.change(screen.getByLabelText('Follow-up action'), {target: {value: 'Review capacity'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add follow-up'}));
    await waitFor(() => expect(c.addFollowUp).toHaveBeenCalledWith('i1', {title: 'Review capacity', assignee: '', due_on: ''}));
    fireEvent.change(screen.getByLabelText('Started earlier (UTC)'), {target: {value: '2026-12-20T09:30:00Z'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add earlier activity'}));
    await waitFor(() => expect(c.moveIncidentStart).toHaveBeenCalledWith('i1', '2026-12-20T09:30:00Z'));
    fireEvent.click(screen.getByRole('button', {name: 'Draft report'}));
    await waitFor(() => expect(c.draftIncidentReport).toHaveBeenCalledWith('i1'));
    expect(await screen.findByText(/A draft report was made\. Open it in Reporting to review and edit; nothing was sent\./)).toBeInTheDocument();
  });
});
