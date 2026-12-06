/*
 * The library and sharing dialogs of Analytics (docs/ANALYTICS_MODULE.md AN-LIB, AN-SHR, AD-3). The server decides every level again
 * (tools/tests/test_bi_job_permission_matrix.py); these tests check what the person sees and which calls the dialogs make.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {ShareDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/ShareDialog';
import {CollectionDialog, MoveDialog, TagsDialog, TrashLimitDialog, TypedConfirmDialog, collectionChoices} from 'sources/cdeadmin_ui/modules/bi_jobs/LibraryDialogs';

const JOB = {job_id: 'j1', name: 'Quarterly'};

function shareClient(level = 'manage') {
  return {
    access: jest.fn().mockResolvedValue({level, is_owner: level === 'manage', sources: {owner: level === 'manage' ? 'manage' : null, direct: null, inherited: null}}),
    grants: jest.fn().mockResolvedValue({inherit: true, owner: {name: 'owner', is_you: true},
      direct: [{grant_id: 'g1', principal_type: 'user', principal_id: 2, principal_name: 'ann', level: 'view'}],
      inherited: [{grant_id: 'i1', principal_type: 'role', principal_id: 9, principal_name: 'team', level: 'edit', collection_name: 'Sales'}]}),
    audit: jest.fn().mockResolvedValue({items: [{created_at: '2026-12-02T10:00:00', action: 'grant.add', detail: {level: 'view'}}]}),
    principals: jest.fn().mockResolvedValue({items: [{type: 'user', id: 3, name: 'bob'}, {type: 'role', id: 9, name: 'team'}]}),
    addGrant: jest.fn().mockResolvedValue({}), updateGrant: jest.fn().mockResolvedValue({}), removeGrant: jest.fn().mockResolvedValue({}),
    setInherit: jest.fn().mockResolvedValue({}), transferOwner: jest.fn().mockResolvedValue({}),
  };
}

describe('ShareDialog', () => {
  const originalHeight = window.innerHeight;
  beforeAll(() => { window.innerHeight = 1800; });
  afterAll(() => { window.innerHeight = originalHeight; });
  const Share = withTheme(ShareDialog);

  function choose(label, option) {
    fireEvent.mouseDown(screen.getByRole('combobox', {name: label}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    fireEvent.click(within(popup).getByRole('option', {name: option}));
  }

  it('shows a manager the owner, direct and inherited grants and the history, and changes them through the server', async () => {
    const client = shareClient();
    const onChanged = jest.fn();
    render(<Share open kind="job" resource={JOB} client={client} onClose={jest.fn()} onChanged={onChanged} />);
    const table = await screen.findByRole('table', {name: 'Grants'});
    expect(within(table).getByText('ann')).toBeInTheDocument();
    expect(within(table).getByText('from collection Sales')).toBeInTheDocument();      // inherited, read-only
    expect(within(screen.getByRole('table', {name: 'Audit'})).getByText('grant.add')).toBeInTheDocument();
    expect(client.access).toHaveBeenCalledWith('job', 'j1');
    choose('Level of ann', 'Edit: change, move, duplicate; request approval');
    await waitFor(() => expect(client.updateGrant).toHaveBeenCalledWith('job', 'j1', 'g1', 'edit'));
    expect(onChanged).toHaveBeenCalled();
    fireEvent.click(within(table).getByRole('button', {name: 'Remove'}));
    await waitFor(() => expect(client.removeGrant).toHaveBeenCalledWith('job', 'j1', 'g1'));
    fireEvent.click(screen.getByLabelText('Inherit access from the collection it is in'));
    await waitFor(() => expect(client.setInherit).toHaveBeenCalledWith('job', 'j1', false));
  });

  it('adds a person found by search with the chosen level', async () => {
    const client = shareClient();
    render(<Share open kind="job" resource={JOB} client={client} onClose={jest.fn()} />);
    await screen.findByRole('table', {name: 'Grants'});
    await waitFor(() => expect(client.principals).toHaveBeenCalled());
    choose('Choose', 'bob (user)');
    choose('Level', 'Manage: delete, share, approve, transfer');
    fireEvent.click(screen.getByRole('button', {name: 'Add'}));
    await waitFor(() => expect(client.addGrant).toHaveBeenCalledWith('job', 'j1', 'user', 3, 'manage'));
  });

  it('transfers ownership only after the exact name is typed', async () => {
    const client = shareClient();
    render(<Share open kind="job" resource={JOB} client={client} onClose={jest.fn()} />);
    await screen.findByRole('table', {name: 'Grants'});
    await waitFor(() => expect(client.principals).toHaveBeenCalled());
    choose('New owner', 'bob');
    const transfer = screen.getByRole('button', {name: 'Transfer'});
    expect(transfer).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name: Quarterly'), {target: {value: 'quarterly'}});
    expect(transfer).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type the name: Quarterly'), {target: {value: 'Quarterly'}});
    fireEvent.click(transfer);
    await waitFor(() => expect(client.transferOwner).toHaveBeenCalledWith('job', 'j1', 3, 'Quarterly'));
  });

  it('shows a viewer only their own access, never who else has it', async () => {
    const client = shareClient('view');
    render(<Share open kind="job" resource={JOB} client={client} onClose={jest.fn()} />);
    expect(await screen.findByText(/Your access: View/)).toBeInTheDocument();
    expect(screen.getByText(/Only a person with manage access can see who else has access/)).toBeInTheDocument();
    expect(screen.queryByRole('table', {name: 'Grants'})).not.toBeInTheDocument();
    expect(client.grants).not.toHaveBeenCalled();
    expect(client.audit).not.toHaveBeenCalled();
  });

  it('says what the server refused', async () => {
    const client = shareClient();
    client.updateGrant.mockRejectedValue(new Error('manage access is required to manage sharing of this job'));
    render(<Share open kind="job" resource={JOB} client={client} onClose={jest.fn()} />);
    await screen.findByRole('table', {name: 'Grants'});
    choose('Level of ann', 'Manage: delete, share, approve, transfer');
    expect(await screen.findByText('manage access is required to manage sharing of this job')).toBeInTheDocument();
  });
});

describe('library dialogs', () => {
  const originalHeight = window.innerHeight;
  beforeAll(() => { window.innerHeight = 1800; });
  afterAll(() => { window.innerHeight = originalHeight; });
  const collections = [{collection_id: 'c1', parent_id: null, name: 'Sales', level: 'manage'},
    {collection_id: 'c2', parent_id: 'c1', name: 'EMEA', level: 'edit'}, {collection_id: 'c3', parent_id: null, name: 'Read only', level: 'view'}];

  it('lists collections as an indented tree and leaves out a collection and what is inside it', () => {
    expect(collectionChoices(collections).map((c) => c.label)).toEqual(['Sales', ' EMEA', 'Read only']);
    expect(collectionChoices(collections, 'c1').map((c) => c.value)).toEqual(['c3']);
  });

  it('offers only collections the person may add to when moving a job', () => {
    const Move = withTheme(MoveDialog);
    const onSave = jest.fn();
    render(<Move open job={{name: 'J', collection_id: null}} collections={collections} onSave={onSave} onClose={jest.fn()} />);
    fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Collection'}));
    const popup = screen.getAllByRole('listbox').find((el) => !el.getAttribute('aria-label'));
    const names = within(popup).getAllByRole('option').map((o) => o.textContent.replace('✓', '').trim());
    expect(names).toEqual(['(no collection)', 'Sales', 'EMEA']);               // not the read-only one
    expect(screen.getByRole('button', {name: 'Move'})).toBeDisabled();            // nothing changed yet
    fireEvent.click(within(popup).getByRole('option', {name: 'EMEA'}));
    fireEvent.click(screen.getByRole('button', {name: 'Move'}));
    expect(onSave).toHaveBeenCalledWith('c2');
  });

  it('creates a collection with a name and a parent', () => {
    const New = withTheme(CollectionDialog);
    const onSave = jest.fn();
    render(<New open collection={null} collections={collections} onSave={onSave} onClose={jest.fn()} />);
    expect(screen.getByRole('button', {name: 'Create'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/^Name/), {target: {value: ' Ops '}});
    fireEvent.click(screen.getByRole('button', {name: 'Create'}));
    expect(onSave).toHaveBeenCalledWith({name: 'Ops', parent_id: null});
  });

  it('keeps a destructive button off until the exact word is typed', () => {
    const Confirm = withTheme(TypedConfirmDialog);
    const onConfirm = jest.fn();
    render(<Confirm open title="Empty trash" message="gone for good" word="EMPTY" actionLabel="Empty trash" onConfirm={onConfirm} onClose={jest.fn()} />);
    const button = screen.getByRole('button', {name: 'Empty trash'});
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type EMPTY to confirm'), {target: {value: 'empty'}});
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type EMPTY to confirm'), {target: {value: 'EMPTY'}});
    fireEvent.click(button);
    expect(onConfirm).toHaveBeenCalledWith('EMPTY');
  });

  it('shows the trash used and the allowance in MiB, and saves a whole number of MiB as bytes', () => {
    const Limit = withTheme(TrashLimitDialog);
    const onSave = jest.fn();
    render(<Limit open used={3 * 1024 * 1024} limit={256 * 1024 * 1024} onSave={onSave} onClose={jest.fn()} />);
    expect(screen.getByText('Used: 3.00 MiB')).toBeInTheDocument();
    const field = screen.getByLabelText('Allowance (MiB)');
    expect(field).toHaveValue('256');
    const save = screen.getByRole('button', {name: 'Save'});
    for(const bad of ['', '-1', '1.5', 'many', '1234567']) {
      fireEvent.change(field, {target: {value: bad}});
      expect(save).toBeDisabled();
    }
    fireEvent.change(field, {target: {value: '512'}});
    fireEvent.click(save);
    expect(onSave).toHaveBeenCalledWith(512 * 1024 * 1024);
    fireEvent.change(field, {target: {value: '0'}});                  // zero is allowed: nothing may be trashed
    fireEvent.click(save);
    expect(onSave).toHaveBeenLastCalledWith(0);
  });

  it('adds and removes tags of a job with edit access, and only shows them to a viewer', () => {
    const Tags = withTheme(TagsDialog);
    const calls = {add: jest.fn(), remove: jest.fn(), rename: jest.fn(), del: jest.fn()};
    const props = {open: true, job: {name: 'J', tags: ['weekly']}, tags: [{tag: 'weekly', count: 2}], onAdd: calls.add, onRemove: calls.remove,
      onRename: calls.rename, onDelete: calls.del, onClose: jest.fn()};
    const {unmount} = render(<Tags {...props} canEdit />);
    fireEvent.change(screen.getByLabelText('Add a tag'), {target: {value: 'finance'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add tag'}));
    expect(calls.add).toHaveBeenCalledWith('finance');
    fireEvent.click(screen.getByRole('button', {name: 'Remove tag weekly'}));
    expect(calls.remove).toHaveBeenCalledWith('weekly');
    fireEvent.change(screen.getByLabelText('Tag (2)'), {target: {value: 'monthly'}});
    fireEvent.click(screen.getByRole('button', {name: 'Rename'}));
    expect(calls.rename).toHaveBeenCalledWith('weekly', 'monthly');
    unmount();
    render(<Tags {...props} canEdit={false} />);
    expect(screen.getByRole('button', {name: 'Remove tag weekly'})).toBeDisabled();
    expect(screen.getByRole('button', {name: 'Add tag'})).toBeDisabled();
    expect(screen.getByText('You need edit access to change the tags of this job.')).toBeInTheDocument();
  });
});
