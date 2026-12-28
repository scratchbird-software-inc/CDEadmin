/*
 * Sharing a Project Manager record with a team, a user or everyone (work_store/access.py decides; mocked here).
 */
jest.mock('sources/cdeadmin_ui/primitives/Choice', () => ({
  __esModule: true,
  Select: ({label, value, options, onChange}) => (
    <label>{label}<select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>),
}));
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SharePanel from 'sources/cdeadmin_ui/modules/project_manager/SharePanel';

const Panel = withTheme(SharePanel);
const client = (over = {}) => ({
  grants: jest.fn().mockResolvedValue([{id: 'g1', principal_kind: 'team', principal_name: 'Database', principal_id: 't1', level: 'edit', whole_kind: false}]),
  teams: jest.fn().mockResolvedValue({items: [{id: 't1', name: 'Database'}, {id: 't2', name: 'Ops'}], tree: []}),
  share: jest.fn().mockResolvedValue([]), revokeShare: jest.fn().mockResolvedValue({}), ...over,
});

describe('SharePanel', () => {
  it('shows who the record is shared with and at what level', async () => {
    render(<Panel client={client()} kind="incident" id="i1" />);
    expect(await screen.findByText(/Team Database · edit/)).toBeInTheDocument();
  });

  it('says so when it is not shared', async () => {
    render(<Panel client={client({grants: jest.fn().mockResolvedValue([])})} kind="incident" id="i1" />);
    expect(await screen.findByText('Not shared. Only its owner sees it.')).toBeInTheDocument();
  });

  it('stops a share', async () => {
    const c = client();
    render(<Panel client={c} kind="incident" id="i1" />);
    fireEvent.click(await screen.findByRole('button', {name: 'Stop sharing with Database'}));
    await waitFor(() => expect(c.revokeShare).toHaveBeenCalledWith('g1'));
  });

  it('shares with everyone without naming anyone, and shows the host\'s refusal as written', async () => {
    const c = client({share: jest.fn().mockRejectedValue({response: {data: {errormsg: 'Sharing with everyone needs the permission pm.share.'}}})});
    render(<Panel client={c} kind="incident" id="i1" />);
    await screen.findByText(/Team Database/);
    fireEvent.change(screen.getByLabelText('Share with'), {target: {value: 'everyone'}});
    fireEvent.click(screen.getByRole('button', {name: 'Share'}));
    await waitFor(() => expect(c.share).toHaveBeenCalledWith({kind: 'incident', id: 'i1', principal_kind: 'everyone', principal_id: '', level: 'view'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('needs the permission pm.share');
  });
});
