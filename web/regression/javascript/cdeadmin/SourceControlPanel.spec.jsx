/*
 * The Source control panel (docs/DATA_DEVELOPER.md DD-GIT-01, 06): export a database's structure as files, commit, branch, tag, history and differences. The host decides; the panel shows.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SourceControlPanel from 'sources/cdeadmin_ui/modules/data_developer/SourceControlPanel';

const Panel = withTheme(SourceControlPanel);
const state = (over = {}) => ({branch: 'main', head: 'abcdef123456', changes: [], changes_total: 0, branches: ['main', 'old'], current: 'main', tags: ['v1'], ...over});
const fake = (over = {}) => ({
  repositories: jest.fn().mockResolvedValue({repositories: ['shop'], can_write: true}), create: jest.fn().mockResolvedValue({repository: 'new'}),
  status: jest.fn().mockResolvedValue(state()), history: jest.fn().mockResolvedValue({items: [{commit: '1234567890ab', subject: 'First capture', author: 'ann', at: '2026-12-27', refs: 'HEAD -> main'}]}),
  exportStructure: jest.fn().mockResolvedValue({files: 4, not_written_total: 1, not_written: [{kind: 'function', name: 'public.f', reason: 'The catalog capture holds no definition for it.'}], warnings: ['careful']}),
  compare: jest.fn().mockImplementation((r, side, commit, path) => Promise.resolve({drifted: true, same: 3, changed: [{path: 'structure/public/table/orders.sql', kind: 'table', name: 'public.orders', formatting_only: false}],
    only_in_files: [{path: 'structure/public/view/Orders.sql'}], only_in_database: [{path: 'structure/public/sequence/seq.sql', kind: 'sequence', name: 'public.seq'}], not_written_total: 2, not_written: [],
    ...(path ? {difference: '+total int'} : {})})),
  commit: jest.fn().mockResolvedValue({}), createBranch: jest.fn().mockResolvedValue({}), switchBranch: jest.fn().mockResolvedValue({}), tag: jest.fn().mockResolvedValue({}),
  diff: jest.fn().mockResolvedValue({files: [{state: 'changed', path: 'structure/public/table/orders.sql'}], text: '+total int', truncated: false}), ...over});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'PostgreSQL 18'}];

describe('SourceControlPanel', () => {
  it('compares the files with a database and shows what differs, then one object\'s difference', async () => {
    const c = fake();
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    expect(screen.getByRole('button', {name: 'Compare the files with this database'})).toBeDisabled();
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Compare the files with this database'}));
    expect(await screen.findByText(/The database differs from the files/)).toBeInTheDocument();
    expect(screen.getByText('structure/public/view/Orders.sql')).toBeInTheDocument();
    expect(screen.getByText('sequence public.seq')).toBeInTheDocument();
    expect(screen.getByText(/2 objects could not be compared/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Show the difference of public.orders'}));
    expect(await screen.findByText('+total int')).toBeInTheDocument();
    expect(c.compare).toHaveBeenLastCalledWith('shop', {sid: 1, database_target_id: null}, null, 'structure/public/table/orders.sql');
  });
  it('shows the branch, the history and what could not be written after an export', async () => {
    const c = fake();
    render(<Panel client={c} connections={connections} />);
    expect(await screen.findByText(/no uncommitted changes/)).toBeInTheDocument();
    expect(screen.getByText('First capture', {exact: false})).toBeInTheDocument();
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Write structure files'}));
    expect(await screen.findByText(/4 files written/)).toBeInTheDocument();
    expect(screen.getByText(/function public.f: The catalog capture holds no definition/)).toBeInTheDocument();
    expect(screen.getByText('careful')).toBeInTheDocument();
    expect(c.exportStructure).toHaveBeenCalledWith('shop', {sid: 1, database_target_id: null}, 'Shop', false, '');
  });
  it('commits with a message only when there is something to commit, and shows the differences', async () => {
    const c = fake({status: jest.fn().mockResolvedValue(state({changes_total: 3, changes: []}))});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/3 uncommitted changes/);
    expect(screen.getByRole('button', {name: 'Commit'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Message'), {target: {value: 'Add total'}});
    fireEvent.click(screen.getByRole('button', {name: 'Commit'}));
    await waitFor(() => expect(c.commit).toHaveBeenCalledWith('shop', 'Add total'));
    fireEvent.click(screen.getByRole('button', {name: 'Show changes'}));
    expect(await screen.findByText('changed: structure/public/table/orders.sql')).toBeInTheDocument();
    expect(screen.getByText(/\+total int/)).toBeInTheDocument();
  });
  it('creates a branch and a tag, and shows the host refusal in the page', async () => {
    const c = fake();
    c.createBranch.mockRejectedValueOnce({response: {data: {errormsg: 'That branch name is not valid.'}}});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    fireEvent.change(screen.getByLabelText('New branch'), {target: {value: '--force'}});
    fireEvent.click(screen.getByRole('button', {name: 'Create branch'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('not valid');
    fireEvent.change(screen.getByLabelText('Tag the last commit'), {target: {value: 'v2'}});
    fireEvent.click(screen.getByRole('button', {name: 'Tag'}));
    await waitFor(() => expect(c.tag).toHaveBeenCalledWith('shop', 'v2'));
  });
  it('offers no change without the permission, and says so', async () => {
    const c = fake({repositories: jest.fn().mockResolvedValue({repositories: ['shop'], can_write: false})});
    render(<Panel client={c} connections={connections} />);
    expect(await screen.findByText(/needs the permission to export and commit/)).toBeInTheDocument();
    expect(await screen.findByRole('button', {name: 'Show changes'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Commit'})).toBeNull();
  });
});
