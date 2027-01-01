/*
 * The Source control panel (docs/DATA_DEVELOPER.md DD-GIT-01, 06): export a database's structure as files, commit, branch, tag, history and differences. The host decides; the panel shows.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SourceControlPanel from 'sources/cdeadmin_ui/modules/data_developer/SourceControlPanel';

const Panel = withTheme(SourceControlPanel);
const state = (over = {}) => ({deploy_allowed: true, branch: 'main', head: 'abcdef123456', changes: [], changes_total: 0, branches: ['main', 'old'], current: 'main', tags: ['v1'], ...over});
const fake = (over = {}) => ({
  repositories: jest.fn().mockResolvedValue({repositories: ['shop'], can_write: true}), create: jest.fn().mockResolvedValue({repository: 'new'}),
  status: jest.fn().mockResolvedValue(state()), seedList: jest.fn().mockResolvedValue({items: []}), history: jest.fn().mockResolvedValue({items: [{commit: '1234567890ab', subject: 'First capture', author: 'ann', at: '2026-12-27', refs: 'HEAD -> main'}]}),
  exportStructure: jest.fn().mockResolvedValue({files: 4, not_written_total: 1, not_written: [{kind: 'function', name: 'public.f', reason: 'The catalog capture holds no definition for it.'}], warnings: ['careful']}),
  compare: jest.fn().mockImplementation((r, side, commit, path) => Promise.resolve({drifted: true, same: 3, changed: [{path: 'structure/public/table/orders.sql', kind: 'table', name: 'public.orders', formatting_only: false}],
    only_in_files: [{path: 'structure/public/view/Orders.sql'}], only_in_database: [{path: 'structure/public/sequence/seq.sql', kind: 'sequence', name: 'public.seq'}], not_written_total: 2, not_written: [],
    ...(path ? {difference: '+total int'} : {})})),
  setRemote: jest.fn().mockResolvedValue({}), pull: jest.fn().mockResolvedValue({state: 'updated'}), push: jest.fn().mockResolvedValue({state: 'pushed'}),
  resolve: jest.fn().mockResolvedValue({remaining: 0}), finishMerge: jest.fn().mockResolvedValue({}), abortMerge: jest.fn().mockResolvedValue({}),
  migration: jest.fn().mockImplementation((r, side, name, write) => Promise.resolve({creates: 2, review: 1, drops: 1, destructive: 1, steps: [{action: 'create'}], script: '-- Step 1: CREATE table x', ...(write ? {path: 'migrations/0001_up.sql'} : {})})),
  deploy: jest.fn().mockResolvedValue({receipt: {outcome: 'unknown', note: 'The outcome is unknown. Studio has not retried and will not.', steps: [{n: 1, action: 'create', kind: 'table', name: 'orders', path: 'structure/_/table/orders.sql', state: 'unknown', error: ''}],
    safeguards: [{step: 1, name: 'Window check', state: 'not_checked', detail: 'The window check is not connected to the Project Manager calendar yet.'}]}}),
  commit: jest.fn().mockResolvedValue({}), createBranch: jest.fn().mockResolvedValue({}), switchBranch: jest.fn().mockResolvedValue({}), tag: jest.fn().mockResolvedValue({}),
  diff: jest.fn().mockResolvedValue({files: [{state: 'changed', path: 'structure/public/table/orders.sql'}], text: '+total int', truncated: false}), ...over});
function choose(label, option) {
  fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
  fireEvent.click(within(screen.getByRole('listbox')).getByRole('option', {name: option}));
}
const connections = [{id: 'c1', serverId: 1, label: 'Shop', engine: 'PostgreSQL 18'}];

describe('SourceControlPanel migration', () => {
  it('previews the script, then writes and commits it under a name', async () => {
    const c = fake();
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    expect(await screen.findByLabelText('Script')).toHaveTextContent('Step 1');
    expect(screen.getByText(/2 to create, 1 to review, 1 to drop \(1 destructive\)/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Write and commit the migration'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Migration name'), {target: {value: 'up'}});
    fireEvent.click(screen.getByRole('button', {name: 'Write and commit the migration'}));
    expect(await screen.findByText(/Written: migrations\/0001_up.sql/)).toBeInTheDocument();
    expect(c.migration).toHaveBeenLastCalledWith('shop', {sid: 1, database_target_id: null}, 'up', true, true, []);
  });
});

describe('SourceControlPanel deploy', () => {
  const plan = (over = {}) => ({creates: 1, review: 0, drops: 1, destructive: 1, revision: 'rev1', script: '-- s', steps: [{action: 'create', kind: 'table', name: 'orders', path: 'p1', destructive: false},
    {action: 'drop', kind: 'table', name: 'legacy', path: 'p2', destructive: true}], ...over});
  it('needs the name typed, runs creates alone by default and shows an unknown outcome as unknown', async () => {
    const c = fake({migration: jest.fn().mockResolvedValue(plan())});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    const deploy = await screen.findByRole('button', {name: 'Deploy'});
    expect(deploy).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    expect(deploy).not.toBeDisabled();
    fireEvent.click(deploy);
    await waitFor(() => expect(c.deploy).toHaveBeenCalledWith('shop', {side: {sid: 1, database_target_id: null}, label: 'Shop', typed: 'Shop', expected_revision: 'rev1', renames: [], include_drops: false, acknowledged: [], reason: ''}));
    expect(await screen.findByText('Outcome unknown')).toBeInTheDocument();
    expect(screen.getByText(/1\. create table orders: unknown/)).toBeInTheDocument();
    expect(screen.getByText(/Window check: not_checked/)).toBeInTheDocument();
  });
  it('sends each destructive step the person ticked, and refuses to offer a deploy while a step needs a decision', async () => {
    const c = fake({migration: jest.fn().mockResolvedValue(plan())});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    fireEvent.click(await screen.findByLabelText('Also run the drops'));
    fireEvent.click(screen.getByLabelText(/I accept that this removes table legacy/));
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    fireEvent.click(screen.getByRole('button', {name: 'Deploy'}));
    await waitFor(() => expect(c.deploy.mock.calls[0][1]).toMatchObject({include_drops: true, acknowledged: ['p2']}));
  });
  it('is blocked while a step needs a decision', async () => {
    const c = fake({migration: jest.fn().mockResolvedValue(plan({review: 2}))});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    expect(await screen.findByText(/need a decision from you/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    expect(screen.getByRole('button', {name: 'Deploy'})).toBeDisabled();
  });
});

describe('SourceControlPanel remote', () => {
  const conflict = {path: 'structure/public/table/orders.sql', in_structure: true, mine: 'CREATE TABLE a (qty int);', theirs: 'CREATE TABLE a (total int);'};
  it('pushes and pulls only with the remote permission, and shows the result', async () => {
    const c = fake({status: jest.fn().mockResolvedValue(state({remote: {url: '/r.git'}, can_remote: true, merging: false}))});
    render(<Panel client={c} connections={connections} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Pull'}));
    expect(await screen.findByText('Pull: updated')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Push'}));
    expect(await screen.findByText('Push: pushed')).toBeInTheDocument();
  });
  it('says push and pull need the permission, and offers neither', async () => {
    render(<Panel client={fake({status: jest.fn().mockResolvedValue(state({can_remote: false}))})} connections={connections} />);
    expect(await screen.findByText(/need the permission to use a remote/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Push'})).toBeNull();
  });
  it('shows both versions of a conflict and settles it by keeping mine, taking theirs or editing, and commits only on finish', async () => {
    const c = fake({status: jest.fn().mockResolvedValue(state({remote: {url: '/r.git'}, can_remote: true, merging: true, conflicts: [conflict]}))});
    render(<Panel client={c} connections={connections} />);
    expect(await screen.findByText(/Nothing is committed until every one is settled/)).toBeInTheDocument();
    expect(screen.getByLabelText(`Mine ${conflict.path}`)).toHaveTextContent('qty');
    expect(screen.getByLabelText(`Theirs ${conflict.path}`)).toHaveTextContent('total');
    expect(screen.getByRole('button', {name: 'Pull'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: `Keep mine ${conflict.path}`}));
    await waitFor(() => expect(c.resolve).toHaveBeenCalledWith('shop', conflict.path, 'mine'));
    fireEvent.click(screen.getByRole('button', {name: `Edit ${conflict.path}`}));
    fireEvent.change(screen.getByLabelText('Edited text'), {target: {value: 'CREATE TABLE a (total int, qty int);'}});
    fireEvent.click(screen.getByRole('button', {name: 'Use this text'}));
    await waitFor(() => expect(c.resolve).toHaveBeenLastCalledWith('shop', conflict.path, 'edit', 'CREATE TABLE a (total int, qty int);'));
    expect(c.finishMerge).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', {name: 'Finish the merge'}));
    await waitFor(() => expect(c.finishMerge).toHaveBeenCalledWith('shop'));
    fireEvent.click(screen.getByRole('button', {name: 'Cancel the merge'}));
    await waitFor(() => expect(c.abortMerge).toHaveBeenCalledWith('shop'));
  });
});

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

describe('SourceControlPanel migration record', () => {
  const rec = (over = {}) => ({engine: 'postgresql', record_exists: true, notes: [], drift: [], next: 2,
    items: [{number: 1, name: 'first', state: 'applied', destructive: [], review: 0}, {number: 2, name: 'second', state: 'pending', destructive: [{n: 2, kind: 'table', name: 'public.old'}], review: 0}], ...over});
  it('shows each script\'s state and drift, sends the ticked destructive steps and shows the run', async () => {
    const c = fake({status: jest.fn().mockResolvedValue(state({migrations: ['0001_first.sql', '0002_second.sql']})),
      migrationStatus: jest.fn().mockResolvedValue(rec({drift: [{number: 1, what: 'The target no longer lists it.'}]})),
      migrationApply: jest.fn().mockResolvedValue({outcome: 'ok', recorded: true, note: 'The script ran and is recorded.', steps: [{n: 1, action: 'create', kind: 'table', name: 'x', state: 'applied', error: ''}]})});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Check the database against the scripts'}));
    expect(await screen.findByText('0001 first: applied')).toBeInTheDocument();
    expect(screen.getByText('0002 second: pending')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('The target no longer lists it.');
    const run = screen.getByRole('button', {name: 'Run script 0002'});
    expect(run).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/I accept that step 2 removes table public.old/));
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm the run'), {target: {value: 'Shop'}});
    fireEvent.click(run);
    await waitFor(() => expect(c.migrationApply).toHaveBeenCalledWith('shop', {side: {sid: 1, database_target_id: null}, label: 'Shop', typed: 'Shop', number: 2, acknowledged: [2]}));
    expect(await screen.findByText('Applied and recorded')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Make Studio\'s record match the database'}));
    await waitFor(() => expect(c.migrationStatus).toHaveBeenCalledWith('shop', {sid: 1, database_target_id: null}, true));
  });
  it('does not offer a script that still needs a decision', async () => {
    const c = fake({status: jest.fn().mockResolvedValue(state({migrations: ['0001_a.sql']})),
      migrationStatus: jest.fn().mockResolvedValue(rec({items: [{number: 1, name: 'a', state: 'pending', destructive: [], review: 2}]}))});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Check the database against the scripts'}));
    expect(await screen.findByText(/2 step\(s\) of this script still need a decision/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm the run'), {target: {value: 'Shop'}});
    expect(screen.getByRole('button', {name: 'Run script 0001'})).toBeDisabled();
  });
  it('shows structure drift against the recorded migrations and what the files have moved on to', async () => {
    const drift = {drifted: true, basis: {number: 1, file: '0001_people.sql', commit: 'a'.repeat(40)}, changed: [{path: 'structure/_/table/people.sql', kind: 'table', name: 'people', formatting_only: false}],
      only_in_database: [{path: 'structure/_/table/extra.sql', kind: 'table', name: 'extra'}], only_in_files: [], changed_since: [], unmigrated: {added: 1, removed: 0, changed: 0}};
    const c = fake({status: jest.fn().mockResolvedValue(state({migrations: ['0001_people.sql']})), migrationDrift: jest.fn().mockResolvedValue(drift)});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Check the structure against the recorded migrations'}));
    expect(await screen.findByText('The structure has drifted from what the recorded migrations left')).toBeInTheDocument();
    expect(c.migrationDrift).toHaveBeenCalledWith('shop', {sid: 1, database_target_id: null});
    expect(screen.getByText('Changed: table people')).toBeInTheDocument();
    expect(screen.getByText('Not from any migration: table extra')).toBeInTheDocument();
    expect(screen.getByText('The files have moved on with no script: 1 added, 0 removed, 0 changed.')).toBeInTheDocument();
  });
});

describe('SourceControlPanel mapping review', () => {
  const proposal = {from: 'structure/_/table/users.sql', to: 'structure/_/table/people.sql', kind: 'table', from_name: 'users', to_name: 'people', identical: true, can_rename: true, basis: 'The definitions are the same apart from the name.', note: ''};
  const preview = (over = {}) => ({creates: 1, review: 0, drops: 1, destructive: 1, renames: 0, revision: 'rev1', script: '-- s', proposals: [proposal],
    steps: [{action: 'create', kind: 'table', name: 'people', path: 'p1', destructive: false}, {action: 'drop', kind: 'table', name: 'users', path: 'p2', destructive: true}], ...over});
  it('proposes a rename, previews again with it once confirmed, and sends it with the deploy', async () => {
    const renamed = preview({creates: 0, drops: 0, destructive: 0, renames: 1, proposals: [], steps: [{action: 'rename', kind: 'table', name: 'users to people', path: 'p1', destructive: false}]});
    const migration = jest.fn().mockImplementation((r, side, name, write, commit, renames) => Promise.resolve(renames && renames.length ? renamed : preview()));
    const c = fake({migration});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    const box = await screen.findByLabelText(/table users → people. The definitions are the same apart from the name./);
    expect(screen.getByText(/Nothing is treated as a rename until you confirm it/)).toBeInTheDocument();
    fireEvent.click(box);
    await waitFor(() => expect(migration).toHaveBeenLastCalledWith('shop', {sid: 1, database_target_id: null}, 'preview', false, false, [{from: proposal.from, to: proposal.to}]));
    expect(await screen.findByText(/1 to rename, 0 to create/)).toBeInTheDocument();
    expect(screen.getByLabelText(/table users → people/)).toBeChecked();
    fireEvent.change(screen.getByLabelText('Type the name of the database to confirm'), {target: {value: 'Shop'}});
    fireEvent.click(screen.getByRole('button', {name: 'Deploy'}));
    await waitFor(() => expect(c.deploy.mock.calls[0][1]).toMatchObject({renames: [{from: proposal.from, to: proposal.to}], include_drops: false}));
  });
  it('does not let a rename the engine cannot write be confirmed', async () => {
    const c = fake({migration: jest.fn().mockResolvedValue(preview({proposals: [{...proposal, can_rename: false, note: 'Studio does not write a rename of a table for firebird, so this stays a drop and a create.'}]}))});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('Database', 'Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Preview the migration'}));
    expect(await screen.findByLabelText(/stays a drop and a create/)).toBeDisabled();
  });
});

describe('SourceControlPanel compare two states', () => {
  const between = {engine: 'sqlite', same: 1, changed: [{path: 'structure/_/table/pets.sql', formatting_only: false}], changed_total: 1, added: [{path: 'structure/_/table/people.sql'}], added_total: 1,
    removed: [{path: 'structure/_/table/users.sql'}], removed_total: 1, different: true,
    proposals: [{from: 'structure/_/table/users.sql', to: 'structure/_/table/people.sql', kind: 'table', from_name: 'users', to_name: 'people', can_rename: true, basis: 'The definitions are the same apart from the name.', note: ''}]};
  it('compares two chosen states, shows one object\'s difference and plans with a confirmed rename, writing it as a migration', async () => {
    const c = fake({compareFiles: jest.fn().mockImplementation((r, l, rr, path) => Promise.resolve(path ? {...between, difference: '-a\n+b'} : between)),
      planFiles: jest.fn().mockResolvedValue({renames: 1, creates: 0, review: 0, drops: 0, destructive: 0, steps: [{action: 'rename'}], script: '-- Step 1: RENAME table users to people', path: 'migrations/0001_x.sql'})});
    render(<Panel client={c} connections={connections} />);
    await screen.findByText(/no uncommitted changes/);
    choose('From state', 'Tag v1');
    choose('To state', 'Working copy');
    fireEvent.click(screen.getByRole('button', {name: 'Compare the two states'}));
    expect(await screen.findByText('1 added, 1 removed, 1 changed, 1 unchanged.')).toBeInTheDocument();
    expect(c.compareFiles).toHaveBeenCalledWith('shop', 'v1', 'working');
    fireEvent.click(screen.getByRole('button', {name: 'Show the difference of structure/_/table/pets.sql'}));
    expect(await screen.findByLabelText('Difference')).toHaveTextContent('+b');
    fireEvent.click(screen.getByLabelText(/Treat as renamed: table users → people/));
    fireEvent.change(screen.getByLabelText('Name of the migration'), {target: {value: 'v1 to now'}});
    fireEvent.click(screen.getByRole('button', {name: 'Write and commit the plan as a migration'}));
    await waitFor(() => expect(c.planFiles).toHaveBeenCalledWith('shop', {left: 'v1', right: 'working', renames: [{from: 'structure/_/table/users.sql', to: 'structure/_/table/people.sql'}], name: 'v1 to now', write: true, commit: true}));
    expect(await screen.findByText(/Written: migrations\/0001_x.sql. 1 to rename/)).toBeInTheDocument();
  });
});
