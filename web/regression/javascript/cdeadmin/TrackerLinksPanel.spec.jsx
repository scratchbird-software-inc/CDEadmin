/* Tracker links (PM-LINK, PM-D30): a read-only list with the snapshot, its age and why a read failed. The host decides which addresses are accepted. */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import TrackerLinksPanel from 'sources/cdeadmin_ui/modules/project_manager/TrackerLinksPanel';

const Panel = withTheme(TrackerLinksPanel);
const link = (o = {}) => ({id: 'l1', tracker_label: 'GitHub Issues', issue_key: 'acme/app#12', url: 'https://github.com/acme/app/issues/12', title: 'Crash on save', status: 'open', assignee: 'ann',
  snapshot_at: '2026-12-28T10:00:00Z', stale: false, last_error: '', ...o});
const client = (over = {}) => ({
  trackerLinks: jest.fn().mockResolvedValue({items: [link(), link({id: 'l2', issue_key: 'OPS-1', tracker_label: 'Jira Cloud', title: '', snapshot_at: '', stale: true, last_error: 'The issue is not readable without signing in.'}),
    link({id: 'l3', issue_key: 'x/y#1', title: 'Old one', stale: true})], providers: [{id: 'github', label: 'GitHub Issues'}, {id: 'jira', label: 'Jira Cloud'}]}),
  addTrackerLink: jest.fn().mockResolvedValue({}), refreshTrackerLink: jest.fn().mockResolvedValue({}), removeTrackerLink: jest.fn().mockResolvedValue({}), ...over,
});

describe('TrackerLinksPanel', () => {
  it('shows the snapshot with its time, marks a stale one, and says why an unread issue is unread', async () => {
    render(<Panel client={client()} />);
    const table = await screen.findByRole('table', {name: 'Linked issues table'});
    expect(await within(table).findByText('Crash on save')).toBeInTheDocument();
    expect(within(table).getByRole('link', {name: 'acme/app#12'})).toHaveAttribute('href', 'https://github.com/acme/app/issues/12');
    expect(within(table).getByText('OPS-1').closest('tr')).toHaveTextContent('not read — The issue is not readable without signing in.');
    expect(within(table).getByText('x/y#1').closest('tr')).toHaveTextContent('(stale)');
    expect(screen.getByText(/Reads GitHub Issues, Jira Cloud/)).toBeInTheDocument();
  });

  it('links an address, refreshes and unlinks, and shows a refusal as written', async () => {
    const c = client({addTrackerLink: jest.fn().mockRejectedValueOnce({response: {data: {errormsg: 'That is not the address of an issue on a tracker this version reads.'}}}).mockResolvedValue({})});
    render(<Panel client={c} />);
    await screen.findByText('Old one');
    fireEvent.change(screen.getByLabelText('Issue web address'), {target: {value: 'https://example.com/x'}});
    fireEvent.click(screen.getByRole('button', {name: 'Link issue'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('not the address of an issue');
    fireEvent.change(screen.getByLabelText('Issue web address'), {target: {value: 'https://github.com/acme/app/issues/13'}});
    fireEvent.click(screen.getByRole('button', {name: 'Link issue'}));
    await waitFor(() => expect(c.addTrackerLink).toHaveBeenLastCalledWith({url: 'https://github.com/acme/app/issues/13', link_kind: '', link_id: ''}));
    fireEvent.click(screen.getByRole('button', {name: 'Refresh acme/app#12'}));
    await waitFor(() => expect(c.refreshTrackerLink).toHaveBeenCalledWith('l1'));
    fireEvent.click(screen.getByRole('button', {name: 'Unlink acme/app#12'}));
    await waitFor(() => expect(c.removeTrackerLink).toHaveBeenCalledWith('l1'));
  });
});
