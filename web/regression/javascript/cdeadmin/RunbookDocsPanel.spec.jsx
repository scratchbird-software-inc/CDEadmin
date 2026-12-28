/* Runbook authoring (PM-SUP-01, PM-D33): write steps with what to expect, publish, link. The host (work_store/runbook_docs.py) decides every rule. */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import RunbookDocsPanel from 'sources/cdeadmin_ui/modules/project_manager/RunbookDocsPanel';

jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));
const Panel = withTheme(RunbookDocsPanel);
const doc = (o = {}) => ({id: 'r1', title: 'Disk full', summary: 'S', status: 'draft', version: 1, steps: [{body: 'Open [[connection:Billing]]', expect: 'A size', references: [{kind: 'connection', name: 'Billing'}]}, {body: 'Clear', expect: '', references: []}], ...o});
const client = (over = {}) => ({
  runbookDocs: jest.fn().mockResolvedValue([{id: 'r1', title: 'Disk full', status: 'draft', steps: 2}]),
  runbookDoc: jest.fn().mockResolvedValue(doc()), addRunbookDoc: jest.fn().mockResolvedValue(doc()), saveRunbookDoc: jest.fn().mockResolvedValue(doc({status: 'published', version: 2})),
  deleteRunbookDoc: jest.fn().mockResolvedValue({}), linkRunbookDoc: jest.fn().mockResolvedValue({}), ...over,
});

describe('RunbookDocsPanel', () => {
  it('creates a runbook from the typed steps, splitting on --- and reading => as what to expect', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.change(screen.getByLabelText('Runbook title'), {target: {value: 'Disk full'}});
    fireEvent.change(screen.getByLabelText('Steps'), {target: {value: 'Open it\n=> A size\n---\nClear it'}});
    fireEvent.click(screen.getByRole('button', {name: 'Create runbook'}));
    await waitFor(() => expect(c.addRunbookDoc).toHaveBeenCalledWith({title: 'Disk full', summary: '', steps: [{body: 'Open it', expect: 'A size'}, {body: 'Clear it'}]}));
    expect(await screen.findByRole('button', {name: 'Save runbook'})).toBeInTheDocument();
    expect(screen.getByText(/names connection:Billing/)).toBeInTheDocument();
  });

  it('opens one from the list, publishes it with the version read and then offers the link form', async () => {
    const c = client();
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Disk full'}));
    expect(await screen.findByLabelText('Steps')).toHaveValue('Open [[connection:Billing]]\n=> A size\n---\nClear');
    expect(screen.queryByRole('group', {name: 'Link the runbook'})).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Publish'}));
    await waitFor(() => expect(c.saveRunbookDoc).toHaveBeenCalledWith('r1', expect.objectContaining({version: 1, status: 'published'})));
    c.runbookDoc.mockResolvedValue(doc({status: 'published', version: 2}));
    fireEvent.change(await screen.findByLabelText('Link target'), {target: {value: 'disk_full'}});
    fireEvent.click(screen.getByRole('button', {name: 'Link runbook'}));
    await waitFor(() => expect(c.linkRunbookDoc).toHaveBeenCalledWith('r1', {target_kind: 'alert_type', target: 'disk_full'}));
    expect(await screen.findByRole('status')).toHaveTextContent('Linked.');
  });

  it('shows the host\'s refusal as written', async () => {
    const c = client({saveRunbookDoc: jest.fn().mockRejectedValue({response: {data: {errormsg: 'The runbook changed since you read it.'}}})});
    render(<Panel client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Disk full'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Save runbook'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('changed since you read it');
  });
});
