/*
 * The Project Manager's incidents screen (docs/PROJECT_MANAGER.md section 8.1, PM-INC): start, open, move through the states with the version read, record a cause and a
 * note, and read the timeline and the response times. Every answer is the host's (tools/tests/test_report_pm_sources.py), mocked here.
 */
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
  ...over,
});

describe('IncidentsPanel', () => {
  it('lists the open incidents and shows one with its timeline and figures', async () => {
    render(<Panel client={client()} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open Orders down'}));
    const detail = await screen.findByTestId('incident-detail');
    expect(detail).toHaveTextContent('high · investigating · started by hand');
    expect(detail).toHaveTextContent('To acknowledge: not yet');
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
});
